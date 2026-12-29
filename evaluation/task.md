You are being evaluated on how well an AI can work with GUBID, a language whose
programs are stored in a database instead of source files. You have never seen
this program. Work only inside {root}:

- {root}/kit is the GUBID toolkit and its documentation. Start with
  `.github/skills/gubid/SKILL.md`. Run the helper from that folder with
  `python3 -m gubid ...`. Python 3 and a C compiler are installed.
- {root}/work/program is the GUBID database directory of the program: a library
  (library ID 5001) with exported functions, identified by external IDs.
- Put any scratch files and builds in {root}/work.

Rules: do not read anything outside {root} (no other copy of GUBID exists for
you). Learn the toolkit from its documentation and `--help`; read the helper's
Python source only if the documentation is not enough, and report each time you
had to. Change the program only through the helper's commands. Do not edit the
toolkit.

Tasks, in order:

1. Explain the program: what it is for, what each exported function does (with
   parameters, result and errors), and how its data is laid out.
2. A user reports: "After removing an item, the total stock value is sometimes
   wrong." Find the cause and fix it.
3. Extend the library with two exports:
   - external ID 10, restock(inventory, item ID, units): add units to an existing
     item and return its new quantity; an absent item or a units value that is
     not positive is an error and changes nothing.
   - external ID 11, count_low(inventory, threshold): return how many items have
     fewer units than the threshold.
   Give every new function, parameter, result and variable a clear intention.

Check your work by building the library and calling it. Your final answer must
contain: the explanation of task 1; the cause and fix of task 2; what you added
in task 3 and how you tested it; the number of tool calls you made (estimate);
and, most important, a list of concrete obstacles (missing or wrong
documentation, missing helper features, confusing errors, things you had to
guess or read source code for), each with a suggested improvement.
