# Plan: freeze Python

Decision of the user: [Questions.md](Questions.md) 31. Today every language
feature is written twice. After the freeze it is written once, in GUBID.

## What depends on Python today

- `scripts/generate_*.py` author every GUBID program: the `gubid` tool
  (`gubid/data/tools/gubid.json`) and its libraries (`gubid/data/stdlib`).
- The tests are Python and most author their programs with the Python helper.
- `gubid` cannot read or write the interchange JSON, so it cannot turn the
  committed programs into databases or save a changed one.

## Target

- The program databases are the source. Git holds them as interchange JSON.
- A change is a graph batch applied with `gubid graph-apply`, then exported.
- `bootstrap/` builds `gubid` with a C compiler; `gubid` rebuilds itself from
  the JSON and must reproduce the committed C.
- New behaviour is tested by cases run by `gubid`.
- Python (compiler, helper, generators) stays as it is at language version 26.
  It gets no new features.

## Slices

1. `gubid export DIRECTORY OUTPUT.json` and `gubid import DIRECTORY
   INPUT.json` (done). Export writes the same bytes as Python; import reads
   schema version 7 only and refuses invalid documents.
2. `gubid graph-apply` operation `replace_body` (done): it rewrites the body of
   a function in place, keeping its node ID, parameters and callers, so that
   changing a GUBID program costs about what editing a generator costs.
3. `gubid test` (done): each case is a batch and the expected output, exit
   status or refusal. `tests/cases` covers each language feature; programs that
   import user libraries are not covered yet.
4. The switch (done): the JSON programs are the source and the generators are
   removed (git keeps them). `scripts/make_bootstrap.py` builds `gubid` with
   `gubid` only; a test checks the fixed point, that the embedded native sources
   match their files, and the cases. Python tests of the libraries remain.
   Changing a program: [SessionGuide.md](SessionGuide.md#changing-a-gubid-program).

Then function values and collections are written once.

## Risk

The two compilers check each other today. After the switch a mistake is found
only by behaviour cases and by the compiler failing to reproduce itself.
