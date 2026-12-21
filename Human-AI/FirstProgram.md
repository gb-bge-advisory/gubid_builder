# First executable program: decisions and proposed path

The agreed first milestone is a small integer program; functions for reading
and writing text files come afterwards. The answers below informed the initial
C backend; [IntegerSubset.md](IntegerSubset.md) documents what is implemented.

## Initial behavior

**Proposal:** One executable entry function with no arguments returns one
signed 64-bit integer. Its body returns the result of an `Add` call on two
integer constants. The tool reports the integer separately from its own
success/failure status; it is not truncated to an operating-system exit code.

**Questions:** Is signed 64-bit the right first type? Should overflow trap,
wrap, or use another rule? Should the entry result be exposed this way?

**Answer:** Yes 64-bit is good. Overflow must generate error raising. Do the best you think abot the rest.

## Function result and node graph

The user confirmed that a call has exactly two children: its function and its
argument list. How to represent values produced by that call, and how the
return ghost function transfers control, remain open. A call may refer to a
shared function definition instead of containing a copy; exact edge roles,
node kinds and argument order must be specified.

**Proposal:** Treat the call node itself as a value-producing expression;
calling a return ghost exits its containing function with the supplied value.
Use ordered argument edges and distinguish containment from references.

**Questions:** Is that result model acceptable? How should multi-return
functions be represented later?

**Answer:** Yes a call node is a value-producing expression. The return ghost method check the type return and is a way to say what will be retrun.
don't see it as a "yield" mthode, it is exactly waht a aretrun statment is in classic langage: It stop the function execution and state the return value.
You can add a muli-return function type (and all types associated) that takes a "yield" ghost function in addition with the ones of ta function.

## Execution strategy

1. **Reference interpreter first:** simplest way to verify graph semantics;
   not itself an optimizing compiler.
2. **Generate portable C first:** native toolchains optimize it; requires
   careful definition of integer overflow, ABI, platform toolchain and
   generated-code safety.
3. **Use a compiler framework:** direct IR and optimization; introduces a
   larger dependency and packaging/license review.

**Proposal:** Implement a small reference interpreter after the semantics and
node registry are agreed, then evaluate a native compiler backend against the
optimization goal. It must not be presented as the final toolchain.

**Answer / preferred strategy:**
ok with 1 but the target is 2, if you can go directly to 2 do it.

## Registry and built-ins

**Question:** Can we assign provisional IDs to the minimal node kinds and
integer/Add built-ins once the above grammar is written, with an explicit
version and a reserved range to be decided? Or should we agree exact protected
ranges first?

**Answer:**
Yes assign provisional IDs