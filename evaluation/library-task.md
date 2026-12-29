You are being evaluated on how well an AI can use a GUBID library written by
someone else. GUBID is a language whose programs are stored in a database
instead of source files. Work only inside {root}:

- {root}/kit is the GUBID toolkit and its documentation. Start with
  `.github/skills/gubid/SKILL.md`. Run the helper from that folder with
  `python3 -m gubid ...`. Python 3 and a C compiler are installed.
- {root}/package is a compiled library you received: an inventory library. You
  have no source for it.
- Put your program and any scratch files and builds in {root}/work.

Rules: do not read anything outside {root} (no other copy of GUBID exists for
you). Learn the toolkit and the library from their documentation and `--help`;
read the helper's Python source only if the documentation is not enough, and
report each time you had to. Create and change the program only through the
helper's commands. Do not edit the toolkit or the package.

Task: create the GUBID database directory {root}/work/program holding a
program that uses the library to:

1. create an inventory for 10 items;
2. add item 1 (5 units, price 100), item 2 (2 units, price 50) and item 3
   (10 units, price 7);
3. add 4 units to item 2;
4. remove item 1;
5. try to add item 2 again, and handle the resulting error inside the program
   instead of letting it stop;
6. compute R = total stock value * 100 + (number of items with fewer than 8
   units) * 10 + (1 if step 5 raised an error, else 0);
7. release the inventory and make R the value of the program, so that running
   it prints R.

Give every function, parameter, result and variable a clear intention. Build
the program against the package and run it. Your final answer must contain: the
value printed; which error step 5 raises and how you knew; the number of tool
calls you made (estimate); and, most important, a list of concrete obstacles
(missing or wrong documentation, missing information about the library, missing
helper features, confusing errors, things you had to guess or read source code
for), each with a suggested improvement.
