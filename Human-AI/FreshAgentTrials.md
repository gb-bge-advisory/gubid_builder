# Testing GUBID with fresh agents

The target of GUBID is that an AI with no prior knowledge writes and changes
programs in it well. The tests cannot show that. A fresh agent can: it knows
nothing of the project, so what it stumbles on is what the toolkit or its
documentation lacks. Run a trial after a feature that authors will use, and
whenever no more urgent work is waiting.

## Write a trial (most common)

1. Build the release archive from the committed state and unpack it into a new
   folder outside the repository (`N` is the trial number):

   ```sh
   python3 scripts/package_release.py --output /tmp/evalN/dist
   mkdir /tmp/evalN/work && tar -xzf /tmp/evalN/dist/*.tar.gz -C /tmp/evalN/work
   ```

2. Start one new agent with no earlier context (in Copilot CLI: the `task` tool,
   agent type `general-purpose`) and give it the prompt below. Do not add hints
   about GUBID or about what you expect to fail.
3. Check what it reports against the archive: reproduce each problem, and read
   what the documentation really says. An agent can be wrong.
4. Fix confirmed problems in the documentation, a library or the tool, costliest
   first, each with a focused test. Larger ones become roadmap items or a
   question for the user.
5. Add a row to [Progress.md](Progress.md): the task, the number of tool calls,
   what the agent found and what was fixed. This table is the trial history.

### Prompt

```text
You are testing how well an AI can use GUBID, a language you have never seen.
Work only inside /tmp/evalN/work. It contains an unpacked release archive; read
its SKILL.md first. A C compiler is installed. Do not read anything outside
this folder and do not use the web.

Task: <a concrete program with behaviour you can check>. Verify it with
`gubid test` and by running it. Stop after about 60 tool calls.

Report honestly: does it work; how many tool calls; and a numbered list of
problems (missing or wrong documentation, confusing errors, missing features,
guesses you had to make), each with the exact error message and the smallest
reproduction, ordered by the time it cost you. Do not praise the toolkit.
```

### Choosing the task

- Make each task harder than the last and aim it at what was shipped since the
  previous trial; repeating a solved task finds nothing.
- Ask for a realistic program (input, output, errors), usually with a library of
  its own and the shipped ones, not for a list of features to exercise.
- Vary the kind of work: writing, **changing a stored program without its
  batch**, using a packaged library without its source, fixing a seeded defect.
  Changing and understanding matter as much as writing.
- Now and then use a different or small model (the `task` tool's `model`
  parameter, when the user allows it): small models fail on unclear errors and
  long documents.

Signs of progress are fewer tool calls for comparable work, no crash and no
reading of generated C. A single run is an indication, not a measurement.

## Graded trial (explain, fix, extend)

[evaluation/](../evaluation/README.md) has a fixed program with a seeded defect,
prompts for the Python toolkit, automatic grading and the results of earlier
rounds. Use it to compare rounds or models.

## Comparison with Python (2027-01-02)

One fresh agent per language wrote a bank ledger program from the same
specification, then a second task changed it in place; a hidden script checked
the output. GUBID passed as many checks as Python (11/11, then 19/19) but the
change took about three times the calls and time, mostly because no command
could change an `if` condition, replace a statement, add several statements or
gaps are in [AutopilotRoadmap.md](AutopilotRoadmap.md).

## Second comparison: writing linearly (2027-01-03)

A warehouse order processor with a change request (restock, shipping fee, a new
discount tier, a new error checked first), 36 hidden checks, one fresh agent per
language. The agent was asked to write in the order it read the requirement and
to report what hindered it.

| | GUBID | Python |
| --- | --- | --- |
| Write: checks passed | 36/36 | 36/36 |
| Write: tool calls, lines, failed applies | 26, 175, 0 | 5, 101, 0 |
| Change in place: checks passed | 36/36 | 36/36 |
| Change: tool calls, failed applies | 22, 3 | 9, 0 |

The change was much easier than in the first comparison (about 55 calls and 12
errors). All three failures came from one step: `parameter` did not combine with
other steps of the same text (a new call with the new argument was refused, the
passed value did not see a new variable, a rewritten call lost its argument).
Fixed afterwards, with `value` and `field` steps and a clearer message for a
wrong number of values. Other wishes: keep variable names between edits, add a
`catch` to a `try`, extract an expression into a variable, run a program with
input in one command, point runtime errors to the statement, and text helpers
(`trim`, substring).
