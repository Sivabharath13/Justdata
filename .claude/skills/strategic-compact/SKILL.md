---
name: strategic-compact
description: Use to decide when to run /compact or /clear. Compact between phases of work, never in the middle of a task.
---
# Strategic compact

Good moments to /compact:
- A step is committed and tests pass.
- The plan is approved and coding is about to start (keep the plan, drop the exploration).
- A long debugging session is solved (keep cause + fix).
- Context is over ~60% and you are at a step boundary.

Never compact:
- In the middle of editing several related files.
- While tests fail and the cause is unknown.
- Right before a commit (you lose the "why").

Before compacting, make sure PLAN.md checkboxes and DEVLOG.md are updated, so nothing important lives only in the chat.

Use a focused instruction:
/compact Keep: slice M11 plan, files changed, open issue (Welch t-test returns NaN on 1-row group). Drop: file listings, test output.

Use /clear, not /compact, when switching to an unrelated slice. CLAUDE.md, PLAN.md and DEVLOG.md bring the context back.
