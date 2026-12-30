# Questions and proposals

The requirements are unfinished. Proposals below are starting points, not
decisions. Please write answers in the answer sections; unanswered questions
must not be treated as approved.

## 1. Product and first milestone

**Question:** What should the first useful end-to-end program do, and should
the first deliverable execute code or only create and inspect code databases?

**Proposal:** Start with a small integer program that returns a result, after
the structural model and references are agreed. Keep the current database
prototype explicitly non-executing.

**Answer:** OK, then we will do function to manage read and write text files.

## 2. Database and interchange

**Question:** Must the code database be a particular engine? How should code
be exchanged, versioned in Git, and merged by concurrent agents?

**Proposal:** Use SQLite for the first local prototype because it is portable
and requires no database server. Define a deterministic export/import format
and conflict-aware merge later; do not treat a binary database as an adequate
merge strategy.

**Answer:** OK with your proposal. Don't loose time for conflict management.

## 3. IDs and built-ins

**Question:** What are the ID domain, allocation strategy, and protected
ranges for built-in types and functions? Are IDs stable across programs,
imports, and versions? Are built-ins stored in each database?

**Proposal:** Use positive integer node IDs and zero as the root-parent
sentinel in the prototype. Defer allocation, protected ranges, and built-in
number assignments until a versioned registry is specified.

**Answer:** OK wit proposal

## 4. Containment versus references

**Question:** A raw node has one parent, but a function or type can be used
many times. How should a call refer to an existing function, a variable use
refer to its definition, and a type occurrence refer to a built-in type?

**Proposal:** Keep `Parent` for ownership/order and add explicit, typed
reference edges between IDs. This would make the full program a graph while
its containment remains a tree or forest. The precise representation and
whether built-ins need stored nodes require agreement.

**Answer:** OK with proposal. I think the parent may have no more usage as the edges will do all the work. And the order should be in the edge as it will depend also on which "sub tree" we are.

## 5. Node kinds and schema evolution

**Question:** Which numeric node-kind IDs are stable, and how are their
allowed children, arity, ordering, and version changes specified?

**Proposal:** Maintain a versioned machine-readable kind registry and
validation rules. Do not assign kind IDs before the model is agreed.

**Answer:** ok with proposal

## 6. Roots, entry point, and libraries

**Question:** What top-level node kinds are allowed? Is an entry function
mandatory for libraries and incomplete drafts? Can a program have multiple
entry points or exported data?

**Proposal:** Support a nullable entry point while editing, check it before
building an executable, and keep exported functions explicit. Define separate
validation profiles for drafts, executables, and libraries.

**Answer:** ok with proposal

## 7. Ordering and activation

**Question:** Must sibling order values be unique? Are negative or fractional
values allowed? How does activation of a parent affect descendants and
references to them? Can inactive nodes have invalid structure?

**Proposal:** Use integer order values, permit gaps, and offer an atomic
renumbering helper once tie and concurrency behavior are settled. Do not infer
activation semantics in the structural prototype.

**Answer:** ok with proposal

## 8. Constants and basic types

**Question:** Which initial types and constant tables are required? What are
the integer widths, overflow behavior, float semantics, string encoding, date
representation, and treatment of null?

**Proposal:** Specify a small portable core first, with typed constant tables
keyed by raw node ID and explicit encoding and arithmetic rules.

**Answer:** ok with proposal

## 9. Variables, assignment, and scope

**Question:** Is a variable node a declaration, a reference, or both? How are
initialization, mutability, shadowing, lifetime, and scope determined? Can
assignment target arguments and structure fields?

**Proposal:** Distinguish declaration/definition from references and validate
scope and definite initialization before compilation.

**Answer:** ok with proposal

## 10. Arguments, returns, and function calls

**Question:** How are definition/value pairs represented without copying
definition nodes? Does a call have a return list, as one section suggests, or
only a function and argument list? How are multiple returns consumed?

**Proposal:** Use reference edges to definitions and specify an unambiguous
call/result model before building a compiler.

**Answer:** ok with proposal. A "function call" raw node has only 2 children, the function and the argument list

## 11. Ghost functions and control flow

**Question:** What is the exact control-flow effect of calling return, break,
or continue ghost functions? Where are they in scope? Does a return bypass
finally blocks, and are control-flow built-ins lazy?

**Proposal:** Model control-flow effects explicitly, enforce lexical scope,
and define lazy block/condition evaluation in the language specification.

**Answer:** ok with proposal

## 12. Errors and exceptions

**Question:** What can be thrown or caught? How are errors represented, and
what happens when a catch or finally block itself fails?

**Proposal:** Specify typed errors and unwinding semantics before implementing
`TryCatchFinally`.

**Answer:** ok with proposal, you can propose some type for raw node to define errors

## 13. Pointers and memory

**Question:** Are pointers raw or managed? What are their lifetime, aliasing,
nullability, arithmetic, ownership, and safety rules? How will they work on
WebAssembly?

**Proposal:** Defer pointer execution until an explicit, portable memory model
is decided; the structural design can still represent pointer-related nodes.

**Answer:** ok with proposal. You can start drafting several solutions for the memort model with pros and cons

## 14. Union and structure types

**Question:** Are unions tagged runtime values, compile-time alternatives, or
overload constraints? How are structure fields identified, laid out, and
accessed without names?

**Proposal:** Separate type-system alternatives from runtime representation
and define field identity and layout explicitly.

**Answer:** ok with proposal. For structure, you can see them as determined size lists with each element having a specific type. You call them by their "index" and create some built-in function that set and get values from structure....If it's not clear lets put it asside for now.

## 15. External integration

**Question:** What does the unfinished top-level `External` item mean? How are
foreign functions, libraries, dependencies, and ABI names represented while
GUBID entities have no names?

**Proposal:** Use IDs internally and explicitly defined external linkage
metadata only at boundaries, subject to your approval.

**Answer:** ok with proposal. The eternal part will be to use a library and link some functions to a "local" variable with its ID wihtin the code and not using the ID of the etenal ref

## 16. Helper, knowledge graph, and agent workflow

**Question:** What operations should the coding helper expose first? Should
the knowledge graph describe the language, each program, or both? What
permissions and audit history should agents have?

**Proposal:** Maintain a curated language knowledge graph now; later derive a
separate program graph from database snapshots. Start with read-only
inspection and validation, then add transactional edits and provenance.

**Answer:** ok with proposal

## 17. Portability, optimization, and licensing

**Question:** Which operating systems, architectures, and optimization goals
have priority? Are specific licenses or compiler backends acceptable? What
runtime dependencies may be distributed commercially?

**Proposal:** Target Linux, Windows, and macOS with a portable intermediate
representation; evaluate backends and every dependency's license before
adoption. Treat WebAssembly as a later target.

**Answer:** ok with proposal

## 18. Concurrency and trust

**Question:** Can multiple agents edit the same database simultaneously?
Should all code be considered untrusted, and what execution isolation and
resource limits are required?

**Proposal:** Use atomic transactions and validation; design explicit
concurrency and sandboxing policies before executing generated programs.

**Answer:** ok with proposal but don't loose time and don't ad complexity for concurrency management if it's complicated.

## 19. Self-hosting scope, library sharing and license (2026-12-29)

- Stage 3 (writing in GUBID): small complete slices, checked against Python.
  **Answer:** ok with proposal.
- Is full self-hosting needed for the first release? **Answer:** yes (A): the
  first release compiles and edits GUBID without Python. "You have time to do
  good since the beginning."
- GUBID language features to ease self-hosting: the user does not agree yet;
  the goal is that no names are needed. Explanation asked (open question).
- Two packages with different copies of a standard library. **Answer:** the
  program's own build of the standard library replaces the packaged copies.
- License: **Answer:** all rights reserved for now.

## 20. Compiler in GUBID, questions in advance (2026-12-29)

The user accepted all four proposals:

- Without Python in the first release: everything a GUBID programmer does
  (create, edit, read, compile, build and use libraries). Tests and project
  maintenance scripts may stay in Python.
- The generated C of the GUBID compiler is committed as the bootstrap seed.
- Once the compiler compiles itself, its source lives in a GUBID database with a
  committed JSON export. Ask again before removing the Python authoring script.
- The GUBID compiler compiles every database with the current rules and reports
  errors with the node ID and a short reason.

## 21. Scope without Python and the C compiler (user, 2026-12-29)

- First release, in GUBID: create a database, edit it (including exports,
  imports and graph batches), view functions, check and compile, build the
  executable or library. May stay in Python: recovery of a damaged database,
  migration, test and evaluation scripts, an agent help server if added.
- The user installs a C compiler for now. The long-term target is to be as
  professional as other languages that need one. When it is missing, the error
  must let an AI understand the problem and solve it itself.

## 22. Commands without Python (2026-12-29)

These defaults were applied first and then confirmed by the user's answers:

- One `gubid` executable with sub-commands, not one program per task.
- The same JSON graph batches, command names and printed results as the Python
  tool, so the agent guide and evaluations stay valid.
- First release: all the commands the agent guide uses to write and read a
  program; maintenance commands stay in Python.
- C compiler choice: `--cc`, else `GUBID_CC`, else the first of `cc`, `gcc`,
  `clang` on the PATH. If none works, list what was tried and how to install one
  on the current system.

## 23. JSON and graph batches without Python (user, 2026-12-29)

- Write a JSON reader **and writer** library in GUBID, not in C. It covers all
  the common features of a JSON library, not only what the tools need today.
- First release `graph-apply` in GUBID: the operations described in
  `AuthoringGuide.md`, including inline expressions, with the same checks and
  errors naming the operation. Rarer operations are refused with a clear message
  until a real program needs them.
- First release read commands in GUBID: `function-show`, the list of functions
  with intentions, and `check`. Search, dependency views and intention gaps
  come afterwards.

## 24. JSON library and first release (user, 2026-12-29)

- Numbers: add a floating-point type to the language (a future task, scheduled
  in [AutopilotRoadmap.md](AutopilotRoadmap.md); until then the JSON library
  keeps each number as text).
- The JSON library has one source: merged into the `gubid` program and also
  built as a normal user library, not a numbered standard library.
- The JSON feature list as proposed: read, write, navigate, create and change.
- First release: the `gubid` executables as CI artifacts, `bootstrap/`, the
  standard libraries and the agent guide. The user decides when to publish and
  the version number.
- Python stays in the repository for tests, recovery, migration and comparison;
  users do not need it.

## 25. Floating-point type (user, 2026-12-29)

- One type, `float64` (IEEE 754 double).
- Errors raise typed exceptions, as for int64: division by zero and a result
  that is infinite or not a number.
- Conversion between int64 and float64 is explicit; converting to int64 raises
  when the value does not fit.
- It comes before the first release.
- Afterwards, review what adding the type taught: helpers or language changes
  that would have made it better or faster go into the plan.

## 26. Float details, license and unimplemented functions (user, 2026-12-29)

Answers given in advance, for the tasks they concern.

- The first `float64` release also has trigonometry, exponential, logarithm and
  power, besides arithmetic, comparisons, conversions, square root and rounding.
- `float64` as text is the shortest text that reads back as the same value, the
  same on every platform.
- The license is Apache-2.0; add it before publishing release artifacts.
- `allow_unimplemented` comes to `gubid graph-apply` after the first release.

## 27. Publishing the first release (user, 2026-12-29)

Answers given in advance, for the release step.

- When everything passes, the assistant also creates the tag and the GitHub
  release.
- The first version is 0.1.0.
- One archive per system: the `gubid` executable, the standard libraries it
  needs, README, license and authoring guide. No C compiler.
- License Apache-2.0; the NOTICE names "The GUBID authors from BGE Advisory".
- 0.1.0 is published unsigned, with SHA-256 checksums and a README note on how
  to allow the program.

## 28. Release content for an AI (user, 2026-12-29)

The release includes a skill and/or all required documents, so that an AI can
code in GUBID without anything else.

- The skill is one `SKILL.md` with `name` and `description` front matter, plus
  the documents it refers to.
- Release archives cover Linux x86_64 and arm64, Windows x86_64, and macOS
  arm64 and x86_64.

## 29. Language upgrades and first release (user, 2026-12-29)

- Build the shared core before libraries: records, function values, a
  collections library, C bindings, then CLI, HTTP, numerics, threads and user
  interface libraries.
- 0.1.0 includes records, function values and the collections library. Ask the
  user before releasing; there is no hurry, and the release may wait for a more
  complete language. Put that question in `autopilot_piloting/questions/` a
  little before the release is ready; without an answer, keep developing and
  release later.
- No raw pointers and no classes.
- C libraries are reached only through GUBID libraries, made with a generic
  binding mechanism: the caller does not need to know that C is behind.
- The target program loads datasets from the internet, offers an interactive
  command-line interface with simple commands that show filtered data, and
  cross-joins data (no full SQL). Intermediate applications on the way are
  welcome.

## 30. Records, function values and collections (user, 2026-12-29)

- Existing databases keep working: records and function values are new node
  kinds only, and `aggregate_get`/`aggregate_set` by index stay.
- Lists and maps are handles, like buffers and files: copies of the value share
  the content, `release` frees it and use after release raises an error. Also
  provide two functions, one for lists and one for maps, that return a copy.
- Lists and maps are typed and checked at compile time. Their element types
  must later accept a `UnionedType` ([MainRequirement.md](../Requirements/MainRequirement.md)).
- Variants have named cases, and the compiler requires every case to be
  handled; optional values are one use of them.

## 31. Freeze Python; HTTPS (user, 2026-12-30)

- Freeze Python as soon as possible: first move the generator scripts and tests
  to `gubid`; after that each feature is written once, in GUBID. Mistakes are
  then caught by behaviour tests, not by comparing two compilers. Records were
  already done in both when the answer arrived, so the freeze comes before
  function values and collections ([PythonFreeze.md](PythonFreeze.md)).
- HTTPS may use `libcurl`, needed only to build programs that use HTTP.

## 32. After the switch (user, 2026-12-30)

- Remove the generator scripts at the switch; the Python compiler and
  `python -m gubid` stay, frozen, until 0.1.0.
- Keep the Windows validation script and add the `gubid` behaviour cases to it
  (they run through `tests/test_cases.py`).

## 33. Closures and collection contents (user, 2026-12-30)

- Function values may capture variables (closures). Named function values come
  first; closures are a later slice of [FunctionValues.md](FunctionValues.md).
- Lists and maps may contain integers, floats, booleans, text, bytes, records,
  variants, function values, lists and maps, not file or buffer handles.
- The list copy function makes a new outer list; inner lists and maps stay
  shared.
- Map keys are integers or text. The order of keys is unspecified: no program
  may depend on it, so it can change, for example for thread-safe maps.

## 34. Releasing closures; order of work (user, 2026-12-30)

- A closure is a handle, released explicitly; use after release raises an
  error. Consider a way of releasing that is easy for an AI to get right.
- Lists and maps come first, then closures.

## 35. Closure form; easy release; 0.1.0 (user, 2026-12-30)

- Closures are functions that read surrounding variables directly, not values
  that bind the first parameters of a function
  ([FunctionValues.md](FunctionValues.md#closures)).
- The `owned` builder is the easy way to release.
- No 0.1.0 release yet: it comes after the text functions and C bindings.

## 36. Text split and join (user, 2026-12-30)

- `split` and `join` are built-in list operations, not GUBID library functions
  ([Collections.md](Collections.md)).

## 37. C bindings (user, 2026-12-30)

- An exported function of a GUBID library declares the C function it calls; it
  is stored in the database with its intentions, and `library-build` writes the
  glue ([CBindings.md](CBindings.md)).
- First types: integers, floats, booleans, text, bytes and opaque handles; a C
  error is a return value raised as a GUBID exception. No structs, callbacks or
  raw pointers.
- Proven with SQLite and the C math library.

## 38. Threads, release and order of work (user, 2026-12-30)

- Threads offer `start`/`wait` and channels. A task function may capture only
  numbers, texts and records of them ([ThreadsDesign.md](ThreadsDesign.md)).
- No release, and do not ask about one until the user raises it.
- Order: threads, numerical array library, user interface (full-screen command
  line and window library), HTTP POST, headers and status, CSV separator
  detection and Latin-1, Unix-style options, compact `gubid.json`.

