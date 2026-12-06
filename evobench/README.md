# EvoBench code map (module layout, 2 Dec 2026)

The folders follow the blueprint diagram. "AI" marks an agent; everything else is plain code.

| Folder | Diagram module | Files |
|---|---|---|
| `shared/` | Used by every module | `config.py` settings + keys · `target.py` the click project · `textio.py` UTF-8/LF file io · `sandbox.py` Docker runs · `agent_runner.py` ask → check → re-ask engine · `llm/` AI plugs (gemini, claude, openai, deepseek, manual) + replay cache |
| `m1_reverse_engineering/` | 1. Reverse Engineering | `source.py` pinned copy · `preflight.py` baseline tests · `scanner.py` AST scan · `coverage_map.py` test map · `project_map.py` · `architecture.py` · `req_sources.py` · **AI** `analyst.py`, `reader.py` · `understand.py` runs the stage |
| `m2_opportunity/` | 2. Opportunity & Requirement Intelligence | `upstream.py` novelty check · **AI** `stakeholder.py` · `opportunity.py` gaps, scoring, selection |
| `m3_forward_engineering/` | 3. Forward Engineering | `workspace.py` private copy per role · `roles.py` rules + checks · **AI** `station.py` Developer, Alternative developer, Tester |
| `m4_verification/` | 4. Verification & Validation | `evaluate.py` compares answer keys · `probe_runner.py` · **AI** `mutation.py` (Mutator + code mutants) · `finalize.py` fail_to_pass / pass_to_pass |
| `m5_self_healing/` | Self-healing & retry loop | **AI** `repair.py` fault routing + Repair |
| `m6_package_and_judge/` | Output + Harbor judge | `package.py` task folder · `seal.py` MANIFEST.sha256 · `judge.py` Harbor nop/oracle · `templates/` |
| `cli.py` | Input / commands | the `evobench` command |

Each module keeps its AI prompts in its own `prompts/` folder.

## Old name → new name

| Old | New |
|---|---|
| `evobench.config`, `.target`, `.textio` | `evobench.shared.*` |
| `evobench.llm.*` | `evobench.shared.llm.*` |
| `evobench.repo.sandbox` | `evobench.shared.sandbox` |
| `evobench.agents.runner` | `evobench.shared.agent_runner` |
| `evobench.repo.{source,preflight,scanner,coverage_map,project_map,architecture,req_sources}`, `evobench.agents.{analyst,reader}`, `evobench.understand` | `evobench.m1_reverse_engineering.*` |
| `evobench.repo.upstream`, `evobench.agents.stakeholder`, `evobench.opportunity` | `evobench.m2_opportunity.*` |
| `evobench.build.{workspace,roles,station}` | `evobench.m3_forward_engineering.*` |
| `evobench.build.{evaluate,probe_runner,mutation}`, `evobench.factory.finalize` | `evobench.m4_verification.*` |
| `evobench.build.repair` | `evobench.m5_self_healing.repair` |
| `evobench.harbor.*` | `evobench.m6_package_and_judge.*` |

Backup of the old layout: `..\..\4_Archives\evobench-backup-before-module-layout`.
