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
