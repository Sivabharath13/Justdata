# Performance and token budget

Model choice
- haiku: finding files, simple renames, reading logs, writing DEVLOG entries.
- sonnet: default for coding, tests and reviews.
- opus: architecture decisions, the method validator's statistics logic, bugs that survived 2 attempts.

Context
- Read docs/code-structure.md first, then open only the files the task needs.
- Use grep/glob to find code instead of opening files to look around.
- Work on one slice at a time. Don't load other slices' code.
- Show only the summary or failing part of long outputs.
- Never read data files in full: head -20 or the stored profile.
- /compact at step boundaries (strategic-compact skill). /clear when switching to an unrelated slice.

App performance
- Bulk-insert uploads in chunks of 1,000 rows (or LOAD DATA LOCAL INFILE).
- Never load a full dataset into PHP memory. Python reads files over 100 MB in chunks.
- Index foreign keys and status columns. Cache profiles; re-profile only when data changes.
- Long work goes to the job queue, never inside a web request.
