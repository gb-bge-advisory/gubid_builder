import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from gubid import textchange, textconvert, textform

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

entry main
"""


@unittest.skipUnless(CC and AR, "C toolchain required")
class TextFormTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.program = build_gubid(Path(temporary.name, "tool"), cc=CC, ar=AR)

    def run_built(self, workspace):
        output = Path(workspace.directory, "out")
        if output.exists():
            shutil.rmtree(output)
        return workspace.run_program("program", [])

    def test_program_written_as_text_then_changed_in_place(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, self.program)
            workspace.gubid("store-init", "program")
            batch = textform.parse(PROGRAM)
            workspace.apply("program", batch)
            self.assertEqual(self.run_built(workspace), "11")

            # The converter writes the batch back as a text with the same meaning.
            workspace.gubid("store-init", "copy")
            workspace.apply("copy", textform.parse(textconvert.render(batch)))
            self.assertEqual(workspace.run_program("copy", []), "11")

            store = Path(directory, "program")
            program = textchange.Program.read(self.program, store)
            main = next(node for node, text in program.intentions.items()
                        if text == "Run." and program.is_function(node))
            shown = textchange.shown(self.program, store, main)
            self.assertIn("int64 = 10", shown)
            # The inner function reads `base`, so it is rewritten with its maker.
            textchange.apply(store, shown.replace("int64 = 10", "int64 = 40"), tool=self.program)
            self.assertEqual(self.run_built(workspace), "41")
            self.assertIn("int64 = 40", textchange.shown(self.program, store, main))
            with self.assertRaisesRegex(ValueError, "line 2: unknown"):
                textchange.apply(store, f"f{main}\n    nothing(1)\n", tool=self.program)


if __name__ == "__main__":
    unittest.main()
