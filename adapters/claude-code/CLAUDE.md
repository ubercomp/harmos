# Project instructions

Copy to a project root as `CLAUDE.md` when you want the rules scoped to one project
instead of installed for every project by `install.py`.

One import. The core page is the always-on part; the rest of the rules are read on
demand, and the skills point at them by name.

Replace `BUNDLE` below with the output of `harmos where`. An import needs a literal
path, which is why this file is a template and not a committed artifact. Running
`adapters/claude-code/install.py` avoids the question entirely by symlinking the core
page into the Claude configuration directory.

@BUNDLE/rules/00-core.md

## This project

Replace this section with the project's own facts: what it is for, its concepts, its
error kernel, its budget. Point at `docs/DESIGN.md` rather than repeating it, because
two copies of the description drift.

The gate:

```
harmos check
```
