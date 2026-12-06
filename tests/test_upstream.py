"""Upstream novelty check: names that already exist are rejected, similar newer changes are flagged."""

from evobench.m2_opportunity.upstream import ChangeEntry, UpstreamDiff, check_idea


def _diff():
    return UpstreamDiff(
        base_commit="0" * 40, upstream_ref="refs/heads/main", upstream_commit="1" * 40,
        new_public_names=["Duration"], new_objects=["demo.types:Duration"],
        newer_changes=[ChangeEntry(version="2.0", pointer="CHANGES.md:5",
                                   text="Add a Duration type that parses durations such as 1h30m into seconds.")],
    )


def test_existing_names_are_rejected(fake):
    res = check_idea(_diff(), fake, "Add a percent type.", ["demo.NUMBER", "demo.types.Duration", "demo.Percent"])
    assert res.problems == [
        "'demo.NUMBER' already exists in the pinned version",
        "'demo.types.Duration' was already added upstream (refs/heads/main)",
    ]


def test_similar_upstream_change_is_flagged(fake):
    res = check_idea(_diff(), fake, "A type that parses durations like 1h30m and returns seconds.", ["demo.Span"])
    assert res.problems == [] and len(res.warnings) == 1
    assert "similar to upstream change 2.0 (CHANGES.md:5)" in res.warnings[0]
    unrelated = check_idea(_diff(), fake, "Print rows of data as an aligned text table.", ["demo.table"])
    assert unrelated.problems == [] and unrelated.warnings == []
