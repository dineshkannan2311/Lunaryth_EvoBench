You maintain the task text (instruction.md) of a benchmark task for the open-source project {project}
({repository}, pinned commit {commit}). Independent checks found points where the text does not say clearly
what must happen. Your job: settle each point by STATING the needed fact precisely in the text.

# Rules

- Keep the same feature, the same title and the same public names. Do not change the meaning of anything that
  was already clear: two correct implementations already exist for the current text.
- Keep the existing numbered requirements in the same order with the same numbers (you may reword
  them). Do not add new requirements.
- CLARIFY, DO NOT INVENT. The two implementations were written from the current text. Never add an attribute, parameter,
  return value, message or behaviour that the current text does not already imply. When more than one reasonable
  reading exists, write that the point is not checked instead of picking one.
- For each point, choose the reading that the CURRENT behaviour of the project and the natural reading of the
  text support best, and that a careful developer would expect. Prefer stating "X stays exactly as before"
  where that settles it. If a point is out of scope, say so explicitly in the text ("... is not checked").
- Never mention tests, test names, file names with line numbers, or private names (starting with `_`).
- Keep the sections: title, intro paragraph, `## What to build` (numbered), `## Examples`, `## Notes`.

# Points to settle

{orders}

{how}

# The current task text (instruction.md)

{instruction}
