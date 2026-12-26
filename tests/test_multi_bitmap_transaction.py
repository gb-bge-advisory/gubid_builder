import ctypes
from contextlib import closing, redirect_stderr, redirect_stdout
import io
from itertools import product
import json
import os
from pathlib import Path
import random
import signal
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

from gubid.adjacency_key import incoming_key, outgoing_key
from gubid.adjacency_leaf import INCOMING, OUTGOING, empty_leaf, insert_leaf, split_leaf
from gubid.adjacency_root import empty_root, insert_root
from gubid.adjacency_tree import delete_tree, insert_tree, validate_tree
import gubid.native_bitmap_directory as bitmap_directory
from gubid.build import build_library
from gubid.helper import apply_batch, inspect_function
from gubid.intention import read_library
from gubid.native_bitmap_directory import (BitmapDirectoryCommitError, RootedCatalogReadView, RootedGraphReadSnapshot,
                                           RootedIndexedGraphReadView,
                                           apply_rooted_bitmap_graph_batch,
                                           apply_rooted_bitmap_indexed_graph_batch,
                                           bootstrap_rooted_bitmap_directory,
                                           build_rooted_bitmap_adjacency_indexes,
                                           claim_and_stage_bitmap_directory,
                                           commit_bitmap_directory, commit_rooted_bitmap_catalog,
                                           commit_rooted_bitmap_indexed_catalog,
                                           commit_rooted_bitmap_directory,
                                           compile_rooted_bitmap_executable, compile_rooted_bitmap_library,
                                           compact_rooted_bitmap_tree, compact_rooted_bitmap_tree_page,
                                           create_empty_rooted_bitmap_catalog,
                                           delete_rooted_bitmap_adjacency_key, delete_rooted_bitmap_value,
                                           drop_rooted_bitmap_adjacency_indexes,
                                           export_rooted_bitmap_catalog_sqlite,
                                           get_rooted_bitmap_catalog_rows, get_rooted_bitmap_value,
                                           import_snapshot_to_rooted_bitmap_catalog, insert_rooted_bitmap_adjacency_key,
                                           inspect_rooted_bitmap_capacity,
                                           inspect_rooted_bitmap_function, inspect_rooted_bitmap_intention_graph,
                                           inspect_rooted_bitmap_nodes,
                                           merge_rooted_bitmap_leaves, migrate_snapshot_to_rooted_bitmap_catalog,
                                           plan_rooted_bitmap_pages,
                                           publish_verified_rooted_bitmap_catalog,
                                           rooted_bitmap_values_page, rooted_bitmap_values_reverse_page,
                                           rooted_bitmap_graph_edges, rooted_bitmap_graph_edges_page,
                                           rooted_bitmap_indexed_graph_edges_page,
                                           scan_rooted_bitmap_catalog_rows, scan_rooted_bitmap_values,
                                           read_bitmap_directory, read_rooted_bitmap_adjacency_tree,
                                           release_bitmap_directory, release_rooted_bitmap_tree,
                                           replace_rooted_bitmap_adjacency_tree, replace_rooted_bitmap_directory,
                                           split_rooted_bitmap_leaf, stage_bitmap_directory,
                                           stage_bitmap_directory_head, stage_rooted_bitmap_inline,
                                           stage_rooted_bitmap_inline_auto, stage_rooted_bitmap_inline_compact,
                                           stage_rooted_bitmap_catalog_edits, stage_rooted_bitmap_graph_batch,
                                           stage_rooted_bitmap_adjacency_tree,
                                           stage_rooted_bitmap_indexed_graph_batch,
                                           stage_rooted_bitmap_overflow, stage_rooted_bitmap_overflow_auto,
                                           stage_rooted_bitmap_overflow_auto_split,
                                           stage_rooted_bitmap_tree, validate_bitmap_directory,
                                           verify_rooted_bitmap_catalog_snapshot,
                                           validate_rooted_bitmap_adjacency_indexes, validate_rooted_bitmap_catalog_adjacency,
                                           validate_rooted_bitmap_catalog,
                                           validate_rooted_bitmap_directory)
from gubid.migration import BITMAP_CAPACITY, CatalogSnapshot, encode_catalog_row
from gubid.spec import NodeKind
from gubid.native_catalog import NativeCatalogError, NativeCatalogRuntime
from gubid.stdlib import import_source
from scripts.generate_multi_bitmap_transaction import build as generate
from scripts.generate_graph_phase_coordinator import build as generate_graph_phase_coordinator
from scripts.generate_page_io import PAGE_SIZE
from tests.test_page_io import Value, value
from tests.test_journal import journal_image
import tests.test_page_write_set as writes
import tests.test_tree_inventory as tree
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class MultiBitmapTransactionTests(unittest.TestCase):
    buffer = tree.TreeInventoryTests.buffer
    call = tree.TreeInventoryTests.call
    contents = tree.TreeInventoryTests.contents
    read_locked = tree.TreeInventoryTests.read_locked
    write = tree.TreeInventoryTests.write
    fragment = tree.TreeInventoryTests.fragment
    database = tree.TreeInventoryTests.database
    work = tree.TreeInventoryTests.work
    vector = tree.TreeInventoryTests.vector
    values = tree.TreeInventoryTests.values
    fixture = tree.TreeInventoryTests.fixture
    tearDown = tree.TreeInventoryTests.tearDown
    open_journal = writes.PageWriteSetTests.open_journal

    @classmethod
    def setUpClass(cls):
        tree.TreeInventoryTests.setUpClass.__func__(cls)
        import_source(68, cls.root / "transaction.sqlite")
        import_source(28, cls.root / "utf8.sqlite")
        import_source(27, cls.root / "graph-records.sqlite")
        for library, name in ((32, "constant-records"), (36, "metadata-records"), (39, "binding-records")):
            import_source(library, cls.root / f"{name}.sqlite")
        import_source(69, cls.root / "bitmap-directory-page.sqlite")
        import_source(70, cls.root / "bitmap-root-directory.sqlite")
        import_source(71, cls.root / "adjacency-keys.sqlite")
        import_source(72, cls.root / "adjacency-leaf.sqlite")
        import_source(73, cls.root / "adjacency-root.sqlite")
        import_source(75, cls.root / "adjacency-manifest.sqlite")
        import_source(76, cls.root / "indexed-root-directory.sqlite")
        import_source(77, cls.root / "discovered-index-metadata.sqlite")
        import_source(78, cls.root / "graph-phase-inputs.sqlite")
        import_source(79, cls.root / "graph-phase-coordinator.sqlite")
        cls.transaction_manifests, cls.coordinator_manifests = {}, {}
        for linkage in ("static", "shared"):
            directory = cls.root / "build" / "compiled-data"
            _, _, _, utf8 = build_library(
                cls.root / "utf8.sqlite", f"transaction-utf8-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage)
            _, _, _, graph_records = build_library(
                cls.root / "graph-records.sqlite", f"transaction-graph-records-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"], utf8])
            record_manifests = []
            for name in ("constant-records", "metadata-records", "binding-records"):
                _, _, _, record_manifest = build_library(
                    cls.root / f"{name}.sqlite", f"transaction-{name}-{linkage}",
                    cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                    libraries=[cls.all_manifests[linkage]["page"], utf8])
                record_manifests.append(record_manifest)
            _, _, root_artifact, root_manifest = build_library(
                cls.root / "bitmap-root-directory.sqlite", f"transaction-root-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"]])
            deps = [cls.inventory_manifests[linkage], cls.ownership_manifests[linkage],
                    directory / f"sequence-vector-{linkage}.library.json",
                    directory / f"inventory-multi-{linkage}.library.json",
                    directory / f"verifier-write-set-{linkage}.library.json",
                    cls.all_manifests[linkage]["cache"], graph_records, root_manifest, *record_manifests]
            _, _, artifact, manifest = build_library(
                cls.root / "transaction.sqlite", f"transaction-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build",
                linkage=linkage, libraries=deps)
            cls.transaction_manifests[linkage] = manifest
            _, _, _, input_manifest = build_library(
                cls.root / "graph-phase-inputs.sqlite", f"transaction-phase-inputs-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"]])
            _, _, coordinator_artifact, coordinator_manifest = build_library(
                cls.root / "graph-phase-coordinator.sqlite", f"transaction-phase-coordinator-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifest, input_manifest, cls.all_manifests[linkage]["page"],
                           directory / f"verifier-write-set-{linkage}.library.json",
                           directory / f"inventory-multi-{linkage}.library.json"])
            cls.coordinator_manifests[linkage] = coordinator_manifest
            if linkage == "shared":
                cls.loaded[68] = ctypes.CDLL(str(artifact))
                cls.loaded[79] = ctypes.CDLL(str(coordinator_artifact))
                _, _, artifact, directory_manifest = build_library(
                    cls.root / "bitmap-directory-page.sqlite", "transaction-directory-shared",
                    cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage="shared",
                    libraries=[directory / f"sequence-{name}-shared.library.json"
                               for name in ("vector", "bitmap", "descriptor", "sequence")]
                              + [cls.all_manifests["shared"]["page"]])
                cls.loaded[69] = ctypes.CDLL(str(artifact))
                cls.loaded[70] = ctypes.CDLL(str(root_artifact))
                metadata_manifests = {}
                for library, source, dependencies in (
                    (71, "adjacency-keys", []),
                    (72, "adjacency-leaf", []),
                    (73, "adjacency-root", []),
                    (75, "adjacency-manifest", [cls.all_manifests["shared"]["page"]]),
                    (76, "indexed-root-directory", [cls.all_manifests["shared"]["page"], root_manifest]),
                ):
                    _, _, artifact, metadata_manifests[library] = build_library(
                        cls.root / f"{source}.sqlite", f"transaction-{source}-shared",
                        cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage="shared",
                        libraries=dependencies)
                    cls.loaded[library] = ctypes.CDLL(str(artifact))
                _, _, artifact, _ = build_library(
                    cls.root / "discovered-index-metadata.sqlite", "transaction-discovered-index-metadata-shared",
                    cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage="shared",
                    libraries=[directory / "verifier-write-set-shared.library.json",
                               directory / "sequence-sequence-shared.library.json",
                               cls.all_manifests["shared"]["page"], manifest, directory_manifest, root_manifest,
                               *(metadata_manifests[library] for library in (71, 72, 73, 75, 76))])
                cls.loaded[77] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        tree.TreeInventoryTests.tearDownClass.__func__(cls)

    def arguments(self, records, tree_args, other=()):
        sequence, descriptor, maps = self.work(records)
        count = self.call(67, 1, *tree_args)[1]
        return [*tree_args, sequence, descriptor, maps, self.buffer(),
                self.vector([0] * count), self.vector(other),
                self.vector([0] * (count + len(other))),
                self.vector([0] * (count + len(other) + len(records)))]

    def check_overflow_creation(self, runtime, seed, size, table_count, limits):
        node_id = 1000001
        intention = "i" * 3977
        value = "x" * 3993 if table_count == 9 else bytes(range(255)) * 32
        kind = NodeKind.TEXT_CONSTANT if table_count == 9 else NodeKind.BYTES_CONSTANT
        name = "text_constants" if table_count == 9 else "bytes_constants"
        node = encode_catalog_row("raw_nodes", {
            "id": node_id, "kind": int(kind), "intention": intention, "activated": 1}, table_count=table_count)
        constant = encode_catalog_row(name, {"node_id": node_id, "value": value}, table_count=table_count)
        edge = encode_catalog_row("edges", {"id": 1, "source_id": 0, "target_id": node_id,
                                             "kind": 1, "position": 0}, table_count=table_count)
        operations = [{"op": "edge", "id": 1, "source": 0, "target": node_id, "kind": 1, "position": 0},
                      {"op": "constant", "id": node_id, "value": value, "intention": intention}]
        options = limits | {"table_count": table_count, "max_write_set_bytes": size,
                            "max_staged_pages": limits["max_file_pages"] - 2,
                            "max_value_bytes": len(constant[2]), "max_records": 4,
                            "max_total_bytes": 40 + len(node[2]) + len(constant[2]) + len(edge[2]),
                            "max_operations": 2}
        reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, seed, 0, reference, 0, size), (0, 0))
        edit_options = {key: value for key, value in options.items() if key != "max_operations"}
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, reference, [("put", *node), ("put", *constant), ("put", *edge)], **edit_options,
            max_edits=3, max_edit_bytes=len(node[2]) + len(constant[2]) + len(edge[2])), [1, 1, 1])
        before = self.contents(seed, size)
        raw, directory = self.buffer(size), self.buffer()
        self.assertEqual(self.call(6, 15, seed, 0, raw, 0, size), (0, 0))
        self.assertEqual(self.call(18, 4, raw, 1, directory), (0, 1))
        head = self.call(70, 8, directory)[1]
        descriptors, _ = bitmap_directory.read_bitmap_directory(runtime, raw, head, max_pages=1, max_ranges=1)
        sequence = self.buffer(len(descriptors))
        self.write(sequence, descriptors)
        node_fields, edge_fields, node_count, edge_count, physical_count = bitmap_directory._pack_graph_creations(
            operations, 2, options["max_value_bytes"], table_count, allocate_overflow=True)
        graph_nodes, graph_edges = self.buffer(len(node_fields)), self.buffer(len(edge_fields))
        self.write(graph_nodes, bytes(node_fields))
        self.write(graph_edges, bytes(edge_fields))
        graph_draft = self.buffer(size)
        self.assertEqual(self.call(6, 15, seed, 0, graph_draft, 0, size), (0, 0))
        graph_args = [graph_draft, directory, table_count, graph_nodes, graph_edges, node_count, edge_count,
                      options["max_value_bytes"], options["max_staged_pages"], options["max_records"],
                      options["max_total_bytes"], 4096 * 507, self.buffer(16), sequence, 3]
        for index, replacement in ((3, graph_edges), (12, directory), (13, graph_nodes), (14, -1), (14, 0)):
            invalid = graph_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 250, *invalid)[0], 0)
            self.assertEqual(self.contents(graph_draft, size), before)
        limited_graph = self.buffer(size)
        self.assertEqual(self.call(6, 15, seed, 0, limited_graph, 0, size), (0, 0))
        invalid = graph_args.copy()
        invalid[0], invalid[9] = limited_graph, 3
        self.assertNotEqual(self.call(68, 250, *invalid)[0], 0)
        self.assertEqual(self.contents(seed, size), before)
        self.assertEqual(self.call(68, 250, *graph_args), (0, physical_count + edge_count))
        scan = dict(max_value_bytes=options["max_value_bytes"], max_records=4,
                    max_total_bytes=options["max_total_bytes"])
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, reference, range(1, table_count + 1), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, graph_draft, range(1, table_count + 1), **scan)) as b:
            self.assertEqual(list(a), list(b))
        phased_draft = self.buffer(size)
        self.assertEqual(self.call(6, 15, seed, 0, phased_draft, 0, size), (0, 0))
        phased_args = [phased_draft, directory, table_count, graph_nodes, graph_edges, self.buffer(0),
                       self.buffer(0), 2, options["max_value_bytes"], options["max_staged_pages"],
                       options["max_records"], options["max_total_bytes"], 4096 * 507, self.buffer(16),
                       self.buffer(16), 0, 0, sequence, limits["max_owned_pages"], 0, 0, 0, 0, 0, 0]
        for index, replacement in ((3, phased_args[5]), (13, directory), (17, graph_nodes),
                                   (7, 1), (9, 0), (19, 2), (20, 2), (21, 2), (22, 2), (23, 2), (24, -1)):
            invalid = phased_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 252, *invalid)[0], 0)
            self.assertEqual(self.contents(phased_draft, size), before)
        self.assertEqual(self.call(68, 252, *phased_args), (0, 2))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, reference, range(1, table_count + 1), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_draft, range(1, table_count + 1), **scan)) as b:
            self.assertEqual(list(a), list(b))
        coordinated = self.buffer(size)
        self.assertEqual(self.call(6, 15, seed, 0, coordinated, 0, size), (0, 0))
        coordinated_args = phased_args.copy()
        coordinated_args[0] = coordinated
        coordinated_args += [self.buffer(0), self.buffer(0), 0, 0]
        for index, replacement in ((25, graph_nodes), (26, directory), (27, -1), (27, 3), (28, -1)):
            invalid = coordinated_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 253, *invalid)[0], 0)
            self.assertEqual(self.contents(coordinated, size), before)
        self.assertEqual(self.call(68, 253, *coordinated_args), (0, 2))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, reference, range(1, table_count + 1), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, coordinated, range(1, table_count + 1), **scan)) as b:
            self.assertEqual(list(a), list(b))
        ordered_fields, _, _ = bitmap_directory._pack_ordered_graph_creations(
            operations, 2, options["max_value_bytes"], table_count, allocate_overflow=True)
        coordinator_draft = self.buffer(size)
        self.assertEqual(self.call(6, 15, seed, 0, coordinator_draft, 0, size), (0, 0))
        ordered_source = self.buffer(len(ordered_fields))
        self.write(ordered_source, bytes(ordered_fields))
        coordinator_args = phased_args.copy()
        coordinator_args[0] = coordinator_draft
        coordinator_args += [self.buffer(0), ordered_source, 2, 3, len(node_fields) + len(edge_fields)]
        bad_ordered = bytearray(ordered_fields)
        bad_ordered[16] ^= 1
        bad_source = self.buffer(len(bad_ordered))
        self.write(bad_source, bytes(bad_ordered))
        for index, replacement in ((26, bad_source), (29, -1), (29, len(node_fields) + len(edge_fields) - 1)):
            invalid = coordinator_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(79, 1, *invalid)[0], 0)
            self.assertEqual(self.contents(coordinator_draft, size), before)
            self.assertEqual(self.contents(bad_source, len(bad_ordered)), bytes(bad_ordered))
        self.assertEqual(self.call(79, 1, *coordinator_args), (0, 2))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, reference, range(1, table_count + 1), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, coordinator_draft, range(1, table_count + 1), **scan)) as b:
            self.assertEqual(list(a), list(b))
        if table_count == 9:
            for flags in product((0, 1), repeat=5):
                if not any(flags):
                    continue
                mode_draft = self.buffer(size)
                self.assertEqual(self.call(6, 15, seed, 0, mode_draft, 0, size), (0, 0))
                mode_args = phased_args.copy()
                mode_args[0], mode_args[19:24], mode_args[24] = mode_draft, flags, 2
                self.assertEqual(self.call(68, 252, *mode_args), (0, 2), flags)
                self.assertEqual(validate_rooted_bitmap_directory(runtime, mode_draft, **limits),
                                 validate_rooted_bitmap_directory(runtime, reference, **limits))
        ordered, _, _ = bitmap_directory._pack_ordered_graph_creations(
            operations, 2, options["max_value_bytes"], table_count, allocate_overflow=True)
        ordered_source, compact_draft = self.buffer(len(ordered)), self.buffer(size)
        self.write(ordered_source, bytes(ordered))
        self.assertEqual(self.call(6, 15, seed, 0, compact_draft, 0, size), (0, 0))
        compact_args = [compact_draft, directory, table_count, ordered_source, self.buffer(0), self.buffer(0),
                        2, options["max_value_bytes"], options["max_staged_pages"],
                        0, 0, 0, self.buffer(16), self.buffer(16), 0, 0, 3]
        for index, replacement in ((4, compact_args[5]), (6, 0), (9, 1), (12, directory), (16, -1)):
            invalid = compact_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 251, *invalid)[0], 0)
            self.assertEqual(self.contents(compact_draft, size), before)
        self.assertEqual(self.call(68, 251, *compact_args), (0, 2))
        compact_graph_args = graph_args.copy()
        compact_graph_args[0] = compact_draft
        self.assertEqual(self.call(68, 250, *compact_graph_args), (0, physical_count + edge_count))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, reference, range(1, table_count + 1), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, compact_draft, range(1, table_count + 1), **scan)) as b:
            self.assertEqual(list(a), list(b))
        fields = b"".join(number.to_bytes(8, "little")
                          for number in (node_id, int(NodeKind.BLOCK), 1, len(intention))) + intention.encode()
        source = self.buffer(len(fields))
        self.write(source, fields)
        args = [raw, directory, table_count, source, 1, options["max_value_bytes"],
                options["max_staged_pages"], self.buffer(), self.buffer(), self.buffer(), sequence, 1]
        for index, replacement in ((4, 0), (5, 4008), (10, source), (11, 0)):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 246, *invalid)[0], 0)
            self.assertEqual(self.contents(raw, size), before)
        self.assertEqual(self.call(68, 246, *args), (0, 1))
        expected = encode_catalog_row("raw_nodes", {
            "id": node_id, "kind": int(NodeKind.BLOCK), "intention": intention, "activated": 1},
            table_count=table_count)[2]
        self.assertEqual(get_rooted_bitmap_value(
            runtime, raw, 2, node_id, **limits, max_value_bytes=options["max_value_bytes"]), expected)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, raw, **{key: options[key] for key in
                             ("table_count", "max_directory_pages", "max_ranges", "max_file_pages",
                              "max_owned_pages", "max_value_bytes", "max_records", "max_total_bytes")})["record_count"], 2)
        duplicate = self.buffer(size)
        self.assertEqual(self.call(6, 15, raw, 0, duplicate, 0, size), (0, 0))
        invalid = args.copy()
        invalid[0] = duplicate
        self.assertNotEqual(self.call(68, 246, *invalid)[0], 0)
        inline_fields = b"".join(number.to_bytes(8, "little")
                                 for number in (node_id + 1, int(NodeKind.BLOCK), 1, 1)) + b"x"
        inline_source = self.buffer(len(inline_fields))
        self.write(inline_source, inline_fields)
        args[3] = inline_source
        self.assertEqual(self.call(68, 246, *args), (0, 1))
        inline_record = encode_catalog_row("raw_nodes", {
            "id": node_id + 1, "kind": int(NodeKind.BLOCK), "intention": "x", "activated": 1},
            table_count=table_count)[2]
        self.assertEqual(get_rooted_bitmap_value(
            runtime, raw, 2, node_id + 1, **limits, max_value_bytes=options["max_value_bytes"]), inline_record)
        integer_draft = self.buffer(size)
        self.assertEqual(self.call(6, 15, seed, 0, integer_draft, 0, size), (0, 0))
        integer_fields = b"".join(number.to_bytes(8, "little")
                                  for number in (node_id, 1, 1, 6, len(intention))) + intention.encode()
        integer_source = self.buffer(len(integer_fields))
        self.write(integer_source, integer_fields)
        integer_args = [integer_draft, directory, table_count, integer_source, 1, options["max_value_bytes"],
                        options["max_staged_pages"], self.buffer(), self.buffer(), self.buffer(), sequence, 1]
        for index, replacement in ((4, 0), (5, 4008), (10, integer_source), (11, 0)):
            invalid = integer_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 247, *invalid)[0], 0)
            self.assertEqual(self.contents(integer_draft, size), before)
        self.assertEqual(self.call(68, 247, *integer_args), (0, 1))
        integer_record = encode_catalog_row("integer_constants", {"node_id": node_id, "value": -7},
                                            table_count=table_count)[2]
        self.assertEqual(get_rooted_bitmap_value(
            runtime, integer_draft, 4, node_id, **limits, max_value_bytes=options["max_value_bytes"]),
            integer_record)
        expected_integer_node = encode_catalog_row("raw_nodes", {
            "id": node_id, "kind": int(NodeKind.INTEGER_CONSTANT), "intention": intention, "activated": 1},
            table_count=table_count)[2]
        self.assertEqual(get_rooted_bitmap_value(
            runtime, integer_draft, 2, node_id, **limits, max_value_bytes=options["max_value_bytes"]),
            expected_integer_node)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, integer_draft, **{key: options[key] for key in
                                       ("table_count", "max_directory_pages", "max_ranges", "max_file_pages",
                                        "max_owned_pages", "max_value_bytes", "max_records",
                                        "max_total_bytes")})["record_count"], 3)
        short_integer_fields = b"".join(number.to_bytes(8, "little")
                                        for number in (node_id + 1, 1, 0, 7, 1)) + b"x"
        short_integer_source = self.buffer(len(short_integer_fields))
        self.write(short_integer_source, short_integer_fields)
        integer_args[3] = short_integer_source
        self.assertEqual(self.call(68, 247, *integer_args), (0, 1))
        duplicate_integer = self.buffer(size)
        self.assertEqual(self.call(6, 15, integer_draft, 0, duplicate_integer, 0, size), (0, 0))
        integer_args[0] = duplicate_integer
        self.assertNotEqual(self.call(68, 247, *integer_args)[0], 0)
        for long_node, long_value in product((False, True), repeat=2):
            constant_draft = self.buffer(size)
            self.assertEqual(self.call(6, 15, seed, 0, constant_draft, 0, size), (0, 0))
            chosen_intention = intention if long_node else ""
            chosen_value = value if long_value else ("" if isinstance(value, str) else b"")
            value_bytes = chosen_value.encode() if isinstance(chosen_value, str) else chosen_value
            constant_fields = (b"".join(number.to_bytes(8, "little")
                               for number in (node_id, 1, constant[0], len(chosen_intention), len(value_bytes))) +
                               chosen_intention.encode() + value_bytes)
            constant_source = self.buffer(len(constant_fields))
            self.write(constant_source, constant_fields)
            constant_args = [constant_draft, directory, table_count, constant_source, 1, options["max_value_bytes"],
                             options["max_staged_pages"], self.buffer(), self.buffer(), self.buffer(), sequence, 3]
            for index, replacement in ((4, 0), (10, constant_source)):
                invalid = constant_args.copy()
                invalid[index] = replacement
                self.assertNotEqual(self.call(68, 248, *invalid)[0], 0)
                self.assertEqual(self.contents(constant_draft, size), before)
            if long_node or long_value:
                limited = self.buffer(size)
                self.assertEqual(self.call(6, 15, seed, 0, limited, 0, size), (0, 0))
                invalid = constant_args.copy()
                invalid[0], invalid[11] = limited, 0
                self.assertNotEqual(self.call(68, 248, *invalid)[0], 0)
                self.assertEqual(self.contents(seed, size), before)
            self.assertEqual(self.call(68, 248, *constant_args), (0, 1))
            expected_node = encode_catalog_row("raw_nodes", {
                "id": node_id, "kind": int(kind), "intention": chosen_intention, "activated": 1},
                table_count=table_count)[2]
            expected_value = encode_catalog_row(name, {"node_id": node_id, "value": chosen_value},
                                                table_count=table_count)[2]
            for table, expected_record in ((2, expected_node), (constant[0], expected_value)):
                self.assertEqual(get_rooted_bitmap_value(
                    runtime, constant_draft, table, node_id, **limits, max_value_bytes=options["max_value_bytes"]),
                    expected_record)
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
                runtime, constant_draft, **{key: options[key] for key in
                                            ("table_count", "max_directory_pages", "max_ranges", "max_file_pages",
                                             "max_owned_pages", "max_value_bytes", "max_records",
                                             "max_total_bytes")})["record_count"], 3)
            duplicate_constant = self.buffer(size)
            self.assertEqual(self.call(6, 15, constant_draft, 0, duplicate_constant, 0, size), (0, 0))
            invalid = constant_args.copy()
            invalid[0] = duplicate_constant
            self.assertNotEqual(self.call(68, 248, *invalid)[0], 0)
        if table_count == 9:
            invalid_text = b"\xff" * 3993
            invalid_fields = (b"".join(number.to_bytes(8, "little")
                              for number in (node_id, 1, 5, 0, len(invalid_text))) + invalid_text)
            invalid_source, invalid_draft = self.buffer(len(invalid_fields)), self.buffer(size)
            self.write(invalid_source, invalid_fields)
            self.assertEqual(self.call(6, 15, seed, 0, invalid_draft, 0, size), (0, 0))
            invalid = constant_args.copy()
            invalid[0], invalid[3] = invalid_draft, invalid_source
            self.assertNotEqual(self.call(68, 248, *invalid)[0], 0)
            self.assertEqual(self.contents(seed, size), before)
        invalid_seed = self.buffer(size)
        self.assertEqual(self.call(6, 15, seed, 0, invalid_seed, 0, size), (0, 0))
        invalid_metadata = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": node_id + 99,
                         "language_version": 22, "library_id": None}, table_count=table_count)[2]
        self.assertEqual(stage_rooted_bitmap_inline(
            runtime, invalid_seed, 1, 1, invalid_metadata, **limits, max_write_set_bytes=size,
            max_staged_pages=options["max_staged_pages"], max_value_bytes=100), 0)
        invalid_before = self.contents(invalid_seed, size)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, invalid_seed, operations, **options, allocate_overflow=True,
                    auto_compact_creations=True, max_compactions=3)
            self.assertEqual(sum(call.args[1:3] == (68, 251) for call in native.call_args_list), 0)
        self.assertEqual(self.contents(invalid_seed, size), invalid_before)
        for auto in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, seed, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad_options in ({"allocate_overflow": False}, {"allocate_overflow": 1},
                                    {"allocate_overflow": True, "max_value_bytes": len(constant[2]) - 1},
                                    {"allocate_overflow": True, "max_total_bytes": 40},
                                    {"allocate_overflow": True, "max_total_bytes": 8000},
                                    {"allocate_overflow": True,
                                     "max_owned_pages": limits["max_owned_pages"] - 1}):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                            runtime, target, operations, **(options | bad_options))
                    self.assertEqual(self.contents(target, size), before)
                if auto:
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                            runtime, target, operations, **options, allocate_overflow=True,
                            auto_compact_creations=True, max_compactions=2)
                    self.assertEqual(self.contents(target, size), before)
                validation = {key: options[key] for key in
                              ("table_count", "max_directory_pages", "max_ranges", "max_file_pages",
                               "max_owned_pages", "max_value_bytes", "max_records", "max_total_bytes")}
                ownership = bitmap_directory._rooted_catalog_tables(runtime, target, other_pages=(), **validation)
                failure = patch.object(bitmap_directory, "_rooted_catalog_tables",
                                       side_effect=[ownership, ValueError("injected post-creation failure")])
                with failure:
                    with self.assertRaisesRegex(ValueError, "injected post-creation failure"):
                        bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                            runtime, target, operations, **options, allocate_overflow=True,
                            auto_compact_creations=auto, max_compactions=3)
                self.assertEqual(self.contents(target, size), before)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                        runtime, target, operations, **options, allocate_overflow=True,
                        auto_compact_creations=auto, max_compactions=3), {"nodes": 1, "edges": 1})
                self.assertEqual(sum(call.args[1:3] == (68, 250) for call in native.call_args_list), 1)
                self.assertEqual(sum(call.args[1:3] == (68, 251) for call in native.call_args_list), int(auto))
            scan = dict(max_value_bytes=options["max_value_bytes"], max_records=4,
                        max_total_bytes=options["max_total_bytes"])
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, reference, range(1, table_count + 1), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, table_count + 1), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(validate_rooted_bitmap_directory(runtime, reference, **limits),
                             validate_rooted_bitmap_directory(runtime, target, **limits))
        phase_updates = [{"op": "intention", "node": node_id, "value": "j" * 3977}]
        phase_removals = [{"op": "remove_edge", "id": 1}, {"op": "remove_node", "node": node_id}]
        phase_options = options | {"max_operations": 5, "max_intention_bytes": 3977, "max_constant_bytes": 0}
        phase_reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, reference, 0, phase_reference, 0, size), (0, 0))
        for batch in (phase_updates, phase_removals):
            stage_rooted_bitmap_graph_batch(
                runtime, phase_reference, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                **({key: value for key, value in options.items() if key != "max_operations"}
                   | {"max_owned_pages": limits["max_owned_pages"] + 1}),
                max_operations=len(batch), max_touched_rows=6, max_edits=6, max_edit_bytes=options["max_value_bytes"])
        modes = ({}, {"auto_compact_creations": True, "max_compactions": 3},
                 {"compactions": [(2, node_id)], "max_compactions": 1},
                 {"auto_compact_updates": True, "max_update_compactions": 1},
                 {"auto_compact_creations": True, "max_compactions": 3,
                  "auto_compact_updates": True, "max_update_compactions": 1})
        for mode, compact in product(modes, (False, True)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, seed, 0, target, 0, size), (0, 0))
            flags = dict(allocate_creation_overflow=True, allocate_overflow=True, reclaim_overflow=True,
                         reclaim_removed_overflow=True, reclaim_replaced_inline=compact, **mode)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                if not mode and not compact:
                    for bad_flags in ({"allocate_creation_overflow": False}, {"allocate_creation_overflow": 1},
                                      {"allocate_overflow": False}, {"reclaim_overflow": False},
                                      {"reclaim_removed_overflow": False}):
                        with self.assertRaises(ValueError):
                            bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                runtime, target, operations, phase_updates, phase_removals,
                                **phase_options, **(flags | bad_flags))
                        self.assertEqual(self.contents(target, size), before)
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                            runtime, target, operations, phase_updates,
                            phase_removals + [{"op": "remove_node", "node": node_id + 100}],
                            **(phase_options | {"max_operations": 6}), **flags)
                    self.assertEqual(self.contents(target, size), before)
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, target, operations, phase_updates, phase_removals, **phase_options, **flags),
                    {"created_nodes": 1, "created_edges": 1, "updates": 1,
                     "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, phase_reference, range(1, table_count + 1), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, table_count + 1), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(validate_rooted_bitmap_directory(runtime, phase_reference, **limits),
                             validate_rooted_bitmap_directory(runtime, target, **limits))
        edge_updates = [{"op": "update_edge", "id": 1, "position": 3}]
        edge_removals = [{"op": "remove_edge", "id": 1}]
        edge_reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, reference, 0, edge_reference, 0, size), (0, 0))
        for batch in (edge_updates, edge_removals):
            stage_rooted_bitmap_graph_batch(
                runtime, edge_reference, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                **{key: value for key, value in options.items() if key != "max_operations"},
                max_operations=1, max_touched_rows=6, max_edits=6, max_edit_bytes=options["max_value_bytes"])
        edge_modes = ({}, {"allocate_overflow": True}, {"reclaim_overflow": True},
                      {"reclaim_replaced_inline": True},
                      {"auto_compact_updates": True, "max_update_compactions": 1,
                       "reclaim_removed_overflow": True})
        for mode in edge_modes:
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, seed, 0, target, 0, size), (0, 0))
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, target, operations, edge_updates, edge_removals, **phase_options,
                allocate_creation_overflow=True, **mode),
                {"created_nodes": 1, "created_edges": 1, "updates": 1,
                 "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, edge_reference, range(1, table_count + 1), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, table_count + 1), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(validate_rooted_bitmap_directory(runtime, edge_reference, **limits),
                             validate_rooted_bitmap_directory(runtime, target, **limits))
        for operation, record_kind in (
                ({"op": "node", "id": node_id, "kind": int(NodeKind.BLOCK), "intention": intention},
                 NodeKind.BLOCK),
                ({"op": "integer", "id": node_id, "value": -7, "intention": intention},
                 NodeKind.INTEGER_CONSTANT)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, seed, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, target, [operation], **options, allocate_overflow=True), {"nodes": 1, "edges": 0})
            expected = encode_catalog_row("raw_nodes", {
                "id": node_id, "kind": int(record_kind), "intention": intention, "activated": 1},
                table_count=table_count)[2]
            self.assertEqual(get_rooted_bitmap_value(
                runtime, target, 2, node_id, **limits, max_value_bytes=options["max_value_bytes"]), expected)
        self.assertEqual(self.contents(seed, size), before)

    def test_overflow_logical_creation(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        for table_count, pages, owned in ((9, 29, 21), (10, 30, 25)):
            with self.subTest(table_count=table_count):
                ranges = [(2, pages - 2, 2)]
                _, _, file_id, cache = self.database(
                    pages, ranges, releases={2: tuple(range(3, pages))})
                blank = self.buffer()
                self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
                self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
                self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
                _, ws = self.call(18, 1, cache, pages - 2)
                source, _, _ = self.work(ranges)
                descriptors = self.contents(source, 32)
                tables = tuple((index, index * 2 + 2, index * 2 + 3)
                               for index in range(1, table_count + 1))
                limits = dict(max_directory_pages=1, max_ranges=1,
                              max_file_pages=pages, max_owned_pages=owned)
                size = self.call(6, 11, ws)[1]
                edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": pages - 2}
                self.assertEqual(bootstrap_rooted_bitmap_directory(
                    runtime, ws, descriptors, tables, (3,), **edit_limits), table_count)
                _, _, metadata = encode_catalog_row(
                    "metadata", {"singleton": 1, "entry_function_id": None,
                                 "language_version": 22, "library_id": None}, table_count=table_count)
                self.assertEqual(stage_rooted_bitmap_inline(
                    runtime, ws, 1, 1, metadata, **edit_limits, max_value_bytes=100), 1)
                self.check_overflow_creation(runtime, ws, size, table_count, limits)

    def test_gubid_stages_inline_creation_records_with_splits(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        pages, table_count = 40, 10
        ranges = [(2, pages - 2, 2)]
        _, _, file_id, cache = self.database(pages, ranges, releases={2: tuple(range(3, pages))})
        blank = self.buffer()
        self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
        self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
        before = self.read_locked(file_id)
        _, ws = self.call(18, 1, cache, pages - 2)
        sequence, descriptor, ids = self.work(ranges)
        tables = tuple((index, index * 2 + 2, index * 2 + 3) for index in range(1, table_count + 1))
        limits = dict(max_directory_pages=1, max_ranges=1, max_file_pages=pages, max_owned_pages=38)
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": pages - 2}
        self.assertEqual(bootstrap_rooted_bitmap_directory(
            runtime, ws, self.contents(sequence, 32), tables, (3,), **edit_limits), table_count)
        metadata = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": None, "language_version": 22, "library_id": None},
            table_count=table_count)[2]
        self.assertEqual(stage_rooted_bitmap_inline(
            runtime, ws, 1, 1, metadata, **edit_limits, max_value_bytes=1100), 1)
        options = edit_limits | {"table_count": table_count, "max_value_bytes": 1100, "max_records": 10,
                                 "max_total_bytes": 10000}
        seed_nodes = [{"op": "node", "id": key, "kind": int(NodeKind.BLOCK), "intention": "a" * 1000}
                      for key in (10, 20, 30)]
        bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
            runtime, ws, seed_nodes, **options, max_operations=3)
        records = [
            encode_catalog_row("raw_nodes", {"id": 25, "kind": int(NodeKind.TEXT_CONSTANT),
                                             "intention": "b" * 1000, "activated": 1}, table_count=table_count),
            encode_catalog_row("text_constants", {"node_id": 25, "value": "hello"}, table_count=table_count),
            encode_catalog_row("edges", {"id": 1, "source_id": 0, "target_id": 25, "kind": 1, "position": 0},
                               table_count=table_count),
        ]
        packed = b"".join(table.to_bytes(8, "little") + key.to_bytes(8, "little") +
                          len(record).to_bytes(8, "little") + record for table, key, record in records)
        record_bytes = sum(len(record) for _, _, record in records)
        stream, directory = self.buffer(len(packed)), self.buffer()
        self.write(stream, packed)
        self.assertEqual(self.call(18, 4, ws, 1, directory), (0, 1))
        verify, root, leaf, left, right, bitmap, target, work = (self.buffer() for _ in range(8))
        indexes, images, planned = self.buffer(16), self.buffer(8192), self.buffer(8)
        private, reference = self.buffer(size), self.buffer(size)
        for target_set in (private, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
        saved = self.contents(ws, size)
        args = [private, directory, table_count, stream, sequence, descriptor, ids, verify, root, leaf, left, right,
                bitmap, target, indexes, images, planned, pages - 2, work, 3, record_bytes, 1]
        for index, replacement in ((1, stream), (2, 8), (3, directory), (19, -1), (20, -1), (21, -1)):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(79, 4, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        for index, replacement in ((19, 2), (20, 100), (21, 0)):
            disposable = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, disposable, 0, size), (0, 0))
            invalid = args.copy()
            invalid[0], invalid[index] = disposable, replacement
            self.assertNotEqual(self.call(79, 4, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        first = packed[:24 + len(records[0][2])]
        for data in (b"\x00" * 23, b"\x01" + packed[1:], packed[:-1], first + first):
            disposable, source = self.buffer(size), self.buffer(len(data))
            self.write(source, data)
            self.assertEqual(self.call(6, 15, ws, 0, disposable, 0, size), (0, 0))
            invalid = args.copy()
            invalid[0], invalid[3] = disposable, source
            invalid[20] = 2 * len(records[0][2])
            self.assertNotEqual(self.call(79, 4, *invalid)[0], 0)
            self.assertEqual(self.contents(source, len(data)), data)
            self.assertEqual(self.contents(ws, size), saved)
        empty = self.buffer(0)
        empty_args = args.copy()
        empty_args[3], empty_args[19], empty_args[20], empty_args[21] = empty, 0, 0, 0
        self.assertEqual(self.call(79, 4, *empty_args), (0, 0))
        self.assertEqual(self.contents(private, size), saved)
        for index, replacement in ((16, self.buffer(7)), (17, 0)):
            invalid = empty_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(79, 4, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.call(79, 4, *args), (0, 3))
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, reference, [("put", *record) for record in records], **options,
            max_edits=3, max_edit_bytes=record_bytes), [1, 1, 1])
        scan = dict(max_value_bytes=1100, max_records=10, max_total_bytes=10000)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, private, range(1, table_count + 1), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, reference, range(1, table_count + 1), **scan)) as b:
            self.assertEqual(list(a), list(b))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, private, **limits),
                         validate_rooted_bitmap_directory(runtime, reference, **limits))
        bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, private, **{key: value for key, value in options.items()
                                 if key not in ("max_write_set_bytes", "max_staged_pages")})
        logical = [{"op": "edge", "id": 1, "source": 0, "target": 25, "kind": 1, "position": 0},
                   {"op": "constant", "id": 25, "value": "hello", "intention": "b" * 1000}]
        wrapped = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, wrapped, 0, size), (0, 0))
        initial_owned = validate_rooted_bitmap_directory(runtime, ws, **limits)["ordinary_pages"]
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            for overrides in ({"auto_split_creations": 1}, {"auto_split_creations": True, "max_splits": -1},
                              {"auto_split_creations": True, "auto_compact_creations": True},
                              {"auto_split_creations": True, "max_splits": 0},
                              {"auto_split_creations": True, "max_splits": 1, "max_records": 2},
                              {"auto_split_creations": True, "max_splits": 1, "max_owned_pages": initial_owned}):
                with self.assertRaises((ValueError, NativeCatalogError)):
                    bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                        runtime, wrapped, logical, **(options | overrides), max_operations=2)
                self.assertEqual(self.contents(wrapped, size), saved)
            dangling = [{"op": "edge", "id": 2, "source": 0, "target": 999, "kind": 1, "position": 0}]
            with self.assertRaises((ValueError, NativeCatalogError)):
                bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, wrapped, dangling, **options, max_operations=1, auto_split_creations=True, max_splits=1)
            self.assertEqual(self.contents(wrapped, size), saved)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, wrapped, logical, **options, max_operations=2, auto_split_creations=True, max_splits=1),
                {"nodes": 1, "edges": 1})
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, wrapped, range(1, table_count + 1), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, private, range(1, table_count + 1), **scan)) as b:
            self.assertEqual(list(a), list(b))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, wrapped, **limits),
                         validate_rooted_bitmap_directory(runtime, private, **limits))
        mixed = [{"op": "edge", "id": -(2**63), "source": 0, "target": 50, "kind": 1, "position": -7},
                 {"op": "node", "id": 50, "kind": int(NodeKind.BLOCK), "intention": ""},
                 {"op": "integer", "id": 51, "value": -(2**63), "intention": "integer", "active": 0},
                 {"op": "constant", "id": 52, "value": b"\x00\xff", "intention": "bytes"},
                 {"op": "edge", "id": 0, "source": 0, "target": 52, "kind": 1, "position": 0}]
        mixed_options = options | {"max_records": 12}
        mixed_reference, mixed_wrapped = self.buffer(size), self.buffer(size)
        for target_set in (mixed_reference, mixed_wrapped):
            self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, mixed_reference, mixed, **mixed_options, max_operations=5), {"nodes": 3, "edges": 2})
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, mixed_wrapped, mixed, **mixed_options, max_operations=5,
                auto_split_creations=True, max_splits=0), {"nodes": 3, "edges": 2})
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_wrapped, range(1, table_count + 1), **(scan | {"max_records": 12}))) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_reference, range(1, table_count + 1), **(scan | {"max_records": 12}))) as b:
            self.assertEqual(list(a), list(b))
        many = [{"op": "node", "id": key, "kind": int(NodeKind.BLOCK), "intention": "c" * 1000}
                for key in (5, 15, 25, 35, 45)]
        many_reference, many_wrapped = self.buffer(size), self.buffer(size)
        for target_set in (many_reference, many_wrapped):
            self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
        many_records = [encode_catalog_row("raw_nodes", {
            "id": item["id"], "kind": item["kind"], "intention": item["intention"], "activated": 1},
            table_count=table_count) for item in many]
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, many_reference, [("put", *record) for record in many_records], **options,
            max_edits=5, max_edit_bytes=sum(len(record[2]) for record in many_records)), [1] * 5)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises((ValueError, NativeCatalogError)):
                bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, many_wrapped, many, **options, max_operations=5,
                    auto_split_creations=True, max_splits=1)
            self.assertEqual(self.contents(many_wrapped, size), saved)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, many_wrapped, many, **options, max_operations=5,
                auto_split_creations=True, max_splits=4), {"nodes": 5, "edges": 0})
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, many_wrapped, range(1, table_count + 1), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, many_reference, range(1, table_count + 1), **scan)) as b:
            self.assertEqual(list(a), list(b))
        self.assertGreaterEqual(validate_rooted_bitmap_directory(runtime, many_wrapped, **limits)["ordinary_pages"],
                                initial_owned + 2)
        phased_reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, private, 0, phased_reference, 0, size), (0, 0))
        updates = [{"op": "intention", "node": 25, "value": "changed"},
                   {"op": "update_edge", "id": 1, "position": 1}]
        removals = [{"op": "remove_edge", "id": 1}]
        for batch in (updates, removals):
            stage_rooted_bitmap_graph_batch(
                runtime, phased_reference, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                **options, max_operations=5, max_touched_rows=5, max_edits=5, max_edit_bytes=1100)
        phase_args = dict(max_operations=5, max_intention_bytes=20, max_constant_bytes=0,
                          auto_split_creations=True, max_creation_splits=1)
        phase_target = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, phase_target, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            for overrides in ({"auto_split_creations": 1}, {"max_creation_splits": -1},
                              {"auto_compact_creations": True},
                              {"compactions": [(2, 25)], "max_compactions": 1}, {"max_creation_splits": 0},
                              {"max_operations": 4}):
                with self.assertRaises((ValueError, NativeCatalogError)):
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, phase_target, logical, updates, removals, **options, **(phase_args | overrides))
                self.assertEqual(self.contents(phase_target, size), saved)
            for bad_updates, bad_removals in (([{"op": "intention", "node": 999, "value": "x"}], []),
                                               (updates, [{"op": "remove_edge", "id": 999}])):
                with self.assertRaises((ValueError, NativeCatalogError)):
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, phase_target, logical, bad_updates, bad_removals, **options, **phase_args)
                self.assertEqual(self.contents(phase_target, size), saved)
            for mode in ({}, {"auto_compact_updates": True, "max_update_compactions": 2,
                               "reclaim_replaced_inline": True, "allocate_overflow": True,
                               "reclaim_overflow": True, "reclaim_removed_overflow": True}):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, phase_target, logical, updates, removals, **options, **phase_args, **mode),
                    {"created_nodes": 1, "created_edges": 1, "updates": 2,
                     "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
                with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                        runtime, phase_target, range(1, table_count + 1), **scan)) as a, \
                     closing(bitmap_directory._iter_validated_rooted_catalog_records(
                        runtime, phased_reference, range(1, table_count + 1), **scan)) as b:
                    self.assertEqual(list(a), list(b))
                self.assertEqual(self.call(6, 15, ws, 0, phase_target, 0, size), (0, 0))
        dense = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, dense, 0, size), (0, 0))
        bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
            runtime, dense, [{"op": "node", "id": 31, "kind": int(NodeKind.BLOCK), "intention": "d" * 670}],
            **options, max_operations=1)
        dense_before = self.contents(dense, size)
        overflow_records = [
            encode_catalog_row("raw_nodes", {"id": 25, "kind": int(NodeKind.BYTES_CONSTANT),
                                             "intention": "n" * 3977, "activated": 1}, table_count=10),
            encode_catalog_row("bytes_constants", {"node_id": 25, "value": b"\x00\xff" * 2022 + b"x"},
                               table_count=10),
            encode_catalog_row("edges", {"id": -1, "source_id": 0, "target_id": 25, "kind": 1, "position": 0},
                               table_count=10),
        ]
        overflow_packed = b"".join(table.to_bytes(8, "little") + key.to_bytes(8, "little") +
                                   len(record).to_bytes(8, "little") + record
                                   for table, key, record in overflow_records)
        overflow_source = self.buffer(len(overflow_packed))
        self.write(overflow_source, overflow_packed)
        overflow_private, overflow_reference = self.buffer(size), self.buffer(size)
        for target_set in (overflow_private, overflow_reference):
            self.assertEqual(self.call(6, 15, dense, 0, target_set, 0, size), (0, 0))
        overflow_bytes = sum(len(record) for _, _, record in overflow_records)
        overflow_args = [overflow_private, directory, table_count, overflow_source, sequence, descriptor, ids,
                         verify, root, leaf, left, right, bitmap, target, indexes, images, planned, pages - 2,
                         work, 3, overflow_bytes, 1, 2]
        for index, replacement in ((21, -1), (22, -1), (21, 0), (22, 1), (20, overflow_bytes - 1)):
            disposable = self.buffer(size)
            self.assertEqual(self.call(6, 15, dense, 0, disposable, 0, size), (0, 0))
            invalid = overflow_args.copy()
            invalid[0], invalid[index] = disposable, replacement
            self.assertNotEqual(self.call(79, 7, *invalid)[0], 0)
            self.assertEqual(self.contents(dense, size), dense_before)
        self.assertEqual(self.call(79, 7, *overflow_args), (0, 3))
        overflow_options = options | {"max_value_bytes": 4061, "max_total_bytes": 16000}
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, overflow_reference, [("put", *record) for record in overflow_records], **overflow_options,
            max_edits=3, max_edit_bytes=overflow_bytes), [1, 1, 1])
        overflow_scan = scan | {"max_value_bytes": 4061, "max_total_bytes": 16000}
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, overflow_private, range(1, 11), **overflow_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, overflow_reference, range(1, 11), **overflow_scan)) as b:
            self.assertEqual(list(a), list(b))
        bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, overflow_private, **{key: value for key, value in overflow_options.items()
                                          if key not in ("max_write_set_bytes", "max_staged_pages")})
        overflow_logical = [
            {"op": "edge", "id": -1, "source": 0, "target": 25, "kind": 1, "position": 0},
            {"op": "constant", "id": 25, "value": b"\x00\xff" * 2022 + b"x", "intention": "n" * 3977},
        ]
        overflow_wrapped = self.buffer(size)
        self.assertEqual(self.call(6, 15, dense, 0, overflow_wrapped, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            for overrides in ({"allocate_overflow": False, "max_splits": 1},
                              {"allocate_overflow": True, "max_splits": 0}):
                with self.assertRaises((ValueError, NativeCatalogError)):
                    bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                        runtime, overflow_wrapped, overflow_logical, **overflow_options, max_operations=2,
                        auto_split_creations=True, **overrides)
                self.assertEqual(self.contents(overflow_wrapped, size), dense_before)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, overflow_wrapped, overflow_logical, **overflow_options, max_operations=2,
                auto_split_creations=True, allocate_overflow=True, max_splits=1), {"nodes": 1, "edges": 1})
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, overflow_wrapped, range(1, 11), **overflow_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, overflow_reference, range(1, 11), **overflow_scan)) as b:
            self.assertEqual(list(a), list(b))
        overflow_phase_reference, overflow_phase = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, overflow_reference, 0, overflow_phase_reference, 0, size), (0, 0))
        self.assertEqual(self.call(6, 15, dense, 0, overflow_phase, 0, size), (0, 0))
        overflow_updates = [{"op": "activation", "node": 25, "value": 0}]
        overflow_removals = [{"op": "remove_edge", "id": -1}]
        for batch in (overflow_updates, overflow_removals):
            stage_rooted_bitmap_graph_batch(
                runtime, overflow_phase_reference, {"format": "gubid-graph-batch", "version": 1,
                                                     "operations": batch},
                **overflow_options, max_operations=4, max_touched_rows=4, max_edits=4, max_edit_bytes=16000)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            phase_options = dict(max_operations=4, max_intention_bytes=0, max_constant_bytes=0,
                                 auto_split_creations=True, max_creation_splits=1, allocate_creation_overflow=True,
                                 allocate_overflow=True, reclaim_overflow=True, reclaim_removed_overflow=True)
            with self.assertRaises((ValueError, NativeCatalogError)):
                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, overflow_phase, overflow_logical, overflow_updates,
                    [{"op": "remove_edge", "id": 999}], **overflow_options, **phase_options)
            self.assertEqual(self.contents(overflow_phase, size), dense_before)
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, overflow_phase, overflow_logical, overflow_updates, overflow_removals,
                    **overflow_options, **phase_options),
                    {"created_nodes": 1, "created_edges": 1, "updates": 1,
                     "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
                self.assertEqual(sum(call.args[1:3] == (79, 8) for call in native.call_args_list), 1)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, overflow_phase, range(1, 11), **overflow_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, overflow_phase_reference, range(1, 11), **overflow_scan)) as b:
            self.assertEqual(list(a), list(b))
        update_data = bitmap_directory._pack_property_updates(overflow_updates, 4, 0, 0, allow_edges=True)
        removal_data = bitmap_directory._pack_graph_removals(overflow_removals, 4)
        update_source, removal_source = self.buffer(len(update_data)), self.buffer(len(removal_data))
        self.write(update_source, bytes(update_data))
        self.write(removal_source, bytes(removal_data))
        totals, removed, created = self.buffer(16), self.buffer(16), self.buffer(16)
        coordinated = self.buffer(size)
        self.assertEqual(self.call(6, 15, dense, 0, coordinated, 0, size), (0, 0))
        phase_args = [coordinated, directory, table_count, overflow_source, update_source, removal_source,
                      4, 4061, pages - 2, 10, 16000, 4096 * 507, totals, removed, 0, 0, sequence,
                      limits["max_owned_pages"], 0, 1, 1, 0, 1, 0, 1, created]
        for index, replacement in ((3, update_source), (6, -1), (12, removed), (18, 2), (24, -1), (25, totals)):
            invalid = phase_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(79, 8, *invalid)[0], 0)
            self.assertEqual(self.contents(coordinated, size), dense_before)
        for index, replacement in ((6, 3), (7, 4008), (9, 2), (10, 100), (24, 0)):
            disposable = self.buffer(size)
            self.assertEqual(self.call(6, 15, dense, 0, disposable, 0, size), (0, 0))
            invalid = phase_args.copy()
            invalid[0], invalid[index] = disposable, replacement
            self.assertNotEqual(self.call(79, 8, *invalid)[0], 0)
            self.assertEqual(self.contents(dense, size), dense_before)
        bad_removal = bitmap_directory._pack_graph_removals([{"op": "remove_edge", "id": 999}], 4)
        bad_source, disposable = self.buffer(len(bad_removal)), self.buffer(size)
        self.write(bad_source, bytes(bad_removal))
        self.assertEqual(self.call(6, 15, dense, 0, disposable, 0, size), (0, 0))
        invalid = phase_args.copy()
        invalid[0], invalid[5] = disposable, bad_source
        self.assertNotEqual(self.call(79, 8, *invalid)[0], 0)
        self.assertEqual(self.contents(dense, size), dense_before)
        empty_nodes, empty_updates, empty_removals = self.buffer(0), self.buffer(0), self.buffer(0)
        node_only = overflow_packed[:24 + len(overflow_records[0][2])]
        node_source, disposable = self.buffer(len(node_only)), self.buffer(size)
        self.write(node_source, node_only)
        self.assertEqual(self.call(6, 15, dense, 0, disposable, 0, size), (0, 0))
        invalid = phase_args.copy()
        invalid[0], invalid[3], invalid[4], invalid[5] = disposable, node_source, empty_updates, empty_removals
        self.assertNotEqual(self.call(79, 8, *invalid)[0], 0)
        self.assertEqual(self.contents(dense, size), dense_before)
        wrong_key = bytearray(overflow_packed)
        constant_offset = 24 + len(overflow_records[0][2])
        wrong_key[constant_offset + 8:constant_offset + 16] = (26).to_bytes(8, "little")
        bad_edge = encode_catalog_row("edges", {
            "id": 3, "source_id": 0, "target_id": 999, "kind": 1, "position": 0}, table_count=10)
        edge_only = (bad_edge[0].to_bytes(8, "little") + bad_edge[1].to_bytes(8, "little") +
                     len(bad_edge[2]).to_bytes(8, "little") + bad_edge[2])
        unknown_node = encode_catalog_row("raw_nodes", {
            "id": 50, "kind": 999, "intention": "", "activated": 1}, table_count=10)
        unknown_stream = (unknown_node[0].to_bytes(8, "little") + unknown_node[1].to_bytes(8, "little") +
                          len(unknown_node[2]).to_bytes(8, "little") + unknown_node[2])
        for data in (bytes(wrong_key), edge_only, unknown_stream):
            disposable, bad_creation = self.buffer(size), self.buffer(len(data))
            self.write(bad_creation, data)
            self.assertEqual(self.call(6, 15, dense, 0, disposable, 0, size), (0, 0))
            invalid = phase_args.copy()
            invalid[0], invalid[3], invalid[4], invalid[5] = disposable, bad_creation, empty_updates, empty_removals
            self.assertNotEqual(self.call(79, 8, *invalid)[0], 0)
            self.assertEqual(self.contents(dense, size), dense_before)
        empty_set = self.buffer(size)
        self.assertEqual(self.call(6, 15, dense, 0, empty_set, 0, size), (0, 0))
        empty_args = phase_args.copy()
        empty_args[0], empty_args[3], empty_args[4], empty_args[5], empty_args[6] = (
            empty_set, empty_nodes, empty_updates, empty_removals, 0)
        self.assertEqual(self.call(79, 8, *empty_args), (0, 0))
        self.assertEqual(self.contents(created, 16), bytes(16))
        self.assertEqual(self.contents(empty_set, size), dense_before)
        self.assertEqual(self.call(79, 8, *phase_args), (0, 4))
        self.assertEqual(self.contents(created, 16), (1).to_bytes(8, "little") * 2)
        self.assertEqual(self.contents(removed, 16), bytes(8) + (1).to_bytes(8, "little"))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, coordinated, range(1, 11), **overflow_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, overflow_phase_reference, range(1, 11), **overflow_scan)) as b:
            self.assertEqual(list(a), list(b))
        self.assertEqual(self.contents(dense, size), dense_before)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_inline_split_creation_nine_table_catalog(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        pages, table_count = 29, 9
        ranges = [(2, pages - 2, 2)]
        _, _, file_id, cache = self.database(pages, ranges, releases={2: tuple(range(3, pages))})
        blank = self.buffer()
        self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
        self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
        _, ws = self.call(18, 1, cache, pages - 2)
        sequence, _, _ = self.work(ranges)
        tables = tuple((index, index * 2 + 2, index * 2 + 3) for index in range(1, table_count + 1))
        limits = dict(max_directory_pages=1, max_ranges=1, max_file_pages=pages, max_owned_pages=27)
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": pages - 2}
        self.assertEqual(bootstrap_rooted_bitmap_directory(
            runtime, ws, self.contents(sequence, 32), tables, (3,), **edit_limits), table_count)
        metadata = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": None, "language_version": 22, "library_id": None},
            table_count=table_count)[2]
        self.assertEqual(stage_rooted_bitmap_inline(
            runtime, ws, 1, 1, metadata, **edit_limits, max_value_bytes=100), 1)
        options = edit_limits | {"table_count": table_count, "max_value_bytes": 100, "max_records": 8,
                                 "max_total_bytes": 1000}
        operations = [{"op": "edge", "id": -1, "source": 0, "target": 7, "kind": 1, "position": 0},
                      {"op": "integer", "id": 7, "value": -123, "intention": "integer"},
                      {"op": "constant", "id": 8, "value": "text", "intention": ""}]
        reference, direct = self.buffer(size), self.buffer(size)
        for target in (reference, direct):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, reference, operations, **options, max_operations=3), {"nodes": 2, "edges": 1})
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, direct, operations, **options, max_operations=3, auto_split_creations=True),
                {"nodes": 2, "edges": 1})
            saved = self.contents(direct, size)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, direct, [{"op": "constant", "id": 9, "value": b"x", "intention": ""}],
                    **options, max_operations=1, auto_split_creations=True)
            self.assertEqual(self.contents(direct, size), saved)
        scan = dict(max_value_bytes=100, max_records=8, max_total_bytes=1000)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, reference, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, direct, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        phased_reference, phased_direct, phased_default = self.buffer(size), self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, reference, 0, phased_reference, 0, size), (0, 0))
        for target in (phased_direct, phased_default):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        updates, removals = [{"op": "activation", "node": 7, "value": 0}], [{"op": "remove_edge", "id": -1}]
        for batch in (updates, removals):
            stage_rooted_bitmap_graph_batch(
                runtime, phased_reference, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                **options, max_operations=5, max_touched_rows=5, max_edits=5, max_edit_bytes=1000)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            for target, mode in ((phased_direct, {"auto_split_creations": True}), (phased_default, {})):
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, target, operations, updates, removals, **options, max_operations=5,
                        max_intention_bytes=0, max_constant_bytes=0, **mode),
                        {"created_nodes": 2, "created_edges": 1, "updates": 1,
                         "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
                    self.assertEqual(sum(call.args[1:3] == (79, 8) for call in native.call_args_list), int(bool(mode)))
                with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                        runtime, phased_reference, range(1, 10), **scan)) as a, \
                     closing(bitmap_directory._iter_validated_rooted_catalog_records(
                        runtime, target, range(1, 10), **scan)) as b:
                    self.assertEqual(list(a), list(b))
            empty_target = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, empty_target, 0, size), (0, 0))
            before_empty = self.contents(empty_target, size)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, empty_target, [], [], [], **options, max_operations=0,
                max_intention_bytes=0, max_constant_bytes=0, auto_split_creations=True),
                {"created_nodes": 0, "created_edges": 0, "updates": 0,
                 "removed_nodes": 0, "removed_edges": 0, "removed_bindings": 0})
            self.assertEqual(self.contents(empty_target, size), before_empty)
        large_options = options | {"max_value_bytes": 4061, "max_total_bytes": 10000}
        large_records = [
            encode_catalog_row("raw_nodes", {"id": 9, "kind": int(NodeKind.TEXT_CONSTANT),
                                             "intention": "i" * 3977, "activated": 1}),
            encode_catalog_row("text_constants", {"node_id": 9, "value": "v" * 4045}),
        ]
        large_reference, large_direct = self.buffer(size), self.buffer(size)
        for target in (large_reference, large_direct):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, large_reference, [("put", *record) for record in large_records], **large_options,
            max_edits=2, max_edit_bytes=sum(len(record[2]) for record in large_records)), [1, 1])
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, large_direct, [{"op": "constant", "id": 9, "value": "v" * 4045,
                                         "intention": "i" * 3977}],
                **large_options, max_operations=1, auto_split_creations=True, allocate_overflow=True),
                {"nodes": 1, "edges": 0})
        large_scan = scan | {"max_value_bytes": 4061, "max_total_bytes": 10000}
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, large_reference, range(1, 10), **large_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, large_direct, range(1, 10), **large_scan)) as b:
            self.assertEqual(list(a), list(b))

    def test_inventory_and_rejections_preserve_inputs(self):
        records, before, file_id, _, trees = self.fixture()
        args = self.arguments(records, trees)
        ws = args[0]
        original_set = self.contents(ws, self.call(6, 11, ws)[1])
        roots = self.contents(args[1], 16)
        sequence = self.contents(args[6], 64)
        self.assertEqual(self.call(68, 1, *args), (0, 6))
        self.assertEqual(self.values(args[10]), [2, 4, 5, 7, 8, 9])
        self.assertEqual(self.values(args[12]), [2, 4, 5, 7, 8, 9])
        one_root = self.buffer(8)
        self.write(one_root, (2).to_bytes(8, "little"))
        one = list(trees)
        one[1] = one_root
        args2 = self.arguments(records, one, [4, 7, 9])
        self.assertEqual(self.call(68, 1, *args2), (0, 6))
        for other in ([4, 7, 7], [4, 7, 3], [4, 7, 0], [4, 7, 8]):
            bad = self.arguments(records, one, other)
            self.assertEqual(self.call(68, 1, *bad)[0], 17)
            self.assertEqual(self.values(bad[11]), other)
        missing = self.arguments(records, one, [4, 7])
        self.assertEqual(self.call(68, 1, *missing)[0], 17)
        self.assertEqual(self.values(missing[11]), [4, 7])
        for index in (8, 10, 12, 13):
            bad = args.copy()
            bad[index] = self.vector([])
            self.assertNotEqual(self.call(68, 1, *bad)[0], 0)
        self.write(args[1], roots)
        self.assertEqual(self.contents(ws, len(original_set)), original_set)
        self.assertEqual(self.contents(args[1], 16), roots)
        self.assertEqual(self.contents(args[6], 64), sequence)
        self.assertEqual(self.read_locked(file_id), before)
        document = generate()
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/multi-bitmap-transaction.json").read_text()),
                         document)
        for item in document["public_functions"]:
            functions = inspect_function(self.root / "transaction.sqlite", item["node_id"])["functions"]
            signature = next(function["signature"] for function in functions if function["node_id"] == item["node_id"])
            self.assertTrue(all(argument["intention"] for argument in signature["parameters"]))
            self.assertTrue(signature["returns"][0]["intention"])
        expected_exports = list(range(1, 254))
        self.assertEqual(json.loads(self.transaction_manifests["shared"].read_text())["exports"], expected_exports)
        intentions = read_library(self.loaded[68]._name)
        self.assertEqual([item["external_id"] for item in intentions["exports"]], expected_exports)
        coordinator = generate_graph_phase_coordinator()
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/graph-phase-coordinator.json").read_text()),
                         coordinator)
        self.assertEqual([item["external_id"] for item in read_library(self.loaded[79]._name)["exports"]],
                         [1, 2, 3, 4, 5, 6, 7, 8, 9])
        for exported in coordinator["public_functions"]:
            signature = inspect_function(self.root / "graph-phase-coordinator.sqlite",
                                         exported["node_id"])["functions"][0]["signature"]
            self.assertTrue(all(argument["intention"] for argument in signature["parameters"]))
            self.assertTrue(signature["returns"][0]["intention"])

    def test_gubid_stages_inline_value_in_private_tree(self):
        _, before, file_id, cache, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        source, root, leaf, work, envelope = self.buffer(3), self.buffer(), self.buffer(), self.buffer(), self.buffer(35)
        self.write(source, b"abc")
        args = [ws, 2, 2, source, root, leaf, work, envelope]
        for index, replacement in ((3, cache), (5, root), (7, self.buffer(34)), (1, 999)):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 3, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        full = args.copy()
        full[3], full[7] = self.buffer(4064), self.buffer(4096)
        self.assertEqual(self.call(68, 3, *full), (0, -1))
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(68, 3, *args), (0, 1))
        self.assertEqual(self.call(68, 3, *args), (0, 0))
        self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 1))
        self.assertEqual(self.call(13, 3, leaf, 2), (0, 35))
        self.assertEqual(self.contents(source, 3), b"abc")
        delete = [ws, 2, 2, root, leaf]
        self.assertNotEqual(self.call(68, 4, ws, 2, 2, root, root)[0], 0)
        self.assertEqual(self.call(68, 4, *delete), (0, 1))
        after = self.contents(ws, size)
        self.assertEqual(self.call(68, 4, *delete), (0, 0))
        self.assertEqual(self.contents(ws, size), after)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_validates_and_stages_inline_node_record(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        _, _, node = encode_catalog_row(
            "raw_nodes", {"id": 2, "kind": int(NodeKind.BLOCK), "intention": "node", "activated": 1})
        source, root, leaf, work, envelope = (
            self.buffer(len(node)), self.buffer(), self.buffer(), self.buffer(), self.buffer(len(node) + 32))
        args = [ws, 2, 2, source, root, leaf, work, envelope]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        for invalid in (b"X" + node[1:], node[:-1] + b"\xff"):
            self.write(source, invalid)
            self.assertNotEqual(self.call(68, 7, *args)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        self.write(source, node)
        self.assertEqual(self.call(68, 7, *args), (0, 1))
        self.assertEqual(self.call(68, 7, *args), (0, 0))
        self.assertEqual(self.contents(source, len(node)), node)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_encodes_and_stages_node_fields(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        private, text, record, root, leaf, work, envelope = (
            self.buffer(size), self.buffer(6), self.buffer(36), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(68))
        self.write(text, b"xhi\xc3\xa9y")
        for count, kind in ((9, NodeKind.BLOCK), (10, NodeKind.BLOCK), (10, NodeKind.BYTES_CONSTANT)):
            _, key, expected = encode_catalog_row(
                "raw_nodes", {"id": 2, "kind": int(kind), "intention": "hi\u00e9", "activated": 1},
                table_count=count)
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, 2, key, int(kind), 1, text, 1, 4, record, root, leaf, work, envelope, count]
            self.assertEqual(self.call(68, 14, *args), (0, 1))
            self.assertEqual(self.contents(record, 36), expected)
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, 68))
            self.assertEqual(self.contents(envelope, 68)[32:], expected)
            self.assertEqual(self.call(68, 14, *args), (0, 0))
            self.assertEqual(self.contents(text, 6), b"xhi\xc3\xa9y")
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        args = [private, 2, 2, int(NodeKind.BYTES_CONSTANT), 1, text, 1, 4,
                record, root, leaf, work, envelope, 9]
        for index, value in ((13, 9), (13, 8), (2, 0), (5, record), (4, 2)):
            invalid = args.copy()
            invalid[3] = int(NodeKind.BLOCK)
            invalid[index] = value
            if index == 13 and value == 9:
                invalid[3] = int(NodeKind.BYTES_CONSTANT)
            self.assertNotEqual(self.call(68, 14, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        self.write(text, b"xhi\xff\xffy")
        args[3] = int(NodeKind.BLOCK)
        self.assertNotEqual(self.call(68, 14, *args)[0], 0)
        self.assertEqual(self.contents(private, size), saved)
        long_text, long_record, long_envelope = self.buffer(4032), self.buffer(4064), self.buffer(4096)
        self.write(long_text, b"x" * 4032)
        large = [private, 2, 2, int(NodeKind.BLOCK), 1, long_text, 0, 4032,
                 long_record, root, leaf, work, long_envelope, 9]
        self.assertEqual(self.call(68, 14, *large), (0, -1))
        self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_encodes_and_stages_integer_fields(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        private, record, root, leaf, work, envelope = (
            self.buffer(size), self.buffer(24), self.buffer(), self.buffer(), self.buffer(), self.buffer(56))
        for value in (-(2**63), -1, 0, 1, 2**63 - 1):
            _, key, expected = encode_catalog_row("integer_constants", {"node_id": 2, "value": value})
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, 2, key, value, record, root, leaf, work, envelope]
            self.assertEqual(self.call(68, 29, *args), (0, 1))
            self.assertEqual(self.contents(record, 24), expected)
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, 56))
            self.assertEqual(self.contents(envelope, 56)[32:], expected)
            self.assertEqual(self.call(68, 29, *args), (0, 0))
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        args = [private, 2, 2, 1, record, root, leaf, work, envelope]
        for index, value in ((2, 0), (4, root), (4, self.buffer(23)), (5, leaf)):
            invalid = args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 29, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_encodes_and_stages_binding_fields(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        private, root, leaf, work = self.buffer(size), self.buffer(), self.buffer(), self.buffer()
        examples = (
            (30, [0, 0], "public_functions", {"node_id": 2, "external_id": None}),
            (30, [1, 2**63 - 1], "public_functions", {"node_id": 2, "external_id": 2**63 - 1}),
            (31, [3, 4, 0, 0], "library_imports",
             {"local_node_id": 2, "library_id": 3, "external_id": 4, "source": 0, "bundle_version": None}),
            (31, [3, 4, 1, 7], "library_imports",
             {"local_node_id": 2, "library_id": 3, "external_id": 4, "source": 1, "bundle_version": 7}),
        )
        for operation, fields, name, row in examples:
            _, key, expected = encode_catalog_row(name, row)
            record, envelope = self.buffer(len(expected)), self.buffer(len(expected) + 32)
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, 2, key, *fields, record, root, leaf, work, envelope]
            self.assertEqual(self.call(68, operation, *args), (0, 1))
            self.assertEqual(self.contents(record, len(expected)), expected)
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, len(expected) + 32))
            self.assertEqual(self.contents(envelope, len(expected) + 32)[32:], expected)
            self.assertEqual(self.call(68, operation, *args), (0, 0))
        invalid_cases = (
            (30, [0, 1]), (30, [1, 0]), (30, [1, -1]), (30, [2, 1]),
            (31, [0, 4, 0, 0]), (31, [3, 0, 0, 0]), (31, [3, 4, 0, 1]),
            (31, [3, 4, 1, 0]), (31, [3, 4, 2, 1]),
        )
        for operation, fields in invalid_cases:
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            length = 24 if operation == 30 else 40
            args = [private, 2, 2, *fields, self.buffer(length), root, leaf, work, self.buffer(length + 32)]
            self.assertNotEqual(self.call(68, operation, *args)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        for operation, fields, length in ((30, [0, 0], 24), (31, [3, 4, 0, 0], 40)):
            args = [private, 2, 2, *fields, self.buffer(length), root, leaf, work, self.buffer(length + 32)]
            record_index = 5 if operation == 30 else 7
            for index, value in ((2, 0), (record_index, root), (record_index, self.buffer(length - 1))):
                invalid = args.copy()
                invalid[index] = value
                self.assertNotEqual(self.call(68, operation, *invalid)[0], 0)
                self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_encodes_and_stages_metadata_fields(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        private, record, root, leaf, work, envelope = (
            self.buffer(size), self.buffer(40), self.buffer(), self.buffer(), self.buffer(), self.buffer(72))
        examples = (
            ([0, 0, 0, 0, 0, 0],
             {"singleton": 1, "entry_function_id": None, "language_version": None, "library_id": None}),
            ([1, 2, 1, -(2**63), 1, 2**63 - 1],
             {"singleton": 1, "entry_function_id": 2, "language_version": -(2**63), "library_id": 2**63 - 1}),
        )
        for fields, row in examples:
            _, key, expected = encode_catalog_row("metadata", row)
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, 2, *fields, record, root, leaf, work, envelope]
            self.assertEqual(self.call(68, 32, *args), (0, 0))
            self.assertEqual(self.contents(record, 40), expected)
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, 72))
            self.assertEqual(self.contents(envelope, 72)[32:], expected)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        args = [private, 2, 0, 0, 0, 0, 0, 0, record, root, leaf, work, envelope]
        for index, value in ((2, 2), (3, 1), (4, -1), (7, 1), (8, root), (8, self.buffer(39))):
            invalid = args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 32, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        invalid = args.copy()
        invalid[6] = 1
        self.assertNotEqual(self.call(68, 32, *invalid)[0], 0)
        self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_encodes_and_stages_constant_fields(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        private, source, root, leaf, work = (
            self.buffer(size), self.buffer(5), self.buffer(), self.buffer(), self.buffer())
        self.write(source, b"x\xc3\xa9\xffy")
        for table, count, length, name, value in (
                (5, 9, 2, "text_constants", "\u00e9"),
                (5, 10, 0, "text_constants", ""),
                (10, 10, 3, "bytes_constants", b"\xc3\xa9\xff")):
            _, key, expected = encode_catalog_row(name, {"node_id": 2, "value": value}, table_count=count)
            record, envelope = self.buffer(len(expected)), self.buffer(len(expected) + 32)
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, 2, key, source, 1, length, record, root, leaf, work, envelope, table, count]
            self.assertEqual(self.call(68, 33, *args), (0, 1))
            self.assertEqual(self.contents(record, len(expected)), expected)
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, len(expected) + 32))
            self.assertEqual(self.contents(envelope, len(expected) + 32)[32:], expected)
            self.assertEqual(self.call(68, 33, *args), (0, 0))
            self.assertEqual(self.contents(source, 5), b"x\xc3\xa9\xffy")
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        record, envelope = self.buffer(18), self.buffer(50)
        args = [private, 2, 2, source, 1, 2, record, root, leaf, work, envelope, 5, 9]
        for index, value in ((2, 0), (3, record), (4, -1), (5, 3), (6, self.buffer(17)),
                             (7, leaf), (11, 6), (11, 10), (12, 8)):
            invalid = args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 33, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_validates_and_stages_signed_edge_records(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        private, source, root, leaf, work, envelope = (
            self.buffer(size), self.buffer(56), self.buffer(), self.buffer(), self.buffer(), self.buffer(88))
        for edge_id in (1, -1, 0, -(2**63)):
            table, key, edge = encode_catalog_row(
                "edges", {"id": edge_id, "source_id": 1, "target_id": 2, "kind": 2, "position": -1})
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            self.write(source, edge)
            args = [private, 2, key, source, root, leaf, work, envelope, table]
            invalid = args.copy()
            invalid[2] = key + 1
            self.assertNotEqual(self.call(68, 8, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
            self.assertEqual(self.call(68, 8, *args)[0], 0)
            self.assertEqual(self.contents(source, len(edge)), edge)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_encodes_and_stages_edge_fields(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        private, record, root, leaf, work, envelope = (
            self.buffer(size), self.buffer(56), self.buffer(), self.buffer(), self.buffer(), self.buffer(88))
        for edge_id, roots in ((1, (2, 0, 0)), (-1, (0, 2, 0)), (0, (0, 0, 2)),
                               (-(2**63), (0, 0, 2)), (2**63 - 1, (2, 0, 0))):
            position = -(2**63) if edge_id == 0 else 2**63 - 1
            _, key, expected = encode_catalog_row(
                "edges", {"id": edge_id, "source_id": 1, "target_id": 2, "kind": 2, "position": position})
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, *roots, edge_id, 1, 2, 2, position, record, root, leaf, work, envelope]
            self.assertEqual(self.call(68, 13, *args), (0, 0 if key == 1 else 1))
            self.assertEqual(self.contents(record, 56), expected)
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 3, leaf, key), (0, 88))
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, 88))
            self.assertEqual(self.contents(envelope, 88)[32:], expected)
            self.assertEqual(self.call(68, 13, *args), (0, 0))
            delete = [private, *roots, edge_id, root, leaf]
            self.assertNotEqual(self.call(68, 16, private, *roots, edge_id, root, root)[0], 0)
            self.assertEqual(self.call(68, 16, *delete), (0, 1))
            after = self.contents(private, size)
            self.assertEqual(self.call(68, 16, *delete), (0, 0))
            self.assertEqual(self.contents(private, size), after)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        args = [private, 2, 0, 0, 1, 0, 2, 2, 0, record, root, leaf, work, envelope]
        self.assertNotEqual(self.call(68, 13, *args)[0], 0)
        self.assertEqual(self.contents(private, size), saved)
        args[5] = 1
        args[9] = private
        self.assertNotEqual(self.call(68, 13, *args)[0], 0)
        self.assertEqual(self.contents(private, size), saved)
        args[9] = root
        self.assertNotEqual(self.call(68, 13, *args)[0], 0)
        self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_validates_and_stages_inline_catalog_records(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        examples = (
            ("metadata", {"singleton": 1, "entry_function_id": None, "language_version": 7, "library_id": 1}),
            ("integer_constants", {"node_id": 2, "value": -(2**63)}),
            ("text_constants", {"node_id": 2, "value": "\u00e9"}),
            ("bytes_constants", {"node_id": 2, "value": b"\x00\xff"}),
            ("public_functions", {"node_id": 2, "external_id": None}),
            ("library_imports", {"local_node_id": 2, "library_id": 2, "external_id": 3,
                                 "source": 0, "bundle_version": None}),
        )
        for name, row in examples:
            table, key, record = encode_catalog_row(name, row, table_count=10)
            private, source, root, leaf, work, envelope = (
                self.buffer(size), self.buffer(len(record)), self.buffer(), self.buffer(), self.buffer(),
                self.buffer(len(record) + 32))
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, 2, key, source, root, leaf, work, envelope, table]
            self.write(source, b"X" + record[1:])
            self.assertNotEqual(self.call(68, 10, *args)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
            self.write(source, record)
            invalid_table = args.copy()
            invalid_table[8] = 2
            self.assertNotEqual(self.call(68, 10, *invalid_table)[0], 0)
            if table == 1:
                invalid_key = args.copy()
                invalid_key[2] = 2
                self.assertNotEqual(self.call(68, 10, *invalid_key)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
            self.assertEqual(self.call(68, 10, *args)[0], 0)
            self.assertEqual(self.contents(source, len(record)), record)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_inline_catalog_validation_matches_python_mutations(self):
        from gubid.catalog_interchange import decode_catalog_record

        _, _, _, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        examples = (
            ("metadata", {"singleton": 1, "entry_function_id": None, "language_version": 7, "library_id": 1}),
            ("integer_constants", {"node_id": 2, "value": -1}),
            ("text_constants", {"node_id": 2, "value": "a"}),
            ("bytes_constants", {"node_id": 2, "value": b"a"}),
            ("public_functions", {"node_id": 2, "external_id": 1}),
            ("library_imports", {"local_node_id": 2, "library_id": 2, "external_id": 3,
                                 "source": 0, "bundle_version": None}),
        )
        for name, row in examples:
            table, key, record = encode_catalog_row(name, row, table_count=10)
            private, source, root, leaf, work, envelope = (
                self.buffer(size), self.buffer(len(record)), self.buffer(), self.buffer(), self.buffer(),
                self.buffer(len(record) + 32))
            args = [private, 2, key, source, root, leaf, work, envelope, table]
            for offset, byte in enumerate(record):
                for replacement in {byte ^ 1, 255}:
                    mutated = record[:offset] + bytes((replacement,)) + record[offset + 1:]
                    try:
                        decode_catalog_record(table, key, mutated, table_count=10)
                        expected = True
                    except ValueError:
                        expected = False
                    self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
                    self.write(source, mutated)
                    error, result = self.call(68, 10, *args)
                    self.assertEqual(error == 0 and result != -1, expected, (name, offset, replacement))
                    self.assertEqual(self.call(68, 12, 10, table, key, source)[0] == 0,
                                     expected, (name, offset, replacement))

    def test_gubid_graph_record_validation_matches_python_mutations(self):
        from gubid.catalog_interchange import decode_catalog_record

        examples = [
            ("raw_nodes", {"id": 2, "kind": int(NodeKind.BLOCK), "intention": "\u00e9", "activated": 1}),
            ("raw_nodes", {"id": 2, "kind": int(NodeKind.BYTES_CONSTANT), "intention": "", "activated": 1}),
        ]
        examples.extend(
            ("edges", {"id": edge, "source_id": 1, "target_id": 2, "kind": 2, "position": -1})
            for edge in (1, -1, 0, -(2**63)))
        for name, row in examples:
            table, key, record = encode_catalog_row(name, row, table_count=10)
            source = self.buffer(len(record))
            for count in (9, 10):
                self.write(source, record)
                expected = not (count == 9 and row.get("kind") == int(NodeKind.BYTES_CONSTANT)
                                and name == "raw_nodes")
                self.assertEqual(self.call(68, 12, count, table, key, source)[0] == 0, expected)
                self.assertEqual(self.contents(source, len(record)), record)
                for offset, byte in enumerate(record):
                    for replacement in {byte ^ 1, 255}:
                        mutated = record[:offset] + bytes((replacement,)) + record[offset + 1:]
                        try:
                            decode_catalog_record(table, key, mutated, table_count=count)
                            expected = True
                        except ValueError:
                            expected = False
                        self.write(source, mutated)
                        self.assertEqual(self.call(68, 12, count, table, key, source)[0] == 0,
                                         expected, (name, count, offset, replacement))
                        self.assertEqual(self.contents(source, len(mutated)), mutated)
            self.write(source, record)
            self.assertNotEqual(self.call(68, 12, 8, table, key, source)[0], 0)
            self.assertNotEqual(self.call(68, 12, 10, table, 0, source)[0], 0)
            self.assertNotEqual(self.call(68, 12, 10, 11, key, source)[0], 0)
            if name == "edges":
                self.assertNotEqual(self.call(68, 12, 10, table, key + 1, source)[0], 0)

        _, key, record = encode_catalog_row("bytes_constants", {"node_id": 2, "value": b"a"}, table_count=10)
        source = self.buffer(len(record))
        self.write(source, record)
        self.assertNotEqual(self.call(68, 12, 9, 10, key, source)[0], 0)
        self.assertEqual(self.call(68, 12, 10, 10, key, source), (0, 0))

    def test_gubid_extracts_primary_rows_from_edge_records(self):
        examples = (1, -1, 0, -(2**63), 2**63 - 1)
        packed, expected = bytearray(), bytearray()
        for edge in examples:
            position = -(2**63) if edge == 0 else 2**63 - 1
            table, key, record = encode_catalog_row(
                "edges", {"id": edge, "source_id": 1, "target_id": 2, "kind": 2, "position": position})
            packed.extend(table.to_bytes(8, "little") + key.to_bytes(8, "little") + record)
            expected.extend((1).to_bytes(8, "little") + (2).to_bytes(8, "little"))
            expected.extend((int(position < 0), int(edge < 0)))
            expected.extend(b"\0" * 6)
            for value in (position, edge):
                expected.extend(((-value - 1) if value < 0 else value).to_bytes(8, "little"))
        source, output, scratch = self.buffer(len(packed)), self.buffer(len(expected)), self.buffer(56)
        self.write(source, bytes(packed))
        self.assertEqual(self.call(68, 17, source, output, scratch), (0, len(examples)))
        self.assertEqual(self.contents(output, len(expected)), bytes(expected))
        self.assertEqual(self.contents(source, len(packed)), bytes(packed))
        for offset, replacement in ((0, 4), (8, 2), (16, ord("X")), (25, 2), (56, 3)):
            invalid = bytearray(packed)
            invalid[offset] = replacement
            self.write(source, bytes(invalid))
            self.assertNotEqual(self.call(68, 17, source, output, scratch)[0], 0)
        self.assertNotEqual(self.call(68, 17, source, source, scratch)[0], 0)
        self.assertNotEqual(self.call(68, 17, source, self.buffer(39), scratch)[0], 0)
        self.assertEqual(self.call(68, 17, self.buffer(0), self.buffer(0), scratch), (0, 0))

    def test_gubid_scans_staged_edge_tree(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        original = self.contents(ws, size)
        private, root, leaf, work, record, envelope = (
            self.buffer(size), self.buffer(), self.buffer(), self.buffer(), self.buffer(56), self.buffer(88))
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        self.assertEqual(self.call(68, 4, private, 2, 1, root, leaf), (0, 1))
        expected = bytearray()
        for edge in (1, 2):
            _, key, data = encode_catalog_row(
                "edges", {"id": edge, "source_id": 1, "target_id": 2, "kind": 2, "position": -edge})
            self.assertEqual(self.call(68, 13, private, 2, 0, 0, edge, 1, 2, 2, -edge,
                                       record, root, leaf, work, envelope), (0, 1))
            expected.extend((3).to_bytes(8, "little") + key.to_bytes(8, "little") + data)
        saved = self.contents(private, size)
        output, overflow, short = self.buffer(144), self.buffer(), self.buffer(32)
        args = [private, 2, 3, 2, 1, 0, output, root, leaf, overflow, short, envelope, record]
        self.assertEqual(self.call(68, 18, *args), (0, 2))
        self.assertEqual(self.contents(output, 144), bytes(expected))
        self.assertEqual(self.contents(private, size), saved)
        count = args.copy()
        count[4], count[6] = 0, self.buffer(0)
        self.assertEqual(self.call(68, 18, *count), (0, 2))
        for index, value in ((2, 8), (3, 1), (5, 1), (6, private)):
            invalid = args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 18, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        edge = bytes(expected[16:72])
        self.write(overflow, self.fragment(0, edge))
        self.assertEqual(self.call(18, 5, private, 8, overflow), (0, 0))
        self.assertEqual(self.call(23, 2, 56, 8, short), (0, 0))
        self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
        self.assertEqual(self.call(13, 5, leaf, 1, short, 0, 32, work), (0, 0))
        self.assertEqual(self.call(18, 5, private, 5, leaf), (0, 0))
        overflow_state = self.contents(private, size)
        args[3], args[6] = 1, self.buffer(72)
        self.assertEqual(self.call(68, 18, *args), (0, 1))
        self.assertEqual(self.contents(args[6], 72), bytes(expected[:72]))
        self.assertEqual(self.contents(private, size), overflow_state)
        self.assertEqual(self.contents(ws, size), original)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_scans_all_edge_partitions(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        original = self.contents(ws, size)
        private, root, leaf, work, record, envelope, overflow, short = (
            self.buffer(size), self.buffer(), self.buffer(), self.buffer(), self.buffer(56),
            self.buffer(88), self.buffer(), self.buffer(32))
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        for page in (5, 7, 3):
            self.assertEqual(self.call(18, 5, private, page, leaf)[0], 0)
        self.assertEqual(self.call(14, 1, root, 3), (0, 0))
        self.assertEqual(self.call(18, 5, private, 6, root)[0], 0)
        for edge in (1, -1, 0, -(2**63)):
            self.assertEqual(self.call(68, 13, private, 2, 4, 6, edge, 1, 2, 2, -1,
                                       record, root, leaf, work, envelope), (0, 1))
        saved = self.contents(private, size)
        empty, empty_rows = self.buffer(0), self.buffer(0)
        args = [private, 2, 4, 6, 4, 0, empty, empty_rows, root, leaf, overflow, short, envelope, record]
        self.assertEqual(self.call(68, 19, *args), (0, 4))
        args[5], args[6], args[7] = 1, self.buffer(4 * 72), self.buffer(4 * 40)
        self.assertEqual(self.call(68, 19, *args), (0, 4))
        physical = bytearray()
        for edge in (1, -1, -(2**63), 0):
            table, key, data = encode_catalog_row(
                "edges", {"id": edge, "source_id": 1, "target_id": 2, "kind": 2, "position": -1})
            physical.extend(table.to_bytes(8, "little") + key.to_bytes(8, "little") + data)
        self.assertEqual(self.contents(args[6], 288), bytes(physical))
        extracted = self.buffer(4 * 40)
        self.assertEqual(self.call(68, 17, args[6], extracted, record), (0, 4))
        self.assertEqual(self.contents(args[7], 160), self.contents(extracted, 160))
        for index, value in ((4, 3), (7, args[6]), (6, self.buffer(3 * 72)), (7, self.buffer(3 * 40))):
            invalid = args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 19, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), original)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_stages_overflow_pages_on_private_set(self):
        _, before, file_id, cache, ws, _, _, _, _, _ = self.rooted_overflow_fixture(20)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, overflow, bitmap, target = (self.buffer() for _ in range(4))
        value, pages = self.buffer(4061), self.buffer(16)
        data = b"x" * 4061
        self.write(value, data)
        self.write(pages, (4).to_bytes(8, "little") + (8).to_bytes(8, "little"))
        indexes, images = self.buffer(16), self.buffer(8192)
        args = [ws, sequence, descriptor, ids, verify, value, pages, overflow, bitmap, target, indexes, images]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        for index, replacement in ((5, cache), (6, self.buffer(8)), (7, bitmap)):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 5, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        private, duplicate = self.buffer(size), self.buffer(16)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        self.write(duplicate, (4).to_bytes(8, "little") * 2)
        invalid = args.copy()
        invalid[0], invalid[6] = private, duplicate
        self.assertNotEqual(self.call(68, 5, *invalid)[0], 0)
        self.assertNotEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(68, 5, *args), (0, 2))
        self.assertEqual(self.call(18, 4, ws, 4, overflow), (0, 1))
        self.assertEqual(self.call(20, 3, overflow), (0, 8))
        self.assertEqual(self.call(18, 4, ws, 8, overflow), (0, 1))
        self.assertEqual(self.call(20, 3, overflow), (0, 0))
        self.assertEqual(self.contents(value, len(data)), data)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_validates_overflow_node_before_staging(self):
        _, before, file_id, _, ws, _, _, _, _, _ = self.rooted_overflow_fixture(20)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, overflow, bitmap, target = (self.buffer() for _ in range(4))
        _, _, node = encode_catalog_row(
            "raw_nodes", {"id": 2, "kind": int(NodeKind.BLOCK), "intention": "x" * 4029, "activated": 1})
        value, pages = self.buffer(len(node)), self.buffer(16)
        self.write(value, b"X" + node[1:])
        self.write(pages, (4).to_bytes(8, "little") + (8).to_bytes(8, "little"))
        indexes, images = self.buffer(16), self.buffer(8192)
        args = [ws, sequence, descriptor, ids, verify, value, pages, overflow, bitmap, target, indexes, images]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        self.assertNotEqual(self.call(68, 9, *args)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        self.write(value, node)
        self.assertEqual(self.call(68, 9, *args), (0, 2))
        self.assertEqual(self.contents(value, len(node)), node)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_encodes_node_fields_to_overflow_pages(self):
        _, before, file_id, _, ws, _, _, _, _, _ = self.rooted_overflow_fixture(20)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, overflow, bitmap, target = (self.buffer() for _ in range(4))
        text, record, pages, indexes, images, output = (
            self.buffer(4029), self.buffer(4061), self.buffer(16), self.buffer(16),
            self.buffer(8192), self.buffer(4061))
        self.write(text, b"x" * 4029)
        self.write(pages, (4).to_bytes(8, "little") + (8).to_bytes(8, "little"))
        _, _, expected = encode_catalog_row(
            "raw_nodes", {"id": 2, "kind": int(NodeKind.BLOCK), "intention": "x" * 4029, "activated": 1})
        args = [ws, sequence, descriptor, ids, verify, int(NodeKind.BLOCK), 1, text, 0, 4029,
                record, pages, overflow, bitmap, target, indexes, images, 9]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        for index, value in ((5, int(NodeKind.BYTES_CONSTANT)), (17, 8), (7, record), (6, 2)):
            invalid = args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 15, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        self.write(text, b"\xff" + b"x" * 4028)
        self.assertNotEqual(self.call(68, 15, *args)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        self.write(text, b"x" * 4029)
        private, duplicate = self.buffer(size), self.buffer(16)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        self.write(duplicate, (4).to_bytes(8, "little") * 2)
        invalid = args.copy()
        invalid[0], invalid[11] = private, duplicate
        self.assertNotEqual(self.call(68, 15, *invalid)[0], 0)
        self.assertNotEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(68, 15, *args), (0, 2))
        self.assertEqual(self.contents(record, 4061), expected)
        self.assertEqual(self.call(18, 4, ws, 4, overflow), (0, 1))
        self.assertEqual(self.call(20, 3, overflow), (0, 8))
        self.assertEqual(self.call(20, 4, overflow, 0, output, 0, 4060), (0, 4060))
        self.assertEqual(self.call(18, 4, ws, 8, overflow), (0, 1))
        self.assertEqual(self.call(20, 4, overflow, 0, output, 4060, 1), (0, 1))
        self.assertEqual(self.contents(output, 4061), expected)
        self.assertEqual(self.contents(text, 4029), b"x" * 4029)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_stages_and_links_node_overflow_fields(self):
        _, before, file_id, _, ws, _, _, _, _, _ = self.rooted_overflow_fixture(20)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, overflow, bitmap, target = (self.buffer() for _ in range(4))
        pages, indexes, images, output = self.buffer(16), self.buffer(16), self.buffer(8192), self.buffer(4061)
        self.write(pages, (4).to_bytes(8, "little") + (8).to_bytes(8, "little"))
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        for kind, count in ((NodeKind.BLOCK, 9), (NodeKind.BYTES_CONSTANT, 10)):
            private, source, record = self.buffer(size), self.buffer(4029), self.buffer(4061)
            root, leaf, work, envelope = self.buffer(), self.buffer(), self.buffer(), self.buffer(32)
            self.write(source, b"x" * 4029)
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, sequence, descriptor, ids, verify, int(kind), 1, source, 0, 4029,
                    record, pages, overflow, bitmap, target, indexes, images, count, 2, 43,
                    root, leaf, work, envelope]
            for index, value in ((19, 0), (20, source), (17, 8), (6, 2), (8, -1)):
                invalid = args.copy()
                invalid[index] = value
                self.assertNotEqual(self.call(68, 37, *invalid)[0], 0)
                self.assertEqual(self.contents(private, size), saved)
            if kind == NodeKind.BYTES_CONSTANT:
                invalid = args.copy()
                invalid[17] = 9
                self.assertNotEqual(self.call(68, 37, *invalid)[0], 0)
                self.assertEqual(self.contents(private, size), saved)
            self.write(source, b"\xff" + b"x" * 4028)
            self.assertNotEqual(self.call(68, 37, *args)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
            self.write(source, b"x" * 4029)
            _, _, expected = encode_catalog_row(
                "raw_nodes", {"id": 43, "kind": int(kind), "intention": "x" * 4029, "activated": 1},
                table_count=count)
            self.assertEqual(self.call(68, 37, *args), (0, 1))
            self.assertEqual(self.contents(record, 4061), expected)
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, 43, envelope, 0), (0, 32))
            self.assertEqual(self.call(23, 4, envelope), (0, len(expected)))
            self.assertEqual(self.call(23, 5, envelope), (0, 4))
            self.assertEqual(self.call(21, 5, private, 4, overflow, output, 0), (0, len(expected)))
            self.assertEqual(self.contents(output, len(expected)), expected)
            if count == 10:
                full = self.buffer(size)
                self.assertEqual(self.call(6, 15, ws, 0, full, 0, size), (0, 0))
                link = [full, 2, 0, 6, 6, root, leaf, work, envelope]
                for key in range(100, 200):
                    link[2] = key
                    if self.call(68, 35, *link) == (0, -1):
                        break
                else:
                    self.fail("Expected the leaf to reach its capacity")
                full_before = self.contents(full, size)
                args[0] = full
                self.assertEqual(self.call(68, 37, *args), (0, -1))
                self.assertNotEqual(self.contents(full, size), full_before)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_encodes_constant_fields_to_overflow_pages(self):
        _, before, file_id, _, ws, _, _, _, _, _ = self.rooted_overflow_fixture(20)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, overflow, bitmap, target = (self.buffer() for _ in range(4))
        pages, indexes, images, output = self.buffer(16), self.buffer(16), self.buffer(8192), self.buffer(4061)
        self.write(pages, (4).to_bytes(8, "little") + (8).to_bytes(8, "little"))
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        for table, count, content in ((5, 9, b"x" * 4045), (10, 10, b"\xff" + b"x" * 4044)):
            private, source, record = self.buffer(size), self.buffer(len(content)), self.buffer(4061)
            self.write(source, content)
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, sequence, descriptor, ids, verify, source, 0, len(content), record, pages,
                    overflow, bitmap, target, indexes, images, table, count]
            for index, value in ((5, record), (6, -1), (8, self.buffer(4060)), (15, 4), (16, 8)):
                invalid = args.copy()
                invalid[index] = value
                self.assertNotEqual(self.call(68, 34, *invalid)[0], 0)
                self.assertEqual(self.contents(private, size), saved)
            if table == 10:
                invalid = args.copy()
                invalid[16] = 9
                self.assertNotEqual(self.call(68, 34, *invalid)[0], 0)
                self.assertEqual(self.contents(private, size), saved)
            else:
                self.write(source, b"\xff" + content[1:])
                self.assertNotEqual(self.call(68, 34, *args)[0], 0)
                self.assertEqual(self.contents(private, size), saved)
                self.write(source, content)
            partial, duplicate = self.buffer(size), self.buffer(16)
            self.assertEqual(self.call(6, 15, ws, 0, partial, 0, size), (0, 0))
            self.write(duplicate, (4).to_bytes(8, "little") * 2)
            invalid = args.copy()
            invalid[0], invalid[9] = partial, duplicate
            self.assertNotEqual(self.call(68, 34, *invalid)[0], 0)
            self.assertNotEqual(self.contents(partial, size), saved)
            self.assertEqual(self.contents(ws, size), saved)
            name, value = ("text_constants", content.decode()) if table == 5 else ("bytes_constants", content)
            _, _, expected = encode_catalog_row(name, {"node_id": 2, "value": value}, table_count=count)
            self.assertEqual(self.call(68, 34, *args), (0, 2))
            self.assertEqual(self.contents(record, 4061), expected)
            self.assertEqual(self.call(18, 4, private, 4, overflow), (0, 1))
            self.assertEqual(self.call(20, 3, overflow), (0, 8))
            self.assertEqual(self.call(20, 4, overflow, 0, output, 0, 4060), (0, 4060))
            self.assertEqual(self.call(18, 4, private, 8, overflow), (0, 1))
            self.assertEqual(self.call(20, 4, overflow, 0, output, 4060, 1), (0, 1))
            self.assertEqual(self.contents(output, 4061), expected)
            self.assertEqual(self.contents(source, len(content)), content)
            root, leaf, work, envelope = self.buffer(), self.buffer(), self.buffer(), self.buffer(32)
            link = [private, 2, 43, len(expected), 4, root, leaf, work, envelope]
            staged = self.contents(private, size)
            for index, value in ((2, 0), (3, 0), (4, 0), (5, leaf), (8, self.buffer(31))):
                invalid = link.copy()
                invalid[index] = value
                self.assertNotEqual(self.call(68, 35, *invalid)[0], 0)
                self.assertEqual(self.contents(private, size), staged)
            self.assertEqual(self.call(68, 35, *link), (0, 1))
            self.assertEqual(self.call(68, 35, *link), (0, 0))
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, 43, envelope, 0), (0, 32))
            self.assertEqual(self.call(23, 3, envelope), (0, 1))
            self.assertEqual(self.call(23, 4, envelope), (0, len(expected)))
            self.assertEqual(self.call(23, 5, envelope), (0, 4))
            self.assertEqual(self.call(21, 5, private, 4, overflow, output, 0), (0, len(expected)))
            self.assertEqual(self.contents(output, len(expected)), expected)
            if table == 10:
                for key in range(100, 200):
                    link[2] = key
                    prior = self.contents(private, size)
                    result = self.call(68, 35, *link)
                    if result == (0, -1):
                        self.assertEqual(self.contents(private, size), prior)
                        break
                    self.assertEqual(result, (0, 1))
                else:
                    self.fail("Expected the leaf to reach its capacity")
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_stages_and_links_constant_overflow_fields(self):
        _, before, file_id, _, ws, _, _, _, _, _ = self.rooted_overflow_fixture(20)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, overflow, bitmap, target = (self.buffer() for _ in range(4))
        pages, indexes, images, output = self.buffer(16), self.buffer(16), self.buffer(8192), self.buffer(4061)
        self.write(pages, (4).to_bytes(8, "little") + (8).to_bytes(8, "little"))
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        for table, count, content in ((5, 9, b"x" * 4045), (10, 10, b"\xff" + b"x" * 4044)):
            private, source, record = self.buffer(size), self.buffer(len(content)), self.buffer(4061)
            root, leaf, work, envelope = self.buffer(), self.buffer(), self.buffer(), self.buffer(32)
            self.write(source, content)
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            args = [private, sequence, descriptor, ids, verify, source, 0, len(content), record, pages,
                    overflow, bitmap, target, indexes, images, table, count, 2, 43, root, leaf, work, envelope]
            for index, value in ((18, 0), (19, source), (16, 8), (15, 4), (7, -1)):
                invalid = args.copy()
                invalid[index] = value
                self.assertNotEqual(self.call(68, 36, *invalid)[0], 0)
                self.assertEqual(self.contents(private, size), saved)
            name, value = ("text_constants", content.decode()) if table == 5 else ("bytes_constants", content)
            _, _, expected = encode_catalog_row(name, {"node_id": 2, "value": value}, table_count=count)
            self.assertEqual(self.call(68, 36, *args), (0, 1))
            self.assertEqual(self.contents(record, 4061), expected)
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, 43, envelope, 0), (0, 32))
            self.assertEqual(self.call(23, 4, envelope), (0, len(expected)))
            self.assertEqual(self.call(23, 5, envelope), (0, 4))
            self.assertEqual(self.call(21, 5, private, 4, overflow, output, 0), (0, len(expected)))
            self.assertEqual(self.contents(output, len(expected)), expected)
            self.assertEqual(self.contents(source, len(content)), content)
            if table == 10:
                full = self.buffer(size)
                self.assertEqual(self.call(6, 15, ws, 0, full, 0, size), (0, 0))
                link = [full, 2, 0, 6, 6, root, leaf, work, envelope]
                for key in range(100, 200):
                    link[2] = key
                    if self.call(68, 35, *link) == (0, -1):
                        break
                else:
                    self.fail("Expected the leaf to reach its capacity")
                full_before = self.contents(full, size)
                args[0], args[18] = full, 43
                self.assertEqual(self.call(68, 36, *args), (0, -1))
                self.assertNotEqual(self.contents(full, size), full_before)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_validates_overflow_constants_before_staging(self):
        _, before, file_id, _, ws, _, _, _, _, _ = self.rooted_overflow_fixture(20)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, overflow, bitmap, target = (self.buffer() for _ in range(4))
        pages, indexes, images = self.buffer(16), self.buffer(16), self.buffer(8192)
        self.write(pages, (4).to_bytes(8, "little") + (8).to_bytes(8, "little"))
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        for name, content in (("text_constants", "x" * 4045), ("bytes_constants", b"x" * 4045)):
            table, _, record = encode_catalog_row(name, {"node_id": 2, "value": content}, table_count=10)
            private, value = self.buffer(size), self.buffer(len(record))
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            self.write(value, b"X" + record[1:])
            args = [private, sequence, descriptor, ids, verify, value, pages,
                    overflow, bitmap, target, indexes, images, table]
            self.assertNotEqual(self.call(68, 11, *args)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
            self.write(value, record)
            invalid_table = args.copy()
            invalid_table[12] = 4
            self.assertNotEqual(self.call(68, 11, *invalid_table)[0], 0)
            self.assertEqual(self.call(68, 11, *args), (0, 2))
            self.assertEqual(self.contents(value, len(record)), record)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_retires_bounded_overflow_chain(self):
        _, before, file_id, cache, ws, _, _, _, _, _ = self.rooted_overflow_fixture(20)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, overflow, bitmap, target = (self.buffer() for _ in range(4))
        indexes, images, markers = self.buffer(8), self.buffer(), self.buffer(13)
        args = [ws, sequence, descriptor, ids, verify, 6, 2, overflow, bitmap, target, indexes, images, markers]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        for index, replacement in ((12, cache), (12, self.buffer(12)), (7, bitmap), (6, -1)):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 6, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        private = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        limited = args.copy()
        limited[0], limited[6] = private, 1
        self.assertNotEqual(self.call(68, 6, *limited)[0], 0)
        self.assertNotEqual(self.contents(private, size), saved)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        self.write(overflow, self.fragment(6, b"def"))
        self.assertEqual(self.call(18, 5, private, 9, overflow)[0], 0)
        cyclic = args.copy()
        cyclic[0], cyclic[6] = private, 4
        self.assertNotEqual(self.call(68, 6, *cyclic)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(68, 6, *args), (0, 2))
        for page_id in (6, 9):
            self.assertEqual(self.call(18, 4, ws, page_id, overflow), (0, 0))
        self.assertEqual(self.read_locked(file_id), before)

    def test_aliases_before_scratch_mutation(self):
        records, before, file_id, cache, trees = self.fixture()
        args = self.arguments(records, trees, ())
        bytes_indices = (0, 1, 2, 3, 4, 5, 6, 7, 9)
        vector_indices = (8, 10, 11, 12, 13)
        originals = {i: self.contents(args[i], self.call(6, 11, args[i])[1]) for i in bytes_indices}
        vectors = {i: self.values(args[i]) for i in vector_indices}
        for group in (bytes_indices, vector_indices):
            for n, first in enumerate(group):
                for second in group[n + 1:]:
                    bad = args.copy()
                    bad[second] = bad[first]
                    self.assertNotEqual(self.call(68, 1, *bad)[0], 0)
        for index in bytes_indices[1:]:
            bad = args.copy()
            bad[index] = cache
            self.assertNotEqual(self.call(68, 1, *bad)[0], 0)
        for i in bytes_indices:
            self.assertEqual(self.contents(args[i], len(originals[i])), originals[i])
        for i in vector_indices:
            self.assertEqual(self.values(args[i]), vectors[i])
        self.assertEqual(self.read_locked(file_id), before)

    def test_staged_multi_range_tree_and_bitmap_changes(self):
        records = [(2, 5, 7), (7, 5, 3)]
        path, before, file_id, cache = self.database(12, records, releases={7: (6,), 3: (11,)})
        _, ws = self.call(18, 1, cache, 10)
        root, leaf, overflow, scratch = (self.buffer() for _ in range(4))
        envelope = self.buffer(32)
        for root_id, leaf_id, overflow_id in ((2, 5, 9), (4, 8, 10)):
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(18, 5, ws, root_id, root), (0, 1))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            self.assertEqual(self.call(23, 2, 3, overflow_id, envelope), (0, 0))
            self.assertEqual(self.call(13, 5, leaf, 1, envelope, 0, 32, scratch), (0, 1))
            self.assertEqual(self.call(18, 5, ws, leaf_id, leaf), (0, 1))
            self.write(overflow, self.fragment(0, b"abc"))
            self.assertEqual(self.call(18, 5, ws, overflow_id, overflow), (0, 1))
        roots = self.buffer(16)
        self.write(roots, (2).to_bytes(8, "little") + (4).to_bytes(8, "little"))
        trees = [ws, roots, self.buffer(), self.buffer(), self.buffer(), self.buffer(12)]
        args = self.arguments(records, trees)
        self.assertEqual(self.call(68, 1, *args), (0, 6))
        verify, image, bitmap, target = (self.buffer() for _ in range(4))
        common = [ws, args[6], args[7], args[8], verify]
        self.assertEqual(self.call(13, 10, image), (0, 0))
        self.assertEqual(self.call(64, 1, *common, 6, image, bitmap, target,
                                   self.buffer(16), self.buffer(2 * PAGE_SIZE)), (0, 6))
        changed = self.contents(ws, self.call(6, 11, ws)[1])
        self.assertEqual(self.call(68, 1, *args)[0], 17)
        self.assertEqual(self.contents(ws, len(changed)), changed)
        self.assertEqual(self.call(18, 4, ws, 2, root), (0, 1))
        self.assertEqual(self.call(14, 6, root, 0, 1, 6), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 2, root), (0, 0))
        args = self.arguments(records, trees)
        self.assertEqual(self.call(68, 1, *args), (0, 7))
        self.assertEqual(self.call(64, 1, *common, 11, image, bitmap, target,
                                   self.buffer(16), self.buffer(2 * PAGE_SIZE)), (0, 11))
        self.assertEqual(self.call(68, 1, *args)[0], 17)
        self.assertEqual(self.call(18, 4, ws, 4, root), (0, 1))
        self.assertEqual(self.call(14, 6, root, 0, 1, 11), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 4, root), (0, 0))
        args = self.arguments(records, trees)
        self.assertEqual(self.call(68, 1, *args), (0, 8))
        self.assertEqual(self.read_locked(file_id), before)
        journal = self.open_journal("transaction-temp")
        error, result = self.commit(args, journal, path, 10)
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if error:
            return
        self.assertEqual(result, 10)

        def reopen(cache, file_id):
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, file_id)[0], 0)
            reopened = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
            error, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
            self.assertEqual(error, 0)
            return reopened.value, cache

        file_id, cache = reopen(cache, file_id)
        _, ws = self.call(18, 1, cache, 4)
        trees[0] = ws
        args = self.arguments(records, trees)
        self.assertEqual(self.call(68, 1, *args), (0, 8))
        self.assertEqual(self.values(args[10]), [2, 4, 5, 6, 8, 9, 10, 11])
        common = [ws, args[6], args[7], args[8], verify]
        for root_id, page_id in ((2, 6), (4, 11)):
            self.assertEqual(self.call(18, 4, ws, root_id, root), (0, 0))
            self.assertEqual(self.call(14, 7, root, 0), (0, page_id))
            self.assertEqual(self.call(18, 5, ws, root_id, root), (0, 1))
            self.assertEqual(self.call(64, 3, *common, page_id, bitmap, target,
                                       self.buffer(8), self.buffer()), (0, 1))
        args = self.arguments(records, trees)
        self.assertEqual(self.call(68, 1, *args), (0, 6))
        journal = self.open_journal("transaction-temp-2")
        self.assertEqual(self.commit(args, journal, path, 4, temporary="transaction-temp-2",
                                     published="transaction-journal-2"), (0, 4))
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        file_id, cache = reopen(cache, file_id)
        _, ws = self.call(18, 1, cache, 1)
        trees[0] = ws
        args = self.arguments(records, trees)
        self.assertEqual(self.call(68, 1, *args), (0, 6))
        self.assertEqual(self.values(args[10]), [2, 4, 5, 8, 9, 10])
        for bitmap_id, page_id in ((7, 6), (3, 11)):
            self.assertEqual(self.call(18, 4, ws, bitmap_id, bitmap), (0, 0))
            self.assertEqual(self.call(25, 5, bitmap, page_id), (0, 1))

    def test_numeric_and_byte_registries_may_overlap(self):
        records, before, file_id, _, trees = self.fixture()
        args = self.arguments(records, trees)
        source = self.buffer(64)
        maps = self.vector([0, 0])
        for _ in range(abs(source - maps) + 1):
            if source == maps:
                break
            if source < maps:
                source = self.buffer(64)
            else:
                maps = self.vector([0, 0])
        self.assertEqual(source, maps)
        self.write(source, self.contents(args[6], 64))
        args[6], args[8] = source, maps
        self.assertEqual(self.call(68, 1, *args), (0, 6))
        self.assertEqual(self.read_locked(file_id), before)

    def test_directory_chain_ownership_and_commit(self):
        records = [(2, 5, 7), (7, 6, 3)]
        path, before, file_id, cache = self.database(13, records, releases={7: (6,), 3: (11, 12)})
        _, ws = self.call(18, 1, cache, 11)
        root, leaf, overflow, scratch = (self.buffer() for _ in range(4))
        envelope = self.buffer(32)
        for root_id, leaf_id, overflow_id in ((2, 5, 9), (4, 8, 10)):
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(18, 5, ws, root_id, root), (0, 1))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            self.assertEqual(self.call(23, 2, 3, overflow_id, envelope), (0, 0))
            self.assertEqual(self.call(13, 5, leaf, 1, envelope, 0, 32, scratch), (0, 1))
            self.assertEqual(self.call(18, 5, ws, leaf_id, leaf), (0, 1))
            self.write(overflow, self.fragment(0, b"abc"))
            self.assertEqual(self.call(18, 5, ws, overflow_id, overflow), (0, 1))
        directory_page = self.buffer()
        self.assertEqual(self.call(70, 1, directory_page, 6), (0, 0))
        self.assertEqual(self.call(70, 3, directory_page, 1, 4), (0, 0))
        self.assertEqual(self.call(70, 3, directory_page, 2, 2), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 1, directory_page), (0, 1))
        roots = self.buffer(16)
        self.write(roots, (2).to_bytes(8, "little") + (4).to_bytes(8, "little"))
        trees = [ws, roots, self.buffer(), self.buffer(), self.buffer(), self.buffer(13)]
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        source, _, _ = self.work(records)
        descriptors = self.contents(source, 64)
        stage_limits = dict(max_pages=2, max_ranges=2, ranges_per_page=1)
        before_stage = self.contents(ws, self.call(6, 11, ws)[1])
        for data, pages, overrides in (
            (descriptors, (11, 6), {}), (descriptors, (6, 6), {}),
            (descriptors, (6, 13), {}), (descriptors[:-1], (6, 11), {}),
            (descriptors, (6, 11), {"max_pages": 1}),
            (descriptors, (6, 11), {"max_ranges": 1}),
            (descriptors, (6, 11), {"ranges_per_page": 0}),
            (b"", (), {}),
            (descriptors[:32] * 2, (6, 11), {}),
        ):
            with self.assertRaises(ValueError):
                stage_bitmap_directory(runtime, ws, data, pages, **(stage_limits | overrides))
            self.assertEqual(self.contents(ws, len(before_stage)), before_stage)
        _, small_ws = self.call(18, 1, cache, 1)
        small_before = self.contents(small_ws, self.call(6, 11, small_ws)[1])
        with self.assertRaises(NativeCatalogError):
            stage_bitmap_directory(runtime, small_ws, descriptors, (6, 11), **stage_limits)
        self.assertEqual(self.contents(small_ws, len(small_before)), small_before)
        self.assertEqual(stage_bitmap_directory(runtime, small_ws, descriptors, (6,), max_pages=1,
                                                max_ranges=2, ranges_per_page=2), 1)
        self.assertEqual(read_bitmap_directory(runtime, small_ws, 6, max_pages=1, max_ranges=2),
                         (descriptors, (6,)))
        self.assertEqual(self.call(18, 2, small_ws), (0, 0))
        with self.assertRaises(NativeCatalogError):
            claim_and_stage_bitmap_directory(runtime, ws, descriptors, (6, 9),
                                             max_write_set_bytes=len(before_stage), **stage_limits)
        self.assertEqual(self.contents(ws, len(before_stage)), before_stage)
        with self.assertRaises(ValueError):
            claim_and_stage_bitmap_directory(runtime, ws, descriptors, (6, 11),
                                             max_write_set_bytes=len(before_stage) - 1, **stage_limits)
        self.assertEqual(self.contents(ws, len(before_stage)), before_stage)
        self.assertEqual(claim_and_stage_bitmap_directory(
            runtime, ws, descriptors, (6, 11), max_write_set_bytes=len(before_stage), **stage_limits), 2)
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        summary, page_ids, sequence = self.buffer(16), self.buffer(0), self.buffer(0)
        scratch, markers, descriptor = self.buffer(), self.buffer(13), self.buffer(32)
        count_args = [ws, 6, 2, 2, 0, summary, page_ids, sequence, scratch, markers, descriptor, self.vector([])]
        self.assertEqual(self.call(77, 17, *count_args), (0, 2))
        self.assertEqual(self.contents(summary, 16), (2).to_bytes(8, "little") * 2)
        collect = count_args.copy()
        collect[4], collect[6], collect[7], collect[11] = 1, self.buffer(16), self.buffer(64), self.vector([0, 0])
        self.assertEqual(self.call(77, 17, *collect), (0, 2))
        self.assertEqual(self.contents(collect[6], 16), (6).to_bytes(8, "little") + (11).to_bytes(8, "little"))
        self.assertEqual(self.contents(collect[7], 64), descriptors)
        self.assertEqual(bitmap_directory.read_bitmap_directory_gubid(runtime, ws, 6, max_pages=2, max_ranges=2),
                         (descriptors, (6, 11)))
        reservations = self.vector([99, 99])
        self.assertEqual(self.call(77, 18, collect[6], reservations, 13), (0, 2))
        self.assertEqual(self.values(reservations), [6, 11])
        self.assertEqual(self.call(77, 18, self.buffer(0), self.vector([]), 2), (0, 0))
        for packed, limit, output in (
            (self.buffer(7), 13, reservations),
            (collect[6], 11, reservations),
            (collect[6], 13, self.vector([99])),
        ):
            self.assertNotEqual(self.call(77, 18, packed, output, limit)[0], 0)
        self.assertEqual(self.values(reservations), [6, 11])
        for index, replacement in ((1, 13), (2, 1), (3, 1), (4, 2), (6, self.buffer(8)),
                                   (7, self.buffer(32)), (8, collect[9]), (11, self.vector([0]))):
            invalid = collect.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(77, 17, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        cycle_page, cycle_sequence, cycle_descriptor = self.buffer(), self.buffer(32), self.buffer(32)
        self.write(cycle_sequence, descriptors[32:])
        self.assertEqual(self.call(69, 1, cycle_page, cycle_sequence, cycle_descriptor, self.vector([0]), 6), (0, 1))
        self.assertEqual(self.call(18, 5, ws, 11, cycle_page)[0], 0)
        cycle = self.contents(ws, size)
        self.assertNotEqual(self.call(77, 17, *collect)[0], 0)
        with self.assertRaises(ValueError):
            bitmap_directory.read_bitmap_directory_gubid(runtime, ws, 6, max_pages=2, max_ranges=2)
        self.assertEqual(self.contents(ws, size), cycle)
        self.write(cycle_sequence, descriptors[:32])
        self.assertEqual(self.call(69, 1, cycle_page, cycle_sequence, cycle_descriptor, self.vector([0]), 0), (0, 1))
        self.assertEqual(self.call(18, 5, ws, 11, cycle_page)[0], 0)
        self.assertEqual(self.call(77, 17, *count_args), (0, 2))
        self.assertNotEqual(self.call(77, 17, *collect)[0], 0)
        self.assertEqual(stage_bitmap_directory(runtime, ws, descriptors, (6, 11), **stage_limits), 0)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(stage_bitmap_directory(runtime, ws, descriptors, (6, 11), **stage_limits), 0)
        self.assertEqual(release_bitmap_directory(runtime, ws, 6, max_pages=2, max_ranges=2,
                                                  max_write_set_bytes=len(before_stage)), 2)
        for bitmap_id, page_id in ((7, 6), (3, 11)):
            self.assertEqual(self.call(18, 4, ws, bitmap_id, root), (0, 1))
            self.assertEqual(self.call(25, 5, root, page_id), (0, 1))
            self.assertEqual(self.call(18, 4, ws, page_id, root), (0, 0))
        self.assertEqual(claim_and_stage_bitmap_directory(
            runtime, ws, descriptors, (6, 11), max_write_set_bytes=len(before_stage), **stage_limits), 2)
        limits = dict(max_directory_pages=2, max_ranges=2, max_file_pages=13, max_owned_pages=8)
        expected = {"ordinary_pages": 8, "bitmap_ranges": 2, "directory_pages": (6, 11)}
        self.assertEqual(validate_bitmap_directory(runtime, ws, roots, 6, **limits), expected)
        inline_limits = limits | {"max_write_set_bytes": self.call(6, 11, ws)[1],
                                  "max_staged_pages": 11, "max_value_bytes": 10}
        saved = self.contents(ws, inline_limits["max_write_set_bytes"])
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline(runtime, ws, 2, 1, b"replacement", **(inline_limits | {
                "max_value_bytes": 11}))
        self.assertEqual(self.contents(ws, len(saved)), saved)
        with self.assertRaises(NativeCatalogError):
            delete_rooted_bitmap_value(runtime, ws, 2, 1,
                                       **{key: item for key, item in inline_limits.items() if key != "max_value_bytes"})
        self.assertEqual(self.contents(ws, len(saved)), saved)
        clone_size = self.call(6, 11, ws)[1]
        clone = self.buffer(clone_size)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, clone_size), (0, 0))
        release_limits = limits | {"max_write_set_bytes": clone_size, "max_staged_pages": 11}
        self.assertEqual(release_rooted_bitmap_tree(runtime, clone, 2, **release_limits), 3)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, clone, **limits),
                         {"ordinary_pages": 5, "bitmap_ranges": 2, "directory_pages": (6, 11),
                          "table_count": 1, "directory_head": 6})
        saved_clone = self.contents(clone, clone_size)
        with self.assertRaisesRegex(ValueError, "at least one tree"):
            release_rooted_bitmap_tree(runtime, clone, 1, **release_limits)
        self.assertEqual(self.contents(clone, clone_size), saved_clone)
        self.assertEqual(self.call(6, 17, clone), (0, 0))
        rooted_expected = {**expected, "table_count": 2, "directory_head": 6}
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits), rooted_expected)
        saved = self.contents(ws, self.call(6, 11, ws)[1])
        with self.assertRaises(NativeCatalogError):
            stage_bitmap_directory_head(runtime, ws, 2)
        self.assertEqual(self.contents(ws, len(saved)), saved)
        one_root = self.buffer(8)
        self.write(one_root, (2).to_bytes(8, "little"))
        self.assertEqual(validate_bitmap_directory(runtime, ws, one_root, 6,
                                                   other_pages=(4, 8, 10), **limits), expected)
        with self.assertRaises(ValueError):
            validate_bitmap_directory(runtime, ws, one_root, 6, **limits)
        for overrides in ({"max_file_pages": 12}, {"max_owned_pages": 7},
                          {"max_directory_pages": 1}, {"max_ranges": 1}):
            with self.assertRaises(ValueError):
                validate_bitmap_directory(runtime, ws, roots, 6, **(limits | overrides))
        with self.assertRaises(ValueError):
            validate_bitmap_directory(runtime, ws, roots, 6, other_pages=(6,), **limits)
        sequence, directory_pages = read_bitmap_directory(runtime, ws, 6, max_pages=2, max_ranges=2)
        args = self.arguments(records, trees, directory_pages)
        self.write(args[6], sequence)
        self.assertEqual(self.call(68, 1, *args), (0, 8))
        omitted = self.arguments(records, trees, directory_pages[:1])
        self.assertEqual(self.call(68, 1, *omitted)[0], 17)
        self.assertEqual(self.read_locked(file_id), before)
        journal = self.open_journal("transaction-temp")
        commit_args = dict(directory_path=str(self.root), database_name=path.name,
                           temporary_name="transaction-temp", journal_name="transaction-journal",
                           max_staged_pages=11, **limits)
        saved = self.contents(ws, self.call(6, 11, ws)[1])
        with self.assertRaises(ValueError):
            commit_bitmap_directory(runtime, ws, roots, 6, journal, 6801,
                                    **(commit_args | {"max_staged_pages": 10}))
        with self.assertRaises(BitmapDirectoryCommitError) as error:
            commit_bitmap_directory(runtime, ws, one_root, 6, journal, 6801, **commit_args)
        self.assertEqual(error.exception.journal_name, "transaction-journal")
        self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.read_locked(journal), b"")
        if os.name == "nt":
            with self.assertRaises(NativeCatalogError) as error:
                commit_rooted_bitmap_directory(runtime, ws, journal, 6801, **commit_args)
            self.assertEqual(error.exception.code, 12)
        else:
            self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 6801,
                                                            **commit_args), 11)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if os.name == "nt":
            return
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 5)
        trees[0] = ws
        recovered, directory_pages = read_bitmap_directory(runtime, ws, 6, max_pages=2, max_ranges=2)
        self.assertEqual(recovered, sequence)
        self.assertEqual(validate_bitmap_directory(runtime, ws, roots, 6, **limits), expected)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits), rooted_expected)
        args = self.arguments(records, trees, directory_pages)
        self.write(args[6], recovered)
        self.assertEqual(self.call(68, 1, *args), (0, 8))
        set_size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, set_size)
        with self.assertRaises(ValueError):
            release_bitmap_directory(runtime, ws, 6, max_pages=1, max_ranges=2,
                                     max_write_set_bytes=set_size)
        self.assertEqual(self.contents(ws, set_size), saved)
        with self.assertRaises(ValueError):
            replace_rooted_bitmap_directory(runtime, ws, b"X" + descriptors[1:], (12,),
                                            max_write_set_bytes=set_size, ranges_per_page=2, **limits)
        self.assertEqual(self.contents(ws, set_size), saved)
        with self.assertRaises(NativeCatalogError):
            replace_rooted_bitmap_directory(runtime, ws, descriptors, (6,),
                                            max_write_set_bytes=set_size, ranges_per_page=2, **limits)
        self.assertEqual(self.contents(ws, set_size), saved)
        with self.assertRaises(NativeCatalogError):
            replace_rooted_bitmap_directory(runtime, ws, descriptors, (12,), other_pages=(12,),
                                            max_write_set_bytes=set_size, ranges_per_page=2, **limits)
        self.assertEqual(self.contents(ws, set_size), saved)
        self.assertEqual(replace_rooted_bitmap_directory(runtime, ws, descriptors, (12,),
                                                         max_write_set_bytes=set_size, ranges_per_page=2,
                                                         **limits), 1)
        self.assertEqual(validate_bitmap_directory(runtime, ws, roots, 12, **limits),
                         {"ordinary_pages": 7, "bitmap_ranges": 2, "directory_pages": (12,)})
        journal = self.open_journal("transaction-temp-replacement")
        replacement_args = commit_args | {"temporary_name": "transaction-temp-replacement",
                                         "journal_name": "transaction-journal-replacement",
                                         "max_staged_pages": 4}
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 6802,
                                                        **replacement_args), 4)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 1)
        self.assertEqual(read_bitmap_directory(runtime, ws, 12, max_pages=1, max_ranges=2),
                         (descriptors, (12,)))
        self.assertEqual(validate_bitmap_directory(runtime, ws, roots, 12, **limits),
                         {"ordinary_pages": 7, "bitmap_ranges": 2, "directory_pages": (12,)})
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         {"ordinary_pages": 7, "bitmap_ranges": 2, "directory_pages": (12,),
                          "table_count": 2, "directory_head": 12})
        bitmap = self.buffer()
        for bitmap_id, page_id in ((7, 6), (3, 11)):
            self.assertEqual(self.call(18, 4, ws, bitmap_id, bitmap), (0, 0))
            self.assertEqual(self.call(25, 5, bitmap, page_id), (0, 1))
        journal = self.open_journal("transaction-temp-empty")
        empty_args = commit_args | {"temporary_name": "transaction-temp-empty",
                                    "journal_name": "transaction-journal-empty", "max_staged_pages": 0}
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 6803, **empty_args), 0)
        self.assertEqual(self.read_locked(journal), b"")
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)

    def rooted_overflow_fixture(self, capacity=10):
        records = [(2, 5, 7), (7, 6, 3)]
        path, before, file_id, cache = self.database(
            13, records, releases={7: (4,), 3: (8, 10, 11)})
        _, ws = self.call(18, 1, cache, capacity)
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        page, leaf, scratch, overflow = (self.buffer() for _ in range(4))
        envelope = self.buffer(32)
        self.assertEqual(self.call(14, 1, page, 5), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 2, page), (0, 1))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(23, 2, 6, 6, envelope), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 42, envelope, 0, 32, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, ws, 5, leaf), (0, 1))
        for page_id, following, data in ((6, 9, b"abc"), (9, 0, b"def")):
            self.write(overflow, self.fragment(following, data))
            self.assertEqual(self.call(18, 5, ws, page_id, overflow), (0, 1))
        self.assertEqual(self.call(70, 1, page, 12), (0, 0))
        self.assertEqual(self.call(70, 3, page, 1, 2), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 1, page), (0, 1))
        source, _, _ = self.work(records)
        descriptors = self.contents(source, 64)
        self.assertEqual(stage_bitmap_directory(runtime, ws, descriptors, (12,),
                                                max_pages=1, max_ranges=2), 1)
        limits = dict(max_directory_pages=1, max_ranges=2, max_file_pages=13, max_owned_pages=5)
        expected = {"ordinary_pages": 5, "bitmap_ranges": 2, "directory_pages": (12,),
                    "table_count": 1, "directory_head": 12}
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits), expected)
        return path, before, file_id, cache, ws, runtime, page, leaf, limits, expected

    def test_gubid_sorts_versioned_directory_roots(self):
        page, roots = self.buffer(), self.buffer(32)
        for version, library in ((2, 70), (3, 76)):
            self.assertEqual(self.call(library, 1, page, 2), (0, 0))
            self.assertEqual(self.call(77, 15, version, page, self.buffer(0)), (0, 0))
            for table, root in ((1, 19), (3, 4), (7, 50), (9, 3)):
                self.assertEqual(self.call(library, 3, page, table, root), (0, 0))
            before = self.contents(page)
            self.assertEqual(self.call(77, 15, version, page, roots), (0, 4))
            self.assertEqual(self.contents(roots, 32),
                             b"".join(root.to_bytes(8, "little") for root in (3, 4, 19, 50)))
            self.assertEqual(self.contents(page), before)
            self.assertNotEqual(self.call(77, 15, version, page, page)[0], 0)
            self.assertNotEqual(self.call(77, 15, version, page, self.buffer(24))[0], 0)
            self.assertNotEqual(self.call(77, 15, 5, page, roots)[0], 0)
            self.assertEqual(self.contents(page), before)

    def test_discover_versioned_index_metadata_and_validate_ownership(self):
        from scripts.generate_discovered_index_metadata import build as generate

        source = self.root / "discovered-index-metadata.sqlite"
        document = generate()
        stored = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/discovered-index-metadata.json"
        self.assertEqual(json.loads(stored.read_text(encoding="utf-8")), document)
        for exported in document["public_functions"]:
            signature = inspect_function(source, exported["node_id"])["functions"][0]["signature"]
            self.assertTrue(all(argument["intention"] for argument in signature["parameters"]))
            self.assertTrue(all(result["intention"] for result in signature["returns"]))
        _, before, file_id, _, ws, runtime, page, _, limits, expected = self.rooted_overflow_fixture(20)
        limits["max_owned_pages"] = 10
        inspect = bitmap_directory.inspect_rooted_bitmap_index_metadata
        empty = {"version": 2, "manifest_page": None, "outgoing_root": None,
                 "incoming_root": None, "ownership": expected}
        self.assertEqual(inspect(runtime, ws, max_children=0, **limits), empty)
        converted = self.buffer()
        self.assertEqual(self.call(18, 4, ws, 1, page)[0], 0)
        self.assertEqual(self.call(76, 12, page, converted), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 1, converted)[0], 0)
        self.assertEqual(inspect(runtime, ws, max_children=0, **limits), empty | {"version": 3})
        directory_page, manifest_page, outgoing_page, incoming_page = (self.buffer() for _ in range(4))
        discovery = (ws, directory_page, manifest_page, outgoing_page, incoming_page)
        saved = self.contents(ws, self.call(6, 11, ws)[1])
        self.assertEqual(self.call(77, 1, *discovery, 0), (0, 0))
        reserve_pages = [self.buffer() for _ in range(5)]
        reserve_keys = [self.buffer(24) for _ in range(3)] + [self.buffer(32) for _ in range(3)]
        reserve_args = [ws, 0, 0, 0, self.buffer(0), *reserve_pages, *reserve_keys]
        self.assertEqual(self.call(77, 16, *reserve_args), (0, 0))
        reserve_args[3] = 1
        self.assertEqual(self.call(77, 16, *reserve_args), (0, 0))
        self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertNotEqual(self.call(77, 1, ws, directory_page, directory_page,
                                      outgoing_page, incoming_page, 0)[0], 0)
        self.assertNotEqual(self.call(77, 1, ws, ws, manifest_page,
                                      outgoing_page, incoming_page, 0)[0], 0)
        self.assertNotEqual(self.call(77, 1, *discovery, -1)[0], 0)
        self.assertNotEqual(self.call(77, 1, ws, self.buffer(8), manifest_page,
                                      outgoing_page, incoming_page, 0)[0], 0)
        self.assertEqual(self.contents(ws, len(saved)), saved)
        with self.assertRaises(NativeCatalogError):
            validate_rooted_bitmap_directory(runtime, ws, **limits)
        self.assertEqual(self.call(76, 11, converted, 13), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 1, converted)[0], 0)
        with self.assertRaisesRegex(ValueError, "outside"):
            inspect(runtime, ws, max_children=0, **limits)
        self.assertEqual(self.call(76, 11, converted, 0), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 1, converted)[0], 0)

        descriptors, _ = read_bitmap_directory(runtime, ws, 12, max_pages=1, max_ranges=2)
        sequence, descriptor = self.buffer(len(descriptors)), self.buffer(32)
        self.write(sequence, descriptors)
        verify, image, bitmap, target = (self.buffer() for _ in range(4))
        ids = self.vector([0, 0])
        indexes, images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        self.assertEqual(self.call(75, 1, image, 8, 10), (0, 0))
        for page_id, content in ((4, self.contents(image, PAGE_SIZE)),
                                 (8, empty_root(OUTGOING)), (10, empty_root(INCOMING))):
            self.write(image, content)
            self.assertEqual(self.call(64, 1, ws, sequence, descriptor, ids, verify, page_id,
                                       image, bitmap, target, indexes, images), (0, page_id))
        self.assertEqual(self.call(76, 11, converted, 4), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 1, converted)[0], 0)
        result = {"version": 3, "manifest_page": 4, "outgoing_root": 8, "incoming_root": 10,
                  "ownership": expected | {"ordinary_pages": 8}}
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        self.assertEqual(inspect(runtime, ws, max_children=0, **limits), result)
        reserve_args[2], reserve_args[3] = 3, 0
        self.assertEqual(self.call(77, 16, *reserve_args), (0, 3))
        reserve_args[3], reserve_args[4] = 1, self.buffer(24)
        self.assertEqual(self.call(77, 16, *reserve_args), (0, 3))
        self.assertEqual(self.contents(reserve_args[4], 24),
                         b"".join(page.to_bytes(8, "little") for page in (4, 8, 10)))
        for index, replacement in ((2, 2), (3, 2), (4, self.buffer(16)),
                                   (5, reserve_args[6]), (10, reserve_args[11])):
            invalid = reserve_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(77, 16, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(77, 1, *discovery, 0), (0, 4))
        self.assertEqual(self.call(75, 3, manifest_page), (0, 8))
        self.assertEqual(self.call(75, 4, manifest_page), (0, 10))
        self.assertEqual(self.contents(outgoing_page, PAGE_SIZE), empty_root(OUTGOING))
        self.assertEqual(self.contents(incoming_page, PAGE_SIZE), empty_root(INCOMING))
        self.assertEqual(self.contents(ws, size), saved)
        for conflict in (2, 12, 4):
            self.assertEqual(self.call(75, 1, image, conflict, 10), (0, 0))
            self.assertEqual(self.call(18, 5, ws, 4, image)[0], 0)
            invalid = self.contents(ws, size)
            self.assertNotEqual(self.call(77, 1, *discovery, 0)[0], 0)
            self.assertEqual(self.contents(ws, size), invalid)
        self.assertEqual(self.call(75, 1, image, 8, 10), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 4, image)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(75, 1, image, 13, 10), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 4, image)[0], 0)
        with self.assertRaisesRegex(ValueError, "outside"):
            inspect(runtime, ws, max_children=0, **limits)
        self.assertEqual(self.call(75, 1, image, 8, 10), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 4, image)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        for page_id in (1, 8):
            self.assertEqual(self.call(18, 4, ws, page_id, image)[0], 0)
            original = self.contents(image, PAGE_SIZE)
            corrupt = bytearray(original)
            corrupt[0] ^= 1
            self.write(image, bytes(corrupt))
            self.assertEqual(self.call(18, 5, ws, page_id, image)[0], 0)
            invalid = self.contents(ws, size)
            self.assertNotEqual(self.call(77, 1, *discovery, 0)[0], 0)
            self.assertEqual(self.contents(ws, size), invalid)
            self.write(image, original)
            self.assertEqual(self.call(18, 5, ws, page_id, image)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        for overrides in ({"max_owned_pages": 7}, {"max_file_pages": 12}, {"other_pages": (4,)}):
            with self.assertRaises((ValueError, NativeCatalogError)):
                inspect(runtime, ws, max_children=0, **(limits | overrides))
            self.assertEqual(self.contents(ws, size), saved)
        key = outgoing_key(0, -1, 2)
        out_leaf, _ = insert_leaf(empty_leaf(OUTGOING), key)
        self.write(image, out_leaf)
        self.assertEqual(self.call(64, 1, ws, sequence, descriptor, ids, verify, 11,
                                   image, bitmap, target, indexes, images), (0, 11))
        self.write(image, insert_root(empty_root(OUTGOING), key, 11))
        self.assertEqual(self.call(18, 5, ws, 8, image)[0], 0)
        populated = self.contents(ws, size)
        reserve_args[1], reserve_args[2], reserve_args[4] = 1, 4, self.buffer(32)
        self.assertEqual(self.call(77, 16, *reserve_args), (0, 4))
        self.assertEqual(self.contents(reserve_args[4], 32),
                         b"".join(page.to_bytes(8, "little") for page in (4, 8, 11, 10)))
        self.assertNotEqual(self.call(77, 1, *discovery, 0)[0], 0)
        self.assertEqual(self.call(77, 1, *discovery, 1), (0, 4))
        self.assertEqual(inspect(runtime, ws, max_children=1, **limits),
                         result | {"ownership": expected | {"ordinary_pages": 9}})
        with self.assertRaisesRegex(ValueError, "child limit"):
            inspect(runtime, ws, max_children=0, **limits)
        with self.assertRaises((ValueError, NativeCatalogError)):
            inspect(runtime, ws, max_children=1, **(limits | {"other_pages": (11,)}))
        self.assertEqual(self.contents(ws, size), populated)
        self.write(image, empty_root(OUTGOING))
        self.assertEqual(self.call(18, 5, ws, 8, image)[0], 0)
        self.assertEqual(self.call(18, 6, ws, 11), (0, 1))
        self.assertEqual(self.call(64, 3, ws, sequence, descriptor, ids, verify, 11,
                                   bitmap, target, self.buffer(8), self.buffer())[0], 0)
        self.assertEqual(inspect(runtime, ws, max_children=0, **limits), result)
        self.write(image, empty_root(OUTGOING))
        self.assertEqual(self.call(18, 5, ws, 10, image)[0], 0)
        bad_direction = self.contents(ws, size)
        self.assertNotEqual(self.call(77, 1, *discovery, 0)[0], 0)
        with self.assertRaisesRegex(ValueError, "direction"):
            inspect(runtime, ws, max_children=0, **limits)
        self.assertEqual(self.contents(ws, size), bad_direction)
        self.write(image, empty_root(INCOMING))
        self.assertEqual(self.call(18, 5, ws, 10, image)[0], 0)
        self.assertEqual(self.call(18, 4, ws, 4, image)[0], 0)
        corrupt = bytearray(self.contents(image, PAGE_SIZE))
        corrupt[-1] ^= 1
        self.write(image, bytes(corrupt))
        self.assertEqual(self.call(18, 5, ws, 4, image)[0], 0)
        bad_manifest = self.contents(ws, size)
        self.assertNotEqual(self.call(77, 1, *discovery, 0)[0], 0)
        with self.assertRaises(NativeCatalogError):
            inspect(runtime, ws, max_children=0, **limits)
        self.assertEqual(self.contents(ws, size), bad_manifest)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_validates_staged_adjacency_tree(self):
        _, before, file_id, cache, ws, runtime, _, _, _, _ = self.rooted_overflow_fixture(20)
        size = self.call(6, 11, ws)[1]
        image, root_page, leaf_page = (self.buffer() for _ in range(3))

        def stage(page_id, data):
            self.write(image, data)
            self.assertEqual(self.call(18, 5, ws, page_id, image)[0], 0)

        for kind in (OUTGOING, INCOMING):
            key = (lambda n: outgoing_key(n, -n, n)) if kind == OUTGOING else \
                  (lambda n: incoming_key(n, 1, -n, n))
            keys = [key(n) for n in (1, 2, 3, 4)]
            first, _ = insert_leaf(empty_leaf(kind), keys[0])
            first, _ = insert_leaf(first, keys[1])
            second, _ = insert_leaf(empty_leaf(kind), keys[2])
            second, _ = insert_leaf(second, keys[3])
            root = insert_root(insert_root(empty_root(kind), keys[0], 4), keys[2], 8)
            scratch = [self.buffer(len(keys[0])) for _ in range(3)]
            args = [ws, 10, root_page, leaf_page, *scratch, 2]
            query, output = self.buffer(len(keys[0])), self.buffer(len(keys[0]))
            lookup = [*args, query, output]
            stage(10, empty_root(kind))
            self.assertEqual(self.call(77, 2, *args[:-1], 0), (0, 0))
            self.write(query, keys[0])
            self.write(output, b"\xff" * len(keys[0]))
            self.assertEqual(self.call(77, 3, *lookup[:7], 0, *lookup[8:]), (0, 0))
            self.assertEqual(self.contents(output, len(keys[0])), b"\xff" * len(keys[0]))
            self.assertEqual(self.call(77, 4, *lookup[:7], 0, *lookup[8:], 0), (0, 0))
            self.assertEqual(self.contents(output, len(keys[0])), b"\xff" * len(keys[0]))
            stage(10, root)
            stage(4, first)
            stage(8, second)
            saved = self.contents(ws, size)
            self.assertEqual(self.call(77, 2, *args), (0, 4))
            self.assertEqual(self.contents(ws, size), saved)
            between = (outgoing_key(2, 0, 0) if kind == OUTGOING else incoming_key(2, 1, 0, 0))
            for sought, expected in ((key(0) if kind == OUTGOING else incoming_key(1, 0, 0, 0), keys[0]),
                                     (keys[0], keys[0]), (keys[1], keys[1]),
                                     (between, keys[2]), (keys[2], keys[2]), (keys[3], keys[3]),
                                     (key(5), None)):
                self.write(query, sought)
                self.write(output, b"\xff" * len(keys[0]))
                self.assertEqual(self.call(77, 3, *lookup), (0, int(expected is not None)))
                self.assertEqual(self.contents(output, len(keys[0])),
                                 expected if expected is not None else b"\xff" * len(keys[0]))
                self.assertEqual(self.contents(query, len(keys[0])), sought)
                self.assertEqual(self.contents(ws, size), saved)
            rng = random.Random(802 + kind)
            for _ in range(50):
                node, position, edge = rng.randrange(1, 7), rng.randrange(-8, 8), rng.randrange(-5, 6)
                sought = (outgoing_key(node, position, edge) if kind == OUTGOING else
                          incoming_key(node, 1, position, edge))
                expected = next((candidate for candidate in keys if candidate >= sought), None)
                self.write(query, sought)
                self.write(output, b"\xff" * len(keys[0]))
                self.assertEqual(self.call(77, 3, *lookup), (0, int(expected is not None)))
                self.assertEqual(self.contents(output, len(keys[0])),
                                 expected if expected is not None else b"\xff" * len(keys[0]))
            page_output = self.buffer(5 * len(keys[0]))
            cache_size = self.call(6, 11, cache)[1]
            cache_before = runtime.read_buffer(cache, cache_size)
            self.assertNotEqual(self.call(77, 4, *args, query, cache, 0)[0], 0)
            self.assertEqual(runtime.read_buffer(cache, cache_size), cache_before)
            for sought, limit, expected in ((keys[0], 0, keys[:1]), (keys[0], 2, keys[:3]),
                                            (keys[1], 3, keys[1:]), (between, 2, keys[2:]),
                                            (key(5), 4, [])):
                self.write(query, sought)
                self.write(page_output, b"\xff" * (5 * len(keys[0])))
                self.assertEqual(self.call(77, 4, *args, query, page_output, limit), (0, len(expected)))
                self.assertEqual(self.contents(page_output, 5 * len(keys[0])),
                                 b"".join(expected) + b"\xff" * ((5 - len(expected)) * len(keys[0])))
            self.write(query, keys[0])
            self.write(page_output, b"\xff" * (5 * len(keys[0])))
            for limit in (-1, 5, 2**63 - 1):
                self.assertNotEqual(self.call(77, 4, *args, query, page_output, limit)[0], 0)
                self.assertEqual(self.contents(page_output, 5 * len(keys[0])), b"\xff" * (5 * len(keys[0])))
            self.assertNotEqual(self.call(77, 4, *args, query, query, 0)[0], 0)
            for invalid_index in (0, 2, 3, 4, 5, 6, 8):
                invalid = list(lookup)
                invalid[9] = invalid[invalid_index]
                self.assertNotEqual(self.call(77, 3, *invalid)[0], 0)
            self.write(query, b"\xff" * len(keys[0]))
            self.write(output, b"\xa5" * len(keys[0]))
            self.assertNotEqual(self.call(77, 3, *lookup)[0], 0)
            self.assertEqual(self.contents(output, len(keys[0])), b"\xa5" * len(keys[0]))
            self.assertNotEqual(self.call(77, 4, *args, query, output, 0)[0], 0)
            self.assertEqual(self.contents(output, len(keys[0])), b"\xa5" * len(keys[0]))
            self.write(query, keys[0])
            self.assertEqual(self.contents(ws, size), saved)
            for limit in (-1, 1):
                self.assertNotEqual(self.call(77, 2, *args[:-1], limit)[0], 0)
            for left in (0, 2, 3, 4, 5, 6):
                for right in (i for i in (0, 2, 3, 4, 5, 6) if i > left):
                    alias = list(args)
                    alias[right] = alias[left]
                    self.assertNotEqual(self.call(77, 2, *alias)[0], 0)
            for index in (2, 3, 4, 5, 6):
                invalid = list(args)
                invalid[index] = self.buffer(1)
                self.assertNotEqual(self.call(77, 2, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
            other = INCOMING if kind == OUTGOING else OUTGOING
            other_key = incoming_key(1, 1, 0, 1) if other == INCOMING else outgoing_key(1, 0, 1)
            wrong_direction, _ = insert_leaf(empty_leaf(other), other_key)
            wrong_minimum, _ = insert_leaf(empty_leaf(kind), keys[3])
            overlap, _ = insert_leaf(first, keys[3])
            corrupt = bytearray(second)
            corrupt[0] = 0
            for page_id, data in ((4, overlap), (8, empty_leaf(kind)), (8, wrong_direction),
                                  (8, wrong_minimum), (8, bytes(corrupt))):
                stage(page_id, data)
                invalid = self.contents(ws, size)
                self.assertNotEqual(self.call(77, 2, *args)[0], 0)
                self.write(output, b"\xa5" * len(keys[0]))
                self.assertNotEqual(self.call(77, 3, *lookup)[0], 0)
                self.assertEqual(self.contents(output, len(keys[0])), b"\xa5" * len(keys[0]))
                self.assertEqual(self.contents(ws, size), invalid)
                stage(page_id, first if page_id == 4 else second)
            for child in (1, 10, 13):
                invalid_root = insert_root(empty_root(kind), keys[0], child)
                stage(10, invalid_root)
                invalid = self.contents(ws, size)
                self.assertNotEqual(self.call(77, 2, *args)[0], 0)
                self.assertEqual(self.contents(ws, size), invalid)
            stage(10, root)
            self.assertEqual(self.call(77, 2, *args), (0, 4))
            ordered = [key(n) for n in range(1, 71)]
            large_root = empty_root(kind)
            for page_id, part in ((4, ordered[:35]), (8, ordered[35:])):
                large_leaf = empty_leaf(kind)
                for item in part:
                    large_leaf, _ = insert_leaf(large_leaf, item)
                large_root = insert_root(large_root, part[0], page_id)
                stage(page_id, large_leaf)
            stage(10, large_root)
            large_saved = self.contents(ws, size)
            self.write(query, ordered[0])
            gathered = []
            while True:
                error, count = self.call(77, 4, *args, query, page_output, 4)
                self.assertEqual(error, 0)
                data = self.contents(page_output, count * len(keys[0]))
                batch = [data[i:i + len(keys[0])] for i in range(0, len(data), len(keys[0]))]
                gathered.extend(batch[:4])
                if count <= 4:
                    break
                self.write(query, batch[4])
            self.assertEqual(gathered, ordered)
            self.assertEqual(self.contents(ws, size), large_saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_atomically_edits_existing_adjacency_leaf(self):
        _, before, file_id, cache, ws, _, _, _, _, _ = self.rooted_overflow_fixture(20)
        size = self.call(6, 11, ws)[1]
        image, root_scratch, leaf_scratch = (self.buffer() for _ in range(3))

        def stage(page_id, data):
            self.write(image, data)
            self.assertEqual(self.call(18, 5, ws, page_id, image)[0], 0)

        def read(page_id):
            self.assertEqual(self.call(18, 4, ws, page_id, image)[0], 0)
            return self.contents(image)

        for kind in (OUTGOING, INCOMING):
            key = (lambda n: outgoing_key(n, -n, n)) if kind == OUTGOING else \
                  (lambda n: incoming_key(n, 1, -n, n))
            for root_id, child_id in ((10, 4), (4, 8)):
                leaf = empty_leaf(kind)
                for n in (2, 3):
                    leaf, _ = insert_leaf(leaf, key(n))
                root = insert_root(empty_root(kind), key(2), child_id)
                stage(root_id, root)
                stage(child_id, leaf)
                scratch = [self.buffer(len(key(1))) for _ in range(3)]
                query = self.buffer(len(key(1)))
                indexes, images = self.buffer(16), self.buffer(8192)
                args = [ws, root_id, root_scratch, leaf_scratch, *scratch, 1, query, indexes, images, 1, 20,
                        self.buffer(8), self.buffer()]
                leaves = {child_id: leaf}
                for operation, number in ((1, 1), (1, 4), (1, 4), (0, 1), (0, 3), (0, 3)):
                    self.write(query, key(number))
                    args[11] = operation
                    if operation:
                        expected_root, expected_leaves, changed, _ = insert_tree(root, leaves, key(number))
                    else:
                        expected_root, expected_leaves, changed, _ = delete_tree(root, leaves, key(number))
                    self.assertEqual(self.call(77, 5, *args), (0, int(changed)))
                    root, leaves = expected_root, expected_leaves
                    self.assertEqual(read(root_id), root)
                    self.assertEqual(read(child_id), leaves[child_id])
                single, _ = insert_leaf(empty_leaf(kind), key(2))
                stage(root_id, insert_root(empty_root(kind), key(2), child_id))
                stage(child_id, single)
                self.write(query, key(2))
                args[11] = 0
                saved = self.contents(ws, size)
                self.assertNotEqual(self.call(77, 5, *args)[0], 0)
                self.assertEqual(self.contents(ws, size), saved)
                args[11] = 1
                args[12] = self.call(18, 3, ws)[1] - 1
                self.write(query, key(5))
                self.assertNotEqual(self.call(77, 5, *args)[0], 0)
                self.assertEqual(self.contents(ws, size), saved)
                args[12] = 20
                for index in (2, 3, 4, 5, 6, 8, 9, 10, 13, 14):
                    alias = list(args)
                    alias[index] = cache
                    self.assertNotEqual(self.call(77, 5, *alias)[0], 0)
                    self.assertEqual(self.contents(ws, size), saved)
                full = empty_leaf(kind)
                capacity = (PAGE_SIZE - 16) // len(key(1))
                for number in range(1, capacity + 1):
                    full, _ = insert_leaf(full, key(number))
                stage(root_id, insert_root(empty_root(kind), key(1), child_id))
                stage(child_id, full)
                self.write(query, key(capacity + 1))
                saved = self.contents(ws, size)
                self.assertNotEqual(self.call(77, 5, *args)[0], 0)
                self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_splits_and_inserts_private_adjacency_pages(self):
        for kind in (OUTGOING, INCOMING):
            key = (lambda n: outgoing_key(n, 0, n)) if kind == OUTGOING else \
                  (lambda n: incoming_key(n, 1, 0, n))
            capacity = (PAGE_SIZE - 16) // len(key(1))
            initial = [key(n * 2) for n in range(1, capacity + 1)]
            leaf = empty_leaf(kind)
            for item in initial:
                leaf, _ = insert_leaf(leaf, item)
            root = insert_root(empty_root(kind), initial[0], 8)
            root_page, left, right = self.buffer(), self.buffer(), self.buffer()
            query, old, selected, new = (self.buffer(len(initial[0])) for _ in range(4))
            args = [root_page, left, right, query, old, selected, new, 8, 10, capacity // 2]
            for inserted in (key(1), key(capacity if capacity % 2 else capacity + 1), key(capacity * 2 + 1)):
                self.write(root_page, root)
                self.write(left, leaf)
                self.write(right, empty_leaf(kind))
                self.write(query, inserted)
                expected_root, expected_leaves, changed, used = insert_tree(root, {8: leaf}, inserted, 10)
                self.assertTrue(changed)
                self.assertEqual(used, 10)
                self.assertEqual(self.call(77, 6, *args), (0, 1))
                self.assertEqual(self.contents(root_page), expected_root)
                self.assertEqual(self.contents(left), expected_leaves[8])
                self.assertEqual(self.contents(right), expected_leaves[10])
                self.assertEqual(self.contents(query, len(inserted)), inserted)
            self.write(root_page, root)
            self.write(left, leaf)
            self.write(right, empty_leaf(kind))
            self.write(query, initial[0])
            before = [self.contents(handle) for handle in (root_page, left, right)]
            self.assertNotEqual(self.call(77, 6, *args)[0], 0)
            self.assertEqual([self.contents(handle) for handle in (root_page, left, right)], before)
            self.write(query, key(1))
            cases = [args[:9] + [0], args[:9] + [capacity],
                     args[:8] + [8] + args[9:], args[:2] + [left] + args[3:]]
            for invalid in cases:
                self.assertNotEqual(self.call(77, 6, *invalid)[0], 0)
                self.assertEqual([self.contents(handle) for handle in (root_page, left, right)], before)
            following_key = key(capacity * 2 + 10)
            following, _ = insert_leaf(empty_leaf(kind), following_key)
            two_roots = insert_root(root, following_key, 12)
            inserted = key(capacity if capacity % 2 else capacity + 1)
            self.write(root_page, two_roots)
            self.write(left, leaf)
            self.write(right, empty_leaf(kind))
            self.write(query, inserted)
            before = [self.contents(handle) for handle in (root_page, left, right)]
            self.assertNotEqual(self.call(77, 6, *(args[:8] + [12] + args[9:]))[0], 0)
            self.assertEqual([self.contents(handle) for handle in (root_page, left, right)], before)
            expected_root, expected_leaves, _, _ = insert_tree(two_roots, {8: leaf, 12: following}, inserted, 10)
            self.assertEqual(self.call(77, 6, *args), (0, 1))
            self.assertEqual(self.contents(root_page), expected_root)
            self.assertEqual(self.contents(left), expected_leaves[8])
            self.assertEqual(self.contents(right), expected_leaves[10])

    def test_gubid_creates_and_retires_private_adjacency_leaf(self):
        for kind in (OUTGOING, INCOMING):
            key = outgoing_key(1, -3, 5) if kind == OUTGOING else incoming_key(1, 2, -3, 5)
            root, leaf, query, scratch = self.buffer(), self.buffer(), self.buffer(len(key)), self.buffer(len(key))
            self.write(root, empty_root(kind))
            self.write(leaf, empty_leaf(kind))
            self.write(query, key)
            self.assertEqual(self.call(77, 7, root, leaf, query, 8), (0, 1))
            expected_leaf, _ = insert_leaf(empty_leaf(kind), key)
            self.assertEqual(self.contents(root), insert_root(empty_root(kind), key, 8))
            self.assertEqual(self.contents(leaf), expected_leaf)
            self.assertEqual(self.contents(query, len(key)), key)
            before = self.contents(root), self.contents(leaf)
            for arguments in ((root, leaf, query, 8), (root, root, query, 8), (root, leaf, query, 1)):
                self.assertNotEqual(self.call(77, 7, *arguments)[0], 0)
                self.assertEqual((self.contents(root), self.contents(leaf)), before)
            for arguments in ((root, leaf, query, scratch, 10), (root, root, query, scratch, 8)):
                self.assertNotEqual(self.call(77, 8, *arguments)[0], 0)
                self.assertEqual((self.contents(root), self.contents(leaf)), before)
            self.assertEqual(self.call(77, 8, root, leaf, query, scratch, 8), (0, 1))
            self.assertEqual(self.contents(root), empty_root(kind))
            self.assertEqual(self.contents(leaf), empty_leaf(kind))
            self.assertEqual(self.contents(query, len(key)), key)
            other_key = outgoing_key(3, 0, 1) if kind == OUTGOING else incoming_key(3, 2, 0, 1)
            other_root = insert_root(insert_root(empty_root(kind), key, 8), other_key, 10)
            self.write(root, other_root)
            self.write(leaf, expected_leaf)
            self.assertEqual(self.call(77, 8, root, leaf, query, scratch, 8), (0, 1))
            self.assertEqual(self.contents(root), insert_root(empty_root(kind), other_key, 10))
            self.assertEqual(self.contents(leaf), empty_leaf(kind))

    def test_gubid_adjacency_edit_respects_capacity_before_publication(self):
        path, before, file_id, cache = self.database(13, [(2, 5, 7), (7, 6, 3)])
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        first, second = outgoing_key(1, 0, 1), outgoing_key(2, 0, 2)
        leaf, _ = insert_leaf(empty_leaf(OUTGOING), first)
        leaf, _ = insert_leaf(leaf, second)
        root = insert_root(empty_root(OUTGOING), first, 8)
        content = bytearray(before)
        content[4 * PAGE_SIZE:5 * PAGE_SIZE] = root
        content[8 * PAGE_SIZE:9 * PAGE_SIZE] = leaf
        path.write_bytes(content)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        reopened = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 1)
        root_scratch, leaf_scratch = self.buffer(), self.buffer()
        scratch = [self.buffer(24) for _ in range(3)]
        query = self.buffer(24)
        args = [ws, 4, root_scratch, leaf_scratch, *scratch, 1, query,
                self.buffer(16), self.buffer(8192), 1, 1, self.buffer(8), self.buffer()]
        self.write(query, outgoing_key(3, 0, 3))
        self.assertEqual(self.call(77, 5, *args), (0, 1))
        self.assertEqual(self.call(18, 3, ws), (0, 1))
        self.assertEqual(self.call(18, 4, ws, 4, root_scratch), (0, 0))
        saved = self.contents(ws, self.call(6, 11, ws)[1])
        self.write(query, outgoing_key(0, 0, 0))
        for limit in (1, 2):
            args[12] = limit
            self.assertNotEqual(self.call(77, 5, *args)[0], 0)
            self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(self.read_locked(reopened.value), bytes(content))

    def test_gubid_validates_staged_index_pair_parity(self):
        _, before, file_id, cache, ws, runtime, _, _, _, _ = self.rooted_overflow_fixture(20)
        size = self.call(6, 11, ws)[1]
        image, root, leaf = self.buffer(), self.buffer(), self.buffer()

        def stage(page_id, data):
            self.write(image, data)
            self.assertEqual(self.call(18, 5, ws, page_id, image)[0], 0)

        rows = [(-2, 0, 1, 2), (1, 0, 2, -1), (7, 3, 3, 2)]
        outgoing = [outgoing_key(source, position, edge) for edge, source, target, position in rows]
        incoming = [incoming_key(target, source, position, edge) for edge, source, target, position in rows]
        for kind, root_id, leaf_id, keys in ((OUTGOING, 4, 8, outgoing), (INCOMING, 10, 11, incoming)):
            page = empty_leaf(kind)
            for key in keys:
                page, _ = insert_leaf(page, key)
            stage(leaf_id, page)
            stage(root_id, insert_root(empty_root(kind), min(keys), leaf_id))
        pairs_data = b"".join(out_key + in_key for out_key, in_key in zip(outgoing, incoming))
        pairs = self.buffer(len(pairs_data))
        self.write(pairs, pairs_data)
        outgoing_scratch = [self.buffer(24) for _ in range(5)]
        incoming_scratch = [self.buffer(32) for _ in range(5)]
        args = [ws, 4, 10, 1, 3, pairs, root, leaf, *outgoing_scratch, *incoming_scratch]
        saved = self.contents(ws, size)
        self.assertEqual(self.call(77, 9, *args), (0, 3))
        self.assertEqual(self.contents(pairs, len(pairs_data)), pairs_data)
        self.assertEqual(self.contents(ws, size), saved)
        for index, replacement in ((4, 2), (4, -1), (3, 0), (5, self.buffer(1)),
                                   (8, self.buffer(23)), (12, cache), (17, pairs)):
            invalid = list(args)
            invalid[index] = replacement
            self.assertNotEqual(self.call(77, 9, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        mismatch = outgoing[1] + incoming_key(2, 1, -1, 1)
        missing = outgoing_key(0, -1, 2) + incoming_key(2, 0, -1, 2)
        duplicate = outgoing_key(4, -1, -2) + incoming_key(2, 4, -1, -2)
        for middle in (mismatch, missing, duplicate):
            invalid = outgoing[0] + incoming[0] + middle + outgoing[2] + incoming[2]
            self.write(pairs, invalid)
            self.assertNotEqual(self.call(77, 9, *args)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        self.write(pairs, b"".join(outgoing[i] + incoming[i] for i in (1, 0, 2)))
        self.assertNotEqual(self.call(77, 9, *args)[0], 0)
        self.write(pairs, pairs_data)
        self.assertEqual(self.call(77, 9, *args), (0, 3))
        swapped = list(args)
        swapped[1], swapped[2] = swapped[2], swapped[1]
        self.assertNotEqual(self.call(77, 9, *swapped)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        stage(4, empty_root(OUTGOING))
        stage(10, empty_root(INCOMING))
        empty_saved = self.contents(ws, size)
        empty = list(args)
        empty[4], empty[5] = 0, self.buffer(0)
        self.assertEqual(self.call(77, 9, *empty), (0, 0))
        self.assertNotEqual(self.call(77, 9, *args)[0], 0)
        self.assertEqual(self.contents(ws, size), empty_saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_staged_index_pagination_chunk_and_scan_limits(self):
        keys = [outgoing_key(0, number, number + 1) for number in range(70)]
        keys.append(outgoing_key(1, 0, 100))
        rows = {number + 1: {"id": number + 1, "source_id": 0, "target_id": 1,
                             "position": number, "kind": number % 2}
                for number in range(70)}

        class Runtime:
            def __init__(self):
                self.buffers = {}
                self.next_handle = 100
                self.pages = 0

            def write_buffer(self, handle, data):
                self.buffers[handle][:len(data)] = data

            def read_buffer(self, handle, size):
                return bytes(self.buffers[handle][:size])

        runtime = Runtime()

        def invoke(_runtime, library, operation, *arguments):
            if (library, operation) == (6, 10):
                handle = runtime.next_handle
                runtime.next_handle += 1
                runtime.buffers[handle] = bytearray(arguments[0])
                return handle
            if (library, operation) == (6, 17):
                del runtime.buffers[arguments[0]]
                return 0
            self.assertEqual((library, operation), (77, 4))
            query, output, limit = arguments[-3:]
            lower = bytes(runtime.buffers[query])
            matching = [item for item in keys if item >= lower][:limit + 1]
            runtime.write_buffer(output, b"".join(matching))
            runtime.pages += 1
            return len(matching)

        def get_rows(_runtime, _write_set, normalized, **_kwargs):
            return [rows.get(normalized[0][1])]

        page = bitmap_directory._rooted_indexed_graph_edges_page_staged
        limits = dict(incoming=False, kind=None, max_results=40, cursor=None, table_count=9,
                      max_value_bytes=256, max_scanned_index_keys=70, max_children=2)
        with patch.object(bitmap_directory, "_invoke", side_effect=invoke), \
             patch.object(bitmap_directory, "_get_validated_rooted_bitmap_value", return_value=b"node"), \
             patch.object(bitmap_directory, "_get_validated_rooted_catalog_rows", side_effect=get_rows):
            result, cursor = page(runtime, 1, 2, 0, **limits)
            self.assertEqual([row["id"] for row in result], list(range(1, 41)))
            self.assertEqual(cursor, (40, 41))
            self.assertEqual(runtime.pages, 2)
            result, cursor = page(runtime, 1, 2, 0, **(limits | {"max_results": 70}))
            self.assertEqual(len(result), 70)
            self.assertIsNone(cursor)
            with self.assertRaisesRegex(ValueError, "index key limit"):
                page(runtime, 1, 2, 0, **(limits | {"max_results": 70, "max_scanned_index_keys": 69}))
            with self.assertRaisesRegex(ValueError, "index key limit"):
                page(runtime, 1, 2, 0, **(limits | {"max_scanned_index_keys": 0}))
            self.assertEqual(page(runtime, 1, 2, 2, **(limits | {"max_scanned_index_keys": 0})), ([], None))
            filtered, cursor = page(runtime, 1, 2, 0, **(limits | {"kind": 1, "max_results": 2}))
            self.assertEqual([row["id"] for row in filtered], [2, 4])
            self.assertEqual(cursor, (5, 6))
        self.assertEqual(runtime.buffers, {})

    def test_reclaim_deleted_overflow_across_bitmap_ranges(self):
        path, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10}
        self.assertEqual(delete_rooted_bitmap_value(runtime, clone, 1, 99,
                                                    **edit_limits, reclaim_overflow=True), 0)
        self.assertEqual(self.contents(clone, size), saved)
        with self.assertRaises(ValueError):
            delete_rooted_bitmap_value(runtime, clone, 1, 42, **edit_limits, reclaim_overflow=1)
        self.assertEqual(self.contents(clone, size), saved)
        with self.assertRaises(ValueError):
            delete_rooted_bitmap_value(runtime, clone, 1, 42,
                                       **(edit_limits | {"max_staged_pages": 5, "reclaim_overflow": True}))
        self.assertEqual(self.contents(clone, size), saved)
        self.assertEqual(delete_rooted_bitmap_value(runtime, clone, 1, 42,
                                                    **edit_limits, reclaim_overflow=True), 1)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, clone, **limits),
                         expected | {"ordinary_pages": 3})
        for bitmap_id, freed in ((7, 6), (3, 9)):
            self.assertEqual(self.call(18, 4, clone, bitmap_id, page), (0, 1))
            self.assertEqual(self.call(25, 5, page, freed), (0, 1))
            self.assertEqual(self.call(18, 4, clone, freed, page), (0, 0))
        self.assertEqual(stage_rooted_bitmap_tree(runtime, clone, 2, 6, 9, **edit_limits), 6)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, clone, **limits),
                         expected | {"table_count": 2})
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(6, 17, clone), (0, 0))
        self.assertEqual(self.read_locked(file_id), before)
        journal = self.open_journal("reclaim-initial-temp")
        commit_args = limits | {"directory_path": str(self.root), "database_name": path.name,
                                "temporary_name": "reclaim-initial-temp",
                                "journal_name": "reclaim-initial-journal", "max_staged_pages": 10}
        if os.name == "nt":
            with self.assertRaises(BitmapDirectoryCommitError):
                commit_rooted_bitmap_directory(runtime, ws, journal, 7101, **commit_args)
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, file_id)[0], 0)
            return
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7101, **commit_args), 6)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 4)
        edit_limits["max_write_set_bytes"] = self.call(6, 11, ws)[1]
        self.assertEqual(delete_rooted_bitmap_value(runtime, ws, 1, 42,
                                                    **edit_limits, reclaim_overflow=True), 1)
        journal = self.open_journal("reclaim-delete-temp")
        commit_args |= {"temporary_name": "reclaim-delete-temp", "journal_name": "reclaim-delete-journal"}
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7102, **commit_args), 3)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 1)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 3})
        self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 0))
        self.assertEqual(self.call(13, 2, leaf, 42), (0, -1))
        for bitmap_id, freed in ((7, 6), (3, 9)):
            self.assertEqual(self.call(18, 4, ws, bitmap_id, page), (0, 0))
            self.assertEqual(self.call(25, 5, page, freed), (0, 1))
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_reclaim_replaced_overflow_across_bitmap_ranges(self):
        path, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 10}
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline(runtime, ws, 1, 42, b"new", **edit_limits)
        self.assertEqual(self.contents(ws, size), saved)
        for overrides in ({"max_staged_pages": 5}, {"max_value_bytes": 2}, {"reclaim_overflow": 1}):
            with self.assertRaises(ValueError):
                stage_rooted_bitmap_inline(runtime, ws, 1, 42, b"new",
                                           **(edit_limits | {"reclaim_overflow": True} | overrides))
            self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, 42, b"new",
                                                    **edit_limits, reclaim_overflow=True), 0)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 3})
        encoded, output = self.buffer(35), self.buffer(3)
        self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 1))
        self.assertEqual(self.call(13, 4, leaf, 42, encoded, 0), (0, 35))
        self.assertEqual(self.call(23, 6, encoded, 0, output, 0, 3), (0, 3))
        self.assertEqual(self.contents(output, 3), b"new")
        for bitmap_id, freed in ((7, 6), (3, 9)):
            self.assertEqual(self.call(18, 4, ws, bitmap_id, page), (0, 1))
            self.assertEqual(self.call(25, 5, page, freed), (0, 1))
        self.assertEqual(self.read_locked(file_id), before)
        journal = self.open_journal("replace-overflow-temp")
        commit_args = limits | {"directory_path": str(self.root), "database_name": path.name,
                                "temporary_name": "replace-overflow-temp",
                                "journal_name": "replace-overflow-journal", "max_staged_pages": 10}
        if os.name == "nt":
            with self.assertRaises(BitmapDirectoryCommitError):
                commit_rooted_bitmap_directory(runtime, ws, journal, 7201, **commit_args)
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, file_id)[0], 0)
            return
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7201, **commit_args), 6)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 1)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 3})
        self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 0))
        self.assertEqual(self.call(13, 4, leaf, 42, encoded, 0), (0, 35))
        self.assertEqual(self.call(23, 6, encoded, 0, output, 0, 3), (0, 3))
        self.assertEqual(self.contents(output, 3), b"new")
        for bitmap_id, freed in ((7, 6), (3, 9)):
            self.assertEqual(self.call(18, 4, ws, bitmap_id, page), (0, 0))
            self.assertEqual(self.call(25, 5, page, freed), (0, 1))
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_stage_overflow_with_reused_and_free_pages(self):
        path, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 7
        data = b"x" * 4060 + b"tail"
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10,
                                "max_value_bytes": len(data)}
        for value_data, ids, overrides in (
            (b"", (), {}), (data, None, {}), (data, (6,), {}), (data, (6, 6), {}),
            (data, (True, 9), {}), (data, (6, 13), {}), (data, (6, 9), {"max_value_bytes": 1}),
            (data, (6, 9), {"max_owned_pages": 1}), (data, (6, 9), {"max_staged_pages": 7}),
            (data, (6, 9), {"reclaim_overflow": 1}),
        ):
            with self.assertRaises((ValueError, NativeCatalogError)):
                stage_rooted_bitmap_overflow(runtime, ws, 1, 42, value_data, ids,
                                             **(edit_limits | {"reclaim_overflow": True} | overrides))
            self.assertEqual(self.contents(ws, size), saved)
        for ids in ((6, 9), (4, 10)):
            with self.assertRaises(NativeCatalogError):
                stage_rooted_bitmap_overflow(runtime, ws, 1, 42, data, ids, **edit_limits)
            self.assertEqual(self.contents(ws, size), saved)
        clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_inline(runtime, clone, 1, 44, b"old", **edit_limits), 1)
        self.assertEqual(stage_rooted_bitmap_overflow(runtime, clone, 1, 44, b"new", (4,), **edit_limits), 0)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, clone, **limits),
                         expected | {"ordinary_pages": 6})
        self.assertEqual(self.call(6, 17, clone), (0, 0))
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(stage_rooted_bitmap_overflow(runtime, ws, 1, 42, data, (9, 6),
                                                      **edit_limits, reclaim_overflow=True), 0)
        self.assertEqual(stage_rooted_bitmap_overflow(runtime, ws, 1, 43, data, (4, 10), **edit_limits), 1)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 7})
        envelope, output = self.buffer(32), self.buffer(len(data))
        for key, first in ((42, 9), (43, 4)):
            self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, 32))
            self.assertEqual(self.call(23, 5, envelope), (0, first))
            self.assertEqual(self.call(23, 8, envelope, ws, page), (0, len(data)))
            self.assertEqual(self.call(21, 5, ws, first, page, output, 0), (0, len(data)))
            self.assertEqual(self.contents(output, len(data)), data)
        self.assertEqual(self.read_locked(file_id), before)
        journal = self.open_journal("insert-overflow-temp")
        commit_args = limits | {"directory_path": str(self.root), "database_name": path.name,
                                "temporary_name": "insert-overflow-temp",
                                "journal_name": "insert-overflow-journal", "max_staged_pages": 10}
        if os.name == "nt":
            with self.assertRaises(BitmapDirectoryCommitError):
                commit_rooted_bitmap_directory(runtime, ws, journal, 7301, **commit_args)
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, file_id)[0], 0)
            return
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7301, **commit_args), 10)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 1)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 7})
        self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 0))
        for key, first in ((42, 9), (43, 4)):
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, 32))
            self.assertEqual(self.call(23, 5, envelope), (0, first))
            self.assertEqual(self.call(21, 5, ws, first, page, output, 0), (0, len(data)))
            self.assertEqual(self.contents(output, len(data)), data)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_plan_free_rooted_pages_without_reserving(self):
        path, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 9
        size = self.call(6, 11, ws)[1]
        plan_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10}
        saved = self.contents(ws, size)
        for count, overrides in ((-1, {}), (True, {}), (1, {"max_owned_pages": 5}),
                                 (0, {"max_staged_pages": 5}), (2, {"max_staged_pages": 9}),
                                 (1, {"max_write_set_bytes": size - 1})):
            with self.assertRaises((ValueError, NativeCatalogError)):
                plan_rooted_bitmap_pages(runtime, ws, count, **(plan_limits | overrides))
            self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(plan_rooted_bitmap_pages(runtime, ws, 0, **plan_limits), ())
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            pages = plan_rooted_bitmap_pages(runtime, ws, 2, **plan_limits)
        self.assertEqual(sum(call.args[1:3] == (64, 9) for call in native.call_args_list), 1)
        self.assertEqual(pages, (4, 8))
        self.assertEqual(plan_rooted_bitmap_pages(runtime, ws, 2, **plan_limits), pages)
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_overflow_auto(runtime, ws, 1, 43, b"too long", **plan_limits, max_value_bytes=1)
        self.assertEqual(self.contents(ws, size), saved)
        clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_overflow_auto(
            runtime, clone, 1, 42, b"new", **plan_limits, max_value_bytes=3, reclaim_overflow=True),
            (0, (4,)))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, clone, **limits),
                         expected | {"ordinary_pages": 4})
        self.assertEqual(self.call(6, 17, clone), (0, 0))
        self.assertEqual(self.contents(ws, size), saved)
        data = b"x" * 4061
        self.assertEqual(stage_rooted_bitmap_overflow_auto(
            runtime, ws, 1, 43, data, **plan_limits, max_value_bytes=len(data)), (1, pages))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 7})
        self.assertEqual(self.read_locked(file_id), before)
        journal = self.open_journal("plan-pages-temp")
        commit_args = limits | {"directory_path": str(self.root), "database_name": path.name,
                                "temporary_name": "plan-pages-temp", "journal_name": "plan-pages-journal",
                                "max_staged_pages": 10}
        if os.name == "nt":
            with self.assertRaises(BitmapDirectoryCommitError):
                commit_rooted_bitmap_directory(runtime, ws, journal, 7501, **commit_args)
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, file_id)[0], 0)
            return
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7501, **commit_args), 10)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 8)
        plan_limits |= {"max_write_set_bytes": self.call(6, 11, ws)[1], "max_owned_pages": 10}
        saved = self.contents(ws, plan_limits["max_write_set_bytes"])
        self.assertEqual(plan_rooted_bitmap_pages(runtime, ws, 2, **plan_limits), (10, 11))
        with self.assertRaisesRegex(ValueError, "insufficient free pages"):
            plan_rooted_bitmap_pages(runtime, ws, 3, **plan_limits)
        self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_read_owned_rooted_adjacency_pages(self):
        path, before, file_id, cache, ws, runtime, page, _, limits, expected = self.rooted_overflow_fixture(20)
        limits["max_owned_pages"] = 12
        key = outgoing_key(0, -1, 2)
        leaf, _ = insert_leaf(empty_leaf(OUTGOING), key)
        root = insert_root(empty_root(OUTGOING), key, 8)
        descriptors, _ = read_bitmap_directory(runtime, ws, 12, max_pages=1, max_ranges=2)
        sequence = self.buffer(len(descriptors))
        self.write(sequence, descriptors)
        descriptor = self.buffer(32)
        verify, image, bitmap, target = (self.buffer() for _ in range(4))
        ids = self.vector([0, 0])
        indexes, images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        self.write(image, root)
        self.assertEqual(self.call(64, 1, ws, sequence, descriptor, ids, verify, 4,
                                   image, bitmap, target, indexes, images), (0, 4))
        self.write(image, leaf)
        self.assertEqual(self.call(18, 5, ws, 8, image), (0, 1))
        with self.assertRaises((ValueError, NativeCatalogError)):
            read_rooted_bitmap_adjacency_tree(runtime, ws, 4, max_children=1, **limits)
        self.assertEqual(self.call(18, 6, ws, 8), (0, 1))
        self.assertEqual(self.call(64, 1, ws, sequence, descriptor, ids, verify, 8,
                                   image, bitmap, target, indexes, images), (0, 8))
        saved = self.contents(ws, self.call(6, 11, ws)[1])
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as invoke:
            found_root, found_leaves, ownership = read_rooted_bitmap_adjacency_tree(
                runtime, ws, 4, max_children=1, **limits)
        self.assertTrue(any(call.args[1:3] == (77, 2) for call in invoke.call_args_list))
        self.assertEqual((found_root, found_leaves), (root, {8: leaf}))
        self.assertEqual(ownership, expected | {"ordinary_pages": 7})
        bad_leaf = bytearray(leaf)
        bad_leaf[0] = 0
        self.write(image, bytes(bad_leaf))
        self.assertEqual(self.call(18, 5, ws, 8, image)[0], 0)
        invalid = self.contents(ws, len(saved))
        with self.assertRaises((ValueError, NativeCatalogError)):
            read_rooted_bitmap_adjacency_tree(runtime, ws, 4, max_children=1, **limits)
        self.assertEqual(self.contents(ws, len(saved)), invalid)
        self.write(image, leaf)
        self.assertEqual(self.call(18, 5, ws, 8, image)[0], 0)
        self.assertEqual(self.contents(ws, len(saved)), saved)
        for root_id, child_limit, other in ((4, 0, ()), (13, 1, ()), (4, 1, (8,))):
            with self.assertRaises((ValueError, NativeCatalogError)):
                read_rooted_bitmap_adjacency_tree(runtime, ws, root_id, max_children=child_limit,
                                                  other_pages=other, **limits)
            self.assertEqual(self.contents(ws, len(saved)), saved)
        for child in (1, 4, 13):
            self.write(image, insert_root(empty_root(OUTGOING), key, child))
            self.assertEqual(self.call(18, 5, ws, 4, image)[0], 0)
            changed = self.contents(ws, len(saved))
            with self.assertRaises(ValueError):
                read_rooted_bitmap_adjacency_tree(runtime, ws, 4, max_children=1, **limits)
            self.assertEqual(self.contents(ws, len(saved)), changed)
        self.write(image, root)
        self.assertEqual(self.call(18, 5, ws, 4, image)[0], 0)
        self.assertEqual(self.contents(ws, len(saved)), saved)
        smaller = outgoing_key(0, -2, 1)
        updated_leaf, _ = insert_leaf(leaf, smaller)
        updated_root = insert_root(empty_root(OUTGOING), smaller, 8)
        stage_limits = limits | {"max_children": 1, "max_write_set_bytes": len(saved),
                                 "max_staged_pages": self.call(18, 3, ws)[1]}
        self.assertEqual(replace_rooted_bitmap_adjacency_tree(
            runtime, ws, 4, root, {8: leaf}, **stage_limits), 0)
        for overrides in ({"max_write_set_bytes": len(saved) - 1},
                          {"max_staged_pages": stage_limits["max_staged_pages"] - 1}):
            with self.assertRaises(ValueError):
                replace_rooted_bitmap_adjacency_tree(runtime, ws, 4, updated_root, {8: updated_leaf},
                                                      **(stage_limits | overrides))
            self.assertEqual(self.contents(ws, len(saved)), saved)
        with self.assertRaises(ValueError):
            replace_rooted_bitmap_adjacency_tree(runtime, ws, 4, updated_root, {4: updated_leaf}, **stage_limits)
        incoming = incoming_key(1, 0, 0, 1)
        other_leaf, _ = insert_leaf(empty_leaf(INCOMING), incoming)
        other_root = insert_root(empty_root(INCOMING), incoming, 8)
        with self.assertRaisesRegex(ValueError, "direction"):
            replace_rooted_bitmap_adjacency_tree(runtime, ws, 4, other_root, {8: other_leaf}, **stage_limits)
        self.assertEqual(self.contents(ws, len(saved)), saved)
        invoke = bitmap_directory._invoke
        staged = []

        def fail_second_stage(call, library, operation, *args):
            if (library, operation) == (18, 5):
                staged.append(args[1])
                if len(staged) == 2:
                    raise RuntimeError("injected staging failure")
            return invoke(call, library, operation, *args)

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_second_stage):
            with self.assertRaisesRegex(RuntimeError, "injected"):
                replace_rooted_bitmap_adjacency_tree(runtime, ws, 4, updated_root, {8: updated_leaf}, **stage_limits)
        self.assertEqual(len(staged), 2)
        self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(replace_rooted_bitmap_adjacency_tree(
            runtime, ws, 4, updated_root, {8: updated_leaf}, **stage_limits), 2)
        self.assertEqual(read_rooted_bitmap_adjacency_tree(runtime, ws, 4, max_children=1, **limits)[:2],
                         (updated_root, {8: updated_leaf}))
        left, right = split_leaf(updated_leaf, 1)
        split_root = insert_root(insert_root(empty_root(OUTGOING), smaller, 8), key, 10)
        split_limits = stage_limits | {"max_children": 2, "max_staged_pages": 20}
        prior = self.contents(ws, len(saved))
        with self.assertRaises((ValueError, NativeCatalogError)):
            stage_rooted_bitmap_adjacency_tree(runtime, ws, 4, split_root, {8: left, 10: right},
                                               **(split_limits | {"max_staged_pages": 0}))
        self.assertEqual(self.contents(ws, len(saved)), prior)
        occupied_root = insert_root(insert_root(empty_root(OUTGOING), smaller, 8), key, 5)
        with self.assertRaises((ValueError, NativeCatalogError)):
            stage_rooted_bitmap_adjacency_tree(runtime, ws, 4, occupied_root, {8: left, 5: right},
                                               **split_limits)
        self.assertEqual(self.contents(ws, len(saved)), prior)

        def fail_claim(call, library, operation, *args):
            if (library, operation) == (64, 1):
                raise RuntimeError("injected claim failure")
            return invoke(call, library, operation, *args)

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_claim):
            with self.assertRaisesRegex(RuntimeError, "injected claim"):
                stage_rooted_bitmap_adjacency_tree(runtime, ws, 4, split_root, {8: left, 10: right},
                                                   **split_limits)
        self.assertEqual(self.contents(ws, len(saved)), prior)
        self.assertEqual(stage_rooted_bitmap_adjacency_tree(
            runtime, ws, 4, split_root, {8: left, 10: right}, **split_limits),
                         {"claimed": (10,), "released": (), "updated": 2})
        self.assertEqual(read_rooted_bitmap_adjacency_tree(runtime, ws, 4, max_children=2, **limits)[:2],
                         (split_root, {8: left, 10: right}))
        merged_root = insert_root(empty_root(OUTGOING), smaller, 10)
        self.assertEqual(stage_rooted_bitmap_adjacency_tree(
            runtime, ws, 4, merged_root, {10: updated_leaf}, **split_limits),
                         {"claimed": (), "released": (8,), "updated": 2})
        self.assertEqual(read_rooted_bitmap_adjacency_tree(runtime, ws, 4, max_children=2, **limits)[:2],
                         (merged_root, {10: updated_leaf}))
        extra = outgoing_key(0, 3, 3)
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(insert_rooted_bitmap_adjacency_key(runtime, ws, 4, extra, **split_limits), (True, None))
        self.assertTrue(any(call.args[1:3] == (77, 5) for call in native.call_args_list))
        self.assertEqual(insert_rooted_bitmap_adjacency_key(runtime, ws, 4, extra, **split_limits), (False, None))
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(delete_rooted_bitmap_adjacency_key(runtime, ws, 4, extra, **split_limits), (True, None))
        self.assertTrue(any(call.args[1:3] == (77, 5) for call in native.call_args_list))
        self.assertEqual(delete_rooted_bitmap_adjacency_key(runtime, ws, 4, extra, **split_limits), (False, None))
        self.assertEqual(delete_rooted_bitmap_adjacency_key(runtime, ws, 4, smaller, **split_limits), (True, None))
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(delete_rooted_bitmap_adjacency_key(runtime, ws, 4, key, **split_limits), (True, 10))
        self.assertTrue(any(call.args[1:3] == (77, 8) for call in native.call_args_list))
        self.assertEqual(read_rooted_bitmap_adjacency_tree(runtime, ws, 4, max_children=2, **limits)[:2],
                         (empty_root(OUTGOING), {}))
        self.assertEqual(delete_rooted_bitmap_adjacency_key(runtime, ws, 4, key, **split_limits), (False, None))
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(insert_rooted_bitmap_adjacency_key(runtime, ws, 4, key, **split_limits), (True, 8))
        self.assertTrue(any(call.args[1:3] == (77, 7) for call in native.call_args_list))
        full = empty_leaf(OUTGOING)
        capacity = (PAGE_SIZE - 16) // 24
        for value_id in range(capacity):
            full, _ = insert_leaf(full, outgoing_key(0, value_id, value_id))
        full_root = insert_root(empty_root(OUTGOING), outgoing_key(0, 0, 0), 8)
        self.assertEqual(stage_rooted_bitmap_adjacency_tree(runtime, ws, 4, full_root, {8: full}, **split_limits),
                         {"claimed": (), "released": (), "updated": 2})
        before_split = self.contents(ws, len(saved))
        with self.assertRaises((ValueError, NativeCatalogError)):
            insert_rooted_bitmap_adjacency_key(
                runtime, ws, 4, outgoing_key(0, capacity, capacity),
                **(split_limits | {"max_children": 1}))
        self.assertEqual(self.contents(ws, len(saved)), before_split)
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(insert_rooted_bitmap_adjacency_key(
                runtime, ws, 4, outgoing_key(0, capacity, capacity), **split_limits), (True, 10))
        self.assertTrue(any(call.args[1:3] == (77, 6) for call in native.call_args_list))
        final_root, final_leaves, _ = read_rooted_bitmap_adjacency_tree(runtime, ws, 4, max_children=2, **limits)
        self.assertEqual(set(final_leaves), {8, 10})
        self.assertEqual(validate_tree(final_root, final_leaves)["keys"], capacity + 1)
        self.assertEqual(self.read_locked(file_id), before)
        if os.name != "nt":
            journal = self.open_journal("adjacency-pages-temp")
            committed = commit_rooted_bitmap_directory(
                runtime, ws, journal, 7502, **limits, other_pages=(4, 8, 10),
                directory_path=str(self.root), database_name=path.name,
                temporary_name="adjacency-pages-temp", journal_name="adjacency-pages-journal",
                max_staged_pages=20)
            self.assertGreater(committed, 0)
            self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        if os.name != "nt":
            reopened = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
            _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
            _, ws = self.call(18, 1, cache, 20)
            self.assertEqual(read_rooted_bitmap_adjacency_tree(runtime, ws, 4, max_children=2, **limits)[:2],
                             (final_root, final_leaves))
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_gubid_encodes_primary_edges_to_index_pairs(self):
        examples = ((0, 1, -(2**63), -(2**63)), (2, 3, 0, 0),
                    (2**63 - 1, 2**63 - 1, 2**63 - 1, 2**63 - 1))
        packed = bytearray()
        expected = bytearray()
        for source, target, position, edge in examples:
            packed.extend(source.to_bytes(8, "little"))
            packed.extend(target.to_bytes(8, "little"))
            packed.extend((int(position < 0), int(edge < 0)))
            packed.extend(b"\0" * 6)
            for value in (position, edge):
                packed.extend(((-value - 1) if value < 0 else value).to_bytes(8, "little"))
            expected.extend(outgoing_key(source, position, edge))
            expected.extend(incoming_key(target, source, position, edge))
        source, output, outgoing, incoming = (
            self.buffer(len(packed)), self.buffer(len(expected)), self.buffer(24), self.buffer(32))
        self.write(source, bytes(packed))
        args = [source, output, outgoing, incoming]
        self.assertEqual(self.call(77, 10, *args), (0, len(examples)))
        self.assertEqual(self.contents(output, len(expected)), bytes(expected))
        self.assertEqual(self.contents(source, len(packed)), bytes(packed))
        for offset, replacement in ((16, 2), (17, 2), (18, 1), (7, 128), (31, 128), (39, 128), (8, 0)):
            invalid = bytearray(packed)
            invalid[offset] = replacement
            if offset == 8:
                invalid[8:16] = b"\0" * 8
            self.write(source, bytes(invalid))
            self.assertNotEqual(self.call(77, 10, *args)[0], 0)
        self.write(source, bytes(packed))
        self.assertNotEqual(self.call(77, 10, source, source, outgoing, incoming)[0], 0)
        self.assertNotEqual(self.call(77, 10, source, self.buffer(55), outgoing, incoming)[0], 0)
        empty = self.buffer(0)
        self.assertEqual(self.call(77, 10, empty, self.buffer(0), outgoing, incoming), (0, 0))

    def test_gubid_sorts_packed_primary_edges(self):
        rng = random.Random(871)
        edge_ids = [-(2**63), 2**63 - 1, 0, -1, 1, 1] + [rng.randrange(-50, 51) for _ in range(31)]
        rng.shuffle(edge_ids)
        rows = []
        for index, edge in enumerate(edge_ids):
            row = bytearray(40)
            row[0:8] = index.to_bytes(8, "little")
            row[17] = int(edge < 0)
            row[32:40] = ((-edge - 1) if edge < 0 else edge).to_bytes(8, "little")
            rows.append((edge, bytes(row)))
        for length in (0, 1, 2, 3, 5, len(rows)):
            original = b"".join(row for _, row in rows[:length])
            expected = b"".join(row for _, row in sorted(rows[:length], key=lambda item: item[0]))
            source, work = self.buffer(len(original)), self.buffer(len(original))
            if original:
                self.write(source, original)
            self.assertEqual(self.call(77, 11, source, work), (0, length))
            self.assertEqual(self.contents(source, len(original)), expected)
        source, work = self.buffer(40), self.buffer(40)
        invalid = bytearray(rows[0][1])
        invalid[17] = 2
        self.write(source, bytes(invalid))
        self.assertNotEqual(self.call(77, 11, source, work)[0], 0)
        self.assertEqual(self.contents(source, 40), bytes(invalid))
        invalid[17] = 0
        invalid[39] = 128
        self.write(source, bytes(invalid))
        self.assertNotEqual(self.call(77, 11, source, work)[0], 0)
        self.assertEqual(self.contents(source, 40), bytes(invalid))
        self.assertNotEqual(self.call(77, 11, source, source)[0], 0)
        self.assertNotEqual(self.call(77, 11, source, self.buffer(39))[0], 0)

    def test_validate_owned_adjacency_indexes_against_edges(self):
        _, before, file_id, cache, ws, runtime, _, _, limits, expected = self.rooted_overflow_fixture(20)
        limits["max_owned_pages"] = 12
        edge = {"id": -4, "source_id": 0, "target_id": 1, "position": 3}
        out_key = outgoing_key(0, 3, -4)
        in_key = incoming_key(1, 0, 3, -4)
        out_leaf, _ = insert_leaf(empty_leaf(OUTGOING), out_key)
        in_leaf, _ = insert_leaf(empty_leaf(INCOMING), in_key)
        out_root = insert_root(empty_root(OUTGOING), out_key, 8)
        in_root = insert_root(empty_root(INCOMING), in_key, 11)
        descriptors, _ = read_bitmap_directory(runtime, ws, 12, max_pages=1, max_ranges=2)
        sequence = self.buffer(len(descriptors))
        self.write(sequence, descriptors)
        descriptor = self.buffer(32)
        verify, image, bitmap, target = (self.buffer() for _ in range(4))
        ids = self.vector([0, 0])
        indexes, images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        for page_id, content in ((4, out_root), (8, out_leaf), (10, in_root), (11, in_leaf)):
            self.write(image, content)
            self.assertEqual(self.call(64, 1, ws, sequence, descriptor, ids, verify, page_id,
                                       image, bitmap, target, indexes, images), (0, page_id))
        saved = self.contents(ws, self.call(6, 11, ws)[1])
        with patch("gubid.native_bitmap_directory._invoke", wraps=bitmap_directory._invoke) as invoke:
            self.assertEqual(validate_rooted_bitmap_adjacency_indexes(
                runtime, ws, 4, 10, [edge], max_children=1, max_edges=1, **limits),
                             {"edges": 1, "ownership": expected | {"ordinary_pages": 9}})
        self.assertTrue(any(call.args[1:3] == (77, 10) for call in invoke.call_args_list))
        self.assertTrue(any(call.args[1:3] == (77, 11) for call in invoke.call_args_list))
        for rows, overrides in (([], {}), ([edge], {"max_edges": 0}), ([edge], {"other_pages": (8,)}),
                                ([edge | {"id": 2**63}], {}), ([edge | {"id": True}], {}),
                                ([edge | {"source_id": -1}], {}), ([edge | {"target_id": 0}], {}),
                                ([edge | {"position": -(2**63) - 1}], {})):
            with self.assertRaises((ValueError, NativeCatalogError)):
                validate_rooted_bitmap_adjacency_indexes(
                    runtime, ws, 4, 10, rows, **({"max_children": 1, "max_edges": 1} | limits | overrides))
            self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)

    @unittest.skipIf(os.name == "nt", "Rooted journal publication is not supported on Windows")
    def test_commit_discoverable_indexed_catalog_and_reopen(self):
        ranges = [(2, 28, 2)]
        path, _, file_id, cache = self.database(30, ranges, releases={2: tuple(range(3, 30))})
        blank = self.buffer()
        self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
        self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
        _, ws = self.call(18, 1, cache, 28)
        size = self.call(6, 11, ws)[1]
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        source, _, _ = self.work(ranges)
        descriptors = self.contents(source, 32)
        tables = tuple((index, index * 2 + 2, index * 2 + 3) for index in range(1, 10))
        limits = dict(max_directory_pages=1, max_ranges=1, max_file_pages=30, max_owned_pages=27)
        edits = limits | {"max_write_set_bytes": size, "max_staged_pages": 28}
        validation = dict(table_count=9, max_children=0, max_scanned_edges=0, max_value_bytes=256,
                          max_records=50, max_total_bytes=5000)
        bootstrap_rooted_bitmap_directory(runtime, ws, descriptors, tables, (3,), **edits)
        _, _, metadata = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": None, "language_version": 22, "library_id": None})
        stage_rooted_bitmap_inline(runtime, ws, 1, 1, metadata, **edits, max_value_bytes=256)
        baseline_journal = self.open_journal("discoverable-baseline-temp")
        self.assertGreater(commit_rooted_bitmap_catalog(
            runtime, ws, baseline_journal, 7502, directory_path=str(self.root), database_name=path.name,
            temporary_name="discoverable-baseline-temp", journal_name="discoverable-baseline-journal",
            table_count=9, max_value_bytes=256, max_records=50, max_total_bytes=5000,
            **limits, max_staged_pages=28), 0)
        self.assertEqual(self.call(6, 2, baseline_journal)[0], 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        before = self.read_locked(file_id)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        from gubid.__main__ import main
        migration_cli = ["rooted-discovered-migrate-preview", str(path), "--max-children", "0",
                         "--max-scanned-edges", "0", "--max-write-set-bytes", str(size),
                         "--max-staged-pages", "28", "--capacity", "28", "--identity", "123",
                         "--journal", "discoverable-baseline-journal", "--max-directory-pages", "1",
                         "--max-ranges", "1", "--max-file-pages", "30", "--max-owned-pages", "27",
                         "--max-value-bytes", "256", "--max-records", "50", "--max-total-bytes", "5000",
                         "--build-root", str(self.root), "--build-name", "unused-discovered-migration"]
        from gubid.database import initialize
        reference = self.root / "discoverable-cli-reference.sqlite"
        initialize(reference)
        compare_cli = ["rooted-discovered-compare", str(path), str(reference), "--max-children", "0",
                       "--max-scanned-edges", "0", "--max-write-set-bytes", str(size), "--capacity", "28",
                       "--identity", "123", "--journal", "discoverable-baseline-journal",
                       "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "30",
                       "--max-owned-pages", "27", "--max-value-bytes", "256", "--max-records", "50",
                       "--max-total-bytes", "5000", "--build-root", str(self.root), "--build-name", "unused-comparison"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(compare_cli), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["metadata"]["version"], 2)
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(migration_cli), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["format"], "gubid-rooted-discovered-migration-preview")
        self.assertEqual(path.read_bytes(), before)
        invalid_migration = list(migration_cli)
        invalid_migration[invalid_migration.index("--max-scanned-edges") + 1] = "-1"
        with patch("gubid.__main__._build_rooted_runtime") as build, redirect_stderr(io.StringIO()):
            self.assertEqual(main(invalid_migration), 2)
            build.assert_not_called()
        self.assertEqual(path.read_bytes(), before)
        migration_apply = list(migration_cli)
        migration_apply[0] = "rooted-discovered-migrate-apply"
        migration_apply += ["--temporary", "discoverable-migration-cli-temp",
                            "--commit-journal", "discoverable-migration-cli-journal", "--transaction", "7508"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(migration_apply), 0, errors.getvalue())
        migration_report = json.loads(output.getvalue())
        self.assertEqual(migration_report["format"], "gubid-rooted-discovered-migration-result")
        self.assertGreater(migration_report["committed_pages"], 0)
        self.assertNotEqual(path.read_bytes(), before)
        compare_cli[compare_cli.index("--journal") + 1] = "discoverable-migration-cli-journal"
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(compare_cli), 0, errors.getvalue())
        comparison = json.loads(output.getvalue())
        self.assertEqual((comparison["format"], comparison["metadata"]["version"], comparison["edges"]),
                         ("gubid-rooted-discovered-comparison", 3, 0))
        invalid_compare = list(compare_cli)
        invalid_compare[invalid_compare.index("--max-children") + 1] = "-1"
        with patch("gubid.__main__._build_rooted_runtime") as build, redirect_stderr(io.StringIO()):
            self.assertEqual(main(invalid_compare), 2)
            build.assert_not_called()
        same_path = list(compare_cli)
        same_path[2] = str(path)
        with patch("gubid.__main__._build_rooted_runtime") as build, redirect_stderr(io.StringIO()):
            self.assertEqual(main(same_path), 2)
            build.assert_not_called()
        from gubid.native_catalog import RecoveredNativeCatalog, _invoke
        with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                    database_name=path.name, journal_name="discoverable-migration-cli-journal") as recovered:
            recovered_ws = _invoke(runtime, 18, 1, recovered.cache, 28)
            try:
                recovered_view = bitmap_directory.validate_discovered_rooted_bitmap_catalog(
                    runtime, recovered_ws, **limits, **validation, max_write_set_bytes=size)
                self.assertEqual((recovered_view["metadata"]["version"], recovered_view["edges"]), (3, 0))
            finally:
                _invoke(runtime, 18, 2, recovered_ws)
        path.write_bytes(before)
        opened = ctypes.c_int64()
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(opened)), 0)
        file_id = opened.value
        self.assertEqual(self.call(6, 8, file_id, 2), (0, 0))
        _, cache = self.call(11, 1, file_id, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 28)
        journal = self.open_journal("discoverable-temp")
        commit = bitmap_directory.commit_discoverable_rooted_bitmap_catalog
        args = dict(directory_path=str(self.root), database_name=path.name,
                    temporary_name="discoverable-temp", journal_name="discoverable-journal")
        with self.assertRaisesRegex(ValueError, "version 3"):
            commit(runtime, ws, journal, 7503, **args, **validation, **edits)
        self.assertEqual(self.read_locked(file_id), before)
        migrated = bitmap_directory.stage_discoverable_rooted_bitmap_indexes(runtime, ws, **validation, **edits)
        staged = self.contents(ws, size)
        self.write(blank, empty_root(INCOMING))
        self.assertEqual(self.call(18, 5, ws, migrated["outgoing_root"], blank)[0], 0)
        with self.assertRaisesRegex(ValueError, "direction"):
            commit(runtime, ws, journal, 7503, **args, **validation, **edits)
        self.assertEqual(self.read_locked(file_id), before)
        self.write(blank, empty_root(OUTGOING))
        self.assertEqual(self.call(18, 5, ws, migrated["outgoing_root"], blank)[0], 0)
        self.assertEqual(self.contents(ws, size), staged)
        with self.assertRaises(ValueError):
            commit(runtime, ws, journal, 7503, **args, **validation, **(edits | {"max_staged_pages": 0}))
        self.assertEqual(self.contents(ws, size), staged)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertGreater(commit(runtime, ws, journal, 7503, **args, **validation, **edits), 0)
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        reopened = ctypes.c_int64()
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 28)
        result = bitmap_directory.validate_discovered_rooted_bitmap_catalog(
            runtime, ws, **limits, **validation, max_write_set_bytes=size)
        self.assertEqual((result["metadata"]["version"], result["edges"], result["catalog"]["record_count"]),
                         (3, 0, 1))
        with self.assertRaises(NativeCatalogError):
            validate_rooted_bitmap_directory(runtime, ws, **limits)
        before_graph = self.read_locked(reopened.value)
        batch = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "node", "as": "n", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 42, "intention": "value"},
            {"op": "edge", "source": 0, "target": "n", "kind": 1, "position": -2}]}
        graph_validation = validation | {"max_children": 1, "max_scanned_edges": 1}
        graph_args = args | {"temporary_name": "discoverable-graph-temp", "journal_name": "discoverable-graph-journal"}
        graph_journal = self.open_journal("discoverable-graph-temp")
        apply = bitmap_directory.apply_discoverable_rooted_bitmap_graph_batch
        graph_limits = graph_validation | edits | {"max_operations": 2, "max_touched_rows": 3,
                                                     "max_edits": 3, "max_edit_bytes": 1000}
        saved = self.contents(ws, size)
        with patch("gubid.native_catalog._require_posix_publication",
                   side_effect=ValueError("injected unsupported platform")):
            with self.assertRaisesRegex(ValueError, "unsupported platform"):
                apply(runtime, ws, batch, graph_journal, 7505, **graph_args, **graph_limits)
        self.assertEqual(self.contents(ws, size), saved)
        applied = apply(runtime, ws, batch, graph_journal, 7505, **graph_args, **graph_limits)
        self.assertGreater(applied["committed_pages"], 0)
        self.assertEqual((applied["outgoing_changes"], applied["incoming_changes"]), (1, 1))
        self.assertEqual(self.call(6, 2, graph_journal)[0], 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                    database_name=path.name, journal_name="discoverable-graph-journal") as recovered:
            recovered_ws = _invoke(runtime, 18, 1, recovered.cache, 28)
            try:
                self.assertEqual(bitmap_directory.validate_discovered_rooted_bitmap_catalog(
                    runtime, recovered_ws, **limits, **graph_validation, max_write_set_bytes=size)["edges"], 1)
            finally:
                _invoke(runtime, 18, 2, recovered_ws)
        after_graph = path.read_bytes()
        compare_cli[compare_cli.index("--journal") + 1] = "discoverable-graph-journal"
        compare_cli[compare_cli.index("--max-children") + 1] = "1"
        compare_cli[compare_cli.index("--max-scanned-edges") + 1] = "1"
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(compare_cli), 2)
        self.assertEqual(path.read_bytes(), after_graph)
        cli = ["rooted-discovered-edges", str(path), "0", "--max-children", "1",
               "--max-scanned-edges", "1", "--max-scanned-index-keys", "1", "--max-results", "1",
               "--max-write-set-bytes", str(size), "--capacity", "28", "--identity", "123",
               "--journal", "discoverable-graph-journal", "--max-directory-pages", "1", "--max-ranges", "1",
               "--max-file-pages", "30", "--max-owned-pages", "27", "--max-value-bytes", "256",
               "--max-records", "50", "--max-total-bytes", "5000", "--build-root", str(self.root),
               "--build-name", "unused-discovered-read"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(cli), 0, errors.getvalue())
        report = json.loads(output.getvalue())
        self.assertEqual(report["format"], "gubid-rooted-discovered-edges")
        self.assertEqual([row["position"] for row in report["edges"]], [-2])
        self.assertIsNone(report["cursor"])
        bad_cli = list(cli)
        bad_cli[bad_cli.index("--max-write-set-bytes") + 1] = "0"
        with patch("gubid.__main__._build_rooted_runtime") as build, redirect_stderr(io.StringIO()):
            self.assertEqual(main(bad_cli), 2)
            build.assert_not_called()
        self.assertEqual(path.read_bytes(), after_graph)
        edit_path = self.root / "discoverable-cli-edit.json"
        edit_path.write_text(json.dumps({"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "update_edge", "id": report["edges"][0]["id"], "position": 6}]}), encoding="utf-8")
        edit_cli = ["rooted-discovered-graph-preview", str(path), str(edit_path), "--max-children", "1",
                    "--max-scanned-edges", "1", "--max-operations", "1", "--max-touched-rows", "2",
                    "--max-edits", "2", "--max-edit-bytes", "1000", "--max-write-set-bytes", str(size),
                    "--max-staged-pages", "28", "--capacity", "28", "--identity", "123",
                    "--journal", "discoverable-graph-journal", "--max-directory-pages", "1", "--max-ranges", "1",
                    "--max-file-pages", "30", "--max-owned-pages", "27", "--max-value-bytes", "256",
                    "--max-records", "50", "--max-total-bytes", "5000", "--build-root", str(self.root),
                    "--build-name", "unused-discovered-edit"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(edit_cli), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["format"], "gubid-rooted-discovered-graph-preview")
        self.assertEqual(path.read_bytes(), after_graph)
        apply_cli = list(edit_cli)
        apply_cli[0] = "rooted-discovered-graph-apply"
        apply_cli += ["--temporary", "discoverable-cli-temp", "--commit-journal", "discoverable-cli-journal",
                      "--transaction", "7507"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(apply_cli), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["format"], "gubid-rooted-discovered-graph-batch-result")
        cli[cli.index("--journal") + 1] = "discoverable-cli-journal"
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(cli), 0, errors.getvalue())
        self.assertEqual([row["position"] for row in json.loads(output.getvalue())["edges"]], [6])
        after_graph = path.read_bytes()
        graph_changed = [page for page in range(1, 30) if before_graph[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
                         != after_graph[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]]
        self.assertGreater(len(graph_changed), 1)
        graph_partial = bytearray(before_graph)
        for page in graph_changed[::2]:
            graph_partial[page * PAGE_SIZE:(page + 1) * PAGE_SIZE] = after_graph[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
        path.write_bytes(graph_partial)
        graph_recovery = self.root / "discoverable-graph-interrupted"
        graph_recovery.write_bytes(journal_image(123, 30, 7506, [
            (page, before_graph[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]) for page in graph_changed]))
        with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                    database_name=path.name, journal_name=graph_recovery.name) as recovered:
            recovered_ws = _invoke(runtime, 18, 1, recovered.cache, 28)
            try:
                self.assertEqual(bitmap_directory.validate_discovered_rooted_bitmap_catalog(
                    runtime, recovered_ws, **limits, **validation, max_write_set_bytes=size)["edges"], 0)
            finally:
                _invoke(runtime, 18, 2, recovered_ws)
        self.assertEqual(path.read_bytes(), before_graph)
        if hasattr(os, "fork"):
            from gubid.native_catalog import NativeCatalogJournal
            for scenario, writes in enumerate(((), ((graph_changed[0], 17), (graph_changed[1], PAGE_SIZE)))):
                temporary = f"discoverable-kill-temp-{scenario}"
                published = f"discoverable-kill-journal-{scenario}"
                child = os.fork()
                if child == 0:
                    try:
                        with RecoveredNativeCatalog(
                                runtime, str(path), 1, 123, directory_path=str(self.root),
                                database_name=path.name, journal_name="discoverable-graph-journal") as recovered:
                            scratch, indexes, replacement = self.buffer(), self.buffer(len(graph_changed) * 8), self.buffer()
                            self.write(indexes, b"".join(page.to_bytes(8, "little") for page in graph_changed))
                            with NativeCatalogJournal(runtime, str(self.root / temporary)) as journal:
                                _invoke(runtime, 11, 7, recovered.cache)
                                publish = runtime.libraries[10].gubid_lib_10_fn_9
                                publish.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                                publish.restype = ctypes.c_int64
                                result = ctypes.c_int64()
                                self.assertEqual(publish(recovered.database, journal.handle, scratch, 123, 7509,
                                                         indexes, value(str(self.root).encode()), value(path.name.encode()),
                                                         value(temporary.encode()), value(published.encode()),
                                                         ctypes.byref(result)), 0)
                                for page, length in writes:
                                    self.write(replacement, after_graph[page * PAGE_SIZE:(page + 1) * PAGE_SIZE])
                                    self.assertEqual(self.call(6, 19, recovered.database, page * PAGE_SIZE,
                                                               replacement, 0, length), (0, 0))
                                os.kill(os.getpid(), signal.SIGKILL)
                    except BaseException:
                        import traceback
                        traceback.print_exc()
                        os._exit(1)
                    os._exit(1)
                _, status = os.waitpid(child, 0)
                self.assertTrue(os.WIFSIGNALED(status))
                self.assertEqual(os.WTERMSIG(status), signal.SIGKILL)
                self.assertTrue((self.root / published).exists())
                for _ in range(2):
                    with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                                database_name=path.name, journal_name=published) as recovered:
                        recovered_ws = _invoke(runtime, 18, 1, recovered.cache, 28)
                        try:
                            self.assertEqual(bitmap_directory.validate_discovered_rooted_bitmap_catalog(
                                runtime, recovered_ws, **limits, **validation, max_write_set_bytes=size)["edges"], 0)
                        finally:
                            _invoke(runtime, 18, 2, recovered_ws)
                    self.assertEqual(path.read_bytes(), before_graph)
                    self.assertFalse((self.root / published).exists())
        after = path.read_bytes()
        changed = [page for page in range(1, 30)
                   if before[page * PAGE_SIZE:(page + 1) * PAGE_SIZE] != after[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]]
        self.assertIn(1, changed)
        self.assertGreater(len(changed), 1)
        partial = bytearray(before)
        for page in changed[::2]:
            partial[page * PAGE_SIZE:(page + 1) * PAGE_SIZE] = after[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
        path.write_bytes(partial)
        journal_path = self.root / "discoverable-interrupted-journal"
        image = journal_image(123, 30, 7504, [
            (page, before[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]) for page in changed])
        journal_path.write_bytes(image[:-1])
        with self.assertRaises(NativeCatalogError):
            with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                        database_name=path.name, journal_name=journal_path.name):
                self.fail("A truncated migration journal must not open")
        self.assertEqual(path.read_bytes(), bytes(partial))
        journal_path.write_bytes(image)
        with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                    database_name=path.name, journal_name=journal_path.name) as recovered:
            recovered_ws = _invoke(runtime, 18, 1, recovered.cache, 1)
            try:
                self.assertEqual(validate_rooted_bitmap_catalog(
                    runtime, recovered_ws, table_count=9, **limits, max_value_bytes=256,
                    max_records=50, max_total_bytes=5000)["record_count"], 1)
            finally:
                _invoke(runtime, 18, 2, recovered_ws)
        self.assertEqual(path.read_bytes(), before)

    def test_validate_rooted_catalog_adjacency_against_primary_edges(self):
        ranges = [(2, 28, 2)]
        path, _, file_id, cache = self.database(30, ranges, releases={2: tuple(range(3, 30))})
        blank = self.buffer()
        self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
        before = self.read_locked(file_id)
        self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
        _, ws = self.call(18, 1, cache, 28)
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        source, _, _ = self.work(ranges)
        descriptors = self.contents(source, 32)
        tables = tuple((index, index * 2 + 2, index * 2 + 3) for index in range(1, 10))
        limits = dict(max_directory_pages=1, max_ranges=1, max_file_pages=30, max_owned_pages=27)
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 28}
        self.assertEqual(bootstrap_rooted_bitmap_directory(runtime, ws, descriptors, tables, (3,), **edit_limits), 9)
        _, _, metadata = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": None, "language_version": 22, "library_id": None})
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, 1, metadata,
                                                     **edit_limits, max_value_bytes=256), 1)
        validation = limits | {"table_count": 9, "max_value_bytes": 256, "max_records": 50,
                               "max_total_bytes": 5000}
        directory = self.buffer()
        self.assertEqual(self.call(18, 4, ws, 1, directory)[0], 0)
        empty_edges = [ws, directory, 0, self.buffer(0), self.buffer(0),
                       self.buffer(), self.buffer(), self.buffer(), self.buffer(32),
                       self.buffer(88), self.buffer(56), self.buffer(0)]
        self.assertEqual(self.call(68, 52, *empty_edges), (0, 0))
        bounded_edges = [ws, directory, 0, *empty_edges[5:11]]
        self.assertEqual(self.call(68, 54, *bounded_edges), (0, 0))
        empty_clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, empty_clone, 0, size), (0, 0))
        empty_indexes = build_rooted_bitmap_adjacency_indexes(
            runtime, empty_clone, **validation, max_children=0, max_scanned_edges=0,
            max_write_set_bytes=size, max_staged_pages=28)
        self.assertEqual(empty_indexes, {"outgoing_root": 22, "incoming_root": 23, "edges": 0})
        self.assertEqual(validate_rooted_bitmap_catalog_adjacency(
            runtime, empty_clone, 22, 23, **validation, max_children=0, max_scanned_edges=0)["edges"], 0)
        indexed_before = self.contents(empty_clone, size)
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_edge(
                    runtime, empty_clone, 1, 0, 1, 1, 0, **validation,
                    max_write_set_bytes=size, max_staged_pages=28)
        self.assertFalse(any(call.args[1:3] == (68, 13) for call in native.call_args_list))
        self.assertEqual(self.contents(empty_clone, size), indexed_before)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_create_batch(
                runtime, empty_clone, [], **validation, max_operations=0,
                max_write_set_bytes=size, max_staged_pages=28)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, empty_clone, [], **validation, max_operations=0,
                    max_write_set_bytes=size, max_staged_pages=28)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_catalog_edits_gubid_draft(
                    runtime, empty_clone, [], **validation, max_edits=0, max_edit_bytes=0,
                    max_write_set_bytes=size, max_staged_pages=28)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                    runtime, empty_clone, [], **validation, max_edits=0, max_edit_bytes=0,
                    max_write_set_bytes=size, max_staged_pages=28)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                    runtime, empty_clone, [], **validation, max_operations=0,
                    max_write_set_bytes=size, max_staged_pages=28)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                    runtime, empty_clone, [], **validation, max_operations=0,
                    max_write_set_bytes=size, max_staged_pages=28)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_partial_edge_updates_gubid_draft(
                    runtime, empty_clone, [], **validation, max_operations=0,
                    max_write_set_bytes=size, max_staged_pages=28)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                    runtime, empty_clone, [], **validation, max_operations=0, max_update_bytes=0,
                    max_write_set_bytes=size, max_staged_pages=28)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, empty_clone, [], **validation, max_operations=0, max_update_bytes=0,
                    max_write_set_bytes=size, max_staged_pages=28)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                    runtime, empty_clone, [], **validation, max_operations=0,
                    max_write_set_bytes=size, max_staged_pages=28)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                    runtime, empty_clone, [], **validation, max_operations=0, max_intention_bytes=0,
                    max_constant_bytes=0, max_write_set_bytes=size, max_staged_pages=28)
        self.assertEqual(self.contents(empty_clone, size), indexed_before)
        self.assertEqual(self.call(6, 15, ws, 0, empty_clone, 0, size), (0, 0))
        empty_migration = bitmap_directory.stage_discoverable_rooted_bitmap_indexes(
            runtime, empty_clone, **validation, max_children=0, max_scanned_edges=0,
            max_write_set_bytes=size, max_staged_pages=28)
        self.assertEqual(empty_migration, {"outgoing_root": 22, "incoming_root": 23, "manifest_page": 24, "edges": 0})
        indexed_before = self.contents(empty_clone, size)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_edge(
                runtime, empty_clone, 1, 0, 1, 1, 0, **validation,
                max_write_set_bytes=size, max_staged_pages=28)
        self.assertEqual(self.contents(empty_clone, size), indexed_before)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_create_batch(
                runtime, empty_clone, [], **validation, max_operations=0,
                max_write_set_bytes=size, max_staged_pages=28)
        self.assertEqual(self.contents(empty_clone, size), indexed_before)
        batch = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "node", "as": "n", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 42, "intention": "value"},
            {"op": "edge", "source": 0, "target": "n", "kind": 1, "position": -2}]}
        stage_rooted_bitmap_graph_batch(
            runtime, ws, batch, **validation, max_write_set_bytes=size, max_staged_pages=28,
            max_operations=2, max_touched_rows=3, max_edits=3, max_edit_bytes=1000)
        with closing(bitmap_directory._iter_validated_rooted_graph_edges(
                runtime, ws, table_count=9, max_value_bytes=256, max_records=50,
                max_total_bytes=5000, max_scanned_edges=2)) as rows:
            edge, = rows
        graph_edges = [ws, directory, 1, self.buffer(72), self.buffer(40),
                       self.buffer(), self.buffer(), self.buffer(), self.buffer(32),
                       self.buffer(88), self.buffer(56), self.buffer(34)]
        self.assertEqual(self.call(68, 52, *graph_edges), (0, 1))
        bounded_edges = [ws, directory, 1, *graph_edges[5:11]]
        self.assertEqual(self.call(68, 54, *bounded_edges), (0, 1))
        before_graph = self.contents(ws, size)
        for index, replacement in ((2, 0), (3, directory), (4, self.buffer(0)), (11, self.buffer(0))):
            invalid = graph_edges.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 52, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before_graph)
        for index, replacement in ((2, 0), (3, directory), (8, bounded_edges[7])):
            invalid = bounded_edges.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 54, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before_graph)
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, ws, **validation),
                             validate_rooted_bitmap_catalog(runtime, ws, **validation))
        self.assertEqual(sum(call.args[1:3] == (68, 56) for call in native.call_args_list), 2)
        for source_id in (9999, edge["target_id"]):
            invalid_set = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, invalid_set, 0, size), (0, 0))
            table, key, invalid_edge = encode_catalog_row(
                "edges", {"id": -101, "source_id": source_id, "target_id": edge["target_id"],
                          "kind": 1, "position": 0})
            self.assertEqual(stage_rooted_bitmap_inline(runtime, invalid_set, table, key, invalid_edge,
                                                        **edit_limits, max_value_bytes=256), 1)
            invalid_before = self.contents(invalid_set, size)
            invalid_edges = [invalid_set, directory, 2, self.buffer(144), self.buffer(80),
                             *graph_edges[5:11], self.buffer(68)]
            self.assertNotEqual(self.call(68, 52, *invalid_edges)[0], 0)
            self.assertNotEqual(self.call(68, 54, invalid_set, directory, 2, *graph_edges[5:11])[0], 0)
            for validator in (validate_rooted_bitmap_catalog,
                              bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft):
                with self.assertRaises(ValueError):
                    validator(runtime, invalid_set, **validation)
                self.assertEqual(self.contents(invalid_set, size), invalid_before)
        def packed_edges(entries):
            output = bytearray()
            for edge_id, source, target, kind in entries:
                table, key, data = encode_catalog_row(
                    "edges", {"id": edge_id, "source_id": source, "target_id": target,
                              "kind": kind, "position": 0})
                output.extend(table.to_bytes(8, "little") + key.to_bytes(8, "little") + data)
            return bytes(output)

        for entries, succeeds in (
            ([], True),
            ([(0, 0, 1, 1)], True),
            ([(-1, 1, 2, 1), (0, 1, 2, 1), (1, 2, 3, 1), (2, 3, 1, 2)], True),
            ([(0, 1, 1, 1)], False),
            ([(-1, 1, 2, 1), (0, 2, 1, 1)], False),
            ([(1, 1, 2, 1), (2, 2, 3, 1), (3, 3, 1, 1)], False),
        ):
            data = packed_edges(entries)
            source, scratch, workspace = self.buffer(len(data)), self.buffer(56), self.buffer(len(entries) * 34)
            self.write(source, data)
            error, count = self.call(68, 24, source, scratch, workspace)
            self.assertEqual(error == 0, succeeds)
            if succeeds:
                self.assertEqual(count, len(entries))
            self.assertEqual(self.contents(source, len(data)), data)
        self.assertNotEqual(self.call(68, 24, source, source, workspace)[0], 0)
        self.assertNotEqual(self.call(68, 24, source, scratch, self.buffer(0))[0], 0)
        from graphlib import CycleError, TopologicalSorter
        rng = random.Random(16824)
        for _ in range(64):
            entries = []
            graph = TopologicalSorter()
            for index in range(rng.randrange(11)):
                source_id, target_id = rng.randrange(6), rng.randrange(1, 6)
                kind = rng.randrange(1, 3) if source_id else 1
                entries.append((index - 5, source_id, target_id, kind))
                if source_id and kind == 1:
                    graph.add(target_id, source_id)
            try:
                graph.prepare()
                acyclic = True
            except CycleError:
                acyclic = False
            data = packed_edges(entries)
            source, scratch, workspace = self.buffer(len(data)), self.buffer(56), self.buffer(len(entries) * 34)
            self.write(source, data)
            self.assertEqual(self.call(68, 24, source, scratch, workspace)[0] == 0, acyclic, entries)
            self.assertEqual(self.contents(source, len(data)), data)
        physical, node_root, node_leaf, record = self.buffer(72), self.buffer(), self.buffer(), self.buffer(56)
        edge_table, edge_key, edge_record = encode_catalog_row("edges", edge)
        self.write(physical, edge_table.to_bytes(8, "little") + edge_key.to_bytes(8, "little") + edge_record)
        endpoint_args = [ws, 6, physical, node_root, node_leaf, record]
        saved = self.contents(ws, size)
        input_before = self.contents(physical, 72)
        self.assertEqual(self.call(68, 20, *endpoint_args), (0, 1))
        self.assertEqual(self.contents(physical, 72), input_before)
        for edge_id in (-1, 0, 1):
            table, key, valid = encode_catalog_row(
                "edges", edge | {"id": edge_id, "source_id": edge["target_id"]})
            self.write(physical, table.to_bytes(8, "little") + key.to_bytes(8, "little") + valid)
            self.assertEqual(self.call(68, 20, *endpoint_args), (0, 1))
        empty_args = endpoint_args.copy()
        empty_args[2] = self.buffer(0)
        self.assertEqual(self.call(68, 20, *empty_args), (0, 0))
        for field in ("source_id", "target_id"):
            table, key, bad = encode_catalog_row("edges", edge | {field: 9999})
            self.write(physical, table.to_bytes(8, "little") + key.to_bytes(8, "little") + bad)
            self.assertNotEqual(self.call(68, 20, *endpoint_args)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        self.write(physical, edge_table.to_bytes(8, "little") + edge_key.to_bytes(8, "little") + edge_record)
        for index, replacement in ((2, self.buffer(71)), (3, node_leaf), (5, ws)):
            invalid = endpoint_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 20, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        reference_args = [ws, 6, 10, 1, *(self.buffer() for _ in range(4))]
        self.assertEqual(self.call(68, 21, *reference_args), (0, 1))
        kind_args = [ws, 6, 10, 1, 256, int(NodeKind.INTEGER_CONSTANT), *reference_args[4:], self.buffer()]
        self.assertEqual(self.call(68, 22, *kind_args), (0, 1))
        for index, replacement in ((4, 0), (5, int(NodeKind.TEXT_CONSTANT)), (10, kind_args[7])):
            invalid = kind_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 22, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        for index, replacement in ((3, 0), (4, reference_args[5]), (7, ws)):
            invalid = reference_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 21, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        empty_reference = reference_args.copy()
        empty_reference[2:4] = [12, 0]
        self.assertEqual(self.call(68, 21, *empty_reference), (0, 0))
        empty_kind = kind_args.copy()
        empty_kind[2:4] = [12, 0]
        self.assertEqual(self.call(68, 22, *empty_kind), (0, 0))
        dangling = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, dangling, 0, size), (0, 0))
        _, _, missing = encode_catalog_row("integer_constants", {"node_id": 9999, "value": 1})
        self.assertEqual(stage_rooted_bitmap_inline(runtime, dangling, 4, 9999, missing,
                                                   **edit_limits, max_value_bytes=256), 1)
        dangling_args = reference_args.copy()
        dangling_args[0], dangling_args[3] = dangling, 2
        invalid_before = self.contents(dangling, size)
        self.assertNotEqual(self.call(68, 21, *dangling_args)[0], 0)
        self.assertEqual(self.contents(dangling, size), invalid_before)
        long_node_set = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, long_node_set, 0, size), (0, 0))
        _, _, long_node = encode_catalog_row(
            "raw_nodes", {"id": edge["target_id"], "kind": int(NodeKind.INTEGER_CONSTANT),
                          "intention": "x" * 4029, "activated": 1})
        long_limits = validation | {"max_value_bytes": len(long_node), "max_total_bytes": 10000,
                                    "max_write_set_bytes": size, "max_staged_pages": 28,
                                    "max_edits": 1, "max_edit_bytes": len(long_node)}
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, long_node_set, [("put", 2, edge["target_id"], long_node)], **long_limits), [0])
        overflow_args = kind_args.copy()
        overflow_args[0], overflow_args[4] = long_node_set, len(long_node)
        overflow_before = self.contents(long_node_set, size)
        self.assertEqual(self.call(68, 22, *overflow_args), (0, 1))
        self.assertEqual(self.contents(long_node_set, size), overflow_before)
        clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        clone_before = self.contents(clone, size)
        build_limits = validation | {"max_children": 1, "max_scanned_edges": 1,
                                     "max_write_set_bytes": size, "max_staged_pages": 28}
        for overrides in ({"max_scanned_edges": 0}, {"max_children": 0},
                          {"max_staged_pages": self.call(18, 3, clone)[1]}):
            with self.assertRaises((ValueError, NativeCatalogError)):
                build_rooted_bitmap_adjacency_indexes(runtime, clone, **(build_limits | overrides))
            self.assertEqual(self.contents(clone, size), clone_before)
        with patch.object(bitmap_directory, "insert_rooted_bitmap_adjacency_key",
                          side_effect=RuntimeError("injected rebuild failure")):
            with self.assertRaisesRegex(RuntimeError, "injected rebuild"):
                build_rooted_bitmap_adjacency_indexes(runtime, clone, **build_limits)
        self.assertEqual(self.contents(clone, size), clone_before)
        migrate = bitmap_directory.stage_discoverable_rooted_bitmap_indexes
        invoke = bitmap_directory._invoke
        for fail_at in ((75, 1), (76, 12)):
            def fail_migration(call, library, operation, *args):
                if (library, operation) == fail_at:
                    raise RuntimeError("injected migration failure")
                return invoke(call, library, operation, *args)

            with patch.object(bitmap_directory, "_invoke", side_effect=fail_migration):
                with self.assertRaisesRegex(RuntimeError, "injected migration"):
                    migrate(runtime, clone, **build_limits)
            self.assertEqual(self.contents(clone, size), clone_before)
        with patch.object(bitmap_directory, "validate_discovered_rooted_bitmap_catalog",
                          side_effect=RuntimeError("injected final migration validation")):
            with self.assertRaisesRegex(RuntimeError, "injected final migration"):
                migrate(runtime, clone, **build_limits)
        self.assertEqual(self.contents(clone, size), clone_before)
        for overrides in ({"max_scanned_edges": 0}, {"max_staged_pages": self.call(18, 3, clone)[1]},
                          {"max_owned_pages": 20}):
            with self.assertRaises((ValueError, NativeCatalogError)):
                migrate(runtime, clone, **(build_limits | overrides))
            self.assertEqual(self.contents(clone, size), clone_before)
        migrated = migrate(runtime, clone, **build_limits)
        self.assertEqual(migrated, {"outgoing_root": 22, "incoming_root": 23, "manifest_page": 26, "edges": 1})
        migrated_state = self.contents(clone, size)
        projection, version3, version2, reference = (
            self.buffer(size), self.buffer(), self.buffer(), self.buffer())
        self.assertEqual(self.call(6, 15, clone, 0, projection, 0, size), (0, 0))
        self.assertEqual(self.call(18, 4, projection, 1, version3)[0], 0)
        count = self.call(76, 2, version3)[1]
        self.assertEqual(self.call(70, 1, reference, self.call(76, 8, version3)[1]), (0, 0))
        for index in range(count):
            self.assertEqual(self.call(70, 3, reference, self.call(76, 5, version3, index)[1],
                                       self.call(76, 6, version3, index)[1]), (0, 0))
        self.assertNotEqual(self.call(77, 14, projection, version3, version3)[0], 0)
        self.assertEqual(self.contents(projection, size), migrated_state)
        self.assertEqual(self.call(77, 14, projection, version3, version2), (0, count))
        self.assertEqual(self.contents(version2), self.contents(reference))
        self.assertEqual(self.call(18, 4, projection, 1, version3)[0], 0)
        self.assertEqual(self.contents(version3), self.contents(reference))
        self.assertEqual(self.contents(clone, size), migrated_state)
        discovery_scratch = [self.buffer() for _ in range(4)]
        empty = [self.buffer(0) for _ in range(4)]
        parity_scratch = [self.buffer(), self.buffer(), self.buffer(), self.buffer(32),
                          self.buffer(88), self.buffer(56)]
        parity_keys = [self.buffer(24) for _ in range(5)] + [self.buffer(32) for _ in range(5)]
        native = [clone, 1, 1, 0, *discovery_scratch, *empty, *parity_scratch, *parity_keys]
        self.assertEqual(self.call(77, 13, *native), (0, 1))
        native[3], native[8:12] = 1, [self.buffer(72), self.buffer(40), self.buffer(40), self.buffer(56)]
        self.assertEqual(self.call(77, 13, *native), (0, 1))
        for index, replacement in ((0, ws), (2, 0), (4, native[5]), (10, native[9])):
            invalid = native.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(77, 13, *invalid)[0], 0)
            self.assertEqual(self.contents(clone, size), migrated_state)
        discovered = bitmap_directory.validate_discovered_rooted_bitmap_catalog
        discovery_limits = validation | {"max_children": 1, "max_scanned_edges": 1,
                                         "max_write_set_bytes": size}
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as discover_calls:
            self.assertEqual(discovered(runtime, clone, **discovery_limits)["edges"], 1)
        self.assertEqual(sum(call.args[1:3] == (77, 13) for call in discover_calls.call_args_list), 2)
        read_discovered = bitmap_directory.discovered_rooted_bitmap_indexed_graph_edges_page
        read_limits = discovery_limits | {"max_results": 1, "max_scanned_index_keys": 1}
        outgoing, next_cursor = read_discovered(runtime, clone, edge["source_id"], **read_limits)
        self.assertEqual(outgoing, [{key: edge[key] for key in ("id", "target_id", "kind", "position")}])
        self.assertIsNone(next_cursor)
        incoming, next_cursor = read_discovered(runtime, clone, edge["target_id"], incoming=True, **read_limits)
        self.assertEqual(incoming, [{key: edge[key] for key in ("id", "source_id", "kind", "position")}])
        self.assertIsNone(next_cursor)
        self.assertEqual(read_discovered(runtime, clone, edge["source_id"], kind=edge["kind"] + 1,
                                         **read_limits), ([], None))
        for overrides in ({"max_scanned_index_keys": 0}, {"max_scanned_edges": 0}):
            with self.assertRaises(ValueError):
                read_discovered(runtime, clone, edge["source_id"], **(read_limits | overrides))
            self.assertEqual(self.contents(clone, size), migrated_state)
        with self.assertRaisesRegex(ValueError, "does not exist"):
            read_discovered(runtime, clone, 999, **read_limits)
        self.assertEqual(self.contents(clone, size), migrated_state)
        with self.assertRaises(NativeCatalogError):
            validate_rooted_bitmap_catalog(runtime, clone, **validation)
        with self.assertRaises(NativeCatalogError):
            migrate(runtime, clone, **build_limits)
        self.assertEqual(self.contents(clone, size), migrated_state)
        discovered_stage = bitmap_directory.stage_discoverable_rooted_bitmap_graph_batch
        graph_limits = build_limits | {"max_operations": 2, "max_touched_rows": 3,
                                       "max_edits": 3, "max_edit_bytes": 1000}
        update = {"format": "gubid-graph-batch", "version": 1,
                  "operations": [{"op": "update_edge", "id": edge["id"], "position": 5}]}
        with patch("gubid.native_catalog._require_posix_publication",
                   side_effect=ValueError("injected unsupported platform")):
            with self.assertRaisesRegex(ValueError, "unsupported platform"):
                bitmap_directory.apply_discoverable_rooted_bitmap_graph_batch(
                    runtime, clone, update, 1, 7501, directory_path=str(self.root), database_name="database",
                    temporary_name="temporary", journal_name="journal", **graph_limits)
        self.assertEqual(self.contents(clone, size), migrated_state)
        legacy_graph_limits = {key: value for key, value in graph_limits.items()
                               if key not in ("max_children", "max_scanned_edges")}
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_graph_batch(runtime, clone, update, **legacy_graph_limits)
        self.assertEqual(self.contents(clone, size), migrated_state)
        with patch.object(bitmap_directory, "insert_rooted_bitmap_adjacency_key",
                          side_effect=RuntimeError("injected discovered index failure")):
            with self.assertRaisesRegex(RuntimeError, "injected discovered"):
                discovered_stage(runtime, clone, update, **graph_limits)
        self.assertEqual(self.contents(clone, size), migrated_state)
        with patch.object(bitmap_directory, "validate_discovered_rooted_bitmap_catalog",
                          wraps=discovered) as checks:
            def fail_final(*args, **kwargs):
                if checks.call_count == 2:
                    raise RuntimeError("injected discovered final validation")
                return discovered(*args, **kwargs)

            checks.side_effect = fail_final
            with self.assertRaisesRegex(RuntimeError, "injected discovered final"):
                discovered_stage(runtime, clone, update, **graph_limits)
        self.assertEqual(self.contents(clone, size), migrated_state)
        with self.assertRaises(ValueError):
            discovered_stage(runtime, clone, update, **(graph_limits | {"max_scanned_edges": 0}))
        self.assertEqual(self.contents(clone, size), migrated_state)
        updated = discovered_stage(runtime, clone, update, **graph_limits)
        self.assertEqual((updated["outgoing_changes"], updated["incoming_changes"]), (2, 2))
        result = discovered(runtime, clone, **discovery_limits)
        self.assertEqual((result["metadata"]["manifest_page"], result["edges"]), (26, 1))
        remove = {"format": "gubid-graph-batch", "version": 1,
                  "operations": [{"op": "remove_edge", "id": edge["id"]}]}
        removed = discovered_stage(runtime, clone, remove, **graph_limits)
        self.assertEqual((removed["outgoing_changes"], removed["incoming_changes"]), (1, 1))
        self.assertEqual(discovered(runtime, clone, **discovery_limits)["edges"], 0)
        add = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "edge", "source": 0, "target": edge["target_id"], "kind": 1, "position": 4}]}
        added = discovered_stage(runtime, clone, add, **graph_limits)
        self.assertEqual((added["outgoing_changes"], added["incoming_changes"]), (1, 1))
        self.assertEqual(discovered(runtime, clone, **discovery_limits)["edges"], 1)
        second = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "edge", "source": 0, "target": edge["target_id"], "kind": 1, "position": 5}]}
        discovered_stage(runtime, clone, second, **(graph_limits | {"max_scanned_edges": 2}))
        page_limits = read_limits | {"max_scanned_edges": 2, "max_scanned_index_keys": 2}
        first_page, cursor = read_discovered(runtime, clone, 0, **page_limits)
        self.assertEqual([row["position"] for row in first_page], [4])
        self.assertIsNotNone(cursor)
        second_page, cursor = read_discovered(runtime, clone, 0, cursor=cursor, **page_limits)
        self.assertEqual([row["position"] for row in second_page], [5])
        self.assertIsNone(cursor)
        read_view = bitmap_directory.DiscoveredRootedIndexedGraphReadView
        view_limits = discovery_limits | {"max_scanned_edges": 2}
        before_view = self.contents(clone, size)
        with patch.object(bitmap_directory, "validate_discovered_rooted_bitmap_catalog",
                          wraps=discovered) as validations:
            with read_view(runtime, clone, **view_limits) as view:
                first_page, cursor = view.edges_page(0, max_results=1, max_scanned_index_keys=2)
                self.assertEqual([row["position"] for row in first_page], [4])
                second_page, cursor = view.edges_page(0, cursor=cursor, max_results=1, max_scanned_index_keys=2)
                self.assertEqual([row["position"] for row in second_page], [5])
                self.assertIsNone(cursor)
                incoming, _ = view.edges_page(edge["target_id"], incoming=True, max_results=2,
                                              max_scanned_index_keys=2)
                self.assertEqual([row["position"] for row in incoming], [4, 5])
            self.assertEqual(validations.call_count, 1)
        view.close()
        with self.assertRaisesRegex(ValueError, "closed"):
            view.edges_page(0, max_results=1, max_scanned_index_keys=2)
        self.assertEqual(self.contents(clone, size), before_view)
        allocated, released = [], []
        invoke = bitmap_directory._invoke

        def track_buffers(call, library, operation, *args):
            result = invoke(call, library, operation, *args)
            if (library, operation) == (6, 10):
                allocated.append(result)
            elif (library, operation) == (6, 17):
                released.append(args[0])
            return result

        with patch.object(bitmap_directory, "_invoke", side_effect=track_buffers), \
                patch.object(bitmap_directory.RootedIndexedGraphReadView, "__init__",
                             side_effect=RuntimeError("injected view failure")):
            with self.assertRaisesRegex(RuntimeError, "injected view failure"):
                read_view(runtime, clone, **view_limits)
        self.assertCountEqual(allocated, released)
        self.assertEqual(self.contents(clone, size), before_view)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        built = build_rooted_bitmap_adjacency_indexes(runtime, clone, **build_limits)
        self.assertEqual(built, {"outgoing_root": 22, "incoming_root": 23, "edges": 1})
        self.assertEqual(validate_rooted_bitmap_catalog_adjacency(
            runtime, clone, built["outgoing_root"], built["incoming_root"], **validation,
            max_children=1, max_scanned_edges=1)["edges"], 1)
        discovered = bitmap_directory.validate_discovered_rooted_bitmap_catalog
        discovery_limits = validation | {"max_children": 1, "max_scanned_edges": 1,
                                         "max_write_set_bytes": size}
        unindexed = discovered(runtime, clone, **(discovery_limits | {"other_pages": (22, 23, 24, 25)}))
        self.assertEqual((unindexed["metadata"]["version"], unindexed["edges"]), (2, None))
        converted, legacy = self.buffer(), self.buffer()
        self.assertEqual(self.call(18, 4, clone, 1, legacy)[0], 0)
        self.assertEqual(self.call(76, 12, legacy, converted), (0, 0))
        self.assertEqual(self.call(18, 5, clone, 1, converted)[0], 0)
        unindexed = discovered(runtime, clone, **(discovery_limits | {"other_pages": (22, 23, 24, 25)}))
        self.assertEqual((unindexed["metadata"]["version"], unindexed["edges"]), (3, None))
        sequence, descriptor = self.buffer(32), self.buffer(32)
        self.write(sequence, descriptors)
        verify, image, bitmap, target = (self.buffer() for _ in range(4))
        ids = self.vector([0])
        indexes, images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        self.assertEqual(self.call(75, 1, image, 22, 23), (0, 0))
        self.assertEqual(self.call(64, 1, clone, sequence, descriptor, ids, verify, 26,
                                   image, bitmap, target, indexes, images), (0, 26))
        self.assertEqual(self.call(76, 11, converted, 26), (0, 0))
        self.assertEqual(self.call(18, 5, clone, 1, converted)[0], 0)
        indexed = self.contents(clone, size)
        result = discovered(runtime, clone, **discovery_limits)
        self.assertEqual((result["metadata"]["manifest_page"], result["edges"],
                          result["catalog"]["record_count"]), (26, 1, 4))
        self.assertEqual(self.contents(clone, size), indexed)
        for overrides in ({"max_scanned_edges": 0}, {"max_scanned_edges": -1},
                          {"max_write_set_bytes": size - 1},
                          {"other_pages": (26,)}):
            with self.assertRaises((ValueError, NativeCatalogError)):
                discovered(runtime, clone, **(discovery_limits | overrides))
            self.assertEqual(self.contents(clone, size), indexed)
        invoke = bitmap_directory._invoke

        def fail_projection(call, library, operation, *args):
            if (library, operation) == (77, 14):
                raise RuntimeError("injected projection failure")
            return invoke(call, library, operation, *args)

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_projection):
            with self.assertRaisesRegex(RuntimeError, "injected projection"):
                discovered(runtime, clone, **discovery_limits)
        self.assertEqual(self.contents(clone, size), indexed)
        wrong_key = outgoing_key(edge["source_id"], edge["position"], edge["id"] + 1)
        wrong_leaf, _ = insert_leaf(empty_leaf(OUTGOING), wrong_key)
        for page_id, content in ((22, insert_root(empty_root(OUTGOING), wrong_key, 24)), (24, wrong_leaf)):
            self.write(image, content)
            self.assertEqual(self.call(18, 5, clone, page_id, image)[0], 0)
        mismatched_discovered = self.contents(clone, size)
        with self.assertRaises(NativeCatalogError):
            discovered(runtime, clone, **discovery_limits)
        self.assertEqual(self.contents(clone, size), mismatched_discovered)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        self.assertEqual(build_rooted_bitmap_adjacency_indexes(runtime, clone, **build_limits), built)
        built_state = self.contents(clone, size)
        invoke = bitmap_directory._invoke
        releases = []

        def fail_second_release(call, library, operation, *args):
            if (library, operation) == (64, 3):
                releases.append(1)
                if len(releases) == 2:
                    raise RuntimeError("injected retirement failure")
            return invoke(call, library, operation, *args)

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_second_release):
            with self.assertRaisesRegex(RuntimeError, "injected retirement"):
                drop_rooted_bitmap_adjacency_indexes(runtime, clone, 22, 23, **build_limits)
        self.assertEqual(self.contents(clone, size), built_state)
        self.assertEqual(drop_rooted_bitmap_adjacency_indexes(runtime, clone, 22, 23, **build_limits),
                         (22, 23, 24, 25))
        self.assertEqual(validate_rooted_bitmap_catalog(runtime, clone, **validation)["record_count"], 4)
        self.assertEqual(build_rooted_bitmap_adjacency_indexes(runtime, clone, **build_limits), built)
        out_key = outgoing_key(edge["source_id"], edge["position"], edge["id"])
        in_key = incoming_key(edge["target_id"], edge["source_id"], edge["position"], edge["id"])
        out_leaf, _ = insert_leaf(empty_leaf(OUTGOING), out_key)
        in_leaf, _ = insert_leaf(empty_leaf(INCOMING), in_key)
        out_root = insert_root(empty_root(OUTGOING), out_key, 24)
        in_root = insert_root(empty_root(INCOMING), in_key, 25)
        sequence = self.buffer(32)
        self.write(sequence, descriptors)
        descriptor = self.buffer(32)
        verify, image, bitmap, target = (self.buffer() for _ in range(4))
        ids = self.vector([0])
        indexes, images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        for page_id, content in ((22, out_root), (23, in_root), (24, out_leaf), (25, in_leaf)):
            self.write(image, content)
            self.assertEqual(self.call(64, 1, ws, sequence, descriptor, ids, verify, page_id,
                                       image, bitmap, target, indexes, images), (0, page_id))
        saved = self.contents(ws, size)
        with patch.object(bitmap_directory, "_iter_validated_rooted_graph_edges",
                          side_effect=AssertionError("parity should use physical edge records")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as invoke:
            result = validate_rooted_bitmap_catalog_adjacency(
                runtime, ws, 22, 23, **validation, max_children=1, max_scanned_edges=1)
        self.assertEqual(sum(call.args[1:3] == (77, 12) for call in invoke.call_args_list), 2)
        self.assertEqual(result["edges"], 1)
        self.assertEqual(result["catalog"]["record_count"], 4)
        empty = [self.buffer(0) for _ in range(4)]
        native_scratch = [self.buffer(), self.buffer(), self.buffer(), self.buffer(32),
                          self.buffer(88), self.buffer(56)]
        native_keys = [self.buffer(24) for _ in range(5)] + [self.buffer(32) for _ in range(5)]
        native = [ws, 8, 18, 20, 22, 23, 1, 1, 0, *empty, *native_scratch, *native_keys]
        self.assertEqual(self.call(77, 12, *native), (0, 1))
        native[8:13] = [1, self.buffer(72), self.buffer(40), self.buffer(40), self.buffer(56)]
        self.assertEqual(self.call(77, 12, *native), (0, 1))
        for index, replacement in ((7, 0), (11, native[10]), (12, self.buffer(55))):
            invalid = native.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(77, 12, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        for overrides in ({"max_scanned_edges": 0}, {"max_children": 0}, {"other_pages": (24,)}):
            with self.assertRaises((ValueError, NativeCatalogError)):
                validate_rooted_bitmap_catalog_adjacency(
                    runtime, ws, 22, 23, **(validation | {"max_children": 1, "max_scanned_edges": 1} | overrides))
            self.assertEqual(self.contents(ws, size), saved)
        wrong_key = outgoing_key(edge["source_id"], edge["position"], edge["id"] + 1)
        wrong_leaf, _ = insert_leaf(empty_leaf(OUTGOING), wrong_key)
        for page_id, content in ((22, insert_root(empty_root(OUTGOING), wrong_key, 24)), (24, wrong_leaf)):
            self.write(image, content)
            self.assertEqual(self.call(18, 5, ws, page_id, image)[0], 0)
        mismatched = self.contents(ws, size)
        with self.assertRaises(NativeCatalogError):
            validate_rooted_bitmap_catalog_adjacency(
                runtime, ws, 22, 23, **validation, max_children=1, max_scanned_edges=1)
        self.assertEqual(self.contents(ws, size), mismatched)
        for page_id, content in ((22, out_root), (24, out_leaf)):
            self.write(image, content)
            self.assertEqual(self.call(18, 5, ws, page_id, image)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        indexed_limits = validation | {"max_children": 1, "max_scanned_edges": 1,
                                       "max_write_set_bytes": size, "max_staged_pages": 28,
                                       "max_operations": 2, "max_touched_rows": 3,
                                       "max_edits": 3, "max_edit_bytes": 1000}
        update = {"format": "gubid-graph-batch", "version": 1,
                  "operations": [{"op": "update_edge", "id": edge["id"], "position": 5}]}
        with patch.object(bitmap_directory, "insert_rooted_bitmap_adjacency_key",
                          side_effect=RuntimeError("injected index failure")):
            with self.assertRaisesRegex(RuntimeError, "injected index"):
                stage_rooted_bitmap_indexed_graph_batch(runtime, ws, 22, 23, update, **indexed_limits)
        self.assertEqual(self.contents(ws, size), saved)
        validate = bitmap_directory.validate_rooted_bitmap_catalog_adjacency
        checks = []

        def fail_final_validation(*args, **kwargs):
            checks.append(1)
            if len(checks) == 2:
                raise RuntimeError("injected final validation failure")
            return validate(*args, **kwargs)

        with patch.object(bitmap_directory, "validate_rooted_bitmap_catalog_adjacency",
                          side_effect=fail_final_validation):
            with self.assertRaisesRegex(RuntimeError, "injected final validation"):
                stage_rooted_bitmap_indexed_graph_batch(runtime, ws, 22, 23, update, **indexed_limits)
        self.assertEqual(len(checks), 2)
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_indexed_graph_batch(
                runtime, ws, 22, 23, update, **(indexed_limits | {"max_scanned_edges": 0}))
        self.assertEqual(self.contents(ws, size), saved)
        updated = stage_rooted_bitmap_indexed_graph_batch(runtime, ws, 22, 23, update, **indexed_limits)
        self.assertEqual((updated["outgoing_changes"], updated["incoming_changes"]), (2, 2))
        self.assertEqual(validate_rooted_bitmap_catalog_adjacency(
            runtime, ws, 22, 23, **validation, max_children=1, max_scanned_edges=1)["edges"], 1)
        node_only = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "node", "as": "n", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 55, "intention": "other"}]}
        unchanged_indexes = stage_rooted_bitmap_indexed_graph_batch(
            runtime, ws, 22, 23, node_only, **indexed_limits)
        self.assertEqual((unchanged_indexes["outgoing_changes"], unchanged_indexes["incoming_changes"]), (0, 0))
        remove = {"format": "gubid-graph-batch", "version": 1,
                  "operations": [{"op": "remove_edge", "id": edge["id"]}]}
        removed = stage_rooted_bitmap_indexed_graph_batch(runtime, ws, 22, 23, remove, **indexed_limits)
        self.assertEqual((removed["outgoing_changes"], removed["incoming_changes"]), (1, 1))
        self.assertEqual(validate_rooted_bitmap_catalog_adjacency(
            runtime, ws, 22, 23, **validation, max_children=1, max_scanned_edges=1)["edges"], 0)
        add = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "edge", "source": 0, "target": edge["target_id"], "kind": 1, "position": 4}]}
        added = stage_rooted_bitmap_indexed_graph_batch(runtime, ws, 22, 23, add, **indexed_limits)
        self.assertEqual((added["outgoing_changes"], added["incoming_changes"]), (1, 1))
        self.assertEqual(validate_rooted_bitmap_catalog_adjacency(
            runtime, ws, 22, 23, **validation, max_children=1, max_scanned_edges=1)["edges"], 1)
        clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        many = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "node", "as": "a", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 11},
            {"op": "edge", "source": 0, "target": "a", "kind": 1, "position": -10},
            {"op": "node", "as": "b", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 22},
            {"op": "edge", "source": 0, "target": "b", "kind": 1, "position": 10}]}
        many_limits = indexed_limits | {"max_scanned_edges": 3, "max_operations": 4,
                                         "max_touched_rows": 6, "max_edits": 6}
        stage_rooted_bitmap_indexed_graph_batch(runtime, clone, 22, 23, many, **many_limits)
        clone_before = self.contents(clone, size)
        _, out_leaves = bitmap_directory._read_rooted_bitmap_adjacency_tree_pages(
            runtime, clone, 22, max_children=1, max_file_pages=30)
        _, in_leaves = bitmap_directory._read_rooted_bitmap_adjacency_tree_pages(
            runtime, clone, 23, max_children=1, max_file_pages=30)
        scan_limits = validation | {"other_pages": (22, *out_leaves, 23, *in_leaves), "max_scanned_edges": 3}
        page_limits = validation | {"max_children": 1, "max_scanned_edges": 3, "max_scanned_index_keys": 3}
        cursor = None
        gathered = []
        while True:
            actual, next_cursor = rooted_bitmap_indexed_graph_edges_page(
                runtime, clone, 22, 23, 0, max_results=1, cursor=cursor, **page_limits)
            self.assertEqual((actual, next_cursor), rooted_bitmap_graph_edges_page(
                runtime, clone, 0, max_results=1, cursor=cursor, **scan_limits))
            gathered.extend(actual)
            if next_cursor is None:
                break
            cursor = next_cursor
        self.assertEqual(len(gathered), 3)
        self.assertEqual(rooted_bitmap_indexed_graph_edges_page(
            runtime, clone, 22, 23, 0, kind=2, max_results=1, **page_limits), ([], None))
        self.assertEqual(rooted_bitmap_indexed_graph_edges_page(
            runtime, clone, 22, 23, edge["target_id"], incoming=True, max_results=1, **page_limits),
                         rooted_bitmap_graph_edges_page(
                             runtime, clone, edge["target_id"], incoming=True, max_results=1, **scan_limits))
        with self.assertRaisesRegex(ValueError, "index key limit"):
            rooted_bitmap_indexed_graph_edges_page(
                runtime, clone, 22, 23, 0, max_results=1, **(page_limits | {"max_scanned_index_keys": 1}))
        with self.assertRaises(ValueError):
            rooted_bitmap_indexed_graph_edges_page(
                runtime, clone, 22, 23, 999999, max_results=1, **page_limits)
        with self.assertRaises(ValueError):
            rooted_bitmap_indexed_graph_edges_page(
                runtime, clone, 22, 23, 0, max_results=1, cursor=(0,), **page_limits)
        with patch.object(bitmap_directory, "validate_rooted_bitmap_catalog_adjacency",
                          wraps=validate_rooted_bitmap_catalog_adjacency) as checked:
            with RootedIndexedGraphReadView(runtime, clone, 22, 23, **validation,
                                            max_children=1, max_scanned_edges=3) as view:
                cached, cursor = [], None
                while True:
                    rows, cursor = view.edges_page(0, max_results=1, cursor=cursor, max_scanned_index_keys=3)
                    cached.extend(rows)
                    if cursor is None:
                        break
                self.assertEqual(cached, gathered)
                self.assertEqual(view.edges_page(edge["target_id"], incoming=True, max_results=1,
                                                 max_scanned_index_keys=3),
                                 rooted_bitmap_graph_edges_page(
                                     runtime, clone, edge["target_id"], incoming=True, max_results=1,
                                     **scan_limits))
                with self.assertRaisesRegex(ValueError, "index key limit"):
                    view.edges_page(0, max_results=1, max_scanned_index_keys=1)
            self.assertEqual(checked.call_count, 1)
            with self.assertRaisesRegex(ValueError, "closed"):
                view.edges_page(0, max_results=1, max_scanned_index_keys=3)
            view.close()
        self.assertEqual(self.contents(clone, size), clone_before)
        self.assertEqual(self.read_locked(file_id), before)
        with closing(bitmap_directory._iter_validated_rooted_graph_edges(
                runtime, ws, table_count=9, max_value_bytes=256, max_records=50,
                max_total_bytes=5000, max_scanned_edges=1)) as rows:
            current, = rows
        final_update = {"format": "gubid-graph-batch", "version": 1,
                        "operations": [{"op": "update_edge", "id": current["id"], "position": 6}]}
        apply_limits = indexed_limits | {"directory_path": str(self.root), "database_name": path.name,
                                         "temporary_name": "indexed-graph-temp",
                                         "journal_name": "indexed-graph-journal"}
        before_apply = self.contents(ws, size)
        with self.assertRaises(ValueError):
            apply_rooted_bitmap_indexed_graph_batch(runtime, ws, 22, 23, final_update, 0, 0, **apply_limits)
        with self.assertRaises(ValueError):
            apply_rooted_bitmap_indexed_graph_batch(
                runtime, ws, 22, 23, final_update, 0, 7605, **(apply_limits | {"journal_name": path.name}))
        with patch("gubid.native_catalog._require_posix_publication", side_effect=ValueError("unsupported")):
            with self.assertRaisesRegex(ValueError, "unsupported"):
                apply_rooted_bitmap_indexed_graph_batch(runtime, ws, 22, 23, final_update, 0, 7605, **apply_limits)
        self.assertEqual(self.contents(ws, size), before_apply)
        from gubid.__main__ import main
        cli = ["rooted-indexed-edges", str(path), "0", "--outgoing-root", "22", "--incoming-root", "23",
               "--max-children", "1", "--max-scanned-edges", "1", "--max-scanned-index-keys", "1",
               "--max-results", "1", "--identity", "123", "--journal", "indexed-graph-journal",
               "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "30",
               "--max-owned-pages", "27", "--max-value-bytes", "256", "--max-records", "50",
               "--max-total-bytes", "5000", "--build-root", str(self.root / "build"), "--build-name", "cli"]
        with patch("gubid.__main__._build_rooted_runtime") as builder, \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main([*cli, "--cursor", "0"]), 2)
            invalid_root = list(cli)
            invalid_root[invalid_root.index("--incoming-root") + 1] = "22"
            self.assertEqual(main(invalid_root), 2)
            builder.assert_not_called()
        if os.name != "nt":
            journal = self.open_journal("indexed-graph-temp")
            commit_limits = validation | {"max_children": 1, "max_scanned_edges": 1, "max_staged_pages": 28,
                                          "directory_path": str(self.root), "database_name": path.name,
                                          "temporary_name": "indexed-graph-temp",
                                          "journal_name": "indexed-graph-journal"}
            before_commit = self.contents(ws, size)
            with self.assertRaises(ValueError):
                commit_rooted_bitmap_indexed_catalog(
                    runtime, ws, 22, 23, journal, 7605, **(commit_limits | {"max_scanned_edges": 0}))
            self.assertEqual(self.contents(ws, size), before_commit)
            self.assertFalse((self.root / "indexed-graph-journal").exists())
            applied = apply_rooted_bitmap_indexed_graph_batch(
                runtime, ws, 22, 23, final_update, journal, 7605, **apply_limits)
            self.assertGreater(applied["committed_pages"], 0)
            self.assertEqual((applied["outgoing_changes"], applied["incoming_changes"]), (2, 2))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        if os.name != "nt":
            reopened = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
            _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
            _, ws = self.call(18, 1, cache, 28)
            self.assertEqual(validate_rooted_bitmap_catalog_adjacency(
                runtime, ws, 22, 23, **validation, max_children=1, max_scanned_edges=1)["edges"], 1)
            with closing(bitmap_directory._iter_validated_rooted_graph_edges(
                    runtime, ws, table_count=9, max_value_bytes=256, max_records=50,
                    max_total_bytes=5000, max_scanned_edges=1)) as rows:
                reopened_edge, = rows
            self.assertEqual(reopened_edge["position"], 6)
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(cli), 0, errors.getvalue())
            result = json.loads(output.getvalue())
            self.assertEqual(result["format"], "gubid-rooted-indexed-edges")
            self.assertEqual(result["edges"][0]["position"], 6)
            self.assertIsNone(result["cursor"])
            incoming_cli = list(cli)
            incoming_cli[2] = str(edge["target_id"])
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main([*incoming_cli, "--direction", "incoming", "--kind", "1"]), 0,
                                 errors.getvalue())
            self.assertEqual(json.loads(output.getvalue())["edges"],
                             [{"id": result["edges"][0]["id"], "source_id": 0, "kind": 1, "position": 6}])
            edit_path = self.root / "indexed-cli-edit.json"
            edit_path.write_text(json.dumps({"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "update_edge", "id": edge["id"], "position": 7}]}), encoding="utf-8")
            edit_cli = ["rooted-indexed-graph-preview", str(path), str(edit_path),
                        "--outgoing-root", "22", "--incoming-root", "23", "--max-children", "1",
                        "--max-scanned-edges", "1", "--max-operations", "1", "--max-touched-rows", "2",
                        "--max-edits", "2", "--max-edit-bytes", "1000", "--max-write-set-bytes", str(size),
                        "--max-staged-pages", "28", "--capacity", "28", "--identity", "123",
                        "--journal", "indexed-graph-journal", "--max-directory-pages", "1", "--max-ranges", "1",
                        "--max-file-pages", "30", "--max-owned-pages", "27", "--max-value-bytes", "256",
                        "--max-records", "50", "--max-total-bytes", "5000",
                        "--build-root", str(self.root / "build"), "--build-name", "cli"]
            original_file = path.read_bytes()
            invalid_edit_cli = list(edit_cli)
            invalid_edit_cli[invalid_edit_cli.index("--incoming-root") + 1] = "22"
            with patch("gubid.__main__._build_rooted_runtime") as builder, \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main(invalid_edit_cli), 2)
                builder.assert_not_called()
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(edit_cli), 0, errors.getvalue())
            self.assertEqual(json.loads(output.getvalue())["format"], "gubid-rooted-indexed-graph-preview")
            self.assertEqual(path.read_bytes(), original_file)
            apply_cli = list(edit_cli)
            apply_cli[0] = "rooted-indexed-graph-apply"
            apply_cli.extend(["--temporary", "indexed-cli-temp", "--commit-journal", "indexed-cli-journal",
                              "--transaction", "7606"])
            edit_path.write_text(json.dumps({"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "update_edge", "id": 999999, "position": 7}]}), encoding="utf-8")
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main(apply_cli), 2)
            self.assertEqual(path.read_bytes(), original_file)
            self.assertFalse((self.root / "indexed-cli-temp").exists())
            edit_path.write_text(json.dumps({"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "update_edge", "id": edge["id"], "position": 7}]}), encoding="utf-8")
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(apply_cli), 0, errors.getvalue())
            self.assertEqual(json.loads(output.getvalue())["format"], "gubid-rooted-indexed-graph-batch-result")
            reread_cli = list(cli)
            reread_cli[reread_cli.index("--journal") + 1] = "indexed-cli-journal"
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(reread_cli), 0, errors.getvalue())
            self.assertEqual(json.loads(output.getvalue())["edges"][0]["position"], 7)

    def test_validate_rooted_catalog_records_and_semantics(self):
        ranges = [(2, 23, 2)]
        path, _, file_id, cache = self.database(25, ranges, releases={2: tuple(range(3, 25))})
        blank = self.buffer()
        self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
        before = self.read_locked(file_id)
        self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
        _, ws = self.call(18, 1, cache, 23)
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        source, _, _ = self.work(ranges)
        descriptors = self.contents(source, 32)
        tables = tuple((index, index * 2 + 2, index * 2 + 3) for index in range(1, 10))
        limits = dict(max_directory_pages=1, max_ranges=1, max_file_pages=25, max_owned_pages=19)
        edit_limits = limits | {"max_write_set_bytes": self.call(6, 11, ws)[1], "max_staged_pages": 23}
        self.assertEqual(bootstrap_rooted_bitmap_directory(
            runtime, ws, descriptors, tables, (3,), **edit_limits), 9)
        validation = limits | {"table_count": 9, "max_value_bytes": 100,
                               "max_records": 1, "max_total_bytes": 40}
        with self.assertRaises(ValueError):
            validate_rooted_bitmap_catalog(runtime, ws, **validation)
        with self.assertRaises(ValueError):
            bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, ws, **validation)
        empty_size = self.call(6, 11, ws)[1]
        empty = self.contents(ws, empty_size)
        metadata_args = [ws, 6, 4, *(self.buffer() for _ in range(5)),
                         self.buffer(32), self.buffer(72), self.buffer(40)]
        self.assertNotEqual(self.call(68, 23, *metadata_args)[0], 0)
        directory = self.buffer()
        self.assertEqual(self.call(18, 4, ws, 1, directory)[0], 0)
        combined = [ws, directory, 4, *metadata_args[3:], self.buffer(56), self.buffer(24)]
        self.assertNotEqual(self.call(68, 53, *combined)[0], 0)
        self.assertEqual(self.contents(ws, empty_size), empty)
        _, _, metadata = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": None, "language_version": 22, "library_id": None})
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, 1, metadata,
                                                     **edit_limits, max_value_bytes=100), 1)
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        self.assertEqual(self.call(68, 23, *metadata_args), (0, 0))
        self.assertEqual(self.call(68, 53, *combined), (0, 0))
        record_args = [ws, 4, 9, 1, 1, 40, *(self.buffer() for _ in range(3))]
        self.assertEqual(self.call(68, 26, *record_args), (0, 1))
        byte_count = self.buffer(8)
        bounded_record = [*record_args, 40, byte_count]
        self.assertEqual(self.call(68, 27, *bounded_record), (0, 1))
        self.assertEqual(self.contents(byte_count, 8), (40).to_bytes(8, "little"))
        for index, replacement in ((9, 39), (10, self.buffer(7)), (10, record_args[6])):
            invalid = bounded_record.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 27, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        totals = self.buffer(16)
        footprint_record = [*record_args, 40, totals, 96]
        self.assertEqual(self.call(68, 28, *footprint_record), (0, 1))
        self.assertEqual(self.contents(totals, 16), (40).to_bytes(8, "little") + (96).to_bytes(8, "little"))
        for index, replacement in ((11, 95), (10, self.buffer(8)), (10, record_args[6])):
            invalid = footprint_record.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 28, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        empty_record_args = record_args.copy()
        empty_record_args[1], empty_record_args[3], empty_record_args[4] = 6, 2, 0
        self.assertEqual(self.call(68, 26, *empty_record_args), (0, 0))
        for index, replacement in ((2, 8), (3, 10), (4, 0), (5, 39), (6, record_args[7])):
            invalid = record_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 26, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        invalid_args = metadata_args.copy()
        invalid_args[3] = metadata_args[4]
        self.assertNotEqual(self.call(68, 23, *invalid_args)[0], 0)
        export_set = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, export_set, 0, size), (0, 0))
        export_args = [export_set, 14, 4, 0, self.vector([]), *(self.buffer() for _ in range(3)),
                       self.buffer(32), self.buffer(56), self.buffer(24)]
        self.assertEqual(self.call(68, 25, *export_args), (0, 0))
        for node_id, external_id in ((11, 22), (12, None), (13, 11), (14, None)):
            _, _, exported = encode_catalog_row("public_functions", {"node_id": node_id, "external_id": external_id})
            self.assertEqual(stage_rooted_bitmap_inline(runtime, export_set, 6, node_id, exported,
                                                        **edit_limits, max_value_bytes=100), 1)
            _, _, exported_node = encode_catalog_row(
                "raw_nodes", {"id": node_id, "kind": int(NodeKind.BLOCK), "intention": "", "activated": 1})
            self.assertEqual(stage_rooted_bitmap_inline(runtime, export_set, 2, node_id, exported_node,
                                                        **edit_limits, max_value_bytes=100), 1)
        export_validation = validation | {"max_records": 9, "max_total_bytes": 264}
        combined[0] = export_set
        self.assertEqual(self.call(68, 53, *combined), (0, 2))
        for index, replacement in ((2, 3), (3, directory), (12, combined[11])):
            invalid = combined.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 53, *invalid)[0], 0)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, export_set, **export_validation),
            validate_rooted_bitmap_catalog(runtime, export_set, **export_validation))
        self.assertEqual(self.call(68, 25, *export_args), (0, 2))
        export_args[3], export_args[4] = 1, self.vector([0, 0])
        self.assertEqual(self.call(68, 25, *export_args), (0, 2))
        self.assertEqual(self.values(export_args[4]), [11, 22])
        exports_before = self.contents(export_set, size)
        for index, replacement in ((2, 3), (3, 2), (4, self.vector([0])), (5, export_args[6])):
            invalid = export_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 25, *invalid)[0], 0)
            self.assertEqual(self.contents(export_set, size), exports_before)
        _, _, exported = encode_catalog_row("public_functions", {"node_id": 11, "external_id": 22})
        self.assertEqual(stage_rooted_bitmap_overflow(
            runtime, export_set, 6, 11, exported, (22,), **(edit_limits | {"max_owned_pages": 20}),
            max_value_bytes=100), 0)
        self.assertEqual(self.call(68, 25, *export_args), (0, 2))
        _, _, duplicate = encode_catalog_row("public_functions", {"node_id": 13, "external_id": 22})
        self.assertEqual(stage_rooted_bitmap_inline(
            runtime, export_set, 6, 13, duplicate, **(edit_limits | {"max_owned_pages": 20}),
            max_value_bytes=100), 0)
        duplicate_before = self.contents(export_set, size)
        self.assertNotEqual(self.call(68, 25, *export_args)[0], 0)
        self.assertNotEqual(self.call(68, 53, *combined)[0], 0)
        self.assertEqual(self.contents(export_set, size), duplicate_before)
        for validator in (validate_rooted_bitmap_catalog, bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft):
            with self.assertRaises(ValueError):
                validator(runtime, export_set, **(export_validation | {"max_owned_pages": 20}))
            self.assertEqual(self.contents(export_set, size), duplicate_before)
        with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                   wraps=validate_rooted_bitmap_directory) as validate, \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(validate_rooted_bitmap_catalog(runtime, ws, **validation),
                             {"table_count": 9, "record_count": 1, "record_bytes": 40, "profile": "draft"})
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, ws, **validation),
                             {"table_count": 9, "record_count": 1, "record_bytes": 40, "profile": "draft"})
        self.assertEqual(validate.call_count, 1)
        self.assertEqual(sum(call.args[1:3] == (68, 56) for call in native.call_args_list), 1)
        self.assertEqual(sum(call.args[1:3] == (68, 57) for call in native.call_args_list), 1)
        with patch("gubid.migration.BITMAP_CAPACITY", 0):
            self.assertEqual(validate_rooted_bitmap_catalog(runtime, ws, **validation),
                             {"table_count": 9, "record_count": 1, "record_bytes": 40, "profile": "draft"})
            multi_export = self.root / "multi-bitmap-limit-export.sqlite"
            export_rooted_bitmap_catalog_sqlite(runtime, ws, multi_export, **validation)
            with CatalogSnapshot(multi_export, multi_bitmap=True) as snapshot:
                self.assertEqual(len(list(snapshot.records())), 1)
            graph_limits = limits | {"table_count": 9, "max_write_set_bytes": size, "max_staged_pages": 23,
                                     "max_value_bytes": 100, "max_records": 1, "max_total_bytes": 40,
                                     "max_operations": 0, "max_touched_rows": 0, "max_edits": 0,
                                     "max_edit_bytes": 0}
            stage_rooted_bitmap_graph_batch(
                runtime, ws, {"format": "gubid-graph-batch", "version": 1, "operations": []}, **graph_limits)
        for overrides in ({"table_count": 10}, {"max_records": 0}, {"max_total_bytes": 39},
                          {"max_value_bytes": 39}, {"profile": "executable"}, {"profile": "invalid"}):
            with self.assertRaises(ValueError):
                validate_rooted_bitmap_catalog(runtime, ws, **(validation | overrides))
            if "profile" not in overrides:
                with self.assertRaises(ValueError):
                    bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, ws, **(validation | overrides))
        clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        _, _, dangling = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": 123, "language_version": 22, "library_id": None})
        self.assertEqual(stage_rooted_bitmap_inline(runtime, clone, 1, 1, dangling,
                                                     **edit_limits, max_value_bytes=100), 0)
        metadata_args[0] = clone
        dangling_before = self.contents(clone, size)
        self.assertNotEqual(self.call(68, 23, *metadata_args)[0], 0)
        self.assertEqual(self.contents(clone, size), dangling_before)
        with self.assertRaises(ValueError):
            validate_rooted_bitmap_catalog(runtime, clone, **validation)
        with self.assertRaises(ValueError):
            bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, clone, **validation)
        self.assertEqual(stage_rooted_bitmap_inline(runtime, clone, 1, 1, b"x" * 40,
                                                     **edit_limits, max_value_bytes=100), 0)
        record_args[0] = clone
        malformed_before = self.contents(clone, size)
        self.assertNotEqual(self.call(68, 26, *record_args)[0], 0)
        self.assertEqual(self.contents(clone, size), malformed_before)
        with self.assertRaises(ValueError):
            validate_rooted_bitmap_catalog(runtime, clone, **validation)
        with self.assertRaises(ValueError):
            bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, clone, **validation)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        node_id = 1000001
        _, _, node = encode_catalog_row(
            "raw_nodes", {"id": node_id, "kind": int(NodeKind.BLOCK), "intention": "", "activated": 1})
        _, _, entry = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": node_id, "language_version": 22, "library_id": None})
        batch_limits = limits | {"table_count": 9, "max_write_set_bytes": size, "max_staged_pages": 23,
                                 "max_value_bytes": 100, "max_records": 2, "max_total_bytes": 100,
                                 "max_edits": 2, "max_edit_bytes": 100}
        edits = [("put", 1, 1, entry), ("put", 2, node_id, node)]
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_catalog_edits(runtime, clone, [], **(batch_limits | {"profile": None}))
        self.assertEqual(self.contents(clone, size), saved)
        remove_node = node_id + 1
        removal_start = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, removal_start, 0, size), (0, 0))
        removal_limits = validation | {"max_write_set_bytes": size, "max_staged_pages": 23,
                                       "max_records": 5, "max_total_bytes": 250}
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, removal_start, [{"op": "integer", "id": remove_node, "value": -1, "intention": ""},
                                         {"op": "edge", "id": -1, "source": 0, "target": remove_node,
                                          "kind": 1, "position": 0}],
                **removal_limits, max_operations=2), {"nodes": 1, "edges": 1})
        removal_before = self.contents(removal_start, size)
        largest = [{"op": "constant", "id": remove_node, "value": "v" * (4008 - 16),
                    "intention": "i" * (4008 - 32)}]
        largest_normal, largest_direct = self.buffer(size), self.buffer(size)
        for target in (largest_normal, largest_direct):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        large_limits = removal_limits | {"max_value_bytes": 4008, "max_total_bytes": 9000}
        bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, largest_normal, largest, **large_limits, max_operations=1)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, largest_direct, largest, [], [], **large_limits, max_operations=1,
                max_intention_bytes=0, max_constant_bytes=0),
                {"created_nodes": 1, "created_edges": 0, "updates": 0,
                 "removed_nodes": 0, "removed_edges": 0, "removed_bindings": 0})
        large_scan = dict(max_value_bytes=4008, max_records=5, max_total_bytes=9000)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, largest_normal, range(1, 10), **large_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, largest_direct, range(1, 10), **large_scan)) as b:
            self.assertEqual(list(a), list(b))
        largest_before = self.contents(largest_direct, size)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, largest_direct, [largest[0] | {"intention": "i" * (4008 - 31)}], [], [],
                **large_limits, max_operations=1, max_intention_bytes=0, max_constant_bytes=0)
        self.assertEqual(self.contents(largest_direct, size), largest_before)
        creations = [{"op": "integer", "id": remove_node, "value": -1, "intention": ""},
                     {"op": "edge", "id": -1, "source": 0, "target": remove_node, "kind": 1, "position": 0}]
        updates = [{"op": "constant", "node": remove_node, "value": 7},
                   {"op": "update_edge", "id": -1, "position": 1}, {"op": "library_id", "value": 9}]
        removals = [{"op": "remove_edge", "id": -1}, {"op": "remove_node", "node": remove_node}]
        phased_normal, phased_direct, phased_auto, phased_both, phased_update_only = (
            self.buffer(size) for _ in range(5))
        for target in (phased_normal, phased_direct, phased_auto, phased_both, phased_update_only):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, phased_normal, creations, **removal_limits, max_operations=2)
        create_auto = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, create_auto, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, create_auto, list(reversed(creations)), **removal_limits, max_operations=2,
                auto_compact_creations=True, max_compactions=3), {"nodes": 1, "edges": 1})
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 10),
                **dict(max_value_bytes=100, max_records=5, max_total_bytes=250))) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, create_auto, range(1, 10),
                **dict(max_value_bytes=100, max_records=5, max_total_bytes=250))) as b:
            self.assertEqual(list(a), list(b))
        stage_rooted_bitmap_graph_batch(
            runtime, phased_normal, {"format": "gubid-graph-batch", "version": 1,
                                     "operations": updates + removals},
            **removal_limits, max_operations=5, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, phased_direct, list(reversed(creations)), updates, removals, **removal_limits, max_operations=7,
                max_intention_bytes=0, max_constant_bytes=24),
                {"created_nodes": 1, "created_edges": 1, "updates": 3,
                 "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
        self.assertEqual(sum(call.args[1:3] == (68, 83) for call in native.call_args_list), 1)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, phased_auto, list(reversed(creations)), updates, removals, **removal_limits,
                max_operations=7, max_intention_bytes=0, max_constant_bytes=24,
                auto_compact_creations=True, max_compactions=3),
                {"created_nodes": 1, "created_edges": 1, "updates": 3,
                 "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, phased_both, list(reversed(creations)), updates, removals, **removal_limits,
                max_operations=7, max_intention_bytes=0, max_constant_bytes=24,
                auto_compact_creations=True, max_compactions=3,
                auto_compact_updates=True, max_update_compactions=3),
                {"created_nodes": 1, "created_edges": 1, "updates": 3,
                 "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, phased_update_only, list(reversed(creations)), updates, removals, **removal_limits,
                max_operations=7, max_intention_bytes=0, max_constant_bytes=24,
                auto_compact_updates=True, max_update_compactions=3),
                {"created_nodes": 1, "created_edges": 1, "updates": 3,
                 "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
        scan = dict(max_value_bytes=100, max_records=5, max_total_bytes=250)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_direct, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_auto, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_both, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_update_only, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        phased_before = self.contents(phased_direct, size)
        for create, change, delete, limit in (
                (creations, updates, removals, 6),
                (creations, [{"op": "entry", "node": 999}], [], 3),
                (creations, [{"op": "library_id", "value": 1}],
                 [{"op": "remove_node", "node": 999}], 4)):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, phased_direct, create, change, delete, **removal_limits, max_operations=limit,
                        max_intention_bytes=0, max_constant_bytes=24)
            self.assertEqual(self.contents(phased_direct, size), phased_before)
        phased_cases = [
            (creations, updates, removals),
            (creations, [{"op": "entry", "node": remove_node}], []),
            (creations, [{"op": "entry", "node": 999}], []),
            (creations, [{"op": "library_id", "value": 2}], [{"op": "remove_node", "node": remove_node}]),
            (creations, [{"op": "update_edge", "id": 999, "position": 0}], []),
            ([creations[0], creations[0]], [], []),
        ]
        initial_before = self.contents(ws, size)
        for trial, (create, change, delete) in enumerate(phased_cases):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            try:
                bitmap_directory.stage_rooted_bitmap_create_batch(
                    runtime, normal, create, **removal_limits, max_operations=7)
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": change},
                    **removal_limits, max_operations=7, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": delete},
                    **removal_limits, max_operations=7, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, direct, create, change, delete, **removal_limits, max_operations=7,
                        max_intention_bytes=10, max_constant_bytes=100)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, creations=create, updates=change, removals=delete):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    self.assertEqual(self.contents(direct, size), initial_before)
                self.assertEqual(self.contents(ws, size), initial_before)
        metadata_updates = [{"op": "entry", "node": 999}, {"op": "library_id", "value": 2**63 - 1},
                            {"op": "entry", "node": remove_node}, {"op": "library_id", "value": 1}]
        metadata_normal, metadata_direct = self.buffer(size), self.buffer(size)
        for target in (metadata_normal, metadata_direct):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, metadata_normal, {"format": "gubid-graph-batch", "version": 1, "operations": metadata_updates},
            **removal_limits, max_operations=4, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                runtime, metadata_direct, metadata_updates, **removal_limits, max_operations=4), {"updates": 4})
        self.assertEqual(sum(call.args[1:3] == (68, 72) for call in native.call_args_list), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, metadata_direct, 1, 1, **limits, max_value_bytes=100),
                         get_rooted_bitmap_value(runtime, metadata_normal, 1, 1, **limits, max_value_bytes=100))
        metadata_before = self.contents(metadata_direct, size)
        for batch, maximum in (([{"op": "entry", "node": 999}], 1),
                               ([{"op": "entry", "node": True}], 1),
                               ([{"op": "library_id", "value": 0}], 1),
                               ([{"op": "library_id", "value": 2**63}], 1),
                               (metadata_updates, 3)):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                        runtime, metadata_direct, batch, **removal_limits, max_operations=maximum)
            self.assertEqual(self.contents(metadata_direct, size), metadata_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                runtime, metadata_direct, [], **removal_limits, max_operations=0), {"updates": 0})
        self.assertEqual(self.contents(metadata_direct, size), metadata_before)
        for language_version in (None, -(2**63)):
            variant, normal, direct = self.buffer(size), self.buffer(size), self.buffer(size)
            self.assertEqual(self.call(6, 15, removal_start, 0, variant, 0, size), (0, 0))
            _, _, alternate_metadata = encode_catalog_row(
                "metadata", {"singleton": 1, "entry_function_id": None,
                             "language_version": language_version, "library_id": None})
            bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                runtime, variant, [("put", 1, 1, alternate_metadata)], **removal_limits,
                max_edits=1, max_edit_bytes=40)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, variant, 0, target, 0, size), (0, 0))
            operations = [{"op": "library_id", "value": 7}, {"op": "entry", "node": remove_node}]
            stage_rooted_bitmap_graph_batch(
                runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": operations},
                **removal_limits, max_operations=2, max_touched_rows=1, max_edits=1, max_edit_bytes=40)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                    runtime, direct, operations, **removal_limits, max_operations=2)
            self.assertEqual(get_rooted_bitmap_value(runtime, direct, 1, 1, **limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, normal, 1, 1, **limits, max_value_bytes=100))
        metadata_overflow = self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, metadata_overflow, 0, size), (0, 0))
        existing_metadata = get_rooted_bitmap_value(runtime, removal_start, 1, 1, **limits, max_value_bytes=100)
        self.assertEqual(stage_rooted_bitmap_overflow(
            runtime, metadata_overflow, 1, 1, existing_metadata, (22,),
            **(edit_limits | {"max_owned_pages": 20}), max_value_bytes=100), 0)
        overflow_metadata_before = self.contents(metadata_overflow, size)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                runtime, metadata_overflow, [{"op": "library_id", "value": 1}],
                **(removal_limits | {"max_owned_pages": 20}), max_operations=1)
        self.assertEqual(self.contents(metadata_overflow, size), overflow_metadata_before)
        metadata_rng = random.Random(689073)
        metadata_batches = [[], metadata_updates[-2:], [{"op": "entry", "node": 999}]]
        for _ in range(12):
            batch = []
            for _ in range(metadata_rng.randrange(1, 4)):
                if metadata_rng.randrange(2):
                    batch.append({"op": "entry", "node": metadata_rng.choice((None, remove_node, 999))})
                else:
                    batch.append({"op": "library_id", "value": metadata_rng.choice((0, 1, 2**63 - 1))})
            metadata_batches.append(batch)
        accepted = rejected = 0
        for trial, batch in enumerate(metadata_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **removal_limits, max_operations=3, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                        runtime, direct, batch, **removal_limits, max_operations=3)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, metadata_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=5, max_total_bytes=250)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), removal_before)
                    self.assertEqual(self.contents(direct, size), removal_before)
                self.assertEqual(self.contents(removal_start, size), removal_before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        phase_updates = [{"op": "library_id", "value": 7},
                         {"op": "update_edge", "id": -1, "position": -(2**63)},
                         {"op": "constant", "node": remove_node, "value": 42}]
        phase_removals = [{"op": "remove_edge", "id": -1}, {"op": "remove_node", "node": remove_node}]
        phase_normal, phase_direct, phase_auto = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (phase_normal, phase_direct, phase_auto):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, phase_normal, {"format": "gubid-graph-batch", "version": 1,
                                    "operations": phase_updates + phase_removals},
            **removal_limits, max_operations=5, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                runtime, phase_direct, phase_updates, phase_removals, **removal_limits, max_operations=5,
                max_intention_bytes=0, max_constant_bytes=24),
                {"updates": 3, "nodes": 1, "edges": 1, "bindings": 0})
        self.assertEqual(sum(call.args[1:3] == (68, 81) for call in native.call_args_list), 1)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                runtime, phase_auto, phase_updates, phase_removals, **removal_limits, max_operations=5,
                max_intention_bytes=0, max_constant_bytes=24, auto_compact_updates=True, max_compactions=3),
                {"updates": 3, "nodes": 1, "edges": 1, "bindings": 0})
        scan = dict(max_value_bytes=100, max_records=5, max_total_bytes=250)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phase_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phase_direct, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phase_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phase_auto, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        phase_before = self.contents(phase_direct, size)
        for updates, removals, limit in (
                (phase_updates, phase_removals, 4),
                ([{"op": "library_id", "value": 9}], [{"op": "remove_node", "node": 999}], 2),
                ([{"op": "entry", "node": 999}], [], 1)):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                        runtime, phase_direct, updates, removals, **removal_limits, max_operations=limit,
                        max_intention_bytes=0, max_constant_bytes=24)
            self.assertEqual(self.contents(phase_direct, size), phase_before)
        phase_cases = [
            ([], []),
            ([{"op": "library_id", "value": 4}], []),
            ([], [{"op": "remove_edge", "id": -1}]),
            ([{"op": "activation", "node": remove_node, "value": 0}], phase_removals),
            ([{"op": "library_id", "value": 5}], [{"op": "remove_node", "node": remove_node}]),
            ([{"op": "update_edge", "id": -1, "position": 3}], [{"op": "remove_edge", "id": 999}]),
            ([], [{"op": "remove_edge", "id": -1}, {"op": "remove_edge", "id": -1}]),
        ]
        for trial, (updates, removals) in enumerate(phase_cases):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1,
                                      "operations": updates + removals},
                    **removal_limits, max_operations=5, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                        runtime, direct, updates, removals, **removal_limits, max_operations=5,
                        max_intention_bytes=0, max_constant_bytes=24)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, updates=updates, removals=removals):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    self.assertEqual(self.contents(normal, size), removal_before)
                    self.assertEqual(self.contents(direct, size), removal_before)
                self.assertEqual(self.contents(removal_start, size), removal_before)
        referenced = self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, referenced, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                runtime, referenced, [{"op": "entry", "node": remove_node}], **removal_limits, max_operations=1)
        referenced_before = self.contents(referenced, size)
        reference_normal, reference_direct = self.buffer(size), self.buffer(size)
        for target in (reference_normal, reference_direct):
            self.assertEqual(self.call(6, 15, referenced, 0, target, 0, size), (0, 0))
        clear_entry = [{"op": "entry", "node": None}]
        stage_rooted_bitmap_graph_batch(
            runtime, reference_normal, {"format": "gubid-graph-batch", "version": 1,
                                       "operations": clear_entry + phase_removals},
            **removal_limits, max_operations=3, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                runtime, reference_direct, clear_entry, phase_removals, **removal_limits, max_operations=3,
                max_intention_bytes=0, max_constant_bytes=0),
                {"updates": 1, "nodes": 1, "edges": 1, "bindings": 0})
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, reference_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, reference_direct, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                    runtime, referenced, [], phase_removals, **removal_limits, max_operations=2,
                    max_intention_bytes=0, max_constant_bytes=0)
        self.assertEqual(self.contents(referenced, size), referenced_before)
        constant_updates = [{"op": "constant", "node": remove_node, "value": -(2**63)},
                            {"op": "constant", "node": remove_node, "value": 2**63 - 1}]
        constant_normal, constant_direct = self.buffer(size), self.buffer(size)
        for target in (constant_normal, constant_direct):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, constant_normal, {"format": "gubid-graph-batch", "version": 1, "operations": constant_updates},
            **removal_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_get_validated_rooted_bitmap_value",
                          side_effect=AssertionError("Python must not resolve integer node kinds")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                runtime, constant_direct, constant_updates, **removal_limits, max_operations=2, max_update_bytes=48),
                {"updates": 2})
        self.assertEqual(sum(call.args[1:3] == (68, 76) for call in native.call_args_list), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, constant_direct, 4, remove_node, **limits, max_value_bytes=100),
                         get_rooted_bitmap_value(runtime, constant_normal, 4, remove_node, **limits, max_value_bytes=100))
        constant_before = self.contents(constant_direct, size)
        for updates, maximum in (([{"op": "constant", "node": 999, "value": 1}], 24),
                                 ([{"op": "constant", "node": remove_node, "value": True}], 24),
                                 ([{"op": "constant", "node": remove_node, "value": 2**63}], 24),
                                 (constant_updates, 47),
                                 ([constant_updates[0], {"op": "constant", "node": 999, "value": 1}], 48)):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                        runtime, constant_direct, updates, **removal_limits, max_operations=2, max_update_bytes=maximum)
            self.assertEqual(self.contents(constant_direct, size), constant_before)
        text_seed = self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, text_seed, 0, size), (0, 0))
        text_limits = removal_limits | {"max_records": 8, "max_total_bytes": 400}
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, text_seed, [{"op": "constant", "id": remove_node + 1, "value": "", "intention": ""},
                                     {"op": "node", "id": remove_node + 2, "kind": int(NodeKind.BLOCK),
                                      "intention": ""}], **text_limits, max_operations=2)
        text_normal, text_direct, text_auto = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (text_normal, text_direct, text_auto):
            self.assertEqual(self.call(6, 15, text_seed, 0, target, 0, size), (0, 0))
        text_updates = [{"op": "constant", "node": remove_node + 1, "value": "\u00e9"},
                        {"op": "constant", "node": remove_node + 1, "value": ""}]
        stage_rooted_bitmap_graph_batch(
            runtime, text_normal, {"format": "gubid-graph-batch", "version": 1, "operations": text_updates},
            **text_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_get_validated_rooted_bitmap_value",
                          side_effect=AssertionError("Python must not resolve string node kinds")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                runtime, text_direct, text_updates, **text_limits, max_operations=2, max_update_bytes=34),
                {"updates": 2})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, text_auto, text_updates, **text_limits, max_operations=2, max_intention_bytes=0,
                max_constant_bytes=34, auto_compact_updates=True, max_compactions=2), {"updates": 2})
        self.assertEqual(sum(call.args[1:3] == (68, 76) for call in native.call_args_list), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, text_direct, 5, remove_node + 1, **limits, max_value_bytes=100),
                         get_rooted_bitmap_value(runtime, text_normal, 5, remove_node + 1, **limits, max_value_bytes=100))
        self.assertEqual(get_rooted_bitmap_value(runtime, text_auto, 5, remove_node + 1, **limits, max_value_bytes=100),
                         get_rooted_bitmap_value(runtime, text_normal, 5, remove_node + 1, **limits, max_value_bytes=100))
        text_before = self.contents(text_direct, size)
        for bad in ({"op": "constant", "node": remove_node + 1, "value": b"x"},
                    {"op": "constant", "node": remove_node + 2, "value": 1}):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, text_direct, [bad], **text_limits, max_operations=1, max_update_bytes=100)
            self.assertEqual(self.contents(text_direct, size), text_before)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                runtime, text_direct, [{"op": "constant", "node": remove_node + 1, "value": "\u00e9\u00e9\u00e9"}],
                **text_limits, max_operations=1, max_update_bytes=19)
        self.assertEqual(self.contents(text_direct, size), text_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                runtime, text_direct, [], **text_limits, max_operations=0, max_update_bytes=0), {"updates": 0})
        self.assertEqual(self.contents(text_direct, size), text_before)
        wide_text_limits = text_limits | {"max_value_bytes": 4008, "max_total_bytes": 8000}
        growing_text = [{"op": "constant", "node": remove_node + 1, "value": "a" * 2000},
                        {"op": "constant", "node": remove_node + 1, "value": "b" * 3500}]
        text_normal, text_direct = self.buffer(size), self.buffer(size)
        for target in (text_normal, text_direct):
            self.assertEqual(self.call(6, 15, text_seed, 0, target, 0, size), (0, 0))
        growing_before = self.contents(text_direct, size)
        stage_rooted_bitmap_graph_batch(
            runtime, text_normal, {"format": "gubid-graph-batch", "version": 1, "operations": growing_text},
            **wide_text_limits, max_operations=2, max_touched_rows=1, max_edits=1, max_edit_bytes=4008)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            for updates, byte_limit, flag in ((growing_text, 5532, False),
                                              (growing_text, 5531, True),
                                              ([growing_text[0], {"op": "constant", "node": 999, "value": "x"}],
                                               5532, True),
                                              (growing_text, 5532, 1)):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                        runtime, text_direct, updates, **wide_text_limits, max_operations=2,
                        max_update_bytes=byte_limit, reclaim_replaced_inline=flag)
                self.assertEqual(self.contents(text_direct, size), growing_before)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                runtime, text_direct, growing_text, **wide_text_limits, max_operations=2,
                max_update_bytes=5532, reclaim_replaced_inline=True), {"updates": 2})
        self.assertEqual(get_rooted_bitmap_value(runtime, text_direct, 5, remove_node + 1, **limits,
                                                 max_value_bytes=4008),
                         get_rooted_bitmap_value(runtime, text_normal, 5, remove_node + 1, **limits,
                                                 max_value_bytes=4008))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                runtime, constant_direct, constant_updates, **removal_limits, max_operations=2,
                max_update_bytes=48, reclaim_replaced_inline=True), {"updates": 2})
        property_growth = [
            {"op": "intention", "node": remove_node + 1, "value": "i" * 2000},
            growing_text[0],
            {"op": "intention", "node": remove_node + 1, "value": "j" * 3500},
            growing_text[1],
            {"op": "library_id", "value": 2},
        ]
        property_normal, property_direct = self.buffer(size), self.buffer(size)
        for target in (property_normal, property_direct):
            self.assertEqual(self.call(6, 15, text_seed, 0, target, 0, size), (0, 0))
        property_before = self.contents(property_direct, size)
        stage_rooted_bitmap_graph_batch(
            runtime, property_normal, {"format": "gubid-graph-batch", "version": 1, "operations": property_growth},
            **wide_text_limits, max_operations=5, max_touched_rows=3, max_edits=3, max_edit_bytes=8000)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            for updates, flag in ((property_growth, False),
                                  (property_growth + [{"op": "entry", "node": 999}], True),
                                  (property_growth, 1)):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                        runtime, property_direct, updates, **wide_text_limits, max_operations=6,
                        max_intention_bytes=5500, max_constant_bytes=5532, reclaim_replaced_inline=flag)
                self.assertEqual(self.contents(property_direct, size), property_before)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                runtime, property_direct, property_growth, **wide_text_limits, max_operations=5,
                max_intention_bytes=5500, max_constant_bytes=5532, reclaim_replaced_inline=True), {"updates": 5})
        scan = dict(max_value_bytes=4008, max_records=8, max_total_bytes=8000)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, property_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, property_direct, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        graph_growth = property_growth + [{"op": "update_edge", "id": -1, "position": 3}]
        graph_normal, graph_direct, graph_auto = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (graph_normal, graph_direct, graph_auto):
            self.assertEqual(self.call(6, 15, text_seed, 0, target, 0, size), (0, 0))
        graph_before = self.contents(graph_direct, size)
        stage_rooted_bitmap_graph_batch(
            runtime, graph_normal, {"format": "gubid-graph-batch", "version": 1, "operations": graph_growth},
            **wide_text_limits, max_operations=6, max_touched_rows=4, max_edits=4, max_edit_bytes=8000)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            for updates, compact, maximum, flag in (
                    (graph_growth, False, 0, False),
                    (graph_growth, True, 5, True),
                    (property_growth + [{"op": "update_edge", "id": 999, "position": 3}], False, 0, True),
                    (graph_growth, False, 0, 1)):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                        runtime, graph_direct, updates, **wide_text_limits, max_operations=6,
                        max_intention_bytes=5500, max_constant_bytes=5532, auto_compact_updates=compact,
                        max_compactions=maximum, reclaim_replaced_inline=flag)
                self.assertEqual(self.contents(graph_direct, size), graph_before)
            for target, compact, operation in ((graph_direct, False, 99), (graph_auto, True, 100)):
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                        runtime, target, graph_growth, **wide_text_limits, max_operations=6,
                        max_intention_bytes=5500, max_constant_bytes=5532, auto_compact_updates=compact,
                        max_compactions=6 if compact else 0, reclaim_replaced_inline=True), {"updates": 6})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
        for target in (graph_direct, graph_auto):
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, graph_normal, range(1, 10), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 10), **scan)) as b:
                self.assertEqual(list(a), list(b))
        removals = [{"op": "remove_edge", "id": -1}]
        phase_normal, phase_direct, phase_auto = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (phase_normal, phase_direct, phase_auto):
            self.assertEqual(self.call(6, 15, text_seed, 0, target, 0, size), (0, 0))
        phase_before = self.contents(phase_direct, size)
        stage_rooted_bitmap_graph_batch(
            runtime, phase_normal,
            {"format": "gubid-graph-batch", "version": 1, "operations": graph_growth + removals},
            **wide_text_limits, max_operations=7, max_touched_rows=4, max_edits=4, max_edit_bytes=8000)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            for updates, deletes, compact, maximum, flag in (
                    (graph_growth, removals, False, 0, False),
                    (graph_growth, removals, True, 5, True),
                    (graph_growth, [{"op": "remove_edge", "id": 999}], False, 0, True),
                    (graph_growth, removals, False, 0, 1),
                    (property_growth + [{"op": "update_edge", "id": -1, "target": 999}],
                     removals, False, 0, True)):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                        runtime, phase_direct, updates, deletes, **wide_text_limits, max_operations=7,
                        max_intention_bytes=5500, max_constant_bytes=5532, auto_compact_updates=compact,
                        max_compactions=maximum, reclaim_replaced_inline=flag)
                self.assertEqual(self.contents(phase_direct, size), phase_before)
            for target, compact, operation in ((phase_direct, False, 101), (phase_auto, True, 102)):
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                        runtime, target, graph_growth, removals, **wide_text_limits, max_operations=7,
                        max_intention_bytes=5500, max_constant_bytes=5532, auto_compact_updates=compact,
                        max_compactions=6 if compact else 0, reclaim_replaced_inline=True),
                        {"updates": 6, "nodes": 0, "edges": 1, "bindings": 0})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
        for target in (phase_direct, phase_auto):
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, phase_normal, range(1, 10), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 10), **scan)) as b:
                self.assertEqual(list(a), list(b))
        new_node = remove_node + 3
        creations = [{"op": "constant", "id": new_node, "value": "", "intention": ""}]
        updates = graph_growth + [{"op": "constant", "node": new_node, "value": "new"}]
        deletes = removals + [{"op": "remove_node", "node": new_node}]
        create_limits = wide_text_limits | {"max_records": 10}
        create_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, text_seed, 0, create_normal, 0, size), (0, 0))
        bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, create_normal, creations, **create_limits, max_operations=1)
        stage_rooted_bitmap_graph_batch(
            runtime, create_normal,
            {"format": "gubid-graph-batch", "version": 1, "operations": updates + deletes},
            **create_limits, max_operations=9, max_touched_rows=6, max_edits=6, max_edit_bytes=8000)
        failed = self.buffer(size)
        self.assertEqual(self.call(6, 15, text_seed, 0, failed, 0, size), (0, 0))
        failed_before = self.contents(failed, size)
        for invalid_deletes, creation_auto, creation_limit, update_auto, update_limit, flag in (
                ([{"op": "remove_edge", "id": 999}], False, 0, False, 0, True),
                (deletes, True, 1, False, 0, True),
                (deletes, False, 0, True, 6, True),
                (deletes, False, 0, False, 0, 1)):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, failed, creations, updates, invalid_deletes, **create_limits, max_operations=10,
                    max_intention_bytes=5500, max_constant_bytes=5551, auto_compact_creations=creation_auto,
                    max_compactions=creation_limit, auto_compact_updates=update_auto,
                    max_update_compactions=update_limit, reclaim_replaced_inline=flag)
            self.assertEqual(self.contents(failed, size), failed_before)
        for selected, creation_auto, update_auto, expected_operation in (
                ((), False, False, 104), (((2, new_node),), False, False, 105),
                ((), True, False, 106), ((), True, True, 107), ((), False, True, 108),
                (((2, new_node),), False, True, 108)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, text_seed, 0, target, 0, size), (0, 0))
            create_before = self.contents(target, size)
            options = dict(compactions=selected, max_compactions=2, auto_compact_creations=creation_auto,
                           auto_compact_updates=update_auto, max_update_compactions=7)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, target, creations, updates, deletes, **create_limits, max_operations=10,
                        max_intention_bytes=5500, max_constant_bytes=5551, **options)
                self.assertEqual(self.contents(target, size), create_before)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, target, creations, updates, deletes, **create_limits, max_operations=10,
                        max_intention_bytes=5500, max_constant_bytes=5551, reclaim_replaced_inline=True, **options),
                        {"created_nodes": 1, "created_edges": 0, "updates": 7,
                         "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
                self.assertEqual(sum(call.args[1:3] == (68, expected_operation) for call in native.call_args_list), 1)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, create_normal, range(1, 10), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 10), **scan)) as b:
                self.assertEqual(list(a), list(b))
        property_updates = [{"op": "entry", "node": 999},
                            {"op": "constant", "node": remove_node, "value": -(2**63)},
                            {"op": "intention", "node": remove_node, "value": "\u00e9"},
                            {"op": "entry", "node": remove_node},
                            {"op": "constant", "node": remove_node + 1, "value": "\u00e9"},
                            {"op": "activation", "node": remove_node, "value": 0},
                            {"op": "library_id", "value": 1}]
        property_normal, property_direct = self.buffer(size), self.buffer(size)
        for target in (property_normal, property_direct):
            self.assertEqual(self.call(6, 15, text_seed, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, property_normal, {"format": "gubid-graph-batch", "version": 1, "operations": property_updates},
            **text_limits, max_operations=7, max_touched_rows=4, max_edits=4, max_edit_bytes=200)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                runtime, property_direct, property_updates, **text_limits, max_operations=7,
                max_intention_bytes=2, max_constant_bytes=42), {"updates": 7})
        self.assertEqual(sum(call.args[1:3] == (68, 78) for call in native.call_args_list), 1)
        scan = dict(max_value_bytes=100, max_records=8, max_total_bytes=400)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, property_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, property_direct, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        property_before = self.contents(property_direct, size)
        for batch, node_limit, constant_limit in (
                ([property_updates[2], {"op": "entry", "node": 999}], 2, 0),
                (property_updates, 1, 42), (property_updates, 2, 41),
                ([{"op": "constant", "node": remove_node, "value": 1},
                  {"op": "activation", "node": 999, "value": 0}], 0, 24)):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                        runtime, property_direct, batch, **text_limits, max_operations=7,
                        max_intention_bytes=node_limit, max_constant_bytes=constant_limit)
            self.assertEqual(self.contents(property_direct, size), property_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                runtime, property_direct, [], **text_limits, max_operations=0,
                max_intention_bytes=0, max_constant_bytes=0), {"updates": 0})
        self.assertEqual(self.contents(property_direct, size), property_before)
        overflow_text, overflow_text_normal = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, text_seed, 0, overflow_text, 0, size), (0, 0))
        existing_text_node = get_rooted_bitmap_value(
            runtime, text_seed, 2, remove_node + 1, **limits, max_value_bytes=100)
        self.assertEqual(stage_rooted_bitmap_overflow(
            runtime, overflow_text, 2, remove_node + 1, existing_text_node, (22,),
            **(edit_limits | {"max_owned_pages": 20}), max_value_bytes=100), 0)
        self.assertEqual(self.call(6, 15, overflow_text, 0, overflow_text_normal, 0, size), (0, 0))
        overflow_text_limits = text_limits | {"max_owned_pages": 20}
        stage_rooted_bitmap_graph_batch(
            runtime, overflow_text_normal, {"format": "gubid-graph-batch", "version": 1,
                                            "operations": text_updates[:1]},
            **overflow_text_limits, max_operations=1, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_get_validated_rooted_bitmap_value",
                          side_effect=AssertionError("Python must not resolve string node kinds")):
            bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                runtime, overflow_text, text_updates[:1], **overflow_text_limits, max_operations=1,
                max_update_bytes=18)
        self.assertEqual(get_rooted_bitmap_value(
            runtime, overflow_text, 5, remove_node + 1, **(limits | {"max_owned_pages": 20}), max_value_bytes=100),
            get_rooted_bitmap_value(runtime, overflow_text_normal, 5, remove_node + 1,
                                    **(limits | {"max_owned_pages": 20}), max_value_bytes=100))
        overflow_constant = self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, overflow_constant, 0, size), (0, 0))
        existing_constant = get_rooted_bitmap_value(runtime, removal_start, 4, remove_node, **limits, max_value_bytes=100)
        self.assertEqual(stage_rooted_bitmap_overflow(
            runtime, overflow_constant, 4, remove_node, existing_constant, (22,),
            **(edit_limits | {"max_owned_pages": 20}), max_value_bytes=100), 0)
        overflow_before = self.contents(overflow_constant, size)
        for retry in (False, True):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, overflow_constant, constant_updates[:1], **(removal_limits | {"max_owned_pages": 20}),
                    max_operations=1, max_update_bytes=24, reclaim_replaced_inline=retry)
            self.assertEqual(self.contents(overflow_constant, size), overflow_before)
        integer_limits = removal_limits | {"max_owned_pages": 20}
        integer_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, overflow_constant, 0, integer_normal, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, integer_normal,
            {"format": "gubid-graph-batch", "version": 1, "operations": constant_updates},
            **integer_limits, max_operations=2, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        for retry, operation in ((False, 113), (True, 114)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, overflow_constant, 0, target, 0, size), (0, 0))
            initial_constant = self.contents(target, size)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad, flag in ((constant_updates, 1),
                                  ([constant_updates[0], {"op": "constant", "node": 999, "value": 1}], True)):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                            runtime, target, bad, **integer_limits, max_operations=2, max_update_bytes=48,
                            reclaim_replaced_inline=retry, reclaim_overflow=flag)
                    self.assertEqual(self.contents(target, size), initial_constant)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                        runtime, target, constant_updates, **integer_limits, max_operations=2, max_update_bytes=48,
                        reclaim_replaced_inline=retry, reclaim_overflow=True), {"updates": 2})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 4, remove_node,
                                                     **(limits | {"max_owned_pages": 20}), max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, integer_normal, 4, remove_node,
                                                     **(limits | {"max_owned_pages": 20}), max_value_bytes=100))
            owner = {key: integer_limits[key] for key in
                     ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")}
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **owner),
                             bitmap_directory.validate_rooted_bitmap_directory(runtime, integer_normal, **owner))
        text_seed_before = self.contents(text_seed, size)
        property_rng = random.Random(689077)
        property_batches = [[], property_updates, [{"op": "entry", "node": 999}]]
        for _ in range(12):
            batch = []
            for _ in range(property_rng.randrange(1, 5)):
                choice = property_rng.randrange(5)
                if choice == 0:
                    batch.append({"op": "intention", "node": property_rng.choice((remove_node, 999)),
                                  "value": property_rng.choice(("", "x", "\u00e9"))})
                elif choice == 1:
                    batch.append({"op": "activation", "node": property_rng.choice((remove_node, 999)),
                                  "value": property_rng.randrange(2)})
                elif choice == 2:
                    batch.append({"op": "constant", "node": remove_node,
                                  "value": property_rng.choice((-(2**63), 0, 2**63 - 1))})
                elif choice == 3:
                    batch.append({"op": "constant", "node": remove_node + 1,
                                  "value": property_rng.choice(("", "x", "\u00e9"))})
                else:
                    batch.append({"op": "entry", "node": property_rng.choice((None, remove_node, 999))})
            property_batches.append(batch)
        accepted = rejected = 0
        for trial, batch in enumerate(property_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, text_seed, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **text_limits, max_operations=7, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                        runtime, direct, batch, **text_limits, max_operations=7,
                        max_intention_bytes=20, max_constant_bytes=100)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, property_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=8, max_total_bytes=400)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), text_seed_before)
                    self.assertEqual(self.contents(direct, size), text_seed_before)
                self.assertEqual(self.contents(text_seed, size), text_seed_before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        constant_rng = random.Random(689072)
        constant_batches = [[], constant_updates, text_updates]
        for _ in range(12):
            batch = []
            for _ in range(constant_rng.randrange(1, 4)):
                choice = constant_rng.randrange(4)
                if choice == 0:
                    batch.append({"op": "constant", "node": remove_node,
                                  "value": constant_rng.choice((-(2**63), 0, 2**63 - 1))})
                elif choice == 1:
                    batch.append({"op": "constant", "node": remove_node + 1,
                                  "value": constant_rng.choice(("", "x", "\u00e9"))})
                else:
                    batch.append({"op": "constant", "node": remove_node + (2 if choice == 2 else 3), "value": 1})
            constant_batches.append(batch)
        accepted = rejected = 0
        for trial, batch in enumerate(constant_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, text_seed, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **text_limits, max_operations=3, max_touched_rows=4, max_edits=4, max_edit_bytes=150)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                        runtime, direct, batch, **text_limits, max_operations=3, max_update_bytes=150)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, constant_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=8, max_total_bytes=400)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), text_seed_before)
                    self.assertEqual(self.contents(direct, size), text_seed_before)
                self.assertEqual(self.contents(text_seed, size), text_seed_before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        node_updates = [{"op": "intention", "node": remove_node, "value": "\u00e9"},
                        {"op": "activation", "node": remove_node, "value": 0},
                        {"op": "intention", "node": remove_node, "value": ""},
                        {"op": "intention", "node": remove_node, "value": "updated"},
                        {"op": "activation", "node": remove_node, "value": 1}]
        node_direct, node_normal, node_auto = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (node_direct, node_normal, node_auto):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, node_normal, {"format": "gubid-graph-batch", "version": 1, "operations": node_updates},
            **removal_limits, max_operations=5, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                runtime, node_direct, node_updates, **removal_limits, max_operations=5, max_update_bytes=9),
                {"updates": 5})
        self.assertEqual(sum(call.args[1:3] == (68, 71) for call in native.call_args_list), 1)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                runtime, node_auto, node_updates, **removal_limits, max_operations=5, max_update_bytes=9,
                reclaim_replaced_inline=True), {"updates": 5})
        for table in (2, 4):
            self.assertEqual(get_rooted_bitmap_value(runtime, node_direct, table, remove_node, **limits,
                                                     max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, node_normal, table, remove_node, **limits,
                                                     max_value_bytes=100))
            self.assertEqual(get_rooted_bitmap_value(runtime, node_auto, table, remove_node, **limits,
                                                     max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, node_normal, table, remove_node, **limits,
                                                     max_value_bytes=100))
        node_before = self.contents(node_direct, size)
        for invalid in ([{"op": "intention", "node": remove_node + 1, "value": "missing"}],
                        [{"op": "activation", "node": remove_node, "value": 2}],
                        [{"op": "activation", "node": remove_node, "value": True}],
                        [{"op": "intention", "node": remove_node, "value": b"bad"}],
                        [{"op": "intention", "node": remove_node, "value": "x", "extra": 0}],
                        [node_updates[0], {"op": "activation", "node": remove_node + 1, "value": 0}]):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                        runtime, node_direct, invalid, **removal_limits, max_operations=4, max_update_bytes=20)
            self.assertEqual(self.contents(node_direct, size), node_before)
        for overrides in ({"max_operations": 1, "max_update_bytes": 20},
                          {"max_operations": 5, "max_update_bytes": 8},
                          {"max_operations": 5, "max_update_bytes": 20, "max_staged_pages": 0}):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                    runtime, node_direct, node_updates, **(removal_limits | overrides))
            self.assertEqual(self.contents(node_direct, size), node_before)
            validate_tables = bitmap_directory._rooted_catalog_tables
            with patch.object(bitmap_directory, "_rooted_catalog_tables",
                              side_effect=[validate_tables(runtime, node_direct, **{
                                  key: removal_limits[key] for key in
                                  ("table_count", "max_directory_pages", "max_ranges", "max_file_pages",
                                   "max_owned_pages", "max_value_bytes", "max_records", "max_total_bytes")
                              }, other_pages=()), ValueError("injected final ownership failure")]):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                        runtime, node_direct, node_updates[:1], **removal_limits, max_operations=1, max_update_bytes=2)
            self.assertEqual(self.contents(node_direct, size), node_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                runtime, node_direct, [], **removal_limits, max_operations=0, max_update_bytes=0), {"updates": 0})
        self.assertEqual(self.contents(node_direct, size), node_before)
        rng = random.Random(689071)
        node_batches = [[], node_updates[:2], [{"op": "activation", "node": 999, "value": 0}]]
        for _ in range(16):
            batch = []
            for _ in range(rng.randrange(1, 4)):
                node_key = rng.choice((remove_node, remove_node, 999))
                if rng.randrange(2):
                    batch.append({"op": "intention", "node": node_key, "value": rng.choice(("", "x", "\u00e9"))})
                else:
                    batch.append({"op": "activation", "node": node_key, "value": rng.randrange(2)})
            node_batches.append(batch)
        accepted = rejected = 0
        for trial, batch in enumerate(node_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **removal_limits, max_operations=3, max_touched_rows=3, max_edits=3, max_edit_bytes=100)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                        runtime, direct, batch, **removal_limits, max_operations=3, max_update_bytes=20)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, node_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=5, max_total_bytes=250)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), removal_before)
                    self.assertEqual(self.contents(direct, size), removal_before)
                self.assertEqual(self.contents(removal_start, size), removal_before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        edge_update = {"op": "update_edge", "id": -1, "source": 0, "target": remove_node,
                       "kind": 1, "position": -(2**63)}
        updated, sqlite_update = self.buffer(size), self.buffer(size)
        for target in (updated, sqlite_update):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, sqlite_update, {"format": "gubid-graph-batch", "version": 1, "operations": [edge_update]},
            **removal_limits, max_operations=1, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                runtime, updated, [edge_update], **removal_limits, max_operations=1), {"edges": 1})
        self.assertEqual(sum(call.args[1:3] == (68, 68) for call in native.call_args_list), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, updated, 8, 1, **limits, max_value_bytes=100),
                         get_rooted_bitmap_value(runtime, sqlite_update, 8, 1, **limits, max_value_bytes=100))
        updated_before = self.contents(updated, size)
        partial_updates = [{"op": "update_edge", "id": -1, "source": remove_node, "kind": 2},
                           {"op": "update_edge", "id": -1, "target": 999, "position": -(2**63)},
                           {"op": "update_edge", "id": -1, "target": remove_node, "source": 0, "kind": 1}]
        partial, sqlite_partial = self.buffer(size), self.buffer(size)
        for target in (partial, sqlite_partial):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, sqlite_partial, {"format": "gubid-graph-batch", "version": 1, "operations": partial_updates},
            **removal_limits, max_operations=3, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_partial_edge_updates_gubid_draft(
                runtime, partial, partial_updates, **removal_limits, max_operations=3), {"edges": 3})
        self.assertEqual(sum(call.args[1:3] == (68, 70) for call in native.call_args_list), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, partial, 8, 1, **limits, max_value_bytes=100),
                         get_rooted_bitmap_value(runtime, sqlite_partial, 8, 1, **limits, max_value_bytes=100))
        mixed_updates = [{"op": "entry", "node": 999}, partial_updates[0],
                         {"op": "constant", "node": remove_node, "value": -(2**63)},
                         partial_updates[1], {"op": "intention", "node": remove_node, "value": "mixed"},
                         {"op": "entry", "node": remove_node}, partial_updates[2]]
        mixed_normal, mixed_direct, mixed_auto = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (mixed_normal, mixed_direct, mixed_auto):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, mixed_normal, {"format": "gubid-graph-batch", "version": 1, "operations": mixed_updates},
            **removal_limits, max_operations=7, max_touched_rows=4, max_edits=4, max_edit_bytes=250)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, mixed_direct, mixed_updates, **removal_limits, max_operations=7,
                max_intention_bytes=5, max_constant_bytes=24), {"updates": 7})
        self.assertEqual(sum(call.args[1:3] == (68, 80) for call in native.call_args_list), 1)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, mixed_auto, mixed_updates, **removal_limits, max_operations=7,
                max_intention_bytes=5, max_constant_bytes=24, auto_compact_updates=True, max_compactions=7),
                {"updates": 7})
        scan = dict(max_value_bytes=100, max_records=5, max_total_bytes=250)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_direct, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_normal, range(1, 10), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_auto, range(1, 10), **scan)) as b:
            self.assertEqual(list(a), list(b))
        mixed_before = self.contents(mixed_direct, size)
        for invalid, operation_limit, intention_limit, constant_limit in (
                (mixed_updates, 6, 5, 24), (mixed_updates, 7, 4, 24),
                (mixed_updates, 7, 5, 23),
                ([{"op": "activation", "node": remove_node, "value": 0},
                  {"op": "update_edge", "id": -1, "target": 999}], 2, 0, 0),
                ([{"op": "intention", "node": 999, "value": ""},
                  {"op": "update_edge", "id": -1, "position": 0}], 2, 0, 0)):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                        runtime, mixed_direct, invalid, **removal_limits, max_operations=operation_limit,
                        max_intention_bytes=intention_limit, max_constant_bytes=constant_limit)
            self.assertEqual(self.contents(mixed_direct, size), mixed_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, mixed_direct, [], **removal_limits, max_operations=0,
                max_intention_bytes=0, max_constant_bytes=0), {"updates": 0})
        rng = random.Random(689079)
        mixed_batches = [mixed_updates, [{"op": "update_edge", "id": 999, "position": 0}]]
        for _ in range(10):
            batch = []
            for _ in range(rng.randrange(1, 5)):
                choice = rng.randrange(4)
                if choice == 0:
                    batch.append({"op": "intention", "node": rng.choice((remove_node, 999)),
                                  "value": rng.choice(("", "x", "\u00e9"))})
                elif choice == 1:
                    batch.append({"op": "constant", "node": remove_node,
                                  "value": rng.choice((-(2**63), 0, 2**63 - 1))})
                elif choice == 2:
                    batch.append({"op": "entry", "node": rng.choice((None, remove_node, 999))})
                else:
                    batch.append({"op": "update_edge", "id": rng.choice((-1, 999)),
                                  "position": rng.choice((-(2**63), 0, 2**63 - 1))})
            mixed_batches.append(batch)
        accepted = rejected = 0
        for trial, batch in enumerate(mixed_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **removal_limits, max_operations=7, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                        runtime, direct, batch, **removal_limits, max_operations=7,
                        max_intention_bytes=20, max_constant_bytes=100)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, mixed_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), removal_before)
                    self.assertEqual(self.contents(direct, size), removal_before)
                self.assertEqual(self.contents(removal_start, size), removal_before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        partial_before = self.contents(partial, size)
        for invalid in ([{"op": "update_edge", "id": -1}],
                        [{"op": "update_edge", "id": 7, "position": 0}],
                        [{"op": "update_edge", "id": -1, "target": 999}],
                        [{"op": "update_edge", "id": -1, "kind": 2}],
                        [{"op": "update_edge", "id": -1, "position": True}],
                        [{"op": "update_edge", "id": -1, "position": 0, "extra": 0}]):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_partial_edge_updates_gubid_draft(
                        runtime, partial, invalid, **removal_limits, max_operations=1)
            self.assertEqual(self.contents(partial, size), partial_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_partial_edge_updates_gubid_draft(
                runtime, partial, [], **removal_limits, max_operations=0), {"edges": 0})
        self.assertEqual(self.contents(partial, size), partial_before)
        for invalid in ([edge_update | {"id": 7}], [edge_update | {"target": 999}],
                        [edge_update | {"kind": 2}], [edge_update | {"position": 2**63}],
                        [{"op": "update_edge", "id": -1, "position": 1}]):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                        runtime, updated, invalid, **removal_limits, max_operations=1)
            self.assertEqual(self.contents(updated, size), updated_before)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                runtime, updated, [edge_update], **removal_limits, max_operations=0)
        self.assertEqual(self.contents(updated, size), updated_before)
        transient_updates = [edge_update | {"target": 999}, edge_update]
        stage_rooted_bitmap_graph_batch(
            runtime, sqlite_update, {"format": "gubid-graph-batch", "version": 1, "operations": transient_updates},
            **removal_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                runtime, updated, transient_updates, **removal_limits, max_operations=2), {"edges": 2})
        self.assertEqual(get_rooted_bitmap_value(runtime, updated, 8, 1, **limits, max_value_bytes=100),
                         get_rooted_bitmap_value(runtime, sqlite_update, 8, 1, **limits, max_value_bytes=100))
        updated_before = self.contents(updated, size)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                runtime, updated, [], **removal_limits, max_operations=0), {"edges": 0})
        self.assertEqual(self.contents(updated, size), updated_before)
        multi_edge, multi_reference = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, multi_edge, 0, size), (0, 0))
        multi_limits = removal_limits | {"max_records": 6, "max_total_bytes": 350}
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, multi_edge, [{"op": "edge", "id": 5, "source": 0, "target": remove_node,
                                       "kind": 1, "position": 1}], **multi_limits, max_operations=1)
        multi_before = self.contents(multi_edge, size)
        multi_seed = self.buffer(size)
        self.assertEqual(self.call(6, 15, multi_edge, 0, multi_seed, 0, size), (0, 0))
        first = edge_update | {"position": 1}
        second = edge_update | {"id": 5, "position": 2}
        for batch in ([first], [first, second]):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                        runtime, multi_edge, batch, **multi_limits, max_operations=2)
            self.assertEqual(self.contents(multi_edge, size), multi_before)
        self.assertEqual(self.call(6, 15, multi_edge, 0, multi_reference, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, multi_reference, {"format": "gubid-graph-batch", "version": 1, "operations": [second, first]},
            **multi_limits, max_operations=2, max_touched_rows=3, max_edits=3, max_edit_bytes=120)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                runtime, multi_edge, [second, first], **multi_limits, max_operations=2), {"edges": 2})
        for table, key in ((3, 5), (8, 1)):
            self.assertEqual(get_rooted_bitmap_value(runtime, multi_edge, table, key, **limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, multi_reference, table, key, **limits, max_value_bytes=100))
        rng = random.Random(689068)
        accepted = rejected = 0
        batches = [[], [edge_update], [first], [second, first]]
        for _ in range(20):
            batch = []
            for _ in range(rng.randrange(1, 4)):
                source = rng.choice((0, remove_node, 999))
                batch.append({"op": "update_edge", "id": rng.choice((-1, 5, 7)), "source": source,
                              "target": rng.choice((remove_node, 999)), "kind": rng.choice((1, 2)),
                              "position": rng.choice((-(2**63), 0, 1, 2))})
            batches.append(batch)
        for trial, batch in enumerate(batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, multi_seed, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **multi_limits, max_operations=3, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                        runtime, direct, batch, **multi_limits, max_operations=3)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, edge_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=6, max_total_bytes=350)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), multi_before)
                    self.assertEqual(self.contents(direct, size), multi_before)
                self.assertEqual(self.contents(multi_seed, size), multi_before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        rng = random.Random(689070)
        accepted = rejected = 0
        partial_batches = [
            [], [{"op": "update_edge", "id": -1, "position": 2}],
            [{"op": "update_edge", "id": -1, "position": 1}],
            [{"op": "update_edge", "id": 5, "position": 2}, {"op": "update_edge", "id": -1, "position": 1}],
            [{"op": "update_edge", "id": -1, "target": 999},
             {"op": "update_edge", "id": -1, "target": remove_node}],
        ]
        for _ in range(16):
            batch = []
            for _ in range(rng.randrange(1, 4)):
                update = {"op": "update_edge", "id": rng.choice((-1, 5, 7))}
                for field, values in (("source", (0, remove_node, 999)), ("target", (remove_node, 999)),
                                      ("kind", (1, 2)), ("position", (-(2**63), 0, 1, 2))):
                    if rng.randrange(2):
                        update[field] = rng.choice(values)
                batch.append(update)
            partial_batches.append(batch)
        for trial, batch in enumerate(partial_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, multi_seed, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **multi_limits, max_operations=3, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_partial_edge_updates_gubid_draft(
                        runtime, direct, batch, **multi_limits, max_operations=3)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, partial_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=6, max_total_bytes=350)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), multi_before)
                    self.assertEqual(self.contents(direct, size), multi_before)
                self.assertEqual(self.contents(multi_seed, size), multi_before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        edge_overflow = self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, edge_overflow, 0, size), (0, 0))
        existing_edge = get_rooted_bitmap_value(runtime, removal_start, 8, 1, **limits, max_value_bytes=100)
        self.assertEqual(stage_rooted_bitmap_overflow(
            runtime, edge_overflow, 8, 1, existing_edge, (22,), **(edit_limits | {"max_owned_pages": 20}),
            max_value_bytes=100), 0)
        overflow_edge_before = self.contents(edge_overflow, size)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                    runtime, edge_overflow, [edge_update], **(removal_limits | {"max_owned_pages": 20}),
                    max_operations=1)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_partial_edge_updates_gubid_draft(
                    runtime, edge_overflow, [{"op": "update_edge", "id": -1, "position": 1}],
                    **(removal_limits | {"max_owned_pages": 20}), max_operations=1)
        self.assertEqual(self.contents(edge_overflow, size), overflow_edge_before)
        removals = [{"op": "remove_edge", "id": -1}, {"op": "remove_node", "node": remove_node}]
        raw_removal, raw_directory, raw_totals, raw_summary = (
            self.buffer(size), self.buffer(), self.buffer(16), self.buffer(16))
        self.assertEqual(self.call(6, 15, removal_start, 0, raw_removal, 0, size), (0, 0))
        self.assertEqual(self.call(18, 4, raw_removal, 1, raw_directory)[0], 0)
        raw_args = [raw_removal, raw_directory, 9, None, 2, 100, 23, 5, 250, 500000, raw_totals, raw_summary]
        for fields in ((0, 1, remove_node), (0, 0, 1), (1, 2, 0), (2, 1, 1), (3, 0, 0), (4, 0, 0)):
            payload = b"".join(field.to_bytes(8, "little") for field in fields)
            raw_args[3] = self.buffer(len(payload))
            self.write(raw_args[3], payload)
            self.assertNotEqual(self.call(68, 67, *raw_args)[0], 0)
            self.assertEqual(self.contents(raw_removal, size), removal_before)
        raw_args[3] = self.buffer(8)
        self.assertNotEqual(self.call(68, 67, *raw_args)[0], 0)
        raw_args[11] = raw_totals
        self.assertNotEqual(self.call(68, 67, *raw_args)[0], 0)
        self.assertEqual(self.contents(raw_removal, size), removal_before)
        edge_args = [raw_removal, raw_directory, 9, self.buffer(8), 1, 100, 23, 5, 250, 500000, raw_totals]
        self.assertNotEqual(self.call(68, 68, *edge_args)[0], 0)
        bad_edge = b"".join(number.to_bytes(8, "little") for number in (2, 0, 0, remove_node, 1, 0, 0))
        edge_args[3] = self.buffer(len(bad_edge))
        self.write(edge_args[3], bad_edge)
        self.assertNotEqual(self.call(68, 68, *edge_args)[0], 0)
        edge_args[10] = raw_directory
        self.assertNotEqual(self.call(68, 68, *edge_args)[0], 0)
        edge_args[10] = raw_totals
        edge_args[3] = self.buffer(8)
        self.assertNotEqual(self.call(68, 70, *edge_args)[0], 0)
        for fields in ((1, 0, 0, 0, 0, 0, 0, 0), (1, 0, 16, 0, 0, 0, 0, 0),
                       (1, 0, 8, 1, 0, 0, 0, 0), (1, 0, 8, 0, 0, 0, 2, 0)):
            payload = b"".join(field.to_bytes(8, "little") for field in fields)
            edge_args[3] = self.buffer(len(payload))
            self.write(edge_args[3], payload)
            self.assertNotEqual(self.call(68, 70, *edge_args)[0], 0)
        node_args = [raw_removal, raw_directory, 9, self.buffer(8), 1, 100, 23, 5, 250, 500000, raw_totals, 10]
        self.assertNotEqual(self.call(68, 71, *node_args)[0], 0)
        for fields, tail in (((0, remove_node, 0, 1), b"\xff"), ((1, remove_node, 2, 0), b""),
                             ((1, remove_node, 0, 1), b"x"), ((2, remove_node, 0, 0), b"")):
            payload = b"".join(field.to_bytes(8, "little") for field in fields) + tail
            node_args[3] = self.buffer(len(payload))
            self.write(node_args[3], payload)
            self.assertNotEqual(self.call(68, 71, *node_args)[0], 0)
        node_args[10] = raw_directory
        self.assertNotEqual(self.call(68, 71, *node_args)[0], 0)
        metadata_update_args = [raw_removal, raw_directory, 9, self.buffer(8), 1, 100, 23, 5, 250, 500000, raw_totals]
        self.assertNotEqual(self.call(68, 72, *metadata_update_args)[0], 0)
        for category, raw_value in ((2, 1), (1, 0)):
            payload = category.to_bytes(8, "little") + raw_value.to_bytes(8, "little")
            metadata_update_args[3] = self.buffer(len(payload))
            self.write(metadata_update_args[3], payload)
            self.assertNotEqual(self.call(68, 72, *metadata_update_args)[0], 0)
        self.write(metadata_update_args[3], (1).to_bytes(8, "little") + (1).to_bytes(8, "little"))
        metadata_update_args[10] = raw_directory
        self.assertNotEqual(self.call(68, 72, *metadata_update_args)[0], 0)
        constant_update_args = [raw_removal, raw_directory, 9, self.buffer(8), 1, 100, 23, 5, 250, 500000,
                                raw_totals, 100]
        self.assertNotEqual(self.call(68, 73, *constant_update_args)[0], 0)
        for fields, tail in (((4, remove_node, 2, 0, 0), b""), ((5, remove_node, 0, 0, 1), b"\xff"),
                             ((10, remove_node, 0, 0, 0), b""), ((5, remove_node, 0, 1, 0), b"")):
            payload = b"".join(field.to_bytes(8, "little") for field in fields) + tail
            constant_update_args[3] = self.buffer(len(payload))
            self.write(constant_update_args[3], payload)
            self.assertNotEqual(self.call(68, 73, *constant_update_args)[0], 0)
        payload = b"".join(field.to_bytes(8, "little") for field in (4, remove_node, 0, 0, 0))
        constant_update_args[3] = self.buffer(len(payload))
        self.write(constant_update_args[3], payload)
        constant_update_args[10] = raw_directory
        self.assertNotEqual(self.call(68, 73, *constant_update_args)[0], 0)
        self.assertEqual(self.call(68, 74, text_seed, raw_directory, 9, remove_node + 1, 100), (0, 5))
        for args in ((raw_removal, raw_directory, 9, remove_node, 100),
                     (raw_removal, raw_directory, 9, 999, 100),
                     (text_seed, raw_directory, 9, remove_node + 1, 31),
                     (text_seed, text_seed, 9, remove_node + 1, 100)):
            self.assertNotEqual(self.call(68, 74, *args)[0], 0)
        hex_input, hex_output = self.buffer(8), self.buffer(4)
        self.write(hex_input, b"00aAfF19")
        self.assertEqual(self.call(68, 75, hex_input, hex_output), (0, 4))
        self.assertEqual(self.contents(hex_output, 4), b"\x00\xaa\xff\x19")
        all_bytes = bytes(range(256))
        hex_all = all_bytes.hex().upper().encode("ascii")
        hex_all_input, hex_all_output = self.buffer(len(hex_all)), self.buffer(len(all_bytes))
        self.write(hex_all_input, hex_all)
        self.assertEqual(self.call(68, 75, hex_all_input, hex_all_output), (0, len(all_bytes)))
        self.assertEqual(self.contents(hex_all_output, len(all_bytes)), all_bytes)
        for invalid in (b"0", b"gg", b"0 ", b"\xc3\xa9"):
            hex_invalid_source = self.buffer(len(invalid))
            self.write(hex_invalid_source, invalid)
            self.assertNotEqual(self.call(68, 75, hex_invalid_source, self.buffer(len(invalid) // 2))[0], 0)
        self.assertNotEqual(self.call(68, 75, hex_input, hex_input)[0], 0)
        self.assertNotEqual(self.call(68, 75, hex_input, self.buffer(3))[0], 0)
        logical_args = [raw_removal, raw_directory, 9, self.buffer(8), 1, 100, 23, 5, 250, 500000,
                        self.buffer(16), 100]
        self.assertNotEqual(self.call(68, 76, *logical_args)[0], 0)
        for fields, tail in (((remove_node, 2, 0, 0, 0), b""), ((remove_node, 0, 2, 0, 0), b""),
                             ((remove_node, 1, 0, 1, 0), b""), ((remove_node, 0, 0, 0, 1), b"x")):
            logical_payload = b"".join(field.to_bytes(8, "little") for field in fields) + tail
            logical_args[3] = self.buffer(len(logical_payload))
            self.write(logical_args[3], logical_payload)
            self.assertNotEqual(self.call(68, 76, *logical_args)[0], 0)
        logical_payload = b"".join(field.to_bytes(8, "little") for field in (remove_node, 0, 0, 1, 0))
        logical_args[3] = self.buffer(len(logical_payload))
        self.write(logical_args[3], logical_payload)
        logical_args[10] = raw_directory
        self.assertNotEqual(self.call(68, 76, *logical_args)[0], 0)
        logical_args[3], logical_args[10], logical_args[11] = self.buffer(128), self.buffer(16), 0
        self.write(logical_args[10], b"\xa5" * 16)
        self.assertNotEqual(self.call(68, 76, *logical_args)[0], 0)
        self.assertEqual(self.contents(logical_args[10], 16), b"\xa5" * 16)
        logical_args[3], logical_args[4], logical_args[11] = self.buffer(0), 2**63 - 1, 2**63 - 1
        self.assertEqual(self.call(68, 76, *logical_args), (0, 0))
        group_private = self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, group_private, 0, size), (0, 0))
        node_fields = b"".join(field.to_bytes(8, "little") for field in (1, remove_node, 0, 0))
        constant_fields = b"".join(field.to_bytes(8, "little") for field in (remove_node, 0, 0, 1, 0))
        metadata_fields = b"".join(field.to_bytes(8, "little") for field in (1, 1))
        group_sources = [self.buffer(len(data)) for data in (node_fields, constant_fields, metadata_fields)]
        for handle, data in zip(group_sources, (node_fields, constant_fields, metadata_fields)):
            self.write(handle, data)
        group_args = [group_private, raw_directory, 9, *group_sources, 2, 100, 23, 5, 250, 500000,
                      self.buffer(16), 0, 24]
        self.assertNotEqual(self.call(68, 77, *group_args)[0], 0)
        self.assertEqual(self.contents(removal_start, size), removal_before)
        self.assertEqual(self.call(6, 15, removal_start, 0, group_private, 0, size), (0, 0))
        group_args[6] = 3
        self.assertEqual(self.call(68, 77, *group_args), (0, 3))
        empty_group_args = [group_private, raw_directory, 9, self.buffer(0), self.buffer(0), self.buffer(0),
                            0, 100, 23, 5, 250, 500000, self.buffer(16), 0, 0]
        self.assertEqual(self.call(68, 77, *empty_group_args), (0, 0))
        empty_group_args[4] = empty_group_args[3]
        self.assertNotEqual(self.call(68, 77, *empty_group_args)[0], 0)
        def property_entry(family, data):
            return family.to_bytes(8, "little") + len(data).to_bytes(8, "little") + data

        mixed = (property_entry(2, metadata_fields) + property_entry(0, node_fields) +
                 property_entry(1, constant_fields))
        source = self.buffer(len(mixed))
        self.write(source, mixed)
        batch_args = [group_private, raw_directory, 9, source, 3, 100, 23, 5, 250, 500000,
                      self.buffer(16), 0, 24]
        self.assertEqual(self.call(6, 15, removal_start, 0, group_private, 0, size), (0, 0))
        self.assertEqual(self.call(68, 78, *batch_args), (0, 3))
        for invalid in (b"\x00" * 15, property_entry(3, metadata_fields),
                        property_entry(2, metadata_fields + metadata_fields),
                        property_entry(0, node_fields + b"x"),
                        property_entry(1, constant_fields[:-1]),
                        mixed[:-1]):
            invalid_source = self.buffer(len(invalid))
            self.write(invalid_source, invalid)
            invalid_args = batch_args.copy()
            invalid_args[3] = invalid_source
            self.assertNotEqual(self.call(68, 78, *invalid_args)[0], 0)
        invalid_args = batch_args.copy()
        invalid_args[4] = 2
        self.assertNotEqual(self.call(68, 78, *invalid_args)[0], 0)
        invalid_args = batch_args.copy()
        invalid_args[3] = invalid_args[10]
        self.assertNotEqual(self.call(68, 78, *invalid_args)[0], 0)
        empty_batch_args = batch_args.copy()
        empty_batch_args[3], empty_batch_args[4], empty_batch_args[11], empty_batch_args[12] = (
            self.buffer(0), 2**63 - 1, 2**63 - 1, 2**63 - 1)
        self.assertEqual(self.call(68, 78, *empty_batch_args), (0, 0))
        combined_args = [group_private, raw_directory, 9, source, self.buffer(64), 3,
                         100, 23, 5, 250, 500000, self.buffer(16), 0, 24]
        self.assertNotEqual(self.call(68, 79, *combined_args)[0], 0)
        combined_args[4] = combined_args[3]
        self.assertNotEqual(self.call(68, 79, *combined_args)[0], 0)
        combined_args[3], combined_args[4], combined_args[5], combined_args[13] = (
            self.buffer(0), self.buffer(0), 0, 0)
        self.assertEqual(self.call(68, 79, *combined_args), (0, 0))
        graph_args = batch_args.copy()
        for invalid in (b"\x00" * 15, property_entry(4, b""),
                        property_entry(3, b"\x00" * 63), mixed[:-1]):
            invalid_source = self.buffer(len(invalid))
            self.write(invalid_source, invalid)
            graph_args[3] = invalid_source
            self.assertNotEqual(self.call(68, 80, *graph_args)[0], 0)
        graph_args[3], graph_args[4] = source, 2
        self.assertNotEqual(self.call(68, 80, *graph_args)[0], 0)
        graph_args[3], graph_args[4], graph_args[11], graph_args[12] = (
            self.buffer(0), 2**63 - 1, 2**63 - 1, 2**63 - 1)
        self.assertEqual(self.call(68, 80, *graph_args), (0, 0))
        phase_args = [group_private, raw_directory, 9, self.buffer(0), self.buffer(0), 0,
                      100, 23, 5, 250, 500000, self.buffer(16), self.buffer(16), 0, 0]
        self.assertEqual(self.call(68, 81, *phase_args), (0, 0))
        invalid_phase = phase_args.copy()
        invalid_phase[12] = invalid_phase[11]
        self.assertNotEqual(self.call(68, 81, *invalid_phase)[0], 0)
        invalid_phase = phase_args.copy()
        invalid_phase[4] = self.buffer(23)
        self.assertNotEqual(self.call(68, 81, *invalid_phase)[0], 0)
        invalid_phase[4] = self.buffer(24)
        self.assertNotEqual(self.call(68, 81, *invalid_phase)[0], 0)
        create_phase_args = [group_private, raw_directory, 9, self.buffer(0), self.buffer(0),
                             self.buffer(0), self.buffer(0), 0, 100, 23, 5, 250, 500000,
                             self.buffer(16), self.buffer(16), 0, 0]
        self.assertEqual(self.call(68, 82, *create_phase_args), (0, 0))
        invalid_create = create_phase_args.copy()
        invalid_create[4] = invalid_create[3]
        self.assertNotEqual(self.call(68, 82, *invalid_create)[0], 0)
        invalid_create = create_phase_args.copy()
        invalid_create[3] = self.buffer(15)
        self.assertNotEqual(self.call(68, 82, *invalid_create)[0], 0)
        invalid_create[3], invalid_create[7] = self.buffer(16), 1
        self.write(invalid_create[3], (3).to_bytes(8, "little") + bytes(8))
        self.assertNotEqual(self.call(68, 82, *invalid_create)[0], 0)
        packed_create_args = [group_private, raw_directory, 9, self.buffer(0), self.buffer(0), self.buffer(0),
                              0, 100, 23, 5, 250, 500000, self.buffer(16), self.buffer(16), 0, 0]
        self.assertEqual(self.call(68, 83, *packed_create_args), (0, 0))
        invalid_create = packed_create_args.copy()
        invalid_create[4] = invalid_create[3]
        self.assertNotEqual(self.call(68, 83, *invalid_create)[0], 0)
        for invalid in (b"\x00" * 15, property_entry(2, b""), property_entry(1, b"x" * 55),
                        property_entry(0, b"\x00" * 17), property_entry(0, b"\x00" * 8193)):
            invalid_create = packed_create_args.copy()
            invalid_create[3], invalid_create[6] = self.buffer(len(invalid)), 1
            self.write(invalid_create[3], invalid)
            self.assertNotEqual(self.call(68, 83, *invalid_create)[0], 0)
        packed_create_args[6], packed_create_args[14], packed_create_args[15] = (
            2**63 - 1, 2**63 - 1, 2**63 - 1)
        self.assertEqual(self.call(68, 83, *packed_create_args), (0, 0))
        self.assertEqual(self.contents(raw_removal, size), removal_before)
        prefix = b"".join(field.to_bytes(8, "little") for field in (4, remove_node, 0, 1, 0))
        invalid_suffix = b"".join(field.to_bytes(8, "little") for field in (4, remove_node, 2, 0, 0))
        partial = self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, partial, 0, size), (0, 0))
        partial_source = self.buffer(len(prefix + invalid_suffix))
        self.write(partial_source, prefix + invalid_suffix)
        partial_args = [partial, raw_directory, 9, partial_source, 2, 100, 23, 5, 250, 500000,
                        self.buffer(16), 48]
        self.assertNotEqual(self.call(68, 73, *partial_args)[0], 0)
        self.assertEqual(self.contents(removal_start, size), removal_before)
        self.assertEqual(self.call(6, 15, removal_start, 0, partial, 0, size), (0, 0))
        partial_args[3] = self.buffer(len(prefix))
        self.write(partial_args[3], prefix)
        partial_args[4] = 1
        self.assertEqual(self.call(68, 73, *partial_args), (0, 1))
        partial_limits = {key: removal_limits[key] for key in
                          ("table_count", "max_directory_pages", "max_ranges", "max_file_pages",
                           "max_owned_pages", "max_value_bytes", "max_records", "max_total_bytes")}
        self.assertEqual(validate_rooted_bitmap_catalog(runtime, partial, **partial_limits),
                         bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, partial, **partial_limits))
        for invalid in ([{"op": "remove_node", "node": remove_node}],
                        [{"op": "remove_edge", "id": 7}],
                        [{"op": "remove_node", "node": 1}],
                        [removals[0], removals[0]],
                        [{"op": "remove_node", "node": True}]):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                        runtime, removal_start, invalid, **removal_limits, max_operations=2)
            self.assertEqual(self.contents(removal_start, size), removal_before)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                runtime, removal_start, removals, **removal_limits, max_operations=1)
        self.assertEqual(self.contents(removal_start, size), removal_before)
        bindings_limits = removal_limits | {"max_records": 7, "max_total_bytes": 350}
        bound = self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, bound, 0, size), (0, 0))
        _, _, export = encode_catalog_row("public_functions", {"node_id": remove_node, "external_id": 123})
        _, _, imported = encode_catalog_row(
            "library_imports", {"local_node_id": remove_node, "library_id": 2, "external_id": 3,
                                "source": 1, "bundle_version": 1})
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, bound, [("put", 6, remove_node, export), ("put", 7, remove_node, imported)],
            **bindings_limits, max_edits=2, max_edit_bytes=100), [1, 1])
        bound_before = self.contents(bound, size)
        bound_operations = [removals[0], {"op": "remove_export", "node": remove_node},
                            {"op": "remove_import", "node": remove_node}, removals[1]]
        for invalid in ([removals[0], removals[1]],
                        [{"op": "remove_export", "node": remove_node + 1}],
                        [{"op": "remove_import", "node": remove_node}] * 2):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                        runtime, bound, invalid, **bindings_limits, max_operations=4)
            self.assertEqual(self.contents(bound, size), bound_before)
        bound_reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, bound, 0, bound_reference, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, bound_reference, {"format": "gubid-graph-batch", "version": 1, "operations": bound_operations},
            **bindings_limits, max_operations=4, max_touched_rows=8, max_edits=8, max_edit_bytes=0)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                runtime, bound, bound_operations, **bindings_limits, max_operations=4),
                {"nodes": 1, "edges": 1, "bindings": 2})
        for table, key in ((2, remove_node), (4, remove_node), (6, remove_node), (7, remove_node), (8, 1)):
            self.assertEqual(get_rooted_bitmap_value(runtime, bound, table, key, **limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, bound_reference, table, key, **limits,
                                                     max_value_bytes=100))
        rng = random.Random(689067)
        candidates = [removals[0], removals[1], {"op": "remove_edge", "id": 7},
                      {"op": "remove_node", "node": remove_node + 1}, {"op": "remove_node", "node": 1}]
        accepted = rejected = 0
        from gubid.native_bitmap_directory import _iter_validated_rooted_catalog_records
        for trial in range(20):
            batch = [rng.choice(candidates) for _ in range(rng.randrange(3))]
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **removal_limits, max_operations=2, max_touched_rows=5, max_edits=5, max_edit_bytes=0)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                        runtime, direct, batch, **removal_limits, max_operations=2)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, removals=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=5, max_total_bytes=250)
                    with closing(_iter_validated_rooted_catalog_records(runtime, normal, range(1, 10), **scan)) as a, \
                         closing(_iter_validated_rooted_catalog_records(runtime, direct, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), removal_before)
                    self.assertEqual(self.contents(direct, size), removal_before)
                self.assertEqual(self.contents(removal_start, size), removal_before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        sqlite_remove = self.buffer(size)
        self.assertEqual(self.call(6, 15, removal_start, 0, sqlite_remove, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, sqlite_remove, {"format": "gubid-graph-batch", "version": 1, "operations": removals},
            **removal_limits, max_operations=2, max_touched_rows=5, max_edits=5, max_edit_bytes=0)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                runtime, removal_start, removals, **removal_limits, max_operations=2),
                {"nodes": 1, "edges": 1, "bindings": 0})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                runtime, removal_start, [], **removal_limits, max_operations=0), {"nodes": 0, "edges": 0, "bindings": 0})
        self.assertEqual(sum(call.args[1:3] == (68, 67) for call in native.call_args_list), 2)
        for table, key in ((2, remove_node), (4, remove_node), (8, 1)):
            self.assertEqual(get_rooted_bitmap_value(runtime, removal_start, table, key, **limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, sqlite_remove, table, key, **limits, max_value_bytes=100))
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(stage_rooted_bitmap_catalog_edits(runtime, clone, edits, **batch_limits), [0, 1])
        staged = self.contents(clone, size)
        composed = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, composed, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                runtime, composed, edits, **batch_limits), [0, 1])
        self.assertEqual(self.contents(composed, size), staged)
        for invalid in ([("delete", 2, node_id)], [("put", 1, 1, b"bad")]):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                        runtime, composed, invalid, **batch_limits)
            self.assertEqual(self.contents(composed, size), staged)
        for overrides in ({"max_edits": 1}, {"max_edit_bytes": 1}, {"max_staged_pages": 0}):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                    runtime, composed, edits, **(batch_limits | overrides))
            self.assertEqual(self.contents(composed, size), staged)
        real_ownership = bitmap_directory._rooted_catalog_tables
        with patch.object(bitmap_directory, "_rooted_catalog_tables",
                          side_effect=[real_ownership(runtime, composed, other_pages=(),
                                      **(validation | {"max_records": 2, "max_total_bytes": 100})),
                                       ValueError("injected final ownership failure")]):
            with self.assertRaisesRegex(ValueError, "injected final ownership failure"):
                bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                    runtime, composed, [("put", 1, 1, metadata), ("delete", 2, node_id)], **batch_limits)
        self.assertEqual(self.contents(composed, size), staged)
        def packed_edits(items):
            packed = bytearray()
            for operation, table, key, payload in items:
                packed.extend(b"".join(number.to_bytes(8, "little")
                                       for number in (operation, table, key, len(payload))))
                packed.extend(payload)
            source = self.buffer(len(packed))
            self.write(source, bytes(packed))
            return source

        native_edit = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, native_edit, 0, size), (0, 0))
        edit_source = packed_edits([(1, 1, 1, entry), (1, 2, node_id, node)])
        edit_results = self.buffer(16)
        native_edit_args = [native_edit, directory, 9, edit_source, 2, 100, 23, edit_results,
                            self.buffer(), self.buffer(), self.buffer()]
        self.assertEqual(self.call(68, 65, *native_edit_args), (0, 2))
        self.assertEqual(self.contents(edit_results, 16), bytes(8) + (1).to_bytes(8, "little"))
        self.assertEqual(self.contents(native_edit, size), staged)
        for index, replacement in ((4, 0), (5, 1), (6, 0), (7, self.buffer(0)), (8, directory)):
            args = native_edit_args.copy()
            args[index] = replacement
            self.assertNotEqual(self.call(68, 65, *args)[0], 0)
        bad_edit = packed_edits([(1, 2, node_id, b"bad")])
        args = native_edit_args.copy()
        args[3] = bad_edit
        self.assertNotEqual(self.call(68, 65, *args)[0], 0)
        draft = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, draft, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_catalog_edits_gubid_draft(
                runtime, draft, edits, **batch_limits), [0, 1])
        self.assertEqual(self.contents(draft, size), staged)
        for invalid in ([("delete", 2, node_id)], [("put", 1, 1, b"bad")]):
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_catalog_edits_gubid_draft(
                        runtime, draft, invalid, **batch_limits)
            self.assertEqual(self.contents(draft, size), staged)
        real_validator = bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft
        with patch.object(bitmap_directory, "validate_rooted_bitmap_catalog_gubid_draft",
                          side_effect=[real_validator(runtime, draft, **(validation | {
                              "max_records": 2, "max_total_bytes": 100})), ValueError("injected final failure")]):
            with self.assertRaisesRegex(ValueError, "injected final failure"):
                bitmap_directory.stage_rooted_bitmap_catalog_edits_gubid_draft(
                    runtime, draft, [("put", 1, 1, metadata), ("delete", 2, node_id)], **batch_limits)
        self.assertEqual(self.contents(draft, size), staged)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_catalog_edits_gubid_draft(
                runtime, draft, [("put", 1, 1, metadata), ("delete", 2, node_id)], **batch_limits), [0, 1])
        normal_delete = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, normal_delete, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, normal_delete, [("put", 1, 1, metadata), ("delete", 2, node_id)], **batch_limits), [0, 1])
        self.assertEqual(self.contents(draft, size), self.contents(normal_delete, size))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                runtime, composed, [("put", 1, 1, metadata), ("delete", 2, node_id)], **batch_limits), [0, 1])
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                runtime, composed, [], **batch_limits), [])
        self.assertEqual(self.contents(composed, size), self.contents(normal_delete, size))
        args = native_edit_args.copy()
        args[3] = packed_edits([(1, 1, 1, metadata), (0, 2, node_id, b"")])
        self.assertEqual(self.call(68, 65, *args), (0, 2))
        self.assertEqual(self.contents(edit_results, 16), bytes(8) + (1).to_bytes(8, "little"))
        self.assertEqual(self.contents(native_edit, size), self.contents(normal_delete, size))
        args[3] = packed_edits([(0, 2, node_id, b"")])
        self.assertEqual(self.call(68, 65, *args), (0, 1))
        self.assertEqual(self.contents(edit_results, 8), bytes(8))
        args[3] = self.buffer(8)
        self.assertNotEqual(self.call(68, 65, *args)[0], 0)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, clone, **(validation | {"max_records": 2, "max_total_bytes": 100})),
            validate_rooted_bitmap_catalog(runtime, clone, **(validation | {"max_records": 2, "max_total_bytes": 100})))
        self.assertEqual(self.call(68, 23, *metadata_args), (0, 1))
        metadata_overflow = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, metadata_overflow, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_overflow(
            runtime, metadata_overflow, 1, 1, entry, (22,), **(edit_limits | {"max_owned_pages": 20}),
            max_value_bytes=100), 0)
        metadata_args[0] = metadata_overflow
        overflow_before = self.contents(metadata_overflow, size)
        self.assertEqual(self.call(68, 23, *metadata_args), (0, 1))
        self.assertEqual(self.contents(metadata_overflow, size), overflow_before)
        record_args[0] = metadata_overflow
        self.assertEqual(self.call(68, 26, *record_args), (0, 1))
        footprint_record[0] = metadata_overflow
        self.assertEqual(self.call(68, 28, *footprint_record), (0, 1))
        self.assertEqual(self.contents(totals, 16), (40).to_bytes(8, "little") + (96).to_bytes(8, "little"))
        self.assertEqual(self.contents(metadata_overflow, size), overflow_before)
        overflow_validation = validation | {"max_owned_pages": 20, "max_records": 2, "max_total_bytes": 100}
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, metadata_overflow, **overflow_validation),
            validate_rooted_bitmap_catalog(runtime, metadata_overflow, **overflow_validation))
        self.assertEqual(self.contents(metadata_overflow, size), overflow_before)
        long_clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, long_clone, 0, size), (0, 0))
        _, _, long_node = encode_catalog_row(
            "raw_nodes", {"id": node_id, "kind": int(NodeKind.BLOCK), "intention": "x" * 4029, "activated": 1})
        long_limits = batch_limits | {"max_owned_pages": 21, "max_value_bytes": len(long_node),
                                      "max_total_bytes": len(long_node) + 40, "max_edit_bytes": len(long_node)}
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, long_clone, [("put", 2, node_id, long_node)], **long_limits), [0])
        long_draft = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, long_draft, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_catalog_edits_gubid_draft(
                runtime, long_draft, [("put", 2, node_id, long_node)], **long_limits), [0])
        self.assertEqual(self.contents(long_draft, size), self.contents(long_clone, size))
        automatic = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, automatic, 0, size), (0, 0))
        automatic_before = self.contents(automatic, size)
        automatic_directory = self.buffer(4096)
        self.assertEqual(self.call(18, 4, automatic, 1, automatic_directory), (0, 1))
        root = self.call(70, 4, automatic_directory, 2)[1]
        head = self.call(70, 8, automatic_directory)[1]
        descriptors, _ = bitmap_directory.read_bitmap_directory(runtime, automatic, head, max_pages=1, max_ranges=1)
        sequence, intention = self.buffer(len(descriptors)), self.buffer(4029)
        self.write(sequence, descriptors)
        self.write(intention, b"x" * 4029)
        automatic_args = [automatic, sequence, root, node_id, int(NodeKind.BLOCK), 1, intention, 0, 4029,
                          9, long_limits["max_staged_pages"], 2]
        for index, replacement in ((1, automatic), (6, sequence), (11, 1), (10, -1), (7, 1), (8, 4030)):
            invalid = automatic_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 141, *invalid)[0], 0)
            self.assertEqual(self.contents(automatic, size), automatic_before)
        self.assertEqual(self.call(68, 141, *automatic_args), (0, 0))
        automatic_owner = {key: long_limits[key] for key in
                           ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")}
        self.assertEqual(get_rooted_bitmap_value(runtime, automatic, 2, node_id, **automatic_owner,
                                                 max_value_bytes=len(long_node)), long_node)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, automatic, **automatic_owner)[
            "ordinary_pages"], bitmap_directory.validate_rooted_bitmap_directory(runtime, long_clone, **automatic_owner)[
                "ordinary_pages"])
        automatic_limits = {key: value for key, value in long_limits.items()
                            if key not in ("max_edits", "max_edit_bytes")}
        large_updates = [{"op": "intention", "node": node_id, "value": "x" * 4029}]
        for reclaim, compact, operation in ((False, False, 142), (False, True, 143),
                                            (True, False, 144), (True, True, 145)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, clone, 0, target, 0, size), (0, 0))
            before_allocation = self.contents(target, size)
            options = dict(automatic_limits, max_operations=2, max_update_bytes=4029,
                           reclaim_replaced_inline=compact, reclaim_overflow=reclaim)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad, flag in ((large_updates, False), (large_updates, 1),
                                  (large_updates + [{"op": "activation", "node": 999, "value": 0}], True)):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                            runtime, target, bad, **options, allocate_overflow=flag)
                    self.assertEqual(self.contents(target, size), before_allocation)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                        runtime, target, large_updates, **options, allocate_overflow=True), {"updates": 1})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 2, node_id, **automatic_owner,
                                                     max_value_bytes=len(long_node)), long_node)
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **automatic_owner)[
                "ordinary_pages"], bitmap_directory.validate_rooted_bitmap_directory(
                    runtime, long_clone, **automatic_owner)["ordinary_pages"])
            if not reclaim:
                after_allocation = self.contents(target, size)
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                        runtime, target, [{"op": "activation", "node": node_id, "value": 0}],
                        **options, allocate_overflow=True)
                self.assertEqual(self.contents(target, size), after_allocation)
        repeated = [{"op": "intention", "node": node_id, "value": "end"},
                    {"op": "intention", "node": node_id, "value": "y" * 3990}]
        repeated_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, long_clone, 0, repeated_normal, 0, size), (0, 0))
        for update in repeated:
            stage_rooted_bitmap_graph_batch(
                runtime, repeated_normal, {"format": "gubid-graph-batch", "version": 1, "operations": [update]},
                **automatic_limits, max_operations=1, max_touched_rows=1, max_edits=1, max_edit_bytes=4022)
        for compact in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, long_clone, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                before_replacement = self.contents(target, size)
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                        runtime, target, repeated[1:], **automatic_limits, max_operations=1, max_update_bytes=3990,
                        reclaim_replaced_inline=compact, reclaim_overflow=True, allocate_overflow=True)
                self.assertEqual(self.contents(target, size), before_replacement)
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                    runtime, target, repeated, **automatic_limits, max_operations=2, max_update_bytes=3993,
                    reclaim_replaced_inline=compact, reclaim_overflow=True, allocate_overflow=True), {"updates": 2})
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 2, node_id, **automatic_owner,
                                                     max_value_bytes=len(long_node)),
                             get_rooted_bitmap_value(runtime, repeated_normal, 2, node_id, **automatic_owner,
                                                     max_value_bytes=len(long_node)))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **automatic_owner)[
                "ordinary_pages"], bitmap_directory.validate_rooted_bitmap_directory(
                    runtime, repeated_normal, **automatic_owner)["ordinary_pages"])
        overflow_before = self.contents(long_clone, size)
        args = native_edit_args.copy()
        args[0] = long_clone
        args[3] = packed_edits([(0, 2, node_id, b"")])
        self.assertNotEqual(self.call(68, 65, *args)[0], 0)
        self.assertEqual(self.contents(long_clone, size), overflow_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                    runtime, long_clone, [("delete", 2, node_id)], **long_limits)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                    runtime, long_clone, [{"op": "remove_node", "node": node_id}],
                    **{key: number for key, number in long_limits.items()
                       if key not in ("max_edits", "max_edit_bytes")}, max_operations=1)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                    runtime, long_clone, [{"op": "activation", "node": node_id, "value": 0}],
                    **{key: number for key, number in long_limits.items()
                       if key not in ("max_edits", "max_edit_bytes")}, max_operations=1, max_update_bytes=0)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                    runtime, long_clone, [{"op": "activation", "node": node_id, "value": 0}],
                    **{key: number for key, number in long_limits.items()
                       if key not in ("max_edits", "max_edit_bytes")}, max_operations=1, max_update_bytes=0,
                    reclaim_replaced_inline=True)
        self.assertEqual(self.contents(long_clone, size), overflow_before)
        node_limits = {key: number for key, number in long_limits.items()
                       if key not in ("max_edits", "max_edit_bytes")}
        short_updates = [{"op": "intention", "node": node_id, "value": "short"},
                         {"op": "activation", "node": node_id, "value": 0}]
        overflow_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, long_clone, 0, overflow_normal, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, overflow_normal, {"format": "gubid-graph-batch", "version": 1, "operations": short_updates},
            **node_limits, max_operations=2, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        ownership_limits = {key: node_limits[key] for key in
                            ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")}
        old_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, long_clone, **ownership_limits)[
            "ordinary_pages"]
        expected_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, overflow_normal,
                                                                             **ownership_limits)["ordinary_pages"]
        self.assertGreater(old_count, expected_count)
        raw_private, raw_directory, raw_totals = self.buffer(size), self.buffer(4096), self.buffer(16)
        self.assertEqual(self.call(6, 15, long_clone, 0, raw_private, 0, size), (0, 0))
        self.assertEqual(self.call(18, 4, raw_private, 1, raw_directory), (0, 1))
        head = self.call(70, 8, raw_directory)[1]
        descriptors, _ = bitmap_directory.read_bitmap_directory(runtime, raw_private, head, max_pages=1, max_ranges=1)
        raw_sequence, raw_source = self.buffer(len(descriptors)), self.buffer(37)
        self.write(raw_sequence, descriptors)
        self.write(raw_source, bitmap_directory._pack_node_updates(short_updates[:1], 1, 5))
        raw = [raw_private, raw_directory, 9, raw_source, 1, len(long_node), node_limits["max_staged_pages"],
               node_limits["max_records"], node_limits["max_total_bytes"], 4096 * 507, raw_totals, 5,
               raw_sequence, node_limits["max_owned_pages"]]
        for operation in (109, 110):
            for index, replacement in ((12, raw_source), (10, raw_directory), (3, raw_private)):
                invalid = raw.copy()
                invalid[index] = replacement
                self.assertNotEqual(self.call(68, operation, *invalid)[0], 0)
                self.assertEqual(self.contents(raw_private, size), overflow_before)
            invalid = raw.copy()
            invalid[13] = 1
            self.assertNotEqual(self.call(68, operation, *invalid)[0], 0)
            self.assertEqual(self.contents(long_clone, size), overflow_before)
            self.assertEqual(self.call(6, 15, long_clone, 0, raw_private, 0, size), (0, 0))
        for compact, operation in ((False, 109), (True, 110)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, long_clone, 0, target, 0, size), (0, 0))
            original = self.contents(target, size)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad, flag in (([{"op": "activation", "node": node_id, "value": 0}], True),
                                  (short_updates + [{"op": "activation", "node": 999, "value": 0}], True),
                                  (short_updates, 1)):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                            runtime, target, bad, **node_limits, max_operations=3, max_update_bytes=5,
                            reclaim_replaced_inline=compact, reclaim_overflow=flag)
                    self.assertEqual(self.contents(target, size), original)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                        runtime, target, short_updates, **node_limits, max_operations=2, max_update_bytes=5,
                        reclaim_replaced_inline=compact, reclaim_overflow=True), {"updates": 2})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 2, node_id, **ownership_limits,
                                                     max_value_bytes=len(long_node)),
                             get_rooted_bitmap_value(runtime, overflow_normal, 2, node_id, **ownership_limits,
                                                     max_value_bytes=len(long_node)))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **ownership_limits)[
                "ordinary_pages"], expected_count)
        self.assertEqual(self.contents(clone, size), staged)
        text_clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, text_clone, 0, size), (0, 0))
        text_id = node_id + 1
        _, _, text_node = encode_catalog_row(
            "raw_nodes", {"id": text_id, "kind": int(NodeKind.TEXT_CONSTANT), "intention": "", "activated": 1})
        _, _, text_record = encode_catalog_row("text_constants", {"node_id": text_id, "value": "x" * 4045})
        text_limits = batch_limits | {"max_owned_pages": 21, "max_value_bytes": len(text_record),
                                      "max_records": 4, "max_total_bytes": 5000, "max_edit_bytes": 5000}
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, text_clone, [("put", 2, text_id, text_node), ("put", 5, text_id, text_record)],
            **text_limits), [1, 1])
        self.assertEqual(self.contents(clone, size), staged)
        text_validation = validation | {"max_owned_pages": 21, "max_value_bytes": len(text_record),
                                        "max_records": 4, "max_total_bytes": 5000}
        text_before = self.contents(text_clone, size)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, text_clone, **text_validation),
                         validate_rooted_bitmap_catalog(runtime, text_clone, **text_validation))
        self.assertEqual(self.contents(text_clone, size), text_before)
        text_update = [{"op": "constant", "node": text_id, "value": "\u00e9"}]
        text_update_limits = {key: value for key, value in text_limits.items()
                              if key not in ("max_edits", "max_edit_bytes")}
        text_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, text_clone, 0, text_normal, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, text_normal, {"format": "gubid-graph-batch", "version": 1, "operations": text_update},
            **text_update_limits, max_operations=1, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        raw_private, raw_directory, raw_totals = self.buffer(size), self.buffer(4096), self.buffer(16)
        self.assertEqual(self.call(6, 15, text_clone, 0, raw_private, 0, size), (0, 0))
        self.assertEqual(self.call(18, 4, raw_private, 1, raw_directory), (0, 1))
        head = self.call(70, 8, raw_directory)[1]
        descriptors, _ = bitmap_directory.read_bitmap_directory(runtime, raw_private, head, max_pages=1, max_ranges=1)
        raw_sequence = self.buffer(len(descriptors))
        self.write(raw_sequence, descriptors)
        physical = b"".join(number.to_bytes(8, "little") for number in (5, text_id, 0, 0, 2)) + b"\xc3\xa9"
        logical = bitmap_directory._pack_constant_updates(text_update, 1, 18)
        for operation, packed in ((111, physical), (112, physical), (113, logical), (114, logical)):
            raw_source = self.buffer(len(packed))
            self.write(raw_source, packed)
            raw = [raw_private, raw_directory, 9, raw_source, 1, len(text_record),
                   text_update_limits["max_staged_pages"], 4, 5000, 4096 * 507, raw_totals, 18,
                   raw_sequence, text_update_limits["max_owned_pages"]]
            for index, replacement in ((12, raw_source), (10, raw_directory)):
                invalid = raw.copy()
                invalid[index] = replacement
                self.assertNotEqual(self.call(68, operation, *invalid)[0], 0)
                self.assertEqual(self.contents(raw_private, size), text_before)
            invalid = raw.copy()
            invalid[13] = 1
            self.assertNotEqual(self.call(68, operation, *invalid)[0], 0)
            self.assertEqual(self.contents(text_clone, size), text_before)
            self.assertEqual(self.call(6, 15, text_clone, 0, raw_private, 0, size), (0, 0))
        for compact in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, text_clone, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, target, text_update, **text_update_limits, max_operations=1, max_update_bytes=18,
                    reclaim_replaced_inline=compact, reclaim_overflow=True), {"updates": 1})
            owner = {key: text_update_limits[key] for key in
                     ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")}
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 5, text_id, **owner, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, text_normal, 5, text_id, **owner, max_value_bytes=100))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **owner),
                             bitmap_directory.validate_rooted_bitmap_directory(runtime, text_normal, **owner))
        automatic_constant = self.buffer(size)
        self.assertEqual(self.call(6, 15, text_normal, 0, automatic_constant, 0, size), (0, 0))
        before_constant = self.contents(automatic_constant, size)
        constant_directory = self.buffer(4096)
        self.assertEqual(self.call(18, 4, automatic_constant, 1, constant_directory), (0, 1))
        root = self.call(70, 4, constant_directory, 5)[1]
        head = self.call(70, 8, constant_directory)[1]
        descriptors, _ = bitmap_directory.read_bitmap_directory(
            runtime, automatic_constant, head, max_pages=1, max_ranges=1)
        sequence, constant_source = self.buffer(len(descriptors)), self.buffer(4045)
        self.write(sequence, descriptors)
        self.write(constant_source, b"x" * 4045)
        constant_args = [automatic_constant, sequence, root, text_id, 5, constant_source, 0, 4045, 9,
                         text_update_limits["max_staged_pages"], 2]
        for index, replacement in ((1, automatic_constant), (5, sequence), (6, 1), (7, 4046),
                                   (8, 8), (9, -1), (10, 1)):
            invalid = constant_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 146, *invalid)[0], 0)
            self.assertEqual(self.contents(automatic_constant, size), before_constant)
        self.assertEqual(self.call(68, 146, *constant_args), (0, 0))
        self.assertEqual(get_rooted_bitmap_value(runtime, automatic_constant, 5, text_id, **owner,
                                                 max_value_bytes=len(text_record)), text_record)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, automatic_constant, **owner),
                         bitmap_directory.validate_rooted_bitmap_directory(runtime, text_clone, **owner))
        large_constant = [{"op": "constant", "node": text_id, "value": "x" * 4045}]
        for reclaim, compact, operation in ((False, False, 151), (False, True, 152),
                                            (True, False, 153), (True, True, 154)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, text_normal, 0, target, 0, size), (0, 0))
            before_allocation = self.contents(target, size)
            options = dict(text_update_limits, max_operations=2, max_update_bytes=len(text_record) + 24,
                           reclaim_replaced_inline=compact, reclaim_overflow=reclaim)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad, flag in ((large_constant, False), (large_constant, 1),
                                  (large_constant + [{"op": "constant", "node": 999, "value": 1}], True)):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                            runtime, target, bad, **options, allocate_overflow=flag)
                    self.assertEqual(self.contents(target, size), before_allocation)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                        runtime, target, large_constant, **options, allocate_overflow=True), {"updates": 1})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 5, text_id, **owner,
                                                     max_value_bytes=len(text_record)), text_record)
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **owner),
                             bitmap_directory.validate_rooted_bitmap_directory(runtime, text_clone, **owner))
            if not reclaim:
                after_allocation = self.contents(target, size)
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                        runtime, target, text_update, **options, allocate_overflow=True)
                self.assertEqual(self.contents(target, size), after_allocation)
        large_properties = [{"op": "intention", "node": text_id, "value": "i" * 3977},
                            {"op": "constant", "node": text_id, "value": "c" * 3993}]
        allocation_limits = text_update_limits | {"max_owned_pages": 22, "max_total_bytes": 9000}
        property_reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, text_normal, 0, property_reference, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, property_reference, {"format": "gubid-graph-batch", "version": 1,
                                          "operations": large_properties},
            **allocation_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=9000)
        allocation_owner = {key: allocation_limits[key] for key in
                            ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")}
        for reclaim, compact, operation in ((False, False, 159), (False, True, 160),
                                            (True, False, 161), (True, True, 162)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, text_normal, 0, target, 0, size), (0, 0))
            before_properties = self.contents(target, size)
            options = dict(allocation_limits, max_operations=3, max_intention_bytes=3977,
                           max_constant_bytes=4009, reclaim_replaced_inline=compact, reclaim_overflow=reclaim)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad, flag in ((large_properties, False), (large_properties, 1),
                                  (large_properties + [{"op": "entry", "node": 999}], True)):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                            runtime, target, bad, **options, allocate_overflow=flag)
                    self.assertEqual(self.contents(target, size), before_properties)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                        runtime, target, large_properties, **options, allocate_overflow=True), {"updates": 2})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
            for table in (2, 5):
                self.assertEqual(get_rooted_bitmap_value(runtime, target, table, text_id, **allocation_owner,
                                                         max_value_bytes=4061),
                                 get_rooted_bitmap_value(runtime, property_reference, table, text_id,
                                                         **allocation_owner, max_value_bytes=4061))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **allocation_owner),
                             bitmap_directory.validate_rooted_bitmap_directory(
                                 runtime, property_reference, **allocation_owner))
            allocated = self.contents(target, size)
            shrink = [{"op": "intention", "node": text_id, "value": ""},
                      {"op": "constant", "node": text_id, "value": "\u00e9"}]
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                if not reclaim:
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                            runtime, target, shrink, **options, allocate_overflow=True)
                    self.assertEqual(self.contents(target, size), allocated)
                else:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                        runtime, target, shrink, **options, allocate_overflow=True), {"updates": 2})
                    for table in (2, 5):
                        self.assertEqual(get_rooted_bitmap_value(runtime, target, table, text_id, **allocation_owner,
                                                                 max_value_bytes=4061),
                                         get_rooted_bitmap_value(runtime, text_normal, table, text_id,
                                                                 **allocation_owner, max_value_bytes=4061))
        repeated_constants = text_update + large_constant
        for compact in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, text_clone, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, target, repeated_constants, **text_update_limits, max_operations=2,
                    max_update_bytes=18 + len(text_record), reclaim_replaced_inline=compact,
                    reclaim_overflow=True, allocate_overflow=True), {"updates": 2})
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 5, text_id, **owner,
                                                     max_value_bytes=len(text_record)), text_record)
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **owner),
                             bitmap_directory.validate_rooted_bitmap_directory(runtime, text_clone, **owner))
        property_seed, property_normal = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, text_normal, 0, property_seed, 0, size), (0, 0))
        property_limits = text_update_limits | {"max_owned_pages": 22}
        short_text = get_rooted_bitmap_value(runtime, text_normal, 5, text_id,
                                              **(limits | {"max_owned_pages": 22}), max_value_bytes=100)
        inserted, pages = bitmap_directory.stage_rooted_bitmap_overflow_auto(
            runtime, property_seed, 5, text_id, short_text, **(edit_limits | {"max_owned_pages": 22}),
            max_value_bytes=len(text_record))
        self.assertEqual((inserted, len(pages)), (0, 1))
        inserted, pages = bitmap_directory.stage_rooted_bitmap_overflow_auto(
            runtime, property_seed, 2, text_id, text_node, **(edit_limits | {"max_owned_pages": 22}),
            max_value_bytes=len(text_record))
        self.assertEqual((inserted, len(pages)), (0, 1))
        removal_reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, property_seed, 0, removal_reference, 0, size), (0, 0))
        overflow_removals = [{"op": "remove_node", "node": text_id}]
        stage_rooted_bitmap_graph_batch(
            runtime, removal_reference, {"format": "gubid-graph-batch", "version": 1,
                                         "operations": overflow_removals},
            **property_limits, max_operations=1, max_touched_rows=4, max_edits=4, max_edit_bytes=0)
        removal_owner = {key: property_limits[key] for key in
                         ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")}
        property_seed_before_removal = self.contents(property_seed, size)
        raw_private, raw_directory, raw_totals, raw_summary = (
            self.buffer(size), self.buffer(4096), self.buffer(16), self.buffer(16))
        self.assertEqual(self.call(6, 15, property_seed, 0, raw_private, 0, size), (0, 0))
        self.assertEqual(self.call(18, 4, raw_private, 1, raw_directory), (0, 1))
        head = self.call(70, 8, raw_directory)[1]
        descriptors, _ = bitmap_directory.read_bitmap_directory(runtime, raw_private, head, max_pages=1, max_ranges=1)
        raw_sequence = self.buffer(len(descriptors))
        self.write(raw_sequence, descriptors)
        packed_removal = bitmap_directory._pack_graph_removals(overflow_removals, 1)
        raw_source = self.buffer(len(packed_removal))
        self.write(raw_source, packed_removal)
        raw = [raw_private, raw_directory, 9, raw_source, 1, len(text_record),
               property_limits["max_staged_pages"], 4, 5000, 4096 * 507, raw_totals, raw_summary,
               raw_sequence, 0]
        invalid = raw.copy()
        invalid[12] = raw_source
        self.assertNotEqual(self.call(68, 209, *invalid)[0], 0)
        self.assertEqual(self.contents(raw_private, size), property_seed_before_removal)
        self.assertNotEqual(self.call(68, 209, *raw)[0], 0)
        self.assertEqual(self.contents(property_seed, size), property_seed_before_removal)
        for physical in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, property_seed, 0, target, 0, size), (0, 0))
            removal_before = self.contents(target, size)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for flag in (False, 1):
                    with self.assertRaises(ValueError):
                        if physical:
                            bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                                runtime, target, [("delete", 2, text_id), ("delete", 5, text_id)],
                                **property_limits, max_edits=2, max_edit_bytes=0, reclaim_overflow=flag)
                        else:
                            bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                                runtime, target, overflow_removals, **property_limits,
                                max_operations=2, reclaim_overflow=flag)
                    self.assertEqual(self.contents(target, size), removal_before)
                if physical:
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                            runtime, target, [("put", 5, text_id, short_text)], **property_limits,
                            max_edits=1, max_edit_bytes=len(short_text), reclaim_overflow=True)
                    self.assertEqual(self.contents(target, size), removal_before)
                    result = bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                        runtime, target, [("delete", 2, text_id), ("delete", 5, text_id)],
                        **property_limits, max_edits=2, max_edit_bytes=0, reclaim_overflow=True)
                    self.assertEqual(result, [1, 1])
                else:
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                            runtime, target, overflow_removals + [{"op": "remove_node", "node": 9999999}],
                            **property_limits, max_operations=2, reclaim_overflow=True)
                    self.assertEqual(self.contents(target, size), removal_before)
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                        runtime, target, overflow_removals, **property_limits, max_operations=2,
                        reclaim_overflow=True), {"nodes": 1, "edges": 0, "bindings": 0})
            scan = dict(max_value_bytes=len(text_record), max_records=4, max_total_bytes=5000)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, removal_reference, range(1, 10), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 10), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **removal_owner),
                             bitmap_directory.validate_rooted_bitmap_directory(runtime, removal_reference, **removal_owner))
        self.assertEqual(self.call(6, 15, property_seed, 0, property_normal, 0, size), (0, 0))
        mixed = [{"op": "constant", "node": text_id, "value": "fresh"},
                 {"op": "activation", "node": text_id, "value": 0},
                 {"op": "intention", "node": text_id, "value": "short"},
                 {"op": "library_id", "value": 2}]
        stage_rooted_bitmap_graph_batch(
            runtime, property_normal, {"format": "gubid-graph-batch", "version": 1, "operations": mixed},
            **property_limits, max_operations=4, max_touched_rows=3, max_edits=3, max_edit_bytes=100)
        owner = {key: property_limits[key] for key in
                 ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")}
        old_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, property_seed, **owner)["ordinary_pages"]
        expected_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, property_normal, **owner)[
            "ordinary_pages"]
        self.assertGreaterEqual(old_count - expected_count, 2)
        for compact, operation in ((False, 117), (True, 118)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, property_seed, 0, target, 0, size), (0, 0))
            property_before = self.contents(target, size)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad, flag, maximum in ((mixed, False, 21), (mixed, 1, 21), (mixed, True, 20),
                                           (mixed + [{"op": "entry", "node": 999}], True, 21)):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                            runtime, target, bad, **property_limits, max_operations=5, max_intention_bytes=5,
                            max_constant_bytes=maximum, reclaim_replaced_inline=compact, reclaim_overflow=flag)
                    self.assertEqual(self.contents(target, size), property_before)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                        runtime, target, mixed, **property_limits, max_operations=4, max_intention_bytes=5,
                        max_constant_bytes=21, reclaim_replaced_inline=compact, reclaim_overflow=True), {"updates": 4})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
            scan = dict(max_value_bytes=len(text_record), max_records=4, max_total_bytes=5000)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, property_normal, range(1, 10), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 10), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **owner)[
                "ordinary_pages"], expected_count)
        graph_seed, graph_normal = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, property_seed, 0, graph_seed, 0, size), (0, 0))
        graph_limits = property_limits | {"max_records": 5, "max_total_bytes": 5100}
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, graph_seed, [{"op": "edge", "id": -1, "source": 0, "target": text_id,
                                       "kind": 1, "position": 0}], **graph_limits, max_operations=1)
        self.assertEqual(self.call(6, 15, graph_seed, 0, graph_normal, 0, size), (0, 0))
        graph_updates = mixed + [{"op": "update_edge", "id": -1, "position": 1}]
        stage_rooted_bitmap_graph_batch(
            runtime, graph_normal, {"format": "gubid-graph-batch", "version": 1, "operations": graph_updates},
            **graph_limits, max_operations=5, max_touched_rows=4, max_edits=4, max_edit_bytes=200)
        graph_owner = {key: graph_limits[key] for key in
                       ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")}
        expected_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, graph_normal, **graph_owner)[
            "ordinary_pages"]
        for auto, compact, operation in ((False, False, 121), (False, True, 122),
                                         (True, False, 123), (True, True, 124)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, graph_seed, 0, target, 0, size), (0, 0))
            graph_before = self.contents(target, size)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad, flag, maximum in ((graph_updates, False, 5), (graph_updates, 1, 5),
                                           (mixed + [{"op": "update_edge", "id": 999, "position": 1}], True, 5)):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                            runtime, target, bad, **graph_limits, max_operations=5, max_intention_bytes=5,
                            max_constant_bytes=21, auto_compact_updates=auto, max_compactions=maximum,
                            reclaim_replaced_inline=compact, reclaim_overflow=flag)
                    self.assertEqual(self.contents(target, size), graph_before)
                if auto:
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                            runtime, target, graph_updates, **graph_limits, max_operations=5, max_intention_bytes=5,
                            max_constant_bytes=21, auto_compact_updates=True, max_compactions=4,
                            reclaim_replaced_inline=compact, reclaim_overflow=True)
                    self.assertEqual(self.contents(target, size), graph_before)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                        runtime, target, graph_updates, **graph_limits, max_operations=5, max_intention_bytes=5,
                        max_constant_bytes=21, auto_compact_updates=auto, max_compactions=5,
                        reclaim_replaced_inline=compact, reclaim_overflow=True), {"updates": 5})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
            scan = dict(max_value_bytes=len(text_record), max_records=5, max_total_bytes=5100)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, graph_normal, range(1, 10), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 10), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **graph_owner)[
                "ordinary_pages"], expected_count)
        graph_allocation_limits = allocation_limits | {"max_records": 5}
        graph_allocation_seed, graph_allocation_reference = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, text_normal, 0, graph_allocation_seed, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, graph_allocation_seed, [{"op": "edge", "id": -1, "source": 0, "target": text_id,
                                                  "kind": 1, "position": 0}],
                **graph_allocation_limits, max_operations=1)
        self.assertEqual(self.call(6, 15, graph_allocation_seed, 0, graph_allocation_reference, 0, size), (0, 0))
        graph_allocation_updates = large_properties + [{"op": "update_edge", "id": -1, "position": 1}]
        stage_rooted_bitmap_graph_batch(
            runtime, graph_allocation_reference,
            {"format": "gubid-graph-batch", "version": 1, "operations": graph_allocation_updates},
            **graph_allocation_limits, max_operations=3, max_touched_rows=3, max_edits=3, max_edit_bytes=9000)
        for auto in (False, True):
            for reclaim in (False, True):
                for compact in (False, True):
                    target = self.buffer(size)
                    self.assertEqual(self.call(6, 15, graph_allocation_seed, 0, target, 0, size), (0, 0))
                    graph_allocation_before = self.contents(target, size)
                    options = dict(graph_allocation_limits, max_operations=3, max_intention_bytes=3977,
                                   max_constant_bytes=4009, auto_compact_updates=auto, max_compactions=3,
                                   reclaim_replaced_inline=compact, reclaim_overflow=reclaim)
                    with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                        for bad, flag in ((graph_allocation_updates, False), (graph_allocation_updates, 1),
                                          (large_properties + [{"op": "update_edge", "id": 999,
                                                                "position": 1}], True)):
                            with self.assertRaises(ValueError):
                                bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                                    runtime, target, bad, **options, allocate_overflow=flag)
                            self.assertEqual(self.contents(target, size), graph_allocation_before)
                        if auto:
                            with self.assertRaises(ValueError):
                                bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                                    runtime, target, graph_allocation_updates, **(options | {"max_compactions": 2}),
                                    allocate_overflow=True)
                            self.assertEqual(self.contents(target, size), graph_allocation_before)
                        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                                runtime, target, graph_allocation_updates, **options, allocate_overflow=True),
                                {"updates": 3})
                        operation = 167 + 4 * auto + 2 * reclaim + compact
                        self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
                    for table, key in ((2, text_id), (5, text_id), (8, 2)):
                        self.assertEqual(get_rooted_bitmap_value(runtime, target, table, key, **allocation_owner,
                                                                 max_value_bytes=4061),
                                         get_rooted_bitmap_value(runtime, graph_allocation_reference, table, key,
                                                                 **allocation_owner, max_value_bytes=4061))
                    self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(
                        runtime, target, **allocation_owner), bitmap_directory.validate_rooted_bitmap_directory(
                            runtime, graph_allocation_reference, **allocation_owner))
        phase_allocation_reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, graph_allocation_reference, 0, phase_allocation_reference, 0, size), (0, 0))
        allocation_removals = [{"op": "remove_edge", "id": -1}]
        stage_rooted_bitmap_graph_batch(
            runtime, phase_allocation_reference,
            {"format": "gubid-graph-batch", "version": 1, "operations": allocation_removals},
            **graph_allocation_limits, max_operations=1, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        for auto in (False, True):
            for reclaim in (False, True):
                for compact in (False, True):
                    target = self.buffer(size)
                    self.assertEqual(self.call(6, 15, graph_allocation_seed, 0, target, 0, size), (0, 0))
                    phase_allocation_before = self.contents(target, size)
                    options = dict(graph_allocation_limits, max_operations=5, max_intention_bytes=3977,
                                   max_constant_bytes=4009, auto_compact_updates=auto, max_compactions=3,
                                   reclaim_replaced_inline=compact, reclaim_overflow=reclaim)
                    with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                        for bad_removals, flag in ((allocation_removals, False), (allocation_removals, 1),
                                                   ([{"op": "remove_edge", "id": 999}], True),
                                                   (allocation_removals + [{"op": "remove_node",
                                                                            "node": text_id}], True)):
                            with self.assertRaises(ValueError):
                                bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                                    runtime, target, graph_allocation_updates, bad_removals,
                                    **options, allocate_overflow=flag)
                            self.assertEqual(self.contents(target, size), phase_allocation_before)
                        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                            self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                                runtime, target, graph_allocation_updates, allocation_removals,
                                **options, allocate_overflow=True),
                                {"updates": 3, "nodes": 0, "edges": 1, "bindings": 0})
                        operation = 175 + 4 * auto + 2 * reclaim + compact
                        self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
                    for table in (2, 5):
                        self.assertEqual(get_rooted_bitmap_value(runtime, target, table, text_id, **allocation_owner,
                                                                 max_value_bytes=4061),
                                         get_rooted_bitmap_value(runtime, phase_allocation_reference, table, text_id,
                                                                 **allocation_owner, max_value_bytes=4061))
                    self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(
                        runtime, target, **allocation_owner), bitmap_directory.validate_rooted_bitmap_directory(
                            runtime, phase_allocation_reference, **allocation_owner))
        removed_overflow = allocation_removals + [{"op": "remove_node", "node": text_id}]
        for auto in (False, True):
            for allocate in (False, True):
                for reclaim in (False, True):
                    for compact in (False, True):
                        target = self.buffer(size)
                        seed = graph_allocation_seed if allocate else graph_seed
                        updates = graph_allocation_updates if allocate else [
                            {"op": "update_edge", "id": -1, "position": 1}]
                        self.assertEqual(self.call(6, 15, seed, 0, target, 0, size), (0, 0))
                        removed_phase_before = self.contents(target, size)
                        options = dict(graph_allocation_limits, max_operations=5, max_intention_bytes=3977,
                                       max_constant_bytes=4009, auto_compact_updates=auto, max_compactions=3,
                                       reclaim_replaced_inline=compact, reclaim_overflow=reclaim,
                                       allocate_overflow=allocate)
                        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                            if not reclaim and not compact:
                                for flag in (False, 1):
                                    with self.assertRaises(ValueError):
                                        bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                                            runtime, target, updates, removed_overflow, **options,
                                            reclaim_removed_overflow=flag)
                                    self.assertEqual(self.contents(target, size), removed_phase_before)
                                with self.assertRaises(ValueError):
                                    bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                                        runtime, target, updates,
                                        [{"op": "remove_edge", "id": 999}, removed_overflow[1]], **options,
                                        reclaim_removed_overflow=True)
                                self.assertEqual(self.contents(target, size), removed_phase_before)
                            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                                self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                                    runtime, target, updates, removed_overflow, **options,
                                    reclaim_removed_overflow=True),
                                    {"updates": len(updates), "nodes": 1, "edges": 1, "bindings": 0})
                            operation = 210 + 8 * auto + 4 * allocate + 2 * reclaim + compact
                            self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
                        scan = dict(max_value_bytes=len(text_record), max_records=4, max_total_bytes=5000)
                        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                                runtime, target, range(1, 10), **scan)) as a, \
                             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                                runtime, removal_reference, range(1, 10), **scan)) as b:
                            self.assertEqual(list(a), list(b))
                        self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(
                            runtime, target, **allocation_owner), bitmap_directory.validate_rooted_bitmap_directory(
                                runtime, removal_reference, **allocation_owner))
        allocation_creations = [{"op": "edge", "id": -1, "source": 0, "target": text_id,
                                 "kind": 1, "position": 0}]
        for allocate in (False, True):
            for reclaim in (False, True):
                for compact in (False, True):
                    target = self.buffer(size)
                    seed = text_normal if allocate else property_seed
                    updates = graph_allocation_updates if allocate else [
                        {"op": "update_edge", "id": -1, "position": 1}]
                    self.assertEqual(self.call(6, 15, seed, 0, target, 0, size), (0, 0))
                    three_phase_removal_before = self.contents(target, size)
                    options = dict(graph_allocation_limits, max_operations=6, max_intention_bytes=3977,
                                   max_constant_bytes=4009, reclaim_replaced_inline=compact,
                                   reclaim_overflow=reclaim, allocate_overflow=allocate)
                    with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                        if not reclaim and not compact:
                            for flag, extra in ((False, {}), (1, {})):
                                with self.assertRaises(ValueError):
                                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                        runtime, target, allocation_creations, updates, removed_overflow,
                                        **options, reclaim_removed_overflow=flag, **extra)
                                self.assertEqual(self.contents(target, size), three_phase_removal_before)
                            with self.assertRaises(ValueError):
                                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                    runtime, target, allocation_creations, updates,
                                    [{"op": "remove_edge", "id": 999}, removed_overflow[1]], **options,
                                    reclaim_removed_overflow=True)
                            self.assertEqual(self.contents(target, size), three_phase_removal_before)
                        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                runtime, target, allocation_creations, updates, removed_overflow, **options,
                                reclaim_removed_overflow=True),
                                {"created_nodes": 0, "created_edges": 1, "updates": len(updates),
                                 "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
                        operation = 234 + 4 * allocate + 2 * reclaim + compact
                        self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
                    scan = dict(max_value_bytes=len(text_record), max_records=4, max_total_bytes=5000)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, target, range(1, 10), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, removal_reference, range(1, 10), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                    self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(
                        runtime, target, **allocation_owner), bitmap_directory.validate_rooted_bitmap_directory(
                            runtime, removal_reference, **allocation_owner))
        removed_compaction_modes = (
            ({"compactions": [(2, text_id)], "max_compactions": 1}, 242),
            ({"auto_compact_creations": True, "max_compactions": 1}, 243),
            ({"auto_compact_creations": True, "max_compactions": 1,
              "auto_compact_updates": True, "max_update_compactions": 3}, 244),
            ({"compactions": [(2, text_id)], "max_compactions": 1,
              "auto_compact_updates": True, "max_update_compactions": 3}, 245),
            ({"auto_compact_updates": True, "max_update_compactions": 3}, 245),
        )
        raw_dispatch = self.buffer(size)
        self.assertEqual(self.call(6, 15, property_seed, 0, raw_dispatch, 0, size), (0, 0))
        dispatch_directory, dispatch_totals, dispatch_summary = self.buffer(4096), self.buffer(16), self.buffer(16)
        self.assertEqual(self.call(18, 4, raw_dispatch, 1, dispatch_directory), (0, 1))
        head = self.call(70, 8, dispatch_directory)[1]
        descriptors, _ = bitmap_directory.read_bitmap_directory(runtime, raw_dispatch, head, max_pages=1, max_ranges=1)
        dispatch_sequence = self.buffer(len(descriptors))
        self.write(dispatch_sequence, descriptors)
        raw = [raw_dispatch, dispatch_directory, 9, self.buffer(0), self.buffer(0), self.buffer(0), self.buffer(0),
               0, 0, len(text_record), graph_allocation_limits["max_staged_pages"], 5, 9000, 4096 * 507,
               dispatch_totals, dispatch_summary, 0, 0, dispatch_sequence, 22, 0, 0, 0]
        dispatch_before = self.contents(raw_dispatch, size)
        for index in (20, 21, 22):
            for flag_value in (-1, 2):
                invalid = raw.copy()
                invalid[index] = flag_value
                self.assertNotEqual(self.call(68, 242, *invalid)[0], 0)
                self.assertEqual(self.contents(raw_dispatch, size), dispatch_before)
        invalid = raw.copy()
        invalid[18] = raw[4]
        self.assertNotEqual(self.call(68, 242, *invalid)[0], 0)
        self.assertEqual(self.contents(raw_dispatch, size), dispatch_before)
        for mode, operation in removed_compaction_modes:
            for allocate in (False, True):
                for reclaim in (False, True):
                    for compact in (False, True):
                        target = self.buffer(size)
                        seed = text_normal if allocate else property_seed
                        updates = graph_allocation_updates if allocate else [
                            {"op": "update_edge", "id": -1, "position": 1}]
                        self.assertEqual(self.call(6, 15, seed, 0, target, 0, size), (0, 0))
                        removed_compact_before = self.contents(target, size)
                        options = dict(graph_allocation_limits, max_operations=6, max_intention_bytes=3977,
                                       max_constant_bytes=4009, reclaim_replaced_inline=compact,
                                       reclaim_overflow=reclaim, allocate_overflow=allocate,
                                       reclaim_removed_overflow=True, **mode)
                        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                            if not reclaim and not compact:
                                if mode.get("auto_compact_creations"):
                                    with self.assertRaises(ValueError):
                                        bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                            runtime, target, allocation_creations, updates, removed_overflow,
                                            **(options | {"max_compactions": 0}))
                                    self.assertEqual(self.contents(target, size), removed_compact_before)
                                if mode.get("auto_compact_updates"):
                                    with self.assertRaises(ValueError):
                                        bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                            runtime, target, allocation_creations, updates, removed_overflow,
                                            **(options | {"max_update_compactions": 0}))
                                    self.assertEqual(self.contents(target, size), removed_compact_before)
                            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                    runtime, target, allocation_creations, updates, removed_overflow, **options),
                                    {"created_nodes": 0, "created_edges": 1, "updates": len(updates),
                                     "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
                            self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
                        scan = dict(max_value_bytes=len(text_record), max_records=4, max_total_bytes=5000)
                        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                                runtime, target, range(1, 10), **scan)) as a, \
                             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                                runtime, removal_reference, range(1, 10), **scan)) as b:
                            self.assertEqual(list(a), list(b))
                        self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(
                            runtime, target, **allocation_owner), bitmap_directory.validate_rooted_bitmap_directory(
                                runtime, removal_reference, **allocation_owner))
        for reclaim in (False, True):
            for compact in (False, True):
                target = self.buffer(size)
                self.assertEqual(self.call(6, 15, text_normal, 0, target, 0, size), (0, 0))
                three_phase_before = self.contents(target, size)
                options = dict(graph_allocation_limits, max_operations=6, max_intention_bytes=3977,
                               max_constant_bytes=4009, reclaim_replaced_inline=compact, reclaim_overflow=reclaim)
                with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                    for bad_removals, flag, extra in (
                            (allocation_removals, False, {}), (allocation_removals, 1, {}),
                            ([{"op": "remove_edge", "id": 999}], True, {}),
                            (allocation_removals + [{"op": "remove_node", "node": text_id}], True, {})):
                        with self.assertRaises(ValueError):
                            bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                runtime, target, allocation_creations, graph_allocation_updates, bad_removals,
                                **options, allocate_overflow=flag, **extra)
                        self.assertEqual(self.contents(target, size), three_phase_before)
                    with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                            runtime, target, allocation_creations, graph_allocation_updates, allocation_removals,
                            **options, allocate_overflow=True),
                            {"created_nodes": 0, "created_edges": 1, "updates": 3,
                             "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
                    operation = 187 + 2 * reclaim + compact
                    self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
                for table in (2, 5):
                    self.assertEqual(get_rooted_bitmap_value(runtime, target, table, text_id, **allocation_owner,
                                                             max_value_bytes=4061),
                                     get_rooted_bitmap_value(runtime, phase_allocation_reference, table, text_id,
                                                             **allocation_owner, max_value_bytes=4061))
                self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(
                    runtime, target, **allocation_owner), bitmap_directory.validate_rooted_bitmap_directory(
                        runtime, phase_allocation_reference, **allocation_owner))
        allocation_compaction_modes = (
            ({"compactions": [(2, text_id)], "max_compactions": 1}, 191),
            ({"auto_compact_creations": True, "max_compactions": 1}, 195),
            ({"auto_compact_creations": True, "max_compactions": 1,
              "auto_compact_updates": True, "max_update_compactions": 3}, 199),
            ({"compactions": [(2, text_id)], "max_compactions": 1,
              "auto_compact_updates": True, "max_update_compactions": 3}, 203),
            ({"auto_compact_updates": True, "max_update_compactions": 3}, 203),
        )
        for mode, base_operation in allocation_compaction_modes:
            for reclaim in (False, True):
                for compact in (False, True):
                    target = self.buffer(size)
                    self.assertEqual(self.call(6, 15, text_normal, 0, target, 0, size), (0, 0))
                    compact_allocation_before = self.contents(target, size)
                    options = dict(graph_allocation_limits, max_operations=5, max_intention_bytes=3977,
                                   max_constant_bytes=4009, reclaim_replaced_inline=compact,
                                   reclaim_overflow=reclaim, allocate_overflow=True, **mode)
                    with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                        if mode.get("auto_compact_creations"):
                            with self.assertRaises(ValueError):
                                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                    runtime, target, allocation_creations, graph_allocation_updates,
                                    allocation_removals, **(options | {"max_compactions": 0}))
                            self.assertEqual(self.contents(target, size), compact_allocation_before)
                        if mode.get("auto_compact_updates"):
                            with self.assertRaises(ValueError):
                                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                    runtime, target, allocation_creations, graph_allocation_updates,
                                    allocation_removals, **(options | {"max_update_compactions": 2}))
                            self.assertEqual(self.contents(target, size), compact_allocation_before)
                        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                runtime, target, allocation_creations, graph_allocation_updates, allocation_removals,
                                **options), {"created_nodes": 0, "created_edges": 1, "updates": 3,
                                             "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
                        operation = base_operation + 2 * reclaim + compact
                        self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
                    for table in (2, 5):
                        self.assertEqual(get_rooted_bitmap_value(runtime, target, table, text_id, **allocation_owner,
                                                                 max_value_bytes=4061),
                                         get_rooted_bitmap_value(runtime, phase_allocation_reference, table, text_id,
                                                                 **allocation_owner, max_value_bytes=4061))
                    self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(
                        runtime, target, **allocation_owner), bitmap_directory.validate_rooted_bitmap_directory(
                            runtime, phase_allocation_reference, **allocation_owner))
        phased_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, graph_normal, 0, phased_normal, 0, size), (0, 0))
        removals = [{"op": "remove_edge", "id": -1}]
        stage_rooted_bitmap_graph_batch(
            runtime, phased_normal, {"format": "gubid-graph-batch", "version": 1, "operations": removals},
            **graph_limits, max_operations=1, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        phased_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, phased_normal, **graph_owner)[
            "ordinary_pages"]
        for auto, compact, operation in ((False, False, 125), (False, True, 126),
                                         (True, False, 127), (True, True, 128)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, graph_seed, 0, target, 0, size), (0, 0))
            phased_before = self.contents(target, size)
            options = dict(graph_limits, max_operations=6, max_intention_bytes=5, max_constant_bytes=21,
                           auto_compact_updates=auto, max_compactions=5, reclaim_replaced_inline=compact)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad_removals, flag in ((removals, False), (removals, 1),
                                           ([{"op": "remove_edge", "id": 999}], True)):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                            runtime, target, graph_updates, bad_removals, **options, reclaim_overflow=flag)
                    self.assertEqual(self.contents(target, size), phased_before)
                if auto:
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                            runtime, target, graph_updates, removals, **(options | {"max_compactions": 4}),
                            reclaim_overflow=True)
                    self.assertEqual(self.contents(target, size), phased_before)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                        runtime, target, graph_updates, removals, **options, reclaim_overflow=True),
                        {"updates": 5, "nodes": 0, "edges": 1, "bindings": 0})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
            scan = dict(max_value_bytes=len(text_record), max_records=5, max_total_bytes=5100)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, phased_normal, range(1, 10), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 10), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **graph_owner)[
                "ordinary_pages"], phased_count)
        creations = [{"op": "edge", "id": -2, "source": 0, "target": text_id, "kind": 1, "position": 2}]
        creation_limits = graph_limits | {"max_records": 6, "max_total_bytes": 5200}
        creation_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, graph_seed, 0, creation_normal, 0, size), (0, 0))
        bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
            runtime, creation_normal, creations, **creation_limits, max_operations=1)
        for ops in (graph_updates, removals):
            stage_rooted_bitmap_graph_batch(
                runtime, creation_normal, {"format": "gubid-graph-batch", "version": 1, "operations": ops},
                **creation_limits, max_operations=5, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
        creation_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, creation_normal, **graph_owner)[
            "ordinary_pages"]
        compaction_modes = (
            ({}, 131),
            ({"compactions": [(2, text_id)], "max_compactions": 1}, 133),
            ({"auto_compact_creations": True, "max_compactions": 1}, 135),
            ({"auto_compact_creations": True, "max_compactions": 1,
              "auto_compact_updates": True, "max_update_compactions": 5}, 137),
            ({"auto_compact_updates": True, "max_update_compactions": 5}, 139),
            ({"compactions": [(2, text_id)], "max_compactions": 1,
              "auto_compact_updates": True, "max_update_compactions": 5}, 139),
        )
        for (mode, base_operation), compact in product(compaction_modes, (False, True)):
            operation = base_operation + int(compact)
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, graph_seed, 0, target, 0, size), (0, 0))
            creation_before = self.contents(target, size)
            options = dict(creation_limits, max_operations=7, max_intention_bytes=5, max_constant_bytes=21,
                           reclaim_replaced_inline=compact, **mode)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                for bad_removals, flag, extra in (
                        (removals, False, {}), (removals, 1, {}),
                        ([{"op": "remove_edge", "id": 999}], True, {})):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                            runtime, target, creations, graph_updates, bad_removals,
                            **options, reclaim_overflow=flag, **extra)
                    self.assertEqual(self.contents(target, size), creation_before)
                if mode.get("auto_compact_updates"):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                            runtime, target, creations, graph_updates, removals,
                            **(options | {"max_update_compactions": 4}), reclaim_overflow=True)
                    self.assertEqual(self.contents(target, size), creation_before)
                if mode.get("auto_compact_creations"):
                    with self.assertRaises(ValueError):
                        bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                            runtime, target, creations, graph_updates, removals,
                            **(options | {"max_compactions": 0}), reclaim_overflow=True)
                    self.assertEqual(self.contents(target, size), creation_before)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, target, creations, graph_updates, removals, **options, reclaim_overflow=True),
                        {"created_nodes": 0, "created_edges": 1, "updates": 5,
                         "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
                self.assertEqual(sum(call.args[1:3] == (68, operation) for call in native.call_args_list), 1)
            scan = dict(max_value_bytes=len(text_record), max_records=6, max_total_bytes=5200)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, creation_normal, range(1, 10), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 10), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **graph_owner)[
                "ordinary_pages"], creation_count)
        large_footprint = [text_clone, 12, 9, 5, 1, len(text_record),
                           *(self.buffer() for _ in range(3)), len(text_record), totals, 56]
        self.assertEqual(self.call(68, 28, *large_footprint), (0, 1))
        self.assertEqual(self.contents(totals, 16),
                         len(text_record).to_bytes(8, "little") + (56).to_bytes(8, "little"))
        large_footprint[11] = 55
        self.assertNotEqual(self.call(68, 28, *large_footprint)[0], 0)
        self.assertEqual(self.contents(text_clone, size), text_before)
        threshold_set = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, threshold_set, 0, size), (0, 0))
        for length, expected_cost in ((4008, 4064), (4009, 56)):
            _, _, threshold_record = encode_catalog_row(
                "text_constants", {"node_id": text_id, "value": "x" * (length - 16)})
            if length == 4008:
                self.assertEqual(stage_rooted_bitmap_inline(runtime, threshold_set, 5, text_id, threshold_record,
                                                            **edit_limits, max_value_bytes=length), 1)
            else:
                self.assertEqual(stage_rooted_bitmap_overflow(
                    runtime, threshold_set, 5, text_id, threshold_record, (22,),
                    **(edit_limits | {"max_owned_pages": 20}), max_value_bytes=length), 0)
            threshold_args = [threshold_set, 12, 9, 5, 1, length,
                              *(self.buffer() for _ in range(3)), length, totals, expected_cost]
            self.assertEqual(self.call(68, 28, *threshold_args), (0, 1))
            self.assertEqual(self.contents(totals, 16),
                             length.to_bytes(8, "little") + expected_cost.to_bytes(8, "little"))
            threshold_args[11] -= 1
            self.assertNotEqual(self.call(68, 28, *threshold_args)[0], 0)
        invalid_text = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, invalid_text, 0, size), (0, 0))
        invalid_node = node[:24] + (1).to_bytes(8, "little") + b"\xff"
        self.assertEqual(stage_rooted_bitmap_inline(runtime, invalid_text, 2, node_id, invalid_node,
                                                     **edit_limits, max_value_bytes=100), 0)
        invalid_before = self.contents(invalid_text, size)
        for validator in (validate_rooted_bitmap_catalog, bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft):
            with self.assertRaises(ValueError):
                validator(runtime, invalid_text, **(validation | {"max_records": 2, "max_total_bytes": 100}))
            self.assertEqual(self.contents(invalid_text, size), invalid_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_catalog_edits_gubid_draft(
                    runtime, invalid_text, [], **batch_limits)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                    runtime, invalid_text, [], **batch_limits)
        self.assertEqual(self.contents(invalid_text, size), invalid_before)
        _, _, bytes_node = encode_catalog_row(
            "raw_nodes", {"id": node_id, "kind": int(NodeKind.BYTES_CONSTANT), "intention": "", "activated": 1},
            table_count=10)
        for invalid, overrides in (([("delete", 2, node_id)], {}),
                                   (edits, {"max_edits": 1}),
                                   (edits, {"max_edit_bytes": 1}),
                                   ([("put", 1, 1, b"bad")], {}),
                                   ([("put", 1, 1, b"")], {}),
                                   ([("put", 2, node_id, bytes_node)], {}),
                                   ([("put", 1, 1, bytearray(metadata))], {}),
                                   ([("delete", 9, 3)], {})):
            with self.assertRaises(ValueError):
                stage_rooted_bitmap_catalog_edits(runtime, clone, invalid, **(batch_limits | overrides))
            self.assertEqual(self.contents(clone, size), staged)
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, clone, [("put", 1, 1, metadata), ("delete", 2, node_id)], **batch_limits), [0, 1])
        self.assertEqual(validate_rooted_bitmap_catalog(runtime, clone, **validation),
                         {"table_count": 9, "record_count": 1, "record_bytes": 40, "profile": "draft"})
        self.assertEqual(stage_rooted_bitmap_inline(runtime, clone, 1, 1, b"x" * 40,
                                                     **edit_limits, max_value_bytes=100), 0)
        journal = self.open_journal("rooted-catalog-temp")
        commit_args = validation | {"directory_path": str(self.root), "database_name": path.name,
                                    "temporary_name": "rooted-catalog-temp", "journal_name": "rooted-catalog-journal",
                                    "max_staged_pages": 23}
        with self.assertRaises(ValueError):
            commit_rooted_bitmap_catalog(runtime, clone, journal, 7404, **commit_args)
        self.assertEqual(self.read_locked(journal), b"")
        destination = self.root / "rooted-catalog-export.sqlite"
        with self.assertRaises(ValueError):
            export_rooted_bitmap_catalog_sqlite(runtime, clone, destination, **validation)
        self.assertFalse(destination.exists())
        with self.assertRaises(ValueError):
            commit_rooted_bitmap_catalog(runtime, ws, journal, 7404, **(commit_args | {"profile": "executable"}))
        self.assertEqual(self.read_locked(journal), b"")
        self.assertEqual(self.call(6, 17, clone), (0, 0))
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(stage_rooted_bitmap_catalog_edits(runtime, ws, edits, **batch_limits), [0, 1])
        validation = validation | {"max_records": 2, "max_total_bytes": 100}
        commit_args = commit_args | {"max_records": 2, "max_total_bytes": 100}
        from gubid.native_bitmap_directory import _iter_validated_rooted_catalog_records
        closed = []

        def failing_export(*args, **kwargs):
            with closing(_iter_validated_rooted_catalog_records(*args, **kwargs)) as records:
                try:
                    yield next(records)
                    raise ValueError("Injected export read failure")
                finally:
                    closed.append(True)

        with patch("gubid.native_bitmap_directory._iter_validated_rooted_catalog_records",
                   side_effect=failing_export):
            with self.assertRaisesRegex(ValueError, "Injected export read failure"):
                export_rooted_bitmap_catalog_sqlite(runtime, ws, destination, **validation)
        self.assertEqual(closed, [True])
        self.assertFalse(destination.exists())
        with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                   wraps=validate_rooted_bitmap_directory) as validate:
            self.assertEqual(export_rooted_bitmap_catalog_sqlite(runtime, ws, destination, **validation),
                             {"table_count": 9, "record_count": 2, "record_bytes": 72, "profile": "draft"})
        self.assertEqual(validate.call_count, 1)
        with closing(sqlite3.connect(destination)) as connection:
            self.assertEqual(connection.execute("SELECT entry_function_id FROM metadata").fetchone(), (node_id,))
            self.assertEqual(connection.execute("SELECT id, kind FROM raw_nodes").fetchall(),
                             [(node_id, int(NodeKind.BLOCK))])
        before_verify = self.contents(ws, size)
        with CatalogSnapshot(destination, multi_bitmap=True) as snapshot:
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                       wraps=validate_rooted_bitmap_directory) as validate:
                self.assertEqual(verify_rooted_bitmap_catalog_snapshot(
                    runtime, snapshot, ws, **{key: value for key, value in validation.items()
                                              if key != "table_count"}),
                    {"table_count": 9, "record_count": 2, "record_bytes": 72, "profile": "draft"})
            self.assertEqual(validate.call_count, 1)
            with self.assertRaises(ValueError):
                verify_rooted_bitmap_catalog_snapshot(
                    runtime, snapshot, ws, **({key: value for key, value in validation.items()
                                              if key != "table_count"} | {"max_records": 1}))
        different = self.root / "rooted-verify-different.sqlite"
        with closing(sqlite3.connect(destination)) as original, closing(sqlite3.connect(different)) as copy:
            original.backup(copy)
            copy.execute("UPDATE raw_nodes SET intention = 'different' WHERE id = ?", (node_id,))
            copy.commit()
        with CatalogSnapshot(different, multi_bitmap=True) as snapshot:
            with self.assertRaisesRegex(ValueError, "Catalog record differs"):
                verify_rooted_bitmap_catalog_snapshot(
                    runtime, snapshot, ws, **{key: value for key, value in validation.items() if key != "table_count"})
        self.assertEqual(self.contents(ws, size), before_verify)
        before_export = destination.read_bytes()
        with self.assertRaises(FileExistsError):
            export_rooted_bitmap_catalog_sqlite(runtime, ws, destination, **validation)
        self.assertEqual(destination.read_bytes(), before_export)
        empty_clone = self.buffer(empty_size)
        self.write(empty_clone, empty)
        import_limits = limits | {"max_write_set_bytes": empty_size, "max_staged_pages": 23,
                                  "max_value_bytes": 100, "max_records": 2, "max_total_bytes": 100}
        with CatalogSnapshot(destination) as snapshot:
            closed = []
            original_records = snapshot.records

            def failing_records():
                with closing(original_records()) as records:
                    try:
                        yield next(records)
                        raise ValueError("Injected snapshot read failure")
                    finally:
                        closed.append(True)

            with patch.object(snapshot, "records", side_effect=failing_records):
                with self.assertRaisesRegex(ValueError, "Injected snapshot read failure"):
                    import_snapshot_to_rooted_bitmap_catalog(runtime, snapshot, empty_clone, **import_limits)
            self.assertEqual(closed, [True])
            self.assertEqual(self.contents(empty_clone, empty_size), empty)
            with patch.object(snapshot, "verify", side_effect=ValueError("Injected comparison failure")):
                with self.assertRaisesRegex(ValueError, "Injected comparison failure"):
                    import_snapshot_to_rooted_bitmap_catalog(runtime, snapshot, empty_clone, **import_limits)
            self.assertEqual(self.contents(empty_clone, empty_size), empty)
            with self.assertRaises(ValueError):
                import_snapshot_to_rooted_bitmap_catalog(
                    runtime, snapshot, empty_clone, **(import_limits | {"max_records": 1}))
            self.assertEqual(self.contents(empty_clone, empty_size), empty)
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                       wraps=validate_rooted_bitmap_directory) as validate:
                imported_report = import_snapshot_to_rooted_bitmap_catalog(runtime, snapshot, empty_clone,
                                                                          **import_limits)
            self.assertEqual(sum(call.args[1] == empty_clone for call in validate.call_args_list), 1)
            self.assertEqual(imported_report,
                             {"table_count": 9, "record_count": 2, "record_bytes": 72, "profile": "draft"})
            self.assertEqual(get_rooted_bitmap_value(runtime, empty_clone, 2, node_id,
                                                     **limits, max_value_bytes=100), node)
            graph_document = {"format": "gubid-graph-batch", "version": 1,
                              "operations": [{"op": "node", "as": "new", "kind": int(NodeKind.BLOCK)}]}
            graph_limits = limits | {"table_count": 9, "max_write_set_bytes": empty_size, "max_staged_pages": 23,
                                     "max_value_bytes": 100, "max_records": 3, "max_total_bytes": 200,
                                     "max_operations": 1, "max_touched_rows": 1, "max_edits": 1,
                                     "max_edit_bytes": 100}
            before_graph = self.contents(empty_clone, empty_size)
            function_clone = self.buffer(empty_size)
            self.write(function_clone, before_graph)
            function_document = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "ensure_builtins", "ids": [1]},
                {"op": "function", "as": "function", "body_as": "body", "return_as": "return",
                 "return_argument_as": "return_arg", "result_type": 1, "arguments": [
                     {"as": "argument", "type": 1, "intention": "Input value."}],
                 "result_intention": "Result value.", "return_argument_intention": "Ghost result."},
                {"op": "function", "as": "main", "body_as": "main_body", "return_as": "main_return",
                 "return_argument_as": "main_result", "result_type": 1, "arguments": []},
                {"op": "node", "as": "answer", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 42},
                {"op": "return", "as": "done", "ghost": "main_return", "definition": "main_result",
                 "value": "answer", "block": "main_body", "position": 0},
                {"op": "entry", "node": "main"}]}
            reference = self.root / "rooted-function-reference.sqlite"
            with closing(sqlite3.connect(destination)) as source, closing(sqlite3.connect(reference)) as copy:
                source.backup(copy)
            function_aliases = apply_batch(reference, function_document)["aliases"]
            function_id = function_aliases["function"]
            function_limits = graph_limits | {"max_operations": 6, "max_touched_rows": 100,
                                               "max_edits": 100, "max_edit_bytes": 10000,
                                               "max_records": 100, "max_total_bytes": 10000}
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                       wraps=validate_rooted_bitmap_directory) as validate:
                stage_rooted_bitmap_graph_batch(runtime, function_clone, function_document, **function_limits)
            self.assertEqual(sum(call.args[1] == function_clone for call in validate.call_args_list), 1)
            from gubid.helper import inspect_function
            read_limits = limits | {"table_count": 9, "max_value_bytes": 100,
                                    "max_records": 100, "max_total_bytes": 10000}
            before_inspection = self.contents(function_clone, empty_size)
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                       wraps=validate_rooted_bitmap_directory) as validate:
                function = inspect_rooted_bitmap_function(runtime, function_clone, function_id,
                                                           max_nodes=100, max_edges=100, **read_limits)
            self.assertEqual(validate.call_count, 1)
            self.assertEqual(function, inspect_function(reference, function_id))
            self.assertEqual(function["functions"][0]["signature"]["parameters"][0]["intention"], "Input value.")
            ghost = next(item for item in function["functions"][0]["ghosts"]
                         if item["node_id"] == function_aliases["return"])
            self.assertEqual(ghost["prototypes"][0]["parameters"][0]["intention"], "Ghost result.")
            from gubid.compiler import compile_executable
            self.assertEqual(compile_rooted_bitmap_executable(runtime, function_clone, **read_limits),
                             compile_executable(reference))
            self.assertEqual(compile_rooted_bitmap_executable(runtime, function_clone, include_signatures=True,
                                                               **read_limits),
                             compile_executable(reference, include_signatures=True))
            library_clone = self.buffer(empty_size)
            self.write(library_clone, before_inspection)
            library_document = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "library_id", "value": 300},
                {"op": "export", "node": function_aliases["main"], "external_id": 42}]}
            library_reference = self.root / "rooted-library-reference.sqlite"
            with closing(sqlite3.connect(reference)) as source, \
                 closing(sqlite3.connect(library_reference)) as copy:
                source.backup(copy)
            apply_batch(library_reference, library_document)
            stage_rooted_bitmap_graph_batch(runtime, library_clone, library_document, **function_limits)
            from gubid.compiler import compile_library
            flags = {"bundle_version": 7, "include_signatures": True, "include_dependencies": True}
            self.assertEqual(compile_rooted_bitmap_library(runtime, library_clone, **flags, **read_limits),
                             compile_library(library_reference, **flags))
            self.assertEqual(self.call(6, 17, library_clone), (0, 0))
            from gubid.intention import describe_node
            intention = inspect_rooted_bitmap_intention_graph(runtime, function_clone, function_id,
                                                              max_nodes=100, max_edges=100, **read_limits)
            self.assertEqual(intention, describe_node(reference, function_id))
            with patch("gubid.intention.read_library", return_value={"library_id": 300, "exports": []}) as reader:
                self.assertEqual(inspect_rooted_bitmap_intention_graph(
                    runtime, function_clone, function_id, ["library"], max_nodes=100, max_edges=100,
                    **read_limits), intention)
                reader.assert_called_once_with("library")
            for overrides in ({"max_nodes": 1}, {"max_edges": 0}, {"max_nodes": None}, {"max_edges": None}):
                with self.assertRaises(ValueError):
                    inspect_rooted_bitmap_function(runtime, function_clone, function_id, **read_limits,
                                                    **({"max_nodes": 100, "max_edges": 100} | overrides))
                with self.assertRaises(ValueError):
                    inspect_rooted_bitmap_intention_graph(runtime, function_clone, function_id, **read_limits,
                                                           **({"max_nodes": 100, "max_edges": 100} | overrides))
            with self.assertRaises(ValueError):
                inspect_rooted_bitmap_function(runtime, function_clone, 999999, max_nodes=100, max_edges=100,
                                                **read_limits)
            self.assertEqual(self.contents(function_clone, empty_size), before_inspection)
            self.assertEqual(self.call(6, 17, function_clone), (0, 0))
            for overrides in ({"max_operations": 0}, {"max_touched_rows": 0}, {"max_edits": 0},
                              {"max_edit_bytes": 0}, {"max_records": 2}):
                with self.assertRaises((ValueError, sqlite3.IntegrityError)):
                    stage_rooted_bitmap_graph_batch(runtime, empty_clone, graph_document,
                                                    **(graph_limits | overrides))
                self.assertEqual(self.contents(empty_clone, empty_size), before_graph)
            with self.assertRaises(ValueError):
                stage_rooted_bitmap_graph_batch(
                    runtime, empty_clone, graph_document | {"profile": "executable", "semantic": True},
                    **graph_limits)
            self.assertEqual(self.contents(empty_clone, empty_size), before_graph)
            comparison = self.root / "rooted-graph-compare.sqlite"
            with closing(sqlite3.connect(destination)) as original, closing(sqlite3.connect(comparison)) as copied:
                original.backup(copied)
            expected_graph = apply_batch(comparison, graph_document)
            result = stage_rooted_bitmap_graph_batch(runtime, empty_clone, graph_document, **graph_limits)
            self.assertEqual(result, {"graph": expected_graph, "changes": 1, "puts": 1, "deletes": 0})
            new_id = expected_graph["aliases"]["new"]
            _, _, new_record = encode_catalog_row(
                "raw_nodes", {"id": new_id, "kind": int(NodeKind.BLOCK), "intention": "", "activated": 1})
            self.assertEqual(get_rooted_bitmap_value(runtime, empty_clone, 2, new_id,
                                                     **limits, max_value_bytes=100), new_record)
            edge_rows = [
                {"id": 0, "source_id": 0, "target_id": new_id, "kind": 1, "position": 0},
                {"id": -1, "source_id": node_id, "target_id": new_id, "kind": 2, "position": -1},
                {"id": 1, "source_id": node_id, "target_id": new_id, "kind": 1, "position": -1},
            ]
            encoded = [encode_catalog_row("edges", row) for row in edge_rows]
            edge_edits = [("put", table, key, data) for table, key, data in encoded]
            edge_limits = limits | {"table_count": 9, "max_write_set_bytes": empty_size, "max_staged_pages": 23,
                                    "max_value_bytes": 100, "max_records": 6, "max_total_bytes": 400,
                                    "max_edits": 3, "max_edit_bytes": 168}
            self.assertEqual(stage_rooted_bitmap_catalog_edits(runtime, empty_clone, edge_edits, **edge_limits),
                             [1, 1, 1])
            query_limits = limits | {"table_count": 9, "max_value_bytes": 100, "max_records": 6,
                                     "max_total_bytes": 400, "max_scanned_edges": 3, "max_edges": 3}
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                       wraps=validate_rooted_bitmap_directory) as validate:
                outgoing = rooted_bitmap_graph_edges(runtime, empty_clone, node_id, **query_limits)
            self.assertEqual(validate.call_count, 1)
            self.assertEqual(outgoing, [
                {"id": -1, "target_id": new_id, "kind": 2, "position": -1},
                {"id": 1, "target_id": new_id, "kind": 1, "position": -1}])
            self.assertEqual(rooted_bitmap_graph_edges(runtime, empty_clone, new_id, incoming=True, **query_limits), [
                {"id": 0, "source_id": 0, "kind": 1, "position": 0},
                {"id": -1, "source_id": node_id, "kind": 2, "position": -1},
                {"id": 1, "source_id": node_id, "kind": 1, "position": -1}])
            self.assertEqual(rooted_bitmap_graph_edges(runtime, empty_clone, node_id, kind=1, **query_limits), [
                {"id": 1, "target_id": new_id, "kind": 1, "position": -1}])
            snapshot_limits = limits | {"table_count": 9, "max_value_bytes": 100,
                                        "max_records": 6, "max_total_bytes": 400}
            ordered_nodes = sorted((node_id, new_id))
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                       wraps=validate_rooted_bitmap_directory) as validate:
                nodes_page, next_node = scan_rooted_bitmap_catalog_rows(
                    runtime, empty_clone, "raw_nodes", max_results=1, page=True, **snapshot_limits)
            self.assertEqual(validate.call_count, 1)
            self.assertEqual([row["id"] for row in nodes_page], ordered_nodes[:1])
            self.assertEqual(next_node, ordered_nodes[1])
            nodes_page, next_node = scan_rooted_bitmap_catalog_rows(
                runtime, empty_clone, "raw_nodes", lower=next_node, max_results=1, page=True, **snapshot_limits)
            self.assertEqual([row["id"] for row in nodes_page], ordered_nodes[1:])
            self.assertIsNone(next_node)
            nodes_page, next_node = scan_rooted_bitmap_catalog_rows(
                runtime, empty_clone, "raw_nodes", upper=ordered_nodes[1], max_results=1, page=True,
                **snapshot_limits)
            self.assertEqual([row["id"] for row in nodes_page], ordered_nodes[:1])
            self.assertIsNone(next_node)
            self.assertEqual(scan_rooted_bitmap_catalog_rows(
                runtime, empty_clone, "raw_nodes", lower=ordered_nodes[1], upper=ordered_nodes[1],
                max_results=1, page=True, **snapshot_limits), ([], None))
            self.assertEqual(scan_rooted_bitmap_catalog_rows(
                runtime, empty_clone, "raw_nodes", lower=ordered_nodes[1] + 1,
                max_results=1, page=True, **snapshot_limits), ([], None))
            self.assertEqual(scan_rooted_bitmap_catalog_rows(
                runtime, empty_clone, "raw_nodes", upper=ordered_nodes[0],
                max_results=1, page=True, **snapshot_limits), ([], None))
            keys = [("edges", -1), ("edges", 0), ("edges", 1), ("edges", 2),
                    ("raw_nodes", node_id), ("edges", -1)]
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                       wraps=validate_rooted_bitmap_directory) as validate:
                lookup = get_rooted_bitmap_catalog_rows(runtime, empty_clone, keys, max_requests=6, **snapshot_limits)
            self.assertEqual(validate.call_count, 1)
            self.assertEqual(lookup[:3], edge_rows[1:2] + edge_rows[:1] + edge_rows[2:])
            self.assertIsNone(lookup[3])
            self.assertEqual(lookup[4]["id"], node_id)
            self.assertEqual(lookup[5], lookup[0])
            lookup[0]["id"] = 99
            self.assertEqual(lookup[5]["id"], -1)
            for bad_keys, limit in ((keys, 5), ([("edges", 2**63)], 1), ([("missing", 1)], 1)):
                with self.assertRaises(ValueError):
                    get_rooted_bitmap_catalog_rows(runtime, empty_clone, bad_keys, max_requests=limit,
                                                   **snapshot_limits)
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                       wraps=validate_rooted_bitmap_directory) as validate:
                first, next_key = scan_rooted_bitmap_catalog_rows(
                    runtime, empty_clone, "edges", max_results=2, page=True, **snapshot_limits)
            self.assertEqual(validate.call_count, 1)
            self.assertEqual([row["id"] for row in first], [-1, 0])
            self.assertEqual(next_key, 1)
            second, next_key = scan_rooted_bitmap_catalog_rows(
                runtime, empty_clone, "edges", max_results=2, page=True, lower=next_key, **snapshot_limits)
            self.assertEqual([row["id"] for row in second], [1])
            self.assertIsNone(next_key)
            bounded, _ = scan_rooted_bitmap_catalog_rows(
                runtime, empty_clone, "edges", lower=0, upper=1, max_results=1, **snapshot_limits)
            self.assertEqual([row["id"] for row in bounded], [0])
            with self.assertRaises(ValueError):
                scan_rooted_bitmap_catalog_rows(runtime, empty_clone, "edges", max_results=2, **snapshot_limits)
            with self.assertRaises(ValueError):
                scan_rooted_bitmap_catalog_rows(runtime, empty_clone, "edges", max_results=0, page=True,
                                                **snapshot_limits)
            edge_queries = [(endpoint, incoming, kind, rooted_bitmap_graph_edges(
                runtime, empty_clone, endpoint, incoming=incoming, kind=kind, **query_limits))
                for endpoint, incoming, kind in ((0, False, None), (node_id, False, 2),
                                                 (new_id, True, 1), (new_id, True, None))]
            inspected_nodes = inspect_rooted_bitmap_nodes(runtime, empty_clone, [new_id, node_id, new_id],
                                                         max_nodes=3, max_edges=3, max_scanned_edges=3,
                                                         **snapshot_limits)
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_catalog",
                       wraps=validate_rooted_bitmap_catalog) as validate:
                with RootedCatalogReadView(runtime, empty_clone, **snapshot_limits) as read_view:
                    self.assertEqual(read_view.get_rows(keys, max_requests=6)[1:4],
                                     edge_rows[:1] + edge_rows[2:] + [None])
                    page1, cursor = read_view.scan_rows("edges", max_results=2, page=True)
                    page2, cursor = read_view.scan_rows("edges", max_results=2, page=True, lower=cursor)
                    self.assertEqual([row["id"] for row in page1 + page2], [-1, 0, 1])
                    self.assertIsNone(cursor)
                    nodes, _ = read_view.scan_rows("raw_nodes", max_results=2)
                    self.assertEqual([row["id"] for row in nodes], ordered_nodes)
                    inspected = read_view.inspect_nodes([new_id, node_id, new_id], max_nodes=3, max_edges=3,
                                                        max_scanned_edges=3)
                    self.assertEqual(inspected, inspected_nodes)
                    inspected[0]["node"]["intention"] = "changed"
                    self.assertNotEqual(inspected[0], inspected[2])
                    self.assertEqual(read_view.inspect_nodes([], max_nodes=0, max_edges=0, max_scanned_edges=0), [])
                    for ids, node_limit, edge_limit, scan_limit in (([new_id], 0, 3, 3),
                                                                   ([new_id], 1, 2, 3),
                                                                   ([new_id], 1, 3, 2),
                                                                   ([999999], 1, 3, 3)):
                        with self.assertRaises(ValueError):
                            read_view.inspect_nodes(ids, max_nodes=node_limit, max_edges=edge_limit,
                                                    max_scanned_edges=scan_limit)
                    for endpoint, incoming, kind, expected in edge_queries:
                        cursor, edges = None, []
                        while True:
                            page, cursor = read_view.edges_page(endpoint, incoming=incoming, kind=kind,
                                                                max_results=1, cursor=cursor, max_scanned_edges=3)
                            edges.extend(page)
                            if cursor is None:
                                break
                        self.assertEqual(edges, expected)
                    from gubid.__main__ import _rooted_catalog_queries, _rooted_catalog_query_requests
                    document = {"format": "gubid-rooted-catalog-query-requests", "version": 1, "requests": [
                        {"type": "get", "table": "raw_nodes", "key": new_id},
                        {"type": "edges", "node_id": new_id, "direction": "incoming",
                         "max_results": 2, "max_scanned_edges": 3},
                        {"type": "edges", "node_id": new_id, "direction": "incoming",
                         "max_results": 2, "max_scanned_edges": 3, "continue_from": 1},
                        {"type": "inspect_nodes", "node_ids": [new_id, node_id, new_id],
                         "max_edges": 3, "max_scanned_edges": 3}]}
                    requests = _rooted_catalog_query_requests(document, 9, 4, 8, 9)
                    results = _rooted_catalog_queries(read_view, requests)
                    self.assertEqual(results[0]["rows"][0]["id"], new_id)
                    self.assertEqual(results[1]["edges"] + results[2]["edges"],
                                     edge_queries[3][3])
                    self.assertEqual(results[3]["nodes"], inspected_nodes)
                    with self.assertRaises(ValueError):
                        read_view.edges_page(new_id, incoming=True, max_results=1, max_scanned_edges=2)
                    with self.assertRaises(ValueError):
                        read_view.edges_page(999999, max_results=1, max_scanned_edges=3)
                    with self.assertRaises(ValueError):
                        read_view.edges_page(new_id, incoming=True, cursor=(0, 0), max_results=1,
                                             max_scanned_edges=3)
                    with self.assertRaises(ValueError):
                        read_view.get_rows(keys, max_requests=5)
                    with self.assertRaises(ValueError):
                        read_view.scan_rows("edges", max_results=0, page=True)
                self.assertEqual(validate.call_count, 1)
            for operation in (lambda: read_view.get_rows([], max_requests=0),
                              lambda: read_view.scan_rows("edges", max_results=1),
                              lambda: read_view.edges_page(node_id, max_results=1, max_scanned_edges=3),
                              lambda: read_view.inspect_nodes([], max_nodes=0, max_edges=0, max_scanned_edges=0),
                              read_view.__enter__):
                with self.assertRaisesRegex(ValueError, "closed"):
                    operation()
            with self.assertRaises(ValueError):
                RootedCatalogReadView(runtime, empty_clone, **(snapshot_limits | {"max_records": 1}))
            minimum = {"id": -(2**63), "source_id": node_id, "target_id": new_id, "kind": 2, "position": 1}
            minimum_table, minimum_key, minimum_data = encode_catalog_row("edges", minimum)
            minimum_limits = edge_limits | {"max_records": 7, "max_total_bytes": 500}
            self.assertEqual(stage_rooted_bitmap_catalog_edits(
                runtime, empty_clone, [("put", minimum_table, minimum_key, minimum_data)], **minimum_limits), [1])
            all_edges, _ = scan_rooted_bitmap_catalog_rows(
                runtime, empty_clone, "edges", max_results=4,
                **(snapshot_limits | {"max_records": 7, "max_total_bytes": 500}))
            self.assertEqual([row["id"] for row in all_edges], [-(2**63), -1, 0, 1])
            extra_edges = [
                {"id": edge, "source_id": node_id, "target_id": new_id, "kind": 2, "position": 2}
                for edge in (-7, 2, 2**63 - 1)]
            extra_encoded = [encode_catalog_row("edges", row) for row in extra_edges]
            expanded = edge_limits | {"max_records": 10, "max_total_bytes": 1000}
            stage_rooted_bitmap_catalog_edits(
                runtime, empty_clone, [("put", table, key, data) for table, key, data in extra_encoded], **expanded)
            expanded_query = snapshot_limits | {"max_records": 10, "max_total_bytes": 1000}
            expected_edges, _ = scan_rooted_bitmap_catalog_rows(
                runtime, empty_clone, "edges", max_results=10, **expanded_query)
            for lower, upper, page_size in ((None, None, 1), (None, None, 3), (-(2**63), -1, 1),
                                            (-6, 2, 1), (0, 2**63 - 1, 2), (2**63 - 1, None, 1),
                                            (-(2**63), -(2**63) + 1, 1)):
                expected = [row for row in expected_edges if (lower is None or row["id"] >= lower)
                            and (upper is None or row["id"] < upper)]
                paged, cursor = [], lower
                while True:
                    batch, cursor = scan_rooted_bitmap_catalog_rows(
                        runtime, empty_clone, "edges", lower=cursor, upper=upper, max_results=page_size,
                        page=True, **expanded_query)
                    paged.extend(batch)
                    if cursor is None:
                        break
                self.assertEqual(paged, expected, (lower, upper, page_size))
            stage_rooted_bitmap_catalog_edits(
                runtime, empty_clone, [("delete", table, key) for table, key, _ in extra_encoded], **expanded)
            self.assertEqual(stage_rooted_bitmap_catalog_edits(
                runtime, empty_clone, [("delete", minimum_table, minimum_key)], **minimum_limits), [1])
            with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                       wraps=validate_rooted_bitmap_directory) as validate:
                rooted_snapshot = RootedGraphReadSnapshot(runtime, empty_clone, max_nodes=2, max_edges=3,
                                                          include_nodes=True, **snapshot_limits)
            self.assertEqual(validate.call_count, 1)
            with rooted_snapshot:
                first, cursor = rooted_snapshot.edges_page(new_id, incoming=True, max_results=1)
                second, cursor = rooted_snapshot.edges_page(new_id, incoming=True, max_results=2, cursor=cursor)
                self.assertIsNone(cursor)
                self.assertEqual(first + second, rooted_bitmap_graph_edges(
                    runtime, empty_clone, new_id, incoming=True, **query_limits))
                nodes, _ = rooted_snapshot.nodes_page(max_results=10)
                self.assertEqual({row["id"] for row in nodes}, {node_id, new_id})
            with self.assertRaises(RuntimeError):
                rooted_snapshot.edges_page(node_id, max_results=1)
            for overrides in ({"max_nodes": 1}, {"max_edges": 2}, {"max_node_intention_bytes": -1}):
                with self.assertRaises(ValueError):
                    RootedGraphReadSnapshot(runtime, empty_clone, **snapshot_limits,
                                            **({"max_nodes": 2, "max_edges": 3, "include_nodes": True} | overrides))
            with RootedGraphReadSnapshot(runtime, empty_clone, max_nodes=2, max_edges=3,
                                         include_edges=False, **snapshot_limits) as nodes_only:
                with self.assertRaises(ValueError):
                    nodes_only.edges_page(node_id, max_results=1)
            page_limits = {key: value for key, value in query_limits.items() if key != "max_edges"}
            cursor, pages = None, []
            while True:
                page_rows, cursor = rooted_bitmap_graph_edges_page(
                    runtime, empty_clone, new_id, incoming=True, max_results=1, cursor=cursor, **page_limits)
                pages.extend(page_rows)
                if cursor is None:
                    break
            self.assertEqual(pages, rooted_bitmap_graph_edges(runtime, empty_clone, new_id,
                                                              incoming=True, **query_limits))
            for source, incoming, kind in ((0, False, None), (node_id, False, 2), (new_id, True, 1)):
                expected = rooted_bitmap_graph_edges(runtime, empty_clone, source, incoming=incoming,
                                                      kind=kind, **query_limits)
                cursor, pages = None, []
                while True:
                    batch, cursor = rooted_bitmap_graph_edges_page(
                        runtime, empty_clone, source, incoming=incoming, kind=kind, max_results=1,
                        cursor=cursor, **page_limits)
                    pages.extend(batch)
                    if cursor is None:
                        break
                self.assertEqual(pages, expected)
            with self.assertRaises(ValueError):
                rooted_bitmap_graph_edges_page(runtime, empty_clone, new_id, incoming=True,
                                               max_results=1, cursor=(0, 0), **page_limits)
            with self.assertRaises(ValueError):
                rooted_bitmap_graph_edges_page(runtime, empty_clone, new_id, incoming=True, max_results=1,
                                               **(page_limits | {"max_scanned_edges": 2}))
            edge_state = self.contents(empty_clone, empty_size)
            for overrides in ({"max_scanned_edges": 2}, {"max_edges": 1}, {"kind": 3}):
                with self.assertRaises(ValueError):
                    rooted_bitmap_graph_edges(runtime, empty_clone, node_id, **(query_limits | overrides))
            with self.assertRaises(ValueError):
                rooted_bitmap_graph_edges(runtime, empty_clone, 999999, **query_limits)
            self.assertEqual(self.contents(empty_clone, empty_size), edge_state)
            self.assertEqual(stage_rooted_bitmap_catalog_edits(
                runtime, empty_clone, [("delete", table, key) for table, key, _ in encoded], **edge_limits),
                [1, 1, 1])
            imported = self.contents(empty_clone, empty_size)
            with self.assertRaises(ValueError):
                import_snapshot_to_rooted_bitmap_catalog(runtime, snapshot, empty_clone, **import_limits)
            self.assertEqual(self.contents(empty_clone, empty_size), imported)
        validation = validation | {"max_records": 3, "max_total_bytes": 200}
        self.write(ws, before_graph)
        self.assertEqual(self.call(6, 17, empty_clone), (0, 0))
        paths = {"directory_path": str(self.root), "database_name": path.name,
                 "temporary_name": "rooted-catalog-temp", "journal_name": "rooted-catalog-journal"}
        with self.assertRaises(ValueError):
            apply_rooted_bitmap_graph_batch(runtime, ws, graph_document, journal, 0, **paths, **graph_limits)
        self.assertEqual(self.contents(ws, empty_size), before_graph)
        self.assertEqual(self.read_locked(journal), b"")
        if os.name == "nt":
            with self.assertRaises(BitmapDirectoryCommitError):
                apply_rooted_bitmap_graph_batch(runtime, ws, graph_document, journal, 7404, **paths, **graph_limits)
        else:
            applied = apply_rooted_bitmap_graph_batch(runtime, ws, graph_document, journal, 7404,
                                                       **paths, **graph_limits)
            self.assertEqual({key: applied[key] for key in ("graph", "changes", "puts", "deletes")},
                             {"graph": expected_graph, "changes": 1, "puts": 1, "deletes": 0})
            self.assertGreater(applied["committed_pages"], 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        if os.name != "nt":
            reopened = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
            _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
            _, ws = self.call(18, 1, cache, 1)
            self.assertEqual(validate_rooted_bitmap_catalog(runtime, ws, **validation),
                             {"table_count": 9, "record_count": 3, "record_bytes": 104, "profile": "draft"})
            self.assertEqual(get_rooted_bitmap_value(runtime, ws, 2, node_id,
                                                     **limits, max_value_bytes=100), node)
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
            from gubid.__main__ import main
            output, errors = io.StringIO(), io.StringIO()
            options = ["rooted-validate", str(path), "--identity", "123", "--journal",
                       "rooted-catalog-journal", "--max-directory-pages", "1", "--max-ranges", "1",
                       "--max-file-pages", "25", "--max-owned-pages", "19", "--max-value-bytes", "100",
                       "--max-records", "3", "--max-total-bytes", "200", "--build-root", str(self.root),
                       "--build-name", "unused"]
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(options), 0, errors.getvalue())
            self.assertEqual(json.loads(output.getvalue()),
                             {"format": "gubid-rooted-validation", "version": 1, "source": str(path),
                              "table_count": 9, "record_count": 3, "record_bytes": 104, "profile": "draft"})
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main([*options, "--max-records", "2"]), 2)
            destination = self.root / "rooted-cli-export.sqlite"
            export_options = ["rooted-export", *options[1:], "--output", str(destination)]
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(export_options), 0, errors.getvalue())
            self.assertEqual(json.loads(output.getvalue()),
                             {"format": "gubid-rooted-export", "version": 1, "source": str(path),
                              "destination": str(destination), "table_count": 9, "record_count": 3,
                              "record_bytes": 104, "profile": "draft"})
            with CatalogSnapshot(destination, multi_bitmap=True) as snapshot:
                self.assertEqual(len(list(snapshot.records())), 3)
            edge_options = ["rooted-edges", str(path), str(node_id), *options[2:],
                            "--max-scanned-edges", "1", "--max-edges", "1", "--page"]
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(edge_options), 0, errors.getvalue())
            self.assertEqual(json.loads(output.getvalue())["edges"], [])
            self.assertIsNone(json.loads(output.getvalue())["cursor"])
            saved_export = destination.read_bytes()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main(export_options), 2)
            self.assertEqual(destination.read_bytes(), saved_export)
            for forbidden in (path, self.root / "rooted-catalog-journal"):
                with patch("gubid.__main__._build_rooted_runtime") as build, \
                     redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    self.assertEqual(main([*export_options, "--output", str(forbidden)]), 2)
                build.assert_not_called()
            batch_path = self.root / "rooted-cli-batch.json"
            batch_path.write_text(json.dumps(graph_document), encoding="utf-8")
            preview_options = ["rooted-graph-preview", str(path), str(batch_path), *options[2:],
                               "--max-records", "4", "--max-total-bytes", "250",
                               "--max-write-set-bytes", "200000", "--max-staged-pages", "16",
                               "--max-operations", "1", "--max-touched-rows", "1", "--max-edits", "1",
                               "--max-edit-bytes", "100"]
            original_bytes = path.read_bytes()
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(preview_options), 0, errors.getvalue())
            preview = json.loads(output.getvalue())
            self.assertEqual(preview["format"], "gubid-rooted-graph-preview")
            self.assertEqual(preview["changes"], 1)
            self.assertGreater(preview["staged_pages"], 0)
            self.assertEqual(path.read_bytes(), original_bytes)
            apply_options = ["rooted-graph-apply", str(path), str(batch_path), *options[2:],
                             "--max-records", "4", "--max-total-bytes", "250",
                             "--temporary", "rooted-cli-temp", "--commit-journal", "rooted-cli-journal",
                             "--transaction", "7405", "--max-write-set-bytes", "200000",
                             "--max-staged-pages", "16", "--max-operations", "1",
                             "--max-touched-rows", "1", "--max-edits", "1", "--max-edit-bytes", "100"]
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main([*apply_options, "--max-operations", "0"]), 2)
                self.assertEqual(main([*apply_options, "--max-touched-rows", "0"]), 2)
            self.assertFalse((self.root / "rooted-cli-temp").exists())
            with patch("gubid.__main__._build_rooted_runtime") as build, \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main([*apply_options, "--commit-journal", path.name]), 2)
            build.assert_not_called()
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(apply_options), 0, errors.getvalue())
            applied = json.loads(output.getvalue())
            self.assertEqual(applied["format"], "gubid-rooted-graph-batch-result")
            self.assertEqual(applied["changes"], 1)
            self.assertEqual(applied["graph"], preview["graph"])
            self.assertGreater(applied["committed_pages"], 0)
            output, errors = io.StringIO(), io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
                 redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main([*options, "--journal", "rooted-cli-journal", "--max-records", "4",
                                       "--max-total-bytes", "250"]), 0, errors.getvalue())
            self.assertEqual(json.loads(output.getvalue())["record_count"], 4)

    @unittest.skipIf(os.name == "nt", "Rooted journal publication is not supported on Windows")
    def test_create_empty_rooted_catalog_with_multiple_bitmap_ranges(self):
        from gubid.__main__ import main
        from gubid.database import initialize
        from gubid.native_catalog import RecoveredNativeCatalog, _invoke

        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        limits = dict(max_directory_pages=1, max_ranges=2, max_file_pages=BITMAP_CAPACITY + 3,
                      max_owned_pages=21, max_write_set_bytes=200000, max_staged_pages=24)
        args = dict(directory_path=str(self.root), database_name="created-rooted",
                    temporary_name="created-rooted-temp", journal_name="created-rooted-journal",
                    identity=123, transaction=7501, page_count=BITMAP_CAPACITY + 3,
                    capacity=24, cache_capacity=1, table_count=9, **limits)
        for override in ({"page_count": 21}, {"max_ranges": 1}, {"max_owned_pages": 18},
                         {"max_staged_pages": 20}, {"max_write_set_bytes": 100},
                         {"temporary_name": "created-rooted"}):
            with self.assertRaises(ValueError):
                create_empty_rooted_bitmap_catalog(runtime, **(args | override))
            self.assertFalse((self.root / "created-rooted").exists())
        report = create_empty_rooted_bitmap_catalog(runtime, **args)
        self.assertEqual(report["range_count"], 2)
        self.assertEqual(report["table_count"], 9)
        self.assertGreater(report["committed_pages"], 0)
        path = self.root / "created-rooted"
        self.assertEqual(path.stat().st_size, (BITMAP_CAPACITY + 3) * PAGE_SIZE)
        with self.assertRaises(NativeCatalogError):
            create_empty_rooted_bitmap_catalog(runtime, **args)
        sqlite = self.root / "created-rooted-source.sqlite"
        initialize(sqlite)
        with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                    database_name=path.name, journal_name="created-rooted-journal") as recovered:
            ws = _invoke(runtime, 18, 1, recovered.cache, 24)
            try:
                view = validate_rooted_bitmap_directory(
                    runtime, ws, **{key: limits[key] for key in
                                    ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")})
                self.assertEqual(view["table_count"], 9)
                capacity = inspect_rooted_bitmap_capacity(
                    runtime, ws, **{key: limits[key] for key in
                                    ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")})
                self.assertEqual(capacity["file_pages"], BITMAP_CAPACITY + 3)
                self.assertEqual(capacity["free_pages"], BITMAP_CAPACITY - 20)
                self.assertEqual(capacity["ranges"], [
                    {"first_page": 2, "page_count": BITMAP_CAPACITY, "bitmap_page": 2,
                     "free_pages": BITMAP_CAPACITY - 20},
                    {"first_page": BITMAP_CAPACITY + 2, "page_count": 1,
                     "bitmap_page": BITMAP_CAPACITY + 2, "free_pages": 0}])
                with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
                    imported = import_snapshot_to_rooted_bitmap_catalog(
                        runtime, snapshot, ws, **limits, max_value_bytes=100, max_records=1, max_total_bytes=100)
                self.assertEqual(imported["record_count"], 1)
            finally:
                _invoke(runtime, 18, 2, ws)
        capacity_options = ["rooted-capacity", str(path), "--identity", "123", "--journal",
                            "created-rooted-journal", "--max-directory-pages", "1", "--max-ranges", "2",
                            "--max-file-pages", str(BITMAP_CAPACITY + 3), "--max-owned-pages", "21",
                            "--build-root", str(self.root), "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(capacity_options), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["free_pages"], BITMAP_CAPACITY - 20)
        ten_args = args | {"database_name": "created-rooted-ten", "temporary_name": "created-rooted-ten-temp",
                           "journal_name": "created-rooted-ten-journal", "page_count": 25, "table_count": 10}
        cli = ["rooted-create", str(self.root / ten_args["database_name"]), "--identity", "123",
               "--transaction", "7502", "--temporary", ten_args["temporary_name"], "--journal",
               ten_args["journal_name"], "--page-count", "25", "--table-count", "10",
               "--capacity", "24", "--cache-capacity", "1", "--max-directory-pages", "1",
               "--max-ranges", "2", "--max-file-pages", str(BITMAP_CAPACITY + 3),
               "--max-owned-pages", "21", "--max-write-set-bytes", "200000", "--max-staged-pages", "24",
               "--build-root", str(self.root), "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(cli), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["table_count"], 10)
        self.assertEqual(json.loads(output.getvalue())["destination"], str(self.root / "created-rooted-ten"))
        with RecoveredNativeCatalog(runtime, str(self.root / "created-rooted-ten"), 1, 123,
                                    directory_path=str(self.root), database_name="created-rooted-ten",
                                    journal_name="created-rooted-ten-journal") as recovered:
            ws = _invoke(runtime, 18, 1, recovered.cache, 24)
            try:
                view = validate_rooted_bitmap_directory(
                    runtime, ws, **{key: limits[key] for key in
                                    ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")})
                self.assertEqual(view["table_count"], 10)
            finally:
                _invoke(runtime, 18, 2, ws)

    @unittest.skipIf(os.name == "nt", "Rooted journal publication is not supported on Windows")
    def test_interrupted_rooted_catalog_recovers_exact_journal(self):
        from gubid.database import initialize
        from gubid.native_catalog import RecoveredNativeCatalog, _invoke

        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        sqlite = self.root / "rooted-recovery-source.sqlite"
        initialize(sqlite)
        common = dict(max_directory_pages=1, max_ranges=1, max_file_pages=25, max_owned_pages=19,
                      max_value_bytes=100, max_records=1, max_total_bytes=100)
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            migrate_snapshot_to_rooted_bitmap_catalog(
                runtime, snapshot, directory_path=str(self.root), private_name="rooted-recovery-private",
                destination_name="rooted-recovery", bootstrap_temporary_name="rooted-recovery-bootstrap-temp",
                bootstrap_journal_name="rooted-recovery-bootstrap-journal",
                import_temporary_name="rooted-recovery-import-temp", import_journal_name="rooted-recovery-import-journal",
                identity=123, bootstrap_transaction=7701, import_transaction=7702, page_count=25,
                capacity=23, cache_capacity=1, max_write_set_bytes=200000, max_staged_pages=23, **common)
        path, journal = self.root / "rooted-recovery", self.root / "rooted-recovery-pending"
        original = path.read_bytes()
        corrupted = bytearray(original)
        corrupted[PAGE_SIZE + 100] ^= 0xFF
        path.write_bytes(corrupted)
        image = journal_image(123, 25, 7703, [(1, original[PAGE_SIZE:2 * PAGE_SIZE])])
        journal.write_bytes(image[:-1])
        with self.assertRaises(NativeCatalogError):
            with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                        database_name=path.name, journal_name=journal.name):
                self.fail("A truncated journal must not open")
        self.assertEqual(path.read_bytes(), bytes(corrupted))
        self.assertEqual(journal.read_bytes(), image[:-1])
        journal.write_bytes(image)
        with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                    database_name=path.name, journal_name=journal.name) as recovered:
            ws = _invoke(runtime, 18, 1, recovered.cache, 1)
            try:
                with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
                    self.assertEqual(verify_rooted_bitmap_catalog_snapshot(runtime, snapshot, ws, **common)
                                     ["record_count"], 1)
            finally:
                _invoke(runtime, 18, 2, ws)
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse(journal.exists())

    def test_gubid_draft_catalog_cross_table_differential(self):
        ranges = [(2, 23, 2)]
        _, _, file_id, cache = self.database(25, ranges, releases={2: tuple(range(3, 25))})
        blank = self.buffer()
        self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
        self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
        _, ws = self.call(18, 1, cache, 23)
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        source, _, _ = self.work(ranges)
        tables = tuple((index, index * 2 + 2, index * 2 + 3) for index in range(1, 10))
        limits = dict(max_directory_pages=1, max_ranges=1, max_file_pages=25, max_owned_pages=19)
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 23}
        self.assertEqual(bootstrap_rooted_bitmap_directory(
            runtime, ws, self.contents(source, 32), tables, (3,), **edit_limits), 9)
        rows = [
            ("metadata", {"singleton": 1, "entry_function_id": 101, "language_version": 22, "library_id": None}),
            ("raw_nodes", {"id": 101, "kind": int(NodeKind.BLOCK), "intention": "root", "activated": 1}),
            ("raw_nodes", {"id": 102, "kind": int(NodeKind.INTEGER_CONSTANT), "intention": "", "activated": 1}),
            ("raw_nodes", {"id": 103, "kind": int(NodeKind.TEXT_CONSTANT), "intention": "", "activated": 0}),
            ("integer_constants", {"node_id": 102, "value": -(2**63)}),
            ("text_constants", {"node_id": 103, "value": "hello"}),
            ("public_functions", {"node_id": 101, "external_id": None}),
            ("public_functions", {"node_id": 102, "external_id": 55}),
            ("library_imports", {"local_node_id": 103, "library_id": 9, "external_id": 10,
                                 "source": 1, "bundle_version": 2}),
            ("edges", {"id": 1, "source_id": 0, "target_id": 101, "kind": 1, "position": 0}),
            ("edges", {"id": -1, "source_id": 101, "target_id": 102, "kind": 1, "position": -2}),
            ("edges", {"id": 0, "source_id": 102, "target_id": 101, "kind": 2, "position": 2}),
            ("edges", {"id": -(2**63), "source_id": 103, "target_id": 101, "kind": 2, "position": 0}),
        ]
        total = 0
        for name, row in rows:
            table, key, record = encode_catalog_row(name, row)
            total += len(record)
            self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, table, key, record,
                                                        **edit_limits, max_value_bytes=100), 1)
        validation = limits | {"table_count": 9, "max_value_bytes": 100, "max_records": len(rows),
                               "max_total_bytes": total}
        before = self.contents(ws, size)
        expected = validate_rooted_bitmap_catalog(runtime, ws, **validation)
        directory, scan_root, scan_leaf, scan_overflow = (self.buffer() for _ in range(4))
        tree_totals, all_totals = self.buffer(16), self.buffer(16)
        self.assertEqual(self.call(18, 4, ws, 1, directory)[0], 0)
        directory_before = self.contents(directory, 4096)
        self.assertEqual(self.call(68, 57, directory, 9), (0, 9))
        for count in (8, 10):
            self.assertNotEqual(self.call(68, 57, directory, count)[0], 0)
        self.assertEqual(self.call(70, 7, directory, 5)[0], 0)
        self.assertNotEqual(self.call(68, 57, directory, 9)[0], 0)
        self.assertEqual(self.call(70, 3, directory, 11, 24)[0], 0)
        bad_directory = self.contents(directory, 4096)
        self.assertNotEqual(self.call(68, 57, directory, 9)[0], 0)
        self.assertEqual(self.contents(directory, 4096), bad_directory)
        self.write(directory, directory_before)
        self.assertEqual(self.contents(ws, size), before)
        reference_args = [ws, directory, 9, len(rows), 100, *(self.buffer() for _ in range(5))]
        self.assertEqual(self.call(68, 51, *reference_args), (0, 1))
        for index, value in ((1, reference_args[5]), (2, 8), (3, 0), (4, 0), (9, reference_args[6])):
            invalid = reference_args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 51, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before)
        draft_totals = self.buffer(16)
        draft_args = [ws, directory, 9, len(rows), 100, total, 4096 * 507,
                      *(self.buffer() for _ in range(5)), self.buffer(16), draft_totals,
                      self.buffer(32), self.buffer(72), self.buffer(40), self.buffer(56),
                      self.buffer(24), self.buffer(88)]
        self.assertEqual(self.call(68, 55, *draft_args), (0, len(rows)))
        self.assertEqual(self.contents(draft_totals, 16),
                         total.to_bytes(8, "little") + len(rows).to_bytes(8, "little"))
        scoped_args = [*draft_args[:7], self.buffer(16)]
        self.assertEqual(self.call(68, 56, *scoped_args), (0, len(rows)))
        self.assertEqual(self.contents(scoped_args[7], 16), self.contents(draft_totals, 16))
        for index, replacement in ((3, len(rows) - 1), (7, directory), (7, self.buffer(8))):
            invalid = scoped_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 56, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(68, 56, *scoped_args), (0, len(rows)))
        for index, replacement in ((2, 8), (3, len(rows) - 1), (5, total - 1), (7, directory),
                                   (19, draft_args[14])):
            invalid = draft_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 55, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before)
        scan_args = [ws, directory, 9, len(rows), 100, total, 4096 * 507,
                     scan_root, scan_leaf, scan_overflow, tree_totals, all_totals]
        self.assertEqual(self.call(68, 45, *scan_args), (0, len(rows)))
        self.assertEqual(self.contents(all_totals, 16),
                         total.to_bytes(8, "little") + len(rows).to_bytes(8, "little"))
        for index, value in ((2, 8), (3, len(rows) - 1), (5, total - 1), (7, directory),
                             (10, all_totals)):
            invalid = scan_args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 45, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before)
        integrated, reference = self.buffer(size), self.buffer(size)
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        expanded = validation | {"max_records": len(rows) + 2, "max_total_bytes": total + 100}
        options = expanded | {"max_write_set_bytes": size, "max_staged_pages": 23}
        batch_options = options | {"max_records": len(rows) + 6, "max_total_bytes": total + 300,
                                   "max_operations": 4}
        operations = [
            {"op": "node", "id": 104, "kind": int(NodeKind.BLOCK), "intention": "block"},
            {"op": "integer", "id": 105, "value": 7, "intention": "int"},
            {"op": "constant", "id": 106, "value": "ok", "intention": "text"},
            {"op": "edge", "id": 2, "source": 104, "target": 105, "kind": 2, "position": 1},
        ]
        expected_rows = [
            ("raw_nodes", {"id": 104, "kind": int(NodeKind.BLOCK), "intention": "block", "activated": 1}),
            ("raw_nodes", {"id": 105, "kind": int(NodeKind.INTEGER_CONSTANT), "intention": "int", "activated": 1}),
            ("integer_constants", {"node_id": 105, "value": 7}),
            ("raw_nodes", {"id": 106, "kind": int(NodeKind.TEXT_CONSTANT), "intention": "text", "activated": 1}),
            ("text_constants", {"node_id": 106, "value": "ok"}),
            ("edges", {"id": 2, "source_id": 104, "target_id": 105, "kind": 2, "position": 1}),
        ]
        node_records = [encode_catalog_row(name, row) for name, row in expected_rows[:-1]]
        node_packed = b"".join(table.to_bytes(8, "little") + key.to_bytes(8, "little") +
                               len(record).to_bytes(8, "little") + record for table, key, record in node_records)
        node_source = self.buffer(len(node_packed))
        self.write(node_source, node_packed)
        def logical_node(node_id, kind, active, intention):
            return (b"".join(value.to_bytes(8, "little") for value in (node_id, kind, active, len(intention))) +
                    intention)

        node_fields = (logical_node(104, int(NodeKind.BLOCK), 1, b"new") +
                       logical_node(107, int(NodeKind.GHOST_FUNCTION), 0, "\u00e9".encode()))
        node_fields_source = self.buffer(len(node_fields))
        self.write(node_fields_source, node_fields)
        logical_nodes = [integrated, directory, 9, node_fields_source, 2, 100, 23,
                         self.buffer(), self.buffer(), self.buffer()]
        self.assertEqual(self.call(68, 60, *logical_nodes), (0, 2))
        for node_id, kind, active, intention in ((104, NodeKind.BLOCK, 1, "new"),
                                                 (107, NodeKind.GHOST_FUNCTION, 0, "\u00e9")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_node(
                runtime, reference, node_id, int(kind), intention, active=active, **options), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        empty_nodes = logical_nodes.copy()
        empty_nodes[3], empty_nodes[4] = self.buffer(0), 0
        self.assertEqual(self.call(68, 60, *empty_nodes), (0, 0))
        for index, replacement in ((1, node_fields_source), (2, 8), (3, self.buffer(1)),
                                   (4, 0), (5, 0), (6, 0), (8, node_fields_source)):
            invalid = logical_nodes.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 60, *invalid)[0], 0)
            self.assertEqual(self.contents(integrated, size), before)
        for invalid_bytes in (node_fields[:35] * 2,
                              node_fields[:35] + logical_node(107, int(NodeKind.INTEGER_CONSTANT), 1, b""),
                              node_fields[:35] + logical_node(107, int(NodeKind.BLOCK), 1, b"\xff"),
                              node_fields[:35] + b"\x01" * 8):
            self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
            invalid_source = self.buffer(len(invalid_bytes))
            self.write(invalid_source, invalid_bytes)
            invalid = logical_nodes.copy()
            invalid[3] = invalid_source
            self.assertNotEqual(self.call(68, 60, *invalid)[0], 0)
            self.assertNotEqual(self.contents(integrated, size), before)
            self.assertEqual(self.contents(invalid_source, len(invalid_bytes)), invalid_bytes)
            self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        def logical_integer(node_id, active, value, intention):
            sign = int(value < 0)
            magnitude = -1 - value if sign else value
            return (b"".join(field.to_bytes(8, "little")
                             for field in (node_id, active, sign, magnitude, len(intention))) + intention)

        first_integer = logical_integer(104, 1, -(2**63), b"min")
        integer_fields = first_integer + logical_integer(107, 0, 2**63 - 1, b"")
        integer_source = self.buffer(len(integer_fields))
        self.write(integer_source, integer_fields)
        logical_integers = [integrated, directory, 9, integer_source, 2, 100, 23,
                            self.buffer(), self.buffer(), self.buffer()]
        self.assertEqual(self.call(68, 61, *logical_integers), (0, 2))
        integer_options = options | {"max_records": len(rows) + 4, "max_total_bytes": total + 300}
        for node_id, active, value, intention in ((104, 1, -(2**63), "min"), (107, 0, 2**63 - 1, "")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_integer_node(
                runtime, reference, node_id, value, intention, active=active, **integer_options), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        empty_integers = logical_integers.copy()
        empty_integers[3], empty_integers[4] = self.buffer(0), 0
        self.assertEqual(self.call(68, 61, *empty_integers), (0, 0))
        for index, replacement in ((1, integer_source), (2, 8), (3, self.buffer(1)),
                                   (4, 0), (5, 23), (6, 0), (8, integer_source)):
            invalid = logical_integers.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 61, *invalid)[0], 0)
            self.assertEqual(self.contents(integrated, size), before)
        malformed_sign = bytearray(logical_integer(107, 1, 0, b""))
        malformed_sign[16] = 2
        for invalid_bytes in (first_integer * 2, first_integer + bytes(malformed_sign),
                              first_integer + logical_integer(107, 1, 0, b"\xff"),
                              first_integer + b"\x01" * 8):
            self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
            invalid_source = self.buffer(len(invalid_bytes))
            self.write(invalid_source, invalid_bytes)
            invalid = logical_integers.copy()
            invalid[3] = invalid_source
            self.assertNotEqual(self.call(68, 61, *invalid)[0], 0)
            self.assertNotEqual(self.contents(integrated, size), before)
            self.assertEqual(self.contents(invalid_source, len(invalid_bytes)), invalid_bytes)
            self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        def logical_constant(node_id, active, table, intention, value):
            return (b"".join(field.to_bytes(8, "little")
                             for field in (node_id, active, table, len(intention), len(value))) +
                    intention + value)

        first_constant = logical_constant(104, 1, 5, b"text", "\u00e9".encode())
        constant_fields = first_constant + logical_constant(107, 0, 5, b"", b"")
        constant_source = self.buffer(len(constant_fields))
        self.write(constant_source, constant_fields)
        logical_constants = [integrated, directory, 9, constant_source, 2, 100, 23,
                             self.buffer(), self.buffer(), self.buffer()]
        self.assertEqual(self.call(68, 62, *logical_constants), (0, 2))
        for node_id, active, intention, value in ((104, 1, "text", "\u00e9"), (107, 0, "", "")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_node(
                runtime, reference, node_id, value, intention, active=active, **integer_options), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        empty_constants = logical_constants.copy()
        empty_constants[3], empty_constants[4] = self.buffer(0), 0
        self.assertEqual(self.call(68, 62, *empty_constants), (0, 0))
        for index, replacement in ((1, constant_source), (2, 8), (3, self.buffer(1)),
                                   (4, 0), (5, 0), (6, 0), (8, constant_source)):
            invalid = logical_constants.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 62, *invalid)[0], 0)
            self.assertEqual(self.contents(integrated, size), before)
        for invalid_bytes in (first_constant * 2, first_constant + logical_constant(107, 1, 10, b"", b""),
                              first_constant + logical_constant(107, 1, 5, b"\xff", b""),
                              first_constant + logical_constant(107, 1, 5, b"", b"\xff"),
                              first_constant + b"\x01" * 8):
            self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
            invalid_source = self.buffer(len(invalid_bytes))
            self.write(invalid_source, invalid_bytes)
            invalid = logical_constants.copy()
            invalid[3] = invalid_source
            self.assertNotEqual(self.call(68, 62, *invalid)[0], 0)
            self.assertNotEqual(self.contents(integrated, size), before)
            self.assertEqual(self.contents(invalid_source, len(invalid_bytes)), invalid_bytes)
            self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        node_args = [integrated, directory, 9, node_source, 5, 100, 23,
                     self.buffer(), self.buffer(), self.buffer()]
        self.assertEqual(self.call(68, 49, *node_args), (0, 5))
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, reference, [("put", *record) for record in node_records],
            **(expanded | {"max_records": len(rows) + 5, "max_total_bytes": total + 300}),
            max_write_set_bytes=size, max_staged_pages=23, max_edits=5, max_edit_bytes=300), [1] * 5)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        for index, replacement in ((1, node_source), (2, 8), (3, self.buffer(1)),
                                   (4, 0), (5, 0), (6, 0), (8, node_source)):
            self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
            invalid = node_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 49, *invalid)[0], 0)
            self.assertEqual(self.contents(integrated, size), before)
        empty_args = node_args.copy()
        empty_args[3], empty_args[4] = self.buffer(0), 0
        self.assertEqual(self.call(68, 49, *empty_args), (0, 0))
        self.assertEqual(self.contents(integrated, size), before)
        first_record_size = 24 + len(node_records[0][2])
        duplicate = node_packed[:first_record_size] * 2
        duplicate_source = self.buffer(len(duplicate))
        self.write(duplicate_source, duplicate)
        invalid = node_args.copy()
        invalid[3] = duplicate_source
        self.assertNotEqual(self.call(68, 49, *invalid)[0], 0)
        self.assertNotEqual(self.contents(integrated, size), before)
        self.assertEqual(self.contents(ws, size), before)
        truncated = node_packed[:first_record_size] + b"\x04" * 8
        truncated_source = self.buffer(len(truncated))
        self.write(truncated_source, truncated)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        invalid[3] = truncated_source
        self.assertNotEqual(self.call(68, 49, *invalid)[0], 0)
        self.assertNotEqual(self.contents(integrated, size), before)
        self.assertEqual(self.contents(ws, size), before)
        malformed = bytearray(node_packed)
        malformed[first_record_size + 24] ^= 1
        malformed_source = self.buffer(len(malformed))
        self.write(malformed_source, bytes(malformed))
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        invalid[3] = malformed_source
        self.assertNotEqual(self.call(68, 49, *invalid)[0], 0)
        self.assertNotEqual(self.contents(integrated, size), before)
        self.assertEqual(self.contents(malformed_source, len(malformed)), bytes(malformed))
        self.assertEqual(self.contents(ws, size), before)
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, reference, [("put", *encode_catalog_row(name, row)) for name, row in expected_rows],
            **(expanded | {"max_records": len(rows) + 6, "max_total_bytes": total + 300}),
            max_write_set_bytes=size, max_staged_pages=23, max_edits=6, max_edit_bytes=300), [1] * 6)
        edge_table, edge_key, edge_record = encode_catalog_row(*expected_rows[-1])
        packed_edge = edge_table.to_bytes(8, "little") + edge_key.to_bytes(8, "little") + edge_record
        edge_source = self.buffer(len(packed_edge))
        self.write(edge_source, packed_edge)
        graph_direct = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
        graph_args = [graph_direct, directory, 9, node_source, edge_source, 5, 1, 100, 23,
                      self.buffer(), self.buffer(), self.buffer(), self.buffer(56), self.buffer(88)]
        self.assertEqual(self.call(68, 50, *graph_args), (0, 6))
        self.assertEqual(self.contents(graph_direct, size), self.contents(reference, size))
        for index, value in ((4, node_source), (5, 0), (6, 0), (8, 0), (12, node_source)):
            self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
            invalid_graph = graph_args.copy()
            invalid_graph[index] = value
            self.assertNotEqual(self.call(68, 50, *invalid_graph)[0], 0)
            if index == 6:
                self.assertNotEqual(self.contents(graph_direct, size), before)
            else:
                self.assertEqual(self.contents(graph_direct, size), before)
            self.assertEqual(self.contents(ws, size), before)
        logical_source = self.buffer(56)
        self.write(logical_source, b"".join(value.to_bytes(8, "little")
                                           for value in (0, 2, 104, 105, 2, 0, 1)))
        logical_graph = graph_args.copy()
        logical_graph[4] = logical_source
        self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
        self.assertEqual(self.call(68, 59, *logical_graph), (0, 6))
        self.assertEqual(self.contents(graph_direct, size), self.contents(reference, size))
        for index, replacement in ((4, node_source), (6, 0)):
            self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
            invalid_graph = logical_graph.copy()
            invalid_graph[index] = replacement
            self.assertNotEqual(self.call(68, 59, *invalid_graph)[0], 0)
            self.assertEqual(self.contents(graph_direct, size) != before, index == 6)
            self.assertEqual(self.contents(ws, size), before)
        logical_payloads = [
            (0, logical_node(104, int(NodeKind.BLOCK), 1, b"block")),
            (1, logical_integer(105, 1, 7, b"int")),
            (2, logical_constant(106, 1, 5, b"text", b"ok")),
        ]
        logical_stream = b"".join(tag.to_bytes(8, "little") + len(payload).to_bytes(8, "little") + payload
                                  for tag, payload in logical_payloads)
        logical_nodes_source = self.buffer(len(logical_stream))
        self.write(logical_nodes_source, logical_stream)
        full_graph = logical_graph.copy()
        full_graph[3], full_graph[5] = logical_nodes_source, 3
        self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
        self.assertEqual(self.call(68, 63, *full_graph), (0, 6))
        self.assertEqual(self.contents(graph_direct, size), self.contents(reference, size))
        for index, replacement in ((2, 8), (4, logical_nodes_source), (5, 0), (6, 0)):
            self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
            invalid_graph = full_graph.copy()
            invalid_graph[index] = replacement
            self.assertNotEqual(self.call(68, 63, *invalid_graph)[0], 0)
            self.assertEqual(self.contents(graph_direct, size) != before, index == 6)
            self.assertEqual(self.contents(ws, size), before)
        first_entry = logical_stream[:16 + len(logical_payloads[0][1])]
        for invalid_bytes in (first_entry + (3).to_bytes(8, "little") + bytes(8),
                              first_entry + bytes(8) + (8009).to_bytes(8, "little") + bytes(8009),
                              first_entry + bytes(8)):
            self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
            invalid_source = self.buffer(len(invalid_bytes))
            self.write(invalid_source, invalid_bytes)
            invalid_graph = full_graph.copy()
            invalid_graph[3] = invalid_source
            self.assertNotEqual(self.call(68, 63, *invalid_graph)[0], 0)
            self.assertNotEqual(self.contents(graph_direct, size), before)
            self.assertEqual(self.contents(invalid_source, len(invalid_bytes)), invalid_bytes)
            self.assertEqual(self.contents(ws, size), before)
        final_totals = self.buffer(16)
        validated_graph = [graph_direct, directory, 9, logical_nodes_source, logical_source,
                           3, 1, 100, 23, len(rows) + 6, total + 300, 4096 * 507, final_totals]
        self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
        self.assertEqual(self.call(68, 64, *validated_graph), (0, 6))
        self.assertEqual(self.contents(graph_direct, size), self.contents(reference, size))
        self.assertEqual(int.from_bytes(self.contents(final_totals, 16)[8:], "little"), len(rows) + 6)
        for index, replacement in ((4, logical_nodes_source), (7, 0), (9, len(rows) + 5),
                                   (12, directory)):
            self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
            invalid_graph = validated_graph.copy()
            invalid_graph[index] = replacement
            self.assertNotEqual(self.call(68, 64, *invalid_graph)[0], 0)
            self.assertEqual(self.contents(graph_direct, size) != before, index == 9)
            self.assertEqual(self.contents(ws, size), before)
        missing_edge = self.buffer(56)
        self.write(missing_edge, b"".join(value.to_bytes(8, "little")
                                         for value in (0, 2, 104, 999, 2, 0, 1)))
        invalid_graph = validated_graph.copy()
        invalid_graph[4] = missing_edge
        self.assertEqual(self.call(6, 15, ws, 0, graph_direct, 0, size), (0, 0))
        self.assertNotEqual(self.call(68, 64, *invalid_graph)[0], 0)
        self.assertNotEqual(self.contents(graph_direct, size), before)
        self.assertEqual(self.contents(ws, size), before)
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native, \
             patch("gubid.migration.encode_catalog_row", side_effect=AssertionError("Logical fields required")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch(
                runtime, integrated, operations, **batch_options), {"nodes": 3, "edges": 1})
        self.assertEqual(sum(call.args[1:3] == (68, 63) for call in native.call_args_list), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        experimental = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, experimental, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, experimental, [operations[-1], *operations[:-1]], **batch_options),
                    {"nodes": 3, "edges": 1})
            self.assertEqual(sum(call.args[1:3] == (68, 64) for call in native.call_args_list), 1)
            for invalid in ([operations[3] | {"target": 999}],
                            [{"op": "edge", "id": 2, "source": 102, "target": 101,
                              "kind": 1, "position": 0}],
                            [operations[0], operations[0]]):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                        runtime, ws, invalid, **batch_options)
                self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.contents(experimental, size), self.contents(reference, size))
        for batch in ([], operations[:1],
                      [{"op": "edge", "id": 2, "source": 101, "target": 103, "kind": 2, "position": 0}]):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            expected_batch = bitmap_directory.stage_rooted_bitmap_create_batch(runtime, normal, batch, **batch_options)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, direct, batch, **batch_options), expected_batch)
            self.assertEqual(self.contents(direct, size), self.contents(normal, size))
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, integrated, [operations[-1], *operations[:-1]], **batch_options), {"nodes": 3, "edges": 1})
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        reordered_rows = [expected_rows[index] for index in (3, 4, 0, 1, 2, 5)]
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, reference, [("put", *encode_catalog_row(name, row)) for name, row in reordered_rows],
            **(expanded | {"max_records": len(rows) + 6, "max_total_bytes": total + 300}),
            max_write_set_bytes=size, max_staged_pages=23, max_edits=6, max_edit_bytes=300), [1] * 6)
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, integrated, [operations[2], operations[0], operations[1], operations[3]],
            **batch_options), {"nodes": 3, "edges": 1})
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        for invalid in (
            operations + [operations[0]], operations[:1] + [operations[0]],
            operations[:3] + [operations[3] | {"target": 999}],
            [{"op": "node", "id": 104}], [{"op": "node", "id": 104, "kind": 4, "intention": "", "extra": 0}],
            [{"op": []}], [operations[1] | {"value": True}],
            [operations[0] | {"active": True}], [operations[0] | {"active": 2}],
            [operations[0] | {"intention": b"not text"}],
            [operations[2] | {"value": "\ud800"}],
            [operations[0] | {"kind": int(NodeKind.INTEGER_CONSTANT)}],
            [operations[2] | {"value": b"bytes"}],
            [operations[3] | {"id": True}], [operations[3] | {"source": -1}],
            [operations[3] | {"target": 0}], [operations[3] | {"kind": 3}],
            [operations[3] | {"source": 0, "kind": 2}], [operations[3] | {"position": 2**63}],
        ):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_batch(runtime, ws, invalid, **batch_options)
            self.assertEqual(self.contents(ws, size), before)
        for overrides in ({"max_records": len(rows) + 2}, {"max_staged_pages": 0}):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_batch(runtime, ws, operations, **(batch_options | overrides))
            self.assertEqual(self.contents(ws, size), before)
        duplicate_edge = {"op": "edge", "id": 2, "source": 101, "target": 103, "kind": 2, "position": 0}
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_create_batch(
                runtime, ws, [duplicate_edge, duplicate_edge], **batch_options)
        self.assertEqual(self.contents(ws, size), before)
        batch_invoke = bitmap_directory._invoke

        def fail_after_graph_batch(runtime_arg, library, operation, *arguments):
            result = batch_invoke(runtime_arg, library, operation, *arguments)
            if library == 68 and operation in (63, 64):
                raise ValueError("Injected graph batch failure")
            return result

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_after_graph_batch):
            with self.assertRaisesRegex(ValueError, "Injected graph batch failure"):
                bitmap_directory.stage_rooted_bitmap_create_batch(runtime, ws, operations, **batch_options)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                with self.assertRaisesRegex(ValueError, "Injected graph batch failure"):
                    bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                        runtime, ws, operations, **batch_options)
        self.assertEqual(self.contents(ws, size), before)
        validate_tables = bitmap_directory._rooted_catalog_tables
        ownership_calls = 0

        def fail_final_ownership(*args, **kwargs):
            nonlocal ownership_calls
            ownership_calls += 1
            if ownership_calls == 2:
                raise ValueError("Injected final ownership failure")
            return validate_tables(*args, **kwargs)

        with patch.object(bitmap_directory, "_rooted_catalog_tables", side_effect=fail_final_ownership), \
             patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaisesRegex(ValueError, "Injected final ownership failure"):
                bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, ws, operations, **batch_options)
        self.assertEqual(ownership_calls, 2)
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, ws, [], **(batch_options | {"max_operations": 0})), {"nodes": 0, "edges": 0})
        self.assertEqual(self.contents(ws, size), before)
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        batch_edges = [
            {"op": "edge", "id": 2, "source": 101, "target": 103, "kind": 2, "position": 0},
            {"op": "edge", "id": -2, "source": 103, "target": 101, "kind": 2, "position": -(2**63)},
        ]
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, integrated, batch_edges, **batch_options), {"nodes": 0, "edges": 2})
        for edge in batch_edges:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge(
                runtime, reference, edge["id"], edge["source"], edge["target"], edge["kind"], edge["position"],
                **(options | {"max_total_bytes": total + 150})), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        for edge_id in (2, -2, 2**63 - 1):
            for target_set in (integrated, reference):
                self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
            edge = {"id": edge_id, "source_id": 101, "target_id": 103, "kind": 2, "position": -(2**63)}
            self.assertEqual(stage_rooted_bitmap_catalog_edits(
                runtime, reference, [("put", *encode_catalog_row("edges", edge))], **expanded,
                max_write_set_bytes=size, max_staged_pages=23, max_edits=1, max_edit_bytes=100), [1])
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge(
                runtime, integrated, edge_id, 101, 103, 2, -(2**63), **options), 1)
            self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        edge_rows = [{"id": edge_id, "source_id": 101, "target_id": 103, "kind": 2, "position": 0}
                     for edge_id in (2, -2)]
        encoded_edges = [encode_catalog_row("edges", edge) for edge in edge_rows]
        packed = b"".join(table.to_bytes(8, "little") + key.to_bytes(8, "little") + record
                          for table, key, record in encoded_edges)
        edge_source = self.buffer(len(packed))
        self.write(edge_source, packed)
        roots = [self.call(70, 4, directory, table)[1] for table in (3, 8, 9)]
        edge_args = [integrated, *roots, edge_source, 2, 23, self.buffer(56),
                     self.buffer(), self.buffer(), self.buffer(), self.buffer(88)]
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        self.assertEqual(self.call(68, 48, *edge_args), (0, 2))
        for edge in edge_rows:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge(
                runtime, reference, edge["id"], edge["source_id"], edge["target_id"],
                edge["kind"], edge["position"], **(options | {"max_total_bytes": total + 150})), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        def signed_fields(value):
            return (int(value < 0), -1 - value if value < 0 else value)

        def logical_edge(edge_id, source, target, kind, position):
            values = (*signed_fields(edge_id), source, target, kind, *signed_fields(position))
            return b"".join(value.to_bytes(8, "little") for value in values)

        logical = b"".join(logical_edge(edge["id"], edge["source_id"], edge["target_id"],
                                         edge["kind"], edge["position"]) for edge in edge_rows)
        logical_source = self.buffer(len(logical))
        self.write(logical_source, logical)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        logical_args = [integrated, directory, logical_source, 2, 23,
                        self.buffer(56), self.buffer(), self.buffer(), self.buffer(), self.buffer(88)]
        self.assertEqual(self.call(68, 58, *logical_args), (0, 2))
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        empty_logical = logical_args.copy()
        empty_logical[2], empty_logical[3] = self.buffer(0), 0
        self.assertEqual(self.call(68, 58, *empty_logical), (0, 0))
        self.assertEqual(self.contents(integrated, size), before)
        for index, replacement in ((1, logical_source), (2, self.buffer(1)), (3, 1),
                                   (4, 0), (5, logical_source)):
            self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
            invalid = logical_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 58, *invalid)[0], 0)
            self.assertEqual(self.contents(integrated, size), before)
        self.write(logical_source, logical[:56] * 2)
        self.assertNotEqual(self.call(68, 58, *logical_args)[0], 0)
        self.assertNotEqual(self.contents(integrated, size), before)
        self.assertEqual(self.contents(ws, size), before)
        malformed = bytearray(logical)
        malformed[56] = 2
        self.write(logical_source, bytes(malformed))
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertNotEqual(self.call(68, 58, *logical_args)[0], 0)
        self.assertNotEqual(self.contents(integrated, size), before)
        self.assertEqual(self.contents(logical_source, len(logical)), bytes(malformed))
        self.assertEqual(self.contents(ws, size), before)
        special_logical = logical_edge(-(2**63), 101, 103, 2, -(2**63))
        special_source = self.buffer(len(special_logical))
        self.write(special_source, special_logical)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertEqual(self.call(6, 15, ws, 0, reference, 0, size), (0, 0))
        for target in (integrated, reference):
            self.assertEqual(self.call(68, 16, target, *roots, -(2**63), self.buffer(), self.buffer()), (0, 1))
        special_args = logical_args.copy()
        special_args[2], special_args[3] = special_source, 1
        self.assertEqual(self.call(68, 58, *special_args), (0, 1))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge(
            runtime, reference, -(2**63), 101, 103, 2, -(2**63), **options), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        for index, replacement in ((2, roots[0]), (4, self.buffer(len(packed) - 1)),
                                   (5, 1), (6, 0), (7, edge_source)):
            self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
            invalid = edge_args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 48, *invalid)[0], 0)
            self.assertEqual(self.contents(integrated, size), before)
        empty_args = edge_args.copy()
        empty_args[4], empty_args[5] = self.buffer(0), 0
        self.assertEqual(self.call(68, 48, *empty_args), (0, 0))
        self.assertEqual(self.contents(integrated, size), before)
        self.write(edge_source, packed[:72] * 2)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertNotEqual(self.call(68, 48, *edge_args)[0], 0)
        self.assertNotEqual(self.contents(integrated, size), before)
        self.assertEqual(self.contents(ws, size), before)
        self.write(edge_source, packed)
        malformed = packed[:72] + (99).to_bytes(8, "little") + packed[80:]
        self.write(edge_source, malformed)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertNotEqual(self.call(68, 48, *edge_args)[0], 0)
        self.assertNotEqual(self.contents(integrated, size), before)
        self.assertEqual(self.contents(edge_source, len(packed)), malformed)
        self.assertEqual(self.contents(ws, size), before)
        self.write(edge_source, packed)
        for edge_id, source_id, target_id, edge_kind, position in (
            (1, 101, 103, 2, 0), (2, 999, 103, 2, 0), (2, 101, 999, 2, 0),
            (2, 102, 101, 1, 0), (True, 101, 103, 2, 0), (2, 0, 103, 2, 0),
        ):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_edge(
                    runtime, ws, edge_id, source_id, target_id, edge_kind, position, **options)
            self.assertEqual(self.contents(ws, size), before)
        invoke = bitmap_directory._invoke

        def fail_after_edge(runtime_arg, library, operation, *arguments):
            result = invoke(runtime_arg, library, operation, *arguments)
            if (library, operation) == (68, 13):
                raise ValueError("Injected edge failure")
            return result

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_after_edge):
            with self.assertRaisesRegex(ValueError, "Injected edge failure"):
                bitmap_directory.stage_rooted_bitmap_edge(runtime, ws, 2, 101, 103, 2, 0, **options)
        self.assertEqual(self.contents(ws, size), before)
        for overrides in ({"max_records": len(rows)}, {"max_staged_pages": 0}, {"max_value_bytes": 55}):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_edge(
                    runtime, ws, 2, 101, 103, 2, 0, **(options | overrides))
            self.assertEqual(self.contents(ws, size), before)
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        block_fields = {"id": 104, "kind": int(NodeKind.BLOCK), "intention": "block", "activated": 1}
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, reference, [("put", *encode_catalog_row("raw_nodes", block_fields))], **expanded,
            max_write_set_bytes=size, max_staged_pages=23, max_edits=1, max_edit_bytes=100), [1])
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_node(
            runtime, integrated, 104, int(NodeKind.BLOCK), "block", **options), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        after = self.contents(integrated, size)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_node(runtime, integrated, 104, int(NodeKind.BLOCK), "", **options)
        self.assertEqual(self.contents(integrated, size), after)
        for kind in (0, 999, True, int(NodeKind.INTEGER_CONSTANT), int(NodeKind.TEXT_CONSTANT),
                     int(NodeKind.BYTES_CONSTANT)):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_node(runtime, ws, 104, kind, "", **options)
            self.assertEqual(self.contents(ws, size), before)
        def fail_after_node(runtime_arg, library, operation, *arguments):
            result = invoke(runtime_arg, library, operation, *arguments)
            if (library, operation) == (68, 14):
                raise ValueError("Injected node failure")
            return result

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_after_node):
            with self.assertRaisesRegex(ValueError, "Injected node failure"):
                bitmap_directory.stage_rooted_bitmap_node(runtime, ws, 104, int(NodeKind.BLOCK), "", **options)
        self.assertEqual(self.contents(ws, size), before)
        for overrides in ({"max_records": len(rows)}, {"max_staged_pages": 0}):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_node(
                    runtime, ws, 104, int(NodeKind.BLOCK), "", **(options | overrides))
            self.assertEqual(self.contents(ws, size), before)
        for target in (integrated, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        node_fields = {"id": 104, "kind": int(NodeKind.INTEGER_CONSTANT), "intention": "new", "activated": 1}
        integer_fields = {"node_id": 104, "value": -(2**63)}
        edits = [("put", *encode_catalog_row(name, row))
                 for name, row in (("raw_nodes", node_fields), ("integer_constants", integer_fields))]
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, reference, edits, **expanded, max_write_set_bytes=size, max_staged_pages=23,
            max_edits=2, max_edit_bytes=100), [1, 1])
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_integer_node(
            runtime, integrated, 104, -(2**63), "new", **options), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        after = self.contents(integrated, size)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_integer_node(runtime, integrated, 104, 0, "new", **options)
        self.assertEqual(self.contents(integrated, size), after)
        for overrides in ({"max_records": len(rows) + 1}, {"max_staged_pages": 0}):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_integer_node(
                    runtime, ws, 104, 0, "new", **(options | overrides))
            self.assertEqual(self.contents(ws, size), before)
        def fail_after_integer_node(runtime_arg, library, operation, *arguments):
            result = invoke(runtime_arg, library, operation, *arguments)
            if (library, operation) == (68, 46):
                raise ValueError("Injected integer-node failure")
            return result

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_after_integer_node):
            with self.assertRaisesRegex(ValueError, "Injected integer-node failure"):
                bitmap_directory.stage_rooted_bitmap_integer_node(runtime, ws, 104, 0, "new", **options)
        self.assertEqual(self.contents(ws, size), before)
        for node_id, value, intention, changes in (
            (True, 0, "new", {}), (104, True, "new", {}), (104, 0, "\ud800", {}),
            (104, 0, "x" * 4000, {}), (104, 0, "new", {"max_value_bytes": 34}),
        ):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_integer_node(
                    runtime, ws, node_id, value, intention, **(options | changes))
            self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_integer_node(
            runtime, integrated, 104, 0, "\u00e9", **options), 1)
        _, _, unicode_node = encode_catalog_row("raw_nodes", node_fields | {"intention": "\u00e9"})
        self.assertEqual(get_rooted_bitmap_value(runtime, integrated, 2, 104, **limits, max_value_bytes=100),
                         unicode_node)
        private, intention = self.buffer(size), self.buffer(3)
        self.write(intention, b"new")
        node_record, integer_record = self.buffer(35), self.buffer(24)
        node_envelope, integer_envelope = self.buffer(67), self.buffer(56)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        create = [private, self.call(70, 4, directory, 2)[1], self.call(70, 4, directory, 4)[1],
                  104, 1, intention, 0, 3, -(2**63), 9, node_record, integer_record,
                  scan_root, scan_leaf, scan_overflow, node_envelope, integer_envelope]
        self.assertEqual(self.call(68, 46, *create), (0, 1))
        for table_name, row in (
            ("raw_nodes", {"id": 104, "kind": int(NodeKind.INTEGER_CONSTANT), "intention": "new", "activated": 1}),
            ("integer_constants", {"node_id": 104, "value": -(2**63)}),
        ):
            table, key, expected_record = encode_catalog_row(table_name, row)
            self.assertEqual(get_rooted_bitmap_value(runtime, private, table, key, **limits, max_value_bytes=100),
                             expected_record)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **expanded),
                         validate_rooted_bitmap_catalog(runtime, private, **expanded))
        for index, value in ((1, create[2]), (3, 101), (11, self.buffer(23)), (16, intention)):
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            invalid = create.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 46, *invalid)[0], 0)
            if index == 11:
                self.assertNotEqual(self.contents(private, size), before)
            self.assertEqual(self.contents(ws, size), before)
        long_text = self.buffer(4000)
        self.write(long_text, b"x" * 4000)
        full = create.copy()
        full[5], full[7], full[10], full[15] = long_text, 4000, self.buffer(4032), self.buffer(4064)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        self.assertNotEqual(self.call(68, 46, *full)[0], 0)
        self.assertEqual(self.contents(ws, size), before)
        text = self.buffer(3)
        self.write(text, b"!\xc3\xa9")
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        create_text = [private, create[1], self.call(70, 4, directory, 5)[1], 104, 1, intention, 0, 3,
                       text, 1, 2, 5, 9, self.buffer(35), self.buffer(18), scan_root, scan_leaf, scan_overflow,
                       self.buffer(67), self.buffer(50)]
        self.assertEqual(self.call(68, 47, *create_text), (0, 1))
        _, _, expected_node = encode_catalog_row(
            "raw_nodes", {"id": 104, "kind": int(NodeKind.TEXT_CONSTANT), "intention": "new", "activated": 1})
        _, _, expected_text = encode_catalog_row("text_constants", {"node_id": 104, "value": "\u00e9"})
        for table, record in ((2, expected_node), (5, expected_text)):
            self.assertEqual(get_rooted_bitmap_value(runtime, private, table, 104, **limits, max_value_bytes=100),
                             record)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **expanded),
                         validate_rooted_bitmap_catalog(runtime, private, **expanded))
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_node(
            runtime, integrated, 104, "\u00e9", "new", **options), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(private, size))
        after = self.contents(integrated, size)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_constant_node(runtime, integrated, 104, "duplicate", "", **options)
        self.assertEqual(self.contents(integrated, size), after)
        for value, changes in ((b"bytes", {}), (123, {}), ("\ud800", {}), ("x" * 4000, {}),
                               ("text", {"max_value_bytes": 19}), ("text", {"max_records": len(rows) + 1}),
                               ("text", {"max_staged_pages": 0})):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_constant_node(runtime, ws, 104, value, "", **(options | changes))
            self.assertEqual(self.contents(ws, size), before)

        def fail_after_constant_node(runtime_arg, library, operation, *arguments):
            result = invoke(runtime_arg, library, operation, *arguments)
            if (library, operation) == (68, 47):
                raise ValueError("Injected constant-node failure")
            return result

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_after_constant_node):
            with self.assertRaisesRegex(ValueError, "Injected constant-node failure"):
                bitmap_directory.stage_rooted_bitmap_constant_node(runtime, ws, 104, "", "", **options)
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_node(runtime, integrated, 104, "", "", **options), 1)
        _, _, empty_text = encode_catalog_row("text_constants", {"node_id": 104, "value": ""})
        self.assertEqual(get_rooted_bitmap_value(runtime, integrated, 5, 104, **limits, max_value_bytes=100),
                         empty_text)
        bad_text = self.buffer(1)
        self.write(bad_text, b"\xff")
        for index, replacement in ((3, 101), (8, bad_text), (11, 10), (19, text)):
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            invalid = create_text.copy()
            invalid[index] = replacement
            if index == 8:
                invalid[9], invalid[10], invalid[14], invalid[19] = 0, 1, self.buffer(17), self.buffer(49)
            self.assertNotEqual(self.call(68, 47, *invalid)[0], 0)
            if index == 8:
                self.assertNotEqual(self.contents(private, size), before)
            self.assertEqual(self.contents(ws, size), before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
                    runtime, ws, **validation), expected)
            self.assertEqual(sum(call.args[1:3] == (68, 56) for call in native.call_args_list), 1)
        self.assertEqual(self.contents(ws, size), before)
        with patch("gubid.migration.ROUTING_CAPACITY", 0):
            for validator in (validate_rooted_bitmap_catalog,
                              bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft):
                with self.assertRaises(ValueError):
                    validator(runtime, ws, **validation)
                self.assertEqual(self.contents(ws, size), before)
        for overrides in ({"max_records": len(rows) - 1}, {"max_total_bytes": total - 1},
                          {"max_value_bytes": 55}):
            for validator in (validate_rooted_bitmap_catalog,
                              bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft):
                with self.assertRaises(ValueError):
                    validator(runtime, ws, **(validation | overrides))
                self.assertEqual(self.contents(ws, size), before)
        invalid_rows = [
            ("raw_nodes", {"id": 102, "kind": int(NodeKind.BLOCK), "intention": "", "activated": 1}),
            ("edges", {"id": -(2**63), "source_id": 103, "target_id": 999, "kind": 2, "position": 0}),
            ("library_imports", {"local_node_id": 999, "library_id": 9, "external_id": 10,
                                 "source": 0, "bundle_version": None}),
        ]
        clone = self.buffer(size)
        for name, row in invalid_rows:
            self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
            table, key, record = encode_catalog_row(name, row)
            stage_rooted_bitmap_inline(runtime, clone, table, key, record, **edit_limits, max_value_bytes=100)
            invalid_before = self.contents(clone, size)
            if name != "edges":
                invalid_reference_args = reference_args.copy()
                invalid_reference_args[0] = clone
                self.assertNotEqual(self.call(68, 51, *invalid_reference_args)[0], 0)
            for validator in (validate_rooted_bitmap_catalog,
                              bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft):
                with self.assertRaises(ValueError):
                    validator(runtime, clone, **(validation | {"max_records": len(rows) + 1,
                                                               "max_total_bytes": total + 100}))
                self.assertEqual(self.contents(clone, size), invalid_before)
        self.assertEqual(self.contents(ws, size), before)
        rng = random.Random(689064)
        accepted = rejected = 0
        for trial in range(32):
            batch = []
            node_ids = list(range(200, 200 + rng.randrange(5)))
            for node_id in node_ids:
                choice = rng.randrange(3)
                if choice == 0:
                    batch.append({"op": "node", "id": node_id, "kind": int(NodeKind.BLOCK),
                                  "intention": rng.choice(("", "node", "\u00e9")), "active": rng.randrange(2)})
                elif choice == 1:
                    batch.append({"op": "integer", "id": node_id,
                                  "value": rng.choice((-(2**63), -1, 0, 2**63 - 1)), "intention": ""})
                else:
                    batch.append({"op": "constant", "id": node_id,
                                  "value": rng.choice(("", "text", "\u00e9")), "intention": ""})
            endpoints = [101, 102, 103, 999, *node_ids]
            for edge_index in range(rng.randrange(4)):
                batch.append({"op": "edge", "id": 20 + edge_index,
                              "source": rng.choice([0, *endpoints]), "target": rng.choice(endpoints),
                              "kind": rng.choice((1, 2)), "position": rng.choice((-(2**63), 0, 1))})
            if trial % 7 == 0 and node_ids:
                batch.append(next(item for item in batch if item["op"] != "edge").copy())
            rng.shuffle(batch)
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            limits_batch = options | {"max_records": len(rows) + 15, "max_total_bytes": total + 1000,
                                      "max_operations": 10}
            try:
                normal_result = bitmap_directory.stage_rooted_bitmap_create_batch(
                    runtime, normal, batch, **limits_batch)
            except ValueError:
                normal_result = None
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    direct_result = bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                        runtime, direct, batch, **limits_batch)
                except ValueError:
                    direct_result = None
            with self.subTest(trial=trial, batch=batch):
                self.assertEqual(direct_result, normal_result)
                self.assertEqual(self.contents(direct, size), self.contents(normal, size))
                if normal_result is None:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), before)
                else:
                    accepted += 1
                self.assertEqual(self.contents(ws, size), before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        rng = random.Random(689066)
        accepted = rejected = 0
        edit_options = options | {"max_records": len(rows) + 10, "max_total_bytes": total + 1000,
                                  "max_edits": 3, "max_edit_bytes": 300}
        candidates = [
            ("metadata", {"singleton": 1, "entry_function_id": rng.choice((101, 999, None)),
                          "language_version": 22, "library_id": None}),
            ("raw_nodes", {"id": 201, "kind": int(NodeKind.BLOCK), "intention": "\u00e9", "activated": 1}),
            ("integer_constants", {"node_id": 102, "value": 2**63 - 1}),
            ("text_constants", {"node_id": 103, "value": "updated"}),
            ("edges", {"id": -1, "source_id": 101, "target_id": 201, "kind": 1, "position": 0}),
            ("edges", {"id": 1, "source_id": 101, "target_id": 102, "kind": 2, "position": -1}),
        ]
        encoded = [encode_catalog_row(name, row) for name, row in candidates]
        for trial in range(24):
            batch = []
            for _ in range(rng.randrange(1, 4)):
                table, key, record = rng.choice(encoded)
                batch.append(("put", table, key, record) if rng.randrange(2) else ("delete", table, key))
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            try:
                normal_result = stage_rooted_bitmap_catalog_edits(runtime, normal, batch, **edit_options)
            except ValueError:
                normal_result = None
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    direct_result = bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                        runtime, direct, batch, **edit_options)
                except ValueError:
                    direct_result = None
            with self.subTest(trial=trial, edits=batch):
                self.assertEqual(direct_result, normal_result)
                self.assertEqual(self.contents(direct, size), self.contents(normal, size))
                if normal_result is None:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), before)
                else:
                    accepted += 1
                self.assertEqual(self.contents(ws, size), before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)

    def test_gubid_draft_catalog_validation_with_bytes_constants(self):
        ranges = [(2, 28, 2)]
        _, _, file_id, cache = self.database(30, ranges, releases={2: tuple(range(3, 30))})
        blank = self.buffer()
        self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
        self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
        _, ws = self.call(18, 1, cache, 28)
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        source, _, _ = self.work(ranges)
        descriptors = self.contents(source, 32)
        tables = tuple((index, index * 2 + 2, index * 2 + 3) for index in range(1, 11))
        limits = dict(max_directory_pages=1, max_ranges=1, max_file_pages=30, max_owned_pages=24)
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 28}
        self.assertEqual(bootstrap_rooted_bitmap_directory(runtime, ws, descriptors, tables, (3,), **edit_limits), 10)
        empty_bytes = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, empty_bytes, 0, size), (0, 0))
        _, _, empty_metadata = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": None, "language_version": 22, "library_id": None},
            table_count=10)
        self.assertEqual(stage_rooted_bitmap_inline(
            runtime, empty_bytes, 1, 1, empty_metadata, **edit_limits, max_value_bytes=100), 1)
        for name, row in (
            ("metadata", {"singleton": 1, "entry_function_id": None, "language_version": 22, "library_id": None}),
            ("raw_nodes", {"id": 101, "kind": int(NodeKind.BYTES_CONSTANT), "intention": "", "activated": 1}),
            ("bytes_constants", {"node_id": 101, "value": b"\x00\xff\x80"}),
        ):
            table, key, record = encode_catalog_row(name, row, table_count=10)
            self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, table, key, record,
                                                        **edit_limits, max_value_bytes=100), 1)
        validation = limits | {"table_count": 10, "max_value_bytes": 100, "max_records": 3,
                               "max_total_bytes": 100}
        expected = validate_rooted_bitmap_catalog(runtime, ws, **validation)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, ws, **validation),
                             expected)
        node_update_limits = validation | {"max_write_set_bytes": size, "max_staged_pages": 28,
                                           "max_total_bytes": 200}
        property_updates = [{"op": "constant", "node": 101, "value": "00ff80"},
                            {"op": "entry", "node": 101},
                            {"op": "intention", "node": 101, "value": "\u00e9"},
                            {"op": "activation", "node": 101, "value": 0}]
        property_direct, property_normal, property_auto = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (property_direct, property_normal, property_auto):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, property_normal, {"format": "gubid-graph-batch", "version": 1, "operations": property_updates},
            **node_update_limits, max_operations=4, max_touched_rows=3, max_edits=3, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                runtime, property_direct, property_updates, **node_update_limits, max_operations=4,
                max_intention_bytes=2, max_constant_bytes=19), {"updates": 4})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, property_auto, property_updates, **node_update_limits, max_operations=4,
                max_intention_bytes=2, max_constant_bytes=19, auto_compact_updates=True, max_compactions=4),
                {"updates": 4})
        for table in (1, 2, 10):
            key = 1 if table == 1 else 101
            self.assertEqual(get_rooted_bitmap_value(runtime, property_direct, table, key, **limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, property_normal, table, key, **limits, max_value_bytes=100))
            self.assertEqual(get_rooted_bitmap_value(runtime, property_auto, table, key, **limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, property_normal, table, key, **limits, max_value_bytes=100))
        large_properties = [{"op": "intention", "node": 101, "value": "i" * 3977},
                            {"op": "constant", "node": 101, "value": "ab" * 3993}]
        allocation_limits = node_update_limits | {"max_value_bytes": 4061, "max_total_bytes": 9000}
        reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, reference, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, reference, {"format": "gubid-graph-batch", "version": 1, "operations": large_properties},
            **allocation_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=9000)
        for reclaim, compact in ((False, False), (False, True), (True, False), (True, True)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                    runtime, target, large_properties, **allocation_limits, max_operations=2,
                    max_intention_bytes=3977, max_constant_bytes=4009, reclaim_replaced_inline=compact,
                    reclaim_overflow=reclaim, allocate_overflow=True), {"updates": 2})
            for table in (2, 10):
                self.assertEqual(get_rooted_bitmap_value(runtime, target, table, 101, **limits, max_value_bytes=4061),
                                 get_rooted_bitmap_value(runtime, reference, table, 101, **limits,
                                                         max_value_bytes=4061))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **limits),
                             bitmap_directory.validate_rooted_bitmap_directory(runtime, reference, **limits))
        graph_allocation_limits = allocation_limits | {"max_records": 4}
        graph_allocation_seed, graph_allocation_reference = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, graph_allocation_seed, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, graph_allocation_seed, [{"op": "edge", "id": -1, "source": 0, "target": 101,
                                                  "kind": 1, "position": 0}],
                **graph_allocation_limits, max_operations=1)
        self.assertEqual(self.call(6, 15, graph_allocation_seed, 0, graph_allocation_reference, 0, size), (0, 0))
        graph_allocation_updates = large_properties + [{"op": "update_edge", "id": -1, "position": 1}]
        stage_rooted_bitmap_graph_batch(
            runtime, graph_allocation_reference,
            {"format": "gubid-graph-batch", "version": 1, "operations": graph_allocation_updates},
            **graph_allocation_limits, max_operations=3, max_touched_rows=3, max_edits=3, max_edit_bytes=9000)
        for auto in (False, True):
            for reclaim in (False, True):
                for compact in (False, True):
                    target = self.buffer(size)
                    self.assertEqual(self.call(6, 15, graph_allocation_seed, 0, target, 0, size), (0, 0))
                    with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                        self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                            runtime, target, graph_allocation_updates, **graph_allocation_limits, max_operations=3,
                            max_intention_bytes=3977, max_constant_bytes=4009, auto_compact_updates=auto,
                            max_compactions=3, reclaim_replaced_inline=compact, reclaim_overflow=reclaim,
                            allocate_overflow=True), {"updates": 3})
                    for table, key in ((2, 101), (10, 101), (8, 2)):
                        self.assertEqual(get_rooted_bitmap_value(runtime, target, table, key, **limits,
                                                                 max_value_bytes=4061),
                                         get_rooted_bitmap_value(runtime, graph_allocation_reference, table, key,
                                                                 **limits, max_value_bytes=4061))
                    self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **limits),
                                     bitmap_directory.validate_rooted_bitmap_directory(
                                         runtime, graph_allocation_reference, **limits))
        phase_allocation_reference = self.buffer(size)
        self.assertEqual(self.call(6, 15, graph_allocation_reference, 0, phase_allocation_reference, 0, size), (0, 0))
        allocation_removals = [{"op": "remove_edge", "id": -1}]
        stage_rooted_bitmap_graph_batch(
            runtime, phase_allocation_reference,
            {"format": "gubid-graph-batch", "version": 1, "operations": allocation_removals},
            **graph_allocation_limits, max_operations=1, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        for auto in (False, True):
            for reclaim in (False, True):
                for compact in (False, True):
                    target = self.buffer(size)
                    self.assertEqual(self.call(6, 15, graph_allocation_seed, 0, target, 0, size), (0, 0))
                    with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                        self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                            runtime, target, graph_allocation_updates, allocation_removals,
                            **graph_allocation_limits, max_operations=4, max_intention_bytes=3977,
                            max_constant_bytes=4009, auto_compact_updates=auto, max_compactions=3,
                            reclaim_replaced_inline=compact, reclaim_overflow=reclaim, allocate_overflow=True),
                            {"updates": 3, "nodes": 0, "edges": 1, "bindings": 0})
                    for table in (2, 10):
                        self.assertEqual(get_rooted_bitmap_value(runtime, target, table, 101, **limits,
                                                                 max_value_bytes=4061),
                                         get_rooted_bitmap_value(runtime, phase_allocation_reference, table, 101,
                                                                 **limits, max_value_bytes=4061))
                    self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **limits),
                                     bitmap_directory.validate_rooted_bitmap_directory(
                                         runtime, phase_allocation_reference, **limits))
        allocation_creations = [{"op": "edge", "id": -1, "source": 0, "target": 101,
                                 "kind": 1, "position": 0}]
        for reclaim in (False, True):
            for compact in (False, True):
                target = self.buffer(size)
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
                with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, target, allocation_creations, graph_allocation_updates, allocation_removals,
                        **graph_allocation_limits, max_operations=5, max_intention_bytes=3977,
                        max_constant_bytes=4009, reclaim_replaced_inline=compact, reclaim_overflow=reclaim,
                        allocate_overflow=True),
                        {"created_nodes": 0, "created_edges": 1, "updates": 3,
                         "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
                for table in (2, 10):
                    self.assertEqual(get_rooted_bitmap_value(runtime, target, table, 101, **limits,
                                                             max_value_bytes=4061),
                                     get_rooted_bitmap_value(runtime, phase_allocation_reference, table, 101,
                                                             **limits, max_value_bytes=4061))
                self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **limits),
                                 bitmap_directory.validate_rooted_bitmap_directory(
                                     runtime, phase_allocation_reference, **limits))
        allocation_compaction_modes = (
            {"compactions": [(2, 101)], "max_compactions": 1},
            {"auto_compact_creations": True, "max_compactions": 1},
            {"auto_compact_creations": True, "max_compactions": 1,
             "auto_compact_updates": True, "max_update_compactions": 3},
            {"compactions": [(2, 101)], "max_compactions": 1,
             "auto_compact_updates": True, "max_update_compactions": 3},
        )
        for mode in allocation_compaction_modes:
            for reclaim in (False, True):
                for compact in (False, True):
                    target = self.buffer(size)
                    self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
                    with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                            runtime, target, allocation_creations, graph_allocation_updates, allocation_removals,
                            **graph_allocation_limits, max_operations=5, max_intention_bytes=3977,
                            max_constant_bytes=4009, reclaim_replaced_inline=compact, reclaim_overflow=reclaim,
                            allocate_overflow=True, **mode),
                            {"created_nodes": 0, "created_edges": 1, "updates": 3,
                             "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
                    for table in (2, 10):
                        self.assertEqual(get_rooted_bitmap_value(runtime, target, table, 101, **limits,
                                                                 max_value_bytes=4061),
                                         get_rooted_bitmap_value(runtime, phase_allocation_reference, table, 101,
                                                                 **limits, max_value_bytes=4061))
                    self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **limits),
                                     bitmap_directory.validate_rooted_bitmap_directory(
                                         runtime, phase_allocation_reference, **limits))
        update_invalid = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, update_invalid, 0, size), (0, 0))
        update_invalid_before = self.contents(update_invalid, size)
        update_directory = self.buffer()
        self.assertEqual(self.call(18, 4, ws, 1, update_directory)[0], 0)
        packed_updates = bitmap_directory._pack_property_updates(property_updates, 4, 2, 19, allow_edges=True)
        for data in (bytes(packed_updates[:15]),
                     (4).to_bytes(8, "little") + bytes(packed_updates[8:]),
                     bytes(packed_updates[:8]) + (1).to_bytes(8, "little") + bytes(packed_updates[16:])):
            private, source = self.buffer(size), self.buffer(len(data))
            self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
            self.write(source, data)
            raw = [private, update_directory, 10, source, 4, 100, 28, 8, 200, 4096 * 507,
                   self.buffer(16), 2, 19, 4]
            self.assertNotEqual(self.call(68, 88, *raw)[0], 0)
            self.assertEqual(self.contents(ws, size), update_invalid_before)
        source = self.buffer(len(packed_updates))
        self.write(source, packed_updates)
        raw = [update_invalid, update_directory, 10, source, 4, 100, 28, 8, 200, 4096 * 507,
               self.buffer(16), 2, 19, 4]
        for index, replacement in ((3, update_invalid), (10, update_directory)):
            invalid = raw.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 88, *invalid)[0], 0)
            self.assertEqual(self.contents(update_invalid, size), update_invalid_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, update_invalid, [], **node_update_limits, max_operations=0,
                max_intention_bytes=0, max_constant_bytes=0, auto_compact_updates=True, max_compactions=0),
                {"updates": 0})
            for batch, limit, options in (
                    (property_updates, 4, {"auto_compact_updates": True, "max_compactions": 3}),
                    ([{"op": "constant", "node": 999, "value": "00"}], 1,
                     {"auto_compact_updates": True, "max_compactions": 1}),
                    ([{"op": "activation", "node": 101, "value": 0}, {"op": "entry", "node": 999}], 2,
                     {"auto_compact_updates": True, "max_compactions": 2}),
                    ([], 0, {"auto_compact_updates": 1, "max_compactions": 0})):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                        runtime, update_invalid, batch, **node_update_limits, max_operations=limit,
                        max_intention_bytes=2, max_constant_bytes=19, **options)
                self.assertEqual(self.contents(update_invalid, size), update_invalid_before)
        update_fragmented, update_normal = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, update_fragmented, 0, size), (0, 0))
        _, _, temporary_node = encode_catalog_row(
            "raw_nodes", {"id": 102, "kind": int(NodeKind.BLOCK), "intention": "x" * 1800, "activated": 1},
            table_count=10)
        self.assertEqual(stage_rooted_bitmap_inline(
            runtime, update_fragmented, 2, 102, temporary_node, **edit_limits, max_value_bytes=4008), 1)
        wide_limits = node_update_limits | {"max_value_bytes": 4008, "max_records": 8, "max_total_bytes": 8000}
        stage_rooted_bitmap_catalog_edits(runtime, update_fragmented, [("delete", 2, 102)],
                                          **wide_limits, max_edits=1, max_edit_bytes=0)
        _, _, removable_node = encode_catalog_row(
            "raw_nodes", {"id": 1000001, "kind": int(NodeKind.BLOCK), "intention": "", "activated": 1},
            table_count=10)
        self.assertEqual(stage_rooted_bitmap_inline(
            runtime, update_fragmented, 2, 1000001, removable_node, **edit_limits, max_value_bytes=4008), 1)
        update_before = self.contents(update_fragmented, size)
        self.assertEqual(self.call(6, 15, update_fragmented, 0, update_normal, 0, size), (0, 0))
        growing_update = [{"op": "intention", "node": 101, "value": "z" * 3000}]
        stage_rooted_bitmap_graph_batch(
            runtime, update_normal, {"format": "gubid-graph-batch", "version": 1, "operations": growing_update},
            **wide_limits, max_operations=1, max_touched_rows=1, max_edits=1, max_edit_bytes=4008)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                    runtime, update_fragmented, growing_update, **wide_limits, max_operations=1,
                    max_intention_bytes=3000, max_constant_bytes=0)
            self.assertEqual(self.contents(update_fragmented, size), update_before)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                    runtime, update_fragmented, growing_update, **wide_limits, max_operations=1,
                    max_intention_bytes=3000, max_constant_bytes=0, auto_compact_updates=True, max_compactions=0)
            self.assertEqual(self.contents(update_fragmented, size), update_before)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, update_fragmented, growing_update, **wide_limits, max_operations=1,
                max_intention_bytes=3000, max_constant_bytes=0, auto_compact_updates=True, max_compactions=1),
                {"updates": 1})
        self.assertEqual(get_rooted_bitmap_value(runtime, update_fragmented, 2, 101, **limits, max_value_bytes=4008),
                         get_rooted_bitmap_value(runtime, update_normal, 2, 101, **limits, max_value_bytes=4008))
        ordered_normal, ordered_auto = self.buffer(size), self.buffer(size)
        for target in (ordered_normal, ordered_auto):
            self.write(target, update_before)
        ordered_growth = [{"op": "intention", "node": 101, "value": "a" * 2000},
                          {"op": "intention", "node": 101, "value": "b" * 3500}]
        packed_growth = bitmap_directory._pack_node_updates(ordered_growth, 2, 5500)
        source = self.buffer(len(packed_growth))
        self.write(source, packed_growth)
        raw = [ordered_auto, update_directory, 10, source, 2, 4008, 28, 8, 8000, 4096 * 507,
               self.buffer(16), 5500]
        for index, replacement in ((3, ordered_auto), (10, update_directory), (6, 0)):
            invalid = raw.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 93, *invalid)[0], 0)
            self.assertEqual(self.contents(ordered_auto, size), update_before)
        stage_rooted_bitmap_graph_batch(
            runtime, ordered_normal, {"format": "gubid-graph-batch", "version": 1, "operations": ordered_growth},
            **wide_limits, max_operations=2, max_touched_rows=1, max_edits=1, max_edit_bytes=4008)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                    runtime, ordered_auto, ordered_growth, **wide_limits, max_operations=2, max_update_bytes=5500)
            self.assertEqual(self.contents(ordered_auto, size), update_before)
            for bad, byte_limit in ((ordered_growth, 5499),
                                    ([ordered_growth[0], {"op": "activation", "node": 999, "value": 0}], 2000)):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                        runtime, ordered_auto, bad, **wide_limits, max_operations=2, max_update_bytes=byte_limit,
                        reclaim_replaced_inline=True)
                self.assertEqual(self.contents(ordered_auto, size), update_before)
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                    runtime, ordered_auto, ordered_growth, **wide_limits, max_operations=2, max_update_bytes=5500,
                    reclaim_replaced_inline=True), {"updates": 2})
            self.assertEqual(sum(call.args[1:3] == (68, 93) for call in native.call_args_list), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, ordered_auto, 2, 101, **limits, max_value_bytes=4008),
                         get_rooted_bitmap_value(runtime, ordered_normal, 2, 101, **limits, max_value_bytes=4008))
        update_remove_normal, update_remove_auto = self.buffer(size), self.buffer(size)
        for target in (update_remove_normal, update_remove_auto):
            self.write(target, update_before)
        growing_removal = [{"op": "remove_node", "node": 1000001}]
        stage_rooted_bitmap_graph_batch(
            runtime, update_remove_normal, {"format": "gubid-graph-batch", "version": 1,
                                            "operations": growing_update + growing_removal},
            **wide_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=4008)
        raw = [update_remove_auto, update_directory, 10, self.buffer(0), self.buffer(1), 2, 4008, 28,
               8, 8000, 4096 * 507, self.buffer(16), self.buffer(16), 3000, 0, 1]
        self.assertNotEqual(self.call(68, 89, *raw)[0], 0)
        self.assertEqual(self.contents(update_remove_auto, size), update_before)
        raw[4] = self.buffer(0)
        raw[12] = raw[11]
        self.assertNotEqual(self.call(68, 89, *raw)[0], 0)
        self.assertEqual(self.contents(update_remove_auto, size), update_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            empty_update_remove = self.buffer(size)
            self.write(empty_update_remove, update_before)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                runtime, empty_update_remove, [], [], **wide_limits, max_operations=0, max_intention_bytes=0,
                max_constant_bytes=0, auto_compact_updates=True, max_compactions=0),
                {"updates": 0, "nodes": 0, "edges": 0, "bindings": 0})
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                    runtime, update_remove_auto, growing_update, growing_removal, **wide_limits, max_operations=2,
                    max_intention_bytes=3000, max_constant_bytes=0, auto_compact_updates=True, max_compactions=0)
            self.assertEqual(self.contents(update_remove_auto, size), update_before)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                    runtime, update_remove_auto, growing_update, [{"op": "remove_node", "node": 999}],
                    **wide_limits, max_operations=2, max_intention_bytes=3000, max_constant_bytes=0,
                    auto_compact_updates=True, max_compactions=1)
            self.assertEqual(self.contents(update_remove_auto, size), update_before)
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                    runtime, update_remove_auto, growing_update, growing_removal, **wide_limits, max_operations=2,
                    max_intention_bytes=3000, max_constant_bytes=0, auto_compact_updates=True, max_compactions=1),
                    {"updates": 1, "nodes": 1, "edges": 0, "bindings": 0})
            self.assertEqual(sum(call.args[1:3] == (68, 89) for call in native.call_args_list), 1)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, update_remove_normal, range(1, 11),
                **dict(max_value_bytes=4008, max_records=8, max_total_bytes=8000))) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, update_remove_auto, range(1, 11),
                **dict(max_value_bytes=4008, max_records=8, max_total_bytes=8000))) as b:
            self.assertEqual(list(a), list(b))
        combined_normal, combined_auto, combined_update_only, combined_selected = (self.buffer(size) for _ in range(4))
        for target in (combined_normal, combined_auto, combined_update_only, combined_selected):
            self.write(target, update_before)
        new_edge = [{"op": "edge", "id": 7, "source": 0, "target": 1000001, "kind": 1, "position": 0}]
        combined_removals = [{"op": "remove_edge", "id": 7}, *growing_removal]
        bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, combined_normal, new_edge, **wide_limits, max_operations=1)
        stage_rooted_bitmap_graph_batch(
            runtime, combined_normal, {"format": "gubid-graph-batch", "version": 1,
                                       "operations": growing_update + combined_removals},
            **wide_limits, max_operations=3, max_touched_rows=3, max_edits=3, max_edit_bytes=4008)
        raw = [combined_auto, update_directory, 10, self.buffer(0), self.buffer(0), self.buffer(1), 4, 4008, 28,
               8, 8000, 4096 * 507, self.buffer(16), self.buffer(16), 3000, 0, 1, 1]
        self.assertNotEqual(self.call(68, 90, *raw)[0], 0)
        self.assertEqual(self.contents(combined_auto, size), update_before)
        raw[5] = self.buffer(0)
        for index, replacement in ((4, raw[3]), (13, raw[12])):
            invalid = raw.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 90, *invalid)[0], 0)
            self.assertEqual(self.contents(combined_auto, size), update_before)
        raw_selected = [combined_auto, update_directory, 10, self.buffer(0), self.buffer(0),
                        self.buffer(0), self.buffer(1), 0, 4, 4008, 28, 8, 8000, 4096 * 507,
                        self.buffer(16), self.buffer(16), 3000, 0, 1]
        self.assertNotEqual(self.call(68, 91, *raw_selected)[0], 0)
        self.assertEqual(self.contents(combined_auto, size), update_before)
        raw_selected[6] = self.buffer(0)
        for index, replacement in ((4, raw_selected[3]), (15, raw_selected[14])):
            invalid = raw_selected.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 91, *invalid)[0], 0)
            self.assertEqual(self.contents(combined_auto, size), update_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            empty_combined = self.buffer(size)
            self.write(empty_combined, update_before)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, empty_combined, [], [], [], **wide_limits, max_operations=0,
                max_intention_bytes=0, max_constant_bytes=0, auto_compact_creations=True, max_compactions=0,
                auto_compact_updates=True, max_update_compactions=0),
                {"created_nodes": 0, "created_edges": 0, "updates": 0,
                 "removed_nodes": 0, "removed_edges": 0, "removed_bindings": 0})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, empty_combined, [], [], [], **wide_limits, max_operations=0,
                max_intention_bytes=0, max_constant_bytes=0,
                auto_compact_updates=True, max_update_compactions=0),
                {"created_nodes": 0, "created_edges": 0, "updates": 0,
                 "removed_nodes": 0, "removed_edges": 0, "removed_bindings": 0})
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, combined_auto, new_edge, [{"op": "constant", "node": 999, "value": "00"}], [],
                    **wide_limits, max_operations=2, max_intention_bytes=0, max_constant_bytes=17,
                    auto_compact_creations=True, max_compactions=1,
                    auto_compact_updates=True, max_update_compactions=1)
            self.assertEqual(self.contents(combined_auto, size), update_before)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, combined_auto, [], [], [], **wide_limits, max_operations=0,
                    max_intention_bytes=0, max_constant_bytes=0, auto_compact_updates=1)
            self.assertEqual(self.contents(combined_auto, size), update_before)
            for creation_limit, update_limit in ((0, 1), (1, 0)):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, combined_auto, new_edge, growing_update, combined_removals,
                        **wide_limits, max_operations=4, max_intention_bytes=3000, max_constant_bytes=0,
                        auto_compact_creations=True, max_compactions=creation_limit,
                        auto_compact_updates=True, max_update_compactions=update_limit)
                self.assertEqual(self.contents(combined_auto, size), update_before)
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, combined_auto, new_edge, growing_update, combined_removals,
                    **wide_limits, max_operations=4, max_intention_bytes=3000, max_constant_bytes=0,
                    auto_compact_creations=True, max_compactions=1,
                    auto_compact_updates=True, max_update_compactions=1),
                    {"created_nodes": 0, "created_edges": 1, "updates": 1,
                     "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
            self.assertEqual(sum(call.args[1:3] == (68, 90) for call in native.call_args_list), 1)
            for target, selections in ((combined_update_only, []), (combined_selected, [(3, 7)])):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, target, new_edge, [{"op": "constant", "node": 999, "value": "00"}], [],
                        **wide_limits, max_operations=2, max_intention_bytes=0, max_constant_bytes=17,
                        compactions=selections, max_compactions=len(selections),
                        auto_compact_updates=True, max_update_compactions=1)
                self.assertEqual(self.contents(target, size), update_before)
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, target, new_edge, growing_update, combined_removals,
                        **wide_limits, max_operations=4, max_intention_bytes=3000, max_constant_bytes=0,
                        compactions=selections, max_compactions=len(selections),
                        auto_compact_updates=True, max_update_compactions=0)
                self.assertEqual(self.contents(target, size), update_before)
                with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, target, new_edge, growing_update, combined_removals,
                        **wide_limits, max_operations=4, max_intention_bytes=3000, max_constant_bytes=0,
                        compactions=selections, max_compactions=len(selections),
                        auto_compact_updates=True, max_update_compactions=1),
                        {"created_nodes": 0, "created_edges": 1, "updates": 1,
                         "removed_nodes": 1, "removed_edges": 1, "removed_bindings": 0})
                self.assertEqual(sum(call.args[1:3] == (68, 91) for call in native.call_args_list), 1)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, combined_normal, range(1, 11),
                **dict(max_value_bytes=4008, max_records=8, max_total_bytes=8000))) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, combined_auto, range(1, 11),
                **dict(max_value_bytes=4008, max_records=8, max_total_bytes=8000))) as b:
            self.assertEqual(list(a), list(b))
        for target in (combined_update_only, combined_selected):
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, combined_normal, range(1, 11),
                    **dict(max_value_bytes=4008, max_records=8, max_total_bytes=8000))) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 11),
                    **dict(max_value_bytes=4008, max_records=8, max_total_bytes=8000))) as b:
                self.assertEqual(list(a), list(b))
        property_seed = self.contents(ws, size)
        property_rng = random.Random(681077)
        property_batches = [[], property_updates, [{"op": "entry", "node": 999}]]
        for _ in range(12):
            batch = []
            for _ in range(property_rng.randrange(1, 4)):
                choice = property_rng.randrange(4)
                if choice == 0:
                    batch.append({"op": "constant", "node": 101,
                                  "value": property_rng.choice(("", "00", "fF80", "0"))})
                elif choice == 1:
                    batch.append({"op": "intention", "node": property_rng.choice((101, 999)),
                                  "value": property_rng.choice(("", "x", "\u00e9"))})
                elif choice == 2:
                    batch.append({"op": "activation", "node": property_rng.choice((101, 999)),
                                  "value": property_rng.randrange(2)})
                else:
                    batch.append({"op": "entry", "node": property_rng.choice((None, 101, 999))})
            property_batches.append(batch)
        accepted = rejected = 0
        for trial, batch in enumerate(property_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **node_update_limits, max_operations=4, max_touched_rows=3, max_edits=3, max_edit_bytes=100)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                        runtime, direct, batch, **node_update_limits, max_operations=4,
                        max_intention_bytes=20, max_constant_bytes=100)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, property_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=3, max_total_bytes=200)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 11), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 11), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), property_seed)
                    self.assertEqual(self.contents(direct, size), property_seed)
                self.assertEqual(self.contents(ws, size), property_seed)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        metadata_operations = [{"op": "library_id", "value": 2}, {"op": "entry", "node": 101},
                               {"op": "entry", "node": None}]
        metadata_direct, metadata_normal = self.buffer(size), self.buffer(size)
        for target in (metadata_direct, metadata_normal):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, metadata_normal, {"format": "gubid-graph-batch", "version": 1, "operations": metadata_operations},
            **node_update_limits, max_operations=3, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                runtime, metadata_direct, metadata_operations, **node_update_limits, max_operations=3), {"updates": 3})
        self.assertEqual(get_rooted_bitmap_value(runtime, metadata_direct, 1, 1, **limits, max_value_bytes=100),
                         get_rooted_bitmap_value(runtime, metadata_normal, 1, 1, **limits, max_value_bytes=100))
        metadata_seed = self.contents(ws, size)
        metadata_rng = random.Random(681073)
        metadata_batches = [[], metadata_operations, [{"op": "entry", "node": 999}]]
        for _ in range(12):
            batch = []
            for _ in range(metadata_rng.randrange(1, 4)):
                if metadata_rng.randrange(2):
                    batch.append({"op": "entry", "node": metadata_rng.choice((None, 101, 999))})
                else:
                    batch.append({"op": "library_id", "value": metadata_rng.choice((0, 1, 2**63 - 1))})
            metadata_batches.append(batch)
        accepted = rejected = 0
        for trial, batch in enumerate(metadata_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **node_update_limits, max_operations=3, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_metadata_updates_gubid_draft(
                        runtime, direct, batch, **node_update_limits, max_operations=3)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, metadata_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=3, max_total_bytes=200)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 11), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 11), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), metadata_seed)
                    self.assertEqual(self.contents(direct, size), metadata_seed)
                self.assertEqual(self.contents(ws, size), metadata_seed)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        constant_updates = [{"op": "constant", "node": 101, "value": ""},
                            {"op": "constant", "node": 101, "value": "00Ff80"}]
        constant_direct, constant_normal = self.buffer(size), self.buffer(size)
        for target in (constant_direct, constant_normal):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, constant_normal, {"format": "gubid-graph-batch", "version": 1, "operations": constant_updates},
            **node_update_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")), \
             patch.object(bitmap_directory, "_get_validated_rooted_bitmap_value",
                          side_effect=AssertionError("Python must not resolve string node kinds")), \
             patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                runtime, constant_direct, constant_updates, **node_update_limits, max_operations=2,
                max_update_bytes=35), {"updates": 2})
        self.assertEqual(sum(call.args[1:3] == (68, 76) for call in native.call_args_list), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, constant_direct, 10, 101, **limits, max_value_bytes=100),
                         get_rooted_bitmap_value(runtime, constant_normal, 10, 101, **limits, max_value_bytes=100))
        wide_constant_limits = node_update_limits | {"max_value_bytes": 4008, "max_total_bytes": 8000}
        growing_bytes = [{"op": "constant", "node": 101, "value": "ab" * 2000},
                         {"op": "constant", "node": 101, "value": "cd" * 3500}]
        growing_normal, growing_direct = self.buffer(size), self.buffer(size)
        for target in (growing_normal, growing_direct):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        growing_before = self.contents(growing_direct, size)
        directory, source, totals = self.buffer(4096), self.buffer(1), self.buffer(16)
        self.assertEqual(self.call(18, 4, growing_direct, 1, directory), (0, 1))
        raw = [growing_direct, directory, 10, source, 2, 4008, 28, 8, 8000, 4096 * 507, totals, 5532]
        for operation in (94, 95):
            for index, replacement in ((3, growing_direct), (10, directory), (3, source)):
                invalid = raw.copy()
                invalid[index] = replacement
                self.assertNotEqual(self.call(68, operation, *invalid)[0], 0)
                self.assertEqual(self.contents(growing_direct, size), growing_before)
        stage_rooted_bitmap_graph_batch(
            runtime, growing_normal, {"format": "gubid-graph-batch", "version": 1, "operations": growing_bytes},
            **wide_constant_limits, max_operations=2, max_touched_rows=1, max_edits=1, max_edit_bytes=4008)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, growing_direct, growing_bytes, **wide_constant_limits, max_operations=2,
                    max_update_bytes=5532)
            self.assertEqual(self.contents(growing_direct, size), growing_before)
            for updates, byte_limit in ((growing_bytes, 5531),
                                        ([growing_bytes[0], {"op": "constant", "node": 101, "value": "0"}],
                                         5532)):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                        runtime, growing_direct, updates, **wide_constant_limits, max_operations=2,
                        max_update_bytes=byte_limit, reclaim_replaced_inline=True)
                self.assertEqual(self.contents(growing_direct, size), growing_before)
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, growing_direct, growing_bytes, **wide_constant_limits, max_operations=2,
                    max_update_bytes=5532, reclaim_replaced_inline=True), {"updates": 2})
            self.assertEqual(sum(call.args[1:3] == (68, 95) for call in native.call_args_list), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, growing_direct, 10, 101, **limits, max_value_bytes=4008),
                         get_rooted_bitmap_value(runtime, growing_normal, 10, 101, **limits, max_value_bytes=4008))
        property_growth = [
            {"op": "intention", "node": 101, "value": "i" * 2000},
            growing_bytes[0],
            {"op": "intention", "node": 101, "value": "j" * 3500},
            growing_bytes[1],
            {"op": "library_id", "value": 2},
        ]
        property_normal, property_direct = self.buffer(size), self.buffer(size)
        for target in (property_normal, property_direct):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        property_before = self.contents(property_direct, size)
        stage_rooted_bitmap_graph_batch(
            runtime, property_normal, {"format": "gubid-graph-batch", "version": 1, "operations": property_growth},
            **wide_limits, max_operations=5, max_touched_rows=3, max_edits=3, max_edit_bytes=8000)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                    runtime, property_direct, property_growth, **wide_limits, max_operations=5,
                    max_intention_bytes=5500, max_constant_bytes=5532)
            self.assertEqual(self.contents(property_direct, size), property_before)
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                    runtime, property_direct, property_growth, **wide_limits, max_operations=5,
                    max_intention_bytes=5500, max_constant_bytes=5532, reclaim_replaced_inline=True),
                    {"updates": 5})
            self.assertEqual(sum(call.args[1:3] == (68, 97) for call in native.call_args_list), 1)
        scan = dict(max_value_bytes=4008, max_records=8, max_total_bytes=8000)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, property_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, property_direct, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        for compact in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                    runtime, target, property_growth, **wide_limits, max_operations=5, max_intention_bytes=5500,
                    max_constant_bytes=5532, auto_compact_updates=compact, max_compactions=5 if compact else 0,
                    reclaim_replaced_inline=True), {"updates": 5})
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, property_normal, range(1, 11), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 11), **scan)) as b:
                self.assertEqual(list(a), list(b))
        phase_seed, phase_normal = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, phase_seed, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, phase_seed, [{"op": "node", "id": 1000001, "kind": int(NodeKind.BLOCK),
                                       "intention": ""}], **wide_limits, max_operations=1)
        self.assertEqual(self.call(6, 15, phase_seed, 0, phase_normal, 0, size), (0, 0))
        removals = [{"op": "remove_node", "node": 1000001}]
        stage_rooted_bitmap_graph_batch(
            runtime, phase_normal,
            {"format": "gubid-graph-batch", "version": 1, "operations": property_growth + removals},
            **wide_limits, max_operations=6, max_touched_rows=4, max_edits=4, max_edit_bytes=8000)
        for compact in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, phase_seed, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                    runtime, target, property_growth, removals, **wide_limits, max_operations=6,
                    max_intention_bytes=5500, max_constant_bytes=5532, auto_compact_updates=compact,
                    max_compactions=5 if compact else 0, reclaim_replaced_inline=True),
                    {"updates": 5, "nodes": 1, "edges": 0, "bindings": 0})
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, phase_normal, range(1, 11), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 11), **scan)) as b:
                self.assertEqual(list(a), list(b))
        new_id = 1000002
        creations = [{"op": "constant", "id": new_id, "value": b"", "intention": ""}]
        updates = property_growth + [{"op": "constant", "node": new_id, "value": "aabb"}]
        deletes = [{"op": "remove_node", "node": new_id}]
        create_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, create_normal, 0, size), (0, 0))
        bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, create_normal, creations, **wide_limits, max_operations=1)
        stage_rooted_bitmap_graph_batch(
            runtime, create_normal, {"format": "gubid-graph-batch", "version": 1, "operations": updates + deletes},
            **wide_limits, max_operations=7, max_touched_rows=5, max_edits=5, max_edit_bytes=8000)
        for creation_auto, update_auto in ((False, False), (True, False), (True, True), (False, True)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, target, creations, updates, deletes, **wide_limits, max_operations=8,
                    max_intention_bytes=5500, max_constant_bytes=5550, auto_compact_creations=creation_auto,
                    auto_compact_updates=update_auto, max_compactions=2, max_update_compactions=6,
                    reclaim_replaced_inline=True),
                    {"created_nodes": 1, "created_edges": 0, "updates": 6,
                     "removed_nodes": 1, "removed_edges": 0, "removed_bindings": 0})
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, create_normal, range(1, 11), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 11), **scan)) as b:
                self.assertEqual(list(a), list(b))
        constant_before = self.contents(constant_direct, size)
        with self.assertRaises(ValueError):
            bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                runtime, constant_direct, constant_updates, **node_update_limits, max_operations=2,
                max_update_bytes=34)
        self.assertEqual(self.contents(constant_direct, size), constant_before)
        for invalid in ("0", "gg", "00 ff", b"\x00"):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, constant_direct, [{"op": "constant", "node": 101, "value": invalid}],
                    **node_update_limits, max_operations=1, max_update_bytes=100)
            self.assertEqual(self.contents(constant_direct, size), constant_before)
        constant_seed = self.contents(ws, size)
        constant_rng = random.Random(681072)
        constant_batches = [[], constant_updates, [{"op": "constant", "node": 999, "value": "00"}]]
        for _ in range(12):
            batch = [{"op": "constant", "node": constant_rng.choice((101, 101, 999)),
                      "value": constant_rng.choice(("", "00", "Ff80", "0", "zz"))}
                     for _ in range(constant_rng.randrange(1, 4))]
            constant_batches.append(batch)
        accepted = rejected = 0
        for trial, batch in enumerate(constant_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **node_update_limits, max_operations=3, max_touched_rows=3, max_edits=3, max_edit_bytes=100)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                        runtime, direct, batch, **node_update_limits, max_operations=3, max_update_bytes=100)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, constant_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=3, max_total_bytes=200)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 11), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 11), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), constant_seed)
                    self.assertEqual(self.contents(direct, size), constant_seed)
                self.assertEqual(self.contents(ws, size), constant_seed)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        node_operations = [{"op": "intention", "node": 101, "value": "\u00e9"},
                           {"op": "activation", "node": 101, "value": 0}]
        node_direct, node_normal = self.buffer(size), self.buffer(size)
        for target in (node_direct, node_normal):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, node_normal, {"format": "gubid-graph-batch", "version": 1, "operations": node_operations},
            **node_update_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                runtime, node_direct, node_operations, **node_update_limits, max_operations=2, max_update_bytes=2),
                {"updates": 2})
        for table in (2, 10):
            self.assertEqual(get_rooted_bitmap_value(runtime, node_direct, table, 101, **limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, node_normal, table, 101, **limits, max_value_bytes=100))
        automatic = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, automatic, 0, size), (0, 0))
        automatic_before = self.contents(automatic, size)
        automatic_directory = self.buffer(4096)
        self.assertEqual(self.call(18, 4, automatic, 1, automatic_directory), (0, 1))
        root = self.call(70, 4, automatic_directory, 2)[1]
        head = self.call(70, 8, automatic_directory)[1]
        descriptors, _ = bitmap_directory.read_bitmap_directory(runtime, automatic, head, max_pages=1, max_ranges=1)
        sequence, intention = self.buffer(len(descriptors)), self.buffer(4030)
        self.write(sequence, descriptors)
        self.write(intention, b"x" * 4030)
        automatic_args = [automatic, sequence, root, 101, int(NodeKind.BYTES_CONSTANT), 1, intention, 0, 4030,
                          10, node_update_limits["max_staged_pages"], 2]
        invalid = automatic_args.copy()
        invalid[9] = 9
        self.assertNotEqual(self.call(68, 141, *invalid)[0], 0)
        self.assertEqual(self.contents(automatic, size), automatic_before)
        self.assertEqual(self.call(68, 141, *automatic_args), (0, 0))
        _, _, expected_node = encode_catalog_row(
            "raw_nodes", {"id": 101, "kind": int(NodeKind.BYTES_CONSTANT), "intention": "x" * 4030, "activated": 1},
            table_count=10)
        automatic_owner = limits | {"max_owned_pages": 26}
        self.assertEqual(get_rooted_bitmap_value(runtime, automatic, 2, 101, **automatic_owner,
                                                 max_value_bytes=len(expected_node)), expected_node)
        bitmap_directory.validate_rooted_bitmap_directory(runtime, automatic, **automatic_owner)
        automatic_limits = node_update_limits | {"max_owned_pages": 26, "max_value_bytes": len(expected_node),
                                                  "max_total_bytes": 6000}
        for reclaim, compact in ((False, False), (False, True), (True, False), (True, True)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                    runtime, target, [{"op": "intention", "node": 101, "value": "x" * 4030}],
                    **automatic_limits, max_operations=1, max_update_bytes=4030, allocate_overflow=True,
                    reclaim_replaced_inline=compact, reclaim_overflow=reclaim), {"updates": 1})
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 2, 101, **automatic_owner,
                                                     max_value_bytes=len(expected_node)), expected_node)
            bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **automatic_owner)
        automatic_constant = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, automatic_constant, 0, size), (0, 0))
        constant_directory = self.buffer(4096)
        self.assertEqual(self.call(18, 4, automatic_constant, 1, constant_directory), (0, 1))
        root = self.call(70, 4, constant_directory, 10)[1]
        head = self.call(70, 8, constant_directory)[1]
        descriptors, _ = bitmap_directory.read_bitmap_directory(
            runtime, automatic_constant, head, max_pages=1, max_ranges=1)
        sequence, constant_source = self.buffer(len(descriptors)), self.buffer(4045)
        self.write(sequence, descriptors)
        self.write(constant_source, b"\xa5" * 4045)
        before_constant = self.contents(automatic_constant, size)
        constant_args = [automatic_constant, sequence, root, 101, 10, constant_source, 0, 4045, 10,
                         node_update_limits["max_staged_pages"], 2]
        invalid = constant_args.copy()
        invalid[8] = 9
        self.assertNotEqual(self.call(68, 146, *invalid)[0], 0)
        self.assertEqual(self.contents(automatic_constant, size), before_constant)
        self.assertEqual(self.call(68, 146, *constant_args), (0, 0))
        _, _, expected_constant = encode_catalog_row(
            "bytes_constants", {"node_id": 101, "value": b"\xa5" * 4045}, table_count=10)
        self.assertEqual(get_rooted_bitmap_value(runtime, automatic_constant, 10, 101, **automatic_owner,
                                                 max_value_bytes=len(expected_constant)), expected_constant)
        bitmap_directory.validate_rooted_bitmap_directory(runtime, automatic_constant, **automatic_owner)
        constant_limits = node_update_limits | {"max_owned_pages": 26, "max_value_bytes": len(expected_constant),
                                                 "max_total_bytes": 6000}
        for reclaim, compact in ((False, False), (False, True), (True, False), (True, True)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, target, [{"op": "constant", "node": 101, "value": "a5" * 4045}],
                    **constant_limits, max_operations=1, max_update_bytes=len(expected_constant),
                    allocate_overflow=True, reclaim_replaced_inline=compact, reclaim_overflow=reclaim),
                    {"updates": 1})
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 10, 101, **automatic_owner,
                                                     max_value_bytes=len(expected_constant)), expected_constant)
            bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **automatic_owner)
        overflow_seed, overflow_normal = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, overflow_seed, 0, size), (0, 0))
        record = get_rooted_bitmap_value(runtime, ws, 2, 101, **limits, max_value_bytes=100)
        overflow_limits = node_update_limits | {"max_owned_pages": 25}
        self.assertEqual(stage_rooted_bitmap_overflow(
            runtime, overflow_seed, 2, 101, record, (24,), **(edit_limits | {"max_owned_pages": 25}),
            max_value_bytes=100), 0)
        self.assertEqual(self.call(6, 15, overflow_seed, 0, overflow_normal, 0, size), (0, 0))
        activation = [{"op": "activation", "node": 101, "value": 0}]
        stage_rooted_bitmap_graph_batch(
            runtime, overflow_normal, {"format": "gubid-graph-batch", "version": 1, "operations": activation},
            **overflow_limits, max_operations=1, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        ownership_limits = limits | {"max_owned_pages": 25}
        old_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, overflow_seed, **ownership_limits)[
            "ordinary_pages"]
        new_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, overflow_normal, **ownership_limits)[
            "ordinary_pages"]
        self.assertEqual(old_count - new_count, 1)
        for compact in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, overflow_seed, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                    runtime, target, activation, **overflow_limits, max_operations=1, max_update_bytes=0,
                    reclaim_replaced_inline=compact, reclaim_overflow=True), {"updates": 1})
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 2, 101, **ownership_limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, overflow_normal, 2, 101, **ownership_limits,
                                                     max_value_bytes=100))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **ownership_limits)[
                "ordinary_pages"], new_count)
        overflow_constant, constant_normal = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, overflow_constant, 0, size), (0, 0))
        record = get_rooted_bitmap_value(runtime, ws, 10, 101, **limits, max_value_bytes=100)
        self.assertEqual(stage_rooted_bitmap_overflow(
            runtime, overflow_constant, 10, 101, record, (24,), **(edit_limits | {"max_owned_pages": 25}),
            max_value_bytes=100), 0)
        self.assertEqual(self.call(6, 15, overflow_constant, 0, constant_normal, 0, size), (0, 0))
        byte_updates = [{"op": "constant", "node": 101, "value": "aabb"},
                        {"op": "constant", "node": 101, "value": "00ff80"}]
        stage_rooted_bitmap_graph_batch(
            runtime, constant_normal, {"format": "gubid-graph-batch", "version": 1, "operations": byte_updates},
            **overflow_limits, max_operations=2, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        for compact in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, overflow_constant, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_updates_gubid_draft(
                    runtime, target, byte_updates, **overflow_limits, max_operations=2, max_update_bytes=37,
                    reclaim_replaced_inline=compact, reclaim_overflow=True), {"updates": 2})
            self.assertEqual(get_rooted_bitmap_value(runtime, target, 10, 101, **ownership_limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, constant_normal, 10, 101, **ownership_limits,
                                                     max_value_bytes=100))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **ownership_limits)[
                "ordinary_pages"], bitmap_directory.validate_rooted_bitmap_directory(
                    runtime, overflow_constant, **ownership_limits)["ordinary_pages"] - 1)
        property_seed, property_normal = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, overflow_constant, 0, property_seed, 0, size), (0, 0))
        node_record = get_rooted_bitmap_value(runtime, ws, 2, 101, **limits, max_value_bytes=100)
        property_limits = node_update_limits | {"max_owned_pages": 26}
        self.assertEqual(stage_rooted_bitmap_overflow(
            runtime, property_seed, 2, 101, node_record, (25,), **(edit_limits | {"max_owned_pages": 26}),
            max_value_bytes=100), 0)
        self.assertEqual(self.call(6, 15, property_seed, 0, property_normal, 0, size), (0, 0))
        mixed = [{"op": "constant", "node": 101, "value": "aa55"},
                 {"op": "activation", "node": 101, "value": 0}]
        stage_rooted_bitmap_graph_batch(
            runtime, property_normal, {"format": "gubid-graph-batch", "version": 1, "operations": mixed},
            **property_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=100)
        owner = limits | {"max_owned_pages": 26}
        before_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, property_seed, **owner)[
            "ordinary_pages"]
        expected_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, property_normal, **owner)[
            "ordinary_pages"]
        self.assertEqual(before_count - expected_count, 2)
        for compact in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, property_seed, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                    runtime, target, mixed, **property_limits, max_operations=2, max_intention_bytes=0,
                    max_constant_bytes=18, reclaim_replaced_inline=compact, reclaim_overflow=True), {"updates": 2})
            for table in (2, 10):
                self.assertEqual(get_rooted_bitmap_value(runtime, target, table, 101, **owner, max_value_bytes=100),
                                 get_rooted_bitmap_value(runtime, property_normal, table, 101, **owner,
                                                         max_value_bytes=100))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **owner)[
                "ordinary_pages"], expected_count)
        graph_seed, graph_normal = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, property_seed, 0, graph_seed, 0, size), (0, 0))
        graph_limits = property_limits | {"max_records": 4}
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, graph_seed, [{"op": "edge", "id": 1, "source": 0, "target": 101,
                                       "kind": 1, "position": 0}], **graph_limits, max_operations=1)
        self.assertEqual(self.call(6, 15, graph_seed, 0, graph_normal, 0, size), (0, 0))
        graph_updates = mixed + [{"op": "update_edge", "id": 1, "position": 1}]
        stage_rooted_bitmap_graph_batch(
            runtime, graph_normal, {"format": "gubid-graph-batch", "version": 1, "operations": graph_updates},
            **graph_limits, max_operations=3, max_touched_rows=3, max_edits=3, max_edit_bytes=150)
        expected_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, graph_normal, **owner)[
            "ordinary_pages"]
        for auto, compact in ((False, False), (False, True), (True, False), (True, True)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, graph_seed, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                    runtime, target, graph_updates, **graph_limits, max_operations=3, max_intention_bytes=0,
                    max_constant_bytes=18, auto_compact_updates=auto, max_compactions=3,
                    reclaim_replaced_inline=compact, reclaim_overflow=True), {"updates": 3})
            scan = dict(max_value_bytes=100, max_records=4, max_total_bytes=200)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, graph_normal, range(1, 11), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 11), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **owner)[
                "ordinary_pages"], expected_count)
        phased_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, graph_normal, 0, phased_normal, 0, size), (0, 0))
        removals = [{"op": "remove_edge", "id": 1}]
        stage_rooted_bitmap_graph_batch(
            runtime, phased_normal, {"format": "gubid-graph-batch", "version": 1, "operations": removals},
            **graph_limits, max_operations=1, max_touched_rows=1, max_edits=1, max_edit_bytes=100)
        phased_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, phased_normal, **owner)[
            "ordinary_pages"]
        for auto, compact in ((False, False), (False, True), (True, False), (True, True)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, graph_seed, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                    runtime, target, graph_updates, removals, **graph_limits, max_operations=4,
                    max_intention_bytes=0, max_constant_bytes=18, auto_compact_updates=auto, max_compactions=3,
                    reclaim_replaced_inline=compact, reclaim_overflow=True),
                    {"updates": 3, "nodes": 0, "edges": 1, "bindings": 0})
            scan = dict(max_value_bytes=100, max_records=4, max_total_bytes=200)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, phased_normal, range(1, 11), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 11), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **owner)[
                "ordinary_pages"], phased_count)
        creations = [{"op": "edge", "id": 2, "source": 0, "target": 101, "kind": 1, "position": 2}]
        creation_limits = graph_limits | {"max_records": 5, "max_total_bytes": 6000}
        creation_normal = self.buffer(size)
        self.assertEqual(self.call(6, 15, graph_seed, 0, creation_normal, 0, size), (0, 0))
        bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
            runtime, creation_normal, creations, **creation_limits, max_operations=1)
        for ops in (graph_updates, removals):
            stage_rooted_bitmap_graph_batch(
                runtime, creation_normal, {"format": "gubid-graph-batch", "version": 1, "operations": ops},
                **creation_limits, max_operations=3, max_touched_rows=3, max_edits=3, max_edit_bytes=150)
        creation_count = bitmap_directory.validate_rooted_bitmap_directory(runtime, creation_normal, **owner)[
            "ordinary_pages"]
        compaction_modes = (
            {},
            {"compactions": [(2, 101)], "max_compactions": 1},
            {"auto_compact_creations": True, "max_compactions": 1},
            {"auto_compact_creations": True, "max_compactions": 1,
             "auto_compact_updates": True, "max_update_compactions": 3},
            {"auto_compact_updates": True, "max_update_compactions": 3},
            {"compactions": [(2, 101)], "max_compactions": 1,
             "auto_compact_updates": True, "max_update_compactions": 3},
        )
        for mode, compact in product(compaction_modes, (False, True)):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, graph_seed, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, target, creations, graph_updates, removals, **creation_limits, max_operations=5,
                    max_intention_bytes=0, max_constant_bytes=18, reclaim_replaced_inline=compact,
                    reclaim_overflow=True, **mode),
                    {"created_nodes": 0, "created_edges": 1, "updates": 3,
                     "removed_nodes": 0, "removed_edges": 1, "removed_bindings": 0})
            scan = dict(max_value_bytes=100, max_records=5, max_total_bytes=300)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, creation_normal, range(1, 11), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 11), **scan)) as b:
                self.assertEqual(list(a), list(b))
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **owner)[
                "ordinary_pages"], creation_count)
        initial = self.contents(ws, size)
        rng = random.Random(681071)
        accepted = rejected = 0
        batches = [[], node_operations, [{"op": "activation", "node": 999, "value": 0}]]
        for _ in range(12):
            batch = []
            for _ in range(rng.randrange(1, 4)):
                node_key = rng.choice((101, 101, 999))
                if rng.randrange(2):
                    batch.append({"op": "intention", "node": node_key, "value": rng.choice(("", "x", "\u00e9"))})
                else:
                    batch.append({"op": "activation", "node": node_key, "value": rng.randrange(2)})
            batches.append(batch)
        for trial, batch in enumerate(batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **node_update_limits, max_operations=3, max_touched_rows=3, max_edits=3, max_edit_bytes=100)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_node_updates_gubid_draft(
                        runtime, direct, batch, **node_update_limits, max_operations=3, max_update_bytes=20)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, node_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    scan = dict(max_value_bytes=100, max_records=3, max_total_bytes=200)
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 11), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 11), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), initial)
                    self.assertEqual(self.contents(direct, size), initial)
                self.assertEqual(self.contents(ws, size), initial)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        remove_id = 1000001
        overflow_remove_seed, overflow_remove_reference = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, empty_bytes, 0, overflow_remove_seed, 0, size), (0, 0))
        overflow_remove_limits = validation | {"max_write_set_bytes": size, "max_staged_pages": 28,
                                              "max_records": 3, "max_value_bytes": 4061,
                                              "max_total_bytes": 9000}
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, overflow_remove_seed,
                [{"op": "constant", "id": remove_id, "value": b"\x00", "intention": ""}],
                **overflow_remove_limits, max_operations=1)
            bitmap_directory.stage_rooted_bitmap_property_batch_gubid_draft(
                runtime, overflow_remove_seed,
                [{"op": "intention", "node": remove_id, "value": "i" * 3977},
                 {"op": "constant", "node": remove_id, "value": "ab" * 3993}],
                **overflow_remove_limits, max_operations=2, max_intention_bytes=3977,
                max_constant_bytes=4009, allocate_overflow=True)
        self.assertEqual(self.call(6, 15, overflow_remove_seed, 0, overflow_remove_reference, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, overflow_remove_reference, {"format": "gubid-graph-batch", "version": 1,
                                                 "operations": [{"op": "remove_node", "node": remove_id}]},
            **overflow_remove_limits, max_operations=1, max_touched_rows=4, max_edits=4, max_edit_bytes=0)
        for physical in (False, True):
            target = self.buffer(size)
            self.assertEqual(self.call(6, 15, overflow_remove_seed, 0, target, 0, size), (0, 0))
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                if physical:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                        runtime, target, [("delete", 2, remove_id), ("delete", 10, remove_id)],
                        **overflow_remove_limits, max_edits=2, max_edit_bytes=0, reclaim_overflow=True), [1, 1])
                else:
                    self.assertEqual(bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                        runtime, target, [{"op": "remove_node", "node": remove_id}],
                        **overflow_remove_limits, max_operations=1, reclaim_overflow=True),
                        {"nodes": 1, "edges": 0, "bindings": 0})
            self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **limits),
                             bitmap_directory.validate_rooted_bitmap_directory(runtime, overflow_remove_reference, **limits))
            scan = dict(max_value_bytes=4061, max_records=3, max_total_bytes=9000)
            with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, target, range(1, 11), **scan)) as a, \
                 closing(bitmap_directory._iter_validated_rooted_catalog_records(
                    runtime, overflow_remove_reference, range(1, 11), **scan)) as b:
                self.assertEqual(list(a), list(b))
        for auto in (False, True):
            for allocate in (False, True):
                for reclaim in (False, True):
                    for compact in (False, True):
                        target = self.buffer(size)
                        self.assertEqual(self.call(6, 15, overflow_remove_seed, 0, target, 0, size), (0, 0))
                        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                            self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                                runtime, target, [], [{"op": "remove_node", "node": remove_id}],
                                **overflow_remove_limits, max_operations=1, max_intention_bytes=0,
                                max_constant_bytes=0, auto_compact_updates=auto, max_compactions=0,
                                reclaim_replaced_inline=compact, reclaim_overflow=reclaim, allocate_overflow=allocate,
                                reclaim_removed_overflow=True),
                                {"updates": 0, "nodes": 1, "edges": 0, "bindings": 0})
                        self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **limits),
                                         bitmap_directory.validate_rooted_bitmap_directory(
                                             runtime, overflow_remove_reference, **limits))
        for allocate in (False, True):
            for reclaim in (False, True):
                for compact in (False, True):
                    target = self.buffer(size)
                    self.assertEqual(self.call(6, 15, overflow_remove_seed, 0, target, 0, size), (0, 0))
                    with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                            runtime, target, [], [], [{"op": "remove_node", "node": remove_id}],
                            **overflow_remove_limits, max_operations=1, max_intention_bytes=0, max_constant_bytes=0,
                            reclaim_replaced_inline=compact, reclaim_overflow=reclaim, allocate_overflow=allocate,
                            reclaim_removed_overflow=True),
                            {"created_nodes": 0, "created_edges": 0, "updates": 0,
                             "removed_nodes": 1, "removed_edges": 0, "removed_bindings": 0})
                    self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **limits),
                                     bitmap_directory.validate_rooted_bitmap_directory(
                                         runtime, overflow_remove_reference, **limits))
        removed_compaction_modes = (
            {"compactions": [(2, remove_id)], "max_compactions": 1},
            {"auto_compact_creations": True, "max_compactions": 0},
            {"auto_compact_creations": True, "max_compactions": 0,
             "auto_compact_updates": True, "max_update_compactions": 0},
            {"compactions": [(2, remove_id)], "max_compactions": 1,
             "auto_compact_updates": True, "max_update_compactions": 0},
        )
        for mode in removed_compaction_modes:
            for allocate in (False, True):
                for reclaim in (False, True):
                    for compact in (False, True):
                        target = self.buffer(size)
                        self.assertEqual(self.call(6, 15, overflow_remove_seed, 0, target, 0, size), (0, 0))
                        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                                runtime, target, [], [], [{"op": "remove_node", "node": remove_id}],
                                **overflow_remove_limits, max_operations=1, max_intention_bytes=0, max_constant_bytes=0,
                                reclaim_replaced_inline=compact, reclaim_overflow=reclaim, allocate_overflow=allocate,
                                reclaim_removed_overflow=True, **mode),
                                {"created_nodes": 0, "created_edges": 0, "updates": 0,
                                 "removed_nodes": 1, "removed_edges": 0, "removed_bindings": 0})
                        self.assertEqual(bitmap_directory.validate_rooted_bitmap_directory(runtime, target, **limits),
                                         bitmap_directory.validate_rooted_bitmap_directory(
                                             runtime, overflow_remove_reference, **limits))
        removal_limits = validation | {"max_write_set_bytes": size, "max_staged_pages": 28,
                                       "max_records": 8, "max_total_bytes": 400}
        largest = [{"op": "constant", "id": remove_id, "value": bytes(range(256)) * 15 + bytes(range(152)),
                    "intention": "i" * (4008 - 32)}]
        self.assertEqual(len(largest[0]["value"]), 4008 - 16)
        largest_normal, largest_direct = self.buffer(size), self.buffer(size)
        for target in (largest_normal, largest_direct):
            self.assertEqual(self.call(6, 15, empty_bytes, 0, target, 0, size), (0, 0))
        large_limits = removal_limits | {"max_value_bytes": 4008, "max_total_bytes": 9000}
        bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, largest_normal, largest, **large_limits, max_operations=1)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, largest_direct, largest, [], [], **large_limits, max_operations=1,
                max_intention_bytes=0, max_constant_bytes=0),
                {"created_nodes": 1, "created_edges": 0, "updates": 0,
                 "removed_nodes": 0, "removed_edges": 0, "removed_bindings": 0})
        large_scan = dict(max_value_bytes=4008, max_records=8, max_total_bytes=9000)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, largest_normal, range(1, 11), **large_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, largest_direct, range(1, 11), **large_scan)) as b:
            self.assertEqual(list(a), list(b))
        fragmented = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, fragmented, 0, size), (0, 0))
        stage_rooted_bitmap_catalog_edits(
            runtime, fragmented, [("delete", 2, 101), ("delete", 10, 101)],
            **removal_limits, max_edits=2, max_edit_bytes=0)
        fragmented_before = self.contents(fragmented, size)
        automatic = self.buffer(size)
        self.assertEqual(self.call(6, 15, fragmented, 0, automatic, 0, size), (0, 0))
        create_auto = self.buffer(size)
        self.assertEqual(self.call(6, 15, fragmented, 0, create_auto, 0, size), (0, 0))
        directory = self.buffer()
        self.assertEqual(self.call(18, 4, fragmented, 1, directory)[0], 0)
        packed, _, _ = bitmap_directory._pack_ordered_graph_creations(largest, 1, 4008, 10)
        malformed = [bytes(packed[:15]), bytes(packed[:32]),
                     bytes(packed[:16] + (3).to_bytes(8, "little") + packed[24:]),
                     bytes(packed[:48] + (6).to_bytes(8, "little") + packed[56:])]
        for data in malformed:
            private, creation = self.buffer(size), self.buffer(len(data))
            self.assertEqual(self.call(6, 15, fragmented, 0, private, 0, size), (0, 0))
            self.write(creation, data)
            raw = [private, directory, 10, creation, self.buffer(0), self.buffer(0), 1, 4008, 28,
                   8, 9000, 4096 * 507, self.buffer(16), self.buffer(16), 0, 0, 2]
            self.assertNotEqual(self.call(68, 87, *raw)[0], 0)
            self.assertEqual(self.contents(fragmented, size), fragmented_before)
        private, creation = self.buffer(size), self.buffer(len(packed))
        self.assertEqual(self.call(6, 15, fragmented, 0, private, 0, size), (0, 0))
        self.write(creation, packed)
        raw = [private, directory, 10, creation, self.buffer(0), self.buffer(0), 1, 4008, 28,
               8, 9000, 4096 * 507, self.buffer(16), self.buffer(16), 0, 0, 2]
        for index, replacement in ((3, private), (13, raw[12])):
            invalid = raw.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 87, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), fragmented_before)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, create_auto, largest, **large_limits, max_operations=1)
            self.assertEqual(self.contents(create_auto, size), fragmented_before)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                    runtime, create_auto, largest, **large_limits, max_operations=1,
                    auto_compact_creations=True, max_compactions=1)
            self.assertEqual(self.contents(create_auto, size), fragmented_before)
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, create_auto, largest, **large_limits, max_operations=1,
                auto_compact_creations=True, max_compactions=2), {"nodes": 1, "edges": 0})
            empty_auto = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, empty_auto, 0, size), (0, 0))
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, empty_auto, [], **removal_limits, max_operations=0,
                auto_compact_creations=True, max_compactions=0), {"nodes": 0, "edges": 0})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, empty_auto, [], [], [], **removal_limits, max_operations=0,
                max_intention_bytes=0, max_constant_bytes=0, auto_compact_creations=True, max_compactions=0),
                {"created_nodes": 0, "created_edges": 0, "updates": 0,
                 "removed_nodes": 0, "removed_edges": 0, "removed_bindings": 0})
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, fragmented, largest, [], [], **large_limits, max_operations=1,
                    max_intention_bytes=0, max_constant_bytes=0)
            self.assertEqual(self.contents(fragmented, size), fragmented_before)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, fragmented, largest, [], [], **large_limits, max_operations=1,
                    max_intention_bytes=0, max_constant_bytes=0, compactions=[(2, remove_id), (10, remove_id)],
                    max_compactions=1)
            for selection in ([(0, 1)], [(11, 1)], [(2, 0)], [(True, 1)], [(2,)], [(2, -1)]):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, fragmented, largest, [], [], **large_limits, max_operations=1,
                        max_intention_bytes=0, max_constant_bytes=0, compactions=selection, max_compactions=1)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, fragmented, largest, [{"op": "entry", "node": 999}], [], **large_limits,
                    max_operations=2, max_intention_bytes=0, max_constant_bytes=0,
                    compactions=[(2, remove_id), (10, remove_id)], max_compactions=2)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, automatic, largest, [], [], **large_limits, max_operations=1, max_intention_bytes=0,
                    max_constant_bytes=0, auto_compact_creations=True, max_compactions=1)
            for options in ({"auto_compact_creations": 1, "max_compactions": 2},
                            {"auto_compact_creations": True, "compactions": [(2, remove_id)], "max_compactions": 2}):
                with self.assertRaises(ValueError):
                    bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                        runtime, automatic, largest, [], [], **large_limits, max_operations=1,
                        max_intention_bytes=0, max_constant_bytes=0, **options)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, automatic, largest, [{"op": "entry", "node": 999}], [], **large_limits,
                    max_operations=2, max_intention_bytes=0, max_constant_bytes=0,
                    auto_compact_creations=True, max_compactions=2)
            self.assertEqual(self.contents(automatic, size), fragmented_before)
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, automatic, largest, [], [], **large_limits, max_operations=1, max_intention_bytes=0,
                    max_constant_bytes=0, auto_compact_creations=True, max_compactions=2),
                    {"created_nodes": 1, "created_edges": 0, "updates": 0,
                     "removed_nodes": 0, "removed_edges": 0, "removed_bindings": 0})
            self.assertEqual(sum(call.args[1:3] == (68, 87) for call in native.call_args_list), 1)
            self.assertEqual(self.contents(fragmented, size), fragmented_before)
            with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                    runtime, fragmented, largest, [], [], **large_limits, max_operations=1,
                    max_intention_bytes=0, max_constant_bytes=0, compactions=[(2, remove_id), (10, remove_id)],
                    max_compactions=2), {"created_nodes": 1, "created_edges": 0, "updates": 0,
                                         "removed_nodes": 0, "removed_edges": 0, "removed_bindings": 0})
            self.assertEqual(sum(call.args[1:3] == (68, 85) for call in native.call_args_list), 1)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, largest_normal, range(1, 11), **large_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, fragmented, range(1, 11), **large_scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, largest_normal, range(1, 11), **large_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, automatic, range(1, 11), **large_scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, largest_normal, range(1, 11), **large_scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, create_auto, range(1, 11), **large_scan)) as b:
            self.assertEqual(list(a), list(b))
        removal_start, sqlite_remove = self.buffer(size), self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, removal_start, 0, size), (0, 0))
        create = [{"op": "constant", "id": remove_id, "value": b"\x00\xff", "intention": ""},
                  {"op": "edge", "id": 0, "source": 0, "target": remove_id, "kind": 1, "position": 0},
                  {"op": "edge", "id": -(2**63), "source": remove_id, "target": 101, "kind": 2, "position": 0}]
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, removal_start, create, **removal_limits, max_operations=3), {"nodes": 1, "edges": 2})
        create_updates = [{"op": "constant", "node": remove_id, "value": "aabb"},
                          {"op": "update_edge", "id": 0, "position": 1}]
        create_removals = [{"op": "remove_edge", "id": 0}, {"op": "remove_edge", "id": -(2**63)},
                           {"op": "remove_node", "node": remove_id}]
        phased_normal, phased_direct, phased_compacted, phased_auto, phased_both, phased_update_only = (
            self.buffer(size) for _ in range(6))
        for target in (phased_normal, phased_direct, phased_compacted, phased_auto, phased_both, phased_update_only):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, phased_normal, create, **removal_limits, max_operations=3)
        stage_rooted_bitmap_graph_batch(
            runtime, phased_normal, {"format": "gubid-graph-batch", "version": 1,
                                     "operations": create_updates + create_removals},
            **removal_limits, max_operations=5, max_touched_rows=6, max_edits=6, max_edit_bytes=250)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, phased_direct, list(reversed(create)), create_updates, create_removals, **removal_limits,
                max_operations=8, max_intention_bytes=0, max_constant_bytes=18),
                {"created_nodes": 1, "created_edges": 2, "updates": 2,
                 "removed_nodes": 1, "removed_edges": 2, "removed_bindings": 0})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, phased_auto, list(reversed(create)), create_updates, create_removals, **removal_limits,
                max_operations=8, max_intention_bytes=0, max_constant_bytes=18,
                auto_compact_creations=True, max_compactions=4),
                {"created_nodes": 1, "created_edges": 2, "updates": 2,
                 "removed_nodes": 1, "removed_edges": 2, "removed_bindings": 0})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, phased_both, list(reversed(create)), create_updates, create_removals, **removal_limits,
                max_operations=8, max_intention_bytes=0, max_constant_bytes=18,
                auto_compact_creations=True, max_compactions=4,
                auto_compact_updates=True, max_update_compactions=2),
                {"created_nodes": 1, "created_edges": 2, "updates": 2,
                 "removed_nodes": 1, "removed_edges": 2, "removed_bindings": 0})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, phased_update_only, list(reversed(create)), create_updates, create_removals, **removal_limits,
                max_operations=8, max_intention_bytes=0, max_constant_bytes=18,
                auto_compact_updates=True, max_update_compactions=2),
                {"created_nodes": 1, "created_edges": 2, "updates": 2,
                 "removed_nodes": 1, "removed_edges": 2, "removed_bindings": 0})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, phased_compacted, list(reversed(create)), create_updates, create_removals, **removal_limits,
                max_operations=8, max_intention_bytes=0, max_constant_bytes=18,
                compactions=[(2, remove_id), (10, remove_id), (9, 1), (2, remove_id)], max_compactions=4),
                {"created_nodes": 1, "created_edges": 2, "updates": 2,
                 "removed_nodes": 1, "removed_edges": 2, "removed_bindings": 0})
        scan = dict(max_value_bytes=100, max_records=8, max_total_bytes=400)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_direct, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_compacted, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_auto, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_both, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phased_update_only, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        signed_create = [{"op": "node", "id": 200, "kind": int(NodeKind.BLOCK), "intention": ""},
                         {"op": "edge", "id": 7, "source": 0, "target": 200, "kind": 1, "position": 0},
                         {"op": "edge", "id": -7, "source": 200, "target": 101, "kind": 2, "position": 0}]
        signed_normal, signed_auto = self.buffer(size), self.buffer(size)
        for target in (signed_normal, signed_auto):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, signed_normal, signed_create, **removal_limits, max_operations=3)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, signed_auto, signed_create, [], [], **removal_limits, max_operations=3,
                max_intention_bytes=0, max_constant_bytes=0, auto_compact_creations=True, max_compactions=3),
                {"created_nodes": 1, "created_edges": 2, "updates": 0,
                 "removed_nodes": 0, "removed_edges": 0, "removed_bindings": 0})
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, signed_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, signed_auto, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        signed_updates = [{"op": "update_edge", "id": 7, "position": 3},
                          {"op": "update_edge", "id": -7, "position": -3}]
        stage_rooted_bitmap_graph_batch(
            runtime, signed_normal, {"format": "gubid-graph-batch", "version": 1, "operations": signed_updates},
            **removal_limits, max_operations=2, max_touched_rows=2, max_edits=2, max_edit_bytes=120)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, signed_auto, signed_updates, **removal_limits, max_operations=2,
                max_intention_bytes=0, max_constant_bytes=0, auto_compact_updates=True, max_compactions=2),
                {"updates": 2})
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, signed_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, signed_auto, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        edge_updates = [{"op": "update_edge", "id": 0, "source": 0, "target": remove_id, "kind": 1,
                         "position": 2**63 - 1},
                        {"op": "update_edge", "id": -(2**63), "source": remove_id, "target": 101, "kind": 2,
                         "position": -(2**63)}]
        updated, sqlite_update, partial_update = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (updated, sqlite_update, partial_update):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, sqlite_update, {"format": "gubid-graph-batch", "version": 1, "operations": edge_updates},
            **removal_limits, max_operations=2, max_touched_rows=3, max_edits=3, max_edit_bytes=120)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge_updates_gubid_draft(
                runtime, updated, edge_updates, **removal_limits, max_operations=2), {"edges": 2})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_partial_edge_updates_gubid_draft(
                runtime, partial_update, [{"op": "update_edge", "id": 0, "position": 2**63 - 1},
                                          {"op": "update_edge", "id": -(2**63), "position": -(2**63)}],
                **removal_limits, max_operations=2), {"edges": 2})
        for key in (1, 2):
            self.assertEqual(get_rooted_bitmap_value(runtime, updated, 9, key, **limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, sqlite_update, 9, key, **limits, max_value_bytes=100))
            self.assertEqual(get_rooted_bitmap_value(runtime, partial_update, 9, key, **limits, max_value_bytes=100),
                             get_rooted_bitmap_value(runtime, sqlite_update, 9, key, **limits, max_value_bytes=100))
        mixed_updates = [{"op": "update_edge", "id": 0, "position": 2**63 - 1},
                         {"op": "constant", "node": remove_id, "value": "00ff"},
                         {"op": "intention", "node": remove_id, "value": "x"},
                         {"op": "update_edge", "id": -(2**63), "position": -(2**63)}]
        mixed_normal, mixed_direct, mixed_auto = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (mixed_normal, mixed_direct, mixed_auto):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, mixed_normal, {"format": "gubid-graph-batch", "version": 1, "operations": mixed_updates},
            **removal_limits, max_operations=4, max_touched_rows=4, max_edits=4, max_edit_bytes=200)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, mixed_direct, mixed_updates, **removal_limits, max_operations=4,
                max_intention_bytes=1, max_constant_bytes=18), {"updates": 4})
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                runtime, mixed_auto, mixed_updates, **removal_limits, max_operations=4,
                max_intention_bytes=1, max_constant_bytes=18, auto_compact_updates=True, max_compactions=4),
                {"updates": 4})
        scan = dict(max_value_bytes=100, max_records=8, max_total_bytes=400)
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_direct, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, mixed_auto, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        rng = random.Random(68907910)
        mixed_batches = [mixed_updates, [{"op": "update_edge", "id": 999, "position": 0}]]
        for _ in range(8):
            batch = []
            for _ in range(rng.randrange(1, 5)):
                choice = rng.randrange(4)
                if choice == 0:
                    batch.append({"op": "intention", "node": rng.choice((remove_id, 999)),
                                  "value": rng.choice(("", "x", "\u00e9"))})
                elif choice == 1:
                    batch.append({"op": "constant", "node": remove_id, "value": rng.choice(("", "00", "aabb"))})
                elif choice == 2:
                    batch.append({"op": "entry", "node": rng.choice((None, remove_id, 999))})
                else:
                    batch.append({"op": "update_edge", "id": rng.choice((0, -(2**63), 999)),
                                  "position": rng.choice((-(2**63), 0, 2**63 - 1))})
            mixed_batches.append(batch)
        removal_before = self.contents(removal_start, size)
        accepted = rejected = 0
        for trial, batch in enumerate(mixed_batches):
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
            try:
                stage_rooted_bitmap_graph_batch(
                    runtime, normal, {"format": "gubid-graph-batch", "version": 1, "operations": batch},
                    **removal_limits, max_operations=4, max_touched_rows=5, max_edits=5, max_edit_bytes=250)
                normal_ok = True
            except (ValueError, sqlite3.IntegrityError):
                normal_ok = False
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    bitmap_directory.stage_rooted_bitmap_graph_updates_gubid_draft(
                        runtime, direct, batch, **removal_limits, max_operations=4,
                        max_intention_bytes=20, max_constant_bytes=100)
                    direct_ok = True
                except ValueError:
                    direct_ok = False
            with self.subTest(trial=trial, mixed_updates=batch):
                self.assertEqual(direct_ok, normal_ok)
                if normal_ok:
                    accepted += 1
                    with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, normal, range(1, 11), **scan)) as a, \
                         closing(bitmap_directory._iter_validated_rooted_catalog_records(
                            runtime, direct, range(1, 11), **scan)) as b:
                        self.assertEqual(list(a), list(b))
                else:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), removal_before)
                    self.assertEqual(self.contents(direct, size), removal_before)
                self.assertEqual(self.contents(removal_start, size), removal_before)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        self.assertEqual(self.call(6, 15, removal_start, 0, sqlite_remove, 0, size), (0, 0))
        removals = [{"op": "remove_edge", "id": 0}, {"op": "remove_edge", "id": -(2**63)},
                    {"op": "remove_node", "node": remove_id}]
        phase_updates = [{"op": "constant", "node": remove_id, "value": "aabb"},
                         {"op": "update_edge", "id": 0, "position": 1}]
        phase_normal, phase_direct = self.buffer(size), self.buffer(size)
        for target in (phase_normal, phase_direct):
            self.assertEqual(self.call(6, 15, removal_start, 0, target, 0, size), (0, 0))
        stage_rooted_bitmap_graph_batch(
            runtime, phase_normal, {"format": "gubid-graph-batch", "version": 1,
                                    "operations": phase_updates + removals},
            **removal_limits, max_operations=5, max_touched_rows=6, max_edits=6, max_edit_bytes=250)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_updates_and_removals_gubid_draft(
                runtime, phase_direct, phase_updates, removals, **removal_limits, max_operations=5,
                max_intention_bytes=0, max_constant_bytes=18),
                {"updates": 2, "nodes": 1, "edges": 2, "bindings": 0})
        with closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phase_normal, range(1, 11), **scan)) as a, \
             closing(bitmap_directory._iter_validated_rooted_catalog_records(
                runtime, phase_direct, range(1, 11), **scan)) as b:
            self.assertEqual(list(a), list(b))
        stage_rooted_bitmap_graph_batch(
            runtime, sqlite_remove, {"format": "gubid-graph-batch", "version": 1, "operations": removals},
            **removal_limits, max_operations=3, max_touched_rows=6, max_edits=6, max_edit_bytes=0)
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_remove_batch_gubid_draft(
                runtime, removal_start, removals, **removal_limits, max_operations=3),
                {"nodes": 1, "edges": 2, "bindings": 0})
        for table, key in ((2, remove_id), (10, remove_id), (9, 1), (9, 2)):
            self.assertIsNone(get_rooted_bitmap_value(
                runtime, removal_start, table, key, **limits, max_value_bytes=100))
            self.assertIsNone(get_rooted_bitmap_value(
                runtime, sqlite_remove, table, key, **limits, max_value_bytes=100))
        edit_batch_limits = validation | {"max_write_set_bytes": size, "max_staged_pages": 28,
                                          "max_edits": 2, "max_edit_bytes": 100}
        _, _, replacement = encode_catalog_row(
            "bytes_constants", {"node_id": 101, "value": b"\xff\x00"}, table_count=10)
        normal_edit, direct_edit, composed_edit = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (normal_edit, direct_edit, composed_edit):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        for edit in ([("put", 10, 101, replacement)], [("delete", 10, 101), ("delete", 2, 101)]):
            normal_result = stage_rooted_bitmap_catalog_edits(runtime, normal_edit, edit, **edit_batch_limits)
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_catalog_edits_gubid_draft(
                    runtime, direct_edit, edit, **edit_batch_limits), normal_result)
                self.assertEqual(bitmap_directory.stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
                    runtime, composed_edit, edit, **edit_batch_limits), normal_result)
            self.assertEqual(self.contents(direct_edit, size), self.contents(normal_edit, size))
            self.assertEqual(self.contents(composed_edit, size), self.contents(normal_edit, size))
        inline_edit = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, inline_edit, 0, size), (0, 0))
        packed = b"".join(number.to_bytes(8, "little") for number in (1, 10, 101, len(replacement))) + replacement
        inline_source, inline_results, inline_directory = self.buffer(len(packed)), self.buffer(8), self.buffer()
        self.write(inline_source, packed)
        self.assertEqual(self.call(18, 4, inline_edit, 1, inline_directory)[0], 0)
        self.assertEqual(self.call(68, 65, inline_edit, inline_directory, 10, inline_source, 1, 100, 28,
                                   inline_results, self.buffer(), self.buffer(), self.buffer()), (0, 1))
        self.assertEqual(self.contents(inline_results, 8), bytes(8))
        self.assertEqual(self.call(6, 15, ws, 0, normal_edit, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_catalog_edits(
            runtime, normal_edit, [("put", 10, 101, replacement)], **edit_batch_limits), [0])
        self.assertEqual(self.contents(inline_edit, size), self.contents(normal_edit, size))
        private, directory, intention = self.buffer(size), self.buffer(), self.buffer(0)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        self.assertEqual(self.call(18, 4, ws, 1, directory)[0], 0)
        self.assertEqual(self.call(68, 57, directory, 10), (0, 10))
        logical = (b"".join(value.to_bytes(8, "little")
                            for value in (102, int(NodeKind.BLOCK), 1, 0)))
        logical_source = self.buffer(len(logical))
        self.write(logical_source, logical)
        logical_args = [private, directory, 10, logical_source, 1, 100, 28,
                        self.buffer(), self.buffer(), self.buffer()]
        self.assertEqual(self.call(68, 60, *logical_args), (0, 1))
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, private, **(validation | {"max_records": 4, "max_total_bytes": 200})),
            validate_rooted_bitmap_catalog(runtime, private, **(validation | {"max_records": 4,
                                                                             "max_total_bytes": 200})))
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        reference_args = [ws, directory, 10, 3, 100, *(self.buffer() for _ in range(5))]
        self.assertEqual(self.call(68, 51, *reference_args), (0, 1))
        integer_fields = b"".join(value.to_bytes(8, "little") for value in (102, 0, 1, 0, 0))
        integer_source = self.buffer(len(integer_fields))
        self.write(integer_source, integer_fields)
        logical_integers = [private, directory, 10, integer_source, 1, 100, 28,
                            self.buffer(), self.buffer(), self.buffer()]
        self.assertEqual(self.call(68, 61, *logical_integers), (0, 1))
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, private, **(validation | {"max_records": 5, "max_total_bytes": 200})),
            validate_rooted_bitmap_catalog(runtime, private, **(validation | {"max_records": 5,
                                                                             "max_total_bytes": 200})))
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        constant_fields = (b"".join(value.to_bytes(8, "little") for value in (102, 1, 10, 0, 2)) +
                           b"\x00\xff")
        constant_source = self.buffer(len(constant_fields))
        self.write(constant_source, constant_fields)
        logical_constants = [private, directory, 10, constant_source, 1, 100, 28,
                             self.buffer(), self.buffer(), self.buffer()]
        self.assertEqual(self.call(68, 62, *logical_constants), (0, 1))
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(
            runtime, private, **(validation | {"max_records": 5, "max_total_bytes": 200})),
            validate_rooted_bitmap_catalog(runtime, private, **(validation | {"max_records": 5,
                                                                             "max_total_bytes": 200})))
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        create = [private, self.call(70, 4, directory, 2)[1], self.call(70, 4, directory, 4)[1],
                  102, 0, intention, 0, 0, 2**63 - 1, 10, self.buffer(32), self.buffer(24),
                  self.buffer(), self.buffer(), self.buffer(), self.buffer(64), self.buffer(56)]
        self.assertEqual(self.call(68, 46, *create), (0, 1))
        expanded = validation | {"max_records": 5, "max_total_bytes": 200}
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **expanded),
                         validate_rooted_bitmap_catalog(runtime, private, **expanded))
        integrated = self.buffer(size)
        for edge_id in (0, -(2**63)):
            self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_edge(
                runtime, integrated, edge_id, 0, 101, 1, 2**63 - 1, **expanded,
                max_write_set_bytes=size, max_staged_pages=28), 1)
            edge_table, edge_key, edge_record = encode_catalog_row(
                "edges", {"id": edge_id, "source_id": 0, "target_id": 101,
                          "kind": 1, "position": 2**63 - 1}, table_count=10)
            self.assertEqual(get_rooted_bitmap_value(runtime, integrated, edge_table, edge_key,
                                                     **limits, max_value_bytes=100), edge_record)
        special_edges = [encode_catalog_row(
            "edges", {"id": edge_id, "source_id": 0, "target_id": 101, "kind": 1, "position": 0},
            table_count=10) for edge_id in (0, -(2**63))]
        packed = b"".join(table.to_bytes(8, "little") + key.to_bytes(8, "little") + record
                          for table, key, record in special_edges)
        source = self.buffer(len(packed))
        self.write(source, packed)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        roots = [self.call(70, 4, directory, table)[1] for table in (3, 8, 9)]
        args = [integrated, *roots, source, 2, 28, self.buffer(56),
                self.buffer(), self.buffer(), self.buffer(), self.buffer(88)]
        self.assertEqual(self.call(68, 48, *args), (0, 2))
        for table, key, record in special_edges:
            self.assertEqual(get_rooted_bitmap_value(runtime, integrated, table, key,
                                                     **limits, max_value_bytes=100), record)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_integer_node(
            runtime, integrated, 102, 2**63 - 1, "", active=0, **expanded,
            max_write_set_bytes=size, max_staged_pages=28), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(private, size))
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        bytes_value = self.buffer(2)
        self.write(bytes_value, b"\x00\xff")
        create_bytes = [private, create[1], self.call(70, 4, directory, 10)[1], 102, 0, intention, 0, 0,
                        bytes_value, 0, 2, 10, 10, self.buffer(32), self.buffer(18),
                        self.buffer(), self.buffer(), self.buffer(), self.buffer(64), self.buffer(50)]
        self.assertEqual(self.call(68, 47, *create_bytes), (0, 1))
        _, _, expected_bytes = encode_catalog_row("bytes_constants", {"node_id": 102, "value": b"\x00\xff"},
                                                  table_count=10)
        self.assertEqual(get_rooted_bitmap_value(runtime, private, 10, 102, **limits, max_value_bytes=100),
                         expected_bytes)
        self.assertEqual(bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **expanded),
                         validate_rooted_bitmap_catalog(runtime, private, **expanded))
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_constant_node(
            runtime, integrated, 102, b"\x00\xff", "", active=0, **expanded,
            max_write_set_bytes=size, max_staged_pages=28), 1)
        self.assertEqual(self.contents(integrated, size), self.contents(private, size))
        rows = [encode_catalog_row("raw_nodes",
                                  {"id": 102, "kind": int(NodeKind.BYTES_CONSTANT), "intention": "", "activated": 0},
                                  table_count=10),
                encode_catalog_row("bytes_constants", {"node_id": 102, "value": b"\x00\xff"}, table_count=10)]
        packed = b"".join(table.to_bytes(8, "little") + key.to_bytes(8, "little") +
                          len(record).to_bytes(8, "little") + record for table, key, record in rows)
        source = self.buffer(len(packed))
        self.write(source, packed)
        direct = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, direct, 0, size), (0, 0))
        node_args = [direct, directory, 10, source, 2, 100, 28,
                     self.buffer(), self.buffer(), self.buffer()]
        self.assertEqual(self.call(68, 49, *node_args), (0, 2))
        self.assertEqual(self.contents(direct, size), self.contents(integrated, size))
        self.assertEqual(self.call(6, 15, ws, 0, direct, 0, size), (0, 0))
        node_args[2] = 9
        self.assertNotEqual(self.call(68, 49, *node_args)[0], 0)
        self.assertEqual(self.contents(ws, size), self.contents(direct, size))
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_node(
            runtime, integrated, 102, int(NodeKind.BLOCK), "\u00e9", active=0, **expanded,
            max_write_set_bytes=size, max_staged_pages=28), 1)
        _, _, node = encode_catalog_row(
            "raw_nodes", {"id": 102, "kind": int(NodeKind.BLOCK), "intention": "\u00e9", "activated": 0},
            table_count=10)
        self.assertEqual(get_rooted_bitmap_value(runtime, integrated, 2, 102, **limits, max_value_bytes=100), node)
        self.assertEqual(self.call(6, 15, ws, 0, integrated, 0, size), (0, 0))
        batch = [{"op": "constant", "id": 102, "value": b"\x00\xff", "intention": ""},
                 {"op": "edge", "id": 0, "source": 0, "target": 102, "kind": 1, "position": 0}]
        self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch(
            runtime, integrated, batch, **(expanded | {"max_records": 6, "max_total_bytes": 300}),
            max_write_set_bytes=size, max_staged_pages=28, max_operations=2), {"nodes": 1, "edges": 1})
        experimental = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, experimental, 0, size), (0, 0))
        with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
            self.assertEqual(bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, experimental, batch, **(expanded | {"max_records": 6, "max_total_bytes": 300}),
                max_write_set_bytes=size, max_staged_pages=28, max_operations=2), {"nodes": 1, "edges": 1})
        self.assertEqual(self.contents(experimental, size), self.contents(integrated, size))
        self.assertEqual(get_rooted_bitmap_value(runtime, integrated, 10, 102, **limits, max_value_bytes=100),
                         expected_bytes)
        rng = random.Random(689065)
        accepted = rejected = 0
        saved = self.contents(ws, size)
        for trial in range(16):
            batch = [{"op": "constant", "id": 102, "value": rng.choice((b"", b"\x00\xff", "", "\u00e9")),
                      "intention": rng.choice(("", "value"))}]
            if rng.randrange(2):
                batch.append({"op": "edge", "id": 0, "source": 0, "target": rng.choice((102, 999)),
                              "kind": 1, "position": rng.choice((0, -(2**63)))})
            if trial % 5 == 0:
                batch.append(batch[0].copy())
            rng.shuffle(batch)
            normal, direct = self.buffer(size), self.buffer(size)
            for target in (normal, direct):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            batch_limits = expanded | {"max_records": 9, "max_total_bytes": 300,
                                       "max_write_set_bytes": size, "max_staged_pages": 28, "max_operations": 3}
            try:
                normal_result = bitmap_directory.stage_rooted_bitmap_create_batch(
                    runtime, normal, batch, **batch_limits)
            except ValueError:
                normal_result = None
            with patch("sqlite3.connect", side_effect=AssertionError("SQLite must not be used")):
                try:
                    direct_result = bitmap_directory.stage_rooted_bitmap_create_batch_gubid_draft(
                        runtime, direct, batch, **batch_limits)
                except ValueError:
                    direct_result = None
            with self.subTest(trial=trial, batch=batch):
                self.assertEqual(direct_result, normal_result)
                self.assertEqual(self.contents(direct, size), self.contents(normal, size))
                if normal_result is None:
                    rejected += 1
                    self.assertEqual(self.contents(normal, size), saved)
                else:
                    accepted += 1
                self.assertEqual(self.contents(ws, size), saved)
        self.assertGreater(accepted, 0)
        self.assertGreater(rejected, 0)
        _, _, wrong_kind = encode_catalog_row(
            "raw_nodes", {"id": 101, "kind": int(NodeKind.BLOCK), "intention": "", "activated": 1},
            table_count=10)
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 2, 101, wrong_kind,
                                                    **edit_limits, max_value_bytes=100), 0)
        saved = self.contents(ws, size)
        self.assertNotEqual(self.call(68, 51, *reference_args)[0], 0)
        for validator in (validate_rooted_bitmap_catalog, bitmap_directory.validate_rooted_bitmap_catalog_gubid_draft):
            with self.assertRaises(ValueError):
                validator(runtime, ws, **validation)
            self.assertEqual(self.contents(ws, size), saved)

    @unittest.skipIf(os.name == "nt", "Rooted journal publication is not supported on Windows")
    def test_rooted_bytes_catalog_lookup_cli(self):
        from gubid.__main__ import main
        from gubid.database import initialize

        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        sqlite = self.root / "rooted-bytes-source.sqlite"
        initialize(sqlite)
        document = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "node", "as": "value", "kind": int(NodeKind.BYTES_CONSTANT), "value": "00ff80"}]}
        node_id = apply_batch(sqlite, document)["aliases"]["value"]
        with CatalogSnapshot(sqlite, table_count=10, multi_bitmap=True) as snapshot:
            migrate_snapshot_to_rooted_bitmap_catalog(
                runtime, snapshot, directory_path=str(self.root), private_name="rooted-bytes-private",
                destination_name="rooted-bytes", bootstrap_temporary_name="rooted-bytes-bootstrap-temp",
                bootstrap_journal_name="rooted-bytes-bootstrap-journal",
                import_temporary_name="rooted-bytes-import-temp", import_journal_name="rooted-bytes-import-journal",
                identity=123, bootstrap_transaction=7901, import_transaction=7902, page_count=30,
                capacity=24, cache_capacity=1, max_write_set_bytes=200000, max_staged_pages=24,
                max_directory_pages=1, max_ranges=1, max_file_pages=30, max_owned_pages=21,
                max_value_bytes=100, max_records=3, max_total_bytes=200)
        request = self.root / "rooted-bytes-lookup.json"
        request.write_text(json.dumps({"format": "gubid-native-lookup", "version": 1,
                                       "keys": [{"table": "bytes_constants", "key": node_id}]}), encoding="utf-8")
        options = ["rooted-get", str(self.root / "rooted-bytes"), str(request), "--identity", "123", "--journal",
                   "rooted-bytes-import-journal", "--table-count", "10", "--max-requests", "1",
                   "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "30",
                   "--max-owned-pages", "21", "--max-value-bytes", "100", "--max-records", "3",
                   "--max-total-bytes", "200", "--build-root", str(self.root), "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(options), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["rows"], [{"node_id": node_id, "value": "00ff80"}])
        scan = ["rooted-scan", str(self.root / "rooted-bytes"), "bytes_constants",
                *options[3:9], *options[11:], "--max-results", "1", "--page"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(scan), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["rows"], [{"node_id": node_id, "value": "00ff80"}])
        self.assertIsNone(json.loads(output.getvalue())["next_lower"])
        batch = {"format": "gubid-rooted-catalog-query-requests", "version": 1, "requests": [
            {"type": "get", "table": "bytes_constants", "key": node_id},
            {"type": "scan", "table": "bytes_constants", "max_results": 1}]}
        query = ["rooted-catalog-query-batch", str(self.root / "rooted-bytes"), "-",
                 *options[3:9], *options[11:], "--max-requests", "2", "--max-total-results", "2"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             patch("sys.stdin", io.StringIO(json.dumps(batch))), redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(query), 0, errors.getvalue())
        results = json.loads(output.getvalue())["results"]
        self.assertEqual(results[0]["rows"], [{"node_id": node_id, "value": "00ff80"}])
        self.assertEqual(results[1]["rows"], results[0]["rows"])
        self.assertIsNone(results[1]["next_lower"])
        inspect = ["rooted-nodes-inspect", str(self.root / "rooted-bytes"), str(node_id), *options[3:9],
                   *options[11:], "--max-nodes", "1", "--max-edges", "0", "--max-scanned-edges", "0"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(inspect), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["nodes"][0]["constants"], {"bytes": "00ff80"})
        edit = {"format": "gubid-native-edits", "version": 1, "edits": [
            {"op": "put", "table": "bytes_constants", "row": {"node_id": node_id, "value": "aB00"}}]}
        apply = ["rooted-edit-apply", str(self.root / "rooted-bytes"), "-", *options[3:9], *options[11:],
                 "--max-edits", "1", "--max-edit-bytes", "18", "--max-write-set-bytes", "200000",
                 "--max-staged-pages", "24", "--capacity", "24", "--temporary", "rooted-bytes-edit-temp",
                 "--commit-journal", "rooted-bytes-edit-journal", "--transaction", "7903"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             patch("sys.stdin", io.StringIO(json.dumps(edit))), redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(apply), 0, errors.getvalue())
        options[6] = "rooted-bytes-edit-journal"
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(options), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["rows"], [{"node_id": node_id, "value": "ab00"}])

    @unittest.skipUnless(hasattr(os, "fork"), "Requires POSIX fork and journal publication")
    def test_killed_writer_recovers_published_rooted_journal(self):
        from gubid.database import initialize
        from gubid.native_catalog import NativeCatalogJournal, RecoveredNativeCatalog, _invoke

        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        sqlite = self.root / "rooted-partial-source.sqlite"
        initialize(sqlite)
        common = dict(max_directory_pages=1, max_ranges=1, max_file_pages=25, max_owned_pages=19,
                      max_value_bytes=100, max_records=1, max_total_bytes=100)
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            migrate_snapshot_to_rooted_bitmap_catalog(
                runtime, snapshot, directory_path=str(self.root), private_name="rooted-partial-private",
                destination_name="rooted-partial", bootstrap_temporary_name="rooted-partial-bootstrap-temp",
                bootstrap_journal_name="rooted-partial-bootstrap-journal",
                import_temporary_name="rooted-partial-import-temp", import_journal_name="rooted-partial-import-journal",
                identity=123, bootstrap_transaction=7801, import_transaction=7802, page_count=25,
                capacity=23, cache_capacity=1, max_write_set_bytes=200000, max_staged_pages=23, **common)
        path = self.root / "rooted-partial"
        original = path.read_bytes()
        scenarios = ((), ((1, 17),), ((1, PAGE_SIZE), (2, 17)),
                     ((1, PAGE_SIZE), (2, PAGE_SIZE)))
        for scenario, writes in enumerate(scenarios):
            with self.subTest(writes=writes):
                temporary = f"rooted-partial-temp-{scenario}"
                published = f"rooted-partial-journal-{scenario}"
                child = os.fork()
                if child == 0:
                    try:
                        with RecoveredNativeCatalog(
                                runtime, str(path), 1, 123, directory_path=str(self.root),
                                database_name=path.name, journal_name="rooted-partial-import-journal") as recovered:
                            scratch, indexes, replacement = self.buffer(), self.buffer(16), self.buffer(PAGE_SIZE)
                            self.write(indexes, (1).to_bytes(8, "little") + (2).to_bytes(8, "little"))
                            self.write(replacement, b"x" * PAGE_SIZE)
                            with NativeCatalogJournal(runtime, str(self.root / temporary)) as journal:
                                _invoke(runtime, 11, 7, recovered.cache)
                                publish = runtime.libraries[10].gubid_lib_10_fn_9
                                publish.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                                publish.restype = ctypes.c_int64
                                result = ctypes.c_int64()
                                self.assertEqual(publish(recovered.database, journal.handle, scratch, 123, 7803,
                                                         indexes, value(str(self.root).encode()),
                                                         value(path.name.encode()), value(temporary.encode()),
                                                         value(published.encode()), ctypes.byref(result)), 0)
                                for page, length in writes:
                                    self.assertEqual(self.call(6, 19, recovered.database, page * PAGE_SIZE,
                                                               replacement, 0, length), (0, 0))
                                os.kill(os.getpid(), signal.SIGKILL)
                    except BaseException:
                        import traceback
                        traceback.print_exc()
                        os._exit(1)
                    os._exit(1)
                _, status = os.waitpid(child, 0)
                self.assertTrue(os.WIFSIGNALED(status))
                self.assertEqual(os.WTERMSIG(status), signal.SIGKILL)
                self.assertTrue((self.root / published).exists())
                expected = bytearray(original)
                for page, length in writes:
                    expected[page * PAGE_SIZE:page * PAGE_SIZE + length] = b"x" * length
                self.assertEqual(path.read_bytes(), bytes(expected))
                for _ in range(2):
                    with RecoveredNativeCatalog(runtime, str(path), 1, 123, directory_path=str(self.root),
                                                database_name=path.name, journal_name=published) as recovered:
                        ws = _invoke(runtime, 18, 1, recovered.cache, 1)
                        try:
                            with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
                                self.assertEqual(verify_rooted_bitmap_catalog_snapshot(runtime, snapshot, ws, **common)
                                                 ["record_count"], 1)
                        finally:
                            _invoke(runtime, 18, 2, ws)
                    self.assertEqual(path.read_bytes(), original)
                    self.assertFalse((self.root / published).exists())

    @unittest.skipIf(os.name == "nt", "Rooted journal publication is not supported on Windows")
    def test_rooted_function_inspection_cli_matches_sqlite(self):
        from gubid.__main__ import main
        from gubid.database import initialize
        from gubid.helper import inspect_function

        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        source = self.root / "rooted-function-cli.sqlite"
        initialize(source)
        document = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "ensure_builtins", "ids": [1]},
            {"op": "function", "as": "function", "body_as": "body", "return_as": "return",
             "return_argument_as": "return_arg", "result_type": 1, "arguments": [
                 {"as": "argument", "type": 1, "intention": "Input value."}],
             "result_intention": "Result value."},
            {"op": "function", "as": "main", "body_as": "main_body", "return_as": "main_return",
             "return_argument_as": "main_result", "result_type": 1, "arguments": []},
            {"op": "node", "as": "answer", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 42},
            {"op": "return", "as": "done", "ghost": "main_return", "definition": "main_result",
             "value": "answer", "block": "main_body", "position": 0},
            {"op": "entry", "node": "main"}]}
        aliases = apply_batch(source, document)["aliases"]
        node_id = aliases["function"]
        common = dict(max_directory_pages=1, max_ranges=1, max_file_pages=80, max_owned_pages=60,
                      max_value_bytes=256, max_records=100, max_total_bytes=10000)
        with CatalogSnapshot(source, multi_bitmap=True) as snapshot:
            migrate_snapshot_to_rooted_bitmap_catalog(
                runtime, snapshot, directory_path=str(self.root), private_name="function-private",
                destination_name="function-rooted", bootstrap_temporary_name="function-bootstrap-temp",
                bootstrap_journal_name="function-bootstrap-journal", import_temporary_name="function-import-temp",
                import_journal_name="function-import-journal", identity=123, bootstrap_transaction=8101,
                import_transaction=8102, page_count=80, capacity=48, cache_capacity=2,
                max_write_set_bytes=200000, max_staged_pages=48, **common)
        path = self.root / "function-rooted"
        before = path.read_bytes()
        options = ["rooted-function-inspect", str(path), str(node_id), "--identity", "123", "--journal",
                   "function-import-journal", "--max-nodes", "100", "--max-edges", "100",
                   "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "80",
                   "--max-owned-pages", "60", "--max-value-bytes", "256", "--max-records", "100",
                   "--max-total-bytes", "10000", "--build-root", str(self.root), "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(options), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue()), inspect_function(source, node_id))
        from gubid.intention import describe_node
        intention_options = ["rooted-intention-graph", *options[1:]]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(intention_options), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue()), describe_node(source, node_id))
        compile_options = ["rooted-compile-c", options[1], *options[3:]]
        for option in ("--max-nodes", "--max-edges"):
            index = compile_options.index(option)
            del compile_options[index:index + 2]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(compile_options), 0, errors.getvalue())
        from gubid.compiler import compile_c
        self.assertEqual(output.getvalue(), compile_c(source))
        c_path, binary_path = self.root / "rooted-compile.c", self.root / "rooted-compile"
        c_path.write_text(output.getvalue(), encoding="utf-8")
        subprocess.run([base.CC, "-std=c99", "-O2", str(c_path), "-o", str(binary_path)],
                       capture_output=True, text=True, check=True)
        self.assertEqual(subprocess.run([str(binary_path)], capture_output=True, text=True, check=True).stdout,
                         "42\n")
        from gubid.library import export_function, set_library_id
        set_library_id(source, 300)
        export_function(source, aliases["main"], 42)
        with CatalogSnapshot(source, multi_bitmap=True) as snapshot:
            migrate_snapshot_to_rooted_bitmap_catalog(
                runtime, snapshot, directory_path=str(self.root), private_name="function-lib-private",
                destination_name="function-lib-rooted", bootstrap_temporary_name="function-lib-bootstrap-temp",
                bootstrap_journal_name="function-lib-bootstrap-journal",
                import_temporary_name="function-lib-import-temp", import_journal_name="function-lib-import-journal",
                identity=123, bootstrap_transaction=8103, import_transaction=8104, page_count=80,
                capacity=48, cache_capacity=2, max_write_set_bytes=200000, max_staged_pages=48, **common)
        library_options = list(compile_options)
        library_options[1] = str(self.root / "function-lib-rooted")
        library_options[library_options.index("--journal") + 1] = "function-lib-import-journal"
        library_output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(library_output), redirect_stderr(errors):
            self.assertEqual(main([*library_options, "--profile", "library"]), 0, errors.getvalue())
        from gubid.compiler import compile_library
        self.assertEqual(library_output.getvalue(), compile_library(source)[0])
        library_c = self.root / "rooted-library.c"
        library_o = self.root / "rooted-library.o"
        library_c.write_text(library_output.getvalue(), encoding="utf-8")
        subprocess.run([base.CC, "-std=c99", "-O2", "-c", str(library_c), "-o", str(library_o)],
                       capture_output=True, text=True, check=True)
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main([*options, "--max-nodes", "1"]), 2)
            self.assertEqual(main([*intention_options, "--max-edges", "0"]), 2)
            self.assertEqual(main([*compile_options, "--profile", "library"]), 2)
            self.assertEqual(main([*compile_options, "--max-records", "1"]), 2)
        with patch("gubid.__main__._build_rooted_runtime") as build_runtime, \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main([*options, "--max-nodes", "-1"]), 2)
            self.assertEqual(main([options[0], options[1], "0", *options[3:]]), 2)
            build_runtime.assert_not_called()
        self.assertEqual(path.read_bytes(), before)

    def test_seeded_discovered_indexed_graph_batches_match_sqlite(self):
        from gubid.database import initialize

        ranges = [(2, 78, 2)]
        _, _, file_id, cache = self.database(80, ranges, releases={2: tuple(range(3, 80))})
        blank = self.buffer()
        self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
        self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
        _, ws = self.call(18, 1, cache, 48)
        size = self.call(6, 11, ws)[1]
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        source, _, _ = self.work(ranges)
        descriptors = self.contents(source, 32)
        tables = tuple((index, index * 2 + 2, index * 2 + 3) for index in range(1, 10))
        limits = dict(max_directory_pages=1, max_ranges=1, max_file_pages=80, max_owned_pages=60,
                      max_write_set_bytes=size, max_staged_pages=48)
        validation = dict(table_count=9, max_children=1, max_scanned_edges=8, max_value_bytes=256,
                          max_records=50, max_total_bytes=5000)
        bootstrap_rooted_bitmap_directory(runtime, ws, descriptors, tables, (3,), **limits)
        _, _, metadata = encode_catalog_row(
            "metadata", {"singleton": 1, "entry_function_id": None, "language_version": 22, "library_id": None})
        stage_rooted_bitmap_inline(runtime, ws, 1, 1, metadata, **limits, max_value_bytes=256)
        sqlite = self.root / "discovered-index-reference.sqlite"
        initialize(sqlite)
        snapshot_limits = {key: value for key, value in (limits | validation).items()
                           if key not in ("max_staged_pages", "table_count")}
        compare = bitmap_directory.verify_discovered_rooted_bitmap_catalog_snapshot
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            self.assertEqual(compare(runtime, snapshot, ws, **snapshot_limits)["metadata"]["version"], 2)
        legacy_export = self.root / "discovered-legacy-export.sqlite"
        exporter = bitmap_directory.export_discovered_rooted_bitmap_catalog_sqlite
        self.assertEqual(exporter(runtime, ws, legacy_export, table_count=9,
                                  **snapshot_limits)["metadata"]["version"], 2)
        with CatalogSnapshot(legacy_export, multi_bitmap=True) as snapshot:
            self.assertEqual(compare(runtime, snapshot, ws, **snapshot_limits)["catalog"]["record_count"], 1)
        bitmap_directory.stage_discoverable_rooted_bitmap_indexes(runtime, ws, **limits, **validation)
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            self.assertEqual(compare(runtime, snapshot, ws, **snapshot_limits)["edges"], 0)
        different = self.root / "discovered-index-different.sqlite"
        initialize(different)
        rng = random.Random(217)
        positions = list(range(5))
        rng.shuffle(positions)
        graph_limits = limits | validation | {"max_operations": 2, "max_touched_rows": 3,
                                               "max_edits": 3, "max_edit_bytes": 1000}
        read_limits = {key: value for key, value in graph_limits.items()
                       if key not in ("max_staged_pages", "max_operations", "max_touched_rows",
                                      "max_edits", "max_edit_bytes")}
        read_limits |= {"max_results": 8, "max_scanned_index_keys": 8}

        def verify_edges():
            saved = self.contents(ws, size)
            with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
                report = compare(runtime, snapshot, ws, **snapshot_limits)
            with closing(sqlite3.connect(sqlite)) as connection:
                rows = connection.execute(
                    "SELECT id, target_id, kind, position FROM edges WHERE source_id = 0 ORDER BY position, id").fetchall()
            self.assertEqual(report["edges"], len(rows))
            expected = [dict(zip(("id", "target_id", "kind", "position"), row)) for row in rows]
            actual, cursor = bitmap_directory.discovered_rooted_bitmap_indexed_graph_edges_page(
                runtime, ws, 0, **read_limits)
            self.assertEqual((actual, cursor), (expected, None))
            for row in expected:
                incoming, cursor = bitmap_directory.discovered_rooted_bitmap_indexed_graph_edges_page(
                    runtime, ws, row["target_id"], incoming=True, **read_limits)
                self.assertEqual((incoming, cursor), ([{"id": row["id"], "source_id": 0,
                                                        "kind": row["kind"], "position": row["position"]}], None))
            self.assertEqual(self.contents(ws, size), saved)
            return rows

        for position in positions:
            document = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "n", "kind": int(NodeKind.INTEGER_CONSTANT),
                 "value": rng.randrange(-1000, 1000), "intention": f"case {position}"},
                {"op": "edge", "source": 0, "target": "n", "kind": 1, "position": position}]}
            before = self.contents(ws, size)
            with self.assertRaises(ValueError):
                bitmap_directory.stage_discoverable_rooted_bitmap_graph_batch(
                    runtime, ws, document, **(graph_limits | {"max_operations": 1}))
            self.assertEqual(self.contents(ws, size), before)
            expected = apply_batch(sqlite, document)
            actual = bitmap_directory.stage_discoverable_rooted_bitmap_graph_batch(runtime, ws, document, **graph_limits)
            self.assertEqual(actual["graph"], expected)
            verify_edges()
        edge_ids = [row[0] for row in verify_edges()]
        before = self.contents(ws, size)
        with CatalogSnapshot(different, multi_bitmap=True) as snapshot:
            with self.assertRaises(ValueError):
                compare(runtime, snapshot, ws, **snapshot_limits)
        self.assertEqual(self.contents(ws, size), before)
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            for overrides in ({"max_write_set_bytes": size - 1}, {"max_scanned_edges": 0}):
                with self.assertRaises(ValueError):
                    compare(runtime, snapshot, ws, **(snapshot_limits | overrides))
                self.assertEqual(self.contents(ws, size), before)
        with self.assertRaisesRegex(ValueError, "pinned"):
            compare(runtime, None, ws, **snapshot_limits)
        self.assertEqual(self.contents(ws, size), before)
        rng.shuffle(edge_ids)
        for operation, edge_id in (("update_edge", edge_ids[0]), ("update_edge", edge_ids[1]),
                                   ("remove_edge", edge_ids[2]), ("remove_edge", edge_ids[3])):
            item = {"op": operation, "id": edge_id}
            if operation == "update_edge":
                item["position"] = rng.randrange(-20, 0)
            document = {"format": "gubid-graph-batch", "version": 1, "operations": [item]}
            expected = apply_batch(sqlite, document)
            actual = bitmap_directory.stage_discoverable_rooted_bitmap_graph_batch(runtime, ws, document, **graph_limits)
            self.assertEqual(actual["graph"], expected)
            verify_edges()
        destination = self.root / "discovered-index-export.sqlite"
        exporter = bitmap_directory.export_discovered_rooted_bitmap_catalog_sqlite
        export_limits = snapshot_limits | {"table_count": 9}
        before = self.contents(ws, size)
        records = bitmap_directory._iter_validated_rooted_catalog_records
        closed = []

        def failing_records(*args, **kwargs):
            with closing(records(*args, **kwargs)) as stream:
                try:
                    yield next(stream)
                    raise ValueError("injected export failure")
                finally:
                    closed.append(True)

        with patch.object(bitmap_directory, "_iter_validated_rooted_catalog_records", side_effect=failing_records):
            with self.assertRaisesRegex(ValueError, "injected export"):
                exporter(runtime, ws, destination, **export_limits)
        self.assertEqual(closed, [True])
        self.assertFalse(destination.exists())
        self.assertEqual(self.contents(ws, size), before)
        report = exporter(runtime, ws, destination, **export_limits)
        self.assertEqual(report["metadata"]["version"], 3)
        with CatalogSnapshot(destination, multi_bitmap=True) as snapshot:
            self.assertEqual(compare(runtime, snapshot, ws, **snapshot_limits)["edges"], 3)
        exported = destination.read_bytes()
        with self.assertRaises(FileExistsError):
            exporter(runtime, ws, destination, **export_limits)
        self.assertEqual(destination.read_bytes(), exported)
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)

    @unittest.skipIf(os.name == "nt", "Rooted journal publication is not supported on Windows")
    def test_seeded_rooted_graph_batches_match_sqlite(self):
        from gubid.__main__ import main
        from gubid.database import initialize
        from gubid.helper import inspect_nodes
        from gubid.native_catalog import RecoveredNativeCatalog, _invoke

        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        sqlite = self.root / "rooted-random-reference.sqlite"
        initialize(sqlite)
        common = dict(max_directory_pages=1, max_ranges=1, max_file_pages=80, max_owned_pages=60,
                      max_value_bytes=256, max_records=50, max_total_bytes=5000)
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            migrate_snapshot_to_rooted_bitmap_catalog(
                runtime, snapshot, directory_path=str(self.root), private_name="rooted-random-private",
                destination_name="rooted-random", bootstrap_temporary_name="rooted-random-bootstrap-temp",
                bootstrap_journal_name="rooted-random-bootstrap-journal",
                import_temporary_name="rooted-random-import-temp", import_journal_name="rooted-random-import-journal",
                identity=123, bootstrap_transaction=7601, import_transaction=7602, page_count=80,
                capacity=48, cache_capacity=2, max_write_set_bytes=200000, max_staged_pages=48, **common)
        path = self.root / "rooted-random"
        with RecoveredNativeCatalog(runtime, str(path), 2, 123, directory_path=str(self.root),
                                    database_name=path.name, journal_name="rooted-random-import-journal") as recovered:
            ws = _invoke(runtime, 18, 1, recovered.cache, 48)
            try:
                size = _invoke(runtime, 6, 11, ws)
                options = dict(common, table_count=9, max_write_set_bytes=size, max_staged_pages=48,
                               max_operations=2, max_touched_rows=3, max_edits=3, max_edit_bytes=1000)
                randomizer = random.Random(217)
                positions = list(range(5))
                randomizer.shuffle(positions)
                node_ids = []
                for index, position in enumerate(positions, 1):
                    document = {"format": "gubid-graph-batch", "version": 1, "operations": [
                        {"op": "node", "as": "n", "kind": int(NodeKind.INTEGER_CONSTANT),
                         "value": randomizer.randrange(-1000, 1000), "intention": f"case {position}"},
                        {"op": "edge", "source": 0, "target": "n", "kind": 1, "position": position}]}
                    before = self.contents(ws, size)
                    with self.assertRaises(ValueError):
                        stage_rooted_bitmap_graph_batch(runtime, ws, document, **(options | {"max_operations": 1}))
                    self.assertEqual(self.contents(ws, size), before)
                    expected = apply_batch(sqlite, document)
                    node_ids.append(expected["aliases"]["n"])
                    actual = stage_rooted_bitmap_graph_batch(runtime, ws, document, **options)
                    self.assertEqual(actual["graph"], expected)
                    with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
                        self.assertEqual(verify_rooted_bitmap_catalog_snapshot(
                            runtime, snapshot, ws, **common)["record_count"], 1 + 3 * index)
                journal = self.open_journal("rooted-random-update-temp")
                try:
                    self.assertGreater(commit_rooted_bitmap_catalog(
                        runtime, ws, journal, 7603, directory_path=str(self.root), database_name=path.name,
                        temporary_name="rooted-random-update-temp", journal_name="rooted-random-update-journal",
                        table_count=9, max_staged_pages=48, **common), 0)
                finally:
                    self.assertEqual(self.call(6, 2, journal)[0], 0)
            finally:
                _invoke(runtime, 18, 2, ws)
        with RecoveredNativeCatalog(runtime, str(path), 2, 123, directory_path=str(self.root),
                                    database_name=path.name, journal_name="rooted-random-update-journal") as recovered:
            ws = _invoke(runtime, 18, 1, recovered.cache, 1)
            try:
                with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
                    self.assertEqual(verify_rooted_bitmap_catalog_snapshot(runtime, snapshot, ws, **common)
                                     ["record_count"], 16)
                requested = [node_ids[0], node_ids[1], node_ids[0]]
                with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_catalog",
                           wraps=validate_rooted_bitmap_catalog) as validate:
                    inspected = inspect_rooted_bitmap_nodes(runtime, ws, requested, table_count=9, max_nodes=3,
                                                           max_edges=2, max_scanned_edges=5, **common)
                self.assertEqual(validate.call_count, 1)
                self.assertEqual(inspected, inspect_nodes(sqlite, requested, max_nodes=3, max_edges=2))
                inspected[0]["node"]["intention"] = "changed"
                self.assertNotEqual(inspected[0], inspected[2])
                with self.assertRaises(ValueError):
                    inspect_rooted_bitmap_nodes(runtime, ws, requested, table_count=9, max_nodes=2,
                                                max_edges=2, max_scanned_edges=5, **common)
                with self.assertRaises(ValueError):
                    inspect_rooted_bitmap_nodes(runtime, ws, [node_ids[0]], table_count=9, max_nodes=1,
                                                max_edges=2, max_scanned_edges=4, **common)
                with self.assertRaises(ValueError):
                    inspect_rooted_bitmap_nodes(runtime, ws, [999999], table_count=9, max_nodes=1,
                                                max_edges=2, max_scanned_edges=5, **common)
            finally:
                _invoke(runtime, 18, 2, ws)
        query_path = self.root / "rooted-random-query.json"
        query_path.write_text(json.dumps({"format": "gubid-graph-query-requests", "version": 1, "requests": [
            {"type": "nodes", "max_results": 10},
            {"type": "edges", "node_id": 0, "max_results": 10}]}), encoding="utf-8")
        options = ["rooted-graph-query-batch", str(path), str(query_path), "--identity", "123", "--journal",
                   "rooted-random-update-journal", "--max-requests", "2", "--max-total-results", "20",
                   "--max-nodes", "5", "--max-edges", "5", "--max-node-intention-bytes", "30",
                   "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "80",
                   "--max-owned-pages", "60", "--max-value-bytes", "256", "--max-records", "50",
                   "--max-total-bytes", "5000", "--build-root", str(self.root), "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(options), 0, errors.getvalue())
        result = json.loads(output.getvalue())
        self.assertEqual(result["format"], "gubid-rooted-graph-query-results")
        self.assertEqual(len(result["pages"][0]["nodes"]), 5)
        self.assertEqual([edge["position"] for edge in result["pages"][1]["edges"]], list(range(5)))
        chain_path = self.root / "rooted-random-query-chain.json"
        chain_path.write_text(json.dumps({"format": "gubid-graph-query-requests", "version": 1, "requests": [
            {"type": "nodes", "max_results": 2},
            {"type": "nodes", "max_results": 2, "continue_from": 0},
            {"type": "edges", "node_id": 0, "max_results": 2},
            {"type": "edges", "node_id": 0, "max_results": 2, "continue_from": 2}]}), encoding="utf-8")
        chain_options = [*options[:2], str(chain_path), *options[3:], "--max-requests", "4",
                         "--max-total-results", "8"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(chain_options), 0, errors.getvalue())
        pages = json.loads(output.getvalue())["pages"]
        self.assertEqual(pages[1]["lower"], pages[0]["next_lower"])
        self.assertEqual(pages[3]["cursor"], pages[2]["next_cursor"])
        self.assertEqual(len(pages[0]["nodes"] + pages[1]["nodes"]), 4)
        self.assertEqual([edge["position"] for page in pages[2:] for edge in page["edges"]], list(range(4)))
        node_id = result["pages"][0]["nodes"][0]["id"]
        edge_id = result["pages"][1]["edges"][0]["id"]
        lookup_path = self.root / "rooted-random-lookup.json"
        lookup_path.write_text(json.dumps({"format": "gubid-native-lookup", "version": 1, "keys": [
            {"table": "raw_nodes", "key": node_id}, {"table": "edges", "key": edge_id},
            {"table": "edges", "key": 999999}, {"table": "raw_nodes", "key": node_id}]}), encoding="utf-8")
        lookup_options = ["rooted-get", str(path), str(lookup_path), "--identity", "123", "--journal",
                          "rooted-random-update-journal", "--max-requests", "4", "--max-directory-pages", "1",
                          "--max-ranges", "1", "--max-file-pages", "80", "--max-owned-pages", "60",
                          "--max-value-bytes", "256", "--max-records", "50", "--max-total-bytes", "5000",
                          "--build-root", str(self.root), "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(lookup_options), 0, errors.getvalue())
        rows = json.loads(output.getvalue())["rows"]
        self.assertEqual(rows[0]["id"], node_id)
        self.assertEqual(rows[1]["id"], edge_id)
        self.assertIsNone(rows[2])
        self.assertEqual(rows[0], rows[3])
        catalog_query_path = self.root / "rooted-random-catalog-query.json"
        catalog_query_path.write_text(json.dumps({
            "format": "gubid-rooted-catalog-query-requests", "version": 1, "requests": [
                {"type": "get", "table": "raw_nodes", "key": node_id},
                {"type": "get", "table": "edges", "key": 999999},
                {"type": "scan", "table": "raw_nodes", "max_results": 2},
                {"type": "scan", "table": "raw_nodes", "max_results": 2, "lower_from": 2},
                {"type": "scan", "table": "edges", "lower": edge_id, "max_results": 1},
                {"type": "scan", "table": "edges", "max_results": 1, "lower_from": 4}]}), encoding="utf-8")
        catalog_options = ["rooted-catalog-query-batch", str(path), str(catalog_query_path),
                           "--identity", "123", "--journal", "rooted-random-update-journal",
                           "--max-requests", "6", "--max-total-results", "8",
                           *lookup_options[lookup_options.index("--max-directory-pages"):]]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             patch("gubid.native_bitmap_directory.validate_rooted_bitmap_catalog",
                   wraps=validate_rooted_bitmap_catalog) as validate, \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(catalog_options), 0, errors.getvalue())
        self.assertEqual(validate.call_count, 1)
        catalog_result = json.loads(output.getvalue())
        self.assertEqual(catalog_result["format"], "gubid-rooted-catalog-query-results")
        self.assertEqual(catalog_result["results"][0]["rows"], [rows[0]])
        self.assertEqual(catalog_result["results"][1]["rows"], [None])
        self.assertEqual(len(catalog_result["results"][2]["rows"]), 2)
        self.assertIsNotNone(catalog_result["results"][2]["next_lower"])
        self.assertEqual(catalog_result["results"][3]["lower"], catalog_result["results"][2]["next_lower"])
        self.assertEqual(len(catalog_result["results"][3]["rows"]), 2)
        self.assertEqual(catalog_result["results"][4]["rows"][0]["id"], edge_id)
        self.assertEqual(catalog_result["results"][5]["lower"], catalog_result["results"][4]["next_lower"])
        self.assertEqual(len(catalog_result["results"][5]["rows"]), 1)
        with patch("gubid.__main__._build_rooted_runtime") as build, \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main([*catalog_options, "--max-total-results", "7"]), 2)
            build.assert_not_called()
        inspect_options = ["rooted-nodes-inspect", str(path), str(node_id), str(node_id), "--identity", "123",
                           "--journal", "rooted-random-update-journal", "--max-nodes", "2", "--max-edges", "2",
                           "--max-scanned-edges", "5", "--max-directory-pages", "1", "--max-ranges", "1",
                           "--max-file-pages", "80", "--max-owned-pages", "60", "--max-value-bytes", "256",
                           "--max-records", "50", "--max-total-bytes", "5000", "--build-root", str(self.root),
                           "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(inspect_options), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["nodes"], inspect_nodes(sqlite, [node_id, node_id]))
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main([*options, "--max-edges", "4"]), 2)
            self.assertEqual(main([*options, "--max-node-intention-bytes", "29"]), 2)
        query_path.write_text(json.dumps({"format": "gubid-graph-query-requests", "version": 1,
                                          "requests": [{"type": "nodes", "max_results": 10}]}), encoding="utf-8")
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(options), 0, errors.getvalue())
        self.assertEqual(len(json.loads(output.getvalue())["pages"][0]["nodes"]), 5)
        edit_path = self.root / "rooted-random-edit.json"
        changed_node = dict(rows[0], intention="updated")
        changed_edge = dict(rows[1], id=-100)
        edit_document = {"format": "gubid-native-edits", "version": 1,
                         "edits": [{"op": "put", "table": "raw_nodes", "row": changed_node},
                                   {"op": "delete", "table": "edges", "key": edge_id},
                                   {"op": "put", "table": "edges", "row": changed_edge}]}
        edit_path.write_text(json.dumps(edit_document), encoding="utf-8")
        edit_options = [str(path), str(edit_path), "--identity", "123", "--journal", "rooted-random-update-journal",
                        "--max-edits", "3", "--max-edit-bytes", "200", "--max-write-set-bytes", "200000",
                        "--max-staged-pages", "48", "--capacity", "48", "--max-directory-pages", "1",
                        "--max-ranges", "1", "--max-file-pages", "80", "--max-owned-pages", "60",
                        "--max-value-bytes", "256", "--max-records", "50", "--max-total-bytes", "5000",
                        "--build-root", str(self.root), "--build-name", "unused"]
        before = path.read_bytes()
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(["rooted-edit-preview", *edit_options]), 0, errors.getvalue())
        preview = json.loads(output.getvalue())
        self.assertEqual(preview["format"], "gubid-rooted-edit-preview")
        self.assertEqual(path.read_bytes(), before)
        edit_path.write_text(json.dumps({"format": "gubid-native-edits", "version": 1, "edits": [
            {"op": "delete", "table": "raw_nodes", "key": node_id}]}), encoding="utf-8")
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["rooted-edit-apply", *edit_options, "--temporary", "rooted-edit-temp",
                                   "--commit-journal", "rooted-edit-journal", "--transaction", "7604"]), 2)
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse((self.root / "rooted-edit-temp").exists())
        self.assertFalse((self.root / "rooted-edit-journal").exists())
        edit_path.write_text(json.dumps(edit_document), encoding="utf-8")
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["rooted-edit-preview", *edit_options, "--max-edit-bytes", "0"]), 2)
        self.assertEqual(path.read_bytes(), before)
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(["rooted-edit-apply", *edit_options, "--temporary", "rooted-edit-temp",
                                   "--commit-journal", "rooted-edit-journal", "--transaction", "7604"]),
                             0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["results"], preview["results"])
        with closing(sqlite3.connect(sqlite)) as reference:
            reference.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?", ("updated", node_id))
            reference.execute("UPDATE edges SET id = ? WHERE id = ?", (-100, edge_id))
            reference.commit()
        compare = ["rooted-compare", str(path), str(sqlite), "--identity", "123", "--journal",
                   "rooted-edit-journal", "--max-directory-pages", "1", "--max-ranges", "1",
                   "--max-file-pages", "80", "--max-owned-pages", "60", "--max-value-bytes", "256",
                   "--max-records", "50", "--max-total-bytes", "5000", "--build-root", str(self.root),
                   "--build-name", "unused"]
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(compare), 0)

    @unittest.skipIf(os.name == "nt", "Rooted journal publication is not supported on Windows")
    def test_rooted_compaction_cli_preview_and_apply(self):
        from gubid.__main__ import main
        from gubid.database import initialize

        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        sqlite = self.root / "compact-source.sqlite"
        initialize(sqlite)
        document = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "node", "as": f"n{i}", "kind": int(NodeKind.BLOCK), "intention": "x" * 1000}
            for i in range(4)]}
        node_ids = list(apply_batch(sqlite, document)["aliases"].values())
        common = dict(max_directory_pages=1, max_ranges=1, max_file_pages=40, max_owned_pages=30,
                      max_value_bytes=1500, max_records=10, max_total_bytes=10000)
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            migrate_snapshot_to_rooted_bitmap_catalog(
                runtime, snapshot, directory_path=str(self.root), private_name="compact-private",
                destination_name="compact", bootstrap_temporary_name="compact-bootstrap-temp",
                bootstrap_journal_name="compact-bootstrap-journal", import_temporary_name="compact-import-temp",
                import_journal_name="compact-import-journal", identity=123, bootstrap_transaction=8101,
                import_transaction=8102, page_count=40, capacity=30, cache_capacity=2,
                max_write_set_bytes=200000, max_staged_pages=30, **common)
        path = self.root / "compact"
        edit = self.root / "compact-edit.json"
        edit.write_text(json.dumps({"format": "gubid-native-edits", "version": 1, "edits": [
            {"op": "delete", "table": "raw_nodes", "key": node_ids[0]}]}), encoding="utf-8")
        options = ["--identity", "123", "--journal", "compact-import-journal", "--capacity", "30",
                   "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "40",
                   "--max-owned-pages", "30", "--max-value-bytes", "1500", "--max-records", "10",
                   "--max-total-bytes", "10000", "--max-write-set-bytes", "200000", "--max-staged-pages", "30",
                   "--build-root", str(self.root), "--build-name", "unused"]
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["rooted-edit-apply", str(path), str(edit), *options, "--max-edits", "1",
                                   "--max-edit-bytes", "0", "--temporary", "compact-edit-temp",
                                   "--commit-journal", "compact-edit-journal", "--transaction", "8103"]), 0)
        with closing(sqlite3.connect(sqlite)) as reference:
            reference.execute("DELETE FROM raw_nodes WHERE id = ?", (node_ids[0],))
            reference.commit()
        options[3] = "compact-edit-journal"
        request = [str(path), "2", *options, "--max-pairs", "1", "--max-merges", "1"]
        before = path.read_bytes()
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(["rooted-compact-preview", *request]), 0, errors.getvalue())
        preview = json.loads(output.getvalue())
        self.assertEqual(len(preview["released_pages"]), 1)
        self.assertEqual(path.read_bytes(), before)
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["rooted-compact-preview", *request, "--max-pairs", "0"]), 2)
        self.assertEqual(path.read_bytes(), before)
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(["rooted-compact-apply", *request, "--temporary", "compact-merge-temp",
                                   "--commit-journal", "compact-merge-journal", "--transaction", "8104"]),
                             0, errors.getvalue())
        result = json.loads(output.getvalue())
        self.assertEqual(result["released_pages"], preview["released_pages"])
        self.assertEqual(result["next_key"], preview["next_key"])
        from gubid.native_catalog import RecoveredNativeCatalog, _invoke
        with RecoveredNativeCatalog(runtime, str(path), 2, 123, directory_path=str(self.root),
                                    database_name=path.name, journal_name="compact-merge-journal") as recovered:
            ws = _invoke(runtime, 18, 1, recovered.cache, 1)
            try:
                with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
                    self.assertEqual(verify_rooted_bitmap_catalog_snapshot(runtime, snapshot, ws, **common)
                                     ["record_count"], 4)
            finally:
                _invoke(runtime, 18, 2, ws)

    @unittest.skipIf(os.name == "nt", "Rooted journal publication is not supported on Windows")
    def test_migrate_pinned_snapshot_to_rooted_catalog(self):
        from gubid.__main__ import main
        from gubid.database import initialize

        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        sqlite = self.root / "rooted-migrate-source.sqlite"
        initialize(sqlite)
        args = dict(directory_path=str(self.root), private_name="rooted-migrate-private",
                    destination_name="rooted-migrate-final", bootstrap_temporary_name="rooted-migrate-bootstrap-temp",
                    bootstrap_journal_name="rooted-migrate-bootstrap-journal",
                    import_temporary_name="rooted-migrate-import-temp",
                    import_journal_name="rooted-migrate-import-journal", identity=123,
                    bootstrap_transaction=7501, import_transaction=7502, page_count=25, capacity=23,
                    cache_capacity=1, max_directory_pages=1, max_ranges=1, max_file_pages=25,
                    max_owned_pages=19, max_write_set_bytes=200000, max_staged_pages=23,
                    max_value_bytes=100, max_records=1, max_total_bytes=100)
        private, destination = self.root / args["private_name"], self.root / args["destination_name"]
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            for overrides in ({"max_records": 0}, {"import_transaction": 7501},
                              {"destination_name": args["private_name"]}):
                with self.assertRaises(ValueError):
                    migrate_snapshot_to_rooted_bitmap_catalog(runtime, snapshot, **(args | overrides))
                self.assertFalse(private.exists())
        cli = ["rooted-migrate", str(sqlite), "--directory", str(self.root), "--private-name", args["private_name"],
               "--destination-name", args["destination_name"], "--bootstrap-temporary-name",
               args["bootstrap_temporary_name"], "--bootstrap-journal-name", args["bootstrap_journal_name"],
               "--import-temporary-name", args["import_temporary_name"], "--import-journal-name",
               args["import_journal_name"], "--identity", "123", "--bootstrap-transaction", "7501",
               "--import-transaction", "7502", "--page-count", "25", "--capacity", "23",
               "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "25",
               "--max-owned-pages", "19", "--max-write-set-bytes", "200000", "--max-staged-pages", "23",
               "--max-value-bytes", "100", "--max-records", "1", "--max-total-bytes", "100",
               "--build-root", str(self.root), "--build-name", "unused"]
        with patch("gubid.__main__._build_rooted_runtime") as build, \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main([*cli, "--destination-name", sqlite.name]), 2)
        build.assert_not_called()
        original_sqlite = sqlite.read_bytes()
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(cli), 0, errors.getvalue())
        report = json.loads(output.getvalue())
        self.assertEqual(report["format"], "gubid-rooted-migration-result")
        self.assertEqual(report["record_count"], 1)
        self.assertGreater(report["committed_pages"], 0)
        self.assertEqual(sqlite.read_bytes(), original_sqlite)
        self.assertFalse(private.exists())
        self.assertTrue(destination.exists())
        options = ["rooted-export", str(destination), "--output", str(self.root / "rooted-migrate-copy.sqlite"),
                   "--identity", "123", "--journal", args["import_journal_name"], "--max-directory-pages", "1",
                   "--max-ranges", "1", "--max-file-pages", "25", "--max-owned-pages", "19",
                   "--max-value-bytes", "100", "--max-records", "1", "--max-total-bytes", "100",
                   "--build-root", str(self.root), "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(options), 0, errors.getvalue())
        with CatalogSnapshot(sqlite, multi_bitmap=True) as original, \
             CatalogSnapshot(self.root / "rooted-migrate-copy.sqlite", multi_bitmap=True) as copy:
            self.assertEqual(list(original.records()), list(copy.records()))
        compare = ["rooted-compare", str(destination), str(sqlite), *options[4:]]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(compare), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["format"], "gubid-rooted-comparison")
        self.assertEqual(json.loads(output.getvalue())["record_count"], 1)
        changed = self.root / "rooted-migrate-changed.sqlite"
        with closing(sqlite3.connect(sqlite)) as original, closing(sqlite3.connect(changed)) as copy:
            original.backup(copy)
            copy.execute("UPDATE metadata SET language_version = 21")
            copy.commit()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["rooted-compare", str(destination), str(changed), *options[4:]]), 2)

    @unittest.skipIf(os.name == "nt", "Rooted journal publication is not supported on Windows")
    def test_rooted_import_cli_into_empty_bootstrap(self):
        from gubid.__main__ import main
        from gubid.database import initialize

        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        path = self.root / "rooted-cli-created"
        create = ["rooted-create", str(path), "--identity", "123", "--transaction", "7503",
                  "--temporary", "rooted-import-bootstrap-temp", "--journal", "rooted-import-bootstrap-journal",
                  "--page-count", "25", "--capacity", "23", "--max-directory-pages", "1",
                  "--max-ranges", "1", "--max-file-pages", "25", "--max-owned-pages", "19",
                  "--max-write-set-bytes", "200000", "--max-staged-pages", "23",
                  "--build-root", str(self.root), "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(create), 0, errors.getvalue())
        sqlite = self.root / "rooted-import-source.sqlite"
        initialize(sqlite)
        options = ["rooted-import", str(path), str(sqlite), "--identity", "123", "--journal",
                   "rooted-import-bootstrap-journal", "--temporary", "rooted-import-temp", "--commit-journal",
                   "rooted-import-journal", "--transaction", "7504", "--max-write-set-bytes", "200000",
                   "--max-staged-pages", "16", "--max-directory-pages", "1", "--max-ranges", "1",
                   "--max-file-pages", "25", "--max-owned-pages", "19", "--max-value-bytes", "100",
                   "--max-records", "1", "--max-total-bytes", "100", "--build-root", str(self.root),
                   "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(options), 0, errors.getvalue())
        result = json.loads(output.getvalue())
        self.assertEqual(result["record_count"], 1)
        self.assertGreater(result["committed_pages"], 0)
        self.assertEqual(result["source"], str(sqlite))
        self.assertEqual(result["destination"], str(path))
        retry = [*options, "--journal", "rooted-import-journal", "--temporary", "rooted-import-retry"]
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(retry), 2)
        self.assertFalse((self.root / "rooted-import-retry").exists())
        with patch("gubid.__main__._build_rooted_runtime") as build, \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["rooted-import", str(path), str(path), *options[3:]]), 2)
        build.assert_not_called()
        validation = ["rooted-validate", str(path), "--identity", "123", "--journal", "rooted-import-journal",
                      "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "25",
                      "--max-owned-pages", "19", "--max-value-bytes", "100", "--max-records", "1",
                      "--max-total-bytes", "100", "--build-root", str(self.root), "--build-name", "unused"]
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(validation), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["record_count"], 1)
        exported = self.root / "rooted-import-export.sqlite"
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["rooted-export", str(path), *validation[2:], "--output", str(exported)]), 0)
        with CatalogSnapshot(sqlite, multi_bitmap=True) as original, \
             CatalogSnapshot(exported, multi_bitmap=True) as copy:
            self.assertEqual(list(original.records()), list(copy.records()))
        different = self.root / "rooted-publish-different.sqlite"
        with closing(sqlite3.connect(sqlite)) as original, closing(sqlite3.connect(different)) as copy:
            original.backup(copy)
            copy.execute("UPDATE metadata SET language_version = 21")
            copy.commit()
        published = self.root / "rooted-published"
        publish_args = dict(directory_path=str(self.root), private_name=path.name, destination_name=published.name,
                            journal_name="rooted-import-journal", identity=123, capacity=16, cache_capacity=1,
                            max_directory_pages=1, max_ranges=1, max_file_pages=25, max_owned_pages=19,
                            max_value_bytes=100, max_records=1, max_total_bytes=100)
        with CatalogSnapshot(different, multi_bitmap=True) as snapshot:
            with self.assertRaisesRegex(ValueError, "Catalog record differs"):
                publish_verified_rooted_bitmap_catalog(runtime, snapshot, **publish_args)
        self.assertFalse(published.exists())
        self.assertTrue(path.exists())
        published.write_bytes(b"existing destination")
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            with self.assertRaises(FileExistsError):
                publish_verified_rooted_bitmap_catalog(runtime, snapshot, **publish_args)
        self.assertEqual(published.read_bytes(), b"existing destination")
        published.unlink()
        with CatalogSnapshot(sqlite, multi_bitmap=True) as snapshot:
            self.assertEqual(publish_verified_rooted_bitmap_catalog(runtime, snapshot, **publish_args)["record_count"], 1)
        self.assertFalse(path.exists())
        output, errors = io.StringIO(), io.StringIO()
        with patch("gubid.__main__._build_rooted_runtime", return_value=runtime), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(["rooted-validate", str(published), *validation[2:]]), 0, errors.getvalue())
        self.assertEqual(json.loads(output.getvalue())["record_count"], 1)

    def test_read_rooted_inline_and_overflow_values(self):
        _, before, file_id, cache, ws, runtime, _, _, limits, _ = self.rooted_overflow_fixture()
        read_limits = limits | {"max_value_bytes": 6}
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 6}
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, 43, b"", **edit_limits), 1)
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, 44, b"hello", **edit_limits), 1)
        saved = self.contents(ws, size)
        for key, expected in ((41, None), (42, b"abcdef"), (43, b""), (44, b"hello")):
            self.assertEqual(get_rooted_bitmap_value(runtime, ws, 1, key, **read_limits), expected)
        for table, key, overrides in ((2, 42, {}), (1, 0, {}), (1, 42, {"max_value_bytes": 5}),
                                      (1, 43, {"max_value_bytes": True}), (True, 42, {})):
            with self.assertRaises((ValueError, NativeCatalogError)):
                get_rooted_bitmap_value(runtime, ws, table, key, **(read_limits | overrides))
        scan_limits = read_limits | {"max_records": 3, "max_total_bytes": 11}
        with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                   wraps=validate_rooted_bitmap_directory) as validate:
            self.assertEqual(scan_rooted_bitmap_values(runtime, ws, 1, **scan_limits),
                             [(42, b"abcdef"), (43, b""), (44, b"hello")])
        self.assertEqual(validate.call_count, 1)
        for overrides in ({"max_records": 2}, {"max_total_bytes": 10}, {"max_value_bytes": 5},
                          {"max_records": True}):
            with self.assertRaises(ValueError):
                scan_rooted_bitmap_values(runtime, ws, 1, **(scan_limits | overrides))
        page_limits = read_limits | {"max_results": 1, "max_total_bytes": 6}
        with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                   wraps=validate_rooted_bitmap_directory) as validate:
            page, cursor = rooted_bitmap_values_page(runtime, ws, 1, **page_limits)
        self.assertEqual(validate.call_count, 1)
        self.assertEqual((page, cursor), ([(42, b"abcdef")], 43))
        page, cursor = rooted_bitmap_values_page(runtime, ws, 1, start_key=cursor, **page_limits)
        self.assertEqual((page, cursor), ([(43, b"")], 44))
        page, cursor = rooted_bitmap_values_page(runtime, ws, 1, start_key=cursor, **page_limits)
        self.assertEqual((page, cursor), ([(44, b"hello")], None))
        self.assertEqual(rooted_bitmap_values_page(runtime, ws, 1, start_key=45, **page_limits), ([], None))
        self.assertEqual(rooted_bitmap_values_page(runtime, ws, 1, start_key=2**63 - 1, **page_limits),
                         ([], None))
        for overrides in ({"max_results": 0}, {"start_key": 0}, {"max_total_bytes": 5},
                          {"max_value_bytes": 5}, {"max_results": True}):
            with self.assertRaises(ValueError):
                rooted_bitmap_values_page(runtime, ws, 1, **(page_limits | overrides))
        with self.assertRaises(ValueError):
            rooted_bitmap_values_page(runtime, ws, 2, **page_limits)
        from gubid.native_bitmap_directory import _invoke, _iter_validated_rooted_bitmap_values
        allocated = set()

        def tracked_invoke(target, library, operation, *arguments):
            result = _invoke(target, library, operation, *arguments)
            if (library, operation) == (6, 10):
                allocated.add(result)
            elif (library, operation) == (6, 17):
                allocated.remove(arguments[0])
            return result

        with patch("gubid.native_bitmap_directory._invoke", side_effect=tracked_invoke):
            records = _iter_validated_rooted_bitmap_values(
                runtime, ws, 1, max_records=1, max_value_bytes=6, max_total_bytes=6)
            self.assertEqual(next(records), (42, b"abcdef"))
            records.close()
            self.assertFalse(allocated)
            records = _iter_validated_rooted_bitmap_values(
                runtime, ws, 1, max_records=1, max_value_bytes=6, max_total_bytes=6)
            self.assertEqual(next(records), (42, b"abcdef"))
            with self.assertRaises(ValueError):
                next(records)
            self.assertFalse(allocated)
        page, cursor = rooted_bitmap_values_reverse_page(runtime, ws, 1, **page_limits)
        self.assertEqual((page, cursor), ([(44, b"hello")], 43))
        page, cursor = rooted_bitmap_values_reverse_page(runtime, ws, 1, start_key=cursor, **page_limits)
        self.assertEqual((page, cursor), ([(43, b"")], 42))
        page, cursor = rooted_bitmap_values_reverse_page(runtime, ws, 1, start_key=cursor, **page_limits)
        self.assertEqual((page, cursor), ([(42, b"abcdef")], None))
        self.assertEqual(rooted_bitmap_values_reverse_page(runtime, ws, 1, start_key=41, **page_limits), ([], None))
        with self.assertRaises(ValueError):
            rooted_bitmap_values_reverse_page(runtime, ws, 1, **(page_limits | {"start_key": 0}))
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)

    def test_auto_split_overflow_insert(self):
        path, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 7
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10,
                                "max_value_bytes": 1275}
        clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_overflow_auto_split(
            runtime, clone, 1, 43, b"small overflow", **edit_limits), (1, (4,), 0))
        no_split = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, no_split, 0, size), (0, 0))
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(stage_rooted_bitmap_overflow_auto_split(
                runtime, no_split, 1, 43, b"small overflow", **edit_limits, gubid_split_planning=True), (1, (4,), 0))
            self.assertFalse(any(call.args[1:3] == (79, 2) for call in native.call_args_list))
        self.assertEqual(self.contents(no_split, size), self.contents(clone, size))
        self.assertEqual(self.call(6, 17, clone), (0, 0))
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, key, b"a" * 1275, **edit_limits), 1)
        saved = self.contents(ws, size)
        probe_root, probe_leaf, probe_work, probe_envelope = self.buffer(), self.buffer(), self.buffer(), self.buffer(32)
        self.assertEqual(self.call(79, 5, ws, 2, 35, 32, probe_root, probe_leaf, probe_work, probe_envelope),
                         (0, 0))
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaises((ValueError, NativeCatalogError)):
            stage_rooted_bitmap_overflow_auto_split(
                runtime, ws, 1, 35, b"overflow", **(edit_limits | {"max_owned_pages": 6}))
        self.assertEqual(self.contents(ws, size), saved)
        planned = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, planned, 0, size), (0, 0))
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_overflow_auto_split(
                runtime, planned, 1, 35, b"overflow", **edit_limits, gubid_split_planning=1)
        with self.assertRaises((ValueError, NativeCatalogError)):
            stage_rooted_bitmap_overflow_auto_split(
                runtime, planned, 1, 35, b"overflow",
                **(edit_limits | {"max_owned_pages": 6}), gubid_split_planning=True)
        self.assertEqual(self.contents(planned, size), saved)
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(stage_rooted_bitmap_overflow_auto_split(
                runtime, planned, 1, 35, b"overflow", **edit_limits, gubid_split_planning=True), (1, (8,), 4))
            self.assertTrue(any(call.args[1:3] == (79, 2) for call in native.call_args_list))
        self.assertEqual(stage_rooted_bitmap_overflow_auto_split(runtime, ws, 1, 35, b"overflow", **edit_limits),
                         (1, (8,), 4))
        self.assertEqual(self.contents(planned, size), self.contents(ws, size))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 7})
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 4, ws, 2, page), (0, 1))
        leaf_id = self.call(14, 3, page, 35)[1]
        self.assertEqual(self.call(18, 4, ws, leaf_id, leaf)[0], 0)
        envelope, output = self.buffer(32), self.buffer(8)
        self.assertEqual(self.call(13, 4, leaf, 35, envelope, 0), (0, 32))
        self.assertEqual(self.call(23, 5, envelope), (0, 8))
        self.assertEqual(self.call(21, 5, ws, 8, page, output, 0), (0, 8))
        self.assertEqual(self.contents(output, 8), b"overflow")
        journal = self.open_journal("overflow-split-temp")
        commit_args = limits | {"directory_path": str(self.root), "database_name": path.name,
                                "temporary_name": "overflow-split-temp", "journal_name": "overflow-split-journal",
                                "max_staged_pages": 10}
        if os.name == "nt":
            with self.assertRaises(BitmapDirectoryCommitError):
                commit_rooted_bitmap_directory(runtime, ws, journal, 7403, **commit_args)
        else:
            self.assertGreater(commit_rooted_bitmap_directory(runtime, ws, journal, 7403, **commit_args), 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        if os.name != "nt":
            reopened = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
            _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
            _, ws = self.call(18, 1, cache, 4)
            self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                             expected | {"ordinary_pages": 7})
            self.assertEqual(self.call(21, 5, ws, 8, page, output, 0), (0, 8))
            self.assertEqual(self.contents(output, 8), b"overflow")
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_gubid_inserts_inline_with_automatic_split(self):
        _, before, file_id, _, ws, runtime, _, _, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 6
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 1100}
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, root, leaf, left, right, bitmap, target, work = (self.buffer() for _ in range(8))
        indexes, images, planned = self.buffer(16), self.buffer(8192), self.buffer(8)
        value, envelope = self.buffer(1000), self.buffer(1032)
        self.write(value, b"b" * 1000)
        private, reference = self.buffer(size), self.buffer(size)
        args = [private, 2, 25, value, sequence, descriptor, ids, verify, root, leaf, left, right,
                bitmap, target, indexes, images, planned, 10, work, envelope, 0]
        for target_set in (private, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
        initial = self.contents(private, size)
        probe = [private, 2, 25, 1032, root, leaf, work, envelope]
        self.assertEqual(self.call(79, 5, *probe), (0, 1))
        self.assertEqual(self.contents(private, size), initial)
        self.assertEqual(self.call(79, 3, *args), (0, 0))
        self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, reference, 1, 25, b"b" * 1000,
                                                         **edit_limits), (1, 0))
        self.assertEqual(self.contents(private, size), self.contents(reference, size))
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, key, b"a" * 1000, **edit_limits),
                             (1, 0))
        saved = self.contents(ws, size)
        fragmented, compacted = self.buffer(size), self.buffer(size)
        for target_set in (fragmented, compacted):
            self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
            self.assertEqual(delete_rooted_bitmap_value(
                runtime, target_set, 1, 20, **{k: v for k, v in edit_limits.items() if k != "max_value_bytes"}), 1)
        probe[0] = fragmented
        fragmented_before = self.contents(fragmented, size)
        self.assertEqual(self.call(79, 5, *probe), (0, 2))
        self.assertEqual(self.contents(fragmented, size), fragmented_before)
        with self.assertRaises((ValueError, NativeCatalogError)):
            stage_rooted_bitmap_inline(runtime, compacted, 1, 25, b"b" * 1000, **edit_limits)
        compact_args = args.copy()
        compact_args[0] = fragmented
        self.assertEqual(self.call(79, 3, *compact_args), (0, 0))
        self.assertEqual(stage_rooted_bitmap_inline_compact(
            runtime, compacted, 1, 25, b"b" * 1000, **edit_limits), 1)
        self.assertEqual(self.contents(fragmented, size), self.contents(compacted, size))
        for target_set in (private, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
        probe[0] = private
        self.assertEqual(self.call(79, 5, *probe), (0, 0))
        for index, replacement in ((1, 0), (2, 10), (2, 0), (3, 4065), (4, leaf), (7, root)):
            invalid = probe.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(79, 5, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        for index, replacement in ((1, 0), (2, 0), (3, root), (8, leaf), (16, sequence),
                                   (17, -1), (18, target), (19, self.buffer(1031)), (15, self.buffer(8191))):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(79, 3, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        for length in (4008, 4009):
            failed = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, failed, 0, size), (0, 0))
            invalid = args.copy()
            invalid[0], invalid[3], invalid[19] = failed, self.buffer(length), self.buffer(length + 32)
            self.assertNotEqual(self.call(79, 3, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        limited = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, limited, 0, size), (0, 0))
        invalid = args.copy()
        invalid[0], invalid[17] = limited, self.call(18, 3, limited)[1]
        self.assertNotEqual(self.call(79, 3, *invalid)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(79, 3, *args), (0, 4))
        self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, reference, 1, 25, b"b" * 1000,
                                                         **edit_limits, gubid_split_planning=True), (1, 4))
        self.assertEqual(self.contents(private, size), self.contents(reference, size))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, private, **limits),
                         expected | {"ordinary_pages": 6})
        duplicate = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, duplicate, 0, size), (0, 0))
        invalid = args.copy()
        invalid[0], invalid[2] = duplicate, 10
        self.assertNotEqual(self.call(79, 3, *invalid)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_replaces_inline_with_automatic_split(self):
        _, before, file_id, _, ws, runtime, _, _, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 6
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 2000}
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, root, leaf, left, right, bitmap, target, work = (self.buffer() for _ in range(8))
        indexes, images, planned = self.buffer(16), self.buffer(8192), self.buffer(8)
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, key, b"a" * 1000, **edit_limits),
                             (1, 0))
        saved = self.contents(ws, size)
        private, reference = self.buffer(size), self.buffer(size)
        for target_set in (private, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
        value, envelope = self.buffer(2000), self.buffer(2032)
        self.write(value, b"b" * 2000)
        args = [private, 2, 10, value, sequence, descriptor, ids, verify, root, leaf, left, right,
                bitmap, target, indexes, images, planned, 10, work, envelope, 0]
        for index, replacement in ((1, 0), (2, 0), (2, 25), (3, root), (8, leaf), (16, sequence),
                                   (17, -1), (18, target), (19, self.buffer(2031))):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(79, 9, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        conservative = args.copy()
        conservative[2] = 20
        self.assertNotEqual(self.call(79, 9, *conservative)[0], 0)
        self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.call(79, 9, *args), (0, 4))
        self.assertEqual(stage_rooted_bitmap_inline_auto(
            runtime, reference, 1, 10, b"b" * 2000, **edit_limits,
            reclaim_replaced_inline=True, gubid_split_planning=True), (0, 4))
        self.assertEqual(self.contents(private, size), self.contents(reference, size))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, private, **limits),
                         expected | {"ordinary_pages": 6})
        small, small_envelope, direct = self.buffer(2), self.buffer(34), self.buffer(size)
        self.write(small, b"ok")
        self.assertEqual(self.call(6, 15, ws, 0, direct, 0, size), (0, 0))
        args[0], args[3], args[19] = direct, small, small_envelope
        self.assertEqual(self.call(79, 9, *args), (0, 0))
        self.assertEqual(self.call(6, 15, ws, 0, reference, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_inline_auto(
            runtime, reference, 1, 10, b"ok", **edit_limits, reclaim_replaced_inline=True), (0, 0))
        self.assertEqual(self.contents(direct, size), self.contents(reference, size))
        for target_set in (direct, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
            self.assertEqual(delete_rooted_bitmap_value(
                runtime, target_set, 1, 20, **{k: v for k, v in edit_limits.items() if k != "max_value_bytes"}), 1)
        compact_value, compact_envelope = self.buffer(1900), self.buffer(1932)
        self.write(compact_value, b"c" * 1900)
        args[0], args[3], args[19] = direct, compact_value, compact_envelope
        self.assertEqual(self.call(79, 9, *args), (0, 0))
        self.assertEqual(stage_rooted_bitmap_inline_auto(
            runtime, reference, 1, 10, b"c" * 1900, **edit_limits, reclaim_replaced_inline=True), (0, 0))
        self.assertEqual(self.contents(direct, size), self.contents(reference, size))
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.contents(ws, size), saved)

    def test_gubid_inserts_overflow_with_automatic_split(self):
        _, before, file_id, _, ws, runtime, _, _, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 8
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 4061}
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, root, leaf, left, right, bitmap, target, work = (self.buffer() for _ in range(8))
        indexes, images, planned, envelope = self.buffer(16), self.buffer(8192), self.buffer(8), self.buffer(32)
        node = encode_catalog_row("raw_nodes", {
            "id": 35, "kind": int(NodeKind.BLOCK), "intention": "i" * 3977, "activated": 1})[2]
        text_one = encode_catalog_row("text_constants", {"node_id": 35, "value": "t" * 4044})[2]
        text = encode_catalog_row("text_constants", {"node_id": 35, "value": "t" * 4045})[2]
        binary = encode_catalog_row("bytes_constants", {"node_id": 35, "value": b"\x00\xff" * 2022 + b"x"},
                                    table_count=10)[2]
        args = [0, 2, 35, 0, sequence, descriptor, ids, verify, root, leaf, left, right, bitmap, target,
                indexes, images, planned, 10, work, envelope, 2, 10, 2]
        initial = self.contents(ws, size)
        for table, record in ((2, node), (5, text_one), (5, text), (10, binary)):
            with self.subTest(table=table):
                private, reference, source = self.buffer(size), self.buffer(size), self.buffer(len(record))
                self.write(source, record)
                for target_set in (private, reference):
                    self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
                args[0], args[3], args[20] = private, source, table
                self.assertEqual(self.call(79, 6, *args), (0, 0))
                self.assertEqual(stage_rooted_bitmap_overflow_auto_split(
                    runtime, reference, 1, 35, record, **edit_limits, gubid_split_planning=True)[2], 0)
                self.assertEqual(self.contents(private, size), self.contents(reference, size))
                self.assertEqual(get_rooted_bitmap_value(
                    runtime, private, 1, 35, **limits, max_value_bytes=4061), record)
                self.assertEqual(self.contents(ws, size), initial)
        for table, record, table_count, max_pages in (
                (2, node[:-1] + b"\xff", 10, 2), (5, text_one[:-1], 10, 2),
                (10, binary, 9, 2), (10, binary, 10, 1),
                (5, encode_catalog_row("text_constants", {"node_id": 35, "value": "t" * 3992})[2], 10, 2)):
            disposable, source = self.buffer(size), self.buffer(len(record))
            self.write(source, record)
            self.assertEqual(self.call(6, 15, ws, 0, disposable, 0, size), (0, 0))
            invalid = args.copy()
            invalid[0], invalid[3], invalid[20], invalid[21], invalid[22] = (
                disposable, source, table, table_count, max_pages)
            self.assertNotEqual(self.call(79, 6, *invalid)[0], 0)
            self.assertEqual(self.contents(disposable, size), initial)
            self.assertEqual(self.contents(ws, size), initial)
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, key, b"a" * 1275, **edit_limits), 1)
        saved = self.contents(ws, size)
        private, reference, source = self.buffer(size), self.buffer(size), self.buffer(len(node))
        self.write(source, node)
        for target_set in (private, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target_set, 0, size), (0, 0))
        args[0], args[3], args[20] = private, source, 2
        for index, replacement in ((1, 0), (2, 10), (3, root), (8, leaf), (19, self.buffer(31)),
                                   (20, 4), (21, 8), (22, -1)):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(79, 6, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        for index, replacement in ((17, self.call(18, 3, ws)[1]), (22, 0)):
            disposable = self.buffer(size)
            self.assertEqual(self.call(6, 15, ws, 0, disposable, 0, size), (0, 0))
            invalid = args.copy()
            invalid[0], invalid[index] = disposable, replacement
            self.assertNotEqual(self.call(79, 6, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(79, 6, *args), (0, 4))
        self.assertEqual(stage_rooted_bitmap_overflow_auto_split(
            runtime, reference, 1, 35, node, **edit_limits, gubid_split_planning=True), (1, (8,), 4))
        self.assertEqual(self.contents(private, size), self.contents(reference, size))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, private, **limits),
                         expected | {"ordinary_pages": 7})
        fragmented = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, fragmented, 0, size), (0, 0))
        self.assertEqual(delete_rooted_bitmap_value(
            runtime, fragmented, 1, 20, **{k: v for k, v in edit_limits.items() if k != "max_value_bytes"}), 1)
        self.assertEqual(self.call(79, 5, fragmented, 2, 35, 32, root, leaf, work, envelope), (0, 2))
        args[0] = fragmented
        self.assertEqual(self.call(79, 6, *args), (0, 0))
        self.assertEqual(get_rooted_bitmap_value(
            runtime, fragmented, 1, 35, **limits, max_value_bytes=4061), node)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, fragmented, **limits),
                         expected | {"ordinary_pages": 6})
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_plans_and_stages_rooted_leaf_split(self):
        _, before, file_id, _, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 6
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 1100}
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, key, b"a" * 1000, **edit_limits),
                             (1, 0))
        saved = self.contents(ws, size)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, root, leaf_scratch, left, right, bitmap, target = (self.buffer() for _ in range(7))
        indexes, images, planned, private = self.buffer(16), self.buffer(8192), self.buffer(8), self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        args = [private, 2, 25, 1032, sequence, descriptor, ids, verify, root, leaf_scratch,
                left, right, bitmap, target, indexes, images, planned, 10]
        for index, replacement in ((1, 0), (2, 0), (3, -1), (3, 4064), (3, 4065), (8, leaf_scratch),
                                   (16, sequence), (16, self.buffer(7)), (17, -1), (17, 0)):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(79, 2, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        limited = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, limited, 0, size), (0, 0))
        invalid = args.copy()
        invalid[0], invalid[17] = limited, self.call(18, 3, limited)[1]
        self.assertNotEqual(self.call(79, 2, *invalid)[0], 0)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.call(79, 2, *args), (0, 4))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, private, **limits),
                         expected | {"ordinary_pages": 6})
        split_options = {key: value for key, value in edit_limits.items() if key != "max_value_bytes"}
        wrapped, reference = self.buffer(size), self.buffer(size)
        for target in (wrapped, reference):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        for table, key, envelope, options in ((0, 25, 1032, split_options), (1, 0, 1032, split_options),
                                              (1, 25, -1, split_options), (1, 25, 4065, split_options),
                                              (2, 25, 1032, split_options),
                                              (1, 25, 1032, split_options | {"max_owned_pages": 5}),
                                              (1, 25, 1032, split_options | {"max_staged_pages": 0}),
                                              (1, 25, 1032, split_options | {"other_pages": (4,)})):
            with self.assertRaises((ValueError, NativeCatalogError)):
                bitmap_directory.split_rooted_bitmap_leaf_gubid_auto(
                    runtime, wrapped, table, key, envelope, **options)
            self.assertEqual(self.contents(wrapped, size), saved)
        pivot = bitmap_directory._choose_rooted_bitmap_pivot(runtime, reference, 1, 25, 1032)
        planned_page, = plan_rooted_bitmap_pages(runtime, reference, 1, **split_options)
        self.assertEqual(split_rooted_bitmap_leaf(runtime, reference, 1, pivot, planned_page, **split_options), 4)
        self.assertEqual(bitmap_directory.split_rooted_bitmap_leaf_gubid_auto(
            runtime, wrapped, 1, 25, 1032, **split_options), 4)
        self.assertEqual(self.contents(wrapped, size), self.contents(reference, size))
        self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, private, 1, 25, b"b" * 1000, **edit_limits),
                         (1, 0))
        self.assertEqual(self.call(18, 4, private, 2, page), (0, 1))
        for key in (10, 20, 25, 30, 42):
            child = self.call(14, 3, page, key)[1]
            self.assertEqual(self.call(18, 4, private, child, leaf)[0], 0)
            self.assertNotEqual(self.call(13, 2, leaf, key), (0, -1))
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_stages_rooted_leaf_split(self):
        _, before, file_id, _, ws, runtime, page, leaf, limits, _ = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 6
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 1100}
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, key, b"a" * 1000, **edit_limits),
                             (1, 0))
        saved = self.contents(ws, size)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, root, leaf_scratch, left, right, bitmap, target = (self.buffer() for _ in range(7))
        indexes, images, private = self.buffer(16), self.buffer(8192), self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        args = [private, 2, 25, 4, sequence, descriptor, ids, verify, root, leaf_scratch,
                left, right, bitmap, target, indexes, images]
        for index, value in ((2, 0), (3, 5), (8, leaf_scratch), (14, self.buffer(8))):
            invalid = args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 41, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        self.assertEqual(self.call(68, 41, *args), (0, 4))
        self.assertEqual(self.call(18, 4, private, 2, page), (0, 1))
        for key, child in ((10, 5), (20, 5), (30, 4), (42, 4)):
            self.assertEqual(self.call(14, 3, page, key), (0, child))
            self.assertEqual(self.call(18, 4, private, child, leaf), (0, 1))
            self.assertNotEqual(self.call(13, 2, leaf, key), (0, -1))
        merged, merge_indexes, merge_images = self.buffer(), self.buffer(8), self.buffer()
        merge_args = [private, 2, 0, sequence, descriptor, ids, verify, root, left, right, merged,
                      bitmap, target, merge_indexes, merge_images]
        split_before = self.contents(private, size)
        for index, value in ((2, -1), (2, 1), (7, left)):
            invalid = merge_args.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 42, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), split_before)
        self.assertEqual(self.call(68, 42, *merge_args), (0, 4))
        self.assertEqual(self.call(18, 4, private, 2, page), (0, 1))
        self.assertEqual(self.call(14, 2, page), (0, 1))
        for key in (10, 20, 30, 42):
            self.assertEqual(self.call(14, 3, page, key), (0, 5))
            self.assertEqual(self.call(18, 4, private, 5, leaf), (0, 1))
            self.assertNotEqual(self.call(13, 2, leaf, key), (0, -1))
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_gubid_split_pivot_matches_reference(self):
        _, before, file_id, _, ws, runtime, page, leaf, limits, _ = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 6
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 1100}
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, key, b"a" * 1000, **edit_limits),
                             (1, 0))
        rng = random.Random(8462)
        root_scratch, leaf_scratch = self.buffer(), self.buffer()
        for split in (False, True):
            if split:
                split_rooted_bitmap_leaf(runtime, ws, 1, 25, 4,
                                         **(limits | {"max_write_set_bytes": size, "max_staged_pages": 10}))
            saved = self.contents(ws, size)
            for _ in range(90):
                key = rng.choice((1, 10, 20, 25, 30, 42, 43, 2**63 - 2, 2**63 - 1, rng.randrange(1, 100)))
                new_size = rng.choice((0, 32, 500, 1032, 2000, 4008, 4064))
                self.assertEqual(self.call(18, 4, ws, 2, page)[0], 0)
                child = self.call(14, 3, page, key)[1]
                count = self.call(14, 2, page)[1]
                index = next(i for i in range(count) if self.call(14, 5, page, i)[1] == child)
                root_before = self.contents(page)
                self.assertEqual(self.call(68, 40, page, key), (0, index))
                self.assertEqual(self.contents(page), root_before)
                lower = self.call(14, 4, page, index - 1)[1] if index else 0
                upper = self.call(14, 4, page, index)[1]
                self.assertEqual(self.call(18, 4, ws, child, leaf)[0], 0)
                entries, cursor = [], 0
                while True:
                    cursor = self.call(13, 7, leaf, cursor)[1]
                    if not cursor:
                        break
                    entries.append((cursor, self.call(13, 3, leaf, cursor)[1]))
                old = next((length for existing, length in entries if existing == key), None)
                extra = 24 + new_size if old is None else 8 + new_size if new_size > old else 0
                choices = []
                for pivot in {lower + 1, key, *(existing for existing, _ in entries)}:
                    if not lower < pivot < upper:
                        continue
                    left = 32 + sum(24 + length for existing, length in entries if existing <= pivot)
                    right = 32 + sum(24 + length for existing, length in entries if existing > pivot)
                    if key <= pivot:
                        left += extra
                    else:
                        right += extra
                    if left <= 4096 and right <= 4096:
                        choices.append((max(left, right), pivot))
                expected = min(choices)[1] if choices else 0
                self.assertEqual(self.call(68, 38, ws, 2, key, new_size, root_scratch, leaf_scratch), (0, expected))
            for args in ((ws, 2, 0, 32, root_scratch, leaf_scratch),
                         (ws, 2, 1, 4065, root_scratch, leaf_scratch),
                         (ws, 2, 1, 32, root_scratch, root_scratch)):
                self.assertNotEqual(self.call(68, 38, *args)[0], 0)
            self.assertNotEqual(self.call(68, 40, page, 0)[0], 0)
            self.assertNotEqual(self.call(68, 40, self.buffer(4095), 1)[0], 0)
            self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_auto_split_and_insert_is_atomic(self):
        path, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 6
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10,
                                "max_value_bytes": 4010}
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, key, b"a" * 1000, **edit_limits),
                             (1, 0))
        saved = self.contents(ws, size)
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_inline_auto(runtime, ws, 1, 35, b"b" * 1000,
                                            **(edit_limits | {"max_owned_pages": 5}))
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaisesRegex(ValueError, "no fitting leaf split"):
            stage_rooted_bitmap_inline_auto(runtime, ws, 1, 35, b"b" * 4010, **edit_limits)
        self.assertEqual(self.contents(ws, size), saved)
        planned, legacy, no_split = self.buffer(size), self.buffer(size), self.buffer(size)
        for target in (planned, legacy, no_split):
            self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_inline_auto(runtime, planned, 1, 35, b"b" * 1000,
                                            **edit_limits, gubid_split_planning=1)
        for options, payload in ((edit_limits | {"max_owned_pages": 5}, b"b" * 1000),
                                 (edit_limits, b"b" * 4010)):
            with self.assertRaises((ValueError, NativeCatalogError)):
                stage_rooted_bitmap_inline_auto(runtime, planned, 1, 35, payload,
                                                **options, gubid_split_planning=True)
            self.assertEqual(self.contents(planned, size), saved)
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(stage_rooted_bitmap_inline_auto(
                runtime, no_split, 1, 10, b"short", **edit_limits, gubid_split_planning=True), (0, 0))
            self.assertFalse(any(call.args[1:3] == (79, 2) for call in native.call_args_list))
            self.assertEqual(stage_rooted_bitmap_inline_auto(
                runtime, planned, 1, 35, b"b" * 1000, **edit_limits, gubid_split_planning=True), (1, 4))
            self.assertTrue(any(call.args[1:3] == (79, 2) for call in native.call_args_list))
        self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, legacy, 1, 35, b"b" * 1000, **edit_limits), (1, 4))
        self.assertEqual(self.contents(planned, size), self.contents(legacy, size))
        typed = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, typed, 0, size), (0, 0))
        _, typed_key, typed_record = encode_catalog_row("text_constants", {"node_id": 35, "value": "b" * 1000})
        self.assertEqual(stage_rooted_bitmap_inline_auto(
            runtime, typed, 1, typed_key, typed_record, **edit_limits, _catalog_table=5), (1, 4))
        self.assertEqual(get_rooted_bitmap_value(runtime, typed, 1, typed_key, **limits, max_value_bytes=4010),
                         typed_record)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, 35, b"b" * 1000, **edit_limits),
                         (1, 4))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 6})
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 4, ws, 2, page), (0, 1))
        for key, data in ((10, b"a" * 1000), (20, b"a" * 1000), (30, b"a" * 1000), (35, b"b" * 1000)):
            leaf_id = self.call(14, 3, page, key)[1]
            self.assertEqual(self.call(18, 4, ws, leaf_id, leaf)[0], 0)
            envelope, output = self.buffer(1032), self.buffer(1000)
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, 1032))
            self.assertEqual(self.call(23, 6, envelope, 0, output, 0, 1000), (0, 1000))
            self.assertEqual(self.contents(output, 1000), data)
        self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, 35, b"short", **edit_limits), (0, 0))
        journal = self.open_journal("auto-split-temp")
        commit_args = limits | {"directory_path": str(self.root), "database_name": path.name,
                                "temporary_name": "auto-split-temp", "journal_name": "auto-split-journal",
                                "max_staged_pages": 10}
        if os.name == "nt":
            with self.assertRaises(BitmapDirectoryCommitError):
                commit_rooted_bitmap_directory(runtime, ws, journal, 7402, **commit_args)
        else:
            self.assertGreater(commit_rooted_bitmap_directory(runtime, ws, journal, 7402, **commit_args), 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        if os.name != "nt":
            reopened = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
            _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
            _, ws = self.call(18, 1, cache, 4)
            self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                             expected | {"ordinary_pages": 6})
            self.assertEqual(self.call(18, 4, ws, 2, page), (0, 0))
            leaf_id = self.call(14, 3, page, 35)[1]
            self.assertEqual(self.call(18, 4, ws, leaf_id, leaf), (0, 0))
            short, output = self.buffer(37), self.buffer(5)
            self.assertEqual(self.call(13, 4, leaf, 35, short, 0), (0, 37))
            self.assertEqual(self.call(23, 6, short, 0, output, 0, 5), (0, 5))
            self.assertEqual(self.contents(output, 5), b"short")
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_auto_split_multiple_leaf_ranges(self):
        _, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 9
        edit_limits = limits | {"max_write_set_bytes": self.call(6, 11, ws)[1], "max_staged_pages": 10,
                                "max_value_bytes": 1000}
        results = {}
        for key in (60, 10, 50, 20, 40, 30, 70):
            payload = bytes([key]) * 1000
            inserted, new_leaf = stage_rooted_bitmap_inline_auto(runtime, ws, 1, key, payload, **edit_limits)
            self.assertEqual(inserted, 1)
            if new_leaf:
                results[key] = new_leaf
        self.assertGreaterEqual(len(results), 2)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 5 + len(results)})
        scanned = scan_rooted_bitmap_values(runtime, ws, 1, **limits, max_value_bytes=1000,
                                             max_records=8, max_total_bytes=7006)
        self.assertEqual(scanned, [(key, b"abcdef" if key == 42 else bytes([key]) * 1000)
                                   for key in (10, 20, 30, 40, 42, 50, 60, 70)])
        paged, cursor = [], 1
        while cursor is not None:
            page_rows, cursor = rooted_bitmap_values_page(
                runtime, ws, 1, start_key=cursor, max_results=3, max_value_bytes=1000,
                max_total_bytes=3000, **limits)
            paged.extend(page_rows)
        self.assertEqual(paged, scanned)
        page_rows, cursor = rooted_bitmap_values_page(
            runtime, ws, 1, start_key=41, max_results=2, max_value_bytes=1000,
            max_total_bytes=1006, **limits)
        self.assertEqual(page_rows, scanned[4:6])
        self.assertEqual(cursor, 60)
        paged, cursor = [], 2**63 - 1
        while cursor is not None:
            page_rows, cursor = rooted_bitmap_values_reverse_page(
                runtime, ws, 1, start_key=cursor, max_results=3, max_value_bytes=1000,
                max_total_bytes=3000, **limits)
            paged.extend(page_rows)
        self.assertEqual(paged, list(reversed(scanned)))
        page_rows, cursor = rooted_bitmap_values_reverse_page(
            runtime, ws, 1, start_key=49, max_results=2, max_value_bytes=1000,
            max_total_bytes=1006, **limits)
        self.assertEqual(page_rows, [scanned[4], scanned[3]])
        self.assertEqual(cursor, 30)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 4, ws, 2, page), (0, 1))
        envelope, output = self.buffer(1032), self.buffer(1000)
        for key in (10, 20, 30, 40, 50, 60, 70):
            leaf_id = self.call(14, 3, page, key)[1]
            self.assertEqual(self.call(18, 4, ws, leaf_id, leaf)[0], 0)
            self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, 1032))
            self.assertEqual(self.call(23, 6, envelope, 0, output, 0, 1000), (0, 1000))
            self.assertEqual(self.contents(output, 1000), bytes([key]) * 1000)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)

    def test_auto_split_reclaims_replaced_overflow(self):
        _, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 6
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10,
                                "max_value_bytes": 1000}
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, key, b"a" * 1000, **edit_limits), 1)
        saved = self.contents(ws, size)
        with self.assertRaises((ValueError, NativeCatalogError)):
            stage_rooted_bitmap_inline_auto(runtime, ws, 1, 42, b"b" * 1000, **edit_limits)
        self.assertEqual(self.contents(ws, size), saved)
        planned = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, planned, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, planned, 1, 42, b"b" * 1000,
                                                         **edit_limits, reclaim_overflow=True,
                                                         gubid_split_planning=True), (0, 4))
        self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, 42, b"b" * 1000,
                                                         **edit_limits, reclaim_overflow=True), (0, 4))
        self.assertEqual(self.contents(planned, size), self.contents(ws, size))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 4})
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 4, ws, 2, page), (0, 1))
        leaf_id = self.call(14, 3, page, 42)[1]
        self.assertEqual(self.call(18, 4, ws, leaf_id, leaf)[0], 0)
        envelope, output = self.buffer(1032), self.buffer(1000)
        self.assertEqual(self.call(13, 4, leaf, 42, envelope, 0), (0, 1032))
        self.assertEqual(self.call(23, 6, envelope, 0, output, 0, 1000), (0, 1000))
        self.assertEqual(self.contents(output, 1000), b"b" * 1000)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)

    def test_auto_split_growing_replacement(self):
        _, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 6
        edit_limits = limits | {"max_write_set_bytes": self.call(6, 11, ws)[1], "max_staged_pages": 10,
                                "max_value_bytes": 1800}
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, key, b"a" * 800, **edit_limits),
                             (1, 0))
        self.assertEqual(stage_rooted_bitmap_inline_auto(runtime, ws, 1, 20, b"b" * 1800, **edit_limits),
                         (0, 4))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 6})
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 4, ws, 2, page), (0, 1))
        leaf_id = self.call(14, 3, page, 20)[1]
        self.assertEqual(self.call(18, 4, ws, leaf_id, leaf), (0, 1))
        envelope, output = self.buffer(1832), self.buffer(1800)
        self.assertEqual(self.call(13, 4, leaf, 20, envelope, 0), (0, 1832))
        self.assertEqual(self.call(23, 6, envelope, 0, output, 0, 1800), (0, 1800))
        self.assertEqual(self.contents(output, 1800), b"b" * 1800)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)

    def test_replacing_large_inline_value_with_compaction(self):
        _, before, file_id, cache, ws, runtime, _, _, limits, expected = self.rooted_overflow_fixture()
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 4010}
        self.assertEqual(delete_rooted_bitmap_value(
            runtime, ws, 1, 42, reclaim_overflow=True, **{k: v for k, v in edit_limits.items()
                                                        if k != "max_value_bytes"}), 1)
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, 10, b"other", **edit_limits), 1)
        _, key, original = encode_catalog_row("text_constants", {"node_id": 50, "value": "a" * 3000})
        _, _, replacement = encode_catalog_row("text_constants", {"node_id": 50, "value": "b" * 3500})
        self.assertEqual(stage_rooted_bitmap_inline(
            runtime, ws, 1, key, original, **edit_limits, _catalog_table=5), 1)
        saved = self.contents(ws, size)
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline_compact(runtime, ws, 1, key, replacement, **edit_limits, _catalog_table=5)
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline_compact(runtime, ws, 1, key, b"x" * 4010, **edit_limits,
                                               reclaim_replaced_inline=True)
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline_compact(runtime, ws, 1, 60, b"x" * 4010, **edit_limits,
                                               reclaim_replaced_inline=True)
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_inline_compact(runtime, ws, 1, key, b"invalid", **edit_limits,
                                               _catalog_table=5, reclaim_replaced_inline=True)
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_inline_compact(runtime, ws, 1, key, replacement, **edit_limits,
                                               reclaim_replaced_inline=1)
        automatic = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, automatic, 0, size), (0, 0))
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_inline_auto(runtime, automatic, 1, key, replacement, **edit_limits,
                                            _catalog_table=5)
        self.assertEqual(self.contents(automatic, size), saved)
        self.assertEqual(stage_rooted_bitmap_inline_auto(
            runtime, automatic, 1, key, replacement, **edit_limits, _catalog_table=5,
            reclaim_replaced_inline=True), (0, 0))
        self.assertEqual(get_rooted_bitmap_value(
            runtime, automatic, 1, key, **limits, max_value_bytes=4010), replacement)
        self.assertEqual(get_rooted_bitmap_value(
            runtime, automatic, 1, 10, **limits, max_value_bytes=4010), b"other")
        private, directory = self.buffer(size), self.buffer()
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        self.assertEqual(self.call(18, 4, private, 1, directory)[0], 0)
        root_id = self.call(70, 4, directory, 1)[1]
        source, root, leaf, work, envelope = (self.buffer(length) for length in (4010, 4096, 4096, 4096, 4042))
        self.write(source, b"x" * 4010)
        raw = [private, root_id, key, source, root, leaf, work, envelope, 0, 10]
        self.assertEqual(self.call(68, 92, *raw), (0, -1))
        self.assertEqual(self.contents(private, size), saved)
        for index, value in ((4, leaf), (9, 0)):
            invalid = raw.copy()
            invalid[index] = value
            self.assertNotEqual(self.call(68, 92, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(stage_rooted_bitmap_inline_compact(
                runtime, ws, 1, key, replacement, **edit_limits, _catalog_table=5,
                reclaim_replaced_inline=True), 0)
        self.assertEqual(sum(call.args[1:3] == (68, 92) for call in native.call_args_list), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, ws, 1, key, **limits, max_value_bytes=4010), replacement)
        self.assertEqual(get_rooted_bitmap_value(runtime, ws, 1, 10, **limits, max_value_bytes=4010), b"other")
        self.assertEqual(stage_rooted_bitmap_inline_compact(
            runtime, ws, 1, 60, b"new", **edit_limits, reclaim_replaced_inline=True), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, ws, 1, 60, **limits, max_value_bytes=4010), b"new")
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits)["table_count"],
                         expected["table_count"])
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)

    def test_compacted_inline_replacement_reclaims_old_overflow(self):
        _, before, file_id, cache, ws, runtime, _, _, limits, expected = self.rooted_overflow_fixture()
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10, "max_value_bytes": 4008}
        saved = self.contents(ws, size)
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline_compact(runtime, ws, 1, 42, b"z" * 4008,
                                               **edit_limits, reclaim_overflow=True)
        self.assertEqual(self.contents(ws, size), saved)
        automatic = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, automatic, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_inline_auto(
            runtime, automatic, 1, 42, b"z" * 4008, **edit_limits, reclaim_overflow=True,
            reclaim_replaced_inline=True), (0, 0))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, automatic, **limits),
                         expected | {"ordinary_pages": 3})
        self.assertEqual(get_rooted_bitmap_value(
            runtime, automatic, 1, 42, **limits, max_value_bytes=4008), b"z" * 4008)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(stage_rooted_bitmap_inline_compact(
            runtime, ws, 1, 42, b"z" * 4008, **edit_limits, reclaim_overflow=True,
            reclaim_replaced_inline=True), 0)
        self.assertEqual(get_rooted_bitmap_value(runtime, ws, 1, 42, **limits, max_value_bytes=4008), b"z" * 4008)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 3})
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)

    def test_compacting_inline_checks_catalog_records(self):
        _, before, file_id, _, trees = self.fixture()
        ws = trees[0]
        size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, size)
        rows = [("raw_nodes", {"id": 2, "kind": int(NodeKind.BYTES_CONSTANT), "intention": "", "activated": 1}),
                ("metadata", {"singleton": 1, "entry_function_id": None, "language_version": 22, "library_id": None}),
                ("bytes_constants", {"node_id": 2, "value": b"a"})]
        rows.extend(("edges", {"id": edge_id, "source_id": 1, "target_id": 2, "kind": 2, "position": -1})
                    for edge_id in (1, -1, 0, -(2**63)))
        for name, row in rows:
            table, key, record = encode_catalog_row(name, row, table_count=10)
            private, reference = self.buffer(size), self.buffer(size)
            for target in (private, reference):
                self.assertEqual(self.call(6, 15, ws, 0, target, 0, size), (0, 0))
            source, root, leaf, work, envelope = (self.buffer(length) for length in
                                                   (len(record), 4096, 4096, 4096, len(record) + 32))
            self.write(source, record)
            args = [private, 2, key, source, root, leaf, work, envelope, table, 100]
            operation = 7 if table == 2 else 8 if table in (3, 8, 9) else 10
            expected = self.call(68, operation, reference, 2, key, source, root, leaf, work, envelope,
                                 *(() if operation == 7 else (table,)))
            self.assertEqual(self.call(68, 86, *args), expected)
            self.assertEqual(self.contents(private, size), self.contents(reference, size))
            after = self.contents(private, size)
            for index, replacement in ((4, leaf), (9, 0)):
                invalid = args.copy()
                invalid[index] = replacement
                self.assertNotEqual(self.call(68, 86, *invalid)[0], 0)
                self.assertEqual(self.contents(private, size), after)
            if operation == 8:
                args[2] = key + 1
                self.assertNotEqual(self.call(68, 86, *args)[0], 0)
                self.assertEqual(self.contents(private, size), after)
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)

    def test_compact_fragmented_leaf_before_inline_retry(self):
        path, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        size = self.call(6, 11, ws)[1]
        edit_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10,
                                "max_value_bytes": 2000}
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, key, b"a" * 1000, **edit_limits), 1)
        self.assertEqual(delete_rooted_bitmap_value(runtime, ws, 1, 20,
                                                    **{k: v for k, v in edit_limits.items()
                                                       if k != "max_value_bytes"}), 1)
        saved = self.contents(ws, size)
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline(runtime, ws, 1, 35, b"b" * 1200, **edit_limits)
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline_compact(runtime, ws, 1, 35, b"b" * 2000, **edit_limits)
        self.assertEqual(self.contents(ws, size), saved)
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_inline_compact(runtime, ws, 2, 35, b"b" * 1200, **edit_limits)
        self.assertEqual(self.contents(ws, size), saved)
        typed = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, typed, 0, size), (0, 0))
        _, typed_key, typed_record = encode_catalog_row("text_constants", {"node_id": 35, "value": "b" * 1200})
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline(runtime, typed, 1, typed_key, typed_record, **edit_limits, _catalog_table=5)
        self.assertEqual(self.contents(typed, size), saved)
        self.assertEqual(stage_rooted_bitmap_inline_compact(
            runtime, typed, 1, typed_key, typed_record, **edit_limits, _catalog_table=5), 1)
        self.assertEqual(get_rooted_bitmap_value(runtime, typed, 1, typed_key, **limits, max_value_bytes=2000),
                         typed_record)
        with self.assertRaises(ValueError):
            stage_rooted_bitmap_inline_compact(runtime, ws, 1, 35, b"invalid", **edit_limits, _catalog_table=5)
        self.assertEqual(self.contents(ws, size), saved)
        private, directory = self.buffer(size), self.buffer()
        self.assertEqual(self.call(6, 15, ws, 0, private, 0, size), (0, 0))
        self.assertEqual(self.call(18, 4, private, 1, directory)[0], 0)
        for args in ((private, directory, 1, 0, 10), (private, private, 1, 35, 10),
                     (private, directory, 1, 35, 0)):
            self.assertNotEqual(self.call(68, 84, *args)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        selected = self.buffer(16)
        runtime.write_buffer(selected, (1).to_bytes(8, "little") + (35).to_bytes(8, "little"))
        raw = [private, directory, 9, selected, self.buffer(0), self.buffer(0), self.buffer(0),
               1, 1, 2000, 10, 100, 10000, 10000, self.buffer(16), self.buffer(16), 0, 0]
        for index, replacement in ((3, self.buffer(15)), (3, private), (7, 0), (10, 0)):
            invalid = raw.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 85, *invalid)[0], 0)
            self.assertEqual(self.contents(private, size), saved)
        root_id = self.call(70, 4, directory, 1)[1]
        source, root, leaf, work, envelope = (self.buffer(length) for length in (2000, 4096, 4096, 4096, 2032))
        self.write(source, b"b" * 2000)
        self.assertEqual(self.call(68, 86, private, root_id, 35, source, root, leaf, work, envelope, 0, 10),
                         (0, -1))
        self.assertEqual(self.contents(private, size), saved)
        with patch.object(bitmap_directory, "_invoke", wraps=bitmap_directory._invoke) as native:
            self.assertEqual(stage_rooted_bitmap_inline_compact(runtime, ws, 1, 35, b"b" * 1200, **edit_limits), 1)
        self.assertEqual(sum(call.args[1:3] == (68, 86) for call in native.call_args_list), 1)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits), expected)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 1))
        envelope, output = self.buffer(1232), self.buffer(1200)
        self.assertEqual(self.call(13, 4, leaf, 35, envelope, 0), (0, 1232))
        self.assertEqual(self.call(23, 6, envelope, 0, output, 0, 1200), (0, 1200))
        self.assertEqual(self.contents(output, 1200), b"b" * 1200)
        self.assertEqual(stage_rooted_bitmap_inline_compact(runtime, ws, 1, 35, b"short", **edit_limits), 0)
        journal = self.open_journal("compact-leaf-temp")
        commit_args = limits | {"directory_path": str(self.root), "database_name": path.name,
                                "temporary_name": "compact-leaf-temp", "journal_name": "compact-leaf-journal",
                                "max_staged_pages": 10}
        if os.name == "nt":
            with self.assertRaises(BitmapDirectoryCommitError):
                commit_rooted_bitmap_directory(runtime, ws, journal, 7400, **commit_args)
        else:
            self.assertGreater(commit_rooted_bitmap_directory(runtime, ws, journal, 7400, **commit_args), 0)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        if os.name != "nt":
            reopened = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
            _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
            _, ws = self.call(18, 1, cache, 4)
            self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits), expected)
            self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 0))
            short = self.buffer(37)
            self.assertEqual(self.call(13, 4, leaf, 35, short, 0), (0, 37))
            self.assertEqual(self.call(23, 6, short, 0, output, 0, 5), (0, 5))
            self.assertEqual(self.contents(output, 5), b"short")
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_split_full_rooted_leaf_and_retry_insert(self):
        path, before, file_id, cache, ws, runtime, page, leaf, limits, expected = self.rooted_overflow_fixture()
        limits["max_owned_pages"] = 6
        size = self.call(6, 11, ws)[1]
        split_limits = limits | {"max_write_set_bytes": size, "max_staged_pages": 10}
        inline_limits = split_limits | {"max_value_bytes": 1000}
        for key in (10, 20, 30):
            self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, key, b"a" * 1000, **inline_limits), 1)
        saved = self.contents(ws, size)
        with self.assertRaises(NativeCatalogError):
            stage_rooted_bitmap_inline(runtime, ws, 1, 35, b"b" * 1000, **inline_limits)
        self.assertEqual(self.contents(ws, size), saved)
        for table, pivot, new_leaf, overrides in (
            (2, 20, 4, {}), (1, 0, 4, {}), (1, 2**63 - 1, 4, {}),
            (1, 20, 2, {}), (1, 20, 13, {}), (1, 20, 4, {"max_staged_pages": 7}),
            (1, 20, 4, {"max_owned_pages": 5}),
        ):
            with self.assertRaises((ValueError, NativeCatalogError)):
                split_rooted_bitmap_leaf(runtime, ws, table, pivot, new_leaf, **(split_limits | overrides))
            self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(split_rooted_bitmap_leaf(runtime, ws, 1, 20, 4, **split_limits), 4)
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 1, 35, b"b" * 1000, **inline_limits), 1)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 6})
        self.assertEqual(self.call(18, 4, ws, 2, page), (0, 1))
        self.assertEqual(self.call(14, 3, page, 20), (0, 5))
        self.assertEqual(self.call(14, 3, page, 35), (0, 4))
        encoded, output = self.buffer(1032), self.buffer(1000)
        for leaf_id, key, data in ((5, 20, b"a" * 1000), (4, 35, b"b" * 1000)):
            self.assertEqual(self.call(18, 4, ws, leaf_id, leaf), (0, 1))
            self.assertEqual(self.call(13, 4, leaf, key, encoded, 0), (0, 1032))
            self.assertEqual(self.call(23, 6, encoded, 0, output, 0, 1000), (0, 1000))
            self.assertEqual(self.contents(output, 1000), data)
        saved = self.contents(ws, size)
        compact = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, compact, 0, size), (0, 0))
        compact_options = split_limits | {"max_pairs": 5, "max_merges": 5}
        self.assertEqual(compact_rooted_bitmap_tree(runtime, compact, 1, **compact_options), ())
        self.assertEqual(self.contents(compact, size), saved)
        self.assertEqual(delete_rooted_bitmap_value(runtime, compact, 1, 35, **split_limits), 1)
        after_delete = self.contents(compact, size)
        self.assertEqual(compact_rooted_bitmap_tree(runtime, compact, 1, **(compact_options | {"max_pairs": 0})), ())
        self.assertEqual(compact_rooted_bitmap_tree(runtime, compact, 1, **(compact_options | {"max_merges": 0})), ())
        self.assertEqual(self.contents(compact, size), after_delete)
        for overrides in ({"max_staged_pages": 2}, {"max_pairs": -1}, {"max_merges": -1}):
            with self.assertRaises(ValueError):
                compact_rooted_bitmap_tree(runtime, compact, 1, **(compact_options | overrides))
        self.assertEqual(self.contents(compact, size), after_delete)
        self.assertEqual(compact_rooted_bitmap_tree(runtime, compact, 1, **compact_options), (4,))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, compact, **limits), expected)
        self.assertEqual(self.call(18, 4, compact, 7, page), (0, 1))
        self.assertEqual(self.call(25, 5, page, 4), (0, 1))
        self.assertEqual(self.call(6, 17, compact), (0, 0))
        self.assertEqual(self.contents(ws, size), saved)
        clone = self.buffer(size)
        self.assertEqual(self.call(6, 15, ws, 0, clone, 0, size), (0, 0))
        with self.assertRaises(NativeCatalogError):
            split_rooted_bitmap_leaf(runtime, clone, 1, 20, 10, **(split_limits | {"max_owned_pages": 7}))
        self.assertEqual(self.contents(clone, size), saved)
        self.assertEqual(split_rooted_bitmap_leaf(runtime, clone, 1, 34, 10,
                                                  **(split_limits | {"max_owned_pages": 7})), 10)
        self.assertEqual(self.call(18, 4, clone, 2, page), (0, 1))
        for key, leaf_id in ((20, 5), (30, 4), (35, 10)):
            self.assertEqual(self.call(14, 3, page, key), (0, leaf_id))
        combined_root, combined_leaf = self.buffer(), self.buffer()
        clone_before = self.contents(clone, size)
        sizes = []
        for index in (0, 1):
            self.assertEqual(self.call(18, 4, clone, 2, page), (0, 1))
            expected_size = 32
            for position in (index, index + 1):
                page_id = self.call(14, 5, page, position)[1]
                self.assertEqual(self.call(18, 4, clone, page_id, leaf)[0], 0)
                cursor = 0
                while True:
                    cursor = self.call(13, 7, leaf, cursor)[1]
                    if not cursor:
                        break
                    expected_size += 24 + self.call(13, 3, leaf, cursor)[1]
            self.assertEqual(self.call(68, 39, clone, 2, index, combined_root, combined_leaf), (0, expected_size))
            sizes.append(expected_size)
        for args in ((clone, 2, -1, combined_root, combined_leaf), (clone, 2, 2, combined_root, combined_leaf),
                     (clone, 2, 0, combined_root, combined_root)):
            self.assertNotEqual(self.call(68, 39, *args)[0], 0)
        selection = self.buffer(16)
        for start in range(3):
            for limit in range(3):
                position, checked, found = start, 0, 0
                while checked < limit and position < 2:
                    checked += 1
                    if sizes[position] <= 4096:
                        found = 1
                        break
                    position += 1
                self.assertEqual(self.call(68, 43, clone, 2, start, limit, combined_root,
                                           combined_leaf, selection), (0, found))
                self.assertEqual(self.contents(selection, 16),
                                 position.to_bytes(8, "little") + checked.to_bytes(8, "little"))
        for args in ((clone, 2, 3, 1, combined_root, combined_leaf, selection),
                     (clone, 2, 0, -1, combined_root, combined_leaf, selection),
                     (clone, 2, 0, 1, combined_root, combined_leaf, combined_root)):
            self.assertNotEqual(self.call(68, 43, *args)[0], 0)
        self.assertEqual(self.contents(clone, size), clone_before)
        repeat = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, repeat, 0, size), (0, 0))
        merge_options = split_limits | {"max_owned_pages": 7}
        for key in (10, 35):
            self.assertEqual(delete_rooted_bitmap_value(runtime, repeat, 1, key, **merge_options), 1)
        page_options = compact_options | {"max_owned_pages": 7, "max_pairs": 1, "max_merges": 1}
        compaction_base = self.contents(repeat, size)
        sequence, descriptor, ids = self.work([(2, 5, 7), (7, 6, 3)])
        verify, compaction_root, compaction_left, compaction_right, merged, bitmap, target = (
            self.buffer() for _ in range(7))
        indexes, images, choice, released, result = (
            self.buffer(8), self.buffer(), self.buffer(16), self.buffer(16), self.buffer(16))
        direct, reference, integrated = self.buffer(size), self.buffer(size), self.buffer(size)

        def reference_compaction(target_set, start_key, pair_limit, merge_limit):
            self.assertEqual(self.call(18, 4, target_set, 2, page)[0], 0)
            index = self.call(68, 40, page, start_key)[1]
            examined, released_pages = 0, []
            while examined < pair_limit and len(released_pages) < merge_limit:
                self.assertEqual(self.call(18, 4, target_set, 2, page)[0], 0)
                routes = self.call(14, 2, page)[1]
                if index + 1 >= routes:
                    break
                left_key = self.call(14, 4, page, index - 1)[1] + 1 if index else 1
                combined = self.call(68, 39, target_set, 2, index, combined_root, combined_leaf)[1]
                examined += 1
                if combined <= 4096:
                    released_pages.append(merge_rooted_bitmap_leaves(runtime, target_set, 1, left_key, **merge_options))
                else:
                    index += 1
            self.assertEqual(self.call(18, 4, target_set, 2, page)[0], 0)
            routes = self.call(14, 2, page)[1]
            next_key = (self.call(14, 4, page, index - 1)[1] + 1 if index else 1) if index + 1 < routes else None
            return {"released_pages": tuple(released_pages), "examined_pairs": examined, "next_key": next_key}

        for pair_limit, merge_limit in ((0, 0), (1, 1), (2, 2), (4, 1)):
            for target_set in (direct, reference):
                self.assertEqual(self.call(6, 15, repeat, 0, target_set, 0, size), (0, 0))
            args = [direct, 2, 0, pair_limit, merge_limit, 10, sequence, descriptor, ids, verify,
                    compaction_root, compaction_left, compaction_right, merged, bitmap, target,
                    indexes, images, choice, released, result]
            status, merge_count = self.call(68, 44, *args)
            self.assertEqual(status, 0)
            resulting_index = self.call(9, 14, result, 0)[1]
            examined = self.call(9, 14, result, 8)[1]
            if pair_limit:
                expected_page = reference_compaction(reference, 1, pair_limit, merge_limit)
                self.assertEqual(merge_count, len(expected_page["released_pages"]))
                self.assertEqual(examined, expected_page["examined_pairs"])
                self.assertEqual(tuple(int.from_bytes(self.contents(released, 16)[i:i + 8], "little")
                                       for i in range(0, len(expected_page["released_pages"]) * 8, 8)),
                                 expected_page["released_pages"])
                self.assertEqual(self.call(18, 4, direct, 2, page)[0], 0)
                routes = self.call(14, 2, page)[1]
                next_key = (self.call(14, 4, page, resulting_index - 1)[1] + 1 if resulting_index else 1
                            ) if resulting_index + 1 < routes else None
                self.assertEqual(next_key, expected_page["next_key"])
            else:
                self.assertEqual((merge_count, resulting_index, examined), (0, 0, 0))
            self.assertEqual(self.contents(direct, size), self.contents(reference, size))
        self.assertEqual(self.call(6, 15, repeat, 0, direct, 0, size), (0, 0))
        args = [direct, 2, 0, 2, 2, 10, sequence, descriptor, ids, verify, compaction_root,
                compaction_left, compaction_right, merged, bitmap, target, indexes, images, choice, released, result]
        for index, replacement in ((2, 3), (3, -1), (5, 0), (19, self.buffer(8)), (20, choice)):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(68, 44, *invalid)[0], 0)
            self.assertEqual(self.contents(direct, size), compaction_base)
        self.assertEqual(self.contents(repeat, size), compaction_base)
        invoke = bitmap_directory._invoke

        def fail_after_compaction(runtime_arg, library, operation, *arguments):
            output = invoke(runtime_arg, library, operation, *arguments)
            if (library, operation) == (68, 44):
                raise ValueError("Injected post-compaction failure")
            return output

        with patch.object(bitmap_directory, "_invoke", side_effect=fail_after_compaction):
            with self.assertRaisesRegex(ValueError, "Injected post-compaction failure"):
                compact_rooted_bitmap_tree_page(runtime, repeat, 1, **page_options)
        self.assertEqual(self.contents(repeat, size), compaction_base)
        rng = random.Random(4401)
        for _ in range(12):
            source_set = self.buffer(size)
            self.assertEqual(self.call(6, 15, clone, 0, source_set, 0, size), (0, 0))
            for key in (10, 20, 30, 35):
                if rng.randrange(2):
                    self.assertEqual(delete_rooted_bitmap_value(runtime, source_set, 1, key, **merge_options), 1)
            for target_set in (direct, reference, integrated):
                self.assertEqual(self.call(6, 15, source_set, 0, target_set, 0, size), (0, 0))
            start_key, pair_limit, merge_limit = rng.choice((1, 21, 35)), rng.randrange(1, 5), rng.randrange(1, 4)
            self.assertEqual(self.call(18, 4, direct, 2, page)[0], 0)
            start_index = self.call(68, 40, page, start_key)[1]
            args = [direct, 2, start_index, pair_limit, merge_limit, 10, sequence, descriptor, ids, verify,
                    compaction_root, compaction_left, compaction_right, merged, bitmap, target,
                    indexes, images, choice, released, result]
            status, merge_count = self.call(68, 44, *args)
            self.assertEqual(status, 0)
            expected_page = reference_compaction(reference, start_key, pair_limit, merge_limit)
            self.assertEqual((merge_count, self.call(9, 14, result, 8)[1]),
                             (len(expected_page["released_pages"]), expected_page["examined_pairs"]),
                             (start_key, start_index, pair_limit, merge_limit, expected_page))
            self.assertEqual(tuple(int.from_bytes(self.contents(released, 16)[i:i + 8], "little")
                                   for i in range(0, merge_count * 8, 8)), expected_page["released_pages"])
            self.assertEqual(self.call(18, 4, direct, 2, page)[0], 0)
            resulting_index = self.call(9, 14, result, 0)[1]
            routes = self.call(14, 2, page)[1]
            next_key = (self.call(14, 4, page, resulting_index - 1)[1] + 1 if resulting_index else 1
                        ) if resulting_index + 1 < routes else None
            self.assertEqual(next_key, expected_page["next_key"])
            self.assertEqual(self.contents(direct, size), self.contents(reference, size))
            self.assertEqual(compact_rooted_bitmap_tree_page(
                runtime, integrated, 1, start_key=start_key,
                **(page_options | {"max_pairs": pair_limit, "max_merges": merge_limit})), expected_page)
            self.assertEqual(self.contents(integrated, size), self.contents(reference, size))
        first = compact_rooted_bitmap_tree_page(runtime, repeat, 1, **page_options)
        self.assertEqual(first, {"released_pages": (4,), "examined_pairs": 1, "next_key": 1})
        second = compact_rooted_bitmap_tree_page(runtime, repeat, 1, start_key=first["next_key"], **page_options)
        self.assertEqual(second, {"released_pages": (10,), "examined_pairs": 1, "next_key": None})
        self.assertEqual(self.call(6, 17, repeat), (0, 0))
        limited = self.buffer(size)
        self.assertEqual(self.call(6, 15, clone, 0, limited, 0, size), (0, 0))
        self.assertEqual(stage_rooted_bitmap_inline(runtime, limited, 1, 31, b"c" * 1000,
                                                    **(inline_limits | {"max_owned_pages": 7})), 1)
        for target_set in (direct, reference):
            self.assertEqual(self.call(6, 15, limited, 0, target_set, 0, size), (0, 0))
        args[0], args[2], args[3], args[4] = direct, 0, 2, 2
        status, merge_count = self.call(68, 44, *args)
        self.assertEqual(status, 0)
        expected_page = reference_compaction(reference, 1, 2, 2)
        self.assertEqual((merge_count, self.call(9, 14, result, 8)[1]),
                         (len(expected_page["released_pages"]), expected_page["examined_pairs"]))
        self.assertEqual(tuple(int.from_bytes(self.contents(released, 16)[i:i + 8], "little")
                               for i in range(0, merge_count * 8, 8)), expected_page["released_pages"])
        self.assertEqual(self.contents(direct, size), self.contents(reference, size))
        first = compact_rooted_bitmap_tree_page(runtime, limited, 1, **page_options)
        self.assertEqual(first, {"released_pages": (), "examined_pairs": 1, "next_key": 21})
        second = compact_rooted_bitmap_tree_page(runtime, limited, 1, start_key=first["next_key"], **page_options)
        self.assertEqual(second, {"released_pages": (10,), "examined_pairs": 1, "next_key": None})
        self.assertEqual(compact_rooted_bitmap_tree(runtime, limited, 1, **page_options), ())
        unchanged = self.contents(limited, size)
        for bad in ({"start_key": 0}, {"max_pairs": 0}, {"max_merges": 0}):
            with self.assertRaises(ValueError):
                compact_rooted_bitmap_tree_page(runtime, limited, 1, **(page_options | bad))
        self.assertEqual(self.contents(limited, size), unchanged)
        self.assertEqual(self.call(18, 4, limited, 2, page), (0, 1))
        for key in (10, 20, 30, 31, 35):
            leaf_id = self.call(14, 3, page, key)[1]
            self.assertEqual(self.call(18, 4, limited, leaf_id, leaf), (0, 1))
            self.assertNotEqual(self.call(13, 2, leaf, key), (0, -1))
        self.assertEqual(self.call(6, 17, limited), (0, 0))
        self.assertEqual(merge_rooted_bitmap_leaves(runtime, clone, 1, 30,
                                                   **(split_limits | {"max_owned_pages": 7})), 10)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, clone, **(limits | {"max_owned_pages": 7})),
                         expected | {"ordinary_pages": 6})
        self.assertEqual(self.call(18, 4, clone, 3, page), (0, 1))
        self.assertEqual(self.call(25, 5, page, 10), (0, 1))
        self.assertEqual(self.call(6, 17, clone), (0, 0))
        self.assertEqual(self.contents(ws, size), saved)
        self.assertEqual(self.read_locked(file_id), before)
        journal = self.open_journal("split-leaf-temp")
        commit_args = limits | {"directory_path": str(self.root), "database_name": path.name,
                                "temporary_name": "split-leaf-temp", "journal_name": "split-leaf-journal",
                                "max_staged_pages": 10}
        if os.name == "nt":
            with self.assertRaises(BitmapDirectoryCommitError):
                commit_rooted_bitmap_directory(runtime, ws, journal, 7401, **commit_args)
            self.assertEqual(self.call(18, 2, ws), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, file_id)[0], 0)
            return
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7401, **commit_args), 8)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 4)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits),
                         expected | {"ordinary_pages": 6})
        self.assertEqual(self.call(18, 4, ws, 2, page), (0, 0))
        for key, leaf_id in ((20, 5), (35, 4)):
            self.assertEqual(self.call(14, 3, page, key), (0, leaf_id))
            self.assertEqual(self.call(18, 4, ws, leaf_id, leaf), (0, 0))
            self.assertNotEqual(self.call(13, 2, leaf, key), (0, -1))
        merge_limits = limits | {"max_write_set_bytes": self.call(6, 11, ws)[1], "max_staged_pages": 3}
        saved = self.contents(ws, merge_limits["max_write_set_bytes"])
        for table, left_key in ((1, 20), (1, 35), (2, 20), (1, 0)):
            with self.assertRaises((ValueError, NativeCatalogError)):
                merge_rooted_bitmap_leaves(runtime, ws, table, left_key, **merge_limits)
            self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(delete_rooted_bitmap_value(runtime, ws, 1, 35, **merge_limits), 1)
        saved = self.contents(ws, len(saved))
        with self.assertRaises(ValueError):
            merge_rooted_bitmap_leaves(runtime, ws, 1, 20, **(merge_limits | {"max_staged_pages": 2}))
        self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(self.call(18, 3, ws), (0, 1))
        with self.assertRaises(NativeCatalogError):
            compact_rooted_bitmap_tree(runtime, ws, 1, max_pairs=1, max_merges=1,
                                       **(merge_limits | {"max_staged_pages": 2}))
        self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(compact_rooted_bitmap_tree(runtime, ws, 1, max_pairs=1, max_merges=1, **merge_limits), (4,))
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits), expected)
        self.assertEqual(self.call(18, 4, ws, 2, page), (0, 1))
        self.assertEqual(self.call(14, 3, page, 42), (0, 5))
        self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 1))
        self.assertNotEqual(self.call(13, 2, leaf, 42), (0, -1))
        self.assertEqual(self.call(13, 2, leaf, 35), (0, -1))
        self.assertEqual(self.call(18, 4, ws, 7, page), (0, 1))
        self.assertEqual(self.call(25, 5, page, 4), (0, 1))
        journal = self.open_journal("merge-leaf-temp")
        merge_args = commit_args | {"temporary_name": "merge-leaf-temp", "journal_name": "merge-leaf-journal"}
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7402, **merge_args), 3)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 1)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **limits), expected)
        self.assertEqual(self.call(18, 4, ws, 5, leaf), (0, 0))
        self.assertNotEqual(self.call(13, 2, leaf, 42), (0, -1))
        self.assertEqual(self.call(13, 2, leaf, 35), (0, -1))
        self.assertEqual(self.call(18, 4, ws, 7, page), (0, 0))
        self.assertEqual(self.call(25, 5, page, 4), (0, 1))
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_bootstrap_unpublished_rooted_directory(self):
        records = [(2, 5, 7), (7, 6, 3)]
        path, _, file_id, cache = self.database(
            13, records, releases={7: (2, 4, 5, 6), 3: (8, 9, 10, 11, 12)})
        _, ws = self.call(18, 1, cache, 9)
        source, _, _ = self.work(records)
        descriptors = self.contents(source, 64)
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        tables = ((1, 2, 5), (2, 4, 8))
        limits = dict(max_directory_pages=2, max_ranges=2, max_file_pages=13,
                      max_owned_pages=6, max_write_set_bytes=self.call(6, 11, ws)[1],
                      max_staged_pages=9, ranges_per_page=1)
        saved = self.contents(ws, limits["max_write_set_bytes"])
        with self.assertRaisesRegex(ValueError, "zero root page"):
            bootstrap_rooted_bitmap_directory(runtime, ws, descriptors, tables, (6, 11), **limits)
        self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        blank = self.buffer()
        self.assertEqual(self.call(6, 14, blank, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(9, 6, file_id, 1, blank), (0, 0))
        before = self.read_locked(file_id)
        self.assertEqual(self.call(11, 4, cache, blank), (0, 0))
        _, ws = self.call(18, 1, cache, 9)
        saved = self.contents(ws, limits["max_write_set_bytes"])
        for invalid_tables, overrides in (
            (((2, 2, 5), (1, 4, 8)), {}),
            (((1, 2, 5), (2, 4, 5)), {}),
            (((1, 2, 5), (2, 3, 8)), {}),
            (tables, {"max_staged_pages": 8}),
            (tables, {"max_owned_pages": 5}),
        ):
            with self.assertRaises(ValueError):
                bootstrap_rooted_bitmap_directory(runtime, ws, descriptors, invalid_tables, (6, 11),
                                                  **(limits | overrides))
            self.assertEqual(self.contents(ws, len(saved)), saved)
            self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(bootstrap_rooted_bitmap_directory(
            runtime, ws, descriptors, tables, (6, 11), **limits), 2)
        validation_limits = {key: limits[key] for key in
                             ("max_directory_pages", "max_ranges", "max_file_pages", "max_owned_pages")}
        expected = {"ordinary_pages": 6, "bitmap_ranges": 2, "directory_pages": (6, 11),
                    "table_count": 2, "directory_head": 6}
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **validation_limits), expected)
        self.assertEqual(self.read_locked(file_id), before)
        journal = self.open_journal("bootstrap-directory-temp")
        commit_args = dict(directory_path=str(self.root), database_name=path.name,
                           temporary_name="bootstrap-directory-temp", journal_name="bootstrap-directory-journal",
                           max_staged_pages=9, **validation_limits)
        if os.name == "nt":
            with self.assertRaises(NativeCatalogError) as error:
                commit_rooted_bitmap_directory(runtime, ws, journal, 7001, **commit_args)
            self.assertEqual(error.exception.code, 12)
        else:
            self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7001, **commit_args), 9)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if os.name == "nt":
            return
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 4)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **validation_limits), expected)
        new_limits = validation_limits | {"max_owned_pages": 8, "max_write_set_bytes": self.call(6, 11, ws)[1],
                                          "max_staged_pages": 4}
        saved = self.contents(ws, new_limits["max_write_set_bytes"])
        for table, root, leaf, overrides in ((1, 9, 10, {}), (3, 9, 7, {}),
                                              (3, 9, 13, {}), (3, 9, 10, {"max_staged_pages": 3}),
                                              (3, 9, 10, {"max_owned_pages": 7})):
            with self.assertRaises(ValueError):
                stage_rooted_bitmap_tree(runtime, ws, table, root, leaf, **(new_limits | overrides))
            self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(stage_rooted_bitmap_tree(runtime, ws, 3, 9, 10, **new_limits), 9)
        self.assertEqual(validate_rooted_bitmap_directory(
            runtime, ws, **(validation_limits | {"max_owned_pages": 8})),
            {"ordinary_pages": 8, "bitmap_ranges": 2, "directory_pages": (6, 11),
             "table_count": 3, "directory_head": 6})
        self.assertEqual(release_rooted_bitmap_tree(runtime, ws, 3, **new_limits), 2)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **validation_limits), expected)
        self.assertEqual(stage_rooted_bitmap_tree(runtime, ws, 3, 9, 10, **new_limits), 9)
        journal = self.open_journal("bootstrap-add-tree-temp")
        add_args = commit_args | {"temporary_name": "bootstrap-add-tree-temp",
                                  "journal_name": "bootstrap-add-tree-journal",
                                  "max_staged_pages": 4, "max_owned_pages": 8}
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7002, **add_args), 4)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 2)
        self.assertEqual(validate_rooted_bitmap_directory(
            runtime, ws, **(validation_limits | {"max_owned_pages": 8}))["table_count"], 3)
        inline_limits = validation_limits | {"max_owned_pages": 8, "max_write_set_bytes": self.call(6, 11, ws)[1],
                                             "max_staged_pages": 1, "max_value_bytes": 10}
        saved = self.contents(ws, inline_limits["max_write_set_bytes"])
        for table, key, data, overrides in ((4, 42, b"hello", {}), (3, 0, b"hello", {}),
                                             (3, 42, b"too long!", {"max_value_bytes": 3}),
                                             (3, 42, b"hello", {"max_staged_pages": 0}),
                                             (3, 42, b"x" * 4064, {"max_value_bytes": 4064})):
            with self.assertRaises(ValueError):
                stage_rooted_bitmap_inline(runtime, ws, table, key, data, **(inline_limits | overrides))
            self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 3, 42, b"hello",
                                                    **inline_limits, reclaim_overflow=True), 1)
        self.assertEqual(stage_rooted_bitmap_inline(runtime, ws, 3, 42, b"world!",
                                                    **inline_limits, reclaim_overflow=True), 0)
        leaf, envelope, output = self.buffer(), self.buffer(38), self.buffer(6)
        self.assertEqual(self.call(18, 4, ws, 10, leaf), (0, 1))
        self.assertEqual(self.call(13, 4, leaf, 42, envelope, 0), (0, 38))
        self.assertEqual(self.call(23, 6, envelope, 0, output, 0, 6), (0, 6))
        self.assertEqual(self.contents(output, 6), b"world!")
        journal = self.open_journal("bootstrap-inline-temp")
        inline_args = commit_args | {"temporary_name": "bootstrap-inline-temp",
                                     "journal_name": "bootstrap-inline-journal",
                                     "max_staged_pages": 1, "max_owned_pages": 8}
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7003, **inline_args), 1)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 2)
        self.assertEqual(self.call(18, 4, ws, 10, leaf), (0, 0))
        self.assertEqual(self.call(13, 4, leaf, 42, envelope, 0), (0, 38))
        self.assertEqual(self.call(23, 6, envelope, 0, output, 0, 6), (0, 6))
        self.assertEqual(self.contents(output, 6), b"world!")
        delete_limits = {key: item for key, item in inline_limits.items() if key != "max_value_bytes"}
        saved = self.contents(ws, delete_limits["max_write_set_bytes"])
        for table, key, overrides in ((4, 42, {}), (3, 0, {}),
                                      (3, 42, {"max_write_set_bytes": len(saved) - 1}),
                                      (3, 42, {"max_owned_pages": 5})):
            with self.assertRaises(ValueError):
                delete_rooted_bitmap_value(runtime, ws, table, key, **(delete_limits | overrides))
            self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(delete_rooted_bitmap_value(runtime, ws, 3, 99,
                                                    **(delete_limits | {"max_staged_pages": 0})), 0)
        self.assertEqual(self.contents(ws, len(saved)), saved)
        with self.assertRaises(ValueError):
            delete_rooted_bitmap_value(runtime, ws, 3, 42, **(delete_limits | {"max_staged_pages": 0}))
        self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(delete_rooted_bitmap_value(runtime, ws, 3, 42, **delete_limits), 1)
        self.assertEqual(self.call(18, 4, ws, 10, leaf), (0, 1))
        self.assertEqual(self.call(13, 2, leaf, 42), (0, -1))
        journal = self.open_journal("bootstrap-delete-temp")
        delete_args = commit_args | {"temporary_name": "bootstrap-delete-temp",
                                     "journal_name": "bootstrap-delete-journal",
                                     "max_staged_pages": 1, "max_owned_pages": 8}
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7004, **delete_args), 1)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 2)
        self.assertEqual(self.call(18, 4, ws, 10, leaf), (0, 0))
        self.assertEqual(self.call(13, 2, leaf, 42), (0, -1))
        release_limits = validation_limits | {"max_owned_pages": 8, "max_write_set_bytes": self.call(6, 11, ws)[1],
                                              "max_staged_pages": 2}
        saved = self.contents(ws, release_limits["max_write_set_bytes"])
        for table, overrides in ((4, {}), (3, {"max_staged_pages": 1}),
                                 (3, {"max_owned_pages": 5}), (3, {"max_directory_pages": 1})):
            with self.assertRaises(ValueError):
                release_rooted_bitmap_tree(runtime, ws, table, **(release_limits | overrides))
            self.assertEqual(self.contents(ws, len(saved)), saved)
        self.assertEqual(release_rooted_bitmap_tree(runtime, ws, 3, **release_limits), 2)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **validation_limits), expected)
        journal = self.open_journal("bootstrap-release-tree-temp")
        release_args = commit_args | {"temporary_name": "bootstrap-release-tree-temp",
                                      "journal_name": "bootstrap-release-tree-journal",
                                      "max_staged_pages": 2}
        self.assertEqual(commit_rooted_bitmap_directory(runtime, ws, journal, 7005, **release_args), 2)
        self.assertEqual(self.call(18, 2, ws), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
        _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
        _, ws = self.call(18, 1, cache, 1)
        self.assertEqual(validate_rooted_bitmap_directory(runtime, ws, **validation_limits), expected)
        bitmap = self.buffer()
        self.assertEqual(self.call(18, 4, ws, 3, bitmap), (0, 0))
        for page_id in (9, 10):
            self.assertEqual(self.call(25, 5, bitmap, page_id), (0, 1))

    def commit(self, args, journal, path, count, commit_buffers=None,
               temporary="transaction-temp", published="transaction-journal"):
        function = self.loaded[68].gubid_lib_68_fn_2
        function.argtypes = [ctypes.c_int64] * 19 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        scratch, indexes, images = commit_buffers or (
            self.buffer(), self.buffer(count * 8), self.buffer(count * PAGE_SIZE))
        result = ctypes.c_int64(-1)
        error = function(*args, journal, 6801, scratch, indexes, images,
                         value(str(self.root).encode()), value(path.name.encode()),
                         value(temporary.encode()), value(published.encode()), ctypes.byref(result))
        return error, result.value

    def test_commit_validates_first_and_reopens(self):
        records, before, file_id, cache, trees = self.fixture()
        path = max(self.root.glob("verifier-db-*"), key=lambda item: int(item.name.rsplit("-", 1)[1]))
        args = self.arguments(records, trees)
        journal = self.open_journal("transaction-temp")
        bad = self.arguments(records, trees, [3])
        saved = self.contents(trees[0], self.call(6, 11, trees[0])[1])
        self.assertEqual(self.commit(bad, journal, path, 6)[0], 17)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.contents(trees[0], len(saved)), saved)
        self.assertEqual(self.read_locked(journal), b"")
        self.assertFalse((self.root / "transaction-journal").exists())
        buffers = [self.buffer(), self.buffer(48), self.buffer(6 * PAGE_SIZE)]
        byte_handles = [args[i] for i in (0, 1, 2, 3, 4, 5, 6, 7, 9)] + [cache] + buffers
        byte_snapshots = {handle: self.contents(handle, self.call(6, 11, handle)[1])
                          for handle in byte_handles}
        vector_snapshots = {i: self.values(args[i]) for i in (8, 10, 11, 12, 13)}
        for index in range(3):
            for other in [args[i] for i in (0, 1, 2, 3, 4, 5, 6, 7, 9)] + [cache] + buffers[:index]:
                bad_buffers = buffers.copy()
                bad_buffers[index] = other
                self.assertNotEqual(self.commit(args, journal, path, 6, bad_buffers)[0], 0)
                self.assertEqual(self.contents(trees[0], len(saved)), saved)
                self.assertEqual(self.read_locked(journal), b"")
        for handle, snapshot in byte_snapshots.items():
            self.assertEqual(self.contents(handle, len(snapshot)), snapshot)
        for i, snapshot in vector_snapshots.items():
            self.assertEqual(self.values(args[i]), snapshot)
        self.assertEqual(self.read_locked(file_id), before)
        error, result = self.commit(args, journal, path, 6)
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, trees[0]), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.assertEqual(result, 6)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, file_id)[0], 0)
            reopened = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 8, reopened.value, 2), (0, 0))
            _, cache = self.call(11, 1, reopened.value, 1, 123, self.buffer())
            _, ws = self.call(18, 1, cache, 1)
            trees[0] = ws
            again = self.arguments(records, trees)
            self.assertEqual(self.call(68, 1, *again), (0, 6))
            self.assertNotEqual(self.read_locked(reopened.value), before)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux linker required")
    def test_static_link(self):
        seen, archives = set(), []

        def collect(path):
            path = path.resolve()
            if path in seen:
                return
            seen.add(path)
            doc = json.loads(path.read_text())
            archives.append(str((path.parent / doc["archive"]).resolve()))
            for dependency in doc.get("dependencies", []):
                collect(path.parent / dependency)

        collect(self.coordinator_manifests["static"])
        source, executable = self.root / "transaction-link.c", self.root / "transaction-link"
        source.write_text(
            "#include <stdint.h>\n"
            "extern int64_t gubid_lib_68_fn_1("
            "int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, "
            "int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t *);\n"
            "extern int64_t gubid_lib_79_fn_1(" + ", ".join(["int64_t"] * 30 + ["int64_t *"]) + ");\n"
            "extern int64_t gubid_lib_79_fn_2(" + ", ".join(["int64_t"] * 18 + ["int64_t *"]) + ");\n"
            "extern int64_t gubid_lib_79_fn_3(" + ", ".join(["int64_t"] * 21 + ["int64_t *"]) + ");\n"
            "extern int64_t gubid_lib_79_fn_4(" + ", ".join(["int64_t"] * 22 + ["int64_t *"]) + ");\n"
            "extern int64_t gubid_lib_79_fn_5(" + ", ".join(["int64_t"] * 8 + ["int64_t *"]) + ");\n"
            "extern int64_t gubid_lib_79_fn_6(" + ", ".join(["int64_t"] * 23 + ["int64_t *"]) + ");\n"
            "extern int64_t gubid_lib_79_fn_7(" + ", ".join(["int64_t"] * 23 + ["int64_t *"]) + ");\n"
            "extern int64_t gubid_lib_79_fn_8(" + ", ".join(["int64_t"] * 26 + ["int64_t *"]) + ");\n"
            "extern int64_t gubid_lib_79_fn_9(" + ", ".join(["int64_t"] * 21 + ["int64_t *"]) + ");\n"
            "int main(void) { int64_t result = -1; "
            "return gubid_lib_68_fn_1(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, "
            "&result) == 0 || gubid_lib_79_fn_1(" + ", ".join(["0"] * 30 + ["&result"]) + ") == 0 || "
            "gubid_lib_79_fn_2(" + ", ".join(["0"] * 18 + ["&result"]) + ") == 0 || "
            "gubid_lib_79_fn_3(" + ", ".join(["0"] * 21 + ["&result"]) + ") == 0 || "
            "gubid_lib_79_fn_4(" + ", ".join(["0"] * 22 + ["&result"]) + ") == 0 || "
            "gubid_lib_79_fn_5(" + ", ".join(["0"] * 8 + ["&result"]) + ") == 0 || "
            "gubid_lib_79_fn_6(" + ", ".join(["0"] * 23 + ["&result"]) + ") == 0 || "
            "gubid_lib_79_fn_7(" + ", ".join(["0"] * 23 + ["&result"]) + ") == 0 || "
            "gubid_lib_79_fn_8(" + ", ".join(["0"] * 26 + ["&result"]) + ") == 0 || "
            "gubid_lib_79_fn_9(" + ", ".join(["0"] * 21 + ["&result"]) + ") == 0; }\n")
        subprocess.run([base.CC, str(source), "-Wl,--start-group", *archives,
                        "-Wl,--end-group", "-o", str(executable)], check=True)
        subprocess.run([str(executable)], check=True)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_windows_cross_build(self):
        for linkage in ("static", "shared"):
            manifests = {}
            for name, dependencies in (
                ("page", ()), ("journal", ("page",)), ("cache", ("page",)),
                ("records", ("page",)), ("map", ("records",)), ("routing", ("page",)),
                ("write-set", ("cache", "journal")), ("vector", ()), ("bitmap", ("page",)),
                ("descriptor", ("page", "bitmap")), ("sequence", ("vector", "page", "bitmap", "descriptor")),
                ("verifier", ("cache", "write-set", "vector", "page", "bitmap", "descriptor", "sequence")),
                ("ownership", ("cache", "write-set", "vector", "page", "bitmap", "descriptor", "sequence", "verifier")),
                ("overflow", ("page",)), ("overflow-reader", ("cache", "write-set", "overflow")),
                ("envelope", ("page", "overflow-reader")),
                ("tree-inventory", ("page", "cache", "map", "routing", "write-set", "vector", "envelope")),
                ("staging", ("page", "cache", "write-set", "bitmap")),
                ("multi", ("page", "cache", "write-set", "vector", "bitmap", "descriptor", "sequence",
                           "verifier", "staging")),
                ("utf8", ()), ("graph-records", ("page", "utf8")),
                ("constant-records", ("page", "utf8")), ("metadata-records", ("page",)),
                ("binding-records", ("page",)), ("bitmap-root-directory", ("page",)),
                ("transaction", ("tree-inventory", "ownership", "vector", "write-set", "cache", "multi",
                                 "graph-records", "constant-records", "metadata-records", "binding-records",
                                 "bitmap-root-directory")),
                ("graph-phase-inputs", ("page",)),
                ("graph-phase-coordinator", ("transaction", "graph-phase-inputs", "page", "write-set", "multi")),
            ):
                _, _, artifact, manifests[name] = build_library(
                    self.root / f"{name}.sqlite", f"transaction-{name}-windows-{linkage}",
                    cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                    linkage=linkage, libraries=[manifests[item] for item in dependencies])
            self.assertTrue(artifact.exists())
