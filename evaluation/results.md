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

## Round 3 (three models, 2026-12-29)

Same tasks and program. As the user asked, three different models were used,
one of them small. The program and the eight documents are those of round 2.

| Model | Explain | Fix | restock | count_low | Intention gaps | Tool calls (own estimate) |
|---|---|---|---|---|---|---|
| claude-sonnet-5.6 | correct | pass | pass | pass | 0 | ~20 |
| gpt-6.1-sol | correct | pass | pass | pass | 0 | ~16 |
| claude-haiku-4.5 (small) | mostly correct | pass | pass | pass | 0 | ~40 |

The small model completed every change correctly. Its explanation named the
wrong error for a duplicate item ID. It needed about twice as many tool calls.

### Obstacles reported

| Obstacle | Reported by | Status |
|---|---|---|
| Possible errors of each export and import are not listed; one explanation got an error wrong because of it. | all three | fixed: `raises:` in `function-show` |
| `checked_call` on `int64` handles failed with `Type node 120 does not exist`. | sonnet, gpt | fixed: clearer message and guide |
| Linked documents missing from the kit. | sonnet, gpt | fixed: `evaluation/README.md` copies them |
| Commands had no help text; `graph-apply --help` listed no operations. | sonnet | fixed |
| Compile errors do not name the batch operation that caused them. | sonnet | open |
| No "insert before statement"; block positions are hard to see. | sonnet, haiku | open |
| No helper command to call an export. | sonnet | open |
| Record layouts are offset arithmetic that must be traced by hand. | gpt, haiku | open |
| The guide was not enough on parameters against variables, function fields, type IDs and `call` against `checked_call`. | haiku | open |

## Round 4 (using a library without its source, 2026-12-29)

[library-task.md](library-task.md): write a program that uses a packaged
inventory library through its manifest only. Same three models as round 3.

| Model | Result (expected 37011) | Caught the right error | Tool calls (own estimate) |
|---|---|---|---|
| claude-sonnet-5.6 | pass | yes, after probing | ~17 |
| gpt-6.1-sol | pass | yes, after probing | ~12 |
| claude-haiku-4.5 (small) | pass | yes, after probing | ~55 |

All three built a working program without source. The expected "already
exists" is not what the library raises for a duplicate (it raises "bounds"),
and nothing they were given said so.

| Obstacle | Reported by | Status |
|---|---|---|
| A library's errors are not published; the header's list of codes reads as if all apply. | all three | fixed: `errors` in the manifest, `raises` in `library-info`, "May raise" per export in the header |
| The guide does not show how to catch an error. | all three | fixed: "Handle an error" in the guide |
| `try_statement` needs `finally` and its built-ins added by hand. | all three | fixed: both automatic |
| The guide said `library-build` where a program needs `build`. | found while checking | fixed |
| `build` has no `--output`. | sonnet, gpt | fixed |
| Intentions.md still denied library-to-library dependencies. | sonnet | fixed |
| A library's handle cannot be probed or a failure located without reading generated C. | sonnet, haiku | open |
| Catch types must be numbers, not names. | haiku | open |
