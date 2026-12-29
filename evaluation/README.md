# AI authoring evaluation

Measures whether an AI that has only the GUBID toolkit and its documentation can
explain, fix and extend a program it has never seen.

| File | Role |
|---|---|
| `generate_inventory.py` | The program: a small inventory library with records, errors and save/load, with one deliberate defect. |
| `prepare.py` | Creates a fresh database directory for one agent. |
| `task.md` | The prompt given to each agent (`{root}` is its folder). |
| `grade.py` | Builds the agent's database and checks behaviour by calling it. |

One run, per agent (`ROOT` is a new folder outside this project):

```text
mkdir -p ROOT/kit/Human-AI ROOT/kit/.github/skills/gubid
cp -r gubid README.md ROOT/kit/
cp .github/skills/gubid/SKILL.md ROOT/kit/.github/skills/gubid/
cp Human-AI/{AuthoringGuide,Architecture,CodingHelper,Libraries,LibraryReference,DatabaseArchitecture,Intentions,ErrorHandling,IntegerSubset,HandleLibraryABI,MemoryArchitecture,FileIO,BinaryData}.md ROOT/kit/Human-AI/
PYTHONPATH=. python3 -m evaluation.prepare ROOT/work
# the agent works on task.md, then:
PYTHONPATH=. python3 evaluation/grade.py ROOT/work/program
```

Use three different models, at least one of them small.

`prepare.py DIRECTORY --solved` creates the reference solution, which must pass
every check; the unsolved program must fail `fix`, `restock` and `low_stock`.

Results are recorded in `results.md`.

Library use: `library-task.md` is a second prompt. Give the agent `ROOT/kit` and
`ROOT/package`, the `library-package` of the library built from
`prepare.py --solved`, and nothing of the library's source. The program must
print 37011.
