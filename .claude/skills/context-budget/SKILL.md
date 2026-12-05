---
name: context-budget
description: Use when the session feels slow or long, or before a big task, to see what is using context and what to cut.
---
# Context budget

1. Run /context to see usage by category (system, memory files, tools/MCP, messages).
2. Report a short table: category | approx tokens | action.
3. Usual cuts:
   - Memory files too big: each rule file over ~40 lines -> shorten; move detail into a skill (loaded only when needed).
   - MCP servers/tools this slice doesn't use -> disable them.
   - Large outputs in history -> /compact with a focused instruction.
   - Whole files being read -> use grep and line ranges.
4. Targets: always-loaded memory (CLAUDE.md + rules) under ~3k tokens; start each slice under 30% context.
5. Name the single biggest saving first.
