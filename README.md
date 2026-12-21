# GUBID builder

An early exploration of GUBID, a machine-authored programming language whose
programs are stored in a database. The requirements are unfinished.

- [Requirements](Requirements/MainRequirement.md)
- [Questions and proposals](Human-AI/Questions.md)
- [Initial architecture](Human-AI/Architecture.md)
- [Implementation plan](Human-AI/ImplementationPlan.md)
- [Language knowledge graph](knowledge/language-graph.json)
- [Agent skill](.github/skills/gubid/SKILL.md)

The experimental Python/SQLite helper creates and structurally checks a code
database. It is not a compiler and cannot validate language semantics.
With Python 3 installed, from this directory run:

```sh
python3 -m gubid init example.sqlite
python3 -m gubid validate example.sqlite
python3 -m unittest discover -s tests
```

On Windows, use `python` or the `py -3` launcher instead of `python3` if needed.