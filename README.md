# GUBID builder

An early exploration of GUBID, a machine-authored programming language whose
programs are stored in a database. The requirements are unfinished.

- [Requirements](Requirements/MainRequirement.md)
- [Questions and proposals](Human-AI/Questions.md)
- [Initial architecture](Human-AI/Architecture.md)
- [Implementation plan](Human-AI/ImplementationPlan.md)
- [First program decisions](Human-AI/FirstProgram.md)
- [Memory-model options](Human-AI/MemoryModels.md)
- [Specialized memory design](Human-AI/MemoryArchitecture.md)
- [Error-handling options](Human-AI/ErrorHandling.md)
- [Implemented integer subset](Human-AI/IntegerSubset.md)
- [Language knowledge graph](knowledge/language-graph.json)
- [Agent skill](.github/skills/gubid/SKILL.md)

The experimental Python/SQLite helper creates and structurally checks a code
database, and emits C99 for a narrow integer subset. It is not a full language
compiler or validator. With Python 3 and a C99 compiler installed:

```sh
python3 -m gubid example example.sqlite
python3 -m gubid validate example.sqlite --profile executable
python3 -m gubid compile-c example.sqlite > example.c
cc -std=c99 -O2 example.c -o example
./example
python3 -m unittest discover -s tests
```

On Windows, use `python` or the `py -3` launcher instead of `python3` if needed.
The example prints `42`. Existing prototype version-1 and version-2 databases can be upgraded with
`python3 -m gubid migrate example.sqlite`; back up valuable files first.