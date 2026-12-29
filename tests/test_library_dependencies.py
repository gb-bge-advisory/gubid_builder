from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.build import build, build_library, package_library
from gubid.compiler import CompileError, compile_c
from gubid.example import create_consumer_example, create_library_example
from gubid.library import export_function, set_library_id
from gubid.spec import BUILTINS, NodeKind as K, RESERVED_NODE_ID_MAX
from test_bytes import GraphBuilder


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class LibraryDependencyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "build"
        self.base = RESERVED_NODE_ID_MAX + 1

    def library_with_caught_dependency_error(self):
        dependency = self.root / "dependency.sqlite"
        create_library_example(dependency, library_id=5678, external_id=77)
        throwing = self.base + 100
        with closing(sqlite3.connect(dependency)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (throwing, K.THROW), (BUILTINS["other_io_exception"], K.EXCEPTION_TYPE),
            ])
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                               (throwing, self.base + 13))
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(throwing, BUILTINS["other_io_exception"], 2, 0),
                 (throwing, BUILTINS["int64_type"], 2, 1)],
            )
        parent = self.root / "parent.sqlite"
        create_consumer_example(parent, library_id=5678, external_id=77)
        set_library_id(parent, 1234)
        export_function(parent, self.base, 77)
        attempt, catches, clause = range(self.base + 100, self.base + 103)
        with closing(sqlite3.connect(parent)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (attempt, K.TRY_CATCH_FINALLY), (catches, K.CATCH_LIST), (clause, K.CATCH),
                (BUILTINS["exception"], K.EXCEPTION_TYPE),
            ])
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                               (attempt, self.base + 13))
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(attempt, self.base + 21, 1, 0), (attempt, catches, 1, 1),
                 (attempt, self.base + 19, 1, 2), (catches, clause, 1, 0),
                 (clause, BUILTINS["exception"], 2, 0), (clause, self.base + 18, 1, 1)],
            )
        caller = self.root / "caller.sqlite"
        create_consumer_example(caller, library_id=1234, external_id=77)
        return dependency, parent, caller

    def test_transitive_static_and_shared_dependencies_catch_typed_error(self):
        dependency, parent, caller = self.library_with_caught_dependency_error()
        with self.assertRaisesRegex(ValueError, "Missing library 5678"):
            build_library(parent, "missing", cc=CC, ar=AR, output_root=self.output)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, _, _, child_manifest = build_library(
                    dependency, f"child-{linkage}", cc=CC, ar=AR,
                    output_root=self.output, linkage=linkage)
                _, _, _, parent_manifest = build_library(
                    parent, f"parent-{linkage}", cc=CC, ar=AR, output_root=self.output,
                    linkage=linkage, libraries=[child_manifest])
                document = json.loads(parent_manifest.read_text())
                self.assertEqual(document["requirements"][0]["library_id"], 5678)
                _, executable = build(caller, f"consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.output, libraries=[parent_manifest])
                result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                self.assertEqual(result.stdout, "20\n")
                child = json.loads(child_manifest.read_text())
                child["exports"] = [78]
                child_manifest.write_text(json.dumps(child))
                with self.assertRaisesRegex(ValueError, "Missing library 5678"):
                    build(caller, f"missing-child-{linkage}", cc=CC, ar=AR,
                          output_root=self.output, libraries=[parent_manifest])

    def test_transitive_standard_library_is_linked_and_cleaned_up(self):
        library = self.root / "numeric.sqlite"
        graph = GraphBuilder(library)
        size = graph.new(K.INTEGER_CONSTANT, 3)
        graph.entry(graph.call(1, [size], library_id=5))
        set_library_id(library, 1234)
        export_function(library, self.base, 77)
        caller = self.root / "caller.sqlite"
        create_consumer_example(caller, library_id=1234, external_id=77)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, _, archive, manifest = build_library(
                    library, f"numeric-{linkage}", cc=CC, ar=AR,
                    output_root=self.output, linkage=linkage)
                header = self.output / "test-versions" / f"numeric-{linkage}.h"
                subprocess.run([CC, "-std=c99", "-Wall", "-Werror", "-fsyntax-only", "-x", "c", str(header)],
                               check=True)
                if linkage == "shared":
                    # Loadable as built: the standard library sits beside it.
                    load = "import ctypes, sys; ctypes.CDLL(sys.argv[1])"
                    subprocess.run([sys.executable, "-c", load, str(archive)], check=True)
                source, executable = build(caller, f"numeric-app-{linkage}", cc=CC,
                                           output_root=self.output, libraries=[manifest])
                run = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                self.assertEqual(run.stdout, "1\n")
                self.assertIn("gubid_numeric_buffer_cleanup();", source.read_text())

    def test_a_packaged_library_works_without_its_sources_or_build_folder(self):
        dependency, parent, caller = self.library_with_caught_dependency_error()
        numeric = self.root / "numeric.sqlite"
        graph = GraphBuilder(numeric)
        graph.entry(graph.call(1, [graph.new(K.INTEGER_CONSTANT, 3)], library_id=5))
        set_library_id(numeric, 1234)
        export_function(numeric, self.base, 77)
        for name, linkage in (("chain", "shared"), ("chain", "static"),
                              ("native", "shared"), ("native", "static")):
            with self.subTest(name=name, linkage=linkage):
                author = self.root / f"author-{name}-{linkage}"
                if name == "chain":
                    _, _, _, child = build_library(dependency, "child", cc=CC, ar=AR,
                                                   output_root=author, linkage=linkage)
                    _, _, _, manifest = build_library(parent, "parent", cc=CC, ar=AR, output_root=author,
                                                      linkage=linkage, libraries=[child])
                else:
                    _, _, _, manifest = build_library(numeric, "parent", cc=CC, ar=AR,
                                                      output_root=author, linkage=linkage)
                packaged = package_library(manifest, self.root / "package")
                shutil.rmtree(author)
                received = self.root / f"received-{name}-{linkage}"
                (self.root / "package").rename(received)
                manifest = received / packaged.relative_to(self.root / "package")
                self.assertEqual([path for path in received.rglob("*")
                                  if path.suffix in (".sqlite", ".c", ".o")], [])
                self.assertEqual(len(list(received.rglob("parent.h"))), 1)
                if name == "native":
                    # The consumer's own standard library replaces the packaged copy.
                    copies = [path.parent / document["archive"]
                              for path in received.rglob("*.json")
                              for document in [json.loads(path.read_text())]
                              if document.get("library_id") == 5]
                    self.assertEqual(len(copies), 1)
                    copies[0].write_bytes(b"a copy from another toolchain")
                _, executable = build(caller, "app", cc=CC, ar=AR, libraries=[manifest],
                                      output_root=self.root / f"consumer-{name}-{linkage}")
                run = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                self.assertEqual(run.stdout, "20\n" if name == "chain" else "1\n")
                with self.assertRaisesRegex(ValueError, "already exists"):
                    package_library(manifest, received)

    def test_private_exception_identity_is_not_silently_exported(self):
        dependency, _, _ = self.library_with_caught_dependency_error()
        custom = self.base + 101
        with closing(sqlite3.connect(dependency)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (custom, K.EXCEPTION_TYPE))
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND position = 0",
                               (custom, self.base + 100))
        with self.assertRaisesRegex(CompileError, "User-defined exception identities"):
            build_library(dependency, "private-error", cc=CC, ar=AR, output_root=self.output)

    def test_dependency_cycles_and_shared_static_mixing_are_rejected(self):
        dependency, parent, caller = self.library_with_caught_dependency_error()
        _, _, _, child = build_library(dependency, "cycle-child", cc=CC, ar=AR,
                                       output_root=self.output, linkage="static")
        with self.assertRaisesRegex(ValueError, "require shared dependencies"):
            build_library(parent, "bad-mixed", cc=CC, ar=AR, output_root=self.output,
                          linkage="shared", libraries=[child])
        _, _, _, top = build_library(parent, "cycle-parent", cc=CC, ar=AR,
                                     output_root=self.output, libraries=[child])
        document = json.loads(child.read_text())
        document["dependencies"] = [top.name]
        child.write_text(json.dumps(document))
        with self.assertRaisesRegex(ValueError, "Cyclic library dependencies"):
            build(caller, "cycle-app", cc=CC, ar=AR, output_root=self.output, libraries=[top])

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_windows_shared_dependency_cross_build(self):
        dependency, parent, caller = self.library_with_caught_dependency_error()
        _, _, _, child = build_library(dependency, "win-child", cc=MINGW, ar=MINGW_AR,
                                       output_root=self.output, linkage="shared")
        _, _, _, top = build_library(parent, "win-parent", cc=MINGW, ar=MINGW_AR,
                                     output_root=self.output, linkage="shared", libraries=[child])
        _, executable = build(caller, "win-app", cc=MINGW, ar=MINGW_AR, windows=True,
                              output_root=self.output, libraries=[top])
        self.assertEqual(executable.read_bytes()[:2], b"MZ")


if __name__ == "__main__":
    unittest.main()
