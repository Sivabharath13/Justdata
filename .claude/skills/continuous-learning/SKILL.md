---
name: continuous-learning
description: Use at the end of a session or slice, or after a problem that took more than 2 attempts, to save the lesson so it never needs explaining again.
---
# Continuous learning

1. List what was learned that is NOT obvious from the code: gotchas, decisions, commands, patterns, my preferences.
2. Put each lesson in the right place:
   - Must always be followed -> one line in the matching .claude/rules/common/*.md (keep files small).
   - Repeatable procedure (e.g. "add a new analysis method", "add a chart type") -> new skill in .claude/skills/<name>/SKILL.md.
   - Project fact (paths, commands, structure) -> docs/code-structure.md.
   - One-off history -> DEVLOG.md only.
3. Show the proposed additions as a diff. Write them only after I approve.
4. Never duplicate: update an existing line instead of adding a new one.
