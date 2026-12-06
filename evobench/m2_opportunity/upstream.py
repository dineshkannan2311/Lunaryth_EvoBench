"""Upstream novelty check: does the newest version of the project already have this feature?

The rules allow only features that do NOT exist upstream (the newest code on GitHub). This module
compares our pinned commit with upstream (default: the main branch), with plain code only:

  compare()   new public names, new classes/functions, and change-log entries of newer versions
  check_idea() a hard problem if an idea proposes a name that already exists (pinned or upstream);
               a warning if its words strongly overlap a newer change-log entry (for review)
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from evobench.m1_reverse_engineering.req_sources import parse_changelog
from evobench.m1_reverse_engineering.scanner import ProjectMap, scan
from evobench.m1_reverse_engineering.source import checkout, resolve_ref
from evobench.shared.target import Target
from evobench.shared.textio import read_text

OVERLAP_MIN_SHARED = 3        # words two texts must share before overlap counts
OVERLAP_MIN_SHARE = 0.5       # ...and the share of the smaller word set they cover

# Common words that say nothing about WHAT a feature does (words under 4 letters are dropped anyway).
_STOP = {
    "been", "from", "have", "into", "more", "that", "their", "them", "then", "there", "these", "this",
    "those", "when", "which", "while", "with", "without", "will", "would", "should", "could",
    "user", "users", "adds", "added", "allow", "allows", "option", "options", "value", "values",
    "click", "command", "commands",
}


class ChangeEntry(BaseModel):
    version: str
    text: str
    pointer: str                  # "CHANGES.md:12" in the upstream checkout


class UpstreamDiff(BaseModel):
    base_commit: str
    upstream_ref: str
    upstream_commit: str
    new_public_names: list[str] = Field(default_factory=list)      # exported upstream, not in base
    removed_public_names: list[str] = Field(default_factory=list)
    new_objects: list[str] = Field(default_factory=list)           # public class/function ids
    newer_changes: list[ChangeEntry] = Field(default_factory=list)  # versions the base does not have


class IdeaCheck(BaseModel):
    problems: list[str] = Field(default_factory=list)   # hard: the idea already exists
    warnings: list[str] = Field(default_factory=list)   # soft: looks similar, review it


def _public_ids(pmap: ProjectMap) -> set[str]:
    ids = {c.id for c in pmap.classes() if c.public}
    ids |= {f.id for f in pmap.functions() if f.public}
    ids |= {c.id for c in pmap.constants() if c.public}
    return {i for i in ids if "@L" not in i}


def compare(target: Target, base: ProjectMap, ref: str = "refs/heads/main") -> UpstreamDiff:
    if target.local_path:
        return compare_local(target, base)
    commit = resolve_ref(target.repository_url, ref)
    root = checkout(target, commit)
    up = scan(root, project=target.name, repository=target.repository, commit=commit,
              package=target.import_name, test_dir=target.test_dir)
    base_root = checkout(target, base.commit)
    base_versions = {v for v, _, _ in parse_changelog(read_text(base_root / "CHANGES.md"))}
    newer: list[ChangeEntry] = []
    for version, _, entries in parse_changelog(read_text(root / "CHANGES.md")):
        if version in base_versions:
            continue
        newer += [ChangeEntry(version=version, text=text, pointer=f"CHANGES.md:{line}") for line, text in entries]
    return UpstreamDiff(
        base_commit=base.commit, upstream_ref=ref, upstream_commit=commit,
        new_public_names=sorted(set(up.public_api) - set(base.public_api)),
        removed_public_names=sorted(set(base.public_api) - set(up.public_api)),
        new_objects=sorted(_public_ids(up) - _public_ids(base)),
        newer_changes=newer,
    )


def compare_local(target: Target, base: ProjectMap) -> UpstreamDiff:
    """No network: the local folder (target.local_path) is itself a snapshot of upstream main, so upstream
    is the pinned code and nothing is newer. Limit: changes pushed to GitHub after the snapshot are not seen;
    the novelty checks against the pinned code (names, requirements) still run."""
    return UpstreamDiff(base_commit=base.commit, upstream_ref=f"local snapshot ({target.local_path})",
                        upstream_commit=base.commit)


def _words(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z0-9_]+", text.lower())
    return {w for w in words if len(w) >= 4 and w not in _STOP}


def _short(name: str) -> str:
    """'click.types.ByteSize' / 'click.ByteSize' / 'ByteSize' -> 'bytesize' (compare the last part)."""
    return name.replace(":", ".").split(".")[-1].lower()


def check_idea(diff: UpstreamDiff, base: ProjectMap, text: str, new_names: list[str]) -> IdeaCheck:
    """Plain-code novelty check for one idea: its description and the public names it would add."""
    out = IdeaCheck()
    existing_base = {_short(n) for n in base.public_api} | {_short(i) for i in _public_ids(base)}
    existing_up = {_short(n) for n in diff.new_public_names} | {_short(i) for i in diff.new_objects}
    for name in new_names:
        short = _short(name)
        if short in existing_base:
            out.problems.append(f"'{name}' already exists in the pinned version")
        elif short in existing_up:
            out.problems.append(f"'{name}' was already added upstream ({diff.upstream_ref})")
    mine = _words(text)
    for change in diff.newer_changes:
        theirs = _words(change.text)
        shared = mine & theirs
        if len(shared) >= OVERLAP_MIN_SHARED and len(shared) / max(1, min(len(mine), len(theirs))) >= OVERLAP_MIN_SHARE:
            out.warnings.append(f"similar to upstream change {change.version} ({change.pointer}): "
                                f"{change.text[:160]} [shared words: {', '.join(sorted(shared)[:8])}]")
    return out
