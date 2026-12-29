from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from gubid.build import build, build_library
from gubid.compiler import CompileError, compile_c
from gubid.database import DEFAULT_LANGUAGE_VERSION, initialize
from gubid.example import (create_binary_example, create_consumer_example, create_example,
                           create_io_example, create_library_example)
from gubid.helper import apply_batch
from gubid.interchange import export_json, import_json
from gubid.library import bind_function, export_function, library_info, set_library_id
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from test_compiler_in_gubid import RECORD_LIBRARY


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.library = self.root / "library.sqlite"
        self.consumer = self.root / "consumer.sqlite"
        self.output = self.root / "build"
        create_library_example(self.library, library_id=1234, external_id=77)
        create_consumer_example(self.consumer, library_id=1234, external_id=77)

    def test_external_ids_are_distinct_from_local_ids_and_round_trip(self):
        lib = library_info(self.library)
        app = library_info(self.consumer)
        self.assertEqual(lib["library_id"], 1234)
        self.assertEqual(lib["exports"], [{"local_node_id": RESERVED_NODE_ID_MAX + 1,
                                           "external_id": 77}])
        self.assertEqual(app["imports"], [{"local_node_id": RESERVED_NODE_ID_MAX + 21,
                                            "library_id": 1234, "external_id": 77,
                                            "source": "external", "bundle_version": None}])
        copy = self.root / "copy.sqlite"
        snapshot = export_json(self.consumer)
        import_json(copy, snapshot)
        self.assertEqual(export_json(copy), snapshot)
        self.assertEqual(library_info(copy), app)
        self.assertEqual(compile_c(copy), compile_c(self.consumer))

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_library_build_and_consumer_link(self):
        _, obj, archive, manifest = build_library(
            self.library, "lib-v1", cc=CC, ar=AR, output_root=self.output
        )
        self.assertTrue(obj.is_file())
        self.assertTrue(archive.is_file())
        self.assertEqual(json.loads(manifest.read_text())["exports"], [77])
        _, executable = build(
            self.consumer, "app-v1", cc=CC, output_root=self.output, libraries=[manifest]
        )
        result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "42\n")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_imports_record_types_with_their_field_names(self):
        source = self.root / "records.sqlite"
        initialize(source)
        apply_batch(source, {"format": "gubid-graph-batch", "version": 1, "profile": "library",
                             "semantic": True, "operations": RECORD_LIBRARY})
        _, _, _, manifest = build_library(source, "records-v1", cc=CC, ar=AR, output_root=self.output)
        imports = [{"op": "library_function", "as": "boxed", "manifest": str(manifest), "external_id": 1,
                    "result_type_as": "box"},
                   {"op": "library_function", "as": "counted", "manifest": str(manifest), "external_id": 2,
                    "parameter_types_as": ["crate"]}]
        program = [
            {"op": "ensure_builtins", "ids": [BUILTINS["int64_type"], BUILTINS["text_type"],
                                              BUILTINS["aggregate_get"]]},
            *imports,
            {"op": "function", "as": "main", "body_as": "main_body", "return_as": "main_return",
             "return_argument_as": "main_result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "local", "as": "made", "type": "box", "block": "main_body", "position": 0,
             "initial": {"call": "boxed", "args": [{"text": "bolt"}, {"int": 5}]}},
            {"op": "aggregate_get", "as": "held", "value": {"var": "made"}, "index": "box.held"},
            {"op": "aggregate_get", "as": "count", "value": "held", "index": "box.held.count"},
            {"op": "return", "as": "give", "ghost": "main_return", "block": "main_body", "position": 1,
             "definition": "main_result",
             "value": {"add": ["count", {"call": "counted", "args": [{"var": "made"}]}]}},
            {"op": "entry", "node": "main"},
        ]
        consumer = self.root / "records-consumer.sqlite"
        initialize(consumer)
        aliases = apply_batch(consumer, {"format": "gubid-graph-batch", "version": 1, "profile": "executable",
                                         "semantic": True, "operations": program})["aliases"]
        # Both imports share the record types, and every level of fields is named.
        self.assertEqual(aliases["crate"], aliases["box"])
        self.assertEqual({"box.held", "box.held:type", "box.held.name", "box.held.count", "box.size"}
                         - set(aliases), set())
        _, executable = build(consumer, "records-app", cc=CC, output_root=self.output, libraries=[manifest])
        result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "17\n")

        # A later batch finds the same types instead of declaring others.
        again = apply_batch(consumer, {"format": "gubid-graph-batch", "version": 1, "operations": [
            {**imports[0], "as": "boxed_again"}]})["aliases"]
        self.assertEqual(again["box"], aliases["box"])
        with self.assertRaisesRegex(ValueError, "Only a record type"):
            apply_batch(consumer, {"format": "gubid-graph-batch", "version": 1, "operations": [
                {**imports[1], "result_type_as": "number"}]})

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_typed_library_arguments_and_signature_validation(self):
        base = RESERVED_NODE_ID_MAX + 1
        parameter, value = base + 400, base + 401
        with closing(sqlite3.connect(self.library)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (parameter, NodeKind.ARGUMENT_DEFINITION), (value, NodeKind.ARGUMENT_VALUE),
            ])
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(base + 4, parameter, 1, 0), (parameter, BUILTINS["int64_type"], 2, 0),
                 (value, parameter, 2, 0)],
            )
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                               (value, base + 13))
        proto, returns, result, arguments, local_parameter, argument = range(base + 400, base + 406)
        with closing(sqlite3.connect(self.consumer)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (proto, NodeKind.FUNCTION_PROTOTYPE), (returns, NodeKind.RETURN_DEFINITIONS_LIST),
                (result, NodeKind.RETURN_DEFINITION), (arguments, NodeKind.ARGUMENT_DEFINITIONS_LIST),
                (local_parameter, NodeKind.ARGUMENT_DEFINITION), (argument, NodeKind.ARGUMENT),
            ])
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(base + 20, proto, 1, 0), (proto, returns, 1, 0), (proto, arguments, 1, 1),
                 (returns, result, 1, 0), (result, BUILTINS["int64_type"], 2, 0),
                 (arguments, local_parameter, 1, 0), (local_parameter, BUILTINS["int64_type"], 2, 0),
                 (base + 22, argument, 1, 0), (argument, local_parameter, 2, 0),
                 (argument, base + 14, 1, 1)],
            )
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, _, _, manifest = build_library(
                    self.library, f"typed-{linkage}", cc=CC, ar=AR, output_root=self.output,
                    linkage=linkage,
                )
                document = json.loads(manifest.read_text())
                self.assertEqual(document["signatures"]["77"],
                                 {"parameters": ["int64"], "result": "int64"})
                _, executable = build(self.consumer, f"typed-app-{linkage}", cc=CC,
                                      output_root=self.output, libraries=[manifest])
                result_run = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                self.assertEqual(result_run.stdout, "42\n")
                document["signatures"]["77"]["parameters"] = []
                manifest.write_text(json.dumps(document))
                with self.assertRaisesRegex(ValueError, "Incompatible signature"):
                    build(self.consumer, f"mismatch-{linkage}", cc=CC,
                          output_root=self.output, libraries=[manifest])

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_text_and_bytes_cross_shared_library_boundary(self):
        base = RESERVED_NODE_ID_MAX + 1
        for type_name in ("text", "bytes"):
            with self.subTest(type=type_name):
                library = self.root / f"{type_name}-library.sqlite"
                consumer = self.root / f"{type_name}-consumer.sqlite"
                create_library_example(library, library_id=1234, external_id=77)
                type_id = BUILTINS[f"{type_name}_type"]
                parameter, value = base + 500, base + 501
                with closing(sqlite3.connect(library)) as connection, connection:
                    connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                        (type_id, NodeKind.BUILTIN_TYPE),
                        (parameter, NodeKind.ARGUMENT_DEFINITION), (value, NodeKind.ARGUMENT_VALUE),
                    ])
                    connection.execute(
                        "UPDATE edges SET target_id = ? WHERE source_id IN (?, ?) AND kind = 2",
                        (type_id, base + 3, base + 10),
                    )
                    connection.executemany(
                        "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                        [(base + 4, parameter, 1, 0), (parameter, type_id, 2, 0),
                         (value, parameter, 2, 0)],
                    )
                    connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                                       (value, base + 13))
                destination = self.root / "typed-text-output"
                if type_name == "text":
                    create_io_example(consumer, str(destination), text="hello é")
                else:
                    create_binary_example(consumer)
                local = base + 1000
                bind_function(consumer, local, 1234, 77)
                with closing(sqlite3.connect(consumer)) as connection, connection:
                    if type_name == "text":
                        input_expression = connection.execute(
                            "SELECT node_id FROM text_constants WHERE value = ?", ("hello é",)
                        ).fetchone()[0]
                        parent_arg = connection.execute(
                            "SELECT source_id FROM edges WHERE target_id = ? AND kind = 1",
                            (input_expression,),
                        ).fetchone()[0]
                    else:
                        reader_call = connection.execute(
                            "SELECT source_id FROM edges WHERE target_id = ? AND kind = 2",
                            (base + 150,),
                        ).fetchone()[0]
                        parent_arg = connection.execute(
                            "SELECT a.target_id FROM edges c JOIN edges a ON a.source_id = c.target_id "
                            "WHERE c.source_id = ? AND c.kind = 1 AND a.position = 0",
                            (reader_call,),
                        ).fetchone()[0]
                        input_expression = connection.execute(
                            "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1",
                            (parent_arg,),
                        ).fetchone()[0]
                    proto, returns, result, arguments, local_arg, call, call_args, arg = range(
                        base + 1100, base + 1108)
                    connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                        (proto, NodeKind.FUNCTION_PROTOTYPE), (returns, NodeKind.RETURN_DEFINITIONS_LIST),
                        (result, NodeKind.RETURN_DEFINITION), (arguments, NodeKind.ARGUMENT_DEFINITIONS_LIST),
                        (local_arg, NodeKind.ARGUMENT_DEFINITION), (call, NodeKind.FUNCTION_CALL),
                        (call_args, NodeKind.ARGUMENT_LIST), (arg, NodeKind.ARGUMENT),
                    ])
                    connection.execute(
                        "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                        (call, parent_arg),
                    )
                    connection.executemany(
                        "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                        [(local, proto, 1, 0), (proto, returns, 1, 0), (proto, arguments, 1, 1),
                         (returns, result, 1, 0), (result, type_id, 2, 0),
                         (arguments, local_arg, 1, 0), (local_arg, type_id, 2, 0),
                         (call, local, 2, 0), (call, call_args, 1, 1),
                         (call_args, arg, 1, 0), (arg, local_arg, 2, 0),
                         (arg, input_expression, 1, 1)],
                    )
                _, _, _, manifest = build_library(library, f"{type_name}-lib", cc=CC, ar=AR,
                                                   output_root=self.output, linkage="shared")
                _, executable = build(consumer, f"{type_name}-app", cc=CC, ar=AR,
                                      output_root=self.output, libraries=[manifest], linkage="shared")
                run = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                self.assertEqual(run.stdout, "0\n" if type_name == "text" else "305419896\n")
                if type_name == "text":
                    self.assertEqual(destination.read_text(encoding="utf-8"), "hello é")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_overflow_propagates_through_library_boundary(self):
        with closing(sqlite3.connect(self.library)) as connection, connection:
            connection.execute(
                "UPDATE integer_constants SET value = ? WHERE node_id = ?",
                (2**63 - 1, RESERVED_NODE_ID_MAX + 19),
            )
        _, _, _, manifest = build_library(
            self.library, "overflow-lib", cc=CC, ar=AR, output_root=self.output
        )
        _, executable = build(
            self.consumer, "overflow-app", cc=CC, output_root=self.output, libraries=[manifest]
        )
        result = subprocess.run([str(executable)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("int64 overflow", result.stderr)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_multiple_libraries_can_export_the_same_external_id(self):
        second = self.root / "library2.sqlite"
        create_library_example(second, library_id=5678, external_id=77)
        base = RESERVED_NODE_ID_MAX + 1
        local_id, call_id, argument_list = base + 23, base + 24, base + 25
        bind_function(self.consumer, local_id, 5678, 77)
        with closing(sqlite3.connect(self.consumer)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (call_id, NodeKind.FUNCTION_CALL), (argument_list, NodeKind.ARGUMENT_LIST),
            ])
            for source, target in (
                (base + 13, base + 14), (base + 16, base + 21), (base + 17, call_id)
            ):
                connection.execute(
                    "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                    (target, source),
                )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(call_id, local_id, 2, 0), (call_id, argument_list, 1, 1)],
            )
        _, _, _, first_manifest = build_library(
            self.library, "first", cc=CC, ar=AR, output_root=self.output
        )
        _, _, _, second_manifest = build_library(
            second, "second", cc=CC, ar=AR, output_root=self.output
        )
        _, executable = build(self.consumer, "two-libraries", cc=CC, output_root=self.output,
                              libraries=[first_manifest, second_manifest])
        result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "84\n")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_missing_duplicate_and_incompatible_libraries_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Missing library 1234 external function 77"):
            build(self.consumer, "missing", cc=CC, output_root=self.output)
        _, _, _, manifest = build_library(
            self.library, "lib-v1", cc=CC, ar=AR, output_root=self.output
        )
        with self.assertRaisesRegex(ValueError, "Duplicate library ID"):
            build(self.consumer, "duplicate", cc=CC, output_root=self.output,
                  libraries=[manifest, manifest])
        document = json.loads(manifest.read_text())
        document["exports"] = [78]
        manifest.write_text(json.dumps(document))
        with self.assertRaisesRegex(ValueError, "Missing library 1234 external function 77"):
            build(self.consumer, "wrong-export", cc=CC, output_root=self.output,
                  libraries=[manifest])
        document["target"] = "incompatible-target"
        manifest.write_text(json.dumps(document))
        with self.assertRaisesRegex(ValueError, "incompatible library manifest"):
            build(self.consumer, "wrong-target", cc=CC, output_root=self.output,
                  libraries=[manifest])

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_windows_library_and_consumer_link(self):
        _, _, _, manifest = build_library(
            self.library, "win-lib", cc=MINGW, ar=MINGW_AR, output_root=self.output
        )
        _, executable = build(
            self.consumer, "win-app", cc=MINGW, windows=True, output_root=self.output,
            libraries=[manifest],
        )
        data = executable.read_bytes()
        offset = struct.unpack_from("<I", data, 0x3C)[0]
        self.assertEqual(data[offset:offset + 4], b"PE\0\0")
        self.assertEqual(struct.unpack_from("<H", data, offset + 4)[0], 0x8664)

    def test_management_rejects_duplicate_or_reserved_local_ids(self):
        with self.assertRaises(ValueError):
            bind_function(self.consumer, 1, 1234, 77)
        with self.assertRaises(sqlite3.IntegrityError):
            bind_function(self.consumer, RESERVED_NODE_ID_MAX + 21, 1234, 77)
        self.assertEqual(len(library_info(self.consumer)["imports"]), 1)

    def test_preexisting_unbound_external_node_can_be_bound(self):
        local_id = RESERVED_NODE_ID_MAX + 100
        with closing(sqlite3.connect(self.consumer)) as connection, connection:
            connection.execute(
                "INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                (local_id, NodeKind.EXTERNAL_FUNCTION),
            )
        bind_function(self.consumer, local_id, 1234, 77)
        imports = library_info(self.consumer)["imports"]
        self.assertIn({"local_node_id": local_id, "library_id": 1234, "external_id": 77,
                       "source": "external", "bundle_version": None}, imports)
        with self.assertRaisesRegex(ValueError, "not an external-function node"):
            bind_function(self.consumer, RESERVED_NODE_ID_MAX + 1, 1234, 77)

    def test_management_cli_sets_and_inspects_bindings(self):
        path = self.root / "cli.sqlite"
        create_example(path)
        local_id = RESERVED_NODE_ID_MAX + 30
        commands = (
            ["library-id", str(path), "314"],
            ["library-export", str(path), str(RESERVED_NODE_ID_MAX + 1), "8"],
            ["library-bind", str(path), str(local_id), "1234", "77"],
            ["library-info", str(path)],
        )
        for args in commands:
            result = subprocess.run(
                [sys.executable, "-m", "gubid", *args],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
        info = json.loads(result.stdout)
        self.assertEqual(info["library_id"], 314)
        self.assertEqual(info["exports"][0]["external_id"], 8)
        self.assertEqual(info["imports"][0]["local_node_id"], local_id)

        store = self.root / "cli-store"
        for args in (["store-create", str(path), str(store)], ["library-info", str(store)]):
            result = subprocess.run([sys.executable, "-m", "gubid", *args],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), info)

    def test_library_requires_identity_and_public_external_id(self):
        draft = self.root / "draft.sqlite"
        create_example(draft)
        with self.assertRaisesRegex(ValueError, "Set the library ID"):
            export_function(draft, RESERVED_NODE_ID_MAX + 1, 5)
        set_library_id(draft, 999)
        with closing(sqlite3.connect(draft)) as connection, connection:
            connection.execute("INSERT INTO public_functions (node_id) VALUES (?)",
                               (RESERVED_NODE_ID_MAX + 1,))
        with self.assertRaisesRegex(CompileError, "no external ID"):
            build_library(draft, "incomplete", output_root=self.output)

    def test_unknown_language_version_cannot_be_bound(self):
        path = self.root / "unknown.sqlite"
        initialize(path)
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = NULL")
        with self.assertRaisesRegex(ValueError, "Unknown language version"):
            bind_function(path, RESERVED_NODE_ID_MAX + 1, 1, 1)
        self.assertEqual(library_info(path)["imports"], [])

    def test_old_language_program_is_supported_and_binding_upgrades_it(self):
        path = self.root / "old.sqlite"
        create_example(path)
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 1")
        self.assertIn("int main(void)", compile_c(path))
        bind_function(path, RESERVED_NODE_ID_MAX + 100, 1234, 77)
        self.assertEqual(library_info(path)["language_version"], DEFAULT_LANGUAGE_VERSION)

    def test_version4_database_migration_preserves_external_origin(self):
        with closing(sqlite3.connect(self.consumer)) as connection, connection:
            connection.execute("ALTER TABLE library_imports RENAME TO library_imports_v5")
            connection.execute(
                "CREATE TABLE library_imports (local_node_id INTEGER PRIMARY KEY, "
                "library_id INTEGER NOT NULL, external_id INTEGER NOT NULL)"
            )
            connection.execute(
                "INSERT INTO library_imports SELECT local_node_id, library_id, "
                "external_id FROM library_imports_v5"
            )
            connection.execute("DROP TABLE library_imports_v5")
            connection.execute("DROP TABLE text_constants")
            connection.execute("DROP TABLE bytes_constants")
            connection.execute("PRAGMA user_version = 4")
        from gubid.database import migrate
        self.assertTrue(migrate(self.consumer))
        binding = library_info(self.consumer)["imports"][0]
        self.assertEqual((binding["source"], binding["bundle_version"]), ("external", None))
        self.assertIn("gubid_lib_1234_fn_77", compile_c(self.consumer))

    def test_version4_json_import_preserves_external_origin(self):
        document = json.loads(export_json(self.consumer))
        document["schema_version"] = 4
        del document["text_constants"]
        del document["bytes_constants"]
        for binding in document["library_imports"]:
            del binding["source"]
            del binding["bundle_version"]
        copy = self.root / "v4-copy.sqlite"
        import_json(copy, json.dumps(document))
        binding = library_info(copy)["imports"][0]
        self.assertEqual((binding["source"], binding["bundle_version"]), ("external", None))

    def test_import_cannot_be_mislabeled_or_used_with_old_language_version(self):
        local_id = RESERVED_NODE_ID_MAX + 21
        with closing(sqlite3.connect(self.consumer)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 1")
        with self.assertRaisesRegex(CompileError, "require language registry version 2"):
            compile_c(self.consumer)
        with closing(sqlite3.connect(self.consumer)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 2")
            connection.execute("UPDATE raw_nodes SET kind = 4 WHERE id = ?", (local_id,))
        with self.assertRaisesRegex(CompileError, "not an external-function node"):
            compile_c(self.consumer)


if __name__ == "__main__":
    unittest.main()
