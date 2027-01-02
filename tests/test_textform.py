from pathlib import Path
import re
import shutil
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import AR, CC, Workspace

PROGRAM = """program
std say = 84:3
std show = 84:6 ("Number.") -> "Text."
type action = fn() -> int64  # Give a number.

fn main  # Run.
    out int64  # Status.
    let base: int64 = 10  # Base.
    fn add_one  # Add one to the base.
        out int64  # Sum.
        return add(base, 1)
    let act: action = &add_one  # Adder.
    say(show(invoke(act)))
    return 0

fn twice  # Double.
    in x: int64  # Value.
    out int64  # Twice.
    return add(x, x)

entry main
"""


ROUND_TRIP = """program
std say = 84:3
std show = 84:6 ("Number.") -> "Text."
type numbers = list[int64]  # Numbers.
type action = fn() -> int64  # Give a number.

fn run  # Call an action through a closure.
    in first: action  # Action.
    out int64  # Its result and the count of numbers.
    let values: numbers = new numbers()  # Seen.
    numbers.push(values, 1)
    fn again  # Call the captured action.
        out int64  # Result.
        return add(first(), numbers.length(values))
    let act: action = &again  # Closure.
    return invoke(act)

fn main  # Run.
    out int64  # Status.
    fn seven  # Seven.
        out int64  # Seven.
        return 7
    say(show(run(&seven)))
    return 0

entry main
"""


@unittest.skipUnless(CC and AR, "C toolchain required")
class TextFormTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.program = build_gubid(Path(temporary.name, "tool"), cc=CC, ar=AR)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Workspace(temporary.name, self.program)
        self.workspace.gubid("store-init", "program")

    def text_apply(self, source, *options, check=True):
        Path(self.workspace.directory, "source.gub").write_text(source, encoding="utf-8")
        return self.workspace.gubid("text-apply", "program", "source.gub", *options, check=check)

    def run_built(self):
        shutil.rmtree(Path(self.workspace.directory, "out"), ignore_errors=True)
        return self.workspace.run_program("program", [])

    def function(self, intention):
        listing = self.workspace.gubid("functions", "program").stdout
        line = next(line for line in listing.splitlines() if line.endswith(f"# {intention}"))
        return line.split()[0]

    def shown(self, function):
        return self.workspace.gubid("function-show", "program", function[1:]).stdout

    def test_program_written_as_text_then_changed_in_place(self):
        self.text_apply(PROGRAM)
        self.assertEqual(self.run_built(), "11")

        main = self.function("Run.")
        changed = self.shown(main).replace("int64 = 10", "int64 = 40")
        self.text_apply(changed, "--preview")
        self.assertIn("int64 = 10", self.shown(main))
        # Windows editors end lines with CR LF.
        self.text_apply(changed.replace("\n", "\r\n"), "--preview")
        # The inner function reads `base`, so it is rewritten with its maker.
        self.text_apply(changed)
        self.assertEqual(self.run_built(), "41")
        self.assertIn("int64 = 40", self.shown(main))

        failed = self.text_apply(f"{main}\n    nothing(1)\n", check=False)
        self.assertEqual(failed.returncode, 2)
        self.assertIn("line 2: unknown function 'nothing'", failed.stderr)

    def test_rendered_text_rebuilds_the_same_program(self):
        self.text_apply(ROUND_TRIP)
        self.assertEqual(self.run_built(), "8")
        rendered = self.workspace.gubid("text-render", "program").stdout

        self.workspace.gubid("store-init", "copy")
        Path(self.workspace.directory, "copy.gub").write_text(rendered, encoding="utf-8")
        self.workspace.gubid("text-apply", "copy", "copy.gub")
        self.assertEqual(self.workspace.gubid("text-render", "copy").stdout, rendered)
        shutil.rmtree(Path(self.workspace.directory, "out"), ignore_errors=True)
        self.assertEqual(self.workspace.run_program("copy", []), "8")

    def test_for_loops_round_trip_and_add(self):
        self.text_apply("type words = list[text]  # Captions.\n"
                        "type ages = map[text, int64]  # Ages.\n\n"
                        "fn main  # Loop.\n    out int64  # Status.\n    let total: int64 = 0  # Sum.\n"
                        "    for i in range(3):  # Numbers.\n        total = add(total, i)\n"
                        "    for i in range(5, 8):  # More.\n        if equal(i, 6):\n"
                        "            continue\n        total = add(total, i)\n"
                        "    let items: words = new words()  # Items.\n    words.push(items, \"a\")\n"
                        "    words.push(items, \"b\")\n    let joined: text = \"\"  # Joined.\n"
                        "    for w in items:  # Word.\n        joined = add(joined, w)\n"
                        "    let table: ages = new ages()  # Table.\n    ages.set(table, \"x\", 1)\n"
                        "    ages.set(table, \"y\", 2)\n    ages.set(table, \"z\", 9)\n"
                        "    for k in table:  # Key.\n        joined = add(joined, k)\n"
                        "        total = add(total, ages.get(table, k))\n        if equal(k, \"y\"):\n"
                        "            break\n    print(add(int_to_text(total), joined))\n"
                        "    return 0\n\nentry main\n")
        self.assertEqual(self.run_built(), "18abxy")
        main = self.function("Loop.")
        shown = self.shown(main)
        self.assertRegex(shown, r"for v\d+ in range\(0, 3\):  # Numbers\.")
        self.assertRegex(shown, r"for v\d+ in v\d+:  # Word\.")
        self.assertNotIn("while ", shown)

        rendered = self.workspace.gubid("text-render", "program").stdout
        self.workspace.gubid("store-init", "copy")
        Path(self.workspace.directory, "copy.gub").write_text(rendered, encoding="utf-8")
        self.workspace.gubid("text-apply", "copy", "copy.gub")
        self.assertEqual(self.workspace.gubid("text-render", "copy").stdout, rendered)

        # `add BLOCK at 0` goes before the first written statement of the loop.
        ids = self.workspace.gubid("function-show", "program", main[1:], "--ids").stdout
        lines = ids.splitlines()
        first = next(i for i, line in enumerate(lines) if "for v" in line)
        block = lines[first + 1].split("# block ")[1]
        variable = lines[first].split("for ")[1].split()[0]
        self.workspace.gubid("add", "program", block, f"print(int_to_text({variable}))", "--at", "0")
        self.assertEqual(self.run_built(), "01218abxy")
        self.assertIn(f"for {variable} in range(", self.shown(main))

    def test_local_lists_and_maps_are_released_unless_kept_elsewhere(self):
        self.text_apply("type words = list[text]  # Words.\ntype counts = map[text, int64]  # Counts.\n"
                        "type groups = list[words]  # Groups.\n\n"
                        "fn local_only  # Nothing leaves.\n    out int64  # Size.\n"
                        "    let parts: words = words.split(\"a,b,a\", \",\")  # Parts.\n"
                        "    let seen: counts = new counts()  # Seen.\n    for p in parts:  # Part.\n"
                        "        counts.set(seen, p, 1)\n    return counts.length(seen)\n\n"
                        "fn keep  # Stored through a second name.\n    in all: groups  # Receiver.\n"
                        "    out int64  # Status.\n    let made: words = new words()  # Made.\n"
                        "    let other: words = made  # Second name.\n    words.push(made, \"k\")\n"
                        "    groups.push(all, other)\n    return 0\n\n"
                        "fn give  # Returned.\n    out words  # List.\n    let made: words = new words()  # Made.\n"
                        "    words.push(made, \"r\")\n    return made\n\n"
                        "fn main  # Run.\n    out int64  # Status.\n    let all: groups = new groups()  # All.\n"
                        "    keep(all)\n    let back: words = give()  # Back.\n"
                        "    let first: words = groups.get(all, 0)  # Kept.\n"
                        "    print(add(add(words.get(first, 0), words.get(back, 0)), int_to_text(local_only())))\n"
                        "    return 0\n\nentry main\n")
        self.assertEqual(self.run_built(), "kr2")
        code = Path(self.workspace.directory, "out", "compiled-data", "program.c").read_text()
        released = [line.strip() for line in code.splitlines() if "_release(gubid_auto_" in line]
        self.assertTrue(any("gubid_map_release" in line for line in released))
        # Only the split list and the map of `local_only`.
        self.assertEqual(len({line.split(".store")[0] for line in released}), 2)

    def test_change_function_with_owned_list(self):
        self.text_apply("program\nstd say = 84:3\nstd show = 84:6 (\"Number.\") -> \"Text.\"\n"
                        "type numbers = list[int64]  # Numbers.\n\n"
                        "fn main  # Run.\n    out int64  # Status.\n    let total: int64 = 0  # Total.\n"
                        "    owned values: numbers:\n        numbers.push(values, 4)\n"
                        "        numbers.push(values, 5)\n        total = numbers.length(values)\n"
                        "    say(show(total))\n    return 0\n\nentry main\n")
        self.assertEqual(self.run_built(), "2")
        main = self.function("Run.")
        shown = self.shown(main)
        self.assertIn("scope:", shown)
        self.text_apply(shown.replace(", 5)", ", 5)\n" + " " * 12 + "list_push("
                                      + shown.split("list_push(")[1].split(",")[0] + ", 6)", 1))
        self.assertEqual(self.run_built(), "3")

    def test_signature_change_and_deletion(self):
        self.text_apply(PROGRAM)
        main, twice = self.function("Run."), self.function("Double.")
        inner = self.function("Add one to the base.")
        # The new body no longer declares `base`, so the function reading it goes too.
        self.text_apply(f"{main}\n    out int64  # Status.\n    L84:3(L84:6(7))\n    return 0\n\n"
                        f"delete {inner}\ndelete {twice}\n")
        self.assertEqual(self.run_built(), "7")
        self.assertNotIn("# Double.", self.workspace.gubid("functions", "program").stdout)

    def test_linear_authoring(self):
        # Sections come back to a marked place or to a function, in any order.
        self.text_apply("""program
fn main  # Run.
    out int64  # Status.
    let total: int64 = 0  # Sum.
    for n in range(4):  # Number.
        here body
    here report
    return 0

more report
    print(int_to_text(total))

fn bump  # Add the bonus.
    in value: int64  # Value.
    in bonus: int64  # Bonus.
    out int64  # Sum.
    return add(value, 1)

more body
    total = add(total, bump(n, 9))

more main
    print(".")

entry main
""")
        self.assertEqual(self.run_built(), "10.")

        main, bump = self.function("Run."), self.function("Add the bonus.")
        ids = self.workspace.gubid("function-show", "program", main[1:], "--ids").stdout
        block = re.search(r"# block (\d+)", ids).group(1)
        total = re.search(r"let (v\d+): int64", ids).group(1)
        dot = re.search(r'print\("\."@.*\[(\d+) at', ids).group(1)
        bonus = re.findall(r"in  (p\d+)", self.shown(bump))
        if not bonus:
            bonus = re.findall(r"in  (p\d+)", self.workspace.gubid("function-show", "program", bump[1:],
                                                                 "--ids").stdout)
        # Several edits of one block, numbered as listed; names are shared between them.
        self.text_apply(f"""add {block} at 1
    let scale: int64 = 10  # Scale.
remove {dot}
add {block} at 2
    {total} = multiply({total}, scale)
add {block} at 0
    print("go ")
parameter {bump} remove {bonus[1]}
""")
        self.assertEqual(self.run_built(), "go 100")
        self.assertIn(f"{bump}(", self.shown(main))
        self.workspace.gubid("check", "program")

        # Steps by statement need only the plain listing.
        shown = self.shown(main)
        loop = re.search(r"for v\d+ in range.*\[(\d+)\]", shown).group(1)
        start = re.search(r'print\("go "\).*\[(\d+)\]', shown).group(1)
        self.text_apply(f"""after {start}
    print("now ")
into {loop}
    {total} = add({total}, 1)
before {start}
    print("> ")
""")
        self.assertEqual(self.run_built(), "> go now 140")
        for source, message in (("more nowhere\n    print(\".\")\n", "has no `here` line"),
                                (f"add {block}\n    here gone\n", "write `more gone`"),
                                (f"parameter {bump} remove {bonus[0]}\n", "still used in the body")):
            self.assertIn(message, self.text_apply(source, check=False).stderr)

    def test_standard_helpers_are_added_once(self):
        self.text_apply("""program
std say = 84:3

fn main  # Run.
    out int64  # Status.
    let line: text = trim("  gubid is data \\n")  # Text.
    say(line)
    say(substring(line, find(line, "is"), 2))
    let flags: int64 = add(multiply(starts_with(line, "gu"), 100), multiply(ends_with(line, "ta"), 10))  # Tests.
    say(int_to_text(add(flags, add(find(line, "zz"), text_length(line)))))
    say(int_to_text(add(min(7, 3), multiply(max(7, 3), 10))))
    return 0

entry main
""")
        self.assertEqual(self.run_built(), "gubid is datais12273")
        main = self.function("Run.")
        self.text_apply(f"""add {re.search(r"# block (\d+)", self.workspace.gubid(
            "function-show", "program", main[1:], "--ids").stdout).group(1)} at 0
    print(trim(" again "))
    print(int_to_text(min(2, 9)))
""")
        self.assertTrue(self.run_built().startswith("again2gubid"))
        listing = self.workspace.gubid("functions", "program").stdout
        self.assertEqual(listing.count("Standard helper: a text without surrounding spaces"), 1)
        self.assertEqual(listing.count("Standard helper: the smaller of two integers"), 1)

    def test_result_type_step(self):
        self.text_apply("""program

fn size  # Give a size.
    out int64  # Size.
    return 3

fn main  # Run.
    out int64  # Status.
    size()
    return 0

entry main
""")
        size = self.function("Give a size.")
        returned = re.search(r"return 3.*\[(\d+)\]", self.shown(size)).group(1)
        self.text_apply(f'result {size} text  # Size as text.\nvalue {returned} "three"\n')
        self.assertIn('return "three"', self.shown(size))
        self.assertIn("out text  # Size as text.", self.shown(size))
        self.workspace.gubid("check", "program")

    def test_parameter_field_and_value_steps(self):
        self.text_apply("""program
type item = record  # One item.
    name: int64  # Code.

fn weigh  # Weigh one.
    in count: int64  # Count.
    out int64  # Weight.
    return count

fn main  # Run.
    out int64  # Status.
    let first: item = new item(1)  # One.
    let total: int64 = weigh(first.name)  # Sum.
    total = add(total, weigh(2))
    print(int_to_text(total))
    return 0

entry main
""")
        self.assertEqual(self.run_built(), "3")
        main, weigh = self.function("Run."), self.function("Weigh one.")

        def statement(pattern):
            return re.search(pattern + r".*\[(\d+)\]", self.shown(main)).group(1)

        total = re.search(r"let (v\d+): int64", self.shown(main)).group(1)
        count = re.search(r"in  (p\d+)", self.workspace.gubid("function-show", "program", weigh[1:],
                                                             "--ids").stdout).group(1)
        kind = re.search(r"aggregate(\d+)\(", self.shown(main)).group(1)
        # One text adds a parameter, a variable it needs, a field, and rewrites a call.
        self.text_apply(f"""parameter {weigh} factor: int64 = extra  # Multiplier.
before {statement("let " + total)}
    let extra: int64 = 10  # Extra.
replace {statement(total + " = ")}
    {total} = add({total}, {weigh}(2, 100))
field type{kind}.size: int64 = 7  # Size.
""")
        self.assertEqual(self.run_built(), "3")
        extra = re.search(r"let (v\d+): int64 = 10", self.shown(main)).group(1)
        # New values for a let, an assignment and a return, then the parameter goes again.
        self.text_apply(f"""value {statement("let " + total)} 50
value {statement(total + " = ")} add({total}, {weigh}(3, {extra}))
value {statement("return 0")} 0
""")
        self.assertEqual(self.run_built(), "53")
        self.assertRegex(self.shown(main), r"\(1@\d+, 7@\d+\)|\(1, 7\)")  # `new` got the field.
        added = re.findall(r"in  (p\d+)", self.shown(weigh))
        self.assertEqual(len(added), 2)
        self.text_apply(f"parameter {weigh} remove {added[1]}\n")
        self.assertEqual(self.run_built(), "53")
        self.assertIn(count, self.shown(weigh))
        failed = self.text_apply(f"value {statement('print')} 1\n", check=False)
        self.assertIn("write value STATEMENT", failed.stderr)
        failed = self.text_apply(f"replace {statement(total + ' = ')}\n    {total} = {weigh}(1, 2)\n", check=False)
        self.assertIn("takes 1 values, not 2", failed.stderr)

    def test_step_commands(self):
        self.text_apply(PROGRAM)
        main = self.function("Run.")
        gubid = self.workspace.gubid

        def ids():
            return gubid("function-show", "program", main[1:], "--ids").stdout

        block = re.search(r"# block (\d+)", ids()).group(1)
        base = re.search(r"let (v\d+): int64", ids()).group(1)
        used = re.search(rf"let {base}: .*\[(\d+) at", ids()).group(1)
        refused = gubid("remove", "program", used, check=False)
        self.assertIn("is used by node", refused.stderr)

        # Without --at a statement goes before the final return.
        gubid("add", "program", block, f"L84:3(L84:6({base}))")
        self.assertEqual(self.run_built(), "1110")
        # --at moves the later statements; a function stands for its body block.
        gubid("add", "program", main[1:], "let first: int64 = 1", "First.", "--at", "0")
        self.assertIn("# First.", ids())
        first = re.search(r"\[(\d+) at 0\]", ids()).group(1)
        gubid("remove", "program", first)
        self.assertNotIn("# First.", ids())
        self.assertEqual(self.run_built(), "1110")

        self.assertIn(base, gubid("flow", "program", base).stdout)
        created = gubid("create", "program", "Halve.", "--in", "int64", "Number.",
                        "--out", "int64", "Half.").stdout
        halve = re.search(r'"created": (\d+)', created).group(1)
        number = re.search(r'"created\.a0": (\d+)', created).group(1)
        gubid("add", "program", halve, f"return divide(p{number}, 2)")
        gubid("add", "program", block, f"L84:3(L84:6(f{halve}(8)))")
        self.assertEqual(self.run_built(), "11104")
        self.assertIn("# Halve.", gubid("calls", "program", main).stdout)
        gubid("check", "program")

    def test_condition_replace_parameter_and_text_order(self):
        self.text_apply("""program
fn pick  # Pick.
    in number: int64  # Number.
    out int64  # Same number.
    if greater(number, 3):
        print("yes")
    print(".")
    return number

fn main  # Run.
    out int64  # Status.
    print(int_to_text(pick(5)))
    return 0

entry main
""")
        gubid = self.workspace.gubid
        pick, main = self.function("Pick."), self.function("Run.")

        def ids(function=pick):
            return gubid("function-show", "program", function[1:], "--ids").stdout

        number = re.search(r"in  (p\d+)", ids()).group(1)
        branch = re.search(r"if greater.*\[(\d+) at", ids()).group(1)
        dot = re.search(r'print\("\."@.*\[(\d+) at', ids()).group(1)
        returned = re.search(r"return .*\[(\d+) at", ids()).group(1)
        # Several statements in one step, a new parameter and its use in the same text.
        self.text_apply(f"""parameter {pick} limit: int64 = int64_maximum()  # Largest number.
condition {branch} and(less(limit, {number}), less("a", "b"))
replace {dot}
    print("!")
    print("?")
""")
        self.assertEqual(self.run_built(), "!?5")
        self.assertIn(f"[{branch} at", ids())
        self.assertIn(f"[{returned} at", ids())
        self.assertIn(f"{pick}(5, 9223372036854775807)", self.shown(main))
        gubid("check", "program")

        refused = self.text_apply(f"condition {returned} 1\n", check=False)
        self.assertIn("write condition STATEMENT value", refused.stderr)

    def test_standard_names_and_text_operators(self):
        self.text_apply("""program
fn same  # Whether the text is top.
    in name: text  # Name.
    out int64  # 1 or 0.
    return equal(name, "top")

fn main  # Greet.
    out int64  # Status.
    let who: text = add(add("to", "p"), "")  # Who.
    print(add(who, int_to_text(same(who))))
    print(int_to_text(byte_length(to_bytes(who))))
    return 0

entry main
""")
        self.assertEqual(self.run_built(), "top13")
        gubid = self.workspace.gubid
        shown = gubid("function-show", "program", self.function("Greet.")[1:]).stdout
        self.assertIn('add(add("to", "p"), "")', shown)
        self.assertIn("print(add(v", shown)
        rendered = gubid("text-render", "program").stdout
        self.assertIn('equal(p1, "top")', rendered)
        gubid("store-init", "again")
        Path(self.workspace.directory, "again.gub").write_text(rendered, encoding="utf-8")
        gubid("text-apply", "again", "again.gub")
        self.assertEqual(gubid("text-render", "again").stdout, rendered)

    def test_field_assignment_and_abs(self):
        self.text_apply("""program
type rec = record  # Pair.
    a: int64  # Count.
    b: text  # Label.

fn main  # Run.
    out int64  # Status.
    let r: rec = new rec(1, "x")  # Pair.
    r.a = add(r.a, abs(subtract(0, 3)))
    r.b = add(r.b, "y")
    print(add(int_to_text(r.a), r.b))
    print(float_to_text(abs(subtract_float64(1.5, 3.0))))
    return 0

entry main
""")
        self.assertEqual(self.run_built(), "4xy1.5")

    def test_outline_find_and_uses(self):
        self.text_apply(PROGRAM)
        main, twice = self.function("Run."), self.function("Double.")
        outline = self.workspace.gubid("outline", "program").stdout
        self.assertIn(f"{twice}  # Double.", outline)
        self.assertIn(f"entry {main}", outline)
        self.assertIn("# Adder.", self.workspace.gubid("find", "program", "adder").stdout)
        self.assertIn(main, self.workspace.gubid("uses", "program", "L84:3").stdout)
        self.assertEqual(self.workspace.gubid("function-show", "program", twice).stdout,
                         self.shown(twice))

    def test_replace_function_and_add_record_field(self):
        self.text_apply("program\nstd say = 84:3\nstd show = 84:6 (\"Number.\") -> \"Text.\"\n"
                        "type point = record  # A point.\n    x: int64  # Across.\n\n"
                        "fn main  # Run.\n    out int64  # Status.\n"
                        "    let p: point = new point(3)  # Origin.\n"
                        "    say(show(p.x))\n    return 0\n\nentry main\n")
        main = self.function("Run.")
        listing = self.workspace.gubid("outline", "program").stdout
        name = listing.split()[1]
        extended = (f"type {name} = record  # A point.\n    x: int64  # Across.\n"
                    "    y: int64  # Down.\n")
        failed = self.text_apply(extended, check=False)
        self.assertIn(f"{main} makes a {name}", failed.stderr)
        self.text_apply(extended + f"\nfn {main}  # Run.\n    out int64  # Status.\n"
                        f"    let p: {name} = new {name}(3, 4)  # Origin.\n"
                        "    L84:3(L84:6(add(p.x, p.y)))\n    return 0\n")
        self.assertEqual(self.run_built(), "7")
        self.assertEqual(self.workspace.gubid("functions", "program").stdout.count("# Run."), 1)

    def test_nested_closure_stored_list_type_and_owned_value(self):
        self.text_apply("program\nstd say = 84:3\nstd show = 84:6 (\"Number.\") -> \"Text.\"\n"
                        "type words = list[text]  # Words.\ntype getter = fn() -> int64  # Number.\n\n"
                        "fn main  # Run.\n    out int64  # Status.\n    if 1:\n"
                        "        fn seven  # Seven.\n            out int64  # Seven.\n"
                        "            return 7\n"
                        "        say(show(invoke(&seven:getter)))\n    return 0\n\nentry main\n")
        main = self.function("Run.")
        self.assertIn("# Seven.", self.workspace.gubid("function-show", "program").stdout)
        words = self.workspace.gubid("outline", "program").stdout.split()[1]
        self.text_apply(f"{main}\n    out int64  # Status.\n"
                        f"    owned w: {words} = {words}.split(\"a,b\", \",\"):  # Words.\n"
                        f"        L84:3(L84:6({words}.length(w)))\n    return 0\n")
        self.assertEqual(self.run_built(), "2")


if __name__ == "__main__":
    unittest.main()
