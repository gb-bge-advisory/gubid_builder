"""gubid build --library and library-build must agree with Python, and refuse what it refuses."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from gubid.build import build, build_library
from gubid.example import create_consumer_example, create_library_example
from gubid.library import export_function, set_library_id
from gubid.native_build import build_gubid
from gubid.spec import NodeKind as K, RESERVED_NODE_ID_MAX
import test_library_dependencies as dependencies
from test_bytes import GraphBuilder
from test_views import AR, CC, ENVIRONMENT


@unittest.skipUnless(CC and AR, "C toolchain required")
class LinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.program = build_gubid(Path(temporary.name, "tool"), cc=CC, ar=AR)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "build"
        self.base = RESERVED_NODE_ID_MAX + 1

    def library(self, database, name, linkage="static", libraries=()):
        _, _, _, manifest = build_library(database, name, cc=CC, ar=AR, output_root=self.output,
                                          linkage=linkage, libraries=libraries)
        return manifest

    def store(self, database):
        directory = database.with_suffix(".store")
        if not directory.exists():
            subprocess.run([sys.executable, "-m", "gubid", "store-create", str(database), str(directory)],
                           cwd=self.root, env=ENVIRONMENT, check=True, capture_output=True)
        return directory

    def link(self, database, name, *manifests, status=0):
        arguments = [str(self.program), "build", str(self.store(database)), "--name", name,
                     "--output", str(self.output), "--cc", CC]
        for manifest in manifests:
            arguments += ["--library", str(manifest)]
        done = subprocess.run(arguments, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(done.returncode, status, done.stderr)
        return done.stderr

    def gubid_library(self, database, name, linkage="static", libraries=(), status=0):
        arguments = [str(self.program), "library-build", str(self.store(database)), "--name", name,
                     "--link", linkage, "--output", str(self.output), "--cc", CC, "--ar", AR]
        for manifest in libraries:
            arguments += ["--library", str(manifest)]
        done = subprocess.run(arguments, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(done.returncode, status, done.stderr)
        return self.output / "compiled-data" / f"{name}.library.json" if status == 0 else done.stderr

    def assert_same_library(self, ours, theirs):
        """Compare a manifest and its header with Python's, apart from the build name."""
        def normalized(manifest):
            name = manifest.name.removesuffix(".library.json")
            text = manifest.read_text(encoding="utf-8").replace(name, "NAME")
            document = json.loads(text)
            if "dependencies" in document:
                document["dependencies"] = [
                    "/".join(Path(path).parts[-2:]) if "stdlib" in Path(path).parts
                    else Path(path).name.removeprefix("own-").removeprefix("py-")
                    for path in document["dependencies"]]
            header = manifest.parent.parent / "test-versions" / f"{name}.h"
            return document, header.read_text(encoding="utf-8").replace(name, "NAME")

        document, header = normalized(ours)
        expected, expected_header = normalized(theirs)
        self.assertEqual(document, expected)
        self.assertEqual(header, expected_header)

    def test_library_build_writes_what_python_writes_and_both_link_it(self):
        dependency, parent, caller = (
            dependencies.LibraryDependencyTests.library_with_caught_dependency_error(self))
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                child = self.gubid_library(dependency, f"own-child-{linkage}", linkage)
                self.assert_same_library(child, self.library(dependency, f"py-child-{linkage}", linkage))
                top = self.gubid_library(parent, f"own-parent-{linkage}", linkage, [child])
                self.assert_same_library(top, self.library(
                    parent, f"py-parent-{linkage}", linkage, [self.output / "compiled-data" /
                                                             f"py-child-{linkage}.library.json"]))
                self.link(caller, f"own-app-{linkage}", top)
                self.assertEqual(self.output_of(f"own-app-{linkage}"), "20\n")
                build(caller, f"py-app-{linkage}", cc=CC, ar=AR, output_root=self.output,
                      libraries=[top], linkage=linkage)
                self.assertEqual(self.output_of(f"py-app-{linkage}"), "20\n")
        self.assertIn("already exists", self.gubid_library(dependency, "own-child-static", status=1))
        self.assertIn("Missing library 5678", self.gubid_library(parent, "orphan", status=1))
        self.assertEqual(list((self.output / "test-versions").glob("*orphan*")), [])

    def test_library_build_compiles_the_standard_libraries_it_uses(self):
        library = self.root / "numeric.sqlite"
        graph = GraphBuilder(library)
        graph.entry(graph.call(1, [graph.new(K.INTEGER_CONSTANT, 3)], library_id=5))
        set_library_id(library, 1234)
        export_function(library, self.base, 77)
        caller = self.root / "caller.sqlite"
        create_consumer_example(caller, library_id=1234, external_id=77)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                # Each builds the standard libraries first once; the other must reuse them.
                if linkage == "static":
                    ours = self.gubid_library(library, f"own-{linkage}", linkage)
                    theirs = self.library(library, f"py-{linkage}", linkage)
                else:
                    theirs = self.library(library, f"py-{linkage}", linkage)
                    ours = self.gubid_library(library, f"own-{linkage}", linkage)
                self.assert_same_library(ours, theirs)
                self.link(caller, f"own-app-{linkage}", ours)
                self.assertEqual(self.output_of(f"own-app-{linkage}"), "1\n")
                build(caller, f"py-app-{linkage}", cc=CC, ar=AR, output_root=self.output,
                      libraries=[ours], linkage=linkage)
                self.assertEqual(self.output_of(f"py-app-{linkage}"), "1\n")

    def output_of(self, name):
        executable = self.output / "test-versions" / name
        if not executable.exists():
            executable = executable.with_suffix(".exe")
        return subprocess.run([str(executable)], capture_output=True, text=True, check=True).stdout

    def test_transitive_libraries_link_and_catch_a_typed_error(self):
        dependency, parent, caller = (
            dependencies.LibraryDependencyTests.library_with_caught_dependency_error(self))
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                child = self.library(dependency, f"child-{linkage}", linkage)
                top = self.library(parent, f"parent-{linkage}", linkage, [child])
                self.link(caller, f"app-{linkage}", top)
                self.assertEqual(self.output_of(f"app-{linkage}"), "20\n")
                self.assertIn("Missing library 5678",
                              self.link(caller, f"unbuilt-{linkage}", self.without_export(child, top), status=1))

    def without_export(self, child, top):
        document = json.loads(child.read_text())
        document["exports"] = [78]
        child.write_text(json.dumps(document))
        return top

    def test_standard_libraries_of_a_library_are_linked_and_cleaned_up(self):
        library = self.root / "numeric.sqlite"
        graph = GraphBuilder(library)
        graph.entry(graph.call(1, [graph.new(K.INTEGER_CONSTANT, 3)], library_id=5))
        set_library_id(library, 1234)
        export_function(library, self.base, 77)
        caller = self.root / "caller.sqlite"
        create_consumer_example(caller, library_id=1234, external_id=77)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                manifest = self.library(library, f"numeric-{linkage}", linkage)
                self.link(caller, f"app-{linkage}", manifest)
                self.assertEqual(self.output_of(f"app-{linkage}"), "1\n")
                source = (self.output / "compiled-data" / f"app-{linkage}.c").read_text()
                self.assertIn("gubid_numeric_buffer_cleanup();", source)

    def test_incomplete_and_incompatible_libraries_are_refused(self):
        library, caller = self.root / "library.sqlite", self.root / "consumer.sqlite"
        create_library_example(library, library_id=1234, external_id=77)
        create_consumer_example(caller, library_id=1234, external_id=77)
        manifest = self.library(library, "lib")
        self.link(caller, "good", manifest)
        self.assertEqual(self.output_of("good"), "42\n")
        self.assertIn("Missing library 1234", self.link(caller, "none", status=1))

        document = json.loads(manifest.read_text())
        document["signatures"] = {"77": {"parameters": ["int64"], "result": "int64"}}
        document["abi"] = "gubid-int64-v2"
        manifest.write_text(json.dumps(document))
        self.assertIn("gubid: ", self.link(caller, "mismatch", manifest, status=1))

        self.assertIn("gubid: ", self.link(caller, "absent", self.root / "none.json", status=1))
        dependency, parent, top_caller = (
            dependencies.LibraryDependencyTests.library_with_caught_dependency_error(self))
        child = self.library(dependency, "cycle-child")
        top = self.library(parent, "cycle-parent", libraries=[child])
        document = json.loads(child.read_text())
        document["dependencies"] = [top.name]
        child.write_text(json.dumps(document))
        self.assertIn("Cyclic library dependencies", self.link(top_caller, "looped", top, status=1))
        for name in ("none", "mismatch", "absent", "looped"):
            self.assertEqual(list((self.output / "test-versions").glob(f"{name}*")), [])


if __name__ == "__main__":
    unittest.main()
