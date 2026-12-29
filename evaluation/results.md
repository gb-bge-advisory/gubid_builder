# AI authoring evaluation results

## Round 1 (baseline, 2026-12-29)

Three agents, the same default sub-agent model, each with the toolkit, eight
documents and a fresh database directory. Tasks: `task.md`.

| Agent | Explain | Fix | restock | count_low | Intention gaps | Tool calls (own estimate) | Time |
|---|---|---|---|---|---|---|---|
| 1 | correct | pass | pass | pass | 0 | ~45 | 173 s |
| 2 | correct | pass | pass | pass | 0 | ~45 | 176 s |
| 3 | correct | pass | pass | pass | 0 | ~45 | 156 s |

Explanations were graded by hand: purpose, all nine exports, errors and record
layout matched the program.

Limits of this result: one small program (nine exports, 24-byte records), one
model, one round.

### Obstacles reported

| Obstacle | Agents | Status |
|---|---|---|
| No readable view of a function; inspection JSON is tens of KB. All three wrote their own printer. | 3 | fixed: `function-show` |
| A shared library cannot be loaded as built: dependencies are in nested folders. | 3 | fixed: copied beside the library |
| `library-info` rejects a database directory. | 3 | fixed |
| Caller-visible error codes undocumented; overflow returns 1, its exception ID is 7. | 3 | fixed: documented |
| `graph-apply` says `Invalid graph batch fields` without naming the operation or field; `as` requirement undocumented. | 2 | fixed: errors name the operation and fields |
| No C header or calling guide; generated C was read instead. | 3 | fixed: generated header, `Libraries.md` |
| File open modes undocumented. | 2 | fixed: in the operation's intention |
| `--help` says "SQLite code database" where directories work. | 2 | fixed |
| The skill is about developing GUBID and links to documents a user does not have. | 3 | fixed: `AuthoringGuide.md`, which the skill points authors to |
| Builders: no return intention for `function`; `break`/`continue` intentions not set or flagged; `local` requires `value_as`. | 2 | fixed: `value_as` is optional. `function` already takes `result_intention` and `return_argument_intention`; `break`/`continue` ghosts need no intention |
| Authoring is verbose (one operation per constant or reference); record offsets are raw arithmetic. | 1 | verbosity fixed: inline expressions and `standard_function`; record offsets open |

## Round 2 (authoring guide added, 2026-12-29)

Same tasks, program, model and setup; the kit also has `AuthoringGuide.md`.

| Agent | Explain | Fix | restock | count_low | Intention gaps | Tool calls (own estimate) | Time |
|---|---|---|---|---|---|---|---|
| 1 | correct | pass | pass | pass | 0 | ~30 | 119 s |
| 2 | correct | pass | pass | pass | 0 | ~30 | 129 s |
| 3 | correct | pass | pass | pass | 0 | ~28 | 122 s |

About a quarter less time and a third fewer tool calls than round 1, and no
agent read helper source code. With one program and three runs per round, this
shows a direction, not a measured effect.

### Obstacles reported

| Obstacle | Agents | Status |
|---|---|---|
| `require` and `checked_call` fail on a program with an older language version, without saying what to do. | 3 | fixed: the batch upgrades the version |
| `throw` is missing from the authoring guide. | 3 | fixed |
| Builds are written under the current folder. | 3 | fixed: `library-build --output` |
| `graph-apply` prints every created node and edge. | 2 | fixed: `--brief` |
| Text parameters in the calling guide; helper caches inside the database folder unexplained. | 2 | fixed: documented |
| Possible errors of each export and import are not listed. | 3 | open |
| No "insert before statement" (needs `edges` and `shift_edges`). | 3 | open |
| No helper command to call an export. | 2 | open |
| `function-show` and `node-inspect` omit the language version, call type and kind names. | 1 | open |
| Record layouts are repeated offset arithmetic, which made the seeded bug easy. | 1 | open |
