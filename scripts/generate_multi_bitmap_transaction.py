"""Generate fixed-size staged tree and multi-bitmap validation and commit.

1: verify(set, roots, root, leaf, overflow, markers, sequence, descriptor,
          bitmap_ids, bitmap_page, tree_ids, other_ids, inventory, owners)
2: commit(the same 14 arguments, journal, transaction_id, commit_page,
          indexes, images, directory, database_name, temporary_name, published_name)
3: stage_inline(set, root_id, key, value, root, leaf, work, envelope) -> inserted or -1 on leaf bounds
4: stage_delete(set, root_id, key, root, leaf) -> deleted
5: stage_overflow_pages(set, sequence, descriptor, ids, verify, value, page_ids,
                        overflow, bitmap, target, indexes, images) -> page count
6: retire_overflow(set, sequence, descriptor, ids, verify, first, max_pages,
                   overflow, bitmap, target, indexes, images, markers) -> page count
7: stage_node(set, root_id, key, node, root, leaf, work, envelope) -> inserted or -1 on leaf bounds
8: stage_edge(set, root_id, key, edge, root, leaf, work, envelope, table) -> inserted or -1 on leaf bounds
9: stage_node_overflow(set, sequence, descriptor, ids, verify, node, page_ids,
                       overflow, bitmap, target, indexes, images) -> page count
10: stage_record(set, root_id, key, record, root, leaf, work, envelope, table)
    -> inserted or -1 on leaf bounds
11: stage_constant_overflow(set, sequence, descriptor, ids, verify, record, page_ids,
                            overflow, bitmap, target, indexes, images, table) -> page count
12: validate_catalog_record(table_count, table, key, record) -> 0
13: stage_edge_fields(set, positive_root, negative_root, special_root, edge_id,
                      source, target, kind, position, record, root, leaf, work, envelope)
    -> inserted or -1 on leaf bounds
14: stage_node_fields(set, root_id, node_id, kind, active, intention, offset, length,
                      record, root, leaf, work, envelope, table_count)
    -> inserted or -1 on leaf bounds
15: stage_node_overflow_fields(set, sequence, descriptor, ids, verify, kind, active,
                               intention, offset, length, record, page_ids, overflow,
                               bitmap, target, indexes, images, table_count) -> page count
16: delete_edge(set, positive_root, negative_root, special_root, edge_id, root, leaf) -> deleted
17: edge_records_to_rows(records, rows, record_scratch) -> count
18: scan_edge_tree(set, root_id, table, limit, mode, offset, output, root, leaf,
                   overflow, envelope32, envelope88, record) -> count
19: scan_all_edge_trees(set, positive_root, negative_root, special_root, limit, mode,
                        physical, rows, root, leaf, overflow, envelope32, envelope88, record) -> count
20: validate_edge_endpoints(set, node_root, physical, root, leaf, record) -> count
21: validate_node_key_references(set, node_root, reference_root, limit,
                                 node_root_page, node_leaf, reference_root_page, reference_leaf) -> count
22: validate_node_key_kinds(set, node_root, reference_root, limit, value_limit, kind,
                            node_root_page, node_leaf, reference_root_page, reference_leaf, overflow) -> count
23: validate_metadata_entry(set, node_root, metadata_root, node_root_page, node_leaf,
                            metadata_root_page, metadata_leaf, overflow, envelope32, envelope72, record) -> presence
24: validate_containment_cycles(physical_edges, record, workspace) -> edge count
25: validate_export_ids(set, export_root, limit, mode, ids, root, leaf, overflow,
                        envelope32, envelope56, record) -> present ID count
26: validate_catalog_tree(set, root_id, table_count, table, record_limit, value_limit,
                          root, leaf, overflow) -> record count
27: validate_catalog_tree_bounded(set, root_id, table_count, table, record_limit, value_limit,
                                  root, leaf, overflow, total_byte_limit, byte_count) -> record count
28: validate_catalog_tree_footprint(set, root_id, table_count, table, record_limit, value_limit,
                                    root, leaf, overflow, total_byte_limit, totals, footprint_limit) -> record count
29: stage_integer_fields(set, root_id, node_id, value, record, root, leaf, work, envelope) -> insertion result
30: stage_export_fields(set, root_id, node_id, present, external_id, record, root, leaf, work, envelope)
31: stage_import_fields(set, root_id, node_id, library_id, external_id, source, version,
                        record, root, leaf, work, envelope)
32: stage_metadata_fields(set, root_id, entry_present, entry, language_present, language,
                          library_present, library, record, root, leaf, work, envelope)
33: stage_constant_fields(set, root_id, node_id, source, offset, length, record,
                          root, leaf, work, envelope, table, table_count)
34: stage_constant_overflow_fields(set, sequence, descriptor, ids, verify, source, offset, length,
                                   record, pages, overflow, bitmap, target, indexes, images, table, table_count)
35: stage_overflow_reference(set, root_id, key, length, first_page, root, leaf, work, envelope)
36: stage_constant_overflow_linked(set, sequence, descriptor, ids, verify, source, offset, length,
                                    record, pages, overflow, bitmap, target, indexes, images, table, table_count,
                                    root_id, key, root, leaf, work, envelope)
37: stage_node_overflow_linked(set, sequence, descriptor, ids, verify, kind, active, source, offset, length,
                               record, pages, overflow, bitmap, target, indexes, images, table_count,
                               root_id, node_id, root, leaf, work, envelope)
38: choose_split_pivot(set, root_id, key, new_envelope_size, root, leaf) -> pivot or zero
39: adjacent_leaf_merged_size(set, root_id, left_index, root, leaf) -> compacted byte count
40: route_index(root, key) -> zero-based route index
41: split_rooted_leaf(set, root_id, pivot, new_leaf, sequence, descriptor, ids, verify,
                      root, leaf, left, right, bitmap, target, indexes, images)
42: merge_rooted_leaves(set, root_id, left_index, sequence, descriptor, ids, verify,
                        root, left, right, merged, bitmap, target, indexes, images)
43: find_mergeable_pair(set, root_id, start_index, pair_limit, root, leaf, result) -> found
44: compact_rooted_leaves(set, root_id, start_index, pair_limit, merge_limit, staged_limit,
                          sequence, descriptor, ids, verify, root, left, right, merged,
                          bitmap, target, indexes, images, selection, released, result) -> merge count
45: validate_catalog_trees(set, directory, table_count, record_limit, value_limit, byte_limit,
                           footprint_limit, root, leaf, overflow, tree_totals, totals) -> record count
46: create_integer_node(set, node_root, constant_root, node_id, active, intention, offset, length,
                        value, table_count, node_record, integer_record, root, leaf, work,
                        node_envelope, integer_envelope) -> 1
47: create_constant_node(set, node_root, constant_root, node_id, active, intention, intention_offset,
                         intention_length, value, value_offset, value_length, table, table_count,
                         node_record, constant_record, root, leaf, work, node_envelope, constant_envelope) -> 1
48: create_edges(set, positive_root, negative_root, special_root, records, edge_limit, staged_limit,
                 record, root, leaf, work, envelope) -> edge count
49: create_node_records(set, directory, table_count, records, record_limit, value_limit, staged_limit,
                       root, leaf, work) -> record count
50: create_graph_records(set, directory, table_count, nodes, edges, node_limit, edge_limit,
                         value_limit, staged_limit, root, leaf, work, record, envelope) -> total count
51: validate_node_keyed_trees(set, directory, table_count, record_limit, value_limit,
                              node_root, node_leaf, reference_root, reference_leaf, overflow) -> 1
52: validate_graph_edges(set, directory, limit, physical, rows, root, leaf, overflow,
                         envelope32, envelope88, record, cycle_workspace) -> edge count
53: validate_metadata_exports(set, directory, limit, node_root, node_leaf, root, leaf, overflow,
                              envelope32, envelope72, metadata, envelope56, export) -> present ID count
54: validate_graph_edges_bounded(set, directory, limit, root, leaf, overflow,
                                 envelope32, envelope88, record) -> edge count
55: validate_draft_catalog(set, directory, table_count, record_limit, value_limit, byte_limit,
                           footprint_limit, node_root, node_leaf, root, leaf, overflow, tree_totals,
                           totals, envelope32, envelope72, metadata, envelope56, export, envelope88) -> count
56: validate_draft_scoped(set, directory, table_count, record_limit, value_limit, byte_limit,
                          footprint_limit, totals) -> count
57: validate_catalog_table_mapping(directory, table_count) -> table count
58: create_logical_edges(set, directory, fields, edge_limit, staged_limit,
                         record, root, leaf, work, envelope) -> edge count
59: create_graph_logical_edges(set, directory, table_count, nodes, edges, node_limit, edge_limit,
                               value_limit, staged_limit, root, leaf, work, record, envelope) -> total count
60: create_logical_nodes(set, directory, table_count, fields, node_limit, value_limit, staged_limit,
                         root, leaf, work) -> node count
61: create_logical_integers(set, directory, table_count, fields, node_limit, value_limit, staged_limit,
                            root, leaf, work) -> node count
62: create_logical_constants(set, directory, table_count, fields, node_limit, value_limit, staged_limit,
                             root, leaf, work) -> node count
63: create_logical_graph(set, directory, table_count, nodes, edges, node_limit, edge_limit,
                         value_limit, staged_limit, root, leaf, work, record, envelope) -> total record count
64: create_validated_draft(set, directory, table_count, nodes, edges, node_limit, edge_limit,
                            value_limit, staged_limit, record_limit, byte_limit, footprint_limit, totals)
    -> inserted record count
65: edit_inline_records(set, directory, table_count, edits, edit_limit, value_limit, staged_limit,
                        results, root, leaf, work) -> edit count
66: edit_inline_draft(set, directory, table_count, edits, edit_limit, value_limit, staged_limit,
                      results, record_limit, byte_limit, footprint_limit, totals) -> edit count
67: remove_graph_draft(set, directory, table_count, removals, operation_limit, value_limit, staged_limit,
                       record_limit, byte_limit, footprint_limit, totals, summary) -> operation count
68: update_edges_draft(set, directory, table_count, fields, edge_limit, value_limit, staged_limit,
                       record_limit, byte_limit, footprint_limit, totals) -> edge count
69: check_edge_update_positions(set, directory, fields, record_limit) -> edge update count
70: update_partial_edges_draft(set, directory, table_count, updates, edge_limit, value_limit, staged_limit,
                               record_limit, byte_limit, footprint_limit, totals) -> edge count
71: update_node_fields_draft(set, directory, table_count, updates, operation_limit, value_limit, staged_limit,
                             record_limit, byte_limit, footprint_limit, totals, update_byte_limit) -> update count
72: update_metadata_draft(set, directory, table_count, updates, operation_limit, value_limit, staged_limit,
                          record_limit, byte_limit, footprint_limit, totals) -> update count
73: update_constants_draft(set, directory, table_count, updates, operation_limit, value_limit, staged_limit,
                           record_limit, byte_limit, footprint_limit, totals, update_byte_limit) -> update count
74: resolve_string_constant_table(set, directory, table_count, node_id, value_limit) -> table ID
75: decode_constant_hex(source, output) -> byte count
76: plan_constant_updates_draft(set, directory, table_count, updates, operation_limit, value_limit, staged_limit,
                                record_limit, byte_limit, footprint_limit, totals, update_byte_limit) -> update count
77: stage_property_groups_draft(set, directory, table_count, nodes, constants, metadata, operation_limit,
                                value_limit, staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                intention_byte_limit, constant_byte_limit) -> update count
78: plan_property_batch_draft(set, directory, table_count, updates, operation_limit, value_limit, staged_limit,
                              record_limit, byte_limit, footprint_limit, totals, intention_byte_limit,
                              constant_byte_limit) -> update count
79: stage_graph_updates_draft(set, directory, table_count, properties, edges, operation_limit, value_limit,
                               staged_limit, record_limit, byte_limit, footprint_limit, totals,
                               intention_byte_limit, constant_byte_limit) -> update count
80: plan_graph_updates_draft(set, directory, table_count, updates, operation_limit, value_limit, staged_limit,
                             record_limit, byte_limit, footprint_limit, totals, intention_byte_limit,
                             constant_byte_limit) -> update count
81: stage_updates_and_removals_draft(set, directory, table_count, updates, removals, operation_limit,
                                     value_limit, staged_limit, record_limit, byte_limit, footprint_limit,
                                     totals, summary, intention_byte_limit, constant_byte_limit) -> operation count
82: stage_create_edit_remove_draft(set, directory, table_count, nodes, edges, updates, removals,
                                    operation_limit, value_limit, staged_limit, record_limit, byte_limit,
                                    footprint_limit, totals, summary, intention_byte_limit,
                                    constant_byte_limit) -> operation count
83: plan_create_edit_remove_draft(set, directory, table_count, creations, updates, removals, operation_limit,
                                   value_limit, staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                   summary, intention_byte_limit, constant_byte_limit) -> operation count
84: compact_routed_leaf(set, directory, table, key, staged_limit) -> leaf page ID
85: compact_and_plan_graph_draft(set, directory, table_count, compactions, creations, updates, removals,
                                  compaction_limit, operation_limit, value_limit, staged_limit, record_limit,
                                  byte_limit, footprint_limit, totals, summary, intention_byte_limit,
                                  constant_byte_limit) -> operation count
86: stage_inline_compacting(set, root_id, key, value, root, leaf, work, envelope, table, staged_limit) -> result
87: compact_creation_leaves_and_plan(set, directory, table_count, creations, updates, removals,
                                     operation_limit, value_limit, staged_limit, record_limit, byte_limit,
                                     footprint_limit, totals, summary, intention_byte_limit, constant_byte_limit,
                                     compaction_limit) -> operation count
88: compact_update_leaves_and_plan(set, directory, table_count, updates, operation_limit, value_limit,
                                   staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                   intention_byte_limit, constant_byte_limit, compaction_limit) -> update count
89: compact_updates_and_remove(set, directory, table_count, updates, removals, operation_limit, value_limit,
                               staged_limit, record_limit, byte_limit, footprint_limit, totals, summary,
                               intention_byte_limit, constant_byte_limit, compaction_limit) -> operation count
90: compact_creation_and_update_phases(set, directory, table_count, creations, updates, removals,
                                       operation_limit, value_limit, staged_limit, record_limit, byte_limit,
                                       footprint_limit, totals, summary, intention_byte_limit, constant_byte_limit,
                                       creation_compaction_limit, update_compaction_limit) -> operation count
91: compact_selected_and_update_phases(set, directory, table_count, compactions, creations, updates, removals,
                                       compaction_limit, operation_limit, value_limit, staged_limit, record_limit,
                                       byte_limit, footprint_limit, totals, summary, intention_byte_limit,
                                       constant_byte_limit, update_compaction_limit) -> operation count
92: stage_inline_replacing_compact(set, root_id, key, value, root, leaf, work, envelope, table, staged_limit) -> result
93: update_nodes_replacing_compact(set, directory, table_count, updates, operation_limit, value_limit,
                                   staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                   intention_byte_limit) -> update count
94: update_physical_constants_replacing_compact(set, directory, table_count, updates, operation_limit, value_limit,
                                                 staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                                 constant_byte_limit) -> update count
95: update_constants_replacing_compact(set, directory, table_count, updates, operation_limit, value_limit,
                                      staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                      constant_byte_limit) -> update count
96: property_groups_replacing_compact(set, directory, table_count, nodes, constants, metadata, operation_limit,
                                     value_limit, staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                     intention_byte_limit, constant_byte_limit) -> update count
97: property_batch_replacing_compact(set, directory, table_count, updates, operation_limit, value_limit,
                                    staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                    intention_byte_limit, constant_byte_limit) -> update count
98: graph_groups_replacing_compact(set, directory, table_count, properties, edges, operation_limit, value_limit,
                                   staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                   intention_byte_limit, constant_byte_limit) -> update count
99: graph_updates_replacing_compact(set, directory, table_count, updates, operation_limit, value_limit,
                                    staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                    intention_byte_limit, constant_byte_limit) -> update count
100: compact_targets_and_replace(set, directory, table_count, updates, operation_limit, value_limit,
                                 staged_limit, record_limit, byte_limit, footprint_limit, totals,
                                 intention_byte_limit, constant_byte_limit, compaction_limit) -> update count
101: update_remove_replacing_compact(set, directory, table_count, updates, removals, operation_limit, value_limit,
                                     staged_limit, record_limit, byte_limit, footprint_limit, totals, removed,
                                     intention_byte_limit, constant_byte_limit) -> operation count
102: compact_update_remove_replacing(set, directory, table_count, updates, removals, operation_limit, value_limit,
                                     staged_limit, record_limit, byte_limit, footprint_limit, totals, removed,
                                     intention_byte_limit, constant_byte_limit, compaction_limit) -> operation count
103-108: creation, update and removal compositions with compacted replacement retries.
109-110: ordered node updates that may retire replaced overflow chains.
111-114: physical and logical constant updates that may retire replaced overflow chains.
115-118: grouped property updates that may retire replaced overflow chains.
119-124: graph update compositions that may retire replaced overflow chains.
125-128: graph update and removal compositions that may retire replaced overflow chains.
129-132: creation, update and removal phases that may retire replaced overflow chains.
133-140: creation and update compaction compositions with overflow retirement.
141: plan, encode and link a newly allocated overflow-backed node record.
142-145: ordered node updates with optional overflow allocation and retirement.
146: plan, encode and link a newly allocated overflow-backed text or byte constant.
147-154: physical and logical constant updates with optional overflow allocation and retirement.
155-162: grouped property updates with optional overflow allocation and retirement.
163-174: mixed graph updates with optional overflow allocation and retirement.
175-182: overflow-allocating updates followed by an independently validated removal phase.
183-190: creation, overflow-allocating updates and removal in independently validated phases.
191-206: target compactions with overflow-allocating three-phase updates.
207-209: physical and graph removals with optional overflow-chain retirement.
210-225: update/removal phases with optional retirement of removed overflow chains.
226-241: creation, update and overflow-aware removal phases.
242-245: target compactions with runtime-selected overflow-aware three-phase updates.
246-250: direct overflow-backed node and graph creation with draft validation.
251: compact bounded creation targets.
252: overflow-backed creation, updates and removals with runtime-selected modes.
253: compact creation targets and stage overflow-aware graph phases.

Tree_ids has exactly the count from library 67:1; other_ids is the caller's
complete list of other reserved ordinary pages. Inventory has tree_ids plus
other_ids entries, owners has inventory plus bitmap_ids entries, and
bitmap_ids has one entry per descriptor. All numeric vectors are distinct.
All byte handles, including the hidden cache and, for commit, every commit
buffer, are pairwise distinct; numeric handles use a separate registry.

Keep all handles live and prevent concurrent changes to the exclusively locked
file, its correctly refreshed bound cache, the active write set, roots,
sequence, other_ids and workspaces throughout the call and through journal
completion. The caller establishes the roots are complete, reserves every
other ordinary page and validates graph/reference semantics independently.
Validation may mutate scratch buffers, tree_ids, inventory, bitmap_ids, owners
and cache even on failure; roots, sequence, other_ids, write set and file are
unchanged. Discard scratch outputs after failure. The commit begins only after
full validation and inherits library 18:7's POSIX trusted-directory, exact
journal recovery and uncertain-failure requirements; after a commit attempt
the write set, cache and file may change even on error. Windows publication
fails closed. Operations 3 and 4 stage an inline value or delete a record in a
caller-owned tree. Operation 5 stages a supplied overflow chain and operation 6
retires a caller-supplied old chain. Operations 7 and 8 validate and stage
inline node and edge records. Operation 9 validates a node before staging its
overflow pages. Operation 10 validates and stages other inline catalog records;
operation 11 validates overflow text or byte constants. Operation 12 validates
the catalog record and physical key without staging. Operations 13 and 14 encode
and stage signed edge and inline node fields. Operation 15 stages overflow
pages encoded from node fields. Operation 16 deletes a signed edge by ID.
Operation 17 validates packed physical edge records and extracts index fields.
Operation 18 scans a caller-supplied edge tree.
Operation 19 scans all three supplied edge trees and extracts primary rows.
Operation 20 checks physical edges' endpoint IDs against a caller-validated node tree.
Operation 21 checks node-keyed reference trees against a caller-validated node tree.
Operation 22 additionally validates the referenced node kind.
Operation 23 validates the singleton metadata record's optional node reference.
Operation 24 detects containment cycles in a caller-supplied complete physical edge list.
Operation 25 checks nullable export IDs for uniqueness in a caller-validated tree.
Operation 26 validates canonical catalog records in a caller-validated rooted tree.
Operation 27 additionally bounds and reports their cumulative byte length.
Operation 28 also bounds and reports their logical leaf footprint.
Operation 29 encodes and stages an inline integer constant from its signed value.
Operations 30 and 31 encode and stage inline export and import bindings.
Operation 32 encodes and stages singleton metadata fields.
Operation 33 encodes and stages inline text or byte constant fields.
Operation 34 encodes those fields and stages their overflow pages.
Operation 35 stages a caller-validated overflow reference in a tree.
Operation 36 composes constant overflow-page staging and reference linking.
Operation 37 composes node overflow-page staging and reference linking.
Operation 38 chooses a size-balanced pivot for a caller-validated rooted leaf.
Operation 39 measures the compacted size of two adjacent rooted leaves.
Operation 40 locates a positive key's route index in a routing page.
Operation 41 splits a rooted leaf and stages the supplied new leaf.
Operation 42 merges adjacent rooted leaves and releases the right page.
Operation 43 finds a mergeable adjacent pair within a bounded scan.
Operation 44 composes bounded pair selection and private-set leaf merges.
Operation 45 validates all catalog trees under shared record and byte limits.
Operation 46 stages a new inline integer node and its constant on a private set.
Operation 47 stages a new inline text or byte node and its constant on a private set.
Operation 48 stages bounded packed signed-edge records on a private set.
Operation 49 stages bounded packed inline node and constant records on a private set.
Operation 50 composes bounded node and edge record staging on a private set.
Operation 51 validates node-keyed reference trees and constant node kinds.
Operation 52 collects staged edges and validates their endpoints and containment cycles.
Operation 53 validates metadata and public-export ID uniqueness.
Operation 54 counts and validates graph edges with scoped temporary buffers.
Operation 55 composes canonical-record and draft graph checks for a rooted catalog.
Operation 56 supplies scoped workspaces to the composed draft catalog checks.
Operation 57 checks the exact nine- or ten-table catalog directory mapping.
Operation 58 encodes and stages bounded packed logical edge fields.
Operation 59 composes packed node records and logical edge staging.
Operation 60 encodes and stages bounded packed non-constant logical nodes.
Operation 61 encodes and stages bounded packed logical integer nodes.
Operation 62 encodes and stages bounded packed logical text or byte nodes.
Operation 63 composes ordered logical node and edge creation.
Operation 64 composes logical creation with initial and final draft validation.
Operation 65 stages bounded ordered physical inline puts and deletes on a
private set. It rejects edits to overflow-backed values and does not split.
Operation 66 composes those edits with initial and final draft validation.
Operation 67 plans bounded logical node, signed-edge and binding removals in
GUBID and stages them with operation 66.
Operation 68 encodes full logical edge updates and stages them with draft checks.
Operation 69 checks edge update existence and sequential source-position conflicts.
Operation 70 resolves ordered partial edge updates and composes operation 68.
Operation 71 stages ordered node intention and activation updates with draft checks.
Operation 72 stages ordered entry and library ID updates with draft checks.
Operation 73 stages ordered integer, text and byte constant fields with draft checks.
Operation 74 resolves a text or byte constant node's table.
Operation 75 decodes bounded hexadecimal byte constant input.
Operation 76 resolves and stages ordered logical constant updates.
Operation 77 stages independent node, constant and metadata update groups.
Operation 78 groups and stages an ordered logical property batch.
Operation 79 composes property batches with ordered partial edge updates.
Operation 80 groups one mixed property and partial edge update stream.
Operation 81 stages updates before a separate removal phase.
Operation 82 composes creation, updates and removals as separately validated phases.
Operation 83 groups a single ordered creation stream before those phases.
Operation 84 compacts a routed leaf in a private write set.
Operation 85 compacts caller-selected leaves before the graph draft phases.
Operation 86 retries an inline insertion after compacting its routed leaf.
Operation 87 derives creation leaf compactions before the graph draft phases.
Operation 88 derives update leaf compactions before a graph update draft.
Operation 89 compacts update targets before updates and removals.
Operation 90 composes creation and update target compaction across phases.
Operation 91 combines explicit precompaction with automatic update targets.
Operation 92 can replace an existing inline record using a compacted private leaf.
Operation 93 retries ordered node updates using compacted replacement.
Operations 94-95 retry ordered physical and logical constant updates.
Operations 96-97 compose compacted retries with grouped property updates.
Operations 98-100 compose these retries with graph updates and target compaction.
Operations 101-102 compose them with a subsequent removal phase.
Operations 103-108 include them in creation, update and removal phases.
Operations 109-110 optionally retire replaced overflow-backed node records.
Operations 111-114 optionally retire replaced overflow-backed constants.
Operations 115-118 compose overflow retirement with property groups.
Operations 119-124 compose overflow retirement with graph updates and target compaction.
Operations 246-248 create logical nodes, including constants, with overflow allocation.
Operations 249-250 compose overflow-allocating graph creation and draft validation.
Operation 251 compacts bounded creation targets before separate graph creation.
None validates ownership. Use a private
write set and discard it after failure. No resize, persistent bitmap directory, integrated catalog,
graph semantics or platform durability guarantee is provided.
"""

from gubid.spec import BUILTINS, NodeKind as K, RESERVED_NODE_ID_MAX
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation in (10, 17):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",), "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6, "external_id": operation,
                          "source": 1, "bundle_version": 7})
        g.native[6, operation] = function, definitions
    imports = {}
    for library, operation, count in ((7, 1, 1), (7, 2, 1), (7, 3, 2), (7, 4, 3), (7, 10, 1),
                                      (7, 26, 1), (9, 14, 2), (9, 15, 3),
                                      (11, 6, 1), (13, 2, 2), (13, 3, 2), (13, 4, 4), (13, 5, 6),
                                      (13, 6, 2), (13, 7, 2), (14, 2, 1), (14, 3, 2), (14, 5, 2),
                                      (18, 4, 3), (18, 5, 3), (18, 6, 2), (18, 9, 1),
                                      (21, 5, 5), (23, 1, 4), (23, 3, 1), (23, 4, 1),
                                      (23, 5, 1), (23, 6, 5),
                                      (27, 3, 1), (27, 6, 6), (27, 7, 1), (27, 8, 1), (27, 9, 1),
                                      (27, 10, 1), (27, 11, 1),
                                      (27, 13, 1), (27, 14, 6),
                                      (20, 1, 5), (20, 3, 1), (64, 1, 11), (64, 3, 10),
                                      (32, 1, 2), (32, 2, 1), (32, 4, 1), (32, 8, 1),
                                      (36, 2, 1), (36, 3, 1), (36, 6, 1),
                                      (39, 2, 1), (39, 3, 1), (39, 4, 1), (39, 6, 1),
                                      (66, 2, 7), (67, 1, 6), (67, 2, 7),
                                      (39, 1, 3), (39, 5, 5), (36, 1, 7), (32, 3, 4), (32, 7, 4),
                                      (23, 2, 3), (14, 4, 2), (13, 11, 4), (14, 6, 4),
                                      (13, 12, 3), (14, 7, 2), (18, 3, 1)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions
    copy = g.node(K.EXTERNAL_FUNCTION, "Copy bytes between live byte buffers.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(copy, prototype, 1, 0)
    g.imports.append({"local_node_id": copy, "library_id": 6, "external_id": 15,
                      "source": 1, "bundle_version": 7})
    g.native[6, 15] = copy, definitions
    function = g.node(K.EXTERNAL_FUNCTION, "Commit a validated fixed-size write set.")
    prototype, definitions = g.prototype(("int64",) * 6 + ("text",) * 4, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 18, "external_id": 7,
                      "source": 0, "bundle_version": None})
    imports[18, 7] = function, definitions

    def c(value): return g.constant(value)
    def a(args, index): return g.argument_value(args[index])
    def v(variable): return g.local_value(variable)
    def op(name, left, right): return g.binary(name, left, right)
    def eq(left, right): return op("equal", left, right)
    def le(left, right): return eq(op("less", right, left), c(0))

    def call(library, operation, *values):
        function, definitions = imports[library, operation]
        return g.call(function, definitions, values)

    class Steps:
        def __init__(self, block):
            self.block, self.position = block, 0

        def edge(self, expression):
            g.edge(self.block, expression, 1, self.position)
            self.position += 1

        def declare(self, expression, intention):
            result = g.declare(self.block, self.position, expression, intention)
            self.position += 1
            return result

        def require(self, condition, state, exception="bounds_exception"):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, yes, no))

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

    def check_aliases(s, args, commit):
        state = s.declare(c(0), "Reject aliases before any workspace mutation.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set cache.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in
                   ((1, 2, 3, 4, 5, 6, 7, 9, 16, 17, 18) if commit
                    else (1, 2, 3, 4, 5, 6, 7, 9))))
        for i, first in enumerate(handles):
            for second in handles[i + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        vectors = (8, 10, 11, 12, 13)
        for i, first in enumerate(vectors):
            for second in vectors[i + 1:]:
                s.require(eq(eq(a(args, first), a(args, second)), c(0)), state)
        return state, cache

    def validate(s, args, state, cache):
        pages = s.declare(call(11, 6, v(cache)), "Measure the locked fixed-size file.")
        s.require(le(c(2), v(pages)), state, "binary_format_exception")
        maps = s.declare(call(7, 2, a(args, 8)), "Measure bitmap IDs.")
        tree_len = s.declare(call(7, 2, a(args, 10)), "Measure tree inventory.")
        other_len = s.declare(call(7, 2, a(args, 11)), "Measure other reservations.")
        inventory_len = s.declare(call(7, 2, a(args, 12)), "Measure combined inventory.")
        owner_len = s.declare(call(7, 2, a(args, 13)), "Measure ownership workspace.")
        tree_count = s.declare(call(67, 1, *(a(args, i) for i in range(6))),
                               "Count and validate the specified trees.")
        s.require(eq(v(tree_len), v(tree_count)), state)
        available = s.declare(op("subtract", v(pages), c(2)), "Bound sums before addition.")
        s.require(le(v(tree_count), v(available)), state, "binary_format_exception")
        remaining = s.declare(op("subtract", v(available), v(tree_count)), "Bound reservations.")
        s.require(le(v(other_len), v(remaining)), state, "binary_format_exception")
        total = s.declare(op("add", v(tree_count), v(other_len)), "Count ordinary owners.")
        s.require(eq(v(inventory_len), v(total)), state)
        s.require(le(v(maps), op("subtract", v(available), v(total))), state, "binary_format_exception")
        s.require(eq(v(owner_len), op("add", v(total), v(maps))), state)
        s.edge(call(67, 2, *(a(args, i) for i in range(6)), a(args, 10)))
        index = s.declare(c(0), "Copy tree owners into the combined inventory.")
        loop = s.loop(op("less", v(index), v(tree_count)))
        loop.edge(call(7, 4, a(args, 12), v(index), call(7, 3, a(args, 10), v(index))))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(g.assign(index, c(0)))
        loop = s.loop(op("less", v(index), v(other_len)))
        loop.edge(call(7, 4, a(args, 12), op("add", v(tree_count), v(index)),
                       call(7, 3, a(args, 11), v(index))))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(call(66, 2, *(a(args, i) for i in (0, 6, 7, 8, 9, 12, 13))))
        return v(total)

    contract = (" Requires all byte handles including cache and set pairwise distinct, and all five "
                "numeric vectors pairwise distinct within their separate registry. Caller keeps all "
                "handles live, file exclusively locked, cache correctly refreshed, and file, set, "
                "roots, sequence, other reservations and workspaces stable throughout. Caller proves "
                "roots and other reserved ordinary pages complete and validates graph references and "
                "semantics. No resize, persistent bitmap directory or integrated catalog. Scratch "
                "bytes, cache and output/work vectors may change on validation failure; roots, sequence, "
                "other reservations, file and set do not. Discard scratch outputs on failure.")

    def verify(block, args):
        s = Steps(block)
        state, cache = check_aliases(s, args, False)
        result = validate(s, args, state, cache)
        return result, s.position

    verify_arguments = (
        "Active staged write set bound to a correctly refreshed, exclusively locked cache.",
        "Byte buffer containing the complete root-page list.",
        "Distinct page buffer for reading tree roots.",
        "Distinct page buffer for reading tree leaves.",
        "Distinct page buffer for reading overflow pages.",
        "Distinct marker byte buffer for validating tree ownership.",
        "Byte buffer containing the stable bitmap-range sequence.",
        "Distinct descriptor byte buffer for inspecting bitmap ranges.",
        "Numeric output vector with one bitmap page ID slot per range.",
        "Distinct page buffer for inspecting allocation bitmaps.",
        "Numeric output vector sized to the tree inventory count.",
        "Numeric input vector containing every other reserved ordinary page ID.",
        "Numeric workspace vector sized to tree and other reserved page counts combined.",
        "Numeric workspace vector sized to inventory plus bitmap page ID counts.",
    )
    g.function(1, ("int64",) * 14, "int64",
               "Verify(set, roots, root, leaf, overflow, markers, sequence, descriptor, bitmap_ids, "
               "bitmap_page, tree_ids, other_ids, inventory, owners) returns ordinary inventory count. "
               "Tree_ids has exactly the 67:1 count, inventory tree plus other count, owners inventory "
               "plus range count, and bitmap_ids one entry per descriptor." + contract, verify,
               parameter_intentions=verify_arguments,
               result_intention="Count of validated ordinary tree and other reserved pages.",
               return_argument_intention="The validated ordinary inventory count.")

    def commit(block, args):
        s = Steps(block)
        state, cache = check_aliases(s, args, True)
        validate(s, args, state, cache)
        result = s.declare(call(18, 7, a(args, 0), *(a(args, i) for i in range(14, 23))),
                           "Journal only after the complete staged validation succeeds.")
        return v(result), s.position

    g.function(2, ("int64",) * 19 + ("text",) * 4, "int64",
               "Commit takes verify's 14 arguments, journal file, transaction ID, commit page, indexes, "
               "images, directory, database name, temporary name and published name; returns staged page "
               "count. Commit buffers are included in byte alias checks even for an empty set. "
               "After validation succeeds, inherits 18:7 trusted POSIX directory, lock, journal and exact "
               "recovery requirements and uncertain failure: set, cache or file may change on commit "
               "failure. Windows publication fails closed; no platform durability guarantee." + contract, commit,
               parameter_intentions=verify_arguments + (
                   "Live, exclusively locked writable file handle for the private journal.",
                   "Positive transaction ID used for this journal.",
                   "Distinct page-sized commit scratch buffer.",
                   "Distinct journal page-index workspace buffer.",
                   "Distinct journal page-image workspace buffer.",
                   "Trusted directory containing the database and journal names.",
                   "Simple database filename identifying the locked file.",
                   "Simple filename of the private journal.",
                   "Simple filename for the published recovery journal.",
               ),
               result_intention="Number of staged pages committed after successful validation.",
               return_argument_intention="The committed staged-page count.")

    def stage_inline(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable input and distinct buffers before staging.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (3, 4, 5, 6, 7)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (4, 5, 6):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the inline value.")
        s.require(le(v(length), c(4064)), state)
        s.require(eq(g.native_call(6, 11, a(args, 7)), op("add", v(length), c(32))), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 4)))
        child = s.declare(call(14, 3, a(args, 4), a(args, 2)), "Route the key in the supplied tree.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        s.edge(call(23, 1, a(args, 3), c(0), v(length), a(args, 7)))
        attempt, clauses, clause = (g.node(K.TRY_CATCH_FINALLY), g.node(K.CATCH_LIST), g.node(K.CATCH))
        g.edge(attempt, call(13, 5, a(args, 5), a(args, 2), a(args, 7), c(0),
                             op("add", v(length), c(32)), a(args, 6)), 1, 0)
        g.edge(attempt, clauses, 1, 1)
        g.edge(attempt, c(0), 1, 2)
        g.edge(clauses, clause, 1, 0)
        g.edge(clause, BUILTINS["bounds_exception"], 2, 0)
        g.edge(clause, c(-1), 1, 1)
        inserted = s.declare(attempt,
                             "Apply the inline record to the private leaf.")
        success, failed = g.node(K.BLOCK), g.node(K.BLOCK)
        g.edge(success, call(18, 5, a(args, 0), v(child), a(args, 5)), 1, 0)
        s.edge(g.branch(le(c(0), v(inserted)), success, failed))
        return v(inserted), s.position

    inline_function, inline_args = g.function(3, ("int64",) * 8, "int64",
               "Route and stage an inline value in a caller-owned tree on a private write set. "
               "Caller proves ownership, keeps the exclusive view stable and reclaims any old overflow "
               "chain separately. Discard private buffers and set on failure; no split or commit.",
               stage_inline,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated root page ID.", "Positive record key.",
                                     "Distinct inline value byte buffer.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct envelope buffer exactly 32 bytes longer than the value."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_delete(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the distinct buffers before staging a deletion.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 3), a(args, 4))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (3, 4):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 3)))
        child = s.declare(call(14, 3, a(args, 3), a(args, 2)), "Route the key in the supplied tree.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 4)))
        deleted = s.declare(call(13, 6, a(args, 4), a(args, 2)), "Remove the key from the private leaf.")
        success, missing = g.node(K.BLOCK), g.node(K.BLOCK)
        g.edge(success, call(18, 5, a(args, 0), v(child), a(args, 4)), 1, 0)
        s.edge(g.branch(op("less", c(0), v(deleted)), success, missing))
        return v(deleted), s.position

    delete_function, delete_args = g.function(4, ("int64",) * 5, "int64",
               "Route and stage deletion in a caller-owned tree on a private write set. Caller proves "
               "ownership, keeps the exclusive view stable and reclaims any old overflow chain separately. "
               "Discard private buffers and set on failure; no commit.",
               stage_delete,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated root page ID.", "Positive record key.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch."),
               result_intention="One if the key was deleted, zero if it was absent.",
               return_argument_intention="Whether a key was deleted.")

    def stage_overflow_pages(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the packed chain and all buffers before staging.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index, size in ((2, 32), (4, 4096), (7, 4096), (8, 4096), (9, 4096),
                            (10, 16), (11, 8192)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        length = s.declare(g.native_call(6, 11, a(args, 5)), "Measure the nonempty overflow value.")
        s.require(op("less", c(0), v(length)), state)
        packed = s.declare(g.native_call(6, 11, a(args, 6)), "Measure the packed chain page IDs.")
        s.require(eq(op("remainder", v(packed), c(8)), c(0)), state)
        count = s.declare(op("divide", v(packed), c(8)), "Count the supplied overflow pages.")
        needed = s.declare(op("add", op("divide", v(length), c(4060)),
                              op("less", c(0), op("remainder", v(length), c(4060)))),
                           "Count the pages required by the value.")
        s.require(eq(v(count), v(needed)), state)
        index = s.declare(c(0), "Visit overflow pages in chain order.")
        loop = s.loop(op("less", v(index), v(count)))
        page = loop.declare(call(9, 14, a(args, 6), op("multiply", v(index), c(8))),
                            "Read the current overflow page ID.")
        following = loop.declare(c(0), "Use zero at the end of the chain.")
        has_next, _ = loop.branch(op("less", op("add", v(index), c(1)), v(count)))
        has_next.edge(g.assign(following, call(9, 14, a(args, 6),
                                               op("multiply", op("add", v(index), c(1)), c(8)))))
        offset = loop.declare(op("multiply", v(index), c(4060)), "Locate this value fragment.")
        remaining = loop.declare(op("subtract", v(length), v(offset)), "Measure the remaining bytes.")
        fragment = loop.declare(c(4060), "Limit a fragment to one overflow page.")
        shorter, _ = loop.branch(op("less", v(remaining), c(4060)))
        shorter.edge(g.assign(fragment, v(remaining)))
        loop.edge(call(20, 1, a(args, 7), v(following), a(args, 5), v(offset), v(fragment)))
        loop.edge(call(64, 1, *(a(args, i) for i in range(5)), v(page),
                       *(a(args, i) for i in (7, 8, 9, 10, 11))))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    overflow_function, overflow_args = g.function(5, ("int64",) * 12, "int64",
               "Encode and claim an overflow chain on a disposable private write set. The caller "
               "proves pages free and unreserved, keeps the exclusive view stable, and separately "
               "updates the owning record. Discard the private set on failure; no commit.",
               stage_overflow_pages,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.",
                                     "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct nonempty overflow value byte buffer.",
                                     "Distinct packed 8-byte little-endian overflow page IDs in chain order.",
                                     "Distinct 4096-byte overflow image scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 16-byte index batch scratch buffer.",
                                     "Distinct 8192-byte image batch scratch buffer."),
               result_intention="Number of encoded and claimed overflow pages.",
               return_argument_intention="Number of staged overflow pages.")

    def retire_overflow(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct buffers before retiring any pages.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, 4, 7, 8, 9, 10, 11, 12)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index, size in ((2, 32), (4, 4096), (7, 4096), (8, 4096), (9, 4096), (10, 8), (11, 4096)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        s.require(le(c(0), a(args, 6)), state)
        pages = s.declare(call(11, 6, v(cache)), "Measure the fixed-size file.")
        s.require(eq(g.native_call(6, 11, a(args, 12)), v(pages)), state)
        s.edge(g.native_call(6, 14, a(args, 12), c(0), v(pages), c(0)))
        current = s.declare(a(args, 5), "Start at the caller-retired overflow chain.")
        count = s.declare(c(0), "Count retired overflow pages.")
        loop = s.loop(eq(eq(v(current), c(0)), c(0)))
        loop.require(op("less", v(count), a(args, 6)), state)
        loop.require(le(c(2), v(current)), state)
        loop.require(op("less", v(current), v(pages)), state)
        loop.require(eq(g.native_call(6, 12, a(args, 12), v(current)), c(0)), state)
        loop.edge(g.native_call(6, 13, a(args, 12), v(current), c(1)))
        loop.edge(call(18, 4, a(args, 0), v(current), a(args, 7)))
        following = loop.declare(call(20, 3, a(args, 7)), "Read the next page before retirement.")
        loop.edge(call(18, 6, a(args, 0), v(current)))
        loop.edge(call(64, 3, *(a(args, i) for i in range(5)), v(current),
                       *(a(args, i) for i in (8, 9, 10, 11))))
        loop.edge(g.assign(current, v(following)))
        loop.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    retire_overflow_fn, retire_overflow_args = g.function(6, ("int64",) * 13, "int64",
               "Retire a bounded overflow chain on a disposable private write set. The caller must "
               "retire all references, prove ownership and maintain the exclusive stable view. "
               "Discard the private set on failure; no commit.",
               retire_overflow,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.",
                                     "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "First retired overflow page ID, or zero for an empty chain.",
                                     "Nonnegative maximum retired page count.",
                                     "Distinct 4096-byte overflow image scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 8-byte index batch scratch buffer.",
                                     "Distinct 4096-byte image batch scratch buffer.",
                                     "Distinct marker scratch buffer, one byte per file page."),
               result_intention="Number of retired overflow pages.",
               return_argument_intention="Number of pages retired.")

    def stage_node(block, args):
        s = Steps(block)
        s.edge(call(27, 13, a(args, 3)))
        return g.call(inline_function, inline_args, tuple(a(args, index) for index in range(8))), s.position

    g.function(7, ("int64",) * 8, "int64",
               "Validate and stage an inline graph node record on a private write set. The caller "
               "supplies the node tree root, proves ownership, coordinates overflow reclamation and "
               "validates graph references. Discard the private set on failure; no split or commit.",
               stage_node,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated node tree root page ID.", "Positive node ID.",
                                     "Distinct encoded node record byte buffer.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct envelope buffer exactly 32 bytes longer than the record."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_node_overflow(block, args):
        s = Steps(block)
        s.edge(call(27, 13, a(args, 5)))
        return g.call(overflow_function, overflow_args, tuple(a(args, index) for index in range(12))), s.position

    g.function(9, ("int64",) * 12, "int64",
               "Validate a node record and stage its overflow pages on a disposable private write set. "
               "The caller proves pages free and unreserved, keeps the exclusive view stable, and "
               "separately updates the owning record and validates graph references. Discard the private "
               "set on failure; no commit.",
               stage_node_overflow,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.",
                                     "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct nonempty encoded node record byte buffer.",
                                     "Distinct packed 8-byte little-endian overflow page IDs in chain order.",
                                     "Distinct 4096-byte overflow image scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 16-byte index batch scratch buffer.",
                                     "Distinct 8192-byte image batch scratch buffer."),
               result_intention="Number of encoded and claimed overflow pages.",
               return_argument_intention="Number of staged overflow pages.")

    def check_edge(s, table, key, record, state):
        s.require(op("less", c(0), key), state)
        expected = s.declare(key, "Translate the physical key to a signed edge ID.")
        _, not_positive = s.branch(eq(table, c(3)))
        negative, special = not_positive.branch(eq(table, c(8)))
        special.require(eq(table, c(9)), state)
        special.require(op("less", key, c(3)), state)
        negative.edge(g.assign(expected, op("subtract", c(0), key)))
        minimum, zero = special.branch(eq(key, c(1)))
        minimum.edge(g.assign(expected, c(-(2**63))))
        zero.edge(g.assign(expected, c(0)))
        s.edge(call(27, 7, record))
        s.require(eq(call(27, 8, record), v(expected)), state)

    def stage_edge(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the signed-edge table, key and encoded ID.")
        check_edge(s, a(args, 8), a(args, 2), a(args, 3), state)
        return g.call(inline_function, inline_args, tuple(a(args, index) for index in range(8))), s.position

    stage_edge_fn, stage_edge_args = g.function(8, ("int64",) * 9, "int64",
               "Validate and stage an inline signed edge record on a private write set. The caller "
               "supplies the matching edge-tree root, proves ownership, coordinates overflow reclamation "
               "and validates graph references and indexes. Discard the private set on failure; no split or commit.",
               stage_edge,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated edge tree root page ID.", "Positive physical record key.",
                                     "Distinct encoded edge record byte buffer.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct envelope buffer exactly 32 bytes longer than the record.",
                                     "Physical edge table ID: 3 positive, 8 negative or 9 special."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def check_other_record(s, table_id, key, record, state):
        s.require(op("less", c(0), key), state)
        matched = s.declare(c(0), "Track the selected catalog record type.")
        for table, library, operation in ((1, 36, 2), (4, 32, 2), (5, 32, 4),
                                          (6, 39, 2), (7, 39, 6), (10, 32, 8)):
            branch, _ = s.branch(eq(table_id, c(table)))
            if table == 1:
                branch.require(eq(key, c(1)), state)
            branch.edge(call(library, operation, record))
            if table == 6:
                present, _ = branch.branch(eq(g.native_call(6, 12, record, c(8)), c(1)))
                present.require(eq(g.native_call(6, 12, record, c(9)), c(0)), state)
                present.require(op("less", c(0), call(9, 14, record, c(16))), state)
            branch.edge(g.assign(matched, c(1)))
        s.require(eq(v(matched), c(1)), state)

    def stage_record(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog table, key and encoded record.")
        check_other_record(s, a(args, 8), a(args, 2), a(args, 3), state)
        return g.call(inline_function, inline_args, tuple(a(args, index) for index in range(8))), s.position

    g.function(10, ("int64",) * 9, "int64",
               "Validate and stage an inline metadata, constant, export or import record on a private "
               "write set. Caller supplies its matching tree root, proves ownership, coordinates "
               "overflow reclamation and validates graph references. Discard the private set on failure.",
               stage_record,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated catalog tree root page ID.", "Positive physical record key.",
                                     "Distinct encoded catalog record byte buffer.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct envelope buffer exactly 32 bytes longer than the record.",
                                     "Catalog table ID: metadata 1, constants 4, 5 or 10, export 6, import 7."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_constant_overflow(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the overflow constant table and encoded record.")
        text, other = s.branch(eq(a(args, 12), c(5)))
        text.edge(call(32, 4, a(args, 5)))
        other.require(eq(a(args, 12), c(10)), state)
        other.edge(call(32, 8, a(args, 5)))
        return g.call(overflow_function, overflow_args, tuple(a(args, index) for index in range(12))), s.position

    g.function(11, ("int64",) * 13, "int64",
               "Validate a text or byte constant and stage its overflow pages on a disposable private "
               "write set. Caller proves pages free and unreserved, keeps the exclusive view stable, "
               "and separately updates the owning record and validates graph references. Discard on failure.",
               stage_constant_overflow,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.",
                                     "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct encoded text or byte constant record buffer.",
                                     "Distinct packed 8-byte little-endian overflow page IDs in chain order.",
                                     "Distinct 4096-byte overflow image scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 16-byte index batch scratch buffer.",
                                     "Distinct 8192-byte image batch scratch buffer.",
                                     "Catalog table ID: text 5 or bytes 10."),
               result_intention="Number of encoded and claimed overflow pages.",
               return_argument_intention="Number of staged overflow pages.")

    def validate_catalog_record(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog version, table, key and record.")
        s.require(op("less", c(0), a(args, 2)), state)
        s.require(op("less", c(0), op("add", eq(a(args, 0), c(9)), eq(a(args, 0), c(10)))), state)
        node, other = s.branch(eq(a(args, 1), c(2)))
        node.edge(call(27, 13, a(args, 3)))
        legacy, _ = node.branch(eq(a(args, 0), c(9)))
        legacy.require(eq(eq(call(27, 3, a(args, 3)), c(int(K.BYTES_CONSTANT))), c(0)), state)
        edge, rest = other.branch(op("add", eq(a(args, 1), c(3)),
                                     op("add", eq(a(args, 1), c(8)), eq(a(args, 1), c(9)))))
        check_edge(edge, a(args, 1), a(args, 2), a(args, 3), state)
        bytes_table, _ = rest.branch(eq(a(args, 1), c(10)))
        bytes_table.require(eq(a(args, 0), c(10)), state)
        check_other_record(rest, a(args, 1), a(args, 2), a(args, 3), state)
        return c(0), s.position

    catalog_record_function, catalog_record_args = g.function(12, ("int64",) * 4, "int64",
               "Validate a canonical catalog record and physical key without staging. This checks "
               "catalog format and record fields, not ownership, graph references or semantics.",
               validate_catalog_record,
               parameter_intentions=("Catalog table count, either nine or ten.",
                                     "Physical catalog table ID.", "Positive physical record key.",
                                     "Live encoded catalog record byte buffer, unchanged by validation."),
               result_intention="Zero after successful record validation; invalid input raises an error.",
               return_argument_intention="Zero after successful validation.")

    def edge_location(s, args):
        root = s.declare(a(args, 1), "Select the edge tree for the signed ID.")
        key = s.declare(a(args, 4), "Convert the signed ID to a positive physical key.")
        nonpositive, _ = s.branch(le(a(args, 4), c(0)))
        nonpositive.edge(g.assign(root, a(args, 2)))
        minimum, ordinary = nonpositive.branch(eq(a(args, 4), c(-(2**63))))
        minimum.edge(g.assign(root, a(args, 3)))
        minimum.edge(g.assign(key, c(1)))
        zero, negative = ordinary.branch(eq(a(args, 4), c(0)))
        zero.edge(g.assign(root, a(args, 3)))
        zero.edge(g.assign(key, c(2)))
        negative.edge(g.assign(key, op("subtract", c(0), a(args, 4))))
        return root, key

    def stage_edge_fields(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject aliases before encoding the edge scratch buffer.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in range(9, 14)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        root, key = edge_location(s, args)
        s.edge(call(27, 6, *(a(args, i) for i in range(4, 10))))
        return g.call(inline_function, inline_args,
                      (a(args, 0), v(root), v(key), *(a(args, i) for i in range(9, 14)))), s.position

    edge_fields_function, edge_fields_args = g.function(13, ("int64",) * 14, "int64",
               "Encode graph edge fields, select the signed-ID tree and stage an inline record on a "
               "private write set. Caller proves ownership, reclaims any old overflow value, and "
               "validates references and indexes separately. Discard the private set on failure.",
               stage_edge_fields,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated positive-edge tree root page ID.",
                                     "Caller-validated negative-edge tree root page ID.",
                                     "Caller-validated special-edge tree root page ID.",
                                     "Signed edge ID.", "Nonnegative source node ID.",
                                     "Positive target node ID.", "Edge kind, one or two.",
                                     "Signed edge position.", "Distinct 56-byte edge-record scratch.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct 88-byte inline envelope scratch."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_node_fields(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog version, node ID and distinct workspaces.")
        s.require(op("less", c(0), a(args, 2)), state)
        s.require(op("less", c(0), op("add", eq(a(args, 13), c(9)), eq(a(args, 13), c(10)))), state)
        legacy, _ = s.branch(eq(a(args, 13), c(9)))
        legacy.require(eq(eq(a(args, 3), c(int(K.BYTES_CONSTANT))), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 5), *(a(args, i) for i in range(8, 13)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(call(27, 14, *(a(args, i) for i in (3, 4, 5, 6, 7, 8))))
        return g.call(inline_function, inline_args,
                      (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(8, 13)))), s.position

    stage_node_fields_fn, stage_node_fields_args = g.function(14, ("int64",) * 14, "int64",
               "Encode validated node fields and stage the inline record on a private write set. "
               "Caller proves ownership, reclaims any old overflow value, and validates graph "
               "references separately. Discard the private set on failure.",
               stage_node_fields,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated node tree root page ID.", "Positive node ID.",
                                     "Signed node kind.", "Activation flag, zero or one.",
                                     "Distinct UTF-8 intention source buffer.",
                                     "Nonnegative source offset.", "Nonnegative UTF-8 byte length.",
                                     "Distinct record scratch, exactly 32 bytes longer than the intention.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct envelope scratch, exactly 32 bytes longer than the record.",
                                     "Catalog table count, either nine or ten."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_node_overflow_fields(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog version and distinct workspaces.")
        s.require(op("less", c(0), op("add", eq(a(args, 17), c(9)), eq(a(args, 17), c(10)))), state)
        legacy, _ = s.branch(eq(a(args, 17), c(9)))
        legacy.require(eq(eq(a(args, 5), c(int(K.BYTES_CONSTANT))), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, 4, 7, 10, 11, 12, 13, 14, 15, 16)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(call(27, 14, *(a(args, i) for i in (5, 6, 7, 8, 9, 10))))
        return g.call(overflow_function, overflow_args,
                      tuple(a(args, i) for i in (0, 1, 2, 3, 4, 10, 11, 12, 13, 14, 15, 16))), s.position

    node_overflow_fn, node_overflow_args = g.function(15, ("int64",) * 18, "int64",
               "Encode validated node fields and stage their overflow pages on a disposable private "
               "write set. Caller proves pages free and unreserved, keeps the exclusive view stable, "
               "and separately updates the owning record and validates graph references.",
               stage_node_overflow_fields,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.",
                                     "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Signed node kind.", "Activation flag, zero or one.",
                                     "Distinct UTF-8 intention source buffer.", "Nonnegative source offset.",
                                     "Nonnegative UTF-8 byte length.",
                                     "Distinct record scratch, exactly 32 bytes longer than the intention.",
                                     "Distinct packed 8-byte little-endian overflow page IDs in chain order.",
                                     "Distinct 4096-byte overflow image scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 16-byte index batch scratch buffer.",
                                     "Distinct 8192-byte image batch scratch buffer.",
                                     "Catalog table count, either nine or ten."),
               result_intention="Number of encoded and claimed overflow pages; discard private set on failure.",
               return_argument_intention="Number of staged overflow pages.")

    def delete_edge(block, args):
        s = Steps(block)
        root, key = edge_location(s, args)
        return g.call(delete_function, delete_args,
                      (a(args, 0), v(root), v(key), a(args, 5), a(args, 6))), s.position

    g.function(16, ("int64",) * 7, "int64",
               "Delete a signed edge ID from the appropriate caller-supplied tree on a private write set. "
               "Caller proves ownership, reclaims any old overflow value, and updates references and "
               "indexes separately. Discard the private set on failure; no commit.",
               delete_edge,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated positive-edge tree root page ID.",
                                     "Caller-validated negative-edge tree root page ID.",
                                     "Caller-validated special-edge tree root page ID.", "Signed edge ID.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch."),
               result_intention="One if the edge was deleted, zero if absent.",
               return_argument_intention="Whether the edge ID was deleted.")

    def edge_records_to_rows(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the packed records, output and distinct workspace.")
        for left in range(3):
            for right in range(left + 1, 3):
                s.require(eq(eq(a(args, left), a(args, right)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the physical edge records.")
        s.require(eq(op("remainder", v(length), c(72)), c(0)), state)
        count = s.declare(op("divide", v(length), c(72)), "Count the physical edge records.")
        output = s.declare(g.native_call(6, 11, a(args, 1)), "Measure the packed primary-row output.")
        s.require(eq(op("remainder", v(output), c(40)), c(0)), state)
        s.require(eq(op("divide", v(output), c(40)), v(count)), state)
        s.require(eq(g.native_call(6, 11, a(args, 2)), c(56)), state)
        s.edge(g.native_call(6, 14, a(args, 1), c(0), v(output), c(0)))
        index = s.declare(c(0), "Extract each validated physical edge.")
        rows = s.loop(op("less", v(index), v(count)))
        source = rows.declare(op("multiply", v(index), c(72)), "Locate the physical record.")
        target = rows.declare(op("multiply", v(index), c(40)), "Locate its primary-row output.")
        table = rows.declare(call(9, 14, a(args, 0), v(source)), "Read the physical edge table.")
        key = rows.declare(call(9, 14, a(args, 0), op("add", v(source), c(8))), "Read the physical key.")
        rows.edge(g.native_call(6, 15, a(args, 0), op("add", v(source), c(16)), a(args, 2), c(0), c(56)))
        check_edge(rows, v(table), v(key), a(args, 2), state)
        rows.edge(g.native_call(6, 15, a(args, 2), c(24), a(args, 1), v(target), c(16)))
        for output_offset, record_offset in ((16, 9), (17, 8)):
            rows.edge(g.native_call(6, 13, a(args, 1), op("add", v(target), c(output_offset)),
                                    g.native_call(6, 12, a(args, 2), c(record_offset))))
        for output_offset, record_offset in ((24, 48), (32, 16)):
            rows.edge(g.native_call(6, 15, a(args, 2), c(record_offset), a(args, 1),
                                    op("add", v(target), c(output_offset)), c(8)))
        rows.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    extract_function, extract_args = g.function(17, ("int64",) * 3, "int64",
               "Validate physical edge records and extract packed primary index rows.",
               edge_records_to_rows,
               parameter_intentions=("Distinct input buffer of 72-byte rows: little-endian 63-bit "
                                     "physical table ID, key and 56-byte edge record.",
                                     "Distinct 40-byte-per-edge output in library 77 primary-row format.",
                                     "Distinct 56-byte edge-record validation workspace."),
               result_intention="Number of validated rows; discard output and workspace on failure.",
               return_argument_intention="Number of physical edge records extracted.")

    def scan_edge_tree(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct scan workspaces.")
        s.require(op("less", c(0), a(args, 1)), state)
        s.require(op("less", c(0), op("add", eq(a(args, 2), c(3)),
                                      op("add", eq(a(args, 2), c(8)), eq(a(args, 2), c(9))))), state)
        s.require(le(c(0), a(args, 3)), state)
        s.require(op("less", c(0), op("add", eq(a(args, 4), c(0)), eq(a(args, 4), c(1)))), state)
        s.require(le(c(0), a(args, 5)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(6, 13)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index, size in ((7, 4096), (8, 4096), (9, 4096), (10, 32), (11, 88), (12, 56)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        length = s.declare(g.native_call(6, 11, a(args, 6)), "Measure the packed output.")
        s.require(eq(op("remainder", v(length), c(72)), c(0)), state)
        capacity = s.declare(op("divide", v(length), c(72)), "Count available output entries.")
        count_only, writing = s.branch(eq(a(args, 4), c(0)))
        count_only.require(eq(v(capacity), c(0)), state)
        count_only.require(eq(a(args, 5), c(0)), state)
        writing.require(le(a(args, 5), v(capacity)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 7)))
        children = s.declare(call(14, 2, a(args, 7)), "Validate the routing page and count its children.")
        count = s.declare(c(0), "Count validated edge records.")
        child_index = s.declare(c(0), "Visit each routed leaf.")
        children_loop = s.loop(op("less", v(child_index), v(children)))
        child = children_loop.declare(call(14, 5, a(args, 7), v(child_index)), "Read the child page ID.")
        children_loop.edge(call(18, 4, a(args, 0), v(child), a(args, 8)))
        key = children_loop.declare(call(13, 7, a(args, 8), c(0)), "Read the first physical key.")
        rows = children_loop.loop(op("less", c(0), v(key)))
        rows.require(op("less", v(count), a(args, 3)), state)
        envelope_length = rows.declare(call(13, 3, a(args, 8), v(key)), "Measure the edge envelope.")
        envelope = rows.declare(a(args, 10), "Choose the exact-size inline or overflow envelope.")
        inline_size, other_size = rows.branch(eq(v(envelope_length), c(88)))
        inline_size.edge(g.assign(envelope, a(args, 11)))
        other_size.require(eq(v(envelope_length), c(32)), state)
        rows.edge(call(13, 4, a(args, 8), v(key), v(envelope), c(0)))
        kind = rows.declare(call(23, 3, v(envelope)), "Validate the envelope and read its kind.")
        rows.require(eq(call(23, 4, v(envelope)), c(56)), state)
        inline, chain = rows.branch(eq(v(kind), c(0)))
        inline.edge(call(23, 6, v(envelope), c(0), a(args, 12), c(0), c(56)))
        first = chain.declare(call(23, 5, v(envelope)), "Read the overflow chain head.")
        chain.require(eq(call(21, 5, a(args, 0), v(first), a(args, 9), a(args, 12), c(0)), c(56)), state)
        check_edge(rows, a(args, 2), v(key), a(args, 12), state)
        write, _ = rows.branch(eq(a(args, 4), c(1)))
        write.require(op("less", v(count), op("subtract", v(capacity), a(args, 5))), state)
        output_offset = write.declare(op("multiply", op("add", a(args, 5), v(count)), c(72)),
                                      "Locate this packed physical edge.")
        write.edge(call(9, 15, a(args, 6), v(output_offset), a(args, 2)))
        write.edge(call(9, 15, a(args, 6), op("add", v(output_offset), c(8)), v(key)))
        write.edge(g.native_call(6, 15, a(args, 12), c(0), a(args, 6),
                                 op("add", v(output_offset), c(16)), c(56)))
        rows.edge(g.assign(count, op("add", v(count), c(1))))
        rows.edge(g.assign(key, call(13, 7, a(args, 8), v(key))))
        children_loop.edge(g.assign(child_index, op("add", v(child_index), c(1))))
        return v(count), s.position

    scan_function, scan_args = g.function(18, ("int64",) * 13, "int64",
               "Count or collect validated physical edge records from one staged rooted tree.",
               scan_edge_tree,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated edge tree root page ID.",
                                     "Physical edge table ID: three, eight or nine.",
                                     "Nonnegative maximum number of scanned records.",
                                     "Zero to count with an empty output buffer, one to collect.",
                                     "First 72-byte output entry when collecting, otherwise zero.",
                                     "Distinct packed physical-edge output, a multiple of 72 bytes.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                                     "Distinct 88-byte envelope scratch.", "Distinct 56-byte edge-record scratch."),
               result_intention="Number of validated records; discard output and scratch on failure.",
               return_argument_intention="Number of edge records scanned.")

    def validate_edge_endpoints(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct buffers before reading.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(2, 6)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(op("less", c(1), a(args, 1)), state)
        for index, size in ((3, 4096), (4, 4096), (5, 56)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the physical edge records.")
        s.require(eq(op("remainder", v(length), c(72)), c(0)), state)
        count = s.declare(op("divide", v(length), c(72)), "Count the physical edges.")
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 3)))
        index = s.declare(c(0), "Validate endpoints of each canonical edge.")
        rows = s.loop(op("less", v(index), v(count)))
        offset = rows.declare(op("multiply", v(index), c(72)), "Locate the physical record.")
        table = rows.declare(call(9, 14, a(args, 2), v(offset)), "Read its signed-edge table.")
        key = rows.declare(call(9, 14, a(args, 2), op("add", v(offset), c(8))), "Read its physical key.")
        rows.edge(g.native_call(6, 15, a(args, 2), op("add", v(offset), c(16)), a(args, 5), c(0), c(56)))
        check_edge(rows, v(table), v(key), a(args, 5), state)
        for operation, optional in ((9, True), (10, False)):
            endpoint = rows.declare(call(27, operation, a(args, 5)), "Read a checked edge endpoint.")
            if optional:
                present, _ = rows.branch(op("less", c(0), v(endpoint)))
            else:
                present = rows
            child = present.declare(call(14, 3, a(args, 3), v(endpoint)), "Route to the node leaf.")
            present.edge(call(18, 4, a(args, 0), v(child), a(args, 4)))
            present.require(le(c(0), call(13, 2, a(args, 4), v(endpoint))), state, "binary_format_exception")
        rows.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    endpoint_function, endpoint_args = g.function(20, ("int64",) * 6, "int64",
               "Validate physical edge endpoints against a caller-validated staged node tree.",
               validate_edge_endpoints,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated node tree root page ID.",
                                     "Distinct 72-byte-per-edge physical record input.",
                                     "Distinct 4096-byte node-root scratch.",
                                     "Distinct 4096-byte node-leaf scratch.",
                                     "Distinct 56-byte edge-record scratch."),
               result_intention="Number of validated edges; scratch may change on failure.",
               return_argument_intention="Number of edges with existing required endpoints.")

    def validate_node_key_references(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct page workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(4, 8)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (1, 2):
            s.require(op("less", c(1), a(args, index)), state)
        s.require(le(c(0), a(args, 3)), state)
        for index in range(4, 8):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 4)))
        s.edge(call(18, 4, a(args, 0), a(args, 2), a(args, 6)))
        children = s.declare(call(14, 2, a(args, 6)), "Count the reference tree's routed leaves.")
        count = s.declare(c(0), "Count checked references.")
        child_index = s.declare(c(0), "Visit every reference leaf.")
        leaves = s.loop(op("less", v(child_index), v(children)))
        child = leaves.declare(call(14, 5, a(args, 6), v(child_index)), "Read the reference leaf page ID.")
        leaves.edge(call(18, 4, a(args, 0), v(child), a(args, 7)))
        key = leaves.declare(call(13, 7, a(args, 7), c(0)), "Find the first node-keyed record.")
        records = leaves.loop(op("less", c(0), v(key)))
        records.require(op("less", v(count), a(args, 3)), state)
        node_page = records.declare(call(14, 3, a(args, 4), v(key)), "Route to the referenced node.")
        records.edge(call(18, 4, a(args, 0), v(node_page), a(args, 5)))
        records.require(le(c(0), call(13, 2, a(args, 5), v(key))), state, "binary_format_exception")
        records.edge(g.assign(count, op("add", v(count), c(1))))
        records.edge(g.assign(key, call(13, 7, a(args, 7), v(key))))
        leaves.edge(g.assign(child_index, op("add", v(child_index), c(1))))
        return v(count), s.position

    reference_function, reference_args = g.function(21, ("int64",) * 8, "int64",
               "Validate bounded node-keyed reference records against a caller-validated node tree.",
               validate_node_key_references,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated node tree root page ID.",
                                     "Caller-validated node-keyed reference tree root page ID.",
                                     "Nonnegative maximum number of reference records to scan.",
                                     "Distinct 4096-byte node-root scratch.",
                                     "Distinct 4096-byte node-leaf scratch.",
                                     "Distinct 4096-byte reference-root scratch.",
                                     "Distinct 4096-byte reference-leaf scratch."),
               result_intention="Number of references with existing nodes; scratch may change on failure.",
               return_argument_intention="Number of checked node-keyed references.")

    def validate_node_key_kinds(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check additional bounds and isolate the overflow workspace.")
        s.require(le(c(0), a(args, 4)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        for handle in (a(args, 0), v(cache), *(a(args, index) for index in range(6, 10))):
            s.require(eq(eq(a(args, 10), handle), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 10)), c(4096)), state)
        expected = s.declare(g.call(reference_function, reference_args,
                             tuple(a(args, index) for index in (0, 1, 2, 3, 6, 7, 8, 9))),
                             "Validate all node-keyed references before checking their kinds.")
        children = s.declare(call(14, 2, a(args, 8)), "Count the validated reference leaves.")
        count = s.declare(c(0), "Count checked node kinds.")
        child_index = s.declare(c(0), "Visit every reference leaf.")
        leaves = s.loop(op("less", v(child_index), v(children)))
        child = leaves.declare(call(14, 5, a(args, 8), v(child_index)), "Read the reference leaf page ID.")
        leaves.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
        key = leaves.declare(call(13, 7, a(args, 9), c(0)), "Find the first node-keyed record.")
        records = leaves.loop(op("less", c(0), v(key)))
        records.require(op("less", v(count), v(expected)), state)
        node_page = records.declare(call(14, 3, a(args, 6), v(key)), "Route to the referenced node.")
        records.edge(call(18, 4, a(args, 0), v(node_page), a(args, 7)))
        envelope_size = records.declare(call(13, 3, a(args, 7), v(key)), "Measure its tagged value.")
        envelope = records.declare(g.native_call(6, 10, v(envelope_size)), "Allocate the exact envelope.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 7), v(key), v(envelope), c(0)))
        value_size = body.declare(call(23, 4, v(envelope)), "Validate and bound the node record size.")
        body.require(le(v(value_size), a(args, 4)), state)
        record = body.declare(g.native_call(6, 10, v(value_size)), "Allocate the bounded node record.")
        read, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        kind = read.declare(call(23, 3, v(envelope)), "Select inline or overflow reading.")
        inline, external = read.branch(eq(v(kind), c(0)))
        inline.edge(call(23, 6, v(envelope), c(0), v(record), c(0), v(value_size)))
        first = external.declare(call(23, 5, v(envelope)), "Read the first overflow page.")
        external.require(eq(call(21, 5, a(args, 0), v(first), a(args, 10), v(record), c(0)),
                            v(value_size)), state, "binary_format_exception")
        read.require(eq(call(27, 3, v(record)), a(args, 5)), state, "binary_format_exception")
        release.edge(g.native_call(6, 17, v(record)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (read.block, release.block)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        records.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        records.edge(g.assign(count, op("add", v(count), c(1))))
        records.edge(g.assign(key, call(13, 7, a(args, 9), v(key))))
        leaves.edge(g.assign(child_index, op("add", v(child_index), c(1))))
        s.require(eq(v(count), v(expected)), state, "binary_format_exception")
        return v(count), s.position

    kind_function, kind_args = g.function(22, ("int64",) * 11, "int64",
               "Validate bounded node-keyed references and the referenced node record kinds.",
               validate_node_key_kinds,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated node tree root page ID.",
                                     "Caller-validated node-keyed reference tree root page ID.",
                                     "Nonnegative maximum number of reference records to scan.",
                                     "Nonnegative maximum byte length of each referenced node record.",
                                     "Required signed node kind.", "Distinct 4096-byte node-root scratch.",
                                     "Distinct 4096-byte node-leaf scratch.",
                                     "Distinct 4096-byte reference-root scratch.",
                                     "Distinct 4096-byte reference-leaf scratch.",
                                     "Distinct 4096-byte overflow scratch."),
               result_intention="Number of nodes with the required kind; scratch may change on failure.",
               return_argument_intention="Number of checked node kinds.")

    def validate_metadata_entry(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(3, 11)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (1, 2):
            s.require(op("less", c(1), a(args, index)), state)
        for index, size in ((3, 4096), (4, 4096), (5, 4096), (6, 4096), (7, 4096),
                            (8, 32), (9, 72), (10, 40)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 2), a(args, 5)))
        child = s.declare(call(14, 3, a(args, 5), c(1)), "Route to the singleton metadata record.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        s.require(le(c(0), call(13, 2, a(args, 6), c(1))), state, "binary_format_exception")
        length = s.declare(call(13, 3, a(args, 6), c(1)), "Measure the metadata envelope.")
        envelope = s.declare(a(args, 8), "Select the exact inline or overflow envelope.")
        inline_size, other = s.branch(eq(v(length), c(72)))
        inline_size.edge(g.assign(envelope, a(args, 9)))
        other.require(eq(v(length), c(32)), state, "binary_format_exception")
        s.edge(call(13, 4, a(args, 6), c(1), v(envelope), c(0)))
        s.require(eq(call(23, 4, v(envelope)), c(40)), state, "binary_format_exception")
        kind = s.declare(call(23, 3, v(envelope)), "Select inline or overflow reading.")
        inline, external = s.branch(eq(v(kind), c(0)))
        inline.edge(call(23, 6, v(envelope), c(0), a(args, 10), c(0), c(40)))
        first = external.declare(call(23, 5, v(envelope)), "Read the first metadata overflow page.")
        external.require(eq(call(21, 5, a(args, 0), v(first), a(args, 7), a(args, 10), c(0)), c(40)),
                         state, "binary_format_exception")
        s.edge(call(36, 2, a(args, 10)))
        present = s.declare(call(36, 3, a(args, 10)), "Read the optional entry presence.")
        has_entry, _ = s.branch(eq(v(present), c(1)))
        entry = has_entry.declare(call(36, 6, a(args, 10)), "Read the entry node ID.")
        has_entry.require(op("less", c(0), v(entry)), state, "binary_format_exception")
        has_entry.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 3)))
        node_page = has_entry.declare(call(14, 3, a(args, 3), v(entry)), "Route to the entry node.")
        has_entry.edge(call(18, 4, a(args, 0), v(node_page), a(args, 4)))
        has_entry.require(le(c(0), call(13, 2, a(args, 4), v(entry))), state, "binary_format_exception")
        return v(present), s.position

    metadata_function, metadata_args = g.function(23, ("int64",) * 11, "int64",
               "Validate the staged singleton metadata record and its optional entry node.",
               validate_metadata_entry,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated node tree root page ID.",
                                     "Caller-validated metadata tree root page ID.",
                                     "Distinct 4096-byte node-root scratch.", "Distinct 4096-byte node-leaf scratch.",
                                     "Distinct 4096-byte metadata-root scratch.", "Distinct 4096-byte metadata-leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                                     "Distinct 72-byte envelope scratch.", "Distinct 40-byte metadata record scratch."),
               result_intention="One if a valid entry is present, zero if absent; scratch may change on failure.",
               return_argument_intention="Whether metadata contains an existing entry node.")

    def validate_containment_cycles(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the distinct input and cycle workspaces.")
        for left in range(3):
            for right in range(left + 1, 3):
                s.require(eq(eq(a(args, left), a(args, right)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the physical edge records.")
        s.require(eq(op("remainder", v(length), c(72)), c(0)), state)
        edges = s.declare(op("divide", v(length), c(72)), "Count the physical edges.")
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(56)), state)
        s.require(eq(g.native_call(6, 11, a(args, 2)), op("multiply", v(edges), c(34))), state)
        s.edge(g.native_call(6, 14, a(args, 2), c(0), op("multiply", v(edges), c(34)), c(0)))
        nodes = s.declare(c(0), "Count distinct containment endpoints.")

        def slot(index):
            return op("multiply", index, c(17))

        def locate(steps, node, add):
            index = steps.declare(c(0), "Search the known containment endpoints.")
            found = steps.declare(c(-1), "Remember the matching node slot.")
            search = steps.loop(op("less", v(index), v(nodes)))
            match, _ = search.branch(eq(call(9, 14, a(args, 2), slot(v(index))), node))
            match.edge(g.assign(found, v(index)))
            search.edge(g.assign(index, op("add", v(index), c(1))))
            missing, _ = steps.branch(op("less", v(found), c(0)))
            if add:
                missing.require(op("less", v(nodes), op("multiply", v(edges), c(2))), state)
                missing.edge(call(9, 15, a(args, 2), slot(v(nodes)), node))
                missing.edge(g.assign(found, v(nodes)))
                missing.edge(g.assign(nodes, op("add", v(nodes), c(1))))
            else:
                missing.require(c(0), state, "binary_format_exception")
            return found

        index = s.declare(c(0), "Validate edges and build containment indegrees.")
        rows = s.loop(op("less", v(index), v(edges)))
        offset = rows.declare(op("multiply", v(index), c(72)), "Locate the physical record.")
        table = rows.declare(call(9, 14, a(args, 0), v(offset)), "Read the signed-edge table.")
        key = rows.declare(call(9, 14, a(args, 0), op("add", v(offset), c(8))), "Read the physical key.")
        rows.edge(g.native_call(6, 15, a(args, 0), op("add", v(offset), c(16)), a(args, 1), c(0), c(56)))
        check_edge(rows, v(table), v(key), a(args, 1), state)
        containment, _ = rows.branch(eq(call(27, 11, a(args, 1)), c(1)))
        source = containment.declare(call(27, 9, a(args, 1)), "Read the containment source.")
        nonroot, _ = containment.branch(op("less", c(0), v(source)))
        locate(nonroot, v(source), True)
        target = nonroot.declare(call(27, 10, a(args, 1)), "Read the containment target.")
        position = locate(nonroot, v(target), True)
        degree_offset = op("add", slot(v(position)), c(8))
        degree = nonroot.declare(call(9, 14, a(args, 2), degree_offset), "Read the incoming edge count.")
        nonroot.edge(call(9, 15, a(args, 2), degree_offset, op("add", v(degree), c(1))))
        rows.edge(g.assign(index, op("add", v(index), c(1))))
        remaining = s.declare(v(nodes), "Remove nodes without incoming containment edges.")
        remove = s.loop(op("less", c(0), v(remaining)))
        cursor = remove.declare(c(0), "Find a removable node.")
        selected = remove.declare(c(-1), "Reject a cycle if no node can be removed.")
        search = remove.loop(op("less", v(cursor), v(nodes)))
        unselected, _ = search.branch(op("less", v(selected), c(0)))
        available, _ = unselected.branch(eq(g.native_call(6, 12, a(args, 2),
                                                           op("add", slot(v(cursor)), c(16))), c(0)))
        zero, _ = available.branch(eq(call(9, 14, a(args, 2), op("add", slot(v(cursor)), c(8))), c(0)))
        zero.edge(g.assign(selected, v(cursor)))
        search.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        remove.require(le(c(0), v(selected)), state, "binary_format_exception")
        node = remove.declare(call(9, 14, a(args, 2), slot(v(selected))), "Read the selected node ID.")
        remove.edge(g.native_call(6, 13, a(args, 2), op("add", slot(v(selected)), c(16)), c(1)))
        remove.edge(g.assign(remaining, op("subtract", v(remaining), c(1))))
        remove.edge(g.assign(index, c(0)))
        scan = remove.loop(op("less", v(index), v(edges)))
        offset = scan.declare(op("multiply", v(index), c(72)), "Locate a previously validated edge.")
        containment, _ = scan.branch(eq(call(9, 14, a(args, 0), op("add", v(offset), c(56))), c(1)))
        matching, _ = containment.branch(eq(call(9, 14, a(args, 0), op("add", v(offset), c(40))), v(node)))
        target = matching.declare(call(9, 14, a(args, 0), op("add", v(offset), c(48))), "Read its target.")
        position = locate(matching, v(target), False)
        degree_offset = op("add", slot(v(position)), c(8))
        degree = matching.declare(call(9, 14, a(args, 2), degree_offset), "Read its incoming count.")
        matching.require(op("less", c(0), v(degree)), state, "binary_format_exception")
        matching.edge(call(9, 15, a(args, 2), degree_offset, op("subtract", v(degree), c(1))))
        scan.edge(g.assign(index, op("add", v(index), c(1))))
        return v(edges), s.position

    cycle_function, cycle_args = g.function(24, ("int64",) * 3, "int64",
               "Detect containment cycles in a complete list of canonical physical edge records.",
               validate_containment_cycles,
               parameter_intentions=("Distinct input buffer of 72-byte physical edge records.",
                                     "Distinct 56-byte edge-record scratch.",
                                     "Distinct cycle workspace, exactly 34 bytes per edge."),
               result_intention="Number of checked edges; scratch may change on failure.",
               return_argument_intention="Number of edges checked for containment cycles.")

    def validate_export_ids(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct byte workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(5, 11)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(op("less", c(1), a(args, 1)), state)
        s.require(le(c(0), a(args, 2)), state)
        s.require(eq(op("add", eq(a(args, 3), c(0)), eq(a(args, 3), c(1))), c(1)), state)
        for index, size in ((5, 4096), (6, 4096), (7, 4096), (8, 32), (9, 56), (10, 24)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        capacity = s.declare(call(7, 2, a(args, 4)), "Measure the numeric ID workspace.")
        counting, _ = s.branch(eq(a(args, 3), c(0)))
        counting.require(eq(v(capacity), c(0)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 5)))
        children = s.declare(call(14, 2, a(args, 5)), "Count the export tree's routed leaves.")
        records = s.declare(c(0), "Count all validated export records.")
        ids = s.declare(c(0), "Count non-null external IDs.")
        child_index = s.declare(c(0), "Visit every export leaf.")
        leaves = s.loop(op("less", v(child_index), v(children)))
        child = leaves.declare(call(14, 5, a(args, 5), v(child_index)), "Read the export leaf page ID.")
        leaves.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        key = leaves.declare(call(13, 7, a(args, 6), c(0)), "Find the first export record.")
        entries = leaves.loop(op("less", c(0), v(key)))
        entries.require(op("less", v(records), a(args, 2)), state)
        length = entries.declare(call(13, 3, a(args, 6), v(key)), "Measure the export envelope.")
        envelope = entries.declare(a(args, 8), "Select the exact inline or overflow envelope.")
        inline_size, other = entries.branch(eq(v(length), c(56)))
        inline_size.edge(g.assign(envelope, a(args, 9)))
        other.require(eq(v(length), c(32)), state, "binary_format_exception")
        entries.edge(call(13, 4, a(args, 6), v(key), v(envelope), c(0)))
        entries.require(eq(call(23, 4, v(envelope)), c(24)), state, "binary_format_exception")
        kind = entries.declare(call(23, 3, v(envelope)), "Select inline or overflow reading.")
        inline, external = entries.branch(eq(v(kind), c(0)))
        inline.edge(call(23, 6, v(envelope), c(0), a(args, 10), c(0), c(24)))
        first = external.declare(call(23, 5, v(envelope)), "Read the first export overflow page.")
        external.require(eq(call(21, 5, a(args, 0), v(first), a(args, 7), a(args, 10), c(0)), c(24)),
                         state, "binary_format_exception")
        check_other_record(entries, c(6), v(key), a(args, 10), state)
        present, _ = entries.branch(eq(call(39, 3, a(args, 10)), c(1)))
        writing, _ = present.branch(eq(a(args, 3), c(1)))
        writing.require(op("less", v(ids), v(capacity)), state)
        writing.edge(call(7, 4, a(args, 4), v(ids), call(39, 4, a(args, 10))))
        present.edge(g.assign(ids, op("add", v(ids), c(1))))
        entries.edge(g.assign(records, op("add", v(records), c(1))))
        entries.edge(g.assign(key, call(13, 7, a(args, 6), v(key))))
        leaves.edge(g.assign(child_index, op("add", v(child_index), c(1))))
        collecting, _ = s.branch(eq(a(args, 3), c(1)))
        collecting.require(eq(v(capacity), v(ids)), state)
        collecting.edge(call(7, 26, a(args, 4)))
        index = collecting.declare(c(1), "Reject duplicate sorted external IDs.")
        duplicates = collecting.loop(op("less", v(index), v(ids)))
        duplicates.require(eq(eq(call(7, 3, a(args, 4), op("subtract", v(index), c(1))),
                                 call(7, 3, a(args, 4), v(index))), c(0)), state, "binary_format_exception")
        duplicates.edge(g.assign(index, op("add", v(index), c(1))))
        return v(ids), s.position

    exports_function, exports_args = g.function(25, ("int64",) * 11, "int64",
               "Count or validate unique non-null external IDs in a staged public export tree.",
               validate_export_ids,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated public export root page ID.",
                                     "Nonnegative maximum number of export records to scan.",
                                     "Zero to count, one to collect and check uniqueness.",
                                     "Distinct numeric vector: empty for count or one slot per present ID.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                                     "Distinct 56-byte envelope scratch.", "Distinct 24-byte export record scratch."),
               result_intention="Number of present IDs; discard workspaces and vector on failure.",
               return_argument_intention="Number of non-null external IDs.")

    def validate_catalog_tree(block, args, with_byte_count=False, with_footprint=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct page workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(6, 9)))
        if with_byte_count:
            handles += (a(args, 10),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(op("less", c(1), a(args, 1)), state)
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        s.require(op("less", c(0), a(args, 3)), state)
        s.require(le(a(args, 3), a(args, 2)), state)
        for index in (4, 5):
            s.require(le(c(0), a(args, index)), state)
        if with_byte_count:
            s.require(le(c(0), a(args, 9)), state)
            s.require(eq(g.native_call(6, 11, a(args, 10)), c(16 if with_footprint else 8)), state)
        if with_footprint:
            s.require(le(c(0), a(args, 11)), state)
        for index in (6, 7, 8):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 6)))
        children = s.declare(call(14, 2, a(args, 6)), "Count the catalog tree's routed leaves.")
        count = s.declare(c(0), "Count validated physical records.")
        if with_byte_count:
            total = s.declare(c(0), "Bound cumulative physical record bytes.")
        if with_footprint:
            footprint = s.declare(c(0), "Bound the logical minimum leaf footprint.")
        child_index = s.declare(c(0), "Visit every catalog leaf.")
        leaves = s.loop(op("less", v(child_index), v(children)))
        child = leaves.declare(call(14, 5, a(args, 6), v(child_index)), "Read the catalog leaf page ID.")
        leaves.edge(call(18, 4, a(args, 0), v(child), a(args, 7)))
        key = leaves.declare(call(13, 7, a(args, 7), c(0)), "Find the first physical record.")
        records = leaves.loop(op("less", c(0), v(key)))
        records.require(op("less", v(count), a(args, 4)), state)
        envelope_size = records.declare(call(13, 3, a(args, 7), v(key)), "Measure its tagged envelope.")
        envelope = records.declare(g.native_call(6, 10, v(envelope_size)), "Allocate the exact envelope.")
        if with_byte_count:
            current_size = records.declare(c(0), "Retain the checked record size after cleanup.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 7), v(key), v(envelope), c(0)))
        value_size = body.declare(call(23, 4, v(envelope)), "Validate and bound the record size.")
        body.require(le(v(value_size), a(args, 5)), state)
        if with_byte_count:
            body.require(le(v(value_size), op("subtract", a(args, 9), v(total))), state)
            body.edge(g.assign(current_size, v(value_size)))
        if with_footprint:
            cost = body.declare(c(56), "Count the item and envelope overhead.")
            small, _ = body.branch(le(v(value_size), c(4008)))
            small.edge(g.assign(cost, op("add", v(cost), v(value_size))))
            body.require(le(v(cost), op("subtract", a(args, 11), v(footprint))), state)
            body.edge(g.assign(footprint, op("add", v(footprint), v(cost))))
        record = body.declare(g.native_call(6, 10, v(value_size)), "Allocate the bounded catalog record.")
        read, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        kind = read.declare(call(23, 3, v(envelope)), "Select inline or overflow reading.")
        inline, external = read.branch(eq(v(kind), c(0)))
        inline.edge(call(23, 6, v(envelope), c(0), v(record), c(0), v(value_size)))
        first = external.declare(call(23, 5, v(envelope)), "Read the first overflow page.")
        external.require(eq(call(21, 5, a(args, 0), v(first), a(args, 8), v(record), c(0)),
                            v(value_size)), state, "binary_format_exception")
        read.edge(g.call(catalog_record_function, catalog_record_args,
                         (a(args, 2), a(args, 3), v(key), v(record))))
        release.edge(g.native_call(6, 17, v(record)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (read.block, release.block)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        records.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        if with_byte_count:
            records.edge(g.assign(total, op("add", v(total), v(current_size))))
        records.edge(g.assign(count, op("add", v(count), c(1))))
        records.edge(g.assign(key, call(13, 7, a(args, 7), v(key))))
        leaves.edge(g.assign(child_index, op("add", v(child_index), c(1))))
        if with_byte_count:
            s.edge(call(9, 15, a(args, 10), c(0), v(total)))
        if with_footprint:
            s.edge(call(9, 15, a(args, 10), c(8), v(footprint)))
        return v(count), s.position

    g.function(26, ("int64",) * 9, "int64",
               "Validate bounded canonical physical records in a staged catalog tree.",
               validate_catalog_tree,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated catalog tree root page ID.",
                                     "Catalog table count, either nine or ten.", "Physical catalog table ID.",
                                     "Nonnegative maximum number of records to scan.",
                                     "Nonnegative maximum byte length of each record.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte overflow scratch."),
               result_intention="Number of validated physical records; scratch may change on failure.",
               return_argument_intention="Number of canonical records scanned.")

    g.function(27, ("int64",) * 11, "int64",
               "Validate bounded canonical catalog records and report their cumulative byte length.",
               lambda block, args: validate_catalog_tree(block, args, True),
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated catalog tree root page ID.",
                                     "Catalog table count, either nine or ten.", "Physical catalog table ID.",
                                     "Nonnegative maximum number of records to scan.",
                                     "Nonnegative maximum byte length of each record.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.",
                                     "Nonnegative cumulative byte limit for this tree.",
                                     "Distinct eight-byte output receiving validated record bytes."),
               result_intention="Number of validated records; discard scratch and byte output on failure.",
               return_argument_intention="Number of canonical records scanned.")

    validate_catalog_tree_fn, validate_catalog_tree_args = g.function(28, ("int64",) * 12, "int64",
               "Validate bounded catalog records and their reference-model leaf footprint.",
               lambda block, args: validate_catalog_tree(block, args, True, True),
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated catalog tree root page ID.",
                                     "Catalog table count, either nine or ten.", "Physical catalog table ID.",
                                     "Nonnegative maximum number of records to scan.",
                                     "Nonnegative maximum byte length of each record.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.",
                                     "Nonnegative cumulative byte limit for this tree.",
                                     "Distinct sixteen-byte output receiving record bytes and leaf footprint.",
                                     "Nonnegative maximum logical leaf footprint."),
               result_intention="Number of validated records; discard scratch and totals on failure.",
               return_argument_intention="Number of canonical records scanned.")

    def stage_integer_fields(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the node ID and distinct workspaces before encoding.")
        s.require(op("less", c(0), a(args, 2)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(4, 9)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(call(32, 1, a(args, 3), a(args, 4)))
        return g.call(inline_function, inline_args,
                      (a(args, 0), a(args, 1), a(args, 2), *(a(args, index) for index in range(4, 9)))), s.position

    stage_integer_fields_fn, stage_integer_fields_args = g.function(29, ("int64",) * 9, "int64",
               "Encode a signed integer constant and stage it in a private catalog tree.",
               stage_integer_fields,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated integer-constant tree root page ID.",
                                     "Positive node ID.", "Signed integer constant value.",
                                     "Distinct 24-byte record scratch.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct 56-byte inline envelope scratch."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds; "
                                "caller validates references and kind, reclaims overflow, and discards private set on failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_binding_fields(block, args, is_import):
        s = Steps(block)
        state = s.declare(c(0), "Check the node ID and distinct workspaces before encoding.")
        s.require(op("less", c(0), a(args, 2)), state)
        record_index = 7 if is_import else 5
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(record_index, record_index + 5)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        if is_import:
            s.edge(call(39, 5, *(a(args, index) for index in range(3, 8))))
        else:
            present, _ = s.branch(eq(a(args, 3), c(1)))
            present.require(op("less", c(0), a(args, 4)), state)
            s.edge(call(39, 1, a(args, 3), a(args, 4), a(args, 5)))
        return g.call(inline_function, inline_args,
                      (a(args, 0), a(args, 1), a(args, 2),
                       *(a(args, index) for index in range(record_index, record_index + 5)))), s.position

    g.function(30, ("int64",) * 10, "int64",
               "Encode a nullable public export and stage it in a private catalog tree.",
               lambda block, args: stage_binding_fields(block, args, False),
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated public-export tree root page ID.", "Positive node ID.",
                                     "External ID presence flag, zero or one.",
                                     "Positive external ID when present, otherwise zero.",
                                     "Distinct 24-byte record scratch.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct 56-byte inline envelope scratch."),
               result_intention="Insertion result or minus one on leaf bounds. Caller validates references "
                                "and export uniqueness, reclaims overflow and discards private set on failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    g.function(31, ("int64",) * 12, "int64",
               "Encode a library import and stage it in a private catalog tree.",
               lambda block, args: stage_binding_fields(block, args, True),
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated library-import tree root page ID.", "Positive local node ID.",
                                     "Positive library ID.", "Positive external ID.", "Source flag, zero or one.",
                                     "Zero for user libraries, positive bundle version for bundled libraries.",
                                     "Distinct 40-byte record scratch.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct 72-byte inline envelope scratch."),
               result_intention="Insertion result or minus one on leaf bounds. Caller validates references, "
                                "reclaims overflow and discards private set on failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_metadata_fields(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check distinct workspaces before encoding.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(8, 13)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(call(36, 1, *(a(args, index) for index in range(2, 9))))
        return g.call(inline_function, inline_args,
                      (a(args, 0), a(args, 1), c(1), *(a(args, index) for index in range(8, 13)))), s.position

    stage_metadata_fields_fn, stage_metadata_fields_args = g.function(32, ("int64",) * 13, "int64",
               "Encode singleton metadata and stage it in a private catalog tree.",
               stage_metadata_fields,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated metadata tree root page ID.",
                                     "Entry-node presence flag, zero or one.", "Entry ID or zero when absent.",
                                     "Language-version presence flag, zero or one.",
                                     "Signed language version or zero when absent.",
                                     "Library-ID presence flag, zero or one.",
                                     "Positive library ID or zero when absent.",
                                     "Distinct 40-byte record scratch.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct 72-byte inline envelope scratch."),
               result_intention="Insertion result or minus one on leaf bounds. Caller validates the entry reference, "
                                "reclaims overflow and discards private set on failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_constant_fields(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog version, node ID and distinct workspaces.")
        s.require(op("less", c(0), a(args, 2)), state)
        s.require(eq(op("add", eq(a(args, 12), c(9)), eq(a(args, 12), c(10))), c(1)), state)
        s.require(eq(op("add", eq(a(args, 11), c(5)), eq(a(args, 11), c(10))), c(1)), state)
        binary, _ = s.branch(eq(a(args, 11), c(10)))
        binary.require(eq(a(args, 12), c(10)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 3), *(a(args, index) for index in range(6, 11)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        text, binary = s.branch(eq(a(args, 11), c(5)))
        text.edge(call(32, 3, *(a(args, index) for index in range(3, 7))))
        binary.edge(call(32, 7, *(a(args, index) for index in range(3, 7))))
        return g.call(inline_function, inline_args,
                      (a(args, 0), a(args, 1), a(args, 2), *(a(args, index) for index in range(6, 11)))), s.position

    stage_constant_fields_fn, stage_constant_fields_args = g.function(33, ("int64",) * 13, "int64",
               "Encode text or byte constant fields and stage the inline record in a private catalog tree.",
               stage_constant_fields,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated constant tree root page ID.", "Positive node ID.",
                                     "Distinct text or byte source buffer.", "Nonnegative source offset.",
                                     "Nonnegative source byte length.", "Distinct record scratch, exactly 16 bytes "
                                     "longer than the source slice.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct envelope scratch, exactly 32 bytes longer than the record.",
                                     "Constant table ID: text 5 or bytes 10.",
                                     "Catalog table count, either nine or ten."),
               result_intention="Insertion result or minus one on leaf bounds. Caller validates the node and kind, "
                                "reclaims overflow and discards private set on failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_constant_overflow_fields(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog version and distinct workspaces.")
        s.require(eq(op("add", eq(a(args, 16), c(9)), eq(a(args, 16), c(10))), c(1)), state)
        s.require(eq(op("add", eq(a(args, 15), c(5)), eq(a(args, 15), c(10))), c(1)), state)
        binary, _ = s.branch(eq(a(args, 15), c(10)))
        binary.require(eq(a(args, 16), c(10)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 2, 4, 5, 8, 9, 10, 11, 12, 13, 14)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        text, binary = s.branch(eq(a(args, 15), c(5)))
        text.edge(call(32, 3, *(a(args, index) for index in (5, 6, 7, 8))))
        binary.edge(call(32, 7, *(a(args, index) for index in (5, 6, 7, 8))))
        return g.call(overflow_function, overflow_args,
                      tuple(a(args, index) for index in (0, 1, 2, 3, 4, 8, 9, 10, 11, 12, 13, 14))), s.position

    constant_overflow_fn, constant_overflow_args = g.function(34, ("int64",) * 17, "int64",
               "Encode text or byte constant fields and stage their overflow pages on a private write set.",
               stage_constant_overflow_fields,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.", "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct text or byte source buffer.", "Nonnegative source offset.",
                                     "Nonnegative source byte length.", "Distinct record scratch, exactly 16 bytes "
                                     "longer than the source slice.",
                                     "Distinct packed eight-byte overflow page IDs in chain order.",
                                     "Distinct 4096-byte overflow image scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 16-byte index batch scratch buffer.",
                                     "Distinct 8192-byte image batch scratch buffer.",
                                     "Constant table ID: text 5 or bytes 10.",
                                     "Catalog table count, either nine or ten."),
               result_intention="Number of staged overflow pages. Caller proves pages free and unreserved, "
                                "updates the owning record and validates references; discard private set on failure.",
               return_argument_intention="Number of staged overflow pages.")

    def stage_overflow_reference(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the key and distinct page workspaces.")
        s.require(op("less", c(0), a(args, 2)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(5, 9)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (5, 6, 7):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.edge(call(23, 2, a(args, 3), a(args, 4), a(args, 8)))
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 5)))
        child = s.declare(call(14, 3, a(args, 5), a(args, 2)), "Route the key in the supplied tree.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        attempt, clauses, clause = (g.node(K.TRY_CATCH_FINALLY), g.node(K.CATCH_LIST), g.node(K.CATCH))
        g.edge(attempt, call(13, 5, a(args, 6), a(args, 2), a(args, 8), c(0), c(32), a(args, 7)), 1, 0)
        g.edge(attempt, clauses, 1, 1)
        g.edge(attempt, c(0), 1, 2)
        g.edge(clauses, clause, 1, 0)
        g.edge(clause, BUILTINS["bounds_exception"], 2, 0)
        g.edge(clause, c(-1), 1, 1)
        inserted = s.declare(attempt, "Apply the overflow reference to the private leaf.")
        success, failed = g.node(K.BLOCK), g.node(K.BLOCK)
        g.edge(success, call(18, 5, a(args, 0), v(child), a(args, 6)), 1, 0)
        s.edge(g.branch(le(c(0), v(inserted)), success, failed))
        return v(inserted), s.position

    overflow_reference_fn, overflow_reference_args = g.function(35, ("int64",) * 9, "int64",
               "Stage an overflow reference in a caller-owned tree on a private write set.",
               stage_overflow_reference,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated tree root page ID.", "Positive physical record key.",
                                     "Positive length of the complete overflow value.",
                                     "First page ID of the caller-validated overflow chain.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct 32-byte overflow envelope scratch."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds. "
                                "Caller validates chain ownership, record contents and graph semantics, and "
                                "reclaims any old overflow chain; discard private set on failure.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_constant_overflow_linked(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the key and all byte handles before staging.")
        s.require(op("less", c(0), a(args, 18)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 2, 4, 5, 8, 9, 10, 11, 12, 13, 14, 19, 20, 21, 22)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(g.call(constant_overflow_fn, constant_overflow_args,
                      tuple(a(args, index) for index in range(17))))
        first = s.declare(call(9, 14, a(args, 9), c(0)), "Read the first validated staged overflow page.")
        length = s.declare(g.native_call(6, 11, a(args, 8)), "Measure the encoded constant record.")
        return g.call(overflow_reference_fn, overflow_reference_args,
                      (a(args, 0), a(args, 17), a(args, 18), v(length), v(first),
                       *(a(args, index) for index in range(19, 23)))), s.position

    constant_overflow_linked_fn, constant_overflow_linked_args = g.function(36, ("int64",) * 23, "int64",
               "Encode text or byte fields, stage overflow pages and link the record in a private tree.",
               stage_constant_overflow_linked,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.", "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct text or byte source buffer.", "Nonnegative source offset.",
                                     "Nonnegative source byte length.", "Distinct record scratch, exactly 16 bytes "
                                     "longer than the source slice.",
                                     "Distinct packed eight-byte overflow page IDs in chain order.",
                                     "Distinct 4096-byte overflow image scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 16-byte index batch scratch buffer.",
                                     "Distinct 8192-byte image batch scratch buffer.",
                                     "Constant table ID: text 5 or bytes 10.",
                                     "Catalog table count, either nine or ten.",
                                     "Caller-validated constant tree root page ID.", "Positive node ID.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct 32-byte overflow envelope scratch."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds. "
                                "Caller proves pages free and unreserved, validates the referenced node and kind, "
                                "and reclaims any old overflow chain. Discard the private set on every failure, "
                                "including minus one, because pages may already be staged.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def stage_node_overflow_linked(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the node ID and all byte handles before staging.")
        s.require(op("less", c(0), a(args, 19)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 2, 4, 7, 10, 11, 12, 13, 14, 15, 16, 20, 21, 22, 23)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(g.call(node_overflow_fn, node_overflow_args,
                      tuple(a(args, index) for index in range(18))))
        first = s.declare(call(9, 14, a(args, 11), c(0)), "Read the first validated staged overflow page.")
        length = s.declare(g.native_call(6, 11, a(args, 10)), "Measure the encoded node record.")
        return g.call(overflow_reference_fn, overflow_reference_args,
                      (a(args, 0), a(args, 18), a(args, 19), v(length), v(first),
                       *(a(args, index) for index in range(20, 24)))), s.position

    node_overflow_linked_fn, node_overflow_linked_args = g.function(37, ("int64",) * 24, "int64",
               "Encode node fields, stage overflow pages and link the record in a private tree.",
               stage_node_overflow_linked,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.", "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.", "Signed node kind.",
                                     "Activation flag, zero or one.", "Distinct UTF-8 intention source buffer.",
                                     "Nonnegative source offset.", "Nonnegative source byte length.",
                                     "Distinct record scratch, exactly 32 bytes longer than the intention.",
                                     "Distinct packed eight-byte overflow page IDs in chain order.",
                                     "Distinct 4096-byte overflow image scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 16-byte index batch scratch buffer.",
                                     "Distinct 8192-byte image batch scratch buffer.",
                                     "Catalog table count, either nine or ten.",
                                     "Caller-validated node tree root page ID.", "Positive node ID.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct 32-byte overflow envelope scratch."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds. "
                                "Caller proves pages free and unreserved, validates graph references and "
                                "reclaims any old overflow chain. Discard the private set on every failure, "
                                "including minus one, because pages may already be staged.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def choose_split_pivot(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, key, value size and scratch.")
        s.require(op("less", c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 3)), state)
        s.require(le(a(args, 3), c(4064)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 4), a(args, 5))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (4, 5):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 4)))
        child = s.declare(call(14, 3, a(args, 4), a(args, 2)), "Route to the target leaf.")
        children = s.declare(call(14, 2, a(args, 4)), "Count rooted leaf routes.")
        index = s.declare(c(0), "Locate the routed leaf.")
        search = s.loop(op("less", v(index), v(children)))
        found, _ = search.branch(eq(call(14, 5, a(args, 4), v(index)), v(child)))
        found.edge(g.assign(children, v(index)))
        missing, _ = search.branch(eq(eq(call(14, 5, a(args, 4), v(index)), v(child)), c(0)))
        missing.edge(g.assign(index, op("add", v(index), c(1))))
        lower = s.declare(c(0), "Use zero below the first route.")
        later, _ = s.branch(op("less", c(0), v(index)))
        later.edge(g.assign(lower, call(14, 4, a(args, 4), op("subtract", v(index), c(1)))))
        upper = s.declare(call(14, 4, a(args, 4), v(index)), "Read the inclusive route upper bound.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        cursor = s.declare(call(13, 7, a(args, 5), c(0)), "Locate any existing target record.")
        extra = s.declare(op("add", c(24), a(args, 3)), "Count an inserted envelope and leaf entry.")
        records = s.loop(op("less", c(0), v(cursor)))
        same, _ = records.branch(eq(v(cursor), a(args, 2)))
        old = same.declare(call(13, 3, a(args, 5), v(cursor)), "Measure the current envelope.")
        same.edge(g.assign(extra, c(0)))
        grows, _ = same.branch(op("less", v(old), a(args, 3)))
        grows.edge(g.assign(extra, op("add", c(8), a(args, 3))))
        records.edge(g.assign(cursor, call(13, 7, a(args, 5), v(cursor))))
        best = s.declare(c(0), "Retain the lowest pivot among the best balanced choices.")
        best_size = s.declare(c(0), "Retain its largest resulting leaf size.")

        def evaluate(parent, candidate):
            candidate_value = parent.declare(candidate, "Retain the candidate split key.")
            candidate = v(candidate_value)
            in_range, _ = parent.branch(op("multiply", op("less", v(lower), candidate),
                                         op("less", candidate, v(upper))))
            left = in_range.declare(c(32), "Count the prospective left leaf.")
            right = in_range.declare(c(32), "Count the prospective right leaf.")
            item = in_range.declare(call(13, 7, a(args, 5), c(0)), "Visit every existing entry.")
            entries = in_range.loop(op("less", c(0), v(item)))
            cost = entries.declare(op("add", c(24), call(13, 3, a(args, 5), v(item))),
                                   "Count the entry and envelope.")
            on_left, on_right = entries.branch(le(v(item), candidate))
            on_left.edge(g.assign(left, op("add", v(left), v(cost))))
            on_right.edge(g.assign(right, op("add", v(right), v(cost))))
            entries.edge(g.assign(item, call(13, 7, a(args, 5), v(item))))
            on_left, on_right = in_range.branch(le(a(args, 2), candidate))
            on_left.edge(g.assign(left, op("add", v(left), v(extra))))
            on_right.edge(g.assign(right, op("add", v(right), v(extra))))
            fits, _ = in_range.branch(op("multiply", le(v(left), c(4096)), le(v(right), c(4096))))
            largest = fits.declare(v(left), "Measure the larger leaf.")
            right_larger, _ = fits.branch(op("less", v(largest), v(right)))
            right_larger.edge(g.assign(largest, v(right)))
            better = op("add", eq(v(best), c(0)),
                        op("add", op("less", v(largest), v(best_size)),
                           op("multiply", eq(v(largest), v(best_size)), op("less", candidate, v(best)))))
            chosen, _ = fits.branch(op("less", c(0), better))
            chosen.edge(g.assign(best, candidate))
            chosen.edge(g.assign(best_size, v(largest)))

        evaluate(s, op("add", v(lower), c(1)))
        evaluate(s, a(args, 2))
        s.edge(g.assign(cursor, call(13, 7, a(args, 5), c(0))))
        candidates = s.loop(op("less", c(0), v(cursor)))
        evaluate(candidates, v(cursor))
        candidates.edge(g.assign(cursor, call(13, 7, a(args, 5), v(cursor))))
        return v(best), s.position

    g.function(38, ("int64",) * 6, "int64",
               "Choose a size-balanced split pivot for a caller-validated staged tree.",
               choose_split_pivot,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated tree root page ID.", "Positive target record key.",
                                     "Nonnegative new envelope size at most 4064 bytes.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch."),
               result_intention="Lowest pivot minimizing the larger fitted leaf, or zero when no pivot fits. "
                                "Caller validates ownership, chooses and reserves the new page, and stages the split.",
               return_argument_intention="Fitting split pivot, or zero when none exists.")

    def adjacent_leaf_merged_size(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct page workspaces.")
        s.require(le(c(0), a(args, 2)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 3), a(args, 4))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (3, 4):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 3)))
        count = s.declare(call(14, 2, a(args, 3)), "Count the caller-validated routes.")
        s.require(op("less", a(args, 2), op("subtract", v(count), c(1))), state)
        combined = s.declare(c(32), "Count the merged page header.")
        offset = s.declare(c(0), "Visit the left and right leaf.")
        leaves = s.loop(op("less", v(offset), c(2)))
        page = leaves.declare(call(14, 5, a(args, 3), op("add", a(args, 2), v(offset))),
                              "Read the adjacent leaf page ID.")
        leaves.edge(call(18, 4, a(args, 0), v(page), a(args, 4)))
        key = leaves.declare(call(13, 7, a(args, 4), c(0)), "Visit each live leaf entry.")
        records = leaves.loop(op("less", c(0), v(key)))
        records.edge(g.assign(combined, op("add", v(combined),
                                           op("add", c(24), call(13, 3, a(args, 4), v(key))))))
        records.edge(g.assign(key, call(13, 7, a(args, 4), v(key))))
        leaves.edge(g.assign(offset, op("add", v(offset), c(1))))
        return v(combined), s.position

    adjacent_size_fn, adjacent_size_args = g.function(39, ("int64",) * 5, "int64",
               "Measure the compacted size of two adjacent caller-validated rooted leaves.",
               adjacent_leaf_merged_size,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated tree root page ID.",
                                     "Zero-based index of the left leaf with a right neighbor.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch."),
               result_intention="Compacted byte count; caller establishes ownership and performs any merge.",
               return_argument_intention="Compacted adjacent-leaf byte count.")

    def route_index(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the routing page and positive key.")
        s.require(op("less", c(0), a(args, 1)), state)
        child = s.declare(call(14, 3, a(args, 0), a(args, 1)), "Route to the child page.")
        count = s.declare(call(14, 2, a(args, 0)), "Count routes in the validated page.")
        index = s.declare(c(0), "Find the routed child's index.")
        found = s.declare(c(-1), "Retain the matching zero-based index.")
        search = s.loop(op("multiply", op("less", v(index), v(count)), eq(v(found), c(-1))))
        match, _ = search.branch(eq(call(14, 5, a(args, 0), v(index)), v(child)))
        match.edge(g.assign(found, v(index)))
        search.edge(g.assign(index, op("add", v(index), c(1))))
        s.require(le(c(0), v(found)), state)
        return v(found), s.position

    route_index_fn, route_index_args = g.function(40, ("int64",) * 2, "int64",
               "Find the zero-based route index for a positive key in a routing page.",
               route_index,
               parameter_intentions=("Live 4096-byte routing page; unchanged by this call.", "Positive key."),
               result_intention="Validated zero-based route index.",
               return_argument_intention="Route index for the key.")

    def split_rooted_leaf(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the pivot and distinct byte workspaces.")
        s.require(op("less", c(0), a(args, 2)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 8)))
        index = s.declare(g.call(route_index_fn, route_index_args, (a(args, 8), a(args, 2))),
                          "Locate the routed leaf.")
        child = s.declare(call(14, 5, a(args, 8), v(index)), "Read its page ID.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
        s.edge(call(13, 11, a(args, 9), a(args, 10), a(args, 11), a(args, 2)))
        s.edge(call(14, 6, a(args, 8), v(index), a(args, 2), a(args, 3)))
        s.edge(call(64, 1, *(a(args, i) for i in (0, 4, 5, 6, 7, 3, 11, 12, 13, 14, 15))))
        s.edge(call(18, 5, a(args, 0), v(child), a(args, 10)))
        s.edge(call(18, 5, a(args, 0), a(args, 1), a(args, 8)))
        return a(args, 3), s.position

    g.function(41, ("int64",) * 16, "int64",
               "Split a routed leaf and stage the supplied new leaf on a private write set.",
               split_rooted_leaf,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated tree root page ID.", "Positive split pivot.",
                                     "Caller-supplied free and unreserved new leaf page ID.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.", "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte left leaf scratch.", "Distinct 4096-byte right leaf scratch.",
                                     "Distinct 4096-byte bitmap scratch.", "Distinct 4096-byte target scratch.",
                                     "Distinct 16-byte index batch scratch.",
                                     "Distinct 8192-byte image batch scratch."),
               result_intention="Staged new leaf page ID. Caller proves ownership, checks the final view, "
                                "and discards the private set on failure; no graph validation or commit.",
               return_argument_intention="The staged new leaf page ID.")

    def merge_rooted_leaves(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the index and distinct byte workspaces.")
        s.require(le(c(0), a(args, 2)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 7)))
        count = s.declare(call(14, 2, a(args, 7)), "Count rooted leaf routes.")
        s.require(op("less", a(args, 2), op("subtract", v(count), c(1))), state)
        left_id = s.declare(call(14, 5, a(args, 7), a(args, 2)), "Read the left page ID.")
        right_id = s.declare(call(14, 5, a(args, 7), op("add", a(args, 2), c(1))), "Read the right page ID.")
        s.edge(call(18, 4, a(args, 0), v(left_id), a(args, 8)))
        s.edge(call(18, 4, a(args, 0), v(right_id), a(args, 9)))
        s.edge(call(13, 12, a(args, 8), a(args, 9), a(args, 10)))
        s.edge(call(14, 7, a(args, 7), a(args, 2)))
        s.edge(call(18, 6, a(args, 0), v(right_id)))
        s.edge(call(64, 3, *(a(args, i) for i in (0, 3, 4, 5, 6)), v(right_id),
                    *(a(args, i) for i in (11, 12, 13, 14))))
        s.edge(call(18, 5, a(args, 0), v(left_id), a(args, 10)))
        s.edge(call(18, 5, a(args, 0), a(args, 1), a(args, 7)))
        return v(right_id), s.position

    merge_rooted_fn, merge_rooted_args = g.function(42, ("int64",) * 15, "int64",
               "Merge adjacent rooted leaves and release the right page on a private write set.",
               merge_rooted_leaves,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated tree root page ID.",
                                     "Zero-based left leaf index with a right neighbor.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.", "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte left leaf scratch.",
                                     "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte merged leaf scratch.",
                                     "Distinct 4096-byte bitmap scratch.", "Distinct 4096-byte target scratch.",
                                     "Distinct eight-byte index batch scratch.",
                                     "Distinct 4096-byte image batch scratch."),
               result_intention="Released right leaf page ID. Caller proves ownership, validates the final view "
                                "and graph semantics, and discards the private set on failure; no commit.",
               return_argument_intention="The released right leaf page ID.")

    def find_mergeable_pair(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, scan bounds and distinct workspaces.")
        s.require(le(c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 3)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 4), a(args, 5), a(args, 6))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index, size in ((4, 4096), (5, 4096), (6, 16)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 4)))
        count = s.declare(call(14, 2, a(args, 4)), "Count rooted leaf routes.")
        s.require(op("less", a(args, 2), v(count)), state)
        index = s.declare(a(args, 2), "Track the first unexamined left leaf.")
        checked = s.declare(c(0), "Bound examined adjacent pairs.")
        found = s.declare(c(0), "Stop at the first fitting pair.")
        loop = s.loop(op("multiply", op("less", v(checked), a(args, 3)),
                         op("multiply", op("less", v(index), op("subtract", v(count), c(1))),
                            eq(v(found), c(0)))))
        combined = loop.declare(g.call(adjacent_size_fn, adjacent_size_args,
                                       (a(args, 0), a(args, 1), v(index), a(args, 4), a(args, 5))),
                                "Measure the candidate pair.")
        fits, too_large = loop.branch(le(v(combined), c(4096)))
        fits.edge(g.assign(found, c(1)))
        too_large.edge(g.assign(index, op("add", v(index), c(1))))
        loop.edge(g.assign(checked, op("add", v(checked), c(1))))
        s.edge(call(9, 15, a(args, 6), c(0), v(index)))
        s.edge(call(9, 15, a(args, 6), c(8), v(checked)))
        return v(found), s.position

    find_pair_fn, find_pair_args = g.function(43, ("int64",) * 7, "int64",
               "Find the first mergeable adjacent leaf pair within a bounded stable rooted view.",
               find_mergeable_pair,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated tree root page ID.", "Zero-based starting leaf index.",
                                     "Nonnegative maximum adjacent pairs to examine.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 16-byte output for resulting index and pairs examined."),
               result_intention="One when the returned index is mergeable, zero otherwise. "
                                "Caller establishes ownership and performs the merge; discard output on error.",
               return_argument_intention="Whether a mergeable pair was found.")

    def compact_rooted_leaves(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller-owned workspaces.")
        for index in (2, 3, 4, 5):
            s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (6, 7, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 20)), c(16)), state)
        released_size = s.declare(g.native_call(6, 11, a(args, 19)), "Measure released-page capacity.")
        s.require(eq(op("remainder", v(released_size), c(8)), c(0)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 5)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 10)))
        children = s.declare(call(14, 2, a(args, 10)), "Count rooted leaf routes.")
        s.require(op("less", a(args, 2), v(children)), state)
        possible = s.declare(op("subtract", v(children), c(1)), "Bound the number of possible releases.")
        for limit in (3, 4):
            smaller, _ = s.branch(op("less", a(args, limit), v(possible)))
            smaller.edge(g.assign(possible, a(args, limit)))
        s.require(le(v(possible), op("divide", v(released_size), c(8))), state)
        index = s.declare(a(args, 2), "Track the first unexamined left leaf.")
        checked = s.declare(c(0), "Count examined adjacent pairs.")
        merged_count = s.declare(c(0), "Count successfully merged leaves.")
        active = s.declare(c(1), "Stop when no mergeable pair remains.")
        loop = s.loop(op("multiply", op("less", v(checked), a(args, 3)),
                         op("multiply", op("less", v(merged_count), a(args, 4)), v(active))))
        found = loop.declare(g.call(find_pair_fn, find_pair_args,
                                    (a(args, 0), a(args, 1), v(index), op("subtract", a(args, 3), v(checked)),
                                     a(args, 10), a(args, 11), a(args, 18))),
                             "Find the next bounded mergeable pair.")
        loop.edge(g.assign(index, call(9, 14, a(args, 18), c(0))))
        loop.edge(g.assign(checked, op("add", v(checked), call(9, 14, a(args, 18), c(8)))))
        yes, no = loop.branch(eq(v(found), c(1)))
        released = yes.declare(g.call(merge_rooted_fn, merge_rooted_args,
                                      (a(args, 0), a(args, 1), v(index),
                                       *(a(args, i) for i in (6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17)))),
                               "Merge the pair and release the right leaf.")
        yes.edge(call(9, 15, a(args, 19), op("multiply", v(merged_count), c(8)), v(released)))
        yes.edge(g.assign(merged_count, op("add", v(merged_count), c(1))))
        yes.require(le(call(18, 3, a(args, 0)), a(args, 5)), state)
        no.edge(g.assign(active, c(0)))
        s.edge(call(9, 15, a(args, 20), c(0), v(index)))
        s.edge(call(9, 15, a(args, 20), c(8), v(checked)))
        return v(merged_count), s.position

    g.function(44, ("int64",) * 21, "int64",
               "Compact bounded adjacent leaves on a disposable private write set.",
               compact_rooted_leaves,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated tree root page ID.", "Zero-based starting leaf index.",
                                     "Nonnegative maximum adjacent pairs to examine.",
                                     "Nonnegative maximum leaf merges.", "Nonnegative maximum staged pages.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.", "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte left leaf scratch.",
                                     "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte merged leaf scratch.",
                                     "Distinct 4096-byte bitmap scratch.", "Distinct 4096-byte target scratch.",
                                     "Distinct eight-byte index batch scratch.",
                                     "Distinct 4096-byte image batch scratch.", "Distinct 16-byte selection scratch.",
                                     "Distinct packed released-page output with capacity for possible merges.",
                                     "Distinct 16-byte output for resulting index and pairs examined."),
               result_intention="Number of merged leaves. Caller validates ownership before and after the call "
                                "and graph semantics; discard private set and outputs on any failure. No commit.",
               return_argument_intention="Number of merged leaves.")

    def scan_all_edge_trees(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct outputs.")
        s.require(le(c(0), a(args, 4)), state)
        s.require(op("less", c(0), op("add", eq(a(args, 5), c(0)), eq(a(args, 5), c(1)))), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(6, 14)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        count = s.declare(c(0), "Accumulate the bounded number of scanned edges.")
        for root, table in ((1, 3), (2, 8), (3, 9)):
            offset = s.declare(c(0), "Use the accumulated offset only when collecting.")
            collecting, _ = s.branch(eq(a(args, 5), c(1)))
            collecting.edge(g.assign(offset, v(count)))
            found = s.declare(g.call(scan_function, scan_args,
                (a(args, 0), a(args, root), c(table), op("subtract", a(args, 4), v(count)),
                 a(args, 5), v(offset), a(args, 6),
                 *(a(args, index) for index in range(8, 14)))),
                "Scan one physical signed-edge partition.")
            s.edge(g.assign(count, op("add", v(count), v(found))))
        collect, counting = s.branch(eq(a(args, 5), c(1)))
        collect.require(eq(g.call(extract_function, extract_args, (a(args, 6), a(args, 7), a(args, 13))),
                           v(count)), state)
        counting.require(eq(g.native_call(6, 11, a(args, 7)), c(0)), state)
        return v(count), s.position

    all_edges_function, all_edges_args = g.function(19, ("int64",) * 14, "int64",
               "Count or collect all staged signed-edge partitions and extract primary index rows.",
               scan_all_edge_trees,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated positive-edge root page ID.",
                                     "Caller-validated negative-edge root page ID.",
                                     "Caller-validated special-edge root page ID.",
                                     "Nonnegative maximum total number of scanned records.",
                                     "Zero to count, one to collect and extract.",
                                     "Distinct empty count-mode buffer or exact 72-byte-per-edge physical output.",
                                     "Distinct empty count-mode buffer or exact 40-byte-per-edge primary output.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                                     "Distinct 88-byte envelope scratch.", "Distinct 56-byte edge-record scratch."),
               result_intention="Number of validated edges; discard outputs and scratch on failure.",
               return_argument_intention="Number of physical edges scanned.")
    for operation, count in ((4, 2), (2, 1), (5, 2)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call source library 70:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 70,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[70, operation] = function, definitions

    def validate_catalog_trees(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog limits and distinct caller workspaces.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (3, 4, 5, 6):
            s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the stable cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in range(7, 12)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (10, 11):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(16)), state)
        table = s.declare(c(1), "Visit each required physical table in order.")
        count = s.declare(c(0), "Count records across all tables.")
        total = s.declare(c(0), "Count record bytes across all tables.")
        loop = s.loop(le(v(table), a(args, 2)))
        root = loop.declare(call(70, 4, a(args, 1), v(table)), "Locate the checked table root.")
        found = loop.declare(g.call(validate_catalog_tree_fn, validate_catalog_tree_args,
                                    (a(args, 0), v(root), a(args, 2), v(table),
                                     op("subtract", a(args, 3), v(count)), a(args, 4),
                                     a(args, 7), a(args, 8), a(args, 9),
                                     op("subtract", a(args, 5), v(total)), a(args, 10), a(args, 6))),
                             "Validate one table under the remaining global budgets.")
        loop.edge(g.assign(count, op("add", v(count), v(found))))
        loop.edge(g.assign(total, op("add", v(total), call(9, 14, a(args, 10), c(0)))))
        loop.edge(g.assign(table, op("add", v(table), c(1))))
        s.edge(call(9, 15, a(args, 11), c(0), v(total)))
        s.edge(call(9, 15, a(args, 11), c(8), v(count)))
        return v(count), s.position

    catalog_trees_function, catalog_trees_args = g.function(45, ("int64",) * 12, "int64",
               "Validate bounded canonical records across all physical catalog tables.",
               validate_catalog_trees,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page containing all required tables.",
                                     "Catalog table count, either nine or ten.",
                                     "Nonnegative maximum total records.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum total record bytes.",
                                     "Nonnegative per-tree maximum logical leaf footprint.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.",
                                     "Distinct 16-byte per-tree totals scratch.",
                                     "Distinct 16-byte output receiving total bytes and records."),
               result_intention="Number of validated records; discard scratch and outputs on failure. "
                                "Caller validates ownership, complete table mapping and graph semantics.",
               return_argument_intention="Number of canonical records scanned.")

    def create_integer_node(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct workspaces.")
        s.require(eq(eq(a(args, 1), a(args, 2)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 5), *(a(args, i) for i in range(10, 17)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        node = s.declare(g.call(stage_node_fields_fn, stage_node_fields_args,
                                (a(args, 0), a(args, 1), a(args, 3), c(int(K.INTEGER_CONSTANT)),
                                 a(args, 4), a(args, 5), a(args, 6), a(args, 7), a(args, 10),
                                 a(args, 12), a(args, 13), a(args, 14), a(args, 15), a(args, 9))),
                         "Stage a new inline integer node.")
        s.require(eq(v(node), c(1)), state)
        integer = s.declare(g.call(stage_integer_fields_fn, stage_integer_fields_args,
                                   (a(args, 0), a(args, 2), a(args, 3), a(args, 8), a(args, 11),
                                    a(args, 12), a(args, 13), a(args, 14), a(args, 16))),
                            "Stage the new node's integer constant.")
        s.require(eq(v(integer), c(1)), state)
        return c(1), s.position

    integer_node_function, integer_node_args = g.function(46, ("int64",) * 17, "int64",
               "Create a new inline integer constant node on a disposable private write set.",
               create_integer_node,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated node tree root page ID.",
                                     "Caller-validated integer-constant tree root page ID.",
                                     "Positive new node ID.", "Activation flag, zero or one.",
                                     "Distinct UTF-8 intention source buffer.",
                                     "Nonnegative source offset.", "Nonnegative UTF-8 byte length.",
                                     "Signed integer value.", "Catalog table count, either nine or ten.",
                                     "Distinct node-record scratch, 32 bytes longer than the intention.",
                                     "Distinct 24-byte integer-record scratch.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct node-envelope scratch, 32 bytes longer than the node record.",
                                     "Distinct 56-byte integer-envelope scratch."),
               result_intention="One on success. Caller validates ownership, budgets and final graph semantics; "
                                "discard the private set and scratch on any failure. No split or commit.",
               return_argument_intention="One when both records were inserted.")

    def create_constant_node(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog, roots and distinct workspaces.")
        s.require(eq(eq(a(args, 1), a(args, 2)), c(0)), state)
        s.require(eq(op("add", eq(a(args, 11), c(5)), eq(a(args, 11), c(10))), c(1)), state)
        s.require(eq(op("add", eq(a(args, 12), c(9)), eq(a(args, 12), c(10))), c(1)), state)
        kind = s.declare(c(int(K.TEXT_CONSTANT)), "Select the node kind matching the constant table.")
        binary, _ = s.branch(eq(a(args, 11), c(10)))
        binary.require(eq(a(args, 12), c(10)), state)
        binary.edge(g.assign(kind, c(int(K.BYTES_CONSTANT))))
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 5), a(args, 8), *(a(args, i) for i in range(13, 20)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        node = s.declare(g.call(stage_node_fields_fn, stage_node_fields_args,
                                (a(args, 0), a(args, 1), a(args, 3), v(kind),
                                 a(args, 4), a(args, 5), a(args, 6), a(args, 7), a(args, 13),
                                 a(args, 15), a(args, 16), a(args, 17), a(args, 18), a(args, 12))),
                         "Stage a new inline constant node.")
        s.require(eq(v(node), c(1)), state)
        constant = s.declare(g.call(stage_constant_fields_fn, stage_constant_fields_args,
                                    (a(args, 0), a(args, 2), a(args, 3), a(args, 8), a(args, 9), a(args, 10),
                                     a(args, 14), a(args, 15), a(args, 16), a(args, 17), a(args, 19),
                                     a(args, 11), a(args, 12))),
                             "Stage the new node's text or byte constant.")
        s.require(eq(v(constant), c(1)), state)
        return c(1), s.position

    constant_node_function, constant_node_args = g.function(47, ("int64",) * 20, "int64",
               "Create a new inline text or byte constant node on a disposable private write set.",
               create_constant_node,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated node tree root page ID.",
                                     "Caller-validated constant tree root page ID.", "Positive new node ID.",
                                     "Activation flag, zero or one.", "Distinct UTF-8 intention buffer.",
                                     "Nonnegative intention offset.", "Nonnegative UTF-8 intention byte length.",
                                     "Distinct text or byte value buffer.", "Nonnegative value offset.",
                                     "Nonnegative value byte length.", "Constant table: text 5 or bytes 10.",
                                     "Catalog table count, either nine or ten.",
                                     "Distinct node-record scratch, 32 bytes longer than intention.",
                                     "Distinct constant-record scratch, 16 bytes longer than value.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct node-envelope scratch, 32 bytes longer than its record.",
                                     "Distinct constant-envelope scratch, 32 bytes longer than its record."),
               result_intention="One on success. Caller validates ownership, budgets and final graph semantics; "
                                "discard the private set and scratch on any failure. No split or commit.",
               return_argument_intention="One when both records were inserted.")

    def create_edges(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct workspaces.")
        for index in (1, 2, 3):
            s.require(op("less", c(1), a(args, index)), state)
            for other in range(index + 1, 4):
                s.require(eq(eq(a(args, index), a(args, other)), c(0)), state)
        for index in (5, 6):
            s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 4), *(a(args, i) for i in range(7, 12)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 4)), "Measure packed physical edge records.")
        s.require(eq(op("remainder", v(length), c(72)), c(0)), state)
        count = s.declare(op("divide", v(length), c(72)), "Count bounded edge records.")
        s.require(le(v(count), a(args, 5)), state)
        s.require(eq(g.native_call(6, 11, a(args, 7)), c(56)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        index = s.declare(c(0), "Stage each supplied edge in order.")
        loop = s.loop(op("less", v(index), v(count)))
        offset = loop.declare(op("multiply", v(index), c(72)), "Locate the physical record.")
        table = loop.declare(call(9, 14, a(args, 4), v(offset)), "Read the physical edge table.")
        key = loop.declare(call(9, 14, a(args, 4), op("add", v(offset), c(8))), "Read the physical key.")
        root = loop.declare(a(args, 1), "Select the supplied root for this edge.")
        negative, _ = loop.branch(eq(v(table), c(8)))
        negative.edge(g.assign(root, a(args, 2)))
        special, _ = loop.branch(eq(v(table), c(9)))
        special.edge(g.assign(root, a(args, 3)))
        loop.edge(g.native_call(6, 15, a(args, 4), op("add", v(offset), c(16)), a(args, 7), c(0), c(56)))
        inserted = loop.declare(g.call(stage_edge_fn, stage_edge_args,
                                       (a(args, 0), v(root), v(key), a(args, 7),
                                        a(args, 8), a(args, 9), a(args, 10), a(args, 11), v(table))),
                                "Validate and insert one new edge.")
        loop.require(eq(v(inserted), c(1)), state)
        loop.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    create_edges_fn, create_edges_args = g.function(48, ("int64",) * 12, "int64",
               "Stage bounded new physical edge records on a disposable private write set.",
               create_edges,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated positive-edge root page ID.",
                                     "Caller-validated negative-edge root page ID.",
                                     "Caller-validated special-edge root page ID.",
                                     "Distinct packed records: eight-byte table, eight-byte key and 56-byte edge.",
                                     "Nonnegative maximum number of edges.", "Nonnegative maximum staged pages.",
                                     "Distinct 56-byte record scratch.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct 88-byte inline envelope scratch."),
               result_intention="Number of inserted edges; caller validates ownership, graph semantics and indexes. "
                                "Discard the private set and scratch on failure. No split or commit.",
               return_argument_intention="Number of inserted edges.")

    def create_node_records(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct workspaces.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (4, 5, 6):
            s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), *(a(args, i) for i in range(7, 10)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (1, 7, 8, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the packed record stream.")
        offset = s.declare(c(0), "Track the next packed header.")
        count = s.declare(c(0), "Count staged records.")
        loop = s.loop(op("less", v(offset), v(length)))
        loop.require(op("less", v(count), a(args, 4)), state)
        loop.require(le(c(24), op("subtract", v(length), v(offset))), state)
        table = loop.declare(call(9, 14, a(args, 3), v(offset)), "Read the physical table.")
        key = loop.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read the positive key.")
        size = loop.declare(call(9, 14, a(args, 3), op("add", v(offset), c(16))), "Read the record length.")
        loop.edge(g.assign(offset, op("add", v(offset), c(24))))
        allowed = op("add", op("add", eq(v(table), c(2)), eq(v(table), c(4))),
                     op("add", eq(v(table), c(5)), eq(v(table), c(10))))
        loop.require(eq(allowed, c(1)), state)
        loop.require(le(c(0), v(size)), state)
        loop.require(le(v(size), op("subtract", v(length), v(offset))), state)
        loop.require(le(v(size), a(args, 5)), state)
        loop.require(le(v(size), c(4008)), state)
        record = loop.declare(g.native_call(6, 10, v(size)), "Allocate the exact encoded record.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 3), v(offset), v(record), c(0), v(size)))
        body.edge(g.call(catalog_record_function, catalog_record_args,
                         (a(args, 2), v(table), v(key), v(record))))
        envelope = body.declare(g.native_call(6, 10, op("add", v(size), c(32))),
                                "Allocate its exact inline envelope.")
        stage, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        root = stage.declare(call(70, 4, a(args, 1), v(table)), "Locate the caller-validated table root.")
        inserted = stage.declare(g.call(inline_function, inline_args,
                                        (a(args, 0), v(root), v(key), v(record),
                                         a(args, 7), a(args, 8), a(args, 9), v(envelope))),
                                 "Stage one new validated inline record.")
        stage.require(eq(v(inserted), c(1)), state)
        stage.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        release.edge(g.native_call(6, 17, v(envelope)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (stage.block, release.block)))
        cleanup.edge(g.native_call(6, 17, v(record)))
        loop.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (body.block, cleanup.block)))
        loop.edge(g.assign(offset, op("add", v(offset), v(size))))
        loop.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    create_node_records_fn, create_node_records_args = g.function(49, ("int64",) * 10, "int64",
               "Stage bounded new inline node and constant records on a disposable private write set.",
               create_node_records,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Distinct packed records: eight-byte table, key and length, followed by bytes.",
                                     "Nonnegative maximum record count.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace."),
               result_intention="Number of inserted records; caller validates ownership and graph semantics. "
                                "Discard the private set and scratch on failure. No split or commit.",
               return_argument_intention="Number of inserted records.")

    def create_graph_records(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 4),
                   *(a(args, i) for i in range(9, 14)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        nodes = s.declare(g.call(create_node_records_fn, create_node_records_args,
                                 (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 5),
                                  a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11))),
                          "Stage bounded node and constant records.")
        positive = s.declare(call(70, 4, a(args, 1), c(3)), "Locate the positive-edge root.")
        negative = s.declare(call(70, 4, a(args, 1), c(8)), "Locate the negative-edge root.")
        special = s.declare(call(70, 4, a(args, 1), c(9)), "Locate the special-edge root.")
        edges = s.declare(g.call(create_edges_fn, create_edges_args,
                                 (a(args, 0), v(positive), v(negative), v(special), a(args, 4),
                                  a(args, 6), a(args, 8), a(args, 12), a(args, 9),
                                  a(args, 10), a(args, 11), a(args, 13))),
                          "Stage bounded physical edge records.")
        s.require(le(v(nodes), op("subtract", c(2**63 - 1), v(edges))), state)
        return op("add", v(nodes), v(edges)), s.position

    g.function(50, ("int64",) * 14, "int64",
               "Stage bounded node and edge record batches on a disposable private write set.",
               create_graph_records,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Distinct packed variable-length node and constant record stream.",
                                     "Distinct packed 72-byte physical edge record stream.",
                                     "Nonnegative maximum node and constant records.",
                                     "Nonnegative maximum edge records.",
                                     "Nonnegative maximum node or constant record bytes.",
                                     "Nonnegative maximum staged pages.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.",
                                     "Distinct 56-byte edge-record scratch.",
                                     "Distinct 88-byte inline edge-envelope scratch."),
               result_intention="Total inserted records; caller validates ownership, complete roots, "
                                "graph semantics and indexes. Discard the private set and scratch on failure. "
                                "No split or commit.",
               return_argument_intention="Total node, constant and edge records staged.")

    def validate_node_keyed_trees(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog and distinct stable-view workspaces.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        s.require(le(c(0), a(args, 3)), state)
        s.require(le(c(0), a(args, 4)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in range(5, 10)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        node_root = s.declare(call(70, 4, a(args, 1), c(2)), "Locate the node tree.")
        for table, kind in ((4, K.INTEGER_CONSTANT), (5, K.TEXT_CONSTANT), (6, None), (7, None)):
            root = s.declare(call(70, 4, a(args, 1), c(table)), f"Locate reference table {table}.")
            if kind is None:
                s.edge(g.call(reference_function, reference_args,
                              (a(args, 0), v(node_root), v(root), a(args, 3),
                               *(a(args, i) for i in range(5, 9)))))
            else:
                s.edge(g.call(kind_function, kind_args,
                              (a(args, 0), v(node_root), v(root), a(args, 3), a(args, 4), c(int(kind)),
                               *(a(args, i) for i in range(5, 10)))))
        binary, _ = s.branch(eq(a(args, 2), c(10)))
        root = binary.declare(call(70, 4, a(args, 1), c(10)), "Locate the byte-constant tree.")
        binary.edge(g.call(kind_function, kind_args,
                           (a(args, 0), v(node_root), v(root), a(args, 3), a(args, 4),
                            c(int(K.BYTES_CONSTANT)), *(a(args, i) for i in range(5, 10)))))
        return c(1), s.position

    node_keyed_function, node_keyed_args = g.function(51, ("int64",) * 10, "int64",
               "Validate bounded node-keyed catalog references and constant kinds.",
               validate_node_keyed_trees,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Nonnegative maximum records per reference tree.",
                                     "Nonnegative maximum referenced node record bytes.",
                                     "Distinct 4096-byte node-root scratch.",
                                     "Distinct 4096-byte node-leaf scratch.",
                                     "Distinct 4096-byte reference-root scratch.",
                                     "Distinct 4096-byte reference-leaf scratch.",
                                     "Distinct 4096-byte overflow scratch."),
               result_intention="One on success. Caller validates ownership, canonical records, metadata, "
                                "edge semantics and indexes separately. Scratch may change on failure.",
               return_argument_intention="One when all node-keyed trees pass.")

    def validate_graph_edges(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in range(3, 12)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        node = s.declare(call(70, 4, a(args, 1), c(2)), "Locate the node tree.")
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), f"Locate edge table {table}.")
                 for table in (3, 8, 9)]
        count = s.declare(g.call(all_edges_function, all_edges_args,
                                 (a(args, 0), *(v(root) for root in roots), a(args, 2), c(1),
                                  *(a(args, i) for i in range(3, 11)))),
                          "Collect and validate all physical edges and primary rows.")
        s.require(eq(g.call(endpoint_function, endpoint_args,
                            (a(args, 0), v(node), a(args, 3), a(args, 5), a(args, 6), a(args, 10))),
                     v(count)), state)
        s.require(eq(g.call(cycle_function, cycle_args, (a(args, 3), a(args, 10), a(args, 11))),
                     v(count)), state)
        return v(count), s.position

    graph_edges_function, graph_edges_args = g.function(52, ("int64",) * 12, "int64",
               "Collect and validate staged graph edge endpoints and containment cycles.",
               validate_graph_edges,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Nonnegative maximum total edge records.",
                                     "Distinct exact 72-byte-per-edge physical output.",
                                     "Distinct exact 40-byte-per-edge primary-row output.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                                     "Distinct 88-byte envelope scratch.", "Distinct 56-byte edge-record scratch.",
                                     "Distinct exact 34-byte-per-edge cycle workspace."),
               result_intention="Number of edges checked; caller validates ownership, complete roots, "
                                "other catalog semantics and indexes separately. Discard outputs on failure.",
               return_argument_intention="Number of edges with valid endpoints and no containment cycles.")

    def validate_metadata_exports(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in range(3, 13)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        node = s.declare(call(70, 4, a(args, 1), c(2)), "Locate the node tree.")
        metadata = s.declare(call(70, 4, a(args, 1), c(1)), "Locate the metadata tree.")
        exports = s.declare(call(70, 4, a(args, 1), c(6)), "Locate the public-export tree.")
        s.edge(g.call(metadata_function, metadata_args,
                      (a(args, 0), v(node), v(metadata), *(a(args, i) for i in range(3, 11)))))
        count = s.declare(c(0), "Count non-null public export IDs.")
        empty = s.declare(call(7, 1, c(0)), "Allocate the empty count vector.")
        count_body, count_cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        count_body.edge(g.assign(count, g.call(exports_function, exports_args,
            (a(args, 0), v(exports), a(args, 2), c(0), v(empty),
             a(args, 5), a(args, 6), a(args, 7), a(args, 8), a(args, 11), a(args, 12)))))
        count_cleanup.edge(call(7, 10, v(empty)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (count_body.block, count_cleanup.block)))
        ids = s.declare(call(7, 1, v(count)), "Allocate the exact ID vector.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        actual = body.declare(g.call(exports_function, exports_args,
            (a(args, 0), v(exports), a(args, 2), c(1), v(ids),
             a(args, 5), a(args, 6), a(args, 7), a(args, 8), a(args, 11), a(args, 12))),
            "Check public export ID uniqueness.")
        body.require(eq(v(actual), v(count)), state)
        cleanup.edge(call(7, 10, v(ids)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(count), s.position

    metadata_exports_function, metadata_exports_args = g.function(53, ("int64",) * 13, "int64",
               "Validate singleton metadata and unique public-export identifiers.",
               validate_metadata_exports,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Nonnegative maximum public export records.",
                                     "Distinct 4096-byte node-root scratch.", "Distinct 4096-byte node-leaf scratch.",
                                     "Distinct 4096-byte reference-root scratch.", "Distinct 4096-byte reference-leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                                     "Distinct 72-byte metadata envelope scratch.", "Distinct 40-byte metadata record scratch.",
                                     "Distinct 56-byte export envelope scratch.", "Distinct 24-byte export record scratch."),
               result_intention="Number of present export IDs. Caller validates ownership, canonical "
                                "records, other graph semantics and indexes separately.",
               return_argument_intention="Number of unique non-null public export IDs.")

    def validate_graph_edges_bounded(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in range(3, 9)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), f"Locate edge table {table}.")
                 for table in (3, 8, 9)]
        count = s.declare(c(0), "Count all bounded physical edges.")
        empty_physical = s.declare(g.native_call(6, 10, c(0)), "Allocate the empty physical output.")
        first, release_first = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        empty_rows = first.declare(g.native_call(6, 10, c(0)), "Allocate the empty primary output.")
        second, release_second = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        second.edge(g.assign(count, g.call(all_edges_function, all_edges_args,
            (a(args, 0), *(v(root) for root in roots), a(args, 2), c(0), v(empty_physical), v(empty_rows),
             *(a(args, i) for i in range(3, 9))))))
        release_second.edge(g.native_call(6, 17, v(empty_rows)))
        first.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (second.block, release_second.block)))
        release_first.edge(g.native_call(6, 17, v(empty_physical)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (first.block, release_first.block)))
        s.require(le(v(count), c((2**63 - 1) // 72)), state)
        physical = s.declare(g.native_call(6, 10, op("multiply", v(count), c(72))), "Allocate physical edges.")
        first, release_first = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        rows = first.declare(g.native_call(6, 10, op("multiply", v(count), c(40))), "Allocate primary rows.")
        second, release_second = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        cycle = second.declare(g.native_call(6, 10, op("multiply", v(count), c(34))),
                               "Allocate the containment workspace.")
        third, release_third = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        actual = third.declare(g.call(graph_edges_function, graph_edges_args,
            (a(args, 0), a(args, 1), a(args, 2), v(physical), v(rows),
             *(a(args, i) for i in range(3, 9)), v(cycle))),
            "Collect edges and validate endpoints and containment.")
        third.require(eq(v(actual), v(count)), state)
        release_third.edge(g.native_call(6, 17, v(cycle)))
        second.edge(g.call(BUILTINS["scoped_cleanup"],
                           (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                           (third.block, release_third.block)))
        release_second.edge(g.native_call(6, 17, v(rows)))
        first.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (second.block, release_second.block)))
        release_first.edge(g.native_call(6, 17, v(physical)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (first.block, release_first.block)))
        return v(count), s.position

    bounded_edges_function, bounded_edges_args = g.function(54, ("int64",) * 9, "int64",
               "Count and validate bounded staged graph edges using scoped workspaces.",
               validate_graph_edges_bounded,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Nonnegative maximum total edge records.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                                     "Distinct 88-byte envelope scratch.", "Distinct 56-byte edge-record scratch."),
               result_intention="Number of checked edges; caller validates ownership, complete roots, "
                                "other catalog semantics and indexes separately.",
               return_argument_intention="Number of edges with valid endpoints and no containment cycles.")

    def validate_draft_catalog(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in range(7, 20)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        count = s.declare(g.call(catalog_trees_function, catalog_trees_args,
                                 (*(a(args, i) for i in range(7)),
                                  a(args, 9), a(args, 10), a(args, 11), a(args, 12), a(args, 13))),
                          "Validate all canonical catalog records and shared budgets.")
        s.edge(g.call(node_keyed_function, node_keyed_args,
                      (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 4),
                       *(a(args, i) for i in range(7, 12)))))
        s.edge(g.call(metadata_exports_function, metadata_exports_args,
                      (a(args, 0), a(args, 1), a(args, 3), *(a(args, i) for i in range(7, 12)),
                       *(a(args, i) for i in range(14, 19)))))
        s.edge(g.call(bounded_edges_function, bounded_edges_args,
                      (a(args, 0), a(args, 1), a(args, 3), a(args, 7), a(args, 8), a(args, 11),
                       a(args, 14), a(args, 19), a(args, 17))))
        return v(count), s.position

    draft_function, draft_args = g.function(55, ("int64",) * 20, "int64",
               "Validate bounded canonical records and experimental draft graph semantics.",
               validate_draft_catalog,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Nonnegative maximum total records.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum total record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 4096-byte node-root scratch.", "Distinct 4096-byte node-leaf scratch.",
                                     "Distinct 4096-byte reference-root scratch.", "Distinct 4096-byte reference-leaf scratch.",
                                     "Distinct 4096-byte overflow scratch.", "Distinct 16-byte tree totals scratch.",
                                     "Distinct 16-byte aggregate totals output.", "Distinct 32-byte envelope scratch.",
                                     "Distinct 72-byte metadata envelope scratch.", "Distinct 40-byte metadata record scratch.",
                                     "Distinct 56-byte export envelope and edge-record scratch.",
                                     "Distinct 24-byte export record scratch.", "Distinct 88-byte edge envelope scratch."),
               result_intention="Number of records; totals contains record bytes and count. Caller establishes "
                                "ownership, complete table mapping and index parity. Not executable validation "
                                "or publication authorization; discard scratch and outputs on failure.",
               return_argument_intention="Number of validated canonical catalog records.")

    def validate_draft_scoped(block, args):
        s = Steps(block)
        count = s.declare(c(0), "Return the number of validated canonical records.")
        sizes = (4096, 4096, 4096, 4096, 4096, 16, 32, 72, 40, 56, 24, 88)

        def allocate(steps, index, handles):
            if index == len(sizes):
                steps.edge(g.assign(count, g.call(draft_function, draft_args,
                    (*(a(args, i) for i in range(7)), *handles[:6], a(args, 7), *handles[6:]))))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[index])),
                                   f"Allocate draft-validation workspace {index + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, index + 1, (*handles, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    draft_scoped_function, draft_scoped_args = g.function(56, ("int64",) * 8, "int64",
               "Validate experimental draft catalog checks with scoped temporary workspaces.",
               validate_draft_scoped,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Nonnegative maximum total records.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum total record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving total bytes and records."),
               result_intention="Number of records; discard totals on failure. Caller establishes ownership, "
                                "complete table mapping and index parity. Not executable validation or "
                                "publication authorization.",
               return_argument_intention="Number of validated canonical catalog records.")

    def validate_catalog_table_mapping(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog version and complete directory mapping.")
        s.require(eq(op("add", eq(a(args, 1), c(9)), eq(a(args, 1), c(10))), c(1)), state)
        s.require(eq(call(70, 2, a(args, 0)), a(args, 1)), state)
        index = s.declare(c(0), "Visit each physical table in order.")
        tables = s.loop(op("less", v(index), a(args, 1)))
        tables.require(eq(call(70, 5, a(args, 0), v(index)), op("add", v(index), c(1))), state)
        tables.edge(g.assign(index, op("add", v(index), c(1))))
        return a(args, 1), s.position

    g.function(57, ("int64",) * 2, "int64",
               "Validate the exact ordered table mapping in a catalog root directory.",
               validate_catalog_table_mapping,
               parameter_intentions=("Stable checksummed root-directory page.",
                                     "Required catalog table count, either nine or ten."),
               result_intention="Number of tables. Caller separately validates root ownership, "
                                "catalog records, graph semantics and indexes.",
               return_argument_intention="Number of required catalog tables.")

    def create_logical_edges(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct stable-view workspaces.")
        s.require(le(c(0), a(args, 3)), state)
        s.require(le(c(0), a(args, 4)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 2), *(a(args, i) for i in range(5, 10)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        for index, size in ((5, 56), (6, 4096), (7, 4096), (8, 4096), (9, 88)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure packed logical edge fields.")
        s.require(eq(op("remainder", v(length), c(56)), c(0)), state)
        count = s.declare(op("divide", v(length), c(56)), "Count bounded logical edges.")
        s.require(le(v(count), a(args, 3)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 4)), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), f"Locate edge table {table}.")
                 for table in (3, 8, 9)]
        for index, first in enumerate(roots):
            s.require(op("less", c(1), v(first)), state)
            for second in roots[index + 1:]:
                s.require(eq(eq(v(first), v(second)), c(0)), state)
        index = s.declare(c(0), "Stage each logical edge in input order.")
        entries = s.loop(op("less", v(index), v(count)))
        offset = entries.declare(op("multiply", v(index), c(56)), "Locate the logical fields.")
        fields = [entries.declare(call(9, 14, a(args, 2), op("add", v(offset), c(i * 8))),
                                  f"Read logical edge field {i + 1}.") for i in range(7)]
        for sign in (0, 5):
            entries.require(le(v(fields[sign]), c(1)), state)
        edge_id = entries.declare(v(fields[1]), "Decode the signed edge ID.")
        negative, _ = entries.branch(eq(v(fields[0]), c(1)))
        negative.edge(g.assign(edge_id, op("subtract", op("subtract", c(0), v(fields[1])), c(1))))
        position = entries.declare(v(fields[6]), "Decode the signed edge position.")
        negative, _ = entries.branch(eq(v(fields[5]), c(1)))
        negative.edge(g.assign(position, op("subtract", op("subtract", c(0), v(fields[6])), c(1))))
        inserted = entries.declare(g.call(edge_fields_function, edge_fields_args,
            (a(args, 0), *(v(root) for root in roots), v(edge_id), v(fields[2]), v(fields[3]),
             v(fields[4]), v(position), *(a(args, i) for i in range(5, 10)))),
            "Encode and stage one new logical edge.")
        entries.require(eq(v(inserted), c(1)), state)
        entries.require(le(call(18, 3, a(args, 0)), a(args, 4)), state)
        entries.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    logical_edges_function, logical_edges_args = g.function(58, ("int64",) * 10, "int64",
               "Encode and stage bounded logical edge fields on a disposable private write set.",
               create_logical_edges,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Distinct packed 56-byte logical records: seven u63 fields containing "
                                     "ID sign, ID magnitude, source, target, kind, position sign and magnitude. "
                                     "Negative values use negative-one-minus-magnitude.",
                                     "Nonnegative maximum edge records.", "Nonnegative maximum staged pages.",
                                     "Distinct 56-byte edge-record scratch.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct 88-byte inline edge-envelope scratch."),
               result_intention="Number of inserted edges; caller validates ownership, endpoints, cycles "
                                "and indexes. Discard the private set on failure. No split or commit.",
               return_argument_intention="Number of newly staged logical edges.")

    def create_graph_logical_edges(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 4),
                   *(a(args, i) for i in range(9, 14)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        nodes = s.declare(g.call(create_node_records_fn, create_node_records_args,
                                 (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 5),
                                  a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11))),
                          "Stage bounded node and constant records.")
        edges = s.declare(g.call(logical_edges_function, logical_edges_args,
                                 (a(args, 0), a(args, 1), a(args, 4), a(args, 6), a(args, 8),
                                  a(args, 12), a(args, 9), a(args, 10), a(args, 11), a(args, 13))),
                          "Encode and stage bounded logical edges.")
        s.require(le(v(nodes), op("subtract", c(2**63 - 1), v(edges))), state)
        return op("add", v(nodes), v(edges)), s.position

    g.function(59, ("int64",) * 14, "int64",
               "Stage packed node records and logical edges on a disposable private write set.",
               create_graph_logical_edges,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Distinct packed variable-length node and constant record stream.",
                                     "Distinct packed 56-byte logical edge field stream.",
                                     "Nonnegative maximum node and constant records.",
                                     "Nonnegative maximum edge records.",
                                     "Nonnegative maximum node or constant record bytes.",
                                     "Nonnegative maximum staged pages.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.", "Distinct 56-byte edge-record scratch.",
                                     "Distinct 88-byte inline edge-envelope scratch."),
               result_intention="Total inserted records; caller validates ownership, complete roots, "
                                "graph semantics and indexes. Discard the private set on failure. "
                                "No split or commit.",
               return_argument_intention="Total node, constant and logical edge records staged.")

    def create_logical_nodes(block, args, *, allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog, limits and distinct workspaces.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (4, 5, 6):
            s.require(le(c(0), a(args, index)), state)
        if allocate_new_overflow:
            s.require(le(c(0), a(args, 11)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), *(a(args, i) for i in range(7, 10)))
        if allocate_new_overflow:
            handles += (a(args, 10),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (1, 7, 8, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        node_root = s.declare(call(70, 4, a(args, 1), c(2)), "Locate the caller-validated node tree.")
        s.require(op("less", c(1), v(node_root)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure packed logical node fields.")
        offset = s.declare(c(0), "Track the next logical node.")
        count = s.declare(c(0), "Count staged nodes.")
        entries = s.loop(op("less", v(offset), v(length)))
        entries.require(op("less", v(count), a(args, 4)), state)
        entries.require(le(c(32), op("subtract", v(length), v(offset))), state)
        fields = [entries.declare(call(9, 14, a(args, 3), op("add", v(offset), c(i * 8))),
                                  f"Read logical node field {i + 1}.") for i in range(4)]
        entries.edge(g.assign(offset, op("add", v(offset), c(32))))
        entries.require(le(v(fields[3]), op("subtract", v(length), v(offset))), state)
        if not allocate_new_overflow:
            entries.require(le(v(fields[3]), c(4008 - 32)), state)
        else:
            entries.require(le(v(fields[3]), c(2**63 - 33)), state)
        entries.require(le(op("add", v(fields[3]), c(32)), a(args, 5)), state)
        allowed = c(0)
        for kind in K:
            if kind not in (K.INTEGER_CONSTANT, K.TEXT_CONSTANT, K.BYTES_CONSTANT):
                allowed = op("add", allowed, eq(v(fields[1]), c(int(kind))))
        entries.require(eq(allowed, c(1)), state)
        if allocate_new_overflow:
            overflow, inline = entries.branch(op("less", c(4008 - 32), v(fields[3])))
            inserted = overflow.declare(g.call(auto_node_overflow_fn, auto_node_overflow_args,
                (a(args, 0), a(args, 10), v(node_root), v(fields[0]), v(fields[1]), v(fields[2]), a(args, 3),
                 v(offset), v(fields[3]), a(args, 2), a(args, 6), a(args, 11))),
                "Allocate and stage one new overflow-backed logical node.")
            overflow.require(eq(v(inserted), c(1)), state)
        else:
            inline = entries
        record = inline.declare(g.native_call(6, 10, op("add", v(fields[3]), c(32))),
                                "Allocate the exact node record.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        envelope = body.declare(g.native_call(6, 10, op("add", v(fields[3]), c(64))),
                                "Allocate its inline envelope.")
        stage, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        inserted = stage.declare(g.call(stage_node_fields_fn, stage_node_fields_args,
            (a(args, 0), v(node_root), v(fields[0]), v(fields[1]), v(fields[2]), a(args, 3),
             v(offset), v(fields[3]), v(record), a(args, 7), a(args, 8), a(args, 9), v(envelope), a(args, 2))),
            "Encode and stage one new logical node.")
        stage.require(eq(v(inserted), c(1)), state)
        stage.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        release.edge(g.native_call(6, 17, v(envelope)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (stage.block, release.block)))
        cleanup.edge(g.native_call(6, 17, v(record)))
        inline.edge(g.call(BUILTINS["scoped_cleanup"],
                           (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                           (body.block, cleanup.block)))
        entries.edge(g.assign(offset, op("add", v(offset), v(fields[3]))))
        entries.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    logical_nodes_function, logical_nodes_args = g.function(60, ("int64",) * 10, "int64",
               "Encode and stage bounded non-constant logical node fields on a disposable private write set.",
               create_logical_nodes,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Distinct packed records: u63 node ID, kind, activation and intention "
                                     "byte length followed by UTF-8 intention bytes.",
                                     "Nonnegative maximum nodes.", "Nonnegative maximum encoded record bytes.",
                                     "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace."),
               result_intention="Number of inserted nodes. Caller validates ownership and graph semantics; "
                                "discard the private set on failure. No split or commit.",
               return_argument_intention="Number of newly staged logical nodes.")

    def create_logical_integers(block, args, *, allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog, limits and distinct workspaces.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (4, 5, 6):
            s.require(le(c(0), a(args, index)), state)
        if allocate_new_overflow:
            s.require(le(c(0), a(args, 11)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), *(a(args, i) for i in range(7, 10)))
        if allocate_new_overflow:
            handles += (a(args, 10),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (1, 7, 8, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        node_root = s.declare(call(70, 4, a(args, 1), c(2)), "Locate the caller-validated node tree.")
        constant_root = s.declare(call(70, 4, a(args, 1), c(4)), "Locate the integer-constant tree.")
        s.require(op("less", c(1), v(node_root)), state)
        s.require(op("less", c(1), v(constant_root)), state)
        s.require(eq(eq(v(node_root), v(constant_root)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure packed logical integer nodes.")
        offset = s.declare(c(0), "Track the next logical node.")
        count = s.declare(c(0), "Count staged nodes.")
        entries = s.loop(op("less", v(offset), v(length)))
        entries.require(op("less", v(count), a(args, 4)), state)
        entries.require(le(c(40), op("subtract", v(length), v(offset))), state)
        fields = [entries.declare(call(9, 14, a(args, 3), op("add", v(offset), c(i * 8))),
                                  f"Read logical integer-node field {i + 1}.") for i in range(5)]
        entries.edge(g.assign(offset, op("add", v(offset), c(40))))
        entries.require(le(v(fields[2]), c(1)), state)
        entries.require(le(v(fields[4]), op("subtract", v(length), v(offset))), state)
        if allocate_new_overflow:
            entries.require(le(v(fields[4]), c(2**63 - 33)), state)
        else:
            entries.require(le(v(fields[4]), c(4008 - 32)), state)
        entries.require(le(op("add", v(fields[4]), c(32)), a(args, 5)), state)
        entries.require(le(c(24), a(args, 5)), state)
        value = entries.declare(v(fields[3]), "Decode the signed integer value.")
        negative, _ = entries.branch(eq(v(fields[2]), c(1)))
        negative.edge(g.assign(value, op("subtract", op("subtract", c(0), v(fields[3])), c(1))))
        sizes = (op("add", v(fields[4]), c(32)), c(24), op("add", v(fields[4]), c(64)), c(56))

        def allocate(steps, index, scratch):
            if index == len(sizes):
                inserted = steps.declare(g.call(integer_node_function, integer_node_args,
                    (a(args, 0), v(node_root), v(constant_root), v(fields[0]), v(fields[1]), a(args, 3),
                     v(offset), v(fields[4]), v(value), a(args, 2), scratch[0], scratch[1],
                     a(args, 7), a(args, 8), a(args, 9), scratch[2], scratch[3])),
                    "Encode and stage the integer node and constant.")
                steps.require(eq(v(inserted), c(1)), state)
                steps.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[index]),
                                   f"Allocate integer-node workspace {index + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, index + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        if allocate_new_overflow:
            overflow, inline = entries.branch(op("less", c(4008 - 32), v(fields[4])))
            node = overflow.declare(g.call(auto_node_overflow_fn, auto_node_overflow_args,
                (a(args, 0), a(args, 10), v(node_root), v(fields[0]), c(int(K.INTEGER_CONSTANT)),
                 v(fields[1]), a(args, 3), v(offset), v(fields[4]), a(args, 2), a(args, 6), a(args, 11))),
                "Allocate and stage the new integer node's overflow-backed intention.")
            overflow.require(eq(v(node), c(1)), state)

            def allocate_integer(steps, index, scratch):
                if index == 2:
                    inserted = steps.declare(g.call(stage_integer_fields_fn, stage_integer_fields_args,
                        (a(args, 0), v(constant_root), v(fields[0]), v(value), scratch[0],
                         a(args, 7), a(args, 8), a(args, 9), scratch[1])),
                        "Stage the new node's integer constant.")
                    steps.require(eq(v(inserted), c(1)), state)
                    steps.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
                    return
                handle = steps.declare(g.native_call(6, 10, c((24, 56)[index])),
                                       f"Allocate overflow integer workspace {index + 1}.")
                body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                allocate_integer(body, index + 1, (*scratch, v(handle)))
                cleanup.edge(g.native_call(6, 17, v(handle)))
                steps.edge(g.call(BUILTINS["scoped_cleanup"],
                                  (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                  (body.block, cleanup.block)))

            allocate_integer(overflow, 0, ())
        else:
            inline = entries
        allocate(inline, 0, ())
        entries.edge(g.assign(offset, op("add", v(offset), v(fields[4]))))
        entries.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    logical_integers_function, logical_integers_args = g.function(61, ("int64",) * 10, "int64",
               "Encode and stage bounded logical integer nodes on a disposable private write set.",
               create_logical_integers,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Distinct packed records: u63 node ID, activation, value sign, "
                                     "value magnitude and intention byte length, followed by UTF-8 bytes. "
                                     "Negative values use negative-one-minus-magnitude.",
                                     "Nonnegative maximum nodes.", "Nonnegative maximum encoded record bytes.",
                                     "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace."),
               result_intention="Number of nodes inserted with their constants. Caller validates ownership and graph "
                                "semantics; discard the private set on failure. No split or commit.",
               return_argument_intention="Number of newly staged integer nodes.")

    def create_logical_constants(block, args, *, allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog, limits and distinct workspaces.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (4, 5, 6):
            s.require(le(c(0), a(args, index)), state)
        if allocate_new_overflow:
            s.require(le(c(0), a(args, 11)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), *(a(args, i) for i in range(7, 10)))
        if allocate_new_overflow:
            handles += (a(args, 10),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (1, 7, 8, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        node_root = s.declare(call(70, 4, a(args, 1), c(2)), "Locate the caller-validated node tree.")
        s.require(op("less", c(1), v(node_root)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure packed logical constant nodes.")
        offset = s.declare(c(0), "Track the next logical node.")
        count = s.declare(c(0), "Count staged nodes.")
        entries = s.loop(op("less", v(offset), v(length)))
        entries.require(op("less", v(count), a(args, 4)), state)
        entries.require(le(c(40), op("subtract", v(length), v(offset))), state)
        fields = [entries.declare(call(9, 14, a(args, 3), op("add", v(offset), c(i * 8))),
                                  f"Read logical constant-node field {i + 1}.") for i in range(5)]
        entries.edge(g.assign(offset, op("add", v(offset), c(40))))
        entries.require(eq(op("add", eq(v(fields[2]), c(5)), eq(v(fields[2]), c(10))), c(1)), state)
        binary, _ = entries.branch(eq(v(fields[2]), c(10)))
        binary.require(eq(a(args, 2), c(10)), state)
        entries.require(le(v(fields[3]), op("subtract", v(length), v(offset))), state)
        value_offset = entries.declare(op("add", v(offset), v(fields[3])), "Locate the constant value.")
        entries.require(le(v(fields[4]), op("subtract", v(length), v(value_offset))), state)
        if allocate_new_overflow:
            entries.require(le(v(fields[3]), c(2**63 - 33)), state)
            entries.require(le(v(fields[4]), c(2**63 - 17)), state)
        else:
            entries.require(le(v(fields[3]), c(4008 - 32)), state)
            entries.require(le(v(fields[4]), c(4008 - 16)), state)
        entries.require(le(op("add", v(fields[3]), c(32)), a(args, 5)), state)
        entries.require(le(op("add", v(fields[4]), c(16)), a(args, 5)), state)
        constant_root = entries.declare(call(70, 4, a(args, 1), v(fields[2])), "Locate the constant tree.")
        entries.require(op("less", c(1), v(constant_root)), state)
        entries.require(eq(eq(v(node_root), v(constant_root)), c(0)), state)
        if not allocate_new_overflow:
            sizes = (v(fields[4]), op("add", v(fields[3]), c(32)), op("add", v(fields[4]), c(16)),
                     op("add", v(fields[3]), c(64)), op("add", v(fields[4]), c(48)))

        def allocate(steps, index, scratch):
            if index == len(sizes):
                steps.edge(g.native_call(6, 15, a(args, 3), v(value_offset), scratch[0], c(0), v(fields[4])))
                inserted = steps.declare(g.call(constant_node_function, constant_node_args,
                    (a(args, 0), v(node_root), v(constant_root), v(fields[0]), v(fields[1]), a(args, 3),
                     v(offset), v(fields[3]), scratch[0], c(0), v(fields[4]), v(fields[2]), a(args, 2),
                     scratch[1], scratch[2], a(args, 7), a(args, 8), a(args, 9), scratch[3], scratch[4])),
                    "Encode and stage the constant node and value.")
                steps.require(eq(v(inserted), c(1)), state)
                steps.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[index]),
                                   f"Allocate constant-node workspace {index + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, index + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        if allocate_new_overflow:
            kind = entries.declare(c(int(K.TEXT_CONSTANT)), "Select the constant node kind.")
            binary_kind, _ = entries.branch(eq(v(fields[2]), c(10)))
            binary_kind.edge(g.assign(kind, c(int(K.BYTES_CONSTANT))))

            def inline_stage(steps, sizes, function, arguments):
                def scoped(inner, index, scratch):
                    if index == len(sizes):
                        signature, values = arguments(scratch)
                        inserted = inner.declare(g.call(function, signature, values),
                                                 "Stage one new inline catalog record.")
                        inner.require(eq(v(inserted), c(1)), state)
                        inner.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
                        return
                    handle = inner.declare(g.native_call(6, 10, sizes[index]),
                                           f"Allocate inline creation workspace {index + 1}.")
                    body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                    scoped(body, index + 1, (*scratch, v(handle)))
                    cleanup.edge(g.native_call(6, 17, v(handle)))
                    inner.edge(g.call(BUILTINS["scoped_cleanup"],
                                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                      (body.block, cleanup.block)))

                scoped(steps, 0, ())

            overflow_node, inline_node = entries.branch(op("less", c(4008 - 32), v(fields[3])))
            node = overflow_node.declare(g.call(auto_node_overflow_fn, auto_node_overflow_args,
                (a(args, 0), a(args, 10), v(node_root), v(fields[0]), v(kind), v(fields[1]), a(args, 3),
                 v(offset), v(fields[3]), a(args, 2), a(args, 6), a(args, 11))),
                "Allocate and stage the new constant node's intention.")
            overflow_node.require(eq(v(node), c(1)), state)
            inline_stage(inline_node, (op("add", v(fields[3]), c(32)), op("add", v(fields[3]), c(64))),
                         stage_node_fields_fn, lambda scratch: (stage_node_fields_args,
                         (a(args, 0), v(node_root), v(fields[0]), v(kind), v(fields[1]), a(args, 3),
                          v(offset), v(fields[3]), scratch[0], a(args, 7), a(args, 8), a(args, 9),
                          scratch[1], a(args, 2))))
            overflow_value, inline_value = entries.branch(op("less", c(4008 - 16), v(fields[4])))
            constant = overflow_value.declare(g.call(auto_constant_overflow_fn, auto_constant_overflow_args,
                (a(args, 0), a(args, 10), v(constant_root), v(fields[0]), v(fields[2]), a(args, 3),
                 v(value_offset), v(fields[4]), a(args, 2), a(args, 6), a(args, 11))),
                "Allocate and stage the new text or byte constant.")
            overflow_value.require(eq(v(constant), c(1)), state)
            inline_stage(inline_value, (op("add", v(fields[4]), c(16)), op("add", v(fields[4]), c(48))),
                         stage_constant_fields_fn, lambda scratch: (stage_constant_fields_args,
                         (a(args, 0), v(constant_root), v(fields[0]), a(args, 3), v(value_offset), v(fields[4]),
                          scratch[0], a(args, 7), a(args, 8), a(args, 9), scratch[1], v(fields[2]), a(args, 2))))
        else:
            allocate(entries, 0, ())
        entries.edge(g.assign(offset, op("add", v(value_offset), v(fields[4]))))
        entries.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    logical_constants_function, logical_constants_args = g.function(62, ("int64",) * 10, "int64",
               "Encode and stage bounded logical text or byte nodes on a disposable private write set.",
               create_logical_constants,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Distinct packed records: u63 node ID, activation, constant table, "
                                     "intention byte length and value byte length, followed by intention "
                                     "and value bytes. Text and intentions must be UTF-8.",
                                     "Nonnegative maximum nodes.", "Nonnegative maximum encoded record bytes.",
                                     "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace."),
               result_intention="Number of nodes inserted with their constants. Caller validates ownership and "
                                "graph semantics; discard the private set on failure. No split or commit.",
               return_argument_intention="Number of newly staged text or byte nodes.")

    def create_logical_graph(block, args, *, allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct workspaces.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (5, 6, 7, 8):
            s.require(le(c(0), a(args, index)), state)
        if allocate_new_overflow:
            s.require(le(c(0), a(args, 15)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 4),
                   *(a(args, i) for i in range(9, 14)))
        if allocate_new_overflow:
            handles += (a(args, 14),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure packed logical node entries.")
        offset = s.declare(c(0), "Track the next logical node.")
        nodes = s.declare(c(0), "Count staged logical nodes.")
        records = s.declare(c(0), "Count staged node and constant records.")
        entries = s.loop(op("less", v(offset), v(length)))
        entries.require(op("less", v(nodes), a(args, 5)), state)
        entries.require(le(c(16), op("subtract", v(length), v(offset))), state)
        category = entries.declare(call(9, 14, a(args, 3), v(offset)), "Read the node category.")
        size = entries.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))),
                               "Read the bounded node payload size.")
        entries.edge(g.assign(offset, op("add", v(offset), c(16))))
        entries.require(le(v(size), op("subtract", v(length), v(offset))), state)
        if allocate_new_overflow:
            long_entry, _ = entries.branch(op("less", c(40), v(size)))
            payload_bytes = long_entry.declare(op("subtract", v(size), c(40)), "Bound both logical fields.")
            larger, _ = long_entry.branch(op("less", a(args, 7), v(payload_bytes)))
            larger.require(le(op("subtract", v(payload_bytes), a(args, 7)), a(args, 7)), state)
        else:
            entries.require(le(v(size), c(40 + (4008 - 32) + (4008 - 16))), state)
        entries.require(le(v(category), c(2)), state)
        record_count = entries.declare(c(1), "Count the physical records for this node.")
        constant, _ = entries.branch(op("less", c(0), v(category)))
        constant.edge(g.assign(record_count, c(2)))
        entries.require(le(v(records), op("subtract", c(2**63 - 1), v(record_count))), state)
        payload = entries.declare(g.native_call(6, 10, v(size)), "Allocate the exact node payload.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 3), v(offset), v(payload), c(0), v(size)))
        common = (a(args, 0), a(args, 1), a(args, 2), v(payload), c(1),
                  a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11))
        if allocate_new_overflow:
            common += (a(args, 14), a(args, 15))
            node_function, node_args = allocated_logical_nodes_fn, allocated_logical_nodes_args
            integer_function, integer_args = allocated_logical_integers_fn, allocated_logical_integers_args
            constant_function, constant_args = allocated_logical_constants_fn, allocated_logical_constants_args
        else:
            node_function, node_args = logical_nodes_function, logical_nodes_args
            integer_function, integer_args = logical_integers_function, logical_integers_args
            constant_function, constant_args = logical_constants_function, logical_constants_args
        nonconstant, other = body.branch(eq(v(category), c(0)))
        nonconstant.require(eq(g.call(node_function, node_args, common), c(1)), state)
        integer, text = other.branch(eq(v(category), c(1)))
        integer.require(eq(g.call(integer_function, integer_args, common), c(1)), state)
        text.require(eq(g.call(constant_function, constant_args, common), c(1)), state)
        cleanup.edge(g.native_call(6, 17, v(payload)))
        entries.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        entries.edge(g.assign(offset, op("add", v(offset), v(size))))
        entries.edge(g.assign(nodes, op("add", v(nodes), c(1))))
        entries.edge(g.assign(records, op("add", v(records), v(record_count))))
        edges = s.declare(g.call(logical_edges_function, logical_edges_args,
                                 (a(args, 0), a(args, 1), a(args, 4), a(args, 6), a(args, 8),
                                  a(args, 12), a(args, 9), a(args, 10), a(args, 11), a(args, 13))),
                          "Encode and stage bounded logical edges.")
        s.require(le(v(records), op("subtract", c(2**63 - 1), v(edges))), state)
        return op("add", v(records), v(edges)), s.position

    logical_graph_function, logical_graph_args = g.function(63, ("int64",) * 14, "int64",
               "Stage ordered logical node fields and logical edges on a disposable private write set.",
               create_logical_graph,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Distinct node stream: u63 category (0 nonconstant, 1 integer, 2 text/bytes), "
                                     "u63 payload length, then exactly one operation 60, 61 or 62 payload.",
                                     "Distinct packed 56-byte logical edge field stream.",
                                     "Nonnegative maximum logical nodes.", "Nonnegative maximum edges.",
                                     "Nonnegative maximum encoded node or constant record bytes.",
                                     "Nonnegative maximum staged pages.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace.", "Distinct 56-byte edge-record scratch.",
                                     "Distinct 88-byte inline edge-envelope scratch."),
               result_intention="Total inserted physical records; caller validates ownership, complete roots, "
                                "graph semantics and indexes. Discard the private set on failure. "
                                "No split or commit.",
               return_argument_intention="Total node, constant and logical edge records staged.")

    def create_validated_draft(block, args, *, allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct input and output buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 4), a(args, 12))
        if allocate_new_overflow:
            s.require(le(c(0), a(args, 14)), state)
            handles += (a(args, 13),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        inserted = s.declare(c(0), "Return the number of inserted physical records.")
        sizes = (16, 4096, 4096, 4096, 56, 88)

        def allocate(steps, index, scratch):
            if index == len(sizes):
                initial = steps.declare(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 9), a(args, 7), a(args, 10),
                     a(args, 11), scratch[0])), "Validate the initial draft catalog.")
                function, arguments = ((allocated_logical_graph_fn, allocated_logical_graph_args)
                                       if allocate_new_overflow else (logical_graph_function, logical_graph_args))
                steps.edge(g.assign(inserted, g.call(function, arguments,
                    (*(a(args, i) for i in range(9)), *scratch[1:],
                     *((a(args, 13), a(args, 14)) if allocate_new_overflow else ())))))
                final = steps.declare(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 9), a(args, 7), a(args, 10),
                     a(args, 11), a(args, 12))), "Validate the final draft catalog.")
                steps.require(le(v(initial), op("subtract", c(2**63 - 1), v(inserted))), state)
                steps.require(eq(v(final), op("add", v(initial), v(inserted))), state)
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[index])),
                                   f"Allocate draft-creation workspace {index + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, index + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(inserted), s.position

    create_draft_fn, create_draft_args = g.function(64, ("int64",) * 13, "int64",
               "Stage logical graph creation with initial and final experimental draft checks.",
               create_validated_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, either nine or ten.",
                                     "Distinct packed logical node stream for operation 63.",
                                     "Distinct packed logical edge stream for operation 58.",
                                     "Nonnegative maximum logical nodes.", "Nonnegative maximum edges.",
                                     "Nonnegative maximum encoded record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum total catalog records.",
                                     "Nonnegative maximum total catalog record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count."),
               result_intention="Number of inserted records; caller validates ownership and complete table "
                                "mapping before and after the call and validates indexes separately. "
                                "Discard private set and output on failure. Experimental draft checks do "
                                "not authorize publication or a database switch.",
               return_argument_intention="Number of newly staged physical records.")

    def edit_inline_records(block, args, *, reclaim_deleted_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct buffers before editing.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (4, 5, 6):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_deleted_overflow:
            s.require(le(c(0), a(args, 12)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), *(a(args, i) for i in range(7, 11)))
        if reclaim_deleted_overflow:
            handles += (a(args, 11),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (8, 9, 10):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the packed edit stream.")
        result_size = s.declare(g.native_call(6, 11, a(args, 7)), "Measure the result buffer.")
        offset = s.declare(c(0), "Track the next edit header.")
        count = s.declare(c(0), "Count completed edits.")
        entries = s.loop(op("less", v(offset), v(length)))
        entries.require(op("less", v(count), a(args, 4)), state)
        entries.require(le(c(32), op("subtract", v(length), v(offset))), state)
        entries.require(op("less", v(count), op("divide", v(result_size), c(8))), state)
        category = entries.declare(call(9, 14, a(args, 3), v(offset)), "Read delete or put.")
        table = entries.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read table.")
        key = entries.declare(call(9, 14, a(args, 3), op("add", v(offset), c(16))), "Read physical key.")
        size = entries.declare(call(9, 14, a(args, 3), op("add", v(offset), c(24))), "Read payload size.")
        entries.edge(g.assign(offset, op("add", v(offset), c(32))))
        entries.require(le(v(category), c(1)), state)
        entries.require(le(c(1), v(table)), state)
        entries.require(le(v(table), a(args, 2)), state)
        entries.require(op("less", c(0), v(key)), state)
        entries.require(le(v(size), op("subtract", v(length), v(offset))), state)
        entries.require(le(v(size), a(args, 5)), state)
        entries.require(le(v(size), c(4008)), state)
        deletion, _ = entries.branch(eq(v(category), c(0)))
        deletion.require(eq(v(size), c(0)), state)
        metadata_delete, _ = deletion.branch(eq(v(table), c(9)))
        metadata_delete.require(le(v(key), c(2)), state)
        root_id = entries.declare(call(70, 4, a(args, 1), v(table)), "Resolve the validated table root.")
        entries.edge(call(18, 4, a(args, 0), v(root_id), a(args, 8)))
        child = entries.declare(call(14, 3, a(args, 8), v(key)), "Route to the existing leaf.")
        entries.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
        if reclaim_deleted_overflow:
            first_page = entries.declare(c(0), "Track the overflow chain of a deleted record.")
        present, _ = entries.branch(le(c(0), call(13, 2, a(args, 9), v(key))))
        envelope_size = present.declare(call(13, 3, a(args, 9), v(key)), "Measure the existing envelope.")
        old = present.declare(g.native_call(6, 10, v(envelope_size)), "Allocate the existing envelope.")
        check, release_old = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        check.edge(call(13, 4, a(args, 9), v(key), v(old), c(0)))
        if reclaim_deleted_overflow:
            tag = check.declare(call(23, 3, v(old)), "Read the existing envelope tag.")
            check.require(le(v(tag), c(1)), state)
            external, _ = check.branch(eq(v(tag), c(1)))
            external.require(eq(v(category), c(0)), state)
            external.edge(g.assign(first_page, call(23, 5, v(old))))
        else:
            check.require(eq(call(23, 3, v(old)), c(0)), state)
        release_old.edge(g.native_call(6, 17, v(old)))
        present.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (check.block, release_old.block)))
        result = entries.declare(c(0), "Capture the insertion or deletion result.")
        delete, insert = entries.branch(eq(v(category), c(0)))
        delete.edge(g.assign(result, g.call(delete_function, delete_args,
                                             (a(args, 0), v(root_id), v(key), a(args, 8), a(args, 9)))))
        if reclaim_deleted_overflow:
            retire, _ = delete.branch(op("less", c(0), v(first_page)))
            retire.require(eq(v(result), c(1)), state)
            retire.edge(g.call(retire_overflow_scoped_fn, retire_overflow_scoped_args,
                               (a(args, 0), a(args, 11), v(first_page), a(args, 12))))
        record = insert.declare(g.native_call(6, 10, v(size)), "Allocate the inline record.")
        body, release_record = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 3), v(offset), v(record), c(0), v(size)))
        body.edge(g.call(catalog_record_function, catalog_record_args,
                         (a(args, 2), v(table), v(key), v(record))))
        envelope = body.declare(g.native_call(6, 10, op("add", v(size), c(32))), "Allocate the inline envelope.")
        stage, release_envelope = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        stage.edge(g.assign(result, g.call(inline_function, inline_args,
                    (a(args, 0), v(root_id), v(key), v(record), a(args, 8), a(args, 9), a(args, 10), v(envelope)))))
        stage.require(le(c(0), v(result)), state)
        release_envelope.edge(g.native_call(6, 17, v(envelope)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (stage.block, release_envelope.block)))
        release_record.edge(g.native_call(6, 17, v(record)))
        insert.edge(g.call(BUILTINS["scoped_cleanup"],
                           (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                           (body.block, release_record.block)))
        entries.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        entries.edge(call(9, 15, a(args, 7), op("multiply", v(count), c(8)), v(result)))
        entries.edge(g.assign(offset, op("add", v(offset), v(size))))
        entries.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    inline_edits_function, inline_edits_args = g.function(65, ("int64",) * 11, "int64",
               "Stage ordered inline catalog record puts and deletes on a disposable private write set.",
               edit_inline_records,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct packed entries: u63 operation (0 delete, 1 put), table, physical key, "
                                     "payload length and payload bytes.", "Nonnegative maximum edit count.",
                                     "Nonnegative maximum inline value length.", "Nonnegative maximum staged pages.",
                                     "Distinct output buffer with eight bytes per edit result.",
                                     "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                                     "Distinct 4096-byte leaf workspace."),
               result_intention="Number of completed edits; result words are one for insert/delete or zero "
                                "for replacement/missing. Existing overflow values, splitting and allocation "
                                "are unsupported. Caller validates ownership and initial/final draft semantics. "
                                "Discard the private set and output on failure; no commit.",
               return_argument_intention="Number of staged edits.")

    def edit_inline_draft(block, args, *, reclaim_deleted_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct input and output buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 7), a(args, 11))
        if reclaim_deleted_overflow:
            s.require(le(c(0), a(args, 13)), state)
            handles += (a(args, 12),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        edited = s.declare(c(0), "Return the number of completed physical edits.")
        sizes = (16, 4096, 4096, 4096)

        def allocate(steps, index, scratch):
            if index == len(sizes):
                steps.edge(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 8), a(args, 5), a(args, 9),
                     a(args, 10), scratch[0])))
                function, arguments = ((retire_deleted_records_fn, retire_deleted_records_args)
                                       if reclaim_deleted_overflow else (inline_edits_function, inline_edits_args))
                steps.edge(g.assign(edited, g.call(function, arguments,
                    (*(a(args, i) for i in range(8)), *scratch[1:],
                     *((a(args, 12), a(args, 13)) if reclaim_deleted_overflow else ())))))
                steps.edge(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 8), a(args, 5), a(args, 9),
                     a(args, 10), a(args, 11))))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[index])),
                                   f"Allocate draft-edit workspace {index + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, index + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(edited), s.position

    inline_draft_function, inline_draft_args = g.function(66, ("int64",) * 12, "int64",
               "Stage ordered inline catalog edits with initial and final experimental draft checks.",
               edit_inline_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct packed inline edits for operation 65.", "Nonnegative maximum edits.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Distinct output buffer with eight bytes per edit result.",
                                     "Nonnegative maximum total catalog records.",
                                     "Nonnegative maximum total catalog record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count."),
               result_intention="Number of edited records; caller validates ownership and complete table mapping "
                                "before and after the call and validates indexes separately. Discard the private "
                                "set and outputs on failure. No split, allocation, overflow reclamation or commit.",
               return_argument_intention="Number of staged physical edits.")

    def remove_graph_draft(block, args, *, reclaim_deleted_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, packed removals and distinct outputs.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        s.require(le(c(0), a(args, 4)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10), a(args, 11))
        if reclaim_deleted_overflow:
            s.require(le(c(0), a(args, 13)), state)
            handles += (a(args, 12),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 11)), c(16)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical removal entries.")
        count = s.declare(op("divide", v(length), c(24)), "Count complete removal entries.")
        s.require(eq(op("multiply", v(count), c(24)), v(length)), state)
        s.require(le(v(count), a(args, 4)), state)
        s.require(le(v(count), c((2**63 - 1) // 128)), state)
        node_width = s.declare(c(3), "Count physical deletes for a node.")
        ten, _ = s.branch(eq(a(args, 2), c(10)))
        ten.edge(g.assign(node_width, c(4)))
        index = s.declare(c(0), "Track the logical removal index.")
        physical_count = s.declare(c(0), "Count required physical edits.")
        nodes = s.declare(c(0), "Count removed nodes.")
        edges = s.declare(c(0), "Count removed edges.")
        scan = s.loop(op("less", v(index), v(count)))
        offset = op("multiply", v(index), c(24))
        category = scan.declare(call(9, 14, a(args, 3), offset), "Read the removal category.")
        sign = scan.declare(call(9, 14, a(args, 3), op("add", offset, c(8))), "Read the identifier sign.")
        magnitude = scan.declare(call(9, 14, a(args, 3), op("add", offset, c(16))), "Read identifier magnitude.")
        scan.require(le(v(category), c(3)), state)
        scan.require(le(v(sign), c(1)), state)
        node, other = scan.branch(eq(v(category), c(0)))
        node.require(eq(v(sign), c(0)), state)
        node.require(op("less", c(RESERVED_NODE_ID_MAX), v(magnitude)), state)
        node.edge(g.assign(nodes, op("add", v(nodes), c(1))))
        node.edge(g.assign(physical_count, op("add", v(physical_count), v(node_width))))
        edge, binding = other.branch(eq(v(category), c(1)))
        edge.edge(g.assign(edges, op("add", v(edges), c(1))))
        binding.require(eq(v(sign), c(0)), state)
        binding.require(op("less", c(0), v(magnitude)), state)
        other.edge(g.assign(physical_count, op("add", v(physical_count), c(1))))
        scan.edge(g.assign(index, op("add", v(index), c(1))))

        def allocate(steps, depth, scratch):
            if depth == 2:
                edits, results = scratch
                steps.edge(g.assign(index, c(0)))
                physical = steps.declare(c(0), "Track the physical edit slot.")
                build = steps.loop(op("less", v(index), v(count)))
                offset = op("multiply", v(index), c(24))
                category = build.declare(call(9, 14, a(args, 3), offset), "Read the removal category.")
                sign = build.declare(call(9, 14, a(args, 3), op("add", offset, c(8))), "Read the sign.")
                magnitude = build.declare(call(9, 14, a(args, 3), op("add", offset, c(16))), "Read magnitude.")

                def emit(target, table, key):
                    position = op("multiply", v(physical), c(32))
                    target.edge(call(9, 15, edits, position, c(0)))
                    target.edge(call(9, 15, edits, op("add", position, c(8)), table))
                    target.edge(call(9, 15, edits, op("add", position, c(16)), key))
                    target.edge(call(9, 15, edits, op("add", position, c(24)), c(0)))
                    target.edge(g.assign(physical, op("add", v(physical), c(1))))

                node, other = build.branch(eq(v(category), c(0)))
                for table in (2, 4, 5):
                    emit(node, c(table), v(magnitude))
                byte_table, _ = node.branch(eq(a(args, 2), c(10)))
                emit(byte_table, c(10), v(magnitude))
                edge, binding = other.branch(eq(v(category), c(1)))
                table = edge.declare(c(3), "Select the signed-edge partition.")
                key = edge.declare(v(magnitude), "Select the positive physical key.")
                negative, nonnegative = edge.branch(eq(v(sign), c(1)))
                minimum, ordinary = negative.branch(eq(v(magnitude), c(2**63 - 1)))
                minimum.edge(g.assign(table, c(9)))
                minimum.edge(g.assign(key, c(1)))
                ordinary.edge(g.assign(table, c(8)))
                ordinary.edge(g.assign(key, op("add", v(magnitude), c(1))))
                zero, _ = nonnegative.branch(eq(v(magnitude), c(0)))
                zero.edge(g.assign(table, c(9)))
                zero.edge(g.assign(key, c(2)))
                emit(edge, v(table), v(key))
                export, imported = binding.branch(eq(v(category), c(2)))
                emit(export, c(6), v(magnitude))
                emit(imported, c(7), v(magnitude))
                build.edge(g.assign(index, op("add", v(index), c(1))))
                steps.require(eq(v(physical), v(physical_count)), state)
                function, arguments = ((retire_deleted_draft_fn, retire_deleted_draft_args)
                                       if reclaim_deleted_overflow else (inline_draft_function, inline_draft_args))
                edited = steps.declare(g.call(function, arguments,
                    (a(args, 0), a(args, 1), a(args, 2), edits, v(physical_count), a(args, 5), a(args, 6),
                     results, a(args, 7), a(args, 8), a(args, 9), a(args, 10),
                     *((a(args, 12), a(args, 13)) if reclaim_deleted_overflow else ()))),
                    "Validate and stage all planned physical deletes.")
                steps.require(eq(v(edited), v(physical_count)), state)
                steps.edge(g.assign(index, c(0)))
                steps.edge(g.assign(physical, c(0)))
                verify = steps.loop(op("less", v(index), v(count)))
                verify.require(eq(call(9, 14, results, op("multiply", v(physical), c(8))), c(1)), state)
                category = verify.declare(call(9, 14, a(args, 3), op("multiply", v(index), c(24))),
                                          "Identify the next physical result.")
                node, edge = verify.branch(eq(v(category), c(0)))
                node.edge(g.assign(physical, op("add", v(physical), v(node_width))))
                edge.edge(g.assign(physical, op("add", v(physical), c(1))))
                verify.edge(g.assign(index, op("add", v(index), c(1))))
                steps.edge(call(9, 15, a(args, 11), c(0), v(nodes)))
                steps.edge(call(9, 15, a(args, 11), c(8), v(edges)))
                return
            length = op("multiply", v(physical_count), c(32 if depth == 0 else 8))
            handle = steps.declare(g.native_call(6, 10, length),
                                   "Allocate packed physical deletes." if depth == 0 else "Allocate edit results.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    remove_graph_fn, remove_graph_args = g.function(67, ("int64",) * 12, "int64",
               "Plan and stage node, edge and binding removals with experimental draft validation.",
               remove_graph_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct 24-byte entries: u63 category (0 node, 1 edge, 2 export, 3 import), "
                                     "sign, magnitude; negative edge IDs encode -1-magnitude.",
                                     "Nonnegative maximum operations.",
                                     "Nonnegative maximum catalog record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum total catalog records.",
                                     "Nonnegative maximum total catalog record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving node and edge removal counts."),
               result_intention="Number of removals; nodes, edges and bindings must exist, nodes must not be reserved, "
                                "and node constants are also removed. Caller validates ownership and mapping "
                                "before and after. Discard set and outputs on failure. No indexed updates, "
                                "overflow reclamation or publication.",
               return_argument_intention="Number of logical removals.")

    def check_edge_update_positions(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, packed fields and distinct inputs.")
        s.require(le(c(0), a(args, 3)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 2))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure logical edge fields.")
        count = s.declare(op("divide", v(length), c(56)), "Count complete edge updates.")
        s.require(eq(op("multiply", v(count), c(56)), v(length)), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), f"Locate edge table {table}.")
                 for table in (3, 8, 9)]
        sizes = (4096, 4096, 4096, 32, 88, 56, 0, 0)

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                root, leaf, overflow, envelope32, envelope88, record, empty_physical, empty_rows = scratch
                edge_count = steps.declare(g.call(all_edges_function, all_edges_args,
                    (a(args, 0), *(v(item) for item in roots), a(args, 3), c(0), empty_physical, empty_rows,
                     root, leaf, overflow, envelope32, envelope88, record)), "Count bounded staged edges.")
                steps.require(le(v(edge_count), c((2**63 - 1) // 72)), state)
                physical = steps.declare(g.native_call(6, 10, op("multiply", v(edge_count), c(72))),
                                         "Allocate physical edge records.")
                body, release_physical = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                rows = body.declare(g.native_call(6, 10, op("multiply", v(edge_count), c(40))),
                                    "Allocate simulated primary edge rows.")
                compare, release_rows = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                actual = compare.declare(g.call(all_edges_function, all_edges_args,
                    (a(args, 0), *(v(item) for item in roots), a(args, 3), c(1), v(physical), v(rows),
                     root, leaf, overflow, envelope32, envelope88, record)), "Collect the stable edge view.")
                compare.require(eq(v(actual), v(edge_count)), state)
                index = compare.declare(c(0), "Check each update against earlier updates.")
                updates = compare.loop(op("less", v(index), v(count)))
                offset = op("multiply", v(index), c(56))
                sign = updates.declare(call(9, 14, a(args, 2), offset), "Read the edge ID sign.")
                magnitude = updates.declare(call(9, 14, a(args, 2), op("add", offset, c(8))), "Read edge ID magnitude.")
                source = updates.declare(call(9, 14, a(args, 2), op("add", offset, c(16))), "Read the new source.")
                position_sign = updates.declare(call(9, 14, a(args, 2), op("add", offset, c(40))),
                                                "Read the new position sign.")
                position_magnitude = updates.declare(call(9, 14, a(args, 2), op("add", offset, c(48))),
                                                     "Read the new position magnitude.")
                updates.require(le(v(sign), c(1)), state)
                updates.require(le(v(position_sign), c(1)), state)
                found = updates.declare(c(0), "Track whether the target edge exists.")
                target = updates.declare(c(0), "Track the matching primary row.")
                row = updates.declare(c(0), "Scan every current edge.")
                scan = updates.loop(op("less", v(row), v(edge_count)))
                base = op("multiply", v(row), c(40))
                same = op("multiply",
                          eq(g.native_call(6, 12, v(rows), op("add", base, c(17))), v(sign)),
                          eq(call(9, 14, v(rows), op("add", base, c(32))), v(magnitude)))
                matching, other = scan.branch(eq(same, c(1)))
                matching.require(eq(v(found), c(0)), state)
                matching.edge(g.assign(found, c(1)))
                matching.edge(g.assign(target, v(row)))
                collision = op("multiply", eq(call(9, 14, v(rows), base), v(source)),
                               op("multiply",
                                  eq(g.native_call(6, 12, v(rows), op("add", base, c(16))), v(position_sign)),
                                  eq(call(9, 14, v(rows), op("add", base, c(24))), v(position_magnitude))))
                other.require(eq(collision, c(0)), state)
                scan.edge(g.assign(row, op("add", v(row), c(1))))
                updates.require(eq(v(found), c(1)), state)
                target_offset = op("multiply", v(target), c(40))
                updates.edge(call(9, 15, v(rows), target_offset, v(source)))
                updates.edge(g.native_call(6, 13, v(rows), op("add", target_offset, c(16)), v(position_sign)))
                updates.edge(call(9, 15, v(rows), op("add", target_offset, c(24)), v(position_magnitude)))
                updates.edge(g.assign(index, op("add", v(index), c(1))))
                release_rows.edge(g.native_call(6, 17, v(rows)))
                body.edge(g.call(BUILTINS["scoped_cleanup"],
                                 (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                 (compare.block, release_rows.block)))
                release_physical.edge(g.native_call(6, 17, v(physical)))
                steps.edge(g.call(BUILTINS["scoped_cleanup"],
                                  (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                  (body.block, release_physical.block)))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[depth])),
                                   f"Allocate edge-position workspace {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    update_positions_function, update_positions_args = g.function(69, ("int64",) * 4, "int64",
               "Check existing edge IDs and source-position conflicts for ordered edge updates.",
               check_edge_update_positions,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Distinct packed 56-byte logical edge fields as in operation 58.",
                                     "Nonnegative maximum total scanned edge records."),
               result_intention="Number of checked updates. Simulates earlier source-position changes and rejects "
                                "missing edge IDs and collisions; does not stage edits or check endpoints.",
               return_argument_intention="Number of conflict-free edge updates.")

    def update_edges_draft(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, packed fields and distinct output.")
        s.require(le(c(0), a(args, 4)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical edge fields.")
        count = s.declare(op("divide", v(length), c(56)), "Count complete edge updates.")
        s.require(eq(op("multiply", v(count), c(56)), v(length)), state)
        s.require(le(v(count), a(args, 4)), state)
        s.require(le(v(count), c((2**63 - 1) // 88)), state)
        s.require(eq(g.call(update_positions_function, update_positions_args,
                            (a(args, 0), a(args, 1), a(args, 3), a(args, 7))), v(count)), state)
        nonempty, _ = s.branch(op("less", c(0), v(count)))
        nonempty.require(le(c(56), a(args, 5)), state)
        sizes = (op("multiply", v(count), c(88)), op("multiply", v(count), c(8)), c(56))

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                edits, results, record = scratch
                index = steps.declare(c(0), "Track the next logical edge update.")
                rows = steps.loop(op("less", v(index), v(count)))
                offset = op("multiply", v(index), c(56))
                fields = [rows.declare(call(9, 14, a(args, 3), op("add", offset, c(i * 8))),
                                       f"Read edge field {i + 1}.") for i in range(7)]
                rows.require(le(v(fields[0]), c(1)), state)
                rows.require(le(v(fields[5]), c(1)), state)
                edge_id = rows.declare(v(fields[1]), "Decode the signed edge identifier.")
                position = rows.declare(v(fields[6]), "Decode the signed edge position.")
                negative_id, _ = rows.branch(eq(v(fields[0]), c(1)))
                negative_id.edge(g.assign(edge_id, op("subtract", c(-1), v(fields[1]))))
                negative_position, _ = rows.branch(eq(v(fields[5]), c(1)))
                negative_position.edge(g.assign(position, op("subtract", c(-1), v(fields[6]))))
                rows.edge(call(27, 6, v(edge_id), v(fields[2]), v(fields[3]), v(fields[4]), v(position), record))
                table = rows.declare(c(3), "Select the signed-edge partition.")
                key = rows.declare(v(fields[1]), "Select the positive physical key.")
                negative, nonnegative = rows.branch(eq(v(fields[0]), c(1)))
                minimum, ordinary = negative.branch(eq(v(fields[1]), c(2**63 - 1)))
                minimum.edge(g.assign(table, c(9)))
                minimum.edge(g.assign(key, c(1)))
                ordinary.edge(g.assign(table, c(8)))
                ordinary.edge(g.assign(key, op("add", v(fields[1]), c(1))))
                zero, _ = nonnegative.branch(eq(v(fields[1]), c(0)))
                zero.edge(g.assign(table, c(9)))
                zero.edge(g.assign(key, c(2)))
                dest = op("multiply", v(index), c(88))
                rows.edge(call(9, 15, edits, dest, c(1)))
                rows.edge(call(9, 15, edits, op("add", dest, c(8)), v(table)))
                rows.edge(call(9, 15, edits, op("add", dest, c(16)), v(key)))
                rows.edge(call(9, 15, edits, op("add", dest, c(24)), c(56)))
                rows.edge(g.native_call(6, 15, record, c(0), edits, op("add", dest, c(32)), c(56)))
                rows.edge(g.assign(index, op("add", v(index), c(1))))
                staged = steps.declare(g.call(inline_draft_function, inline_draft_args,
                    (a(args, 0), a(args, 1), a(args, 2), edits, v(count), a(args, 5), a(args, 6), results,
                     a(args, 7), a(args, 8), a(args, 9), a(args, 10))),
                    "Validate and stage all encoded edge updates.")
                steps.require(eq(v(staged), v(count)), state)
                steps.edge(g.assign(index, c(0)))
                verify = steps.loop(op("less", v(index), v(count)))
                verify.require(eq(call(9, 14, results, op("multiply", v(index), c(8))), c(0)), state)
                verify.edge(g.assign(index, op("add", v(index), c(1))))
                return
            handle = steps.declare(g.native_call(6, 10, sizes[depth]),
                                   f"Allocate edge-update workspace {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    update_edges_function, update_edges_args = g.function(68, ("int64",) * 11, "int64",
               "Encode and stage full edge updates with experimental draft validation.",
               update_edges_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct packed 56-byte logical edge fields as in operation 58.",
                                     "Nonnegative maximum edge updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum total catalog records.",
                                     "Nonnegative maximum total catalog record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count."),
               result_intention="Number of updated edges; every ID must already exist and overflow-backed "
                                "values are rejected. Caller validates ownership and mapping before and after. "
                                "Discard the private set and output on failure. No indexed updates or publication.",
               return_argument_intention="Number of updated edges.")

    def update_partial_edges_draft(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, packed updates and distinct output.")
        s.require(le(c(0), a(args, 4)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure partial edge updates.")
        count = s.declare(op("divide", v(length), c(64)), "Count complete partial updates.")
        s.require(eq(op("multiply", v(count), c(64)), v(length)), state)
        s.require(le(v(count), a(args, 4)), state)
        s.require(le(v(count), c((2**63 - 1) // 56)), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), f"Locate edge table {table}.")
                 for table in (3, 8, 9)]
        sizes = (4096, 4096, 4096, 32, 88, 56, 0, 0)

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                root, leaf, overflow, envelope32, envelope88, record, empty_physical, empty_rows = scratch
                edge_count = steps.declare(g.call(all_edges_function, all_edges_args,
                    (a(args, 0), *(v(item) for item in roots), a(args, 7), c(0), empty_physical, empty_rows,
                     root, leaf, overflow, envelope32, envelope88, record)), "Count bounded staged edges.")
                steps.require(le(v(edge_count), c((2**63 - 1) // 72)), state)
                dynamic_sizes = (op("multiply", v(edge_count), c(72)), op("multiply", v(edge_count), c(40)),
                                 op("multiply", v(count), c(56)))

                def allocate_dynamic(current, level, buffers):
                    if level == len(dynamic_sizes):
                        physical, rows, resolved = buffers
                        actual = current.declare(g.call(all_edges_function, all_edges_args,
                            (a(args, 0), *(v(item) for item in roots), a(args, 7), c(1), physical, rows,
                             root, leaf, overflow, envelope32, envelope88, record)), "Collect the stable edge view.")
                        current.require(eq(v(actual), v(edge_count)), state)
                        index = current.declare(c(0), "Resolve updates in their original order.")
                        updates = current.loop(op("less", v(index), v(count)))
                        offset = op("multiply", v(index), c(64))
                        fields = [updates.declare(call(9, 14, a(args, 3), op("add", offset, c(i * 8))),
                                                  f"Read partial edge field {i + 1}.") for i in range(8)]
                        updates.require(le(v(fields[0]), c(1)), state)
                        updates.require(op("less", c(0), v(fields[2])), state)
                        updates.require(le(v(fields[2]), c(15)), state)
                        found = updates.declare(c(0), "Track whether the target edge exists.")
                        target = updates.declare(c(0), "Track the matching physical record.")
                        row = updates.declare(c(0), "Scan current edge records.")
                        scan = updates.loop(op("less", v(row), v(edge_count)))
                        base = op("multiply", v(row), c(72))
                        same = op("multiply",
                                  eq(g.native_call(6, 12, physical, op("add", base, c(24))), v(fields[0])),
                                  eq(call(9, 14, physical, op("add", base, c(32))), v(fields[1])))
                        matching, _ = scan.branch(eq(same, c(1)))
                        matching.require(eq(v(found), c(0)), state)
                        matching.edge(g.assign(found, c(1)))
                        matching.edge(g.assign(target, v(row)))
                        scan.edge(g.assign(row, op("add", v(row), c(1))))
                        updates.require(eq(v(found), c(1)), state)
                        record_offset = op("add", op("multiply", v(target), c(72)), c(16))
                        updates.edge(g.native_call(6, 15, physical, record_offset, record, c(0), c(56)))
                        source = updates.declare(call(9, 14, record, c(24)), "Read the current source.")
                        endpoint = updates.declare(call(9, 14, record, c(32)), "Read the current target.")
                        kind = updates.declare(call(9, 14, record, c(40)), "Read the current kind.")
                        position_sign = updates.declare(g.native_call(6, 12, record, c(9)), "Read the current position sign.")
                        position_magnitude = updates.declare(call(9, 14, record, c(48)),
                                                             "Read the current position magnitude.")
                        for bit, local, field in ((1, source, fields[3]), (2, endpoint, fields[4]),
                                                  (4, kind, fields[5])):
                            present, missing = updates.branch(
                                eq(op("remainder", op("divide", v(fields[2]), c(bit)), c(2)), c(1)))
                            present.edge(g.assign(local, v(field)))
                            missing.require(eq(v(field), c(0)), state)
                        present, missing = updates.branch(
                            eq(op("remainder", op("divide", v(fields[2]), c(8)), c(2)), c(1)))
                        present.require(le(v(fields[6]), c(1)), state)
                        present.edge(g.assign(position_sign, v(fields[6])))
                        present.edge(g.assign(position_magnitude, v(fields[7])))
                        missing.require(eq(v(fields[6]), c(0)), state)
                        missing.require(eq(v(fields[7]), c(0)), state)
                        edge_id = updates.declare(v(fields[1]), "Decode the signed edge identifier.")
                        position = updates.declare(v(position_magnitude), "Decode the signed position.")
                        negative_id, _ = updates.branch(eq(v(fields[0]), c(1)))
                        negative_id.edge(g.assign(edge_id, op("subtract", c(-1), v(fields[1]))))
                        negative_position, _ = updates.branch(eq(v(position_sign), c(1)))
                        negative_position.edge(g.assign(position, op("subtract", c(-1), v(position_magnitude))))
                        updates.edge(call(27, 6, v(edge_id), v(source), v(endpoint), v(kind), v(position), record))
                        updates.edge(g.native_call(6, 15, record, c(0), physical, record_offset, c(56)))
                        destination = op("multiply", v(index), c(56))
                        for i, field in enumerate((v(fields[0]), v(fields[1]), v(source), v(endpoint),
                                                   v(kind), v(position_sign), v(position_magnitude))):
                            updates.edge(call(9, 15, resolved, op("add", destination, c(i * 8)), field))
                        updates.edge(g.assign(index, op("add", v(index), c(1))))
                        staged = current.declare(g.call(update_edges_function, update_edges_args,
                            (a(args, 0), a(args, 1), a(args, 2), resolved, a(args, 4), a(args, 5), a(args, 6),
                             a(args, 7), a(args, 8), a(args, 9), a(args, 10))),
                            "Stage resolved updates with sequential conflict and final draft checks.")
                        current.require(eq(v(staged), v(count)), state)
                        return
                    handle = current.declare(g.native_call(6, 10, dynamic_sizes[level]),
                                             f"Allocate partial-update buffer {level + 1}.")
                    body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                    allocate_dynamic(body, level + 1, (*buffers, v(handle)))
                    cleanup.edge(g.native_call(6, 17, v(handle)))
                    current.edge(g.call(BUILTINS["scoped_cleanup"],
                                        (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                        (body.block, cleanup.block)))

                allocate_dynamic(steps, 0, ())
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[depth])),
                                   f"Allocate partial-update workspace {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    partial_edges_fn, partial_edges_args = g.function(70, ("int64",) * 11, "int64",
               "Resolve and stage ordered partial edge updates with experimental draft validation.",
               update_partial_edges_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct 64-byte entries: edge sign, magnitude, field mask, source, target, "
                                     "kind, position sign, position magnitude. Mask bits 1, 2, 4 and 8 select fields; "
                                     "absent fields are zero.", "Nonnegative maximum updates.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum total catalog records.",
                                     "Nonnegative maximum total catalog record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count."),
               result_intention="Number of updated edges. Earlier partial updates feed later ones. Caller checks "
                                "ownership and mapping; discard private set and output on failure. No indexed "
                                "updates, overflow reclamation or publication.",
               return_argument_intention="Number of updated edges.")

    def update_node_fields_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                 allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (4, 5, 6, 7, 8, 9, 11):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow:
            s.require(le(c(0), a(args, 13)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10))
        if reclaim_old_overflow or allocate_new_overflow:
            handles += (a(args, 12),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure packed node updates.")
        count = s.declare(c(0), "Count completed node updates.")
        s.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        sizes = (16, 4096, 4096, 4096)

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                initial_totals, root, leaf, work = scratch
                steps.edge(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 7), a(args, 5), a(args, 8), a(args, 9),
                     initial_totals)))
                root_id = steps.declare(call(70, 4, a(args, 1), c(2)), "Locate the caller-validated node tree.")
                offset = steps.declare(c(0), "Track the next update header.")
                total = steps.declare(c(0), "Count intention bytes in the update stream.")
                updates = steps.loop(op("less", v(offset), v(length)))
                updates.require(op("less", v(count), a(args, 4)), state)
                updates.require(le(c(32), op("subtract", v(length), v(offset))), state)
                category = updates.declare(call(9, 14, a(args, 3), v(offset)), "Read intention or activation.")
                node = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read node ID.")
                value = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(16))), "Read activation.")
                payload_length = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(24))),
                                                 "Read intention byte length.")
                updates.edge(g.assign(offset, op("add", v(offset), c(32))))
                updates.require(le(v(category), c(1)), state)
                updates.require(op("less", c(0), v(node)), state)
                updates.require(le(v(payload_length), op("subtract", v(length), v(offset))), state)
                updates.require(le(v(payload_length), op("subtract", a(args, 11), v(total))), state)
                updates.edge(g.assign(total, op("add", v(total), v(payload_length))))
                intention, activation = updates.branch(eq(v(category), c(0)))
                intention.require(eq(v(value), c(0)), state)
                activation.require(le(v(value), c(1)), state)
                activation.require(eq(v(payload_length), c(0)), state)
                updates.edge(call(18, 4, a(args, 0), v(root_id), root))
                child = updates.declare(call(14, 3, root, v(node)), "Route to the existing node.")
                updates.edge(call(18, 4, a(args, 0), v(child), leaf))
                updates.require(le(c(0), call(13, 2, leaf, v(node))), state)
                old_length = updates.declare(call(13, 3, leaf, v(node)), "Measure the current node envelope.")
                old_envelope = updates.declare(g.native_call(6, 10, v(old_length)), "Allocate the current envelope.")
                read, release_envelope = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                read.edge(call(13, 4, leaf, v(node), v(old_envelope), c(0)))
                if not reclaim_old_overflow:
                    read.require(eq(call(23, 3, v(old_envelope)), c(0)), state)
                if reclaim_old_overflow:
                    first_page = read.declare(c(0), "Track the replaced overflow chain, if any.")
                old_size = read.declare(call(23, 4, v(old_envelope)), "Measure the inline node record.")
                read.require(le(c(32), v(old_size)), state)
                read.require(le(v(old_size), a(args, 5)), state)
                old_record = read.declare(g.native_call(6, 10, v(old_size)), "Allocate the current node record.")
                body, release_record = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                if reclaim_old_overflow:
                    inline, external = body.branch(eq(call(23, 3, v(old_envelope)), c(0)))
                    inline.edge(call(23, 6, v(old_envelope), c(0), v(old_record), c(0), v(old_size)))
                    external.edge(g.assign(first_page, call(23, 5, v(old_envelope))))
                    overflow = external.declare(g.native_call(6, 10, c(4096)), "Allocate overflow read scratch.")
                    read_chain, release_overflow = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                    read_chain.require(eq(call(21, 5, a(args, 0), v(first_page), v(overflow), v(old_record), c(0)),
                                          v(old_size)), state)
                    release_overflow.edge(g.native_call(6, 17, v(overflow)))
                    external.edge(g.call(BUILTINS["scoped_cleanup"],
                                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                         (read_chain.block, release_overflow.block)))
                else:
                    body.edge(call(23, 6, v(old_envelope), c(0), v(old_record), c(0), v(old_size)))
                kind = body.declare(call(27, 3, v(old_record)), "Read the unchanged node kind.")
                active = body.declare(g.native_call(6, 12, v(old_record), c(9)), "Read current activation.")
                text = body.declare(v(old_record), "Select current or replacement intention bytes.")
                text_offset = body.declare(c(32), "Select the intention offset.")
                text_length = body.declare(op("subtract", v(old_size), c(32)), "Select the intention length.")
                replace, toggle = body.branch(eq(v(category), c(0)))
                replace.edge(g.assign(text, a(args, 3)))
                replace.edge(g.assign(text_offset, v(offset)))
                replace.edge(g.assign(text_length, v(payload_length)))
                toggle.edge(g.assign(active, v(value)))
                if not allocate_new_overflow:
                    body.require(le(v(text_length), c(4008 - 32)), state)
                    body.require(le(op("add", v(text_length), c(32)), a(args, 5)), state)
                else:
                    body.require(le(v(text_length), op("subtract", a(args, 5), c(32))), state)
                if allocate_new_overflow:
                    overflow, inline = body.branch(op("less", c(4008 - 32), v(text_length)))
                    result = overflow.declare(g.call(auto_node_overflow_fn, auto_node_overflow_args,
                        (a(args, 0), a(args, 12), v(root_id), v(node), v(kind), v(active),
                         v(text), v(text_offset), v(text_length), a(args, 2), a(args, 6), a(args, 13))),
                        "Plan and stage the replacement overflow node.")
                    overflow.require(eq(v(result), c(0)), state)
                else:
                    inline = body
                new_record = inline.declare(g.native_call(6, 10, op("add", v(text_length), c(32))),
                                            "Allocate the replacement node record.")
                encode, release_new = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                new_envelope = encode.declare(g.native_call(6, 10, op("add", v(text_length), c(64))),
                                              "Allocate the replacement envelope.")
                stage, release_new_envelope = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                result = stage.declare(g.call(stage_node_fields_fn, stage_node_fields_args,
                    (a(args, 0), v(root_id), v(node), v(kind), v(active), v(text), v(text_offset), v(text_length),
                     v(new_record), root, leaf, work, v(new_envelope), a(args, 2))),
                    "Encode and replace the existing inline node.")
                if compact_replacement:
                    retry, _ = stage.branch(eq(v(result), c(-1)))
                    retry.edge(g.assign(result, g.call(inline_replacing_fn, inline_replacing_args,
                        (a(args, 0), v(root_id), v(node), v(new_record), root, leaf, work, v(new_envelope),
                         c(2), a(args, 6)))))
                stage.require(eq(v(result), c(0)), state)
                if reclaim_old_overflow and not allocate_new_overflow:
                    retire, _ = stage.branch(op("less", c(0), v(first_page)))
                    retire.edge(g.call(retire_overflow_scoped_fn, retire_overflow_scoped_args,
                                       (a(args, 0), a(args, 12), v(first_page), a(args, 13))))
                if not allocate_new_overflow:
                    stage.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
                release_new_envelope.edge(g.native_call(6, 17, v(new_envelope)))
                encode.edge(g.call(BUILTINS["scoped_cleanup"],
                                   (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                   (stage.block, release_new_envelope.block)))
                release_new.edge(g.native_call(6, 17, v(new_record)))
                inline.edge(g.call(BUILTINS["scoped_cleanup"],
                                   (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                   (encode.block, release_new.block)))
                if reclaim_old_overflow and allocate_new_overflow:
                    retire, _ = body.branch(op("less", c(0), v(first_page)))
                    retire.edge(g.call(retire_overflow_scoped_fn, retire_overflow_scoped_args,
                                       (a(args, 0), a(args, 12), v(first_page), a(args, 13))))
                if allocate_new_overflow:
                    body.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
                release_record.edge(g.native_call(6, 17, v(old_record)))
                read.edge(g.call(BUILTINS["scoped_cleanup"],
                                 (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                 (body.block, release_record.block)))
                release_envelope.edge(g.native_call(6, 17, v(old_envelope)))
                updates.edge(g.call(BUILTINS["scoped_cleanup"],
                                    (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                    (read.block, release_envelope.block)))
                updates.edge(g.assign(offset, op("add", v(offset), v(payload_length))))
                updates.edge(g.assign(count, op("add", v(count), c(1))))
                steps.edge(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 7), a(args, 5), a(args, 8), a(args, 9),
                     a(args, 10))))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[depth])),
                                   f"Allocate node-update workspace {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    update_node_fields_fn, update_node_fields_args = g.function(71, ("int64",) * 12, "int64",
               "Stage ordered node intention and activation updates with experimental draft validation.",
               update_node_fields_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct entries: u63 category (0 intention, 1 activation), node ID, value, "
                                     "payload length and UTF-8 payload; unused value or length is zero.",
                                     "Nonnegative maximum updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum total catalog records.",
                                     "Nonnegative maximum total catalog record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes."),
               result_intention="Number of updates; each node must exist. Caller validates ownership and mapping; "
                                "discard private set and output on failure. No indexed changes, splitting, "
                                "overflow reclamation or publication.",
               return_argument_intention="Number of staged node updates.")

    for operation in (4, 5, 7, 8):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call source library 36:{operation}.")
        prototype, definitions = g.prototype(("int64",), "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 36,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[36, operation] = function, definitions

    def update_metadata_draft(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (4, 5, 6, 7, 8, 9):
            s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure packed metadata updates.")
        count = s.declare(c(0), "Count completed metadata updates.")
        s.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        sizes = (16, 4096, 4096, 4096, 40, 72)

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                initial_totals, root, leaf, work, record, envelope = scratch
                steps.edge(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 7), a(args, 5), a(args, 8), a(args, 9),
                     initial_totals)))
                nonempty, _ = steps.branch(op("less", c(0), v(length)))
                root_id = nonempty.declare(call(70, 4, a(args, 1), c(1)), "Locate the metadata tree.")
                nonempty.edge(call(18, 4, a(args, 0), v(root_id), root))
                child = nonempty.declare(call(14, 3, root, c(1)), "Route to the singleton metadata record.")
                nonempty.edge(call(18, 4, a(args, 0), v(child), leaf))
                nonempty.require(le(c(0), call(13, 2, leaf, c(1))), state)
                nonempty.require(eq(call(13, 3, leaf, c(1)), c(72)), state)
                nonempty.edge(call(13, 4, leaf, c(1), envelope, c(0)))
                nonempty.require(eq(call(23, 3, envelope), c(0)), state)
                nonempty.edge(call(23, 6, envelope, c(0), record, c(0), c(40)))
                entry_flag = nonempty.declare(call(36, 3, record), "Read the entry presence.")
                entry = nonempty.declare(call(36, 6, record), "Read the entry ID.")
                language_flag = nonempty.declare(call(36, 4, record), "Read the language presence.")
                language = nonempty.declare(call(36, 7, record), "Read the language version.")
                library_flag = nonempty.declare(call(36, 5, record), "Read the library presence.")
                library = nonempty.declare(call(36, 8, record), "Read the library ID.")
                offset = nonempty.declare(c(0), "Track the next update.")
                updates = nonempty.loop(op("less", v(offset), v(length)))
                updates.require(op("less", v(count), a(args, 4)), state)
                updates.require(le(c(16), op("subtract", v(length), v(offset))), state)
                category = updates.declare(call(9, 14, a(args, 3), v(offset)), "Read the update category.")
                value = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read the value.")
                updates.require(le(v(category), c(1)), state)
                update_entry, update_library = updates.branch(eq(v(category), c(0)))
                update_entry.edge(g.assign(entry, v(value)))
                update_entry.edge(g.assign(entry_flag, eq(eq(v(value), c(0)), c(0))))
                update_library.require(op("less", c(0), v(value)), state)
                update_library.edge(g.assign(library_flag, c(1)))
                update_library.edge(g.assign(library, v(value)))
                updates.edge(g.assign(offset, op("add", v(offset), c(16))))
                updates.edge(g.assign(count, op("add", v(count), c(1))))
                result = nonempty.declare(g.call(stage_metadata_fields_fn, stage_metadata_fields_args,
                    (a(args, 0), v(root_id), v(entry_flag), v(entry), v(language_flag), v(language),
                     v(library_flag), v(library), record, root, leaf, work, envelope)),
                    "Encode and replace the singleton metadata.")
                nonempty.require(eq(v(result), c(0)), state)
                nonempty.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
                steps.edge(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 7), a(args, 5), a(args, 8), a(args, 9),
                     a(args, 10))))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[depth])),
                                   f"Allocate metadata-update workspace {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    update_metadata_fn, update_metadata_args = g.function(72, ("int64",) * 11, "int64",
               "Stage ordered metadata updates with experimental draft validation.",
               update_metadata_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct 16-byte entries: u63 category (0 entry, 1 library ID), value. "
                                     "An entry value of zero means absent.", "Nonnegative maximum updates.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum total catalog records.",
                                     "Nonnegative maximum total catalog record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count."),
               result_intention="Number of updates; the final entry must exist. Caller validates ownership and mapping; "
                                "discard private set and output on failure. No indexed changes, splitting, "
                                "overflow reclamation or publication.",
               return_argument_intention="Number of staged metadata updates.")

    def update_constants_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                               allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (4, 5, 6, 7, 8, 9, 11):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow:
            s.require(le(c(0), a(args, 13)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10))
        if reclaim_old_overflow or allocate_new_overflow:
            handles += (a(args, 12),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure packed constant updates.")
        count = s.declare(c(0), "Count completed constant updates.")
        s.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
        sizes = (16, 4096, 4096, 4096)

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                initial_totals, root, leaf, work = scratch
                steps.edge(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 7), a(args, 5), a(args, 8), a(args, 9),
                     initial_totals)))
                offset = steps.declare(c(0), "Track the next update header.")
                total = steps.declare(c(0), "Count encoded constant bytes.")
                updates = steps.loop(op("less", v(offset), v(length)))
                updates.require(op("less", v(count), a(args, 4)), state)
                updates.require(le(c(40), op("subtract", v(length), v(offset))), state)
                table = updates.declare(call(9, 14, a(args, 3), v(offset)), "Read the constant table.")
                node = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read the node ID.")
                sign = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(16))), "Read integer sign.")
                magnitude = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(24))),
                                            "Read integer magnitude.")
                payload_length = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(32))),
                                                 "Read the constant payload length.")
                updates.edge(g.assign(offset, op("add", v(offset), c(40))))
                valid_table = op("add", eq(v(table), c(4)), op("add", eq(v(table), c(5)), eq(v(table), c(10))))
                updates.require(eq(valid_table, c(1)), state)
                bytes_table, _ = updates.branch(eq(v(table), c(10)))
                bytes_table.require(eq(a(args, 2), c(10)), state)
                updates.require(op("less", c(0), v(node)), state)
                updates.require(le(v(payload_length), op("subtract", v(length), v(offset))), state)
                if allocate_new_overflow:
                    updates.require(le(c(16), a(args, 5)), state)
                    updates.require(le(v(payload_length), op("subtract", a(args, 5), c(16))), state)
                else:
                    updates.require(le(v(payload_length), c(4008 - 16)), state)
                record_length = updates.declare(op("add", c(16), v(payload_length)), "Measure the new record.")
                integer, variable = updates.branch(eq(v(table), c(4)))
                integer.require(le(v(sign), c(1)), state)
                integer.require(eq(v(payload_length), c(0)), state)
                integer.edge(g.assign(record_length, c(24)))
                variable.require(eq(v(sign), c(0)), state)
                variable.require(eq(v(magnitude), c(0)), state)
                updates.require(le(v(record_length), a(args, 5)), state)
                updates.require(le(v(record_length), op("subtract", a(args, 11), v(total))), state)
                updates.edge(g.assign(total, op("add", v(total), v(record_length))))
                root_id = updates.declare(call(70, 4, a(args, 1), v(table)), "Locate the constant tree.")
                updates.edge(call(18, 4, a(args, 0), v(root_id), root))
                child = updates.declare(call(14, 3, root, v(node)), "Route to the constant record.")
                updates.edge(call(18, 4, a(args, 0), v(child), leaf))
                if reclaim_old_overflow:
                    first_page = updates.declare(c(0), "Track the replaced overflow chain, if any.")
                exists, _ = updates.branch(le(c(0), call(13, 2, leaf, v(node))))
                if reclaim_old_overflow:
                    old_length = exists.declare(call(13, 3, leaf, v(node)), "Measure the current envelope.")
                    old_envelope = exists.declare(g.native_call(6, 10, v(old_length)),
                                                  "Allocate the current constant envelope.")
                    read_old, release_old = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                    read_old.edge(call(13, 4, leaf, v(node), v(old_envelope), c(0)))
                    external, _ = read_old.branch(eq(call(23, 3, v(old_envelope)), c(1)))
                    external.edge(g.assign(first_page, call(23, 5, v(old_envelope))))
                    release_old.edge(g.native_call(6, 17, v(old_envelope)))
                    exists.edge(g.call(BUILTINS["scoped_cleanup"],
                                       (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                       (read_old.block, release_old.block)))
                else:
                    exists.require(op("less", c(32), call(13, 3, leaf, v(node))), state)
                if allocate_new_overflow:
                    overflow, inline = updates.branch(op("less", c(4008), v(record_length)))
                    result = overflow.declare(g.call(auto_constant_overflow_fn, auto_constant_overflow_args,
                        (a(args, 0), a(args, 12), v(root_id), v(node), v(table), a(args, 3), v(offset),
                         v(payload_length), a(args, 2), a(args, 6), a(args, 13))),
                        "Plan and stage the replacement overflow constant.")
                    overflow.require(le(c(0), v(result)), state)
                else:
                    inline = updates
                record = inline.declare(g.native_call(6, 10, v(record_length)), "Allocate the replacement record.")
                encode, release_record = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                envelope = encode.declare(g.native_call(6, 10, op("add", v(record_length), c(32))),
                                          "Allocate the replacement envelope.")
                stage, release_envelope = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                result = stage.declare(c(-1), "Track the staging result.")
                integer_stage, variable_stage = stage.branch(eq(v(table), c(4)))
                integer_value = integer_stage.declare(v(magnitude), "Decode the signed integer.")
                negative, _ = integer_stage.branch(eq(v(sign), c(1)))
                negative.edge(g.assign(integer_value, op("subtract", op("subtract", c(0), v(magnitude)), c(1))))
                integer_stage.edge(g.assign(result, g.call(stage_integer_fields_fn, stage_integer_fields_args,
                    (a(args, 0), v(root_id), v(node), v(integer_value), v(record), root, leaf, work, v(envelope)))))
                variable_stage.edge(g.assign(result, g.call(stage_constant_fields_fn, stage_constant_fields_args,
                    (a(args, 0), v(root_id), v(node), a(args, 3), v(offset), v(payload_length), v(record),
                     root, leaf, work, v(envelope), v(table), a(args, 2)))))
                if compact_replacement:
                    retry, _ = stage.branch(eq(v(result), c(-1)))
                    retry.edge(g.assign(result, g.call(inline_replacing_fn, inline_replacing_args,
                        (a(args, 0), v(root_id), v(node), v(record), root, leaf, work, v(envelope),
                         v(table), a(args, 6)))))
                stage.require(le(c(0), v(result)), state)
                if reclaim_old_overflow and not allocate_new_overflow:
                    retire, _ = stage.branch(op("less", c(0), v(first_page)))
                    retire.edge(g.call(retire_overflow_scoped_fn, retire_overflow_scoped_args,
                                       (a(args, 0), a(args, 12), v(first_page), a(args, 13))))
                if not allocate_new_overflow:
                    stage.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
                release_envelope.edge(g.native_call(6, 17, v(envelope)))
                encode.edge(g.call(BUILTINS["scoped_cleanup"],
                                   (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                   (stage.block, release_envelope.block)))
                release_record.edge(g.native_call(6, 17, v(record)))
                inline.edge(g.call(BUILTINS["scoped_cleanup"],
                                   (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                   (encode.block, release_record.block)))
                if reclaim_old_overflow and allocate_new_overflow:
                    retire, _ = updates.branch(op("less", c(0), v(first_page)))
                    retire.edge(g.call(retire_overflow_scoped_fn, retire_overflow_scoped_args,
                                       (a(args, 0), a(args, 12), v(first_page), a(args, 13))))
                if allocate_new_overflow:
                    updates.require(le(call(18, 3, a(args, 0)), a(args, 6)), state)
                updates.edge(g.assign(offset, op("add", v(offset), v(payload_length))))
                updates.edge(g.assign(count, op("add", v(count), c(1))))
                steps.edge(g.call(draft_scoped_function, draft_scoped_args,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 7), a(args, 5), a(args, 8), a(args, 9),
                     a(args, 10))))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[depth])),
                                   f"Allocate constant-update workspace {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    update_constants_fn, update_constants_args = g.function(73, ("int64",) * 12, "int64",
               "Stage ordered constant updates with experimental draft validation.",
               update_constants_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct entries: u63 table, node ID, integer sign, integer magnitude, "
                                     "payload length and text/byte payload. Unused fields are zero.",
                                     "Nonnegative maximum updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum total catalog records.",
                                     "Nonnegative maximum total catalog record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Number of updates; caller validates ownership and mapping and discards private set "
                                "and output on failure. No indexed changes, splitting, overflow reclamation "
                                "or publication.",
               return_argument_intention="Number of staged constant updates.")

    def resolve_string_constant_table(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        s.require(op("less", c(0), a(args, 3)), state)
        s.require(le(c(0), a(args, 4)), state)
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        table = s.declare(c(0), "Select the text or byte constant table.")
        sizes = (4096, 4096, 4096)

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                root, leaf, overflow = scratch
                root_id = steps.declare(call(70, 4, a(args, 1), c(2)), "Locate the node tree.")
                steps.edge(call(18, 4, a(args, 0), v(root_id), root))
                child = steps.declare(call(14, 3, root, a(args, 3)), "Route to the node.")
                steps.edge(call(18, 4, a(args, 0), v(child), leaf))
                steps.require(le(c(0), call(13, 2, leaf, a(args, 3))), state)
                length = steps.declare(call(13, 3, leaf, a(args, 3)), "Measure the node envelope.")
                envelope = steps.declare(g.native_call(6, 10, v(length)), "Allocate the node envelope.")
                read, release_envelope = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                read.edge(call(13, 4, leaf, a(args, 3), v(envelope), c(0)))
                record_size = read.declare(call(23, 4, v(envelope)), "Measure the node record.")
                read.require(le(v(record_size), a(args, 4)), state)
                record = read.declare(g.native_call(6, 10, v(record_size)), "Allocate the node record.")
                body, release_record = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                envelope_kind = body.declare(call(23, 3, v(envelope)), "Select inline or overflow reading.")
                inline, external = body.branch(eq(v(envelope_kind), c(0)))
                inline.edge(call(23, 6, v(envelope), c(0), v(record), c(0), v(record_size)))
                first = external.declare(call(23, 5, v(envelope)), "Read the first overflow page.")
                external.require(eq(call(21, 5, a(args, 0), v(first), overflow, v(record), c(0)),
                                    v(record_size)), state)
                node_kind = body.declare(call(27, 3, v(record)), "Read the constant node kind.")
                text, other = body.branch(eq(v(node_kind), c(int(K.TEXT_CONSTANT))))
                text.edge(g.assign(table, c(5)))
                other.require(eq(v(node_kind), c(int(K.BYTES_CONSTANT))), state)
                other.require(eq(a(args, 2), c(10)), state)
                other.edge(g.assign(table, c(10)))
                release_record.edge(g.native_call(6, 17, v(record)))
                read.edge(g.call(BUILTINS["scoped_cleanup"],
                                 (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                 (body.block, release_record.block)))
                release_envelope.edge(g.native_call(6, 17, v(envelope)))
                steps.edge(g.call(BUILTINS["scoped_cleanup"],
                                  (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                  (read.block, release_envelope.block)))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[depth])),
                                   f"Allocate constant-kind workspace {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(table), s.position

    resolve_string_constant_fn, resolve_string_constant_args = g.function(74, ("int64",) * 5, "int64",
               "Resolve the constant table for an existing text or byte node.",
               resolve_string_constant_table,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Catalog table count, nine or ten.", "Positive existing node ID.",
                                     "Nonnegative maximum node record bytes."),
               result_intention="Table 5 for text or 10 for bytes. Caller validates ownership, mapping and the "
                                "full draft; scratch is scoped and no data is staged.",
               return_argument_intention="Text or byte constant table ID.")

    def decode_constant_hex(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check distinct buffers and exact output size.")
        s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure hexadecimal input.")
        s.require(eq(op("remainder", v(length), c(2)), c(0)), state)
        count = s.declare(op("divide", v(length), c(2)), "Count decoded bytes.")
        s.require(eq(g.native_call(6, 11, a(args, 1)), v(count)), state)
        index = s.declare(c(0), "Decode each hexadecimal pair.")
        pairs = s.loop(op("less", v(index), v(count)))
        nibbles = []
        for offset in (0, 1):
            position = op("add", op("multiply", v(index), c(2)), c(offset))
            char = pairs.declare(g.native_call(6, 12, a(args, 0), position), "Read one ASCII hex digit.")
            nibble = pairs.declare(c(0), "Decode one hexadecimal nibble.")
            digit_range = op("multiply", le(c(48), v(char)), le(v(char), c(57)))
            digit, letter = pairs.branch(eq(digit_range, c(1)))
            digit.edge(g.assign(nibble, op("subtract", v(char), c(48))))
            upper_range = op("multiply", le(c(65), v(char)), le(v(char), c(70)))
            upper, lower = letter.branch(eq(upper_range, c(1)))
            upper.edge(g.assign(nibble, op("subtract", v(char), c(55))))
            lower.require(le(c(97), v(char)), state)
            lower.require(le(v(char), c(102)), state)
            lower.edge(g.assign(nibble, op("subtract", v(char), c(87))))
            nibbles.append(v(nibble))
        pairs.edge(g.native_call(6, 13, a(args, 1), v(index),
                                 op("add", op("multiply", nibbles[0], c(16)), nibbles[1])))
        pairs.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    decode_constant_hex_fn, decode_constant_hex_args = g.function(75, ("int64",) * 2, "int64",
               "Decode an even-length ASCII hexadecimal byte constant.",
               decode_constant_hex,
               parameter_intentions=("Distinct input buffer containing ASCII hexadecimal pairs.",
                                     "Distinct output buffer, exactly half the input length."),
               result_intention="Decoded byte count; discard output on invalid input or failure.",
               return_argument_intention="Number of decoded bytes.")

    def plan_constant_updates_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                    allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (4, 5, 6, 7, 8, 9, 11):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow:
            s.require(le(c(0), a(args, 13)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10))
        if reclaim_old_overflow or allocate_new_overflow:
            handles += (a(args, 12),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical constant updates.")
        header_budget = s.declare(v(length), "Bound packed headers without multiplication overflow.")
        bounded, _ = s.branch(le(a(args, 4), op("divide", v(length), c(40))))
        bounded.edge(g.assign(header_budget, op("multiply", a(args, 4), c(40))))
        payload_budget = s.declare(op("subtract", v(length), v(header_budget)), "Bound possible input payload.")
        minimum_payload = op("add", op("divide", v(payload_budget), c(2)),
                             op("remainder", v(payload_budget), c(2)))
        s.require(le(minimum_payload, a(args, 11)), state)
        count = s.declare(c(0), "Count planned constant updates.")
        initial = s.declare(g.native_call(6, 10, c(16)), "Allocate initial draft totals.")
        initial_body, release_initial = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        initial_body.edge(g.call(draft_scoped_function, draft_scoped_args,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 7), a(args, 5), a(args, 8), a(args, 9), v(initial))))
        planned = initial_body.declare(g.native_call(6, 10, v(length)), "Allocate packed physical fields.")
        plan, release_planned = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        offset = plan.declare(c(0), "Track the next logical update.")
        written = plan.declare(c(0), "Track packed physical bytes.")
        minimum_total = plan.declare(c(0), "Bound planned encoded bytes before decoding.")
        updates = plan.loop(op("less", v(offset), v(length)))
        updates.require(op("less", v(count), a(args, 4)), state)
        updates.require(le(c(40), op("subtract", v(length), v(offset))), state)
        node = updates.declare(call(9, 14, a(args, 3), v(offset)), "Read the constant node ID.")
        category = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read the input category.")
        sign = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(16))), "Read the integer sign.")
        magnitude = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(24))),
                                    "Read the integer magnitude.")
        payload_length = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(32))),
                                         "Read the UTF-8 input length.")
        updates.edge(g.assign(offset, op("add", v(offset), c(40))))
        updates.require(op("less", c(0), v(node)), state)
        updates.require(le(v(category), c(1)), state)
        updates.require(le(v(payload_length), op("subtract", v(length), v(offset))), state)
        minimum = updates.declare(op("add", c(16), op("divide", v(payload_length), c(2))),
                                  "Bound the minimum encoded record size.")
        integer_minimum, _ = updates.branch(eq(v(category), c(0)))
        integer_minimum.edge(g.assign(minimum, c(24)))
        updates.require(le(v(minimum), op("subtract", a(args, 11), v(minimum_total))), state)
        updates.edge(g.assign(minimum_total, op("add", v(minimum_total), v(minimum))))
        table = updates.declare(c(4), "Select the constant table.")
        encoded_length = updates.declare(v(payload_length), "Select the physical payload length.")
        integer, string = updates.branch(eq(v(category), c(0)))
        integer.require(le(v(sign), c(1)), state)
        integer.require(eq(v(payload_length), c(0)), state)
        string.require(eq(v(sign), c(0)), state)
        string.require(eq(v(magnitude), c(0)), state)
        string.edge(g.assign(table, g.call(resolve_string_constant_fn, resolve_string_constant_args,
                                          (a(args, 0), a(args, 1), a(args, 2), v(node), a(args, 5)))))
        text, binary = string.branch(eq(v(table), c(5)))
        text.edge(g.native_call(6, 15, a(args, 3), v(offset), v(planned), op("add", v(written), c(40)),
                                v(payload_length)))
        binary.require(eq(op("remainder", v(payload_length), c(2)), c(0)), state)
        binary.edge(g.assign(encoded_length, op("divide", v(payload_length), c(2))))
        hex_source = binary.declare(g.native_call(6, 10, v(payload_length)), "Allocate hexadecimal input.")
        copy_hex, release_hex = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        copy_hex.edge(g.native_call(6, 15, a(args, 3), v(offset), v(hex_source), c(0), v(payload_length)))
        decoded = copy_hex.declare(g.native_call(6, 10, v(encoded_length)), "Allocate decoded bytes.")
        decode, release_decoded = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        decode.require(eq(g.call(decode_constant_hex_fn, decode_constant_hex_args,
                                 (v(hex_source), v(decoded))), v(encoded_length)), state)
        decode.edge(g.native_call(6, 15, v(decoded), c(0), v(planned), op("add", v(written), c(40)),
                                  v(encoded_length)))
        release_decoded.edge(g.native_call(6, 17, v(decoded)))
        copy_hex.edge(g.call(BUILTINS["scoped_cleanup"],
                             (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                             (decode.block, release_decoded.block)))
        release_hex.edge(g.native_call(6, 17, v(hex_source)))
        binary.edge(g.call(BUILTINS["scoped_cleanup"],
                           (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                           (copy_hex.block, release_hex.block)))
        for index, field in enumerate((v(table), v(node), v(sign), v(magnitude), v(encoded_length))):
            updates.edge(call(9, 15, v(planned), op("add", v(written), c(index * 8)), field))
        updates.edge(g.assign(written, op("add", v(written), op("add", c(40), v(encoded_length)))))
        updates.edge(g.assign(offset, op("add", v(offset), v(payload_length))))
        updates.edge(g.assign(count, op("add", v(count), c(1))))
        exact = plan.declare(g.native_call(6, 10, v(written)), "Allocate the exact physical stream.")
        stage, release_exact = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        stage.edge(g.native_call(6, 15, v(planned), c(0), v(exact), c(0), v(written)))
        if allocate_new_overflow:
            function, arguments = allocated_constant_physical[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_retire_constants_fn, compact_retire_constants_args)
                                   if compact_replacement else (retire_constants_fn, retire_constants_args))
        else:
            function, arguments = ((compact_constants_fn, compact_constants_args) if compact_replacement else
                                   (update_constants_fn, update_constants_args))
        result = stage.declare(g.call(function, arguments,
            (a(args, 0), a(args, 1), a(args, 2), v(exact), a(args, 4), a(args, 5), a(args, 6),
             a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11),
             *((a(args, 12), a(args, 13)) if reclaim_old_overflow or allocate_new_overflow else ()))),
             "Stage the planned constant updates.")
        stage.require(eq(v(result), v(count)), state)
        release_exact.edge(g.native_call(6, 17, v(exact)))
        plan.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (stage.block, release_exact.block)))
        release_planned.edge(g.native_call(6, 17, v(planned)))
        initial_body.edge(g.call(BUILTINS["scoped_cleanup"],
                                 (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                 (plan.block, release_planned.block)))
        release_initial.edge(g.native_call(6, 17, v(initial)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (initial_body.block, release_initial.block)))
        return v(count), s.position

    plan_constant_updates_fn, plan_constant_updates_args = g.function(76, ("int64",) * 12, "int64",
               "Resolve and stage ordered logical constant updates.",
               plan_constant_updates_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct entries: u63 node ID, input category (0 integer, 1 string), sign, "
                                     "magnitude, UTF-8 byte length and payload. Unused fields are zero.",
                                     "Nonnegative maximum updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum total catalog records.",
                                     "Nonnegative maximum total catalog record bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Number of updates; planner scratch is bounded by the operation and encoded-byte "
                                "limits. Caller validates ownership and mapping and discards private set and output "
                                "on failure. No indexed changes, splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged constant updates.")

    def stage_property_groups_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                    allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (6, 7, 8, 9, 10, 11, 13, 14):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow:
            s.require(le(c(0), a(args, 16)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 12)))
        if reclaim_old_overflow or allocate_new_overflow:
            handles += (a(args, 15),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        count = s.declare(c(0), "Count staged property updates.")
        scratch = s.declare(g.native_call(6, 10, c(16)), "Allocate intermediate draft totals.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        if allocate_new_overflow:
            node_function, node_arguments = allocated_node_updates[compact_replacement, reclaim_old_overflow]
            constant_function, constant_arguments = allocated_constant_logical[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            node_function, node_arguments = ((compact_retire_nodes_fn, compact_retire_nodes_args)
                                              if compact_replacement else (retire_nodes_fn, retire_nodes_args))
            constant_function, constant_arguments = ((compact_retire_logical_fn, compact_retire_logical_args)
                if compact_replacement else (retire_logical_fn, retire_logical_args))
        else:
            node_function, node_arguments = ((compact_nodes_fn, compact_nodes_args) if compact_replacement else
                                             (update_node_fields_fn, update_node_fields_args))
            constant_function, constant_arguments = ((compact_logical_constants_fn, compact_logical_constants_args)
                                                      if compact_replacement else
                                                      (plan_constant_updates_fn, plan_constant_updates_args))
        nodes = body.declare(g.call(node_function, node_arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 6), a(args, 7), a(args, 8),
             a(args, 9), a(args, 10), a(args, 11), v(scratch), a(args, 13),
             *((a(args, 15), a(args, 16)) if reclaim_old_overflow or allocate_new_overflow else ()))),
            "Stage ordered node updates.")
        remaining = body.declare(op("subtract", a(args, 6), v(nodes)), "Bound remaining operations.")
        constants = body.declare(g.call(constant_function, constant_arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 4), v(remaining), a(args, 7), a(args, 8),
             a(args, 9), a(args, 10), a(args, 11), v(scratch), a(args, 14),
             *((a(args, 15), a(args, 16)) if reclaim_old_overflow or allocate_new_overflow else ()))),
            "Stage ordered constant updates.")
        body.edge(g.assign(remaining, op("subtract", v(remaining), v(constants))))
        metadata = body.declare(g.call(update_metadata_fn, update_metadata_args,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 5), v(remaining), a(args, 7), a(args, 8),
             a(args, 9), a(args, 10), a(args, 11), a(args, 12))),
            "Stage ordered metadata updates.")
        body.edge(g.assign(count, op("add", v(nodes), op("add", v(constants), v(metadata)))))
        cleanup.edge(g.native_call(6, 17, v(scratch)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(count), s.position

    stage_property_groups_fn, stage_property_groups_args = g.function(77, ("int64",) * 15, "int64",
               "Stage independent ordered property update groups with draft validation.",
               stage_property_groups_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct node-update stream accepted by operation 71.",
                                     "Distinct logical constant-update stream accepted by operation 76.",
                                     "Distinct metadata-update stream accepted by operation 72.",
                                     "Nonnegative maximum total updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum total catalog bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged updates. Groups are independent and ordered within each stream. "
                                "Caller validates ownership and mapping; discard private set and output on failure. "
                                "No indexed changes, splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged property updates.")

    def plan_property_batch_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                  allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (4, 5, 6, 7, 8, 9, 11, 12):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow:
            s.require(le(c(0), a(args, 14)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10))
        if reclaim_old_overflow or allocate_new_overflow:
            handles += (a(args, 13),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the logical property stream.")
        headers = s.declare(v(length), "Bound entry headers without multiplication overflow.")
        bounded, _ = s.branch(le(a(args, 4), op("divide", v(length), c(56))))
        bounded.edge(g.assign(headers, op("multiply", a(args, 4), c(56))))
        payload = s.declare(op("subtract", v(length), v(headers)), "Bound possible input payload.")
        fits_intention, exceeds_intention = s.branch(le(v(payload), a(args, 11)))
        fits_intention.edge(g.assign(payload, c(0)))
        exceeds_intention.edge(g.assign(payload, op("subtract", v(payload), a(args, 11))))
        minimum_constant = op("add", op("divide", v(payload), c(2)), op("remainder", v(payload), c(2)))
        s.require(le(minimum_constant, a(args, 12)), state)
        count = s.declare(c(0), "Count grouped property updates.")
        offset = s.declare(c(0), "Track the next property entry.")
        node_bytes = s.declare(c(0), "Count packed node bytes.")
        constant_bytes = s.declare(c(0), "Count packed constant bytes.")
        metadata_bytes = s.declare(c(0), "Count packed metadata bytes.")
        updates = s.loop(op("less", v(offset), v(length)))
        updates.require(op("less", v(count), a(args, 4)), state)
        updates.require(le(c(16), op("subtract", v(length), v(offset))), state)
        family = updates.declare(call(9, 14, a(args, 3), v(offset)), "Read the property family.")
        entry_length = updates.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))),
                                       "Read the packed entry length.")
        updates.edge(g.assign(offset, op("add", v(offset), c(16))))
        updates.require(le(v(family), c(2)), state)
        updates.require(le(v(entry_length), op("subtract", v(length), v(offset))), state)
        nodes, other = updates.branch(eq(v(family), c(0)))
        nodes.require(le(c(32), v(entry_length)), state)
        nodes.require(eq(call(9, 14, a(args, 3), op("add", v(offset), c(24))),
                         op("subtract", v(entry_length), c(32))), state)
        nodes.edge(g.assign(node_bytes, op("add", v(node_bytes), v(entry_length))))
        constants, metadata = other.branch(eq(v(family), c(1)))
        constants.require(le(c(40), v(entry_length)), state)
        constants.require(eq(call(9, 14, a(args, 3), op("add", v(offset), c(32))),
                             op("subtract", v(entry_length), c(40))), state)
        constants.edge(g.assign(constant_bytes, op("add", v(constant_bytes), v(entry_length))))
        metadata.require(eq(v(entry_length), c(16)), state)
        metadata.edge(g.assign(metadata_bytes, op("add", v(metadata_bytes), v(entry_length))))
        updates.edge(g.assign(offset, op("add", v(offset), v(entry_length))))
        updates.edge(g.assign(count, op("add", v(count), c(1))))
        sizes = (v(node_bytes), v(constant_bytes), v(metadata_bytes))

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                node_buffer, constant_buffer, metadata_buffer = scratch
                position = steps.declare(c(0), "Track the next property entry to group.")
                node_offset = steps.declare(c(0), "Track grouped node bytes.")
                constant_offset = steps.declare(c(0), "Track grouped constant bytes.")
                metadata_offset = steps.declare(c(0), "Track grouped metadata bytes.")
                group = steps.loop(op("less", v(position), v(length)))
                group_family = group.declare(call(9, 14, a(args, 3), v(position)), "Read the property family.")
                group_length = group.declare(call(9, 14, a(args, 3), op("add", v(position), c(8))),
                                             "Read the packed entry length.")
                group.edge(g.assign(position, op("add", v(position), c(16))))
                nodes, other = group.branch(eq(v(group_family), c(0)))
                nodes.edge(g.native_call(6, 15, a(args, 3), v(position), node_buffer, v(node_offset),
                                         v(group_length)))
                nodes.edge(g.assign(node_offset, op("add", v(node_offset), v(group_length))))
                constants, metadata = other.branch(eq(v(group_family), c(1)))
                constants.edge(g.native_call(6, 15, a(args, 3), v(position), constant_buffer, v(constant_offset),
                                             v(group_length)))
                constants.edge(g.assign(constant_offset, op("add", v(constant_offset), v(group_length))))
                metadata.edge(g.native_call(6, 15, a(args, 3), v(position), metadata_buffer, v(metadata_offset),
                                            v(group_length)))
                metadata.edge(g.assign(metadata_offset, op("add", v(metadata_offset), v(group_length))))
                group.edge(g.assign(position, op("add", v(position), v(group_length))))
                if allocate_new_overflow:
                    function, arguments = allocated_property_groups[compact_replacement, reclaim_old_overflow]
                elif reclaim_old_overflow:
                    function, arguments = ((compact_retire_property_groups_fn, compact_retire_property_groups_args)
                        if compact_replacement else (retire_property_groups_fn, retire_property_groups_args))
                else:
                    function, arguments = ((compact_property_groups_fn, compact_property_groups_args)
                                           if compact_replacement else
                                           (stage_property_groups_fn, stage_property_groups_args))
                result = steps.declare(g.call(function, arguments,
                    (a(args, 0), a(args, 1), a(args, 2), *scratch, a(args, 4), a(args, 5), a(args, 6),
                     a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 12),
                     *((a(args, 13), a(args, 14)) if reclaim_old_overflow or allocate_new_overflow else ()))),
                    "Stage the grouped property updates.")
                steps.require(eq(v(result), v(count)), state)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[depth]),
                                   f"Allocate exact property group {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    property_batch_fn, property_batch_args = g.function(78, ("int64",) * 13, "int64",
               "Group and stage an ordered logical property batch with draft validation.",
               plan_property_batch_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct entries: u63 family (0 node, 1 constant, 2 metadata), packed entry "
                                     "length and one entry in the corresponding operation 77 stream format.",
                                     "Nonnegative maximum total updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum total catalog bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged updates; grouping preserves order within independent families. "
                                "Exact group buffers are bounded by input length. Caller keeps input stable, validates ownership "
                                "and mapping; discard private set and output on failure. No indexed changes, "
                                "splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged property updates.")

    def stage_graph_updates_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                  allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (5, 6, 7, 8, 9, 10, 12, 13):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow:
            s.require(le(c(0), a(args, 15)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 4), a(args, 11))
        if reclaim_old_overflow or allocate_new_overflow:
            handles += (a(args, 14),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        edge_length = s.declare(g.native_call(6, 11, a(args, 4)), "Measure partial edge updates.")
        edges = s.declare(op("divide", v(edge_length), c(64)), "Count complete partial edge updates.")
        s.require(eq(op("multiply", v(edges), c(64)), v(edge_length)), state)
        s.require(le(v(edges), a(args, 5)), state)
        remaining = op("subtract", a(args, 5), v(edges))
        if allocate_new_overflow:
            function, arguments = allocated_property_batches[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_retire_property_batch_fn, compact_retire_property_batch_args)
                                   if compact_replacement else (retire_property_batch_fn, retire_property_batch_args))
        else:
            function, arguments = ((compact_property_batch_fn, compact_property_batch_args)
                                   if compact_replacement else (property_batch_fn, property_batch_args))
        properties = s.declare(g.call(function, arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), remaining, a(args, 6), a(args, 7),
             a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 12), a(args, 13),
             *((a(args, 14), a(args, 15)) if reclaim_old_overflow or allocate_new_overflow else ()))),
            "Stage the independent property updates with the remaining shared budget.")
        updated = s.declare(g.call(partial_edges_fn, partial_edges_args,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 4), v(edges), a(args, 6), a(args, 7),
             a(args, 8), a(args, 9), a(args, 10), a(args, 11))),
            "Stage ordered partial edge updates and validate the final draft.")
        s.require(eq(v(updated), v(edges)), state)
        return op("add", v(properties), v(edges)), s.position

    graph_updates_fn, graph_updates_args = g.function(79, ("int64",) * 14, "int64",
               "Stage property and partial edge updates with experimental draft validation.",
               stage_graph_updates_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct mixed property stream as in operation 78.",
                                     "Distinct packed partial edge updates as in operation 70.",
                                     "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged updates. Property and edge families are independent and each "
                                "preserves its order; all required references must exist in the final draft. "
                                "Caller validates ownership and mapping; discard private set and output on "
                                "failure. No indexed changes, splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged graph updates.")

    def plan_graph_updates_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                 allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (4, 5, 6, 7, 8, 9, 11, 12):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow:
            s.require(le(c(0), a(args, 14)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10))
        if reclaim_old_overflow or allocate_new_overflow:
            handles += (a(args, 13),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the logical update stream.")
        headers = s.declare(v(length), "Bound entry headers without multiplication overflow.")
        bounded, _ = s.branch(le(a(args, 4), op("divide", v(length), c(80))))
        bounded.edge(g.assign(headers, op("multiply", a(args, 4), c(80))))
        payload = s.declare(op("subtract", v(length), v(headers)), "Bound possible input payload.")
        fits_intention, exceeds_intention = s.branch(le(v(payload), a(args, 11)))
        fits_intention.edge(g.assign(payload, c(0)))
        exceeds_intention.edge(g.assign(payload, op("subtract", v(payload), a(args, 11))))
        minimum_constant = op("add", op("divide", v(payload), c(2)), op("remainder", v(payload), c(2)))
        s.require(le(minimum_constant, a(args, 12)), state)
        count = s.declare(c(0), "Count grouped graph updates.")
        offset = s.declare(c(0), "Track the next update entry.")
        property_size = s.declare(c(0), "Count mixed property stream bytes.")
        edge_size = s.declare(c(0), "Count partial edge stream bytes.")
        scan = s.loop(op("less", v(offset), v(length)))
        scan.require(op("less", v(count), a(args, 4)), state)
        scan.require(le(c(16), op("subtract", v(length), v(offset))), state)
        family = scan.declare(call(9, 14, a(args, 3), v(offset)), "Read the update family.")
        entry_length = scan.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))),
                                    "Read the packed entry length.")
        scan.edge(g.assign(offset, op("add", v(offset), c(16))))
        scan.require(le(v(family), c(3)), state)
        scan.require(le(v(entry_length), op("subtract", v(length), v(offset))), state)
        edge, prop = scan.branch(eq(v(family), c(3)))
        edge.require(eq(v(entry_length), c(64)), state)
        edge.edge(g.assign(edge_size, op("add", v(edge_size), c(64))))
        prop.edge(g.assign(property_size, op("add", v(property_size), op("add", c(16), v(entry_length)))))
        scan.edge(g.assign(offset, op("add", v(offset), v(entry_length))))
        scan.edge(g.assign(count, op("add", v(count), c(1))))
        sizes = (v(property_size), v(edge_size))

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                property_buffer, edge_buffer = scratch
                position = steps.declare(c(0), "Track the next entry to group.")
                property_offset = steps.declare(c(0), "Track grouped property bytes.")
                edge_offset = steps.declare(c(0), "Track grouped edge bytes.")
                group = steps.loop(op("less", v(position), v(length)))
                group_family = group.declare(call(9, 14, a(args, 3), v(position)), "Read the update family.")
                group_length = group.declare(call(9, 14, a(args, 3), op("add", v(position), c(8))),
                                             "Read the packed entry length.")
                edges, properties = group.branch(eq(v(group_family), c(3)))
                edges.edge(g.native_call(6, 15, a(args, 3), op("add", v(position), c(16)),
                                         edge_buffer, v(edge_offset), c(64)))
                edges.edge(g.assign(edge_offset, op("add", v(edge_offset), c(64))))
                properties.edge(g.native_call(6, 15, a(args, 3), v(position), property_buffer,
                                              v(property_offset), op("add", c(16), v(group_length))))
                properties.edge(g.assign(property_offset, op("add", v(property_offset),
                                                              op("add", c(16), v(group_length)))))
                group.edge(g.assign(position, op("add", v(position), op("add", c(16), v(group_length)))))
                if allocate_new_overflow:
                    function, arguments = allocated_graph_groups[compact_replacement, reclaim_old_overflow]
                elif reclaim_old_overflow:
                    function, arguments = ((compact_retire_graph_groups_fn, compact_retire_graph_groups_args)
                                          if compact_replacement else (retire_graph_groups_fn, retire_graph_groups_args))
                else:
                    function, arguments = ((compact_graph_groups_fn, compact_graph_groups_args)
                                           if compact_replacement else (graph_updates_fn, graph_updates_args))
                result = steps.declare(g.call(function, arguments,
                    (a(args, 0), a(args, 1), a(args, 2), property_buffer, edge_buffer, a(args, 4),
                     a(args, 5), a(args, 6), a(args, 7), a(args, 8), a(args, 9), a(args, 10),
                     a(args, 11), a(args, 12),
                     *((a(args, 13), a(args, 14)) if reclaim_old_overflow or allocate_new_overflow else ()))),
                    "Stage the grouped graph updates.")
                steps.require(eq(v(result), v(count)), state)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[depth]),
                                   f"Allocate grouped graph update buffer {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(count), s.position

    graph_update_batch_fn, graph_update_batch_args = g.function(80, ("int64",) * 13, "int64",
               "Group and stage a mixed logical graph update batch.",
               plan_graph_updates_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct entries: u63 family (0-2 property, 3 edge), payload length and "
                                     "one packed update as in operations 78 and 70.", "Nonnegative shared operation limit.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                                     "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged graph updates. Grouping preserves order within independent "
                                "families; caller validates ownership and mapping and keeps input stable. "
                                "Discard private set and output on failure. No indexed changes, splitting, "
                                "overflow reclamation or publication.",
               return_argument_intention="Number of staged graph updates.")

    def stage_updates_and_removals_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                         allocate_new_overflow=False, reclaim_removed_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (5, 6, 7, 8, 9, 10, 13, 14):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow:
            s.require(le(c(0), a(args, 16)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 4), a(args, 11), a(args, 12))
        if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow:
            handles += (a(args, 15),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        removal_bytes = s.declare(g.native_call(6, 11, a(args, 4)), "Measure graph removals.")
        removal_count = s.declare(op("divide", v(removal_bytes), c(24)), "Count complete graph removals.")
        s.require(eq(op("multiply", v(removal_count), c(24)), v(removal_bytes)), state)
        s.require(le(v(removal_count), a(args, 5)), state)
        if allocate_new_overflow:
            function, arguments = allocated_graph_batches[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_retire_graph_batch_fn, compact_retire_graph_batch_args)
                                   if compact_replacement else (retire_graph_batch_fn, retire_graph_batch_args))
        else:
            function, arguments = ((compact_graph_updates_fn, compact_graph_updates_args)
                                   if compact_replacement else (graph_update_batch_fn, graph_update_batch_args))
        updated = s.declare(g.call(function, arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), op("subtract", a(args, 5), v(removal_count)),
             a(args, 6), a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 13),
             a(args, 14), *((a(args, 15), a(args, 16)) if reclaim_old_overflow or allocate_new_overflow else ()))),
            "Stage updates before the removal phase.")
        function, arguments = ((retire_deleted_graph_fn, retire_deleted_graph_args)
                               if reclaim_removed_overflow else (remove_graph_fn, remove_graph_args))
        removed = s.declare(g.call(function, arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 4), v(removal_count), a(args, 6), a(args, 7),
             a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 12),
             *((a(args, 15), a(args, 16)) if reclaim_removed_overflow else ()))),
            "Stage removals and validate the final draft.")
        s.require(eq(v(removed), v(removal_count)), state)
        return op("add", v(updated), v(removed)), s.position

    updates_removals_fn, updates_removals_args = g.function(81, ("int64",) * 15, "int64",
               "Stage graph updates followed by removals on a disposable draft.",
               stage_updates_and_removals_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct update stream as in operation 80.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged operations. The updates phase precedes removals and must itself "
                                "produce a valid draft; removal targets must exist. Caller validates ownership "
                                "and mapping; discard private set and outputs on failure. No indexed changes, "
                                "splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged graph operations.")

    def stage_create_edit_remove_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                       allocate_new_overflow=False, reclaim_removed_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (7, 8, 9, 10, 11, 12, 15, 16):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow:
            s.require(le(c(0), a(args, 18)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in (3, 4, 5, 6, 13, 14)))
        if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow:
            handles += (a(args, 17),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        node_length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical node creations.")
        edge_length = s.declare(g.native_call(6, 11, a(args, 4)), "Measure logical edge creations.")
        edges = s.declare(op("divide", v(edge_length), c(56)), "Count complete edge creations.")
        s.require(eq(op("multiply", v(edges), c(56)), v(edge_length)), state)
        s.require(le(v(edges), a(args, 7)), state)
        nodes = s.declare(c(0), "Count logical node creations.")
        physical = s.declare(v(edges), "Count resulting physical creation records.")
        position = s.declare(c(0), "Track the next node creation.")
        scan = s.loop(op("less", v(position), v(node_length)))
        scan.require(op("less", v(nodes), op("subtract", a(args, 7), v(edges))), state)
        scan.require(le(c(16), op("subtract", v(node_length), v(position))), state)
        category = scan.declare(call(9, 14, a(args, 3), v(position)), "Read the node creation category.")
        length = scan.declare(call(9, 14, a(args, 3), op("add", v(position), c(8))),
                              "Read the node creation payload length.")
        scan.edge(g.assign(position, op("add", v(position), c(16))))
        scan.require(le(v(category), c(2)), state)
        scan.require(le(v(length), op("subtract", v(node_length), v(position))), state)
        records = scan.declare(c(1), "Count node and optional constant records.")
        constant, _ = scan.branch(op("less", c(0), v(category)))
        constant.edge(g.assign(records, c(2)))
        scan.require(le(v(physical), op("subtract", c(2**63 - 1), v(records))), state)
        scan.edge(g.assign(physical, op("add", v(physical), v(records))))
        scan.edge(g.assign(position, op("add", v(position), v(length))))
        scan.edge(g.assign(nodes, op("add", v(nodes), c(1))))
        created = s.declare(g.call(create_draft_fn, create_draft_args,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 4), v(nodes), v(edges),
             a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 12), a(args, 13))),
            "Stage creations and validate the intermediate draft.")
        s.require(eq(v(created), v(physical)), state)
        creations = s.declare(op("add", v(nodes), v(edges)), "Count logical creations.")
        if reclaim_removed_overflow:
            function, arguments = removed_update_phases[False, allocate_new_overflow, reclaim_old_overflow,
                                                        compact_replacement]
        elif allocate_new_overflow:
            function, arguments = allocated_update_removal_phases[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_retire_updates_removals_fn, compact_retire_updates_removals_args)
                                   if compact_replacement else (retire_updates_removals_fn, retire_updates_removals_args))
        else:
            function, arguments = ((replace_updates_removals_fn, replace_updates_removals_args)
                                   if compact_replacement else (updates_removals_fn, updates_removals_args))
        edited = s.declare(g.call(function, arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 5), a(args, 6),
             op("subtract", a(args, 7), v(creations)), a(args, 8), a(args, 9), a(args, 10), a(args, 11),
             a(args, 12), a(args, 13), a(args, 14), a(args, 15), a(args, 16),
             *((a(args, 17), a(args, 18))
               if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow else ()))),
            "Stage updates and then removals with intermediate draft validation.")
        return op("add", v(creations), v(edited)), s.position

    create_edit_remove_fn, create_edit_remove_args = g.function(82, ("int64",) * 17, "int64",
               "Stage explicit creations, updates and removals in three validated phases.",
               stage_create_edit_remove_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct node creation stream as in operation 64.",
                                     "Distinct edge creation stream as in operation 64.",
                                     "Distinct update stream as in operation 80.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative shared logical operation limit.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                                     "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative update intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant update bytes."),
               result_intention="Total logical operations. Creations, updates and removals run in that order; "
                                "each phase must leave a valid draft. Caller validates ownership and mapping "
                                "and discards private set and outputs on failure. No indexed changes, splitting, "
                                "overflow reclamation or publication.",
               return_argument_intention="Number of staged logical operations.")

    def plan_create_edit_remove_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                      allocate_new_overflow=False, reclaim_removed_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (6, 7, 8, 9, 10, 11, 14, 15):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow:
            s.require(le(c(0), a(args, 17)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in (3, 4, 5, 12, 13)))
        if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow:
            handles += (a(args, 16),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical creations.")
        count = s.declare(c(0), "Count logical creations.")
        position = s.declare(c(0), "Track the next creation entry.")
        node_bytes = s.declare(c(0), "Count packed node creation bytes.")
        edge_bytes = s.declare(c(0), "Count packed edge creation bytes.")
        scan = s.loop(op("less", v(position), v(length)))
        scan.require(op("less", v(count), a(args, 6)), state)
        scan.require(le(c(16), op("subtract", v(length), v(position))), state)
        family = scan.declare(call(9, 14, a(args, 3), v(position)), "Read the creation family.")
        entry_length = scan.declare(call(9, 14, a(args, 3), op("add", v(position), c(8))),
                                    "Read the packed entry length.")
        scan.edge(g.assign(position, op("add", v(position), c(16))))
        scan.require(le(v(family), c(1)), state)
        scan.require(le(v(entry_length), op("subtract", v(length), v(position))), state)
        scan.require(le(v(entry_length), c(8192)), state)
        nodes, edges = scan.branch(eq(v(family), c(0)))
        nodes.require(le(c(16), v(entry_length)), state)
        nodes.require(eq(call(9, 14, a(args, 3), op("add", v(position), c(8))),
                         op("subtract", v(entry_length), c(16))), state)
        nodes.edge(g.assign(node_bytes, op("add", v(node_bytes), v(entry_length))))
        edges.require(eq(v(entry_length), c(56)), state)
        edges.edge(g.assign(edge_bytes, op("add", v(edge_bytes), c(56))))
        scan.edge(g.assign(position, op("add", v(position), v(entry_length))))
        scan.edge(g.assign(count, op("add", v(count), c(1))))
        sizes = (v(node_bytes), v(edge_bytes))

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                node_buffer, edge_buffer = scratch
                offset = steps.declare(c(0), "Track the next creation to group.")
                node_offset = steps.declare(c(0), "Track grouped node bytes.")
                edge_offset = steps.declare(c(0), "Track grouped edge bytes.")
                group = steps.loop(op("less", v(offset), v(length)))
                group_family = group.declare(call(9, 14, a(args, 3), v(offset)), "Read the creation family.")
                group_length = group.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))),
                                             "Read the packed entry length.")
                group.edge(g.assign(offset, op("add", v(offset), c(16))))
                nodes, edges = group.branch(eq(v(group_family), c(0)))
                nodes.edge(g.native_call(6, 15, a(args, 3), v(offset), node_buffer, v(node_offset),
                                         v(group_length)))
                nodes.edge(g.assign(node_offset, op("add", v(node_offset), v(group_length))))
                edges.edge(g.native_call(6, 15, a(args, 3), v(offset), edge_buffer, v(edge_offset), c(56)))
                edges.edge(g.assign(edge_offset, op("add", v(edge_offset), c(56))))
                group.edge(g.assign(offset, op("add", v(offset), v(group_length))))
                if reclaim_removed_overflow:
                    function, arguments = removed_creation_groups[allocate_new_overflow, reclaim_old_overflow,
                                                                  compact_replacement]
                elif allocate_new_overflow:
                    function, arguments = allocated_creation_groups[compact_replacement, reclaim_old_overflow]
                elif reclaim_old_overflow:
                    function, arguments = ((compact_retire_create_edit_remove_fn, compact_retire_create_edit_remove_args)
                                           if compact_replacement else
                                           (retire_create_edit_remove_fn, retire_create_edit_remove_args))
                else:
                    function, arguments = ((replace_create_edit_remove_fn, replace_create_edit_remove_args)
                                           if compact_replacement else (create_edit_remove_fn, create_edit_remove_args))
                result = steps.declare(g.call(function, arguments,
                    (a(args, 0), a(args, 1), a(args, 2), node_buffer, edge_buffer, a(args, 4), a(args, 5),
                     a(args, 6), a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 12),
                     a(args, 13), a(args, 14), a(args, 15),
                     *((a(args, 16), a(args, 17))
                       if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow else ()))),
                    "Stage the grouped creation and edit phases.")
                steps.require(le(v(count), v(result)), state)
                steps.edge(g.assign(total, v(result)))
                return
            handle = steps.declare(g.native_call(6, 10, sizes[depth]),
                                   f"Allocate grouped creation buffer {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        total = s.declare(c(0), "Return the total logical operation count.")
        allocate(s, 0, ())
        return v(total), s.position

    plan_create_edit_remove_fn, plan_create_edit_remove_args = g.function(83, ("int64",) * 16, "int64",
               "Group logical creations and stage three validated draft phases.",
               plan_create_edit_remove_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct entries: u63 family (0 node, 1 edge), payload length and one "
                                     "node or edge creation in operation 82 format.",
                                     "Distinct update stream as in operation 80.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative shared logical operation limit.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                                     "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative update intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant update bytes."),
               result_intention="Total logical operations. Creations group nodes before edges, followed by "
                                "updates and removals; each phase must leave a valid draft. Creation entries "
                                "are bounded by 8192 bytes and scratch by the input length. Caller keeps input "
                                "stable, validates ownership and mapping, and discards private set and outputs "
                                "on failure. No indexed changes, splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged logical operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Compact a checked page-map leaf.")
    prototype, definitions = g.prototype(("int64",) * 2, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 13, "external_id": 8,
                      "source": 0, "bundle_version": None})
    imports[13, 8] = function, definitions

    def compact_routed_leaf(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, key, limit and distinct buffers.")
        s.require(op("less", c(0), a(args, 2)), state)
        s.require(op("less", c(0), a(args, 3)), state)
        s.require(le(c(0), a(args, 4)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 4)), state)
        leaf_id = s.declare(c(0), "Return the compacted leaf page ID.")
        sizes = (4096, 4096, 4096)

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                root, leaf, work = scratch
                root_id = steps.declare(call(70, 4, a(args, 1), a(args, 2)), "Locate the caller-owned tree.")
                steps.edge(call(18, 4, a(args, 0), v(root_id), root))
                steps.edge(g.assign(leaf_id, call(14, 3, root, a(args, 3))))
                steps.edge(call(18, 4, a(args, 0), v(leaf_id), leaf))
                steps.edge(call(13, 8, leaf, work))
                steps.edge(call(18, 5, a(args, 0), v(leaf_id), leaf))
                steps.require(le(call(18, 3, a(args, 0)), a(args, 4)), state)
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[depth])),
                                   f"Allocate leaf-compaction workspace {depth + 1}.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, 0, ())
        return v(leaf_id), s.position

    compact_leaf_fn, compact_leaf_args = g.function(84, ("int64",) * 5, "int64",
               "Compact a routed leaf in a disposable private write set.",
               compact_routed_leaf,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.",
                                     "Positive caller-owned table ID.", "Positive routing key.",
                                     "Nonnegative maximum staged pages."),
               result_intention="Compacted leaf page ID. Caller validates ownership and tree mapping, keeps the "
                                "exclusive view stable and discards the private set on failure. Compaction "
                                "preserves logical contents but does not insert, split, reclaim or publish.",
               return_argument_intention="Compacted leaf page ID.")

    def compact_and_plan_graph_draft(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                     allocate_new_overflow=False, runtime_removed_flags=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (7, 8, 9, 10, 11, 12, 13, 16, 17):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow or runtime_removed_flags:
            s.require(le(c(0), a(args, 19)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in (3, 4, 5, 6, 14, 15)))
        if reclaim_old_overflow or allocate_new_overflow or runtime_removed_flags:
            handles += (a(args, 18),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure caller-selected leaf compactions.")
        count = s.declare(op("divide", v(length), c(16)), "Count complete compaction entries.")
        s.require(eq(op("multiply", v(count), c(16)), v(length)), state)
        s.require(le(v(count), a(args, 7)), state)
        index = s.declare(c(0), "Track the next selected leaf.")
        compact = s.loop(op("less", v(index), v(count)))
        offset = op("multiply", v(index), c(16))
        table = compact.declare(call(9, 14, a(args, 3), offset), "Read the selected catalog table.")
        key = compact.declare(call(9, 14, a(args, 3), op("add", offset, c(8))), "Read the routing key.")
        compact.require(op("less", c(0), v(table)), state)
        compact.require(le(v(table), a(args, 2)), state)
        compact.require(op("less", c(0), v(key)), state)
        compact.edge(g.call(compact_leaf_fn, compact_leaf_args,
                            (a(args, 0), a(args, 1), v(table), v(key), a(args, 10))))
        compact.edge(g.assign(index, op("add", v(index), c(1))))
        if runtime_removed_flags:
            arguments = (*(a(args, i) for i in (0, 1, 2, 4, 5, 6)),
                         *(a(args, i) for i in range(8, 20)))
            result = dispatch_removed_modes(s, args, 20, removed_creation_batches, arguments, state)
            return v(result), s.position
        if allocate_new_overflow:
            function, arguments = allocated_creation_batches[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_retire_plan_phases_fn, compact_retire_plan_phases_args)
                                   if compact_replacement else (retire_plan_phases_fn, retire_plan_phases_args))
        else:
            function, arguments = ((replace_plan_create_edit_remove_fn, replace_plan_create_edit_remove_args)
                                   if compact_replacement else (plan_create_edit_remove_fn, plan_create_edit_remove_args))
        result = s.declare(g.call(function, arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 4), a(args, 5), a(args, 6), a(args, 8),
             a(args, 9), a(args, 10), a(args, 11), a(args, 12), a(args, 13), a(args, 14), a(args, 15),
             a(args, 16), a(args, 17),
             *((a(args, 18), a(args, 19)) if reclaim_old_overflow or allocate_new_overflow else ()))),
            "Stage the graph phases after compaction.")
        return v(result), s.position

    compact_selected_fn, compact_selected_args = g.function(85, ("int64",) * 18, "int64",
               "Compact selected leaves before staging validated graph draft phases.",
               compact_and_plan_graph_draft,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct packed u63 table ID and positive routing key pairs.",
                                     "Distinct creation stream as in operation 83.",
                                     "Distinct update stream as in operation 80.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative maximum compaction entries.",
                                     "Nonnegative shared logical graph operation limit.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                                     "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative update intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant update bytes."),
               result_intention="Number of logical graph operations, excluding compactions. Caller chooses "
                                "the leaves and validates ownership and mapping; compaction does not guarantee "
                                "later inserts fit. Discard private set and outputs on failure. No indexed "
                                "changes, splitting, page allocation, overflow reclamation or publication.",
               return_argument_intention="Number of staged logical graph operations.")

    def stage_inline_compacting(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog record type and staged-page limit.")
        s.require(le(c(0), a(args, 9)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 9)), state)
        node, not_node = s.branch(eq(a(args, 8), c(2)))
        node.edge(call(27, 13, a(args, 3)))
        _, typed = not_node.branch(eq(a(args, 8), c(0)))
        edge, other = typed.branch(op("add", eq(a(args, 8), c(3)),
                                       op("add", eq(a(args, 8), c(8)), eq(a(args, 8), c(9)))))
        check_edge(edge, a(args, 8), a(args, 2), a(args, 3), state)
        check_other_record(other, a(args, 8), a(args, 2), a(args, 3), state)
        result = s.declare(g.call(inline_function, inline_args, tuple(a(args, i) for i in range(8))),
                           "Try the insertion on the routed leaf.")
        retry, _ = s.branch(eq(v(result), c(-1)))
        retry.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 4)))
        child = retry.declare(call(14, 3, a(args, 4), a(args, 2)), "Reload the unchanged routed leaf.")
        retry.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        retry.edge(call(13, 8, a(args, 5), a(args, 6)))
        length = retry.declare(g.native_call(6, 11, a(args, 3)), "Measure the already encoded inline value.")
        attempt, clauses, clause = (g.node(K.TRY_CATCH_FINALLY), g.node(K.CATCH_LIST), g.node(K.CATCH))
        g.edge(attempt, call(13, 5, a(args, 5), a(args, 2), a(args, 7), c(0),
                             op("add", v(length), c(32)), a(args, 6)), 1, 0)
        g.edge(attempt, clauses, 1, 1)
        g.edge(attempt, c(0), 1, 2)
        g.edge(clauses, clause, 1, 0)
        g.edge(clause, BUILTINS["bounds_exception"], 2, 0)
        g.edge(clause, c(-1), 1, 1)
        retry.edge(g.assign(result, attempt))
        inserted, _ = retry.branch(le(c(0), v(result)))
        inserted.edge(call(18, 5, a(args, 0), v(child), a(args, 5)))
        s.require(le(call(18, 3, a(args, 0)), a(args, 9)), state)
        return v(result), s.position

    inline_compact_fn, inline_compact_args = g.function(86, ("int64",) * 10, "int64",
               "Stage an inline value, retrying on a compacted routed leaf.",
               stage_inline_compacting,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated tree root page ID.", "Positive routing key.",
                                     "Distinct inline value byte buffer.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct envelope buffer exactly 32 bytes longer than the value.",
                                     "Catalog table ID for record checks, or zero for an untyped value.",
                                     "Nonnegative maximum staged pages."),
               result_intention="One for insertion, zero for replacement, or minus one if compaction cannot "
                                "make the record fit. Caller validates ownership, mapping and graph semantics; "
                                "discard the private set on failure. No split, allocation or publication.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    def compact_creation_leaves_and_plan(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                         allocate_new_overflow=False, runtime_removed_flags=False,
                                         compact_only=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable input, catalog and compaction limit.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        s.require(le(c(0), a(args, 6)), state)
        s.require(le(c(0), a(args, 16)), state)
        if compact_only:
            s.require(le(c(0), a(args, 7)), state)
            s.require(le(c(0), a(args, 8)), state)
            for index in (9, 10, 11, 14, 15):
                s.require(eq(a(args, index), c(0)), state)
            for index in (4, 5):
                s.require(eq(g.native_call(6, 11, a(args, index)), c(0)), state)
            for index in (12, 13):
                s.require(eq(g.native_call(6, 11, a(args, index)), c(16)), state)
        if reclaim_old_overflow or allocate_new_overflow or runtime_removed_flags:
            s.require(le(c(0), a(args, 18)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in (3, 4, 5, 12, 13)))
        if reclaim_old_overflow or allocate_new_overflow or runtime_removed_flags:
            handles += (a(args, 17),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the ordered creation stream.")
        offset = s.declare(c(0), "Track the next framed creation.")
        count = s.declare(c(0), "Count creations.")
        compact_count = s.declare(c(0), "Count selected leaves, including duplicates.")

        def compact(steps, table, key):
            steps.require(op("less", v(compact_count), a(args, 16)), state)
            steps.edge(g.call(compact_leaf_fn, compact_leaf_args,
                              (a(args, 0), a(args, 1), table, key, a(args, 8))))
            steps.edge(g.assign(compact_count, op("add", v(compact_count), c(1))))

        entries = s.loop(op("less", v(offset), v(length)))
        entries.require(op("less", v(count), a(args, 6)), state)
        entries.require(le(c(16), op("subtract", v(length), v(offset))), state)
        family = entries.declare(call(9, 14, a(args, 3), v(offset)), "Read the creation family.")
        size = entries.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read the entry size.")
        entries.edge(g.assign(offset, op("add", v(offset), c(16))))
        entries.require(le(v(family), c(1)), state)
        if compact_only:
            long_entry, _ = entries.branch(op("less", c(56), v(size)))
            payload_bytes = long_entry.declare(op("subtract", v(size), c(56)), "Bound both logical fields.")
            larger, _ = long_entry.branch(op("less", a(args, 7), v(payload_bytes)))
            larger.require(le(op("subtract", v(payload_bytes), a(args, 7)), a(args, 7)), state)
        else:
            entries.require(le(v(size), c(8192)), state)
        entries.require(le(v(size), op("subtract", v(length), v(offset))), state)
        nodes, edges = entries.branch(eq(v(family), c(0)))
        nodes.require(le(c(48), v(size)), state)
        tag = nodes.declare(call(9, 14, a(args, 3), v(offset)), "Read the node creation type.")
        payload = nodes.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read its payload size.")
        nodes.require(le(v(tag), c(2)), state)
        nodes.require(eq(v(payload), op("subtract", v(size), c(16))), state)
        node_id = nodes.declare(call(9, 14, a(args, 3), op("add", v(offset), c(16))), "Read the node ID.")
        nodes.require(op("less", c(0), v(node_id)), state)
        compact(nodes, c(2), v(node_id))
        integer, not_integer = nodes.branch(eq(v(tag), c(1)))
        integer.require(le(c(56), v(size)), state)
        compact(integer, c(4), v(node_id))
        constant, _ = not_integer.branch(eq(v(tag), c(2)))
        constant.require(le(c(56), v(size)), state)
        table = constant.declare(call(9, 14, a(args, 3), op("add", v(offset), c(32))),
                                 "Read the constant table.")
        constant.require(eq(op("add", eq(v(table), c(5)), eq(v(table), c(10))), c(1)), state)
        constant.require(le(v(table), a(args, 2)), state)
        compact(constant, v(table), v(node_id))

        edges.require(eq(v(size), c(56)), state)
        sign = edges.declare(call(9, 14, a(args, 3), v(offset)), "Read the edge ID sign.")
        magnitude = edges.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))),
                                  "Read the edge ID magnitude.")
        edges.require(le(v(sign), c(1)), state)
        edge_table = edges.declare(c(3), "Choose the physical signed-edge table.")
        edge_key = edges.declare(v(magnitude), "Choose the physical signed-edge key.")
        negative, nonnegative = edges.branch(eq(v(sign), c(1)))
        minimum, ordinary = negative.branch(eq(v(magnitude), c(2**63 - 1)))
        minimum.edge(g.assign(edge_table, c(9)))
        minimum.edge(g.assign(edge_key, c(1)))
        ordinary.edge(g.assign(edge_table, c(8)))
        ordinary.edge(g.assign(edge_key, op("add", v(magnitude), c(1))))
        zero, _ = nonnegative.branch(eq(v(magnitude), c(0)))
        zero.edge(g.assign(edge_table, c(9)))
        zero.edge(g.assign(edge_key, c(2)))
        compact(edges, v(edge_table), v(edge_key))
        entries.edge(g.assign(offset, op("add", v(offset), v(size))))
        entries.edge(g.assign(count, op("add", v(count), c(1))))
        if compact_only:
            return v(count), s.position
        if runtime_removed_flags:
            arguments = tuple(a(args, i) for i in range(16)) + (a(args, 17), a(args, 18))
            result = dispatch_removed_modes(s, args, 19, removed_creation_batches, arguments, state)
            return v(result), s.position
        if allocate_new_overflow:
            function, arguments = allocated_creation_batches[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_retire_plan_phases_fn, compact_retire_plan_phases_args)
                                   if compact_replacement else (retire_plan_phases_fn, retire_plan_phases_args))
        else:
            function, arguments = ((replace_plan_create_edit_remove_fn, replace_plan_create_edit_remove_args)
                                   if compact_replacement else (plan_create_edit_remove_fn, plan_create_edit_remove_args))
        return g.call(function, arguments,
                      tuple(a(args, i) for i in range(16)) +
                      ((a(args, 17), a(args, 18)) if reclaim_old_overflow or allocate_new_overflow else ())), s.position

    compact_creation_fn, compact_creation_args = g.function(87, ("int64",) * 17, "int64",
               "Compact creation-target leaves before staging graph draft phases.",
               compact_creation_leaves_and_plan,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct stable ordered creation stream as in operation 83.",
                                     "Distinct update stream as in operation 80.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative shared logical graph operation limit.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                                     "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative update intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant update bytes.",
                                     "Nonnegative maximum creation-target compactions, including duplicates."),
               result_intention="Number of graph operations, excluding compactions. Only creation targets are "
                                "compacted; this does not guarantee fit. Caller validates ownership and mapping "
                                "and discards the private set and outputs on failure. No splitting or publication.",
               return_argument_intention="Number of staged logical graph operations.")

    def compact_update_leaves_and_plan(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                       allocate_new_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable input, catalog and compaction limit.")
        s.require(eq(op("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        s.require(le(c(0), a(args, 4)), state)
        s.require(le(c(0), a(args, 13)), state)
        if reclaim_old_overflow or allocate_new_overflow:
            s.require(le(c(0), a(args, 15)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 10))
        if reclaim_old_overflow or allocate_new_overflow:
            handles += (a(args, 14),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the ordered update stream.")
        offset = s.declare(c(0), "Track the next framed update.")
        count = s.declare(c(0), "Count update targets, including duplicates.")
        entries = s.loop(op("less", v(offset), v(length)))
        entries.require(op("less", v(count), a(args, 4)), state)
        entries.require(op("less", v(count), a(args, 13)), state)
        entries.require(le(c(16), op("subtract", v(length), v(offset))), state)
        family = entries.declare(call(9, 14, a(args, 3), v(offset)), "Read the update family.")
        size = entries.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read the entry size.")
        entries.edge(g.assign(offset, op("add", v(offset), c(16))))
        entries.require(le(v(family), c(3)), state)
        entries.require(le(v(size), op("subtract", v(length), v(offset))), state)
        table = entries.declare(c(0), "Choose the physical target table.")
        key = entries.declare(c(0), "Choose its positive routing key.")
        node, other = entries.branch(eq(v(family), c(0)))
        node.require(le(c(32), v(size)), state)
        node.edge(g.assign(table, c(2)))
        node.edge(g.assign(key, call(9, 14, a(args, 3), op("add", v(offset), c(8)))))
        constant, metadata_or_edge = other.branch(eq(v(family), c(1)))
        constant.require(le(c(40), v(size)), state)
        constant.edge(g.assign(key, call(9, 14, a(args, 3), v(offset))))
        category = constant.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))),
                                    "Read the constant input category.")
        constant.require(le(v(category), c(1)), state)
        integer, string = constant.branch(eq(v(category), c(0)))
        integer.edge(g.assign(table, c(4)))
        string.edge(g.assign(table, g.call(resolve_string_constant_fn, resolve_string_constant_args,
                                          (a(args, 0), a(args, 1), a(args, 2), v(key), a(args, 5)))))
        metadata, edge = metadata_or_edge.branch(eq(v(family), c(2)))
        metadata.require(eq(v(size), c(16)), state)
        metadata.edge(g.assign(table, c(1)))
        metadata.edge(g.assign(key, c(1)))
        edge.require(eq(v(size), c(64)), state)
        sign = edge.declare(call(9, 14, a(args, 3), v(offset)), "Read the signed edge ID.")
        magnitude = edge.declare(call(9, 14, a(args, 3), op("add", v(offset), c(8))), "Read its magnitude.")
        edge.require(le(v(sign), c(1)), state)
        edge.edge(g.assign(table, c(3)))
        edge.edge(g.assign(key, v(magnitude)))
        negative, nonnegative = edge.branch(eq(v(sign), c(1)))
        minimum, ordinary = negative.branch(eq(v(magnitude), c(2**63 - 1)))
        minimum.edge(g.assign(table, c(9)))
        minimum.edge(g.assign(key, c(1)))
        ordinary.edge(g.assign(table, c(8)))
        ordinary.edge(g.assign(key, op("add", v(magnitude), c(1))))
        zero, _ = nonnegative.branch(eq(v(magnitude), c(0)))
        zero.edge(g.assign(table, c(9)))
        zero.edge(g.assign(key, c(2)))
        entries.require(op("less", c(0), v(key)), state)
        entries.edge(g.call(compact_leaf_fn, compact_leaf_args,
                            (a(args, 0), a(args, 1), v(table), v(key), a(args, 6))))
        entries.edge(g.assign(offset, op("add", v(offset), v(size))))
        entries.edge(g.assign(count, op("add", v(count), c(1))))
        if allocate_new_overflow:
            function, arguments = allocated_graph_batches[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_retire_graph_batch_fn, compact_retire_graph_batch_args)
                                   if compact_replacement else (retire_graph_batch_fn, retire_graph_batch_args))
        else:
            function, arguments = ((compact_graph_updates_fn, compact_graph_updates_args)
                                   if compact_replacement else (graph_update_batch_fn, graph_update_batch_args))
        return g.call(function, arguments,
                      tuple(a(args, i) for i in range(13)) +
                      ((a(args, 14), a(args, 15)) if reclaim_old_overflow or allocate_new_overflow else ())), s.position

    compact_update_fn, compact_update_args = g.function(88, ("int64",) * 14, "int64",
               "Compact update-target leaves before staging a graph update draft.",
               compact_update_leaves_and_plan,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct stable ordered update stream as in operation 80.",
                                     "Nonnegative maximum graph updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative update intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant update bytes.",
                                     "Nonnegative maximum update-target compactions, including duplicates."),
               result_intention="Number of graph updates, excluding compactions. Caller validates ownership "
                                "and mapping, keeps inputs stable and discards private set and output on failure. "
                                "This does not guarantee fit, split, reclaim overflow or publish.",
               return_argument_intention="Number of staged graph updates.")

    def compact_updates_and_remove(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                   allocate_new_overflow=False, reclaim_removed_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (5, 6, 7, 8, 9, 10, 13, 14, 15):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow:
            s.require(le(c(0), a(args, 17)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 4), a(args, 11), a(args, 12))
        if reclaim_old_overflow or allocate_new_overflow or reclaim_removed_overflow:
            handles += (a(args, 16),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        removal_bytes = s.declare(g.native_call(6, 11, a(args, 4)), "Measure graph removals.")
        removal_count = s.declare(op("divide", v(removal_bytes), c(24)), "Count complete graph removals.")
        s.require(eq(op("multiply", v(removal_count), c(24)), v(removal_bytes)), state)
        s.require(le(v(removal_count), a(args, 5)), state)
        if allocate_new_overflow:
            function, arguments = allocated_graph_compactions[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_targets_retire_replace_fn, compact_targets_retire_replace_args)
                                   if compact_replacement else (compact_targets_retire_fn, compact_targets_retire_args))
        else:
            function, arguments = ((compact_targets_replace_fn, compact_targets_replace_args)
                                   if compact_replacement else (compact_update_fn, compact_update_args))
        updated = s.declare(g.call(function, arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), op("subtract", a(args, 5), v(removal_count)),
             a(args, 6), a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 13),
             a(args, 14), a(args, 15),
             *((a(args, 16), a(args, 17)) if reclaim_old_overflow or allocate_new_overflow else ()))),
            "Compact and stage updates before removals.")
        function, arguments = ((retire_deleted_graph_fn, retire_deleted_graph_args)
                               if reclaim_removed_overflow else (remove_graph_fn, remove_graph_args))
        removed = s.declare(g.call(function, arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 4), v(removal_count), a(args, 6), a(args, 7),
             a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 12),
             *((a(args, 16), a(args, 17)) if reclaim_removed_overflow else ()))),
            "Stage removals and validate the final draft.")
        s.require(eq(v(removed), v(removal_count)), state)
        return op("add", v(updated), v(removed)), s.position

    compact_updates_remove_fn, compact_updates_remove_args = g.function(89, ("int64",) * 16, "int64",
               "Compact update-target leaves before staging updates and removals.",
               compact_updates_and_remove,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct stable ordered update stream as in operation 80.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative shared logical graph operation limit.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                                     "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative update intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant update bytes.",
                                     "Nonnegative maximum update-target compactions, including duplicates."),
               result_intention="Total logical updates and removals, excluding compactions. Each phase validates "
                                "independently. Caller validates ownership and mapping, keeps inputs stable and "
                                "discards private set and outputs on failure. No split or publication.",
               return_argument_intention="Number of staged graph operations.")

    def compact_creation_and_update_phases(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                           allocate_new_overflow=False, runtime_removed_flags=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (6, 7, 8, 9, 10, 11, 14, 15, 16, 17):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow or runtime_removed_flags:
            s.require(le(c(0), a(args, 19)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in (3, 4, 5, 12, 13)))
        if reclaim_old_overflow or allocate_new_overflow or runtime_removed_flags:
            handles += (a(args, 18),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        total = s.declare(c(0), "Return the total logical graph operations.")
        first = s.declare(g.native_call(6, 10, c(0)), "Allocate the empty update stream.")
        body, release_first = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        second = body.declare(g.native_call(6, 10, c(0)), "Allocate the empty removal stream.")
        phases, release_second = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        created = phases.declare(g.call(compact_creation_fn, compact_creation_args,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), v(first), v(second),
             *(a(args, i) for i in range(6, 17)))), "Compact and validate the creation phase.")
        phases.require(le(v(created), a(args, 6)), state)
        if runtime_removed_flags:
            call_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 4), a(args, 5),
                         op("subtract", a(args, 6), v(created)), *(a(args, i) for i in range(7, 16)),
                         a(args, 17), a(args, 18), a(args, 19))
            variants = {(allocate, retire, compact): removed_update_phases[True, allocate, retire, compact]
                        for allocate in (False, True) for retire in (False, True) for compact in (False, True)}
            edited = dispatch_removed_modes(phases, args, 20, variants, call_args, state)
        elif allocate_new_overflow:
            function, arguments = allocated_update_removal_compactions[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_targets_retire_removals_replace_fn,
                                    compact_targets_retire_removals_replace_args)
                                   if compact_replacement else
                                   (compact_targets_retire_removals_fn, compact_targets_retire_removals_args))
        else:
            function, arguments = ((replace_compact_updates_remove_fn, replace_compact_updates_remove_args)
                                   if compact_replacement else (compact_updates_remove_fn, compact_updates_remove_args))
        if not runtime_removed_flags:
            edited = phases.declare(g.call(function, arguments,
                (a(args, 0), a(args, 1), a(args, 2), a(args, 4), a(args, 5),
                 op("subtract", a(args, 6), v(created)), *(a(args, i) for i in range(7, 16)), a(args, 17),
                 *((a(args, 18), a(args, 19)) if reclaim_old_overflow or allocate_new_overflow else ()))),
                "Compact update targets after creations, then stage updates and removals.")
        phases.edge(g.assign(total, op("add", v(created), v(edited))))
        release_second.edge(g.native_call(6, 17, v(second)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (phases.block, release_second.block)))
        release_first.edge(g.native_call(6, 17, v(first)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_first.block)))
        return v(total), s.position

    g.function(90, ("int64",) * 18, "int64",
               "Compact creation and update targets across graph draft phases.",
               compact_creation_and_update_phases,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct stable ordered creation stream as in operation 83.",
                                     "Distinct stable update stream as in operation 80.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative shared logical graph operation limit.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                                     "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative update intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant update bytes.",
                                     "Nonnegative creation-target compaction limit, including duplicates.",
                                     "Nonnegative update-target compaction limit, including duplicates."),
               result_intention="Total logical graph operations, excluding compactions. Creation and update targets "
                                "have separate limits; updates resolve against the created draft. Each phase validates. "
                                "Caller proves ownership and mapping and discards private set and outputs on failure. "
                                "No split or publication.",
               return_argument_intention="Number of staged logical graph operations.")

    def compact_selected_and_update_phases(block, args, *, compact_replacement=False, reclaim_old_overflow=False,
                                           allocate_new_overflow=False, runtime_removed_flags=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (7, 8, 9, 10, 11, 12, 13, 16, 17, 18):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old_overflow or allocate_new_overflow or runtime_removed_flags:
            s.require(le(c(0), a(args, 20)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in (3, 4, 5, 6, 14, 15)))
        if reclaim_old_overflow or allocate_new_overflow or runtime_removed_flags:
            handles += (a(args, 19),)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        total = s.declare(c(0), "Return the total logical graph operations.")
        first = s.declare(g.native_call(6, 10, c(0)), "Allocate the empty update stream.")
        body, release_first = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        second = body.declare(g.native_call(6, 10, c(0)), "Allocate the empty removal stream.")
        phases, release_second = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        created = phases.declare(g.call(compact_selected_fn, compact_selected_args,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 4), v(first), v(second),
             *(a(args, i) for i in range(7, 18)))), "Apply selected compactions and validate creations.")
        phases.require(le(v(created), a(args, 8)), state)
        if runtime_removed_flags:
            call_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 5), a(args, 6),
                         op("subtract", a(args, 8), v(created)), *(a(args, i) for i in range(9, 18)),
                         a(args, 18), a(args, 19), a(args, 20))
            variants = {(allocate, retire, compact): removed_update_phases[True, allocate, retire, compact]
                        for allocate in (False, True) for retire in (False, True) for compact in (False, True)}
            edited = dispatch_removed_modes(phases, args, 21, variants, call_args, state)
        elif allocate_new_overflow:
            function, arguments = allocated_update_removal_compactions[compact_replacement, reclaim_old_overflow]
        elif reclaim_old_overflow:
            function, arguments = ((compact_targets_retire_removals_replace_fn,
                                    compact_targets_retire_removals_replace_args)
                                   if compact_replacement else
                                   (compact_targets_retire_removals_fn, compact_targets_retire_removals_args))
        else:
            function, arguments = ((replace_compact_updates_remove_fn, replace_compact_updates_remove_args)
                                   if compact_replacement else (compact_updates_remove_fn, compact_updates_remove_args))
        if not runtime_removed_flags:
            edited = phases.declare(g.call(function, arguments,
                (a(args, 0), a(args, 1), a(args, 2), a(args, 5), a(args, 6),
                 op("subtract", a(args, 8), v(created)), *(a(args, i) for i in range(9, 18)), a(args, 18),
                 *((a(args, 19), a(args, 20)) if reclaim_old_overflow or allocate_new_overflow else ()))),
                "Compact update targets after creations, then stage updates and removals.")
        phases.edge(g.assign(total, op("add", v(created), v(edited))))
        release_second.edge(g.native_call(6, 17, v(second)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (phases.block, release_second.block)))
        release_first.edge(g.native_call(6, 17, v(first)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_first.block)))
        return v(total), s.position

    g.function(91, ("int64",) * 19, "int64",
               "Combine selected precompactions with automatic update-target compaction.",
               compact_selected_and_update_phases,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct packed u63 table ID and positive routing key pairs.",
                                     "Distinct stable ordered creation stream as in operation 83.",
                                     "Distinct stable update stream as in operation 80.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative selected precompaction limit, including duplicates.",
                                     "Nonnegative shared logical graph operation limit.",
                                     "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                                     "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                                     "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative update intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant update bytes.",
                                     "Nonnegative update-target compaction limit, including duplicates."),
               result_intention="Total logical graph operations, excluding compactions. Explicit precompactions "
                                "may be empty; updates resolve against the created draft. Each phase validates. "
                                "Caller proves ownership and mapping and discards private set and outputs on failure. "
                                "No split or publication.",
               return_argument_intention="Number of staged logical graph operations.")

    def stage_inline_replacing_compact(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Stage normally or retry a compacted replacement.")
        result = s.declare(g.call(inline_compact_fn, inline_compact_args, tuple(a(args, i) for i in range(10))),
                           "Attempt the ordinary insertion and compaction retry.")
        retry, _ = s.branch(eq(v(result), c(-1)))
        retry.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 4)))
        child = retry.declare(call(14, 3, a(args, 4), a(args, 2)), "Reload the unchanged routed leaf.")
        retry.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        found = retry.declare(call(13, 2, a(args, 5), a(args, 2)), "Find the record to replace.")
        present, _ = retry.branch(le(c(0), v(found)))
        present.require(eq(call(13, 6, a(args, 5), a(args, 2)), c(1)), state)
        present.edge(call(13, 8, a(args, 5), a(args, 6)))
        length = present.declare(g.native_call(6, 11, a(args, 3)), "Measure the already encoded inline value.")
        attempt, clauses, clause = (g.node(K.TRY_CATCH_FINALLY), g.node(K.CATCH_LIST), g.node(K.CATCH))
        g.edge(attempt, call(13, 5, a(args, 5), a(args, 2), a(args, 7), c(0),
                             op("add", v(length), c(32)), a(args, 6)), 1, 0)
        g.edge(attempt, clauses, 1, 1)
        g.edge(attempt, c(0), 1, 2)
        g.edge(clauses, clause, 1, 0)
        g.edge(clause, BUILTINS["bounds_exception"], 2, 0)
        g.edge(clause, c(-1), 1, 1)
        inserted = present.declare(attempt, "Insert into the compacted private leaf.")
        success, _ = present.branch(eq(v(inserted), c(1)))
        success.edge(call(18, 5, a(args, 0), v(child), a(args, 5)))
        success.require(le(call(18, 3, a(args, 0)), a(args, 9)), state)
        success.edge(g.assign(result, c(0)))
        return v(result), s.position

    inline_replacing_fn, inline_replacing_args = g.function(92, ("int64",) * 10, "int64",
               "Stage an inline replacement after compacting away its old leaf record.",
               stage_inline_replacing_compact,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Caller-validated tree root page ID.", "Positive routing key.",
                                     "Distinct inline value byte buffer.", "Distinct 4096-byte root scratch.",
                                     "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                                     "Distinct envelope buffer exactly 32 bytes longer than the value.",
                                     "Catalog table ID for record checks, or zero for an untyped value.",
                                     "Nonnegative maximum staged pages."),
               result_intention="One for insertion, zero for replacement, or minus one if the value cannot fit. "
                                "Only stage the leaf after successful replacement; old slot identity may change. "
                                "Caller validates ownership, mapping and graph semantics and coordinates old "
                                "overflow reclamation. Discard private set on failure. No split or publication.",
               return_argument_intention="Insertion result or minus one on leaf bounds failure.")

    compact_nodes_fn, compact_nodes_args = g.function(93, ("int64",) * 12, "int64",
               "Stage ordered node updates with compacted replacement retries.",
               lambda block, args: update_node_fields_draft(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct stable entries: u63 category (0 intention, 1 activation), node ID, "
                                     "value, payload length and UTF-8 payload.",
                                     "Nonnegative maximum updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog record bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes."),
               result_intention="Number of ordered updates. Failed growth may retry by compacting away the old "
                                "inline node record; map slot identity may change. Caller validates ownership and "
                                "mapping, keeps input stable and discards private set and output on failure. "
                                "No overflow-backed updates, split or publication.",
               return_argument_intention="Number of staged node updates.")

    compact_constants_fn, compact_constants_args = g.function(
               94, ("int64",) * 12, "int64", "Stage ordered physical constant updates with compacted replacements.",
               lambda block, args: update_constants_draft(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct stable packed physical constant updates as in operation 73.",
                                     "Nonnegative maximum updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog record bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Number of ordered updates. Failed growth may retry by compacting away the old "
                                "leaf record; map slot identity may change. Caller validates ownership and mapping "
                                "and discards private set and output on failure. No indexed changes, overflow "
                                "reclamation, split or publication.",
               return_argument_intention="Number of staged constant updates.")

    compact_logical_constants_fn, compact_logical_constants_args = g.function(95, ("int64",) * 12, "int64",
               "Plan ordered logical constant updates with compacted replacement retries.",
               lambda block, args: plan_constant_updates_draft(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct stable logical constant updates as in operation 76.",
                                     "Nonnegative maximum updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog record bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Number of ordered updates. String kinds are resolved in GUBID; failed growth may "
                                "compact away the old leaf record and change its slot. Caller validates ownership "
                                "and mapping and discards private set and output on failure. No indexed changes, "
                                "overflow reclamation, split or publication.",
               return_argument_intention="Number of staged constant updates.")

    compact_property_groups_fn, compact_property_groups_args = g.function(
               96, ("int64",) * 15, "int64", "Stage property groups with compacted replacement retries.",
               lambda block, args: stage_property_groups_draft(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct node-update stream accepted by operation 93.",
                                     "Distinct logical constant-update stream accepted by operation 95.",
                                     "Distinct metadata-update stream accepted by operation 72.",
                                     "Nonnegative maximum total updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum total catalog bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged updates. Groups are independent and ordered within each stream. "
                                "Node and constant replacements may compact away old inline records and change "
                                "slots. Caller validates ownership and mapping and discards private set and output "
                                "on failure. No indexed changes, splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged property updates.")

    compact_property_batch_fn, compact_property_batch_args = g.function(97, ("int64",) * 13, "int64",
               "Group and stage property updates with compacted replacement retries.",
               lambda block, args: plan_property_batch_draft(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct logical property-update stream accepted by operation 78.",
                                     "Nonnegative maximum total updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum total catalog bytes.",
                                     "Nonnegative per-tree logical footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged updates. Grouping preserves order within independent families; "
                                "node and constant replacements can change slots. Caller validates ownership and "
                                "mapping and discards private set and output on failure. No indexed changes, "
                                "splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged property updates.")

    compact_graph_groups_fn, compact_graph_groups_args = g.function(
               98, ("int64",) * 14, "int64",
               "Stage property and partial edge groups with compacted replacement retries.",
               lambda block, args: stage_graph_updates_draft(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct logical property-update stream accepted by operation 97.",
                                     "Distinct partial edge-update stream accepted by operation 70.",
                                     "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged graph updates. Independent families preserve their own order. "
                                "Node and constant replacement retries may change map slots. Caller validates "
                                "ownership and mapping and discards private set and output on failure. "
                                "No indexed changes, splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged graph updates.")

    compact_graph_updates_fn, compact_graph_updates_args = g.function(
               99, ("int64",) * 13, "int64", "Group graph updates with compacted replacement retries.",
               lambda block, args: plan_graph_updates_draft(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct logical graph-update stream accepted by operation 80.",
                                     "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged graph updates. Independent families preserve their own order. "
                                "Caller validates ownership and mapping and discards private set and output on "
                                "failure. No indexed changes, splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged graph updates.")

    compact_targets_replace_fn, compact_targets_replace_args = g.function(100, ("int64",) * 14, "int64",
               "Compact graph update targets and retry compacted replacements.",
               lambda block, args: compact_update_leaves_and_plan(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct logical graph-update stream accepted by operation 80.",
                                     "Nonnegative maximum graph updates.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes.",
                                     "Nonnegative maximum update-target compactions, including duplicates."),
               result_intention="Number of updates, excluding compactions. Target compaction and replacement "
                                "retries do not guarantee fit; slots may change. Caller validates ownership and "
                                "mapping and discards private set and output on failure. No indexed changes, "
                                "splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged graph updates.")

    replace_updates_removals_fn, replace_updates_removals_args = g.function(101, ("int64",) * 15, "int64",
               "Stage graph updates with compacted replacements followed by removals.",
               lambda block, args: stage_updates_and_removals_draft(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct update stream as in operation 99.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes."),
               result_intention="Total staged operations. The updates phase precedes removals and must itself "
                                "produce a valid draft. Node and constant retries may change map slots. Caller "
                                "validates ownership and mapping and discards private set and outputs on failure. "
                                "No indexed changes, splitting, overflow reclamation or publication.",
               return_argument_intention="Number of staged graph operations.")

    replace_compact_updates_remove_fn, replace_compact_updates_remove_args = g.function(102, ("int64",) * 16, "int64",
               "Compact update targets and retry replacements before removals.",
               lambda block, args: compact_updates_and_remove(block, args, compact_replacement=True),
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                                     "Distinct stable ordered update stream as in operation 80.",
                                     "Distinct removal stream as in operation 67.",
                                     "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                     "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                     "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                     "Distinct 16-byte output receiving final record bytes and count.",
                                     "Distinct 16-byte output receiving removed node and edge counts.",
                                     "Nonnegative maximum cumulative intention bytes.",
                                     "Nonnegative maximum cumulative encoded constant bytes.",
                                     "Nonnegative maximum update-target compactions, including duplicates."),
               result_intention="Total updates and removals, excluding compactions. Each phase validates "
                                "independently. Caller validates ownership and mapping, keeps inputs stable and "
                                "discards private set and outputs on failure. No indexed changes, splitting, "
                                "overflow reclamation or publication.",
               return_argument_intention="Number of staged graph operations.")

    creation_common = ("Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                       "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                       "Nonnegative per-tree footprint limit.",
                       "Distinct 16-byte output receiving final record bytes and count.",
                       "Distinct 16-byte output receiving removed node and edge counts.",
                       "Nonnegative maximum cumulative update intention bytes.",
                       "Nonnegative maximum cumulative encoded constant update bytes.")
    private_prefix = ("Disposable private active write set bound to a stable exclusively locked cache.",
                      "Distinct caller-validated directory page.", "Catalog table count, nine or ten.")
    streams = ("Distinct stable ordered creation stream as in operation 83.",
               "Distinct stable update stream as in operation 80.",
               "Distinct removal stream as in operation 67.")
    result_intention = ("Total logical graph operations, excluding compactions. Creation, update and removal "
                        "phases each validate independently. Node and constant replacement retries may change "
                        "map slots. Caller validates ownership and mapping and discards private set and outputs "
                        "on failure. No indexed changes, splitting, overflow reclamation or publication.")
    replace_create_edit_remove_fn, replace_create_edit_remove_args = g.function(
               103, ("int64",) * 17, "int64", "Stage explicit creation and edit phases with replacement retries.",
               lambda block, args: stage_create_edit_remove_draft(block, args, compact_replacement=True),
               parameter_intentions=private_prefix + ("Distinct node creation stream as in operation 64.",
                   "Distinct edge creation stream as in operation 64.", *streams[1:],
                   "Nonnegative shared logical graph operation limit.") + creation_common,
               result_intention=result_intention, return_argument_intention="Number of staged logical operations.")

    replace_plan_create_edit_remove_fn, replace_plan_create_edit_remove_args = g.function(
               104, ("int64",) * 16, "int64", "Group creation and edit phases with replacement retries.",
               lambda block, args: plan_create_edit_remove_draft(block, args, compact_replacement=True),
               parameter_intentions=private_prefix + streams + ("Nonnegative shared logical graph operation limit.",)
                   + creation_common,
               result_intention=result_intention, return_argument_intention="Number of staged logical operations.")

    g.function(105, ("int64",) * 18, "int64", "Compact selected leaves before phases with replacement retries.",
               lambda block, args: compact_and_plan_graph_draft(block, args, compact_replacement=True),
               parameter_intentions=private_prefix + ("Distinct selected table and key pairs.",) + streams +
                   ("Nonnegative selected compaction limit.", "Nonnegative shared logical graph operation limit.")
                   + creation_common,
               result_intention=result_intention, return_argument_intention="Number of staged logical operations.")

    g.function(106, ("int64",) * 17, "int64", "Compact creation targets before phases with replacement retries.",
               lambda block, args: compact_creation_leaves_and_plan(block, args, compact_replacement=True),
               parameter_intentions=private_prefix + streams + ("Nonnegative shared logical graph operation limit.",)
                   + creation_common + ("Nonnegative creation-target compaction limit, including duplicates.",),
               result_intention=result_intention, return_argument_intention="Number of staged logical operations.")

    g.function(107, ("int64",) * 18, "int64", "Compact creation and update targets with replacement retries.",
               lambda block, args: compact_creation_and_update_phases(block, args, compact_replacement=True),
               parameter_intentions=private_prefix + streams + ("Nonnegative shared logical graph operation limit.",)
                   + creation_common + ("Nonnegative creation-target compaction limit, including duplicates.",
                                        "Nonnegative update-target compaction limit, including duplicates."),
               result_intention=result_intention, return_argument_intention="Number of staged logical operations.")

    g.function(108, ("int64",) * 19, "int64", "Compact selected leaves and update targets with replacement retries.",
               lambda block, args: compact_selected_and_update_phases(block, args, compact_replacement=True),
               parameter_intentions=private_prefix + ("Distinct selected table and key pairs.",) + streams +
                   ("Nonnegative selected compaction limit.", "Nonnegative shared logical graph operation limit.")
                   + creation_common + ("Nonnegative update-target compaction limit, including duplicates.",),
               result_intention=result_intention, return_argument_intention="Number of staged logical operations.")

    def retire_overflow_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable descriptor sequence and retirement limit.")
        s.require(op("less", c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 3)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        s.require(eq(eq(a(args, 1), a(args, 0)), c(0)), state)
        s.require(eq(eq(a(args, 1), v(cache)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure the bitmap descriptor sequence.")
        s.require(eq(op("remainder", v(length), c(32)), c(0)), state)
        pages = s.declare(call(11, 6, v(cache)), "Measure file pages for cycle markers.")
        ids = s.declare(call(7, 1, op("divide", v(length), c(32))), "Allocate bitmap ID workspace.")
        body, release_ids = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        sizes = (c(32), c(4096), c(4096), c(4096), c(4096), c(8), c(4096), v(pages))

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                descriptor, verify, overflow, bitmap, target, indexes, images, markers = scratch
                steps.edge(g.call(retire_overflow_fn, retire_overflow_args,
                    (a(args, 0), a(args, 1), descriptor, v(ids), verify, a(args, 2), a(args, 3),
                     overflow, bitmap, target, indexes, images, markers)))
                return
            handle = steps.declare(g.native_call(6, 10, sizes[depth]),
                                   f"Allocate overflow retirement workspace {depth + 1}.")
            work, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(work, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (work.block, cleanup.block)))

        allocate(body, 0, ())
        release_ids.edge(call(7, 10, v(ids)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_ids.block)))
        return c(0), s.position

    retire_overflow_scoped_fn, retire_overflow_scoped_args = g.function(
               None, ("int64",) * 4, "int64", "Retire a validated overflow chain with scoped scratch.",
               retire_overflow_scoped,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated complete bitmap descriptor sequence.",
                                     "Positive first page of the retired chain.",
                                     "Nonnegative maximum retired overflow pages."),
               result_intention="Zero after releasing the retired chain. Caller proves ownership, removes the "
                                "old reference and discards the private set on failure.",
               return_argument_intention="Zero after retirement.")

    node_overflow_intentions = (
        "Disposable private active write set bound to a stable exclusively locked cache.",
        "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
        "Distinct packed node-update stream accepted by operation 71.", "Nonnegative maximum updates.",
        "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog record bytes.",
        "Nonnegative per-tree footprint limit.", "Distinct 16-byte output receiving final record bytes and count.",
        "Nonnegative maximum cumulative intention bytes.", "Distinct caller-validated bitmap descriptor sequence.",
        "Nonnegative maximum retired overflow pages per replacement.")
    node_overflow_result = ("Number of staged updates. Existing inline and overflow nodes are supported; "
                            "replacement records must fit inline. Old overflow pages are retired only after "
                            "staging a replacement. Caller proves ownership and descriptor mapping, keeps inputs "
                            "stable and discards private set and output on failure. No allocation, split, indexed "
                            "changes or publication.")
    retire_nodes_fn, retire_nodes_args = g.function(
               109, ("int64",) * 14, "int64", "Stage node updates and retire old overflow chains.",
               lambda block, args: update_node_fields_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=node_overflow_intentions, result_intention=node_overflow_result,
               return_argument_intention="Number of staged node updates.")
    compact_retire_nodes_fn, compact_retire_nodes_args = g.function(
               110, ("int64",) * 14, "int64", "Compact node replacements and retire old overflow chains.",
               lambda block, args: update_node_fields_draft(block, args, compact_replacement=True,
                                                            reclaim_old_overflow=True),
               parameter_intentions=node_overflow_intentions, result_intention=node_overflow_result,
               return_argument_intention="Number of staged node updates.")

    constant_overflow_intentions = (
        "Disposable private active write set bound to a stable exclusively locked cache.",
        "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
        "Distinct packed physical or logical constant-update stream as specified by the operation.",
        "Nonnegative maximum updates.", "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog record bytes.",
        "Nonnegative per-tree footprint limit.", "Distinct 16-byte output receiving final record bytes and count.",
        "Nonnegative maximum cumulative encoded constant bytes.", "Distinct caller-validated bitmap descriptor sequence.",
        "Nonnegative maximum retired overflow pages per replacement.")
    constant_overflow_result = ("Number of staged updates. Existing inline and overflow constants are supported; "
                                "replacement records must fit inline. Old overflow pages are retired only after "
                                "staging a replacement. Caller proves ownership and descriptor mapping, keeps "
                                "inputs stable and discards private set and output on failure. No allocation, "
                                "split, indexed changes or publication.")
    retire_constants_fn, retire_constants_args = g.function(
               111, ("int64",) * 14, "int64", "Stage physical constant updates and retire old overflow chains.",
               lambda block, args: update_constants_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=constant_overflow_intentions, result_intention=constant_overflow_result,
               return_argument_intention="Number of staged constant updates.")
    compact_retire_constants_fn, compact_retire_constants_args = g.function(
               112, ("int64",) * 14, "int64", "Compact constant replacements and retire old overflow chains.",
               lambda block, args: update_constants_draft(block, args, compact_replacement=True,
                                                          reclaim_old_overflow=True),
               parameter_intentions=constant_overflow_intentions, result_intention=constant_overflow_result,
               return_argument_intention="Number of staged constant updates.")
    retire_logical_fn, retire_logical_args = g.function(
               113, ("int64",) * 14, "int64", "Plan logical constant updates and retire old overflow chains.",
               lambda block, args: plan_constant_updates_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=constant_overflow_intentions, result_intention=constant_overflow_result,
               return_argument_intention="Number of staged constant updates.")
    compact_retire_logical_fn, compact_retire_logical_args = g.function(
               114, ("int64",) * 14, "int64", "Compact logical constant replacements and retire overflow chains.",
               lambda block, args: plan_constant_updates_draft(block, args, compact_replacement=True,
                                                               reclaim_old_overflow=True),
               parameter_intentions=constant_overflow_intentions, result_intention=constant_overflow_result,
               return_argument_intention="Number of staged constant updates.")

    property_overflow_result = ("Number of staged property updates. Node and constant groups can retire replaced "
                                "overflow chains after staging inline replacements. Caller validates ownership and "
                                "mapping, keeps inputs stable and discards private set and output on failure. "
                                "No allocation, split, indexed changes or publication.")
    property_group_intentions = private_prefix + (
        "Distinct packed node-update stream.", "Distinct packed logical constant-update stream.",
        "Distinct packed metadata-update stream.", "Nonnegative shared operation limit.",
        "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
        "Nonnegative per-tree footprint limit.", "Distinct 16-byte output receiving final record bytes and count.",
        "Nonnegative maximum cumulative intention bytes.", "Nonnegative maximum cumulative encoded constant bytes.",
        "Distinct caller-validated bitmap descriptor sequence.", "Nonnegative maximum retired pages per replacement.")
    retire_property_groups_fn, retire_property_groups_args = g.function(
               115, ("int64",) * 17, "int64", "Stage property groups and retire old overflow chains.",
               lambda block, args: stage_property_groups_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=property_group_intentions, result_intention=property_overflow_result,
               return_argument_intention="Number of staged property updates.")
    compact_retire_property_groups_fn, compact_retire_property_groups_args = g.function(
               116, ("int64",) * 17, "int64", "Compact property replacements and retire overflow chains.",
               lambda block, args: stage_property_groups_draft(block, args, compact_replacement=True,
                                                               reclaim_old_overflow=True),
               parameter_intentions=property_group_intentions, result_intention=property_overflow_result,
               return_argument_intention="Number of staged property updates.")
    property_batch_intentions = private_prefix + (
        "Distinct logical property-update stream as in operation 78.", "Nonnegative shared operation limit.",
        "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
        "Nonnegative per-tree footprint limit.", "Distinct 16-byte output receiving final record bytes and count.",
        "Nonnegative maximum cumulative intention bytes.", "Nonnegative maximum cumulative encoded constant bytes.",
        "Distinct caller-validated bitmap descriptor sequence.", "Nonnegative maximum retired pages per replacement.")
    retire_property_batch_fn, retire_property_batch_args = g.function(
               117, ("int64",) * 15, "int64", "Group property updates and retire old overflow chains.",
               lambda block, args: plan_property_batch_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=property_batch_intentions, result_intention=property_overflow_result,
               return_argument_intention="Number of staged property updates.")
    compact_retire_property_batch_fn, compact_retire_property_batch_args = g.function(
               118, ("int64",) * 15, "int64", "Compact property replacements and retire overflow chains.",
               lambda block, args: plan_property_batch_draft(block, args, compact_replacement=True,
                                                            reclaim_old_overflow=True),
               parameter_intentions=property_batch_intentions, result_intention=property_overflow_result,
               return_argument_intention="Number of staged property updates.")

    graph_overflow_result = ("Number of staged graph updates. Node and constant groups can retire replaced "
                             "overflow chains after staging inline replacements. Caller validates ownership and "
                             "mapping, keeps inputs stable and discards private set and output on failure. "
                             "No allocation, split, indexed changes or publication.")
    graph_group_intentions = private_prefix + (
        "Distinct logical property-update stream.", "Distinct packed partial edge-update stream.",
        "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
        "Nonnegative per-tree footprint limit.", "Distinct 16-byte output receiving final record bytes and count.",
        "Nonnegative maximum cumulative intention bytes.", "Nonnegative maximum cumulative encoded constant bytes.",
        "Distinct caller-validated bitmap descriptor sequence.", "Nonnegative maximum retired pages per replacement.")
    retire_graph_groups_fn, retire_graph_groups_args = g.function(
               119, ("int64",) * 16, "int64", "Stage graph groups and retire old overflow chains.",
               lambda block, args: stage_graph_updates_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=graph_group_intentions, result_intention=graph_overflow_result,
               return_argument_intention="Number of staged graph updates.")
    compact_retire_graph_groups_fn, compact_retire_graph_groups_args = g.function(
               120, ("int64",) * 16, "int64", "Compact graph property replacements and retire overflow chains.",
               lambda block, args: stage_graph_updates_draft(block, args, compact_replacement=True,
                                                            reclaim_old_overflow=True),
               parameter_intentions=graph_group_intentions, result_intention=graph_overflow_result,
               return_argument_intention="Number of staged graph updates.")
    graph_batch_intentions = private_prefix + (
        "Distinct logical graph-update stream as in operation 80.", "Nonnegative shared operation limit.",
        "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
        "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
        "Distinct 16-byte output receiving final record bytes and count.", "Nonnegative maximum cumulative intention bytes.",
        "Nonnegative maximum cumulative encoded constant bytes.", "Distinct caller-validated bitmap descriptor sequence.",
        "Nonnegative maximum retired pages per replacement.")
    retire_graph_batch_fn, retire_graph_batch_args = g.function(
               121, ("int64",) * 15, "int64", "Group graph updates and retire old overflow chains.",
               lambda block, args: plan_graph_updates_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=graph_batch_intentions, result_intention=graph_overflow_result,
               return_argument_intention="Number of staged graph updates.")
    compact_retire_graph_batch_fn, compact_retire_graph_batch_args = g.function(
               122, ("int64",) * 15, "int64", "Group compacted graph replacements and retire overflow chains.",
               lambda block, args: plan_graph_updates_draft(block, args, compact_replacement=True,
                                                            reclaim_old_overflow=True),
               parameter_intentions=graph_batch_intentions, result_intention=graph_overflow_result,
               return_argument_intention="Number of staged graph updates.")
    graph_compact_intentions = graph_batch_intentions[:13] + (
        "Nonnegative update-target compaction limit, including duplicates.",) + graph_batch_intentions[13:]
    compact_targets_retire_fn, compact_targets_retire_args = g.function(
               123, ("int64",) * 16, "int64", "Compact graph targets and retire old overflow chains.",
               lambda block, args: compact_update_leaves_and_plan(block, args, reclaim_old_overflow=True),
               parameter_intentions=graph_compact_intentions, result_intention=graph_overflow_result,
               return_argument_intention="Number of staged graph updates.")
    compact_targets_retire_replace_fn, compact_targets_retire_replace_args = g.function(
               124, ("int64",) * 16, "int64", "Compact graph targets and retire old overflow chains.",
               lambda block, args: compact_update_leaves_and_plan(block, args, compact_replacement=True,
                                                                  reclaim_old_overflow=True),
               parameter_intentions=graph_compact_intentions, result_intention=graph_overflow_result,
               return_argument_intention="Number of staged graph updates.")

    phased_overflow_intentions = private_prefix + (
        "Distinct logical graph-update stream as in operation 80.", "Distinct removal stream as in operation 67.",
        "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
        "Nonnegative per-tree footprint limit.", "Distinct 16-byte output receiving final record bytes and count.",
        "Distinct 16-byte output receiving removed node and edge counts.",
        "Nonnegative maximum cumulative intention bytes.", "Nonnegative maximum cumulative encoded constant bytes.")
    phased_result = ("Total staged updates and removals. Each phase validates separately; caller validates ownership "
                     "and mapping, keeps inputs stable and discards private set and outputs on failure. Old overflow "
                     "chains may be retired after inline replacement. No allocation, splitting, index updates or publication.")
    descriptor_intentions = ("Distinct caller-validated bitmap descriptor sequence.",
                            "Nonnegative maximum retired pages per replacement.")
    retire_updates_removals_fn, retire_updates_removals_args = g.function(
               125, ("int64",) * 17, "int64", "Stage updates with overflow retirement followed by removals.",
               lambda block, args: stage_updates_and_removals_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=phased_overflow_intentions + descriptor_intentions,
               result_intention=phased_result, return_argument_intention="Number of staged graph operations.")
    compact_retire_updates_removals_fn, compact_retire_updates_removals_args = g.function(
               126, ("int64",) * 17, "int64", "Stage compacted overflow updates followed by removals.",
               lambda block, args: stage_updates_and_removals_draft(
                   block, args, compact_replacement=True, reclaim_old_overflow=True),
               parameter_intentions=phased_overflow_intentions + descriptor_intentions,
               result_intention=phased_result, return_argument_intention="Number of staged graph operations.")
    compact_phased_intentions = phased_overflow_intentions + (
        "Nonnegative update-target compaction limit, including duplicates.",) + descriptor_intentions
    compact_targets_retire_removals_fn, compact_targets_retire_removals_args = g.function(
               127, ("int64",) * 18, "int64", "Compact and stage overflow updates followed by removals.",
               lambda block, args: compact_updates_and_remove(block, args, reclaim_old_overflow=True),
               parameter_intentions=compact_phased_intentions, result_intention=phased_result,
               return_argument_intention="Number of staged graph operations.")
    compact_targets_retire_removals_replace_fn, compact_targets_retire_removals_replace_args = g.function(
               128, ("int64",) * 18, "int64", "Compact and stage overflow updates followed by removals.",
               lambda block, args: compact_updates_and_remove(
                   block, args, compact_replacement=True, reclaim_old_overflow=True),
               parameter_intentions=compact_phased_intentions, result_intention=phased_result,
               return_argument_intention="Number of staged graph operations.")

    creation_group_intentions = private_prefix + (
        "Distinct node creation stream as in operation 64.", "Distinct edge creation stream as in operation 64.",
        "Distinct logical graph-update stream as in operation 80.", "Distinct removal stream as in operation 67.",
        "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
        "Nonnegative per-tree footprint limit.", "Distinct 16-byte output receiving final record bytes and count.",
        "Distinct 16-byte output receiving removed node and edge counts.",
        "Nonnegative maximum cumulative intention bytes.", "Nonnegative maximum cumulative encoded constant bytes.")
    creation_result = ("Total logical operations. Creations, updates and removals validate separately in order; "
                       "caller validates ownership and mapping, keeps inputs stable and discards private set "
                       "and outputs on failure. Old overflow chains may be retired after inline replacement. "
                       "No overflow allocation, splitting, index updates or publication.")
    retire_create_edit_remove_fn, retire_create_edit_remove_args = g.function(
               129, ("int64",) * 19, "int64", "Stage graph phases with overflow retirement.",
               lambda block, args: stage_create_edit_remove_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=creation_group_intentions + descriptor_intentions, result_intention=creation_result,
               return_argument_intention="Number of staged graph operations.")
    compact_retire_create_edit_remove_fn, compact_retire_create_edit_remove_args = g.function(
               130, ("int64",) * 19, "int64", "Stage graph phases with compacted overflow replacement.",
               lambda block, args: stage_create_edit_remove_draft(
                   block, args, compact_replacement=True, reclaim_old_overflow=True),
               parameter_intentions=creation_group_intentions + descriptor_intentions, result_intention=creation_result,
               return_argument_intention="Number of staged graph operations.")
    creation_batch_intentions = private_prefix + (
        "Distinct ordered creation stream as in operation 83.", "Distinct logical graph-update stream as in operation 80.",
        "Distinct removal stream as in operation 67.", "Nonnegative shared operation limit.",
        "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
        "Nonnegative per-tree footprint limit.", "Distinct 16-byte output receiving final record bytes and count.",
        "Distinct 16-byte output receiving removed node and edge counts.",
        "Nonnegative maximum cumulative intention bytes.", "Nonnegative maximum cumulative encoded constant bytes.")
    retire_plan_phases_fn, retire_plan_phases_args = g.function(
               131, ("int64",) * 18, "int64", "Group graph phases with overflow retirement.",
               lambda block, args: plan_create_edit_remove_draft(block, args, reclaim_old_overflow=True),
               parameter_intentions=creation_batch_intentions + descriptor_intentions, result_intention=creation_result,
               return_argument_intention="Number of staged graph operations.")
    compact_retire_plan_phases_fn, compact_retire_plan_phases_args = g.function(
               132, ("int64",) * 18, "int64", "Group graph phases with compacted overflow replacement.",
               lambda block, args: plan_create_edit_remove_draft(
                   block, args, compact_replacement=True, reclaim_old_overflow=True),
               parameter_intentions=creation_batch_intentions + descriptor_intentions, result_intention=creation_result,
               return_argument_intention="Number of staged graph operations.")

    selected_intentions = private_prefix + (
        "Distinct packed caller-selected table and routing-key pairs.",) + creation_batch_intentions[3:6] + (
        "Nonnegative selected compaction limit, including duplicates.",) + creation_batch_intentions[6:]
    creation_compact_intentions = creation_batch_intentions + (
        "Nonnegative creation-target compaction limit, including duplicates.",)
    modes = (
        (133, compact_and_plan_graph_draft, selected_intentions),
        (135, compact_creation_leaves_and_plan, creation_compact_intentions),
        (137, compact_creation_and_update_phases, creation_compact_intentions +
         ("Nonnegative update-target compaction limit, including duplicates.",)),
        (139, compact_selected_and_update_phases, selected_intentions +
         ("Nonnegative update-target compaction limit, including duplicates.",)),
    )
    for external, function, intentions in modes:
        for offset, compact in ((0, False), (1, True)):
            g.function(external + offset, ("int64",) * (len(intentions) + 2), "int64",
                       "Compact graph targets and stage phases with overflow retirement.",
                       lambda block, args, function=function, compact=compact: function(
                           block, args, compact_replacement=compact, reclaim_old_overflow=True),
                       parameter_intentions=intentions + descriptor_intentions, result_intention=creation_result,
                       return_argument_intention="Number of staged graph operations.")

    planner = g.node(K.EXTERNAL_FUNCTION, "Call source library 64:9.")
    prototype, definitions = g.prototype(("int64",) * 4, "int64")
    g.edge(planner, prototype, 1, 0)
    g.imports.append({"local_node_id": planner, "library_id": 64, "external_id": 9,
                      "source": 0, "bundle_version": None})

    def stage_node_overflow_auto(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (7, 8, 10, 11):
            s.require(le(c(0), a(args, index)), state)
        s.require(op("less", c(0), a(args, 3)), state)
        s.require(le(a(args, 8), c(2**63 - 33)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 6))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        source_length = s.declare(g.native_call(6, 11, a(args, 6)), "Measure the intention source buffer.")
        s.require(le(a(args, 7), v(source_length)), state)
        s.require(le(a(args, 8), op("subtract", v(source_length), a(args, 7))), state)
        length = s.declare(op("add", a(args, 8), c(32)), "Measure the encoded node record.")
        pages = s.declare(op("add", op("divide", v(length), c(4060)),
                             op("less", c(0), op("remainder", v(length), c(4060)))),
                          "Count required overflow pages without rounding overflow.")
        s.require(le(v(pages), a(args, 11)), state)
        s.require(le(v(pages), c((2**63 - 1) // 8)), state)
        sequence_length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure the bitmap descriptors.")
        s.require(eq(op("remainder", v(sequence_length), c(32)), c(0)), state)
        selected = s.declare(g.native_call(6, 10, op("multiply", v(pages), c(8))),
                             "Allocate the planned page IDs.")
        result = s.declare(c(0), "Return the overflow-reference insertion result.")
        body, release_selected = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        found = body.declare(g.call(planner, definitions, (a(args, 0), a(args, 1), v(selected), a(args, 10))),
                             "Plan currently free pages without changing the private draft.")
        body.require(eq(v(found), v(pages)), state)
        vector = body.declare(call(7, 1, op("divide", v(sequence_length), c(32))),
                              "Allocate the bitmap-owner vector.")
        work, release_vector = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        sizes = (c(32), c(4096), v(length), c(4096), c(4096), c(4096),
                 c(16), c(8192), c(4096), c(4096), c(4096), c(32))

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                descriptor, verify, record, overflow, bitmap, target, indexes, images, root, leaf, work, envelope = scratch
                steps.edge(g.assign(result, g.call(node_overflow_linked_fn, node_overflow_linked_args,
                    (a(args, 0), a(args, 1), descriptor, v(vector), verify, a(args, 4), a(args, 5),
                     a(args, 6), a(args, 7), a(args, 8), record, v(selected), overflow, bitmap, target,
                     indexes, images, a(args, 9), a(args, 2), a(args, 3), root, leaf, work, envelope))))
                steps.require(le(call(18, 3, a(args, 0)), a(args, 10)), state)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[depth]),
                                   f"Allocate overflow node workspace {depth + 1}.")
            inner, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(inner, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (inner.block, cleanup.block)))

        allocate(work, 0, ())
        release_vector.edge(call(7, 10, v(vector)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (work.block, release_vector.block)))
        release_selected.edge(g.native_call(6, 17, v(selected)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_selected.block)))
        return v(result), s.position

    auto_node_overflow_fn, auto_node_overflow_args = g.function(
               141, ("int64",) * 12, "int64", "Plan, encode and link a new overflow-backed node.",
               stage_node_overflow_auto,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated complete bitmap descriptor sequence.",
                                     "Caller-validated node tree root page ID.", "Positive node ID.", "Node kind.",
                                     "Activation flag, zero or one.", "Distinct UTF-8 intention source buffer.",
                                     "Nonnegative source offset.", "Nonnegative intention byte length.",
                                     "Catalog table count, nine or ten.", "Nonnegative staged-page limit.",
                                     "Nonnegative maximum overflow pages."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds. "
                                "Selects currently free pages before linking; caller proves ownership and "
                                "reservations, reclaims any old chain and validates graph semantics. Discard "
                                "the private set on failure or minus one. No split, file resize or publication.",
               return_argument_intention="Insertion result or minus one on leaf bounds.")

    allocated_node_intentions = node_overflow_intentions[:-1] + (
        "Nonnegative maximum allocated or retired overflow pages per replacement.",)
    allocated_node_updates = {}
    for external, compact, retire in ((142, False, False), (143, True, False),
                                      (144, False, True), (145, True, True)):
        allocated_node_updates[compact, retire] = g.function(
                   external, ("int64",) * 14, "int64", "Stage ordered node updates with overflow allocation.",
                   lambda block, args, compact=compact, retire=retire: update_node_fields_draft(
                       block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                       allocate_new_overflow=True),
                   parameter_intentions=allocated_node_intentions,
                   result_intention=("Number of staged updates. New oversized nodes use currently free overflow "
                                     "pages; old overflow nodes are " + ("retired after replacement" if retire else
                                     "rejected") + ". Caller proves ownership and descriptor mapping, keeps the view "
                                     "stable, validates final ownership and discards private set and output on "
                                     "failure. No split, indexed changes or publication."),
                   return_argument_intention="Number of staged node updates.")

    def stage_constant_overflow_auto(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct buffers.")
        for index in (6, 7, 9, 10):
            s.require(le(c(0), a(args, index)), state)
        s.require(op("less", c(0), a(args, 3)), state)
        s.require(le(a(args, 7), c(2**63 - 17)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 5))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        source_length = s.declare(g.native_call(6, 11, a(args, 5)), "Measure the constant source buffer.")
        s.require(le(a(args, 6), v(source_length)), state)
        s.require(le(a(args, 7), op("subtract", v(source_length), a(args, 6))), state)
        length = s.declare(op("add", a(args, 7), c(16)), "Measure the encoded constant record.")
        pages = s.declare(op("add", op("divide", v(length), c(4060)),
                             op("less", c(0), op("remainder", v(length), c(4060)))),
                          "Count required overflow pages without rounding overflow.")
        s.require(le(v(pages), a(args, 10)), state)
        s.require(le(v(pages), c((2**63 - 1) // 8)), state)
        sequence_length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure the bitmap descriptors.")
        s.require(eq(op("remainder", v(sequence_length), c(32)), c(0)), state)
        selected = s.declare(g.native_call(6, 10, op("multiply", v(pages), c(8))),
                             "Allocate the planned page IDs.")
        result = s.declare(c(0), "Return the overflow-reference insertion result.")
        body, release_selected = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        found = body.declare(g.call(planner, definitions, (a(args, 0), a(args, 1), v(selected), a(args, 9))),
                             "Plan currently free pages without changing the private draft.")
        body.require(eq(v(found), v(pages)), state)
        vector = body.declare(call(7, 1, op("divide", v(sequence_length), c(32))),
                              "Allocate the bitmap-owner vector.")
        work, release_vector = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        sizes = (c(32), c(4096), v(length), c(4096), c(4096), c(4096),
                 c(16), c(8192), c(4096), c(4096), c(4096), c(32))

        def allocate(steps, depth, scratch):
            if depth == len(sizes):
                descriptor, verify, record, overflow, bitmap, target, indexes, images, root, leaf, work, envelope = scratch
                steps.edge(g.assign(result, g.call(constant_overflow_linked_fn, constant_overflow_linked_args,
                    (a(args, 0), a(args, 1), descriptor, v(vector), verify, a(args, 5), a(args, 6), a(args, 7),
                     record, v(selected), overflow, bitmap, target, indexes, images, a(args, 4), a(args, 8),
                     a(args, 2), a(args, 3), root, leaf, work, envelope))))
                steps.require(le(call(18, 3, a(args, 0)), a(args, 9)), state)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[depth]),
                                   f"Allocate overflow constant workspace {depth + 1}.")
            inner, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(inner, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (inner.block, cleanup.block)))

        allocate(work, 0, ())
        release_vector.edge(call(7, 10, v(vector)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (work.block, release_vector.block)))
        release_selected.edge(g.native_call(6, 17, v(selected)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_selected.block)))
        return v(result), s.position

    auto_constant_overflow_fn, auto_constant_overflow_args = g.function(
               146, ("int64",) * 11, "int64", "Plan, encode and link a new overflow-backed constant.",
               stage_constant_overflow_auto,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct caller-validated complete bitmap descriptor sequence.",
                                     "Caller-validated constant tree root page ID.", "Positive node ID.",
                                     "Constant table ID: text 5 or bytes 10.", "Distinct text or byte source buffer.",
                                     "Nonnegative source offset.", "Nonnegative source byte length.",
                                     "Catalog table count, nine or ten.", "Nonnegative staged-page limit.",
                                     "Nonnegative maximum overflow pages."),
               result_intention="One for insertion, zero for replacement, or minus one on leaf bounds. "
                                "Selects currently free pages before linking; caller proves ownership and "
                                "reservations, reclaims any old chain and validates graph semantics. Discard "
                                "the private set on failure or minus one. No split, file resize or publication.",
               return_argument_intention="Insertion result or minus one on leaf bounds.")

    allocated_constant_intentions = constant_overflow_intentions[:-1] + (
        "Nonnegative maximum allocated or retired overflow pages per replacement.",)
    allocated_constant_physical = {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        result_intention = ("Number of staged constant updates. New oversized text or byte values use currently "
                            "free overflow pages; old overflow values are " +
                            ("retired after replacement" if retire else "rejected") +
                            ". Caller proves ownership and descriptor mapping, validates final ownership and "
                            "discards the private set and output on failure. No split, indexed changes or publication.")
        allocated_constant_physical[compact, retire] = g.function(
               147 + offset, ("int64",) * 14, "int64", "Stage physical constant updates with overflow allocation.",
               lambda block, args, compact=compact, retire=retire: update_constants_draft(
                   block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                   allocate_new_overflow=True),
               parameter_intentions=allocated_constant_intentions, result_intention=result_intention,
               return_argument_intention="Number of staged constant updates.")
    allocated_constant_logical = {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        allocated_constant_logical[compact, retire] = g.function(
                   151 + offset, ("int64",) * 14, "int64", "Stage logical constant updates with overflow allocation.",
                   lambda block, args, compact=compact, retire=retire: plan_constant_updates_draft(
                       block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                       allocate_new_overflow=True),
                   parameter_intentions=allocated_constant_intentions,
                   result_intention=("Number of staged logical constant updates. Resolves text and byte kinds, "
                                     "decodes hexadecimal byte input and can allocate overflow pages. Old overflow "
                                     "chains are " + ("retired after replacement" if retire else "rejected") +
                                     ". Caller validates ownership and discards private set and output on failure. "
                                     "No split, indexed changes or publication."),
                   return_argument_intention="Number of staged constant updates.")

    allocated_property_group_intentions = property_group_intentions[:-1] + (
        "Nonnegative maximum allocated or retired overflow pages per replacement.",)
    allocated_property_batch_intentions = property_batch_intentions[:-1] + (
        "Nonnegative maximum allocated or retired overflow pages per replacement.",)
    allocated_property_groups = {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        result_intention = ("Number of staged property updates. Node and constant groups can allocate overflow "
                            "pages; old chains are " + ("retired after replacement" if retire else "rejected") +
                            ". Groups validate independently. Caller proves ownership and descriptor mapping, "
                            "validates final ownership and discards private set and output on failure. "
                            "No split, indexed changes or publication.")
        allocated_property_groups[compact, retire] = g.function(
               155 + offset, ("int64",) * 17, "int64", "Stage property groups with overflow allocation.",
               lambda block, args, compact=compact, retire=retire: stage_property_groups_draft(
                   block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                   allocate_new_overflow=True),
               parameter_intentions=allocated_property_group_intentions, result_intention=result_intention,
               return_argument_intention="Number of staged property updates.")
    allocated_property_batches = {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        allocated_property_batches[compact, retire] = g.function(
                   159 + offset, ("int64",) * 15, "int64", "Group property updates with overflow allocation.",
                   lambda block, args, compact=compact, retire=retire: plan_property_batch_draft(
                       block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                       allocate_new_overflow=True),
                   parameter_intentions=allocated_property_batch_intentions,
                   result_intention=("Number of staged logical property updates. Grouped node and constant updates "
                                     "can allocate overflow pages; old chains are " +
                                     ("retired after replacement" if retire else "rejected") +
                                     ". Caller validates ownership and discards private set and output on failure. "
                                     "No split, indexed changes or publication."),
                   return_argument_intention="Number of staged property updates.")

    allocated_graph_group_intentions = graph_group_intentions[:-1] + (
        "Nonnegative maximum allocated or retired overflow pages per replacement.",)
    allocated_graph_batch_intentions = graph_batch_intentions[:-1] + (
        "Nonnegative maximum allocated or retired overflow pages per replacement.",)
    allocated_graph_compact_intentions = graph_compact_intentions[:-1] + (
        "Nonnegative maximum allocated or retired overflow pages per replacement.",)
    allocated_graph_groups, allocated_graph_batches = {}, {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        result_intention = ("Number of staged graph updates. Node and constant groups can allocate overflow pages; "
                            "old chains are " + ("retired after replacement" if retire else "rejected") +
                            ". Caller validates ownership and mapping and discards private set and output on "
                            "failure. No splitting, indexed changes or publication.")
        allocated_graph_groups[compact, retire] = g.function(
               163 + offset, ("int64",) * 16, "int64", "Stage graph groups with overflow allocation.",
               lambda block, args, compact=compact, retire=retire: stage_graph_updates_draft(
                   block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                   allocate_new_overflow=True),
               parameter_intentions=allocated_graph_group_intentions, result_intention=result_intention,
               return_argument_intention="Number of staged graph updates.")
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        allocated_graph_batches[compact, retire] = g.function(
               167 + offset, ("int64",) * 15, "int64", "Group graph updates with overflow allocation.",
               lambda block, args, compact=compact, retire=retire: plan_graph_updates_draft(
                   block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                   allocate_new_overflow=True),
               parameter_intentions=allocated_graph_batch_intentions,
               result_intention=("Number of staged graph updates. Caller validates ownership and discards private "
                                 "set and output on failure. No splitting, indexed changes or publication."),
               return_argument_intention="Number of staged graph updates.")
    allocated_graph_compactions = {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        allocated_graph_compactions[compact, retire] = g.function(
                   171 + offset, ("int64",) * 16, "int64",
                   "Compact graph targets and stage updates with overflow allocation.",
                   lambda block, args, compact=compact, retire=retire: compact_update_leaves_and_plan(
                       block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                       allocate_new_overflow=True),
                   parameter_intentions=allocated_graph_compact_intentions,
                   result_intention=("Number of staged graph updates, excluding bounded target compactions. Caller "
                                     "validates ownership and discards private set and output on failure. No "
                                     "splitting, indexed changes or publication."),
                   return_argument_intention="Number of staged graph updates.")

    allocated_descriptor_intentions = descriptor_intentions[:-1] + (
        "Nonnegative maximum allocated or retired overflow pages per replacement.",)
    allocated_update_removal_phases = {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        result_intention = ("Number of staged updates and removals. Each phase validates independently; caller "
                            "validates ownership and discards private set and outputs on failure. Removal of "
                            "overflow-backed records is unsupported. No splitting, indexed changes or publication.")
        allocated_update_removal_phases[compact, retire] = g.function(
                   175 + offset, ("int64",) * 17, "int64",
                   "Stage overflow-allocating updates followed by removals.",
                   lambda block, args, compact=compact, retire=retire: stage_updates_and_removals_draft(
                       block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                       allocate_new_overflow=True),
                   parameter_intentions=phased_overflow_intentions + allocated_descriptor_intentions,
                   result_intention=result_intention, return_argument_intention="Number of staged graph operations.")
    allocated_update_removal_compactions = {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        allocated_update_removal_compactions[compact, retire] = g.function(
                   179 + offset, ("int64",) * 18, "int64",
                   "Compact targets and stage overflow-allocating updates followed by removals.",
                   lambda block, args, compact=compact, retire=retire: compact_updates_and_remove(
                       block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                       allocate_new_overflow=True),
                   parameter_intentions=compact_phased_intentions[:-2] + allocated_descriptor_intentions,
                   result_intention=("Number of staged updates and removals, excluding bounded compactions. Each "
                                     "phase validates independently; caller validates ownership and discards "
                                     "private set and outputs on failure. Removal of overflow-backed records is "
                                     "unsupported. No splitting, indexed changes or publication."),
                   return_argument_intention="Number of staged graph operations.")

    allocated_creation_groups = {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        result_intention = ("Number of graph operations. Creation, update and removal phases each validate. "
                            "Updates may allocate overflow; creations require inline records and removal of "
                            "overflow-backed records is unsupported. Caller validates ownership and discards "
                            "private set and outputs on failure. No splitting, indexes or publication.")
        allocated_creation_groups[compact, retire] = g.function(
                   183 + offset, ("int64",) * 19, "int64", "Stage three phases with overflow-allocating updates.",
                   lambda block, args, compact=compact, retire=retire: stage_create_edit_remove_draft(
                       block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                       allocate_new_overflow=True),
                   parameter_intentions=creation_group_intentions + allocated_descriptor_intentions,
                   result_intention=result_intention, return_argument_intention="Number of staged graph operations.")
    allocated_creation_batches = {}
    for offset, compact, retire in ((0, False, False), (1, True, False),
                                    (2, False, True), (3, True, True)):
        allocated_creation_batches[compact, retire] = g.function(
                   187 + offset, ("int64",) * 18, "int64", "Group three phases with overflow-allocating updates.",
                   lambda block, args, compact=compact, retire=retire: plan_create_edit_remove_draft(
                       block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                       allocate_new_overflow=True),
                   parameter_intentions=creation_batch_intentions + allocated_descriptor_intentions,
                   result_intention=("Number of graph operations. Each phase validates independently; creation "
                                     "requires inline records, and overflow-backed records cannot be removed. "
                                     "Caller validates ownership and discards private set and outputs on failure. "
                                     "No splitting, indexed changes or publication."),
                   return_argument_intention="Number of staged graph operations.")

    allocated_compaction_modes = (
        (191, compact_and_plan_graph_draft, selected_intentions),
        (195, compact_creation_leaves_and_plan, creation_compact_intentions),
        (199, compact_creation_and_update_phases, creation_compact_intentions +
         ("Nonnegative update-target compaction limit, including duplicates.",)),
        (203, compact_selected_and_update_phases, selected_intentions +
         ("Nonnegative update-target compaction limit, including duplicates.",)),
    )
    for external, function, intentions in allocated_compaction_modes:
        for offset, compact, retire in ((0, False, False), (1, True, False),
                                        (2, False, True), (3, True, True)):
            g.function(external + offset, ("int64",) * (len(intentions) + 2), "int64",
                       "Compact graph targets and stage overflow-allocating update phases.",
                       lambda block, args, function=function, compact=compact, retire=retire: function(
                           block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                           allocate_new_overflow=True),
                       parameter_intentions=intentions + allocated_descriptor_intentions,
                       result_intention=("Number of logical operations, excluding bounded compactions. Each phase "
                                         "validates independently; creations must fit inline, and overflow-backed "
                                         "removal is unsupported. Caller validates ownership and discards private "
                                         "set and outputs on failure. No splitting, indexes or publication."),
                       return_argument_intention="Number of staged graph operations.")

    deleted_record_intentions = (
        "Disposable private active write set bound to a stable exclusively locked cache.",
        "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
        "Distinct packed physical edit stream as in operation 65.", "Nonnegative maximum edit count.",
        "Nonnegative maximum inline value length.", "Nonnegative maximum staged pages.",
        "Distinct output buffer with eight bytes per edit result.", "Distinct 4096-byte root scratch.",
        "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.")
    deleted_draft_intentions = (
        "Disposable private active write set bound to a stable exclusively locked cache.",
        "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
        "Distinct packed physical edit stream as in operation 65.", "Nonnegative maximum edit count.",
        "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
        "Distinct output buffer with eight bytes per edit result.", "Nonnegative maximum catalog records.",
        "Nonnegative maximum catalog bytes.", "Nonnegative per-tree logical footprint limit.",
        "Distinct 16-byte output receiving final record bytes and count.")
    deletion_result = ("Number of staged edits. Existing overflow-backed records may be deleted and their chains "
                       "retired; replacing them remains unsupported. Caller validates ownership and mapping and "
                       "discards private set and outputs on failure. No splitting, allocation or publication.")
    retire_deleted_records_fn, retire_deleted_records_args = g.function(
               207, ("int64",) * 13, "int64", "Stage physical edits and retire deleted overflow chains.",
               lambda block, args: edit_inline_records(block, args, reclaim_deleted_overflow=True),
               parameter_intentions=deleted_record_intentions + descriptor_intentions,
               result_intention=deletion_result, return_argument_intention="Number of staged physical edits.")
    retire_deleted_draft_fn, retire_deleted_draft_args = g.function(
               208, ("int64",) * 14, "int64", "Validate physical edits and retire deleted overflow chains.",
               lambda block, args: edit_inline_draft(block, args, reclaim_deleted_overflow=True),
               parameter_intentions=deleted_draft_intentions + descriptor_intentions,
               result_intention=deletion_result, return_argument_intention="Number of staged physical edits.")
    retire_deleted_graph_fn, retire_deleted_graph_args = g.function(
               209, ("int64",) * 14, "int64", "Remove graph records and retire deleted overflow chains.",
               lambda block, args: remove_graph_draft(block, args, reclaim_deleted_overflow=True),
               parameter_intentions=private_prefix + (
                   "Distinct logical removal stream as in operation 67.", "Nonnegative maximum operations.",
                   "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                   "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                   "Nonnegative per-tree logical footprint limit.",
                   "Distinct 16-byte output receiving final record bytes and count.",
                   "Distinct 16-byte output receiving node and edge removal counts.") + descriptor_intentions,
               result_intention=("Number of removed nodes, edges and bindings. Deleted overflow-backed records "
                                 "have their chains retired. Caller validates ownership and mapping and discards "
                                 "private set and outputs on failure. No splitting, allocation or publication."),
               return_argument_intention="Number of staged graph removals.")

    removed_update_phases = {}
    for auto, function, intentions in (
            (False, stage_updates_and_removals_draft, phased_overflow_intentions + allocated_descriptor_intentions),
            (True, compact_updates_and_remove, compact_phased_intentions[:-2] + allocated_descriptor_intentions)):
        for allocate in (False, True):
            for retire in (False, True):
                for compact in (False, True):
                    external = 210 + 8 * auto + 4 * allocate + 2 * retire + compact
                    removed_update_phases[auto, allocate, retire, compact] = g.function(
                               external, ("int64",) * len(intentions), "int64",
                               "Stage updates and retire overflow chains during removals.",
                               lambda block, args, function=function, allocate=allocate, retire=retire, compact=compact:
                                   function(block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                                            allocate_new_overflow=allocate, reclaim_removed_overflow=True),
                               parameter_intentions=intentions,
                               result_intention=("Number of updates and removals, excluding bounded compactions. "
                                                 "Each phase validates independently. Removed overflow chains are "
                                                 "retired; caller validates ownership and discards private set and "
                                                 "outputs on failure. No splitting, indexes or publication."),
                               return_argument_intention="Number of staged graph operations.")

    removed_creation_groups = {}
    for allocate in (False, True):
        for retire in (False, True):
            for compact in (False, True):
                offset = 4 * allocate + 2 * retire + compact
                removed_creation_groups[allocate, retire, compact] = g.function(
                           226 + offset, ("int64",) * 19, "int64",
                           "Stage three phases and retire removed overflow chains.",
                           lambda block, args, allocate=allocate, retire=retire, compact=compact:
                               stage_create_edit_remove_draft(
                                   block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                                   allocate_new_overflow=allocate, reclaim_removed_overflow=True),
                           parameter_intentions=creation_group_intentions + allocated_descriptor_intentions,
                           result_intention=("Number of graph operations. Creation, update and removal phases "
                                             "validate independently; removed overflow chains are retired. "
                                             "Creations must fit inline. Caller validates ownership and discards "
                                             "private set and outputs on failure. No splitting, indexes or publication."),
                           return_argument_intention="Number of staged graph operations.")
    removed_creation_batches = {}
    for allocate in (False, True):
        for retire in (False, True):
            for compact in (False, True):
                offset = 4 * allocate + 2 * retire + compact
                removed_creation_batches[allocate, retire, compact] = g.function(
                           234 + offset, ("int64",) * 18, "int64",
                           "Group three phases and retire removed overflow chains.",
                           lambda block, args, allocate=allocate, retire=retire, compact=compact:
                               plan_create_edit_remove_draft(
                                   block, args, compact_replacement=compact, reclaim_old_overflow=retire,
                                   allocate_new_overflow=allocate, reclaim_removed_overflow=True),
                           parameter_intentions=creation_batch_intentions + allocated_descriptor_intentions,
                           result_intention=("Number of graph operations. Each phase validates independently, "
                                             "and removed overflow chains are retired. Creation requires inline "
                                             "records. Caller validates ownership and discards private set and "
                                             "outputs on failure. No splitting, indexes or publication."),
                           return_argument_intention="Number of staged graph operations.")

    def dispatch_removed_modes(steps, args, flag_offset, variants, call_args, state):
        flags = tuple(a(args, flag_offset + i) for i in range(3))
        for flag in flags:
            steps.require(eq(op("add", eq(flag, c(0)), eq(flag, c(1))), c(1)), state)
        result = steps.declare(c(0), "Return the selected overflow-aware phase result.")

        def choose(branch, depth, selected):
            if depth == len(flags):
                function, arguments = variants[tuple(selected)]
                branch.edge(g.assign(result, g.call(function, arguments, call_args)))
                return
            yes, no = branch.branch(eq(flags[depth], c(1)))
            choose(yes, depth + 1, (*selected, True))
            choose(no, depth + 1, (*selected, False))

        choose(steps, 0, ())
        return result

    runtime_flag_intentions = ("Zero or one to allocate overflow during updates.",
                               "Zero or one to retire replaced overflow chains.",
                               "Zero or one to compact replacements.")
    for external, function, intentions in (
            (242, compact_and_plan_graph_draft, selected_intentions),
            (243, compact_creation_leaves_and_plan, creation_compact_intentions),
            (244, compact_creation_and_update_phases, creation_compact_intentions +
             ("Nonnegative update-target compaction limit, including duplicates.",)),
            (245, compact_selected_and_update_phases, selected_intentions +
             ("Nonnegative update-target compaction limit, including duplicates.",))):
        full_intentions = intentions + allocated_descriptor_intentions + runtime_flag_intentions
        g.function(external, ("int64",) * len(full_intentions), "int64",
                   "Compact graph targets and retire overflow chains in three phases.",
                   lambda block, args, function=function: function(block, args, runtime_removed_flags=True),
                   parameter_intentions=full_intentions,
                   result_intention=("Number of graph operations, excluding bounded compactions. Each phase "
                                     "validates independently; removed overflow chains are retired. Creations "
                                     "must fit inline. Caller validates ownership and discards private set and "
                                     "outputs on failure. No splitting, indexes or publication."),
                   return_argument_intention="Number of staged graph operations.")

    allocated_logical_nodes_fn, allocated_logical_nodes_args = g.function(
        246, ("int64",) * 12, "int64", "Stage new logical nodes with optional overflow allocation.",
        lambda block, args: create_logical_nodes(block, args, allocate_new_overflow=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed non-constant logical nodes as in operation 60.",
                              "Nonnegative maximum nodes.", "Nonnegative maximum encoded record bytes.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                              "Distinct caller-validated complete bitmap descriptor sequence.",
                              "Nonnegative maximum overflow pages per node."),
        result_intention=("Number of newly inserted nodes. Oversized intentions allocate currently free overflow "
                          "pages. Caller proves ownership and descriptor mapping, validates graph semantics and "
                          "discards the private set on failure. No split, indexed changes or publication."),
        return_argument_intention="Number of newly staged logical nodes.")
    allocated_logical_integers_fn, allocated_logical_integers_args = g.function(
        247, ("int64",) * 12, "int64", "Stage new integer nodes with optional overflow allocation.",
        lambda block, args: create_logical_integers(block, args, allocate_new_overflow=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed logical integer nodes as in operation 61.",
                              "Nonnegative maximum nodes.", "Nonnegative maximum encoded record bytes.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                              "Distinct caller-validated complete bitmap descriptor sequence.",
                              "Nonnegative maximum overflow pages per node."),
        result_intention=("Number of newly inserted integer nodes and their constants. Oversized intentions "
                          "allocate currently free overflow pages. Caller proves ownership and descriptor mapping, "
                          "validates graph semantics and discards the private set on failure. No split, indexed "
                          "changes or publication."),
        return_argument_intention="Number of newly staged integer nodes.")
    allocated_logical_constants_fn, allocated_logical_constants_args = g.function(
        248, ("int64",) * 12, "int64", "Stage new text or byte nodes with optional overflow allocation.",
        lambda block, args: create_logical_constants(block, args, allocate_new_overflow=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed logical text or byte nodes as in operation 62.",
                              "Nonnegative maximum nodes.", "Nonnegative maximum encoded record bytes.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte leaf workspace.",
                              "Distinct caller-validated complete bitmap descriptor sequence.",
                              "Nonnegative maximum overflow pages per record."),
        result_intention=("Number of newly inserted text or byte nodes and their constants. Oversized intentions "
                          "and values allocate currently free overflow pages. Caller proves ownership and "
                          "descriptor mapping, validates graph semantics and discards the private set on failure. "
                          "No split, indexed changes or publication."),
        return_argument_intention="Number of newly staged text or byte nodes.")
    allocated_logical_graph_fn, allocated_logical_graph_args = g.function(
        249, ("int64",) * 16, "int64", "Stage logical graph creation with overflow allocation.",
        lambda block, args: create_logical_graph(block, args, allocate_new_overflow=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed logical node stream as in operation 63.",
                              "Distinct packed logical edge stream as in operation 58.",
                              "Nonnegative maximum logical nodes.", "Nonnegative maximum edges.",
                              "Nonnegative maximum encoded record bytes.", "Nonnegative maximum staged pages.",
                              "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                              "Distinct 4096-byte leaf workspace.", "Distinct 56-byte edge-record scratch.",
                              "Distinct 88-byte inline edge-envelope scratch.",
                              "Distinct caller-validated complete bitmap descriptor sequence.",
                              "Nonnegative maximum overflow pages per record."),
        result_intention=("Number of inserted node, constant and edge records. Oversized intentions and text/byte "
                          "values allocate currently free overflow pages. Caller validates ownership, complete "
                          "mapping and graph semantics and discards the private set on failure. No split, indexed "
                          "changes or publication."),
        return_argument_intention="Number of newly staged physical records.")
    allocated_create_draft_fn, allocated_create_draft_args = g.function(
        250, ("int64",) * 15, "int64", "Validate logical graph creation with overflow allocation.",
        lambda block, args: create_validated_draft(block, args, allocate_new_overflow=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed logical node stream as in operation 63.",
                              "Distinct packed logical edge stream as in operation 58.",
                              "Nonnegative maximum logical nodes.", "Nonnegative maximum edges.",
                              "Nonnegative maximum encoded record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum total catalog records.",
                              "Nonnegative maximum total catalog record bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct caller-validated complete bitmap descriptor sequence.",
                              "Nonnegative maximum overflow pages per record."),
        result_intention=("Number of inserted physical records after initial and final draft validation. Caller "
                          "validates ownership and complete mapping and discards the private set and output on "
                          "failure. No split, indexed changes or publication."),
        return_argument_intention="Number of newly staged physical records.")
    compact_creation_targets_fn, compact_creation_targets_args = g.function(
        251, ("int64",) * 17, "int64", "Compact bounded logical creation targets.",
        lambda block, args: compact_creation_leaves_and_plan(block, args, compact_only=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct ordered creation stream as in operation 83, allowing oversized fields.",
                              "Distinct empty reserved byte buffer.", "Distinct empty reserved byte buffer.",
                              "Nonnegative maximum logical creations.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Reserved zero.", "Reserved zero.",
                              "Reserved zero.", "Distinct 16-byte reserved scratch.", "Distinct 16-byte reserved scratch.",
                              "Reserved zero.", "Reserved zero.",
                              "Nonnegative maximum target compactions, including duplicates."),
        result_intention=("Number of inspected logical creations. Compaction alone does not insert records or "
                          "guarantee fit. Caller validates ownership, complete mapping and graph semantics and "
                          "discards the private set on failure. No split, indexed changes or publication."),
        return_argument_intention="Number of inspected logical creations.")

    def allocated_create_update_remove(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct buffers before staging.")
        for index in (7, 8, 9, 10, 11, 12, 15, 16, 18, 24):
            s.require(le(c(0), a(args, index)), state)
        for index in range(19, 24):
            s.require(eq(op("add", eq(a(args, index), c(0)), eq(a(args, index), c(1))), c(1)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), *(a(args, i) for i in (3, 4, 5, 6, 13, 14, 17)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 9)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical node creations.")
        edge_length = s.declare(g.native_call(6, 11, a(args, 4)), "Measure logical edge creations.")
        edges = s.declare(op("divide", v(edge_length), c(56)), "Count complete edge creations.")
        s.require(eq(op("multiply", v(edges), c(56)), v(edge_length)), state)
        s.require(le(v(edges), a(args, 7)), state)
        nodes = s.declare(c(0), "Count logical node creations.")
        physical = s.declare(v(edges), "Count physical creation records.")
        position = s.declare(c(0), "Track the next node creation.")
        scan = s.loop(op("less", v(position), v(length)))
        scan.require(op("less", v(nodes), op("subtract", a(args, 7), v(edges))), state)
        scan.require(le(c(16), op("subtract", v(length), v(position))), state)
        category = scan.declare(call(9, 14, a(args, 3), v(position)), "Read the node creation category.")
        entry_length = scan.declare(call(9, 14, a(args, 3), op("add", v(position), c(8))),
                                    "Read the node creation payload length.")
        scan.edge(g.assign(position, op("add", v(position), c(16))))
        scan.require(le(v(category), c(2)), state)
        scan.require(le(v(entry_length), op("subtract", v(length), v(position))), state)
        records = scan.declare(c(1), "Count the node and optional constant.")
        constant, _ = scan.branch(op("less", c(0), v(category)))
        constant.edge(g.assign(records, c(2)))
        scan.require(le(v(physical), op("subtract", c(2**63 - 1), v(records))), state)
        scan.edge(g.assign(physical, op("add", v(physical), v(records))))
        scan.edge(g.assign(position, op("add", v(position), v(entry_length))))
        scan.edge(g.assign(nodes, op("add", v(nodes), c(1))))
        created = s.declare(g.call(allocated_create_draft_fn, allocated_create_draft_args,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 4), v(nodes), v(edges),
             *(a(args, i) for i in range(8, 14)), a(args, 17), a(args, 18))),
            "Stage creations and validate the intermediate draft.")
        s.require(eq(v(created), v(physical)), state)
        creations = s.declare(op("add", v(nodes), v(edges)), "Count logical creations.")
        removal_bytes = s.declare(g.native_call(6, 11, a(args, 6)), "Measure graph removals.")
        removals = s.declare(op("divide", v(removal_bytes), c(24)), "Count complete graph removals.")
        s.require(eq(op("multiply", v(removals), c(24)), v(removal_bytes)), state)
        remaining = s.declare(op("subtract", a(args, 7), v(creations)), "Count remaining operations.")
        s.require(le(v(removals), v(remaining)), state)
        updated = s.declare(c(0), "Return the update count.")

        def choose(branch, depth, selected):
            if depth < 4:
                yes, no = branch.branch(eq(a(args, 19 + depth), c(1)))
                choose(yes, depth + 1, (*selected, True))
                choose(no, depth + 1, (*selected, False))
                return
            auto, allocate, retire, compact = selected
            if allocate:
                variants = allocated_graph_compactions if auto else allocated_graph_batches
                function, arguments = variants[compact, retire]
            elif retire:
                function, arguments = (
                    (compact_targets_retire_replace_fn, compact_targets_retire_replace_args)
                    if auto and compact else (compact_targets_retire_fn, compact_targets_retire_args)
                    if auto else (compact_retire_graph_batch_fn, compact_retire_graph_batch_args)
                    if compact else (retire_graph_batch_fn, retire_graph_batch_args))
            else:
                function, arguments = (
                    (compact_targets_replace_fn, compact_targets_replace_args)
                    if auto and compact else (compact_update_fn, compact_update_args)
                    if auto else (compact_graph_updates_fn, compact_graph_updates_args)
                    if compact else (graph_update_batch_fn, graph_update_batch_args))
            call_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 5),
                         op("subtract", v(remaining), v(removals)), *(a(args, i) for i in range(8, 14)),
                         a(args, 15), a(args, 16),
                         *((a(args, 24),) if auto else ()),
                         *((a(args, 17), a(args, 18)) if allocate or retire else ()))
            branch.edge(g.assign(updated, g.call(function, arguments, call_args)))

        choose(s, 0, ())
        removed = s.declare(c(0), "Return the removal count.")
        remove_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 6), v(removals),
                       *(a(args, i) for i in range(8, 15)))
        reclaim, keep = s.branch(eq(a(args, 23), c(1)))
        reclaim.edge(g.assign(removed, g.call(retire_deleted_graph_fn, retire_deleted_graph_args,
                                              (*remove_args, a(args, 17), a(args, 18)))))
        keep.edge(g.assign(removed, g.call(remove_graph_fn, remove_graph_args, remove_args)))
        s.require(eq(v(removed), v(removals)), state)
        return op("add", v(creations), op("add", v(updated), v(removed))), s.position

    allocated_graph_phases_fn, allocated_graph_phases_args = g.function(
        252, ("int64",) * 25, "int64", "Stage overflow-aware graph creation, updates and removals.",
        allocated_create_update_remove,
        parameter_intentions=creation_group_intentions + allocated_descriptor_intentions + (
            "Zero or one to compact update targets.", "Zero or one to allocate overflow during updates.",
            "Zero or one to retire replaced overflow chains.", "Zero or one to compact replacements.",
            "Zero or one to retire removed overflow chains.",
            "Nonnegative update-target compaction limit, including duplicates."),
        result_intention=("Total logical operations. Creations may allocate overflow; each graph phase validates "
                          "independently. Caller proves ownership and descriptor mapping and discards the private "
                          "set and outputs on failure. No splitting, indexes or publication."),
        return_argument_intention="Number of staged graph operations.")

    def compact_allocated_graph_phases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct buffers before compaction.")
        for index in (7, 8, 9, 10, 11, 12, 15, 16, 18, 28):
            s.require(le(c(0), a(args, index)), state)
        for index in range(19, 24):
            s.require(eq(op("add", eq(a(args, index), c(0)), eq(a(args, index), c(1))), c(1)), state)
        s.require(le(c(0), a(args, 27)), state)
        s.require(le(a(args, 27), c(2)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1),
                   *(a(args, i) for i in (3, 4, 5, 6, 13, 14, 17, 25, 26)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 9)), state)
        compact, none = s.branch(op("less", c(0), a(args, 27)))
        none.require(eq(g.native_call(6, 11, a(args, 25)), c(0)), state)
        none.require(eq(g.native_call(6, 11, a(args, 26)), c(0)), state)
        compact.edge(g.call(draft_scoped_function, draft_scoped_args,
                            (a(args, 0), a(args, 1), a(args, 2), a(args, 10),
                             a(args, 8), a(args, 11), a(args, 12), a(args, 13))))
        selected, automatic = compact.branch(eq(a(args, 27), c(1)))
        selected.require(eq(g.native_call(6, 11, a(args, 26)), c(0)), state)
        length = selected.declare(g.native_call(6, 11, a(args, 25)), "Measure selected targets.")
        count = selected.declare(op("divide", v(length), c(16)), "Count complete target pairs.")
        selected.require(eq(op("multiply", v(count), c(16)), v(length)), state)
        selected.require(le(v(count), a(args, 28)), state)
        index = selected.declare(c(0), "Track the next selected target.")
        loop = selected.loop(op("less", v(index), v(count)))
        offset = op("multiply", v(index), c(16))
        table = loop.declare(call(9, 14, a(args, 25), offset), "Read the target table.")
        key = loop.declare(call(9, 14, a(args, 25), op("add", offset, c(8))), "Read the target key.")
        loop.require(op("less", c(0), v(table)), state)
        loop.require(le(v(table), a(args, 2)), state)
        loop.require(op("less", c(0), v(key)), state)
        loop.edge(g.call(compact_leaf_fn, compact_leaf_args,
                         (a(args, 0), a(args, 1), v(table), v(key), a(args, 9))))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        automatic.require(eq(g.native_call(6, 11, a(args, 25)), c(0)), state)
        first = automatic.declare(g.native_call(6, 10, c(0)), "Allocate the first empty reserved buffer.")
        body, release_first = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        second = body.declare(g.native_call(6, 10, c(0)), "Allocate the second empty reserved buffer.")
        work, release_second = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        work.edge(g.call(compact_creation_targets_fn, compact_creation_targets_args,
                         (a(args, 0), a(args, 1), a(args, 2), a(args, 26), v(first), v(second),
                          a(args, 7), a(args, 8), a(args, 9), c(0), c(0), c(0), a(args, 13),
                          a(args, 14), c(0), c(0), a(args, 28))))
        release_second.edge(g.native_call(6, 17, v(second)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (work.block, release_second.block)))
        release_first.edge(g.native_call(6, 17, v(first)))
        automatic.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, release_first.block)))
        return g.call(allocated_graph_phases_fn, allocated_graph_phases_args,
                      tuple(a(args, i) for i in range(25))), s.position

    g.function(
        253, ("int64",) * 29, "int64", "Compact creation targets and stage overflow-aware graph phases.",
        compact_allocated_graph_phases,
        parameter_intentions=creation_group_intentions + allocated_descriptor_intentions + (
            "Zero or one to compact update targets.", "Zero or one to allocate overflow during updates.",
            "Zero or one to retire replaced overflow chains.", "Zero or one to compact replacements.",
            "Zero or one to retire removed overflow chains.",
            "Nonnegative update-target compaction limit, including duplicates.",
            "Distinct packed selected table/key pairs, empty unless mode is one.",
            "Distinct ordered creation stream, empty unless mode is two; caller proves it matches node and edge streams.",
            "Compaction mode: zero none, one selected targets, two creation targets.",
            "Nonnegative creation-target compaction limit, including duplicates."),
        result_intention=("Total logical operations, excluding compactions. Caller validates ownership and mapping, "
                          "keeps inputs consistent and discards private set and outputs on failure. Compaction "
                          "does not guarantee fit. No splitting, indexes or publication."),
        return_argument_intention="Number of staged graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call source library 13:9.")
    prototype, definitions = g.prototype(("int64",) * 2, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 13,
                      "external_id": 9, "source": 0, "bundle_version": None})
    imports[13, 9] = function, definitions

    def previous_rooted_key(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, tree root and inclusive bound.")
        s.edge(call(18, 9, a(args, 0)))
        s.require(op("less", c(1), a(args, 1)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 2)), state, "bounds_exception")
        result = s.declare(c(0), "Return zero when no key qualifies.")

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                root, leaf = scratch
                steps.edge(call(18, 4, a(args, 0), a(args, 1), root))
                routes = steps.declare(call(14, 2, root), "Validate and count the ordered leaf routes.")
                target = steps.declare(call(14, 3, root, a(args, 2)), "Route the inclusive bound.")
                index = steps.declare(c(0), "Locate the routed leaf.")
                found = steps.declare(c(-1), "Record the routed leaf index.")
                scan = steps.loop(op("multiply", op("less", v(index), v(routes)),
                                     eq(v(found), c(-1))))
                match, _ = scan.branch(eq(call(14, 5, root, v(index)), v(target)))
                match.edge(g.assign(found, v(index)))
                scan.edge(g.assign(index, op("add", v(index), c(1))))
                steps.require(op("less", c(-1), v(found)), state, "binary_format_exception")
                search = steps.loop(op("multiply", op("less", c(-1), v(found)), eq(v(result), c(0))))
                child = search.declare(call(14, 5, root, v(found)), "Read the preceding leaf page ID.")
                search.edge(call(18, 4, a(args, 0), v(child), leaf))
                search.edge(g.assign(result, call(13, 9, leaf, a(args, 2))))
                search.edge(g.assign(found, op("subtract", v(found), c(1))))
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped tree workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, (c(4096), c(4096)))
        return v(result), s.position

    previous_rooted_key_fn, previous_rooted_key_args = g.function(
        254, ("int64",) * 3, "int64", "Find the greatest staged tree key at or below a bound.",
        previous_rooted_key,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of a previously validated tree.",
                              "Positive inclusive physical-key bound."),
        result_intention=("Greatest qualifying physical key, or zero when absent. Caller validates tree routing "
                          "and ownership, keeps the exclusive view stable and interprets keys separately; "
                          "this neither allocates an identity nor publishes."),
        return_argument_intention="Greatest qualifying physical key, or zero when absent.")

    def plan_node_ids(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and isolate caller-owned buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 2), a(args, 5))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (3, 4):
            s.require(le(c(0), a(args, index)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure explicitly requested node IDs.")
        s.require(eq(op("remainder", v(length), c(8)), c(0)), state, "bounds_exception")
        explicit = s.declare(op("divide", v(length), c(8)), "Count explicitly requested node IDs.")
        s.require(le(v(explicit), a(args, 4)), state, "bounds_exception")
        s.require(le(a(args, 3), op("subtract", a(args, 4), v(explicit))), state, "bounds_exception")
        s.require(le(a(args, 3), c((2**63 - 1) // 8)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), op("multiply", a(args, 3), c(8))),
                  state, "bounds_exception")
        index = s.declare(c(0), "Validate unique positive explicit IDs.")
        scan = s.loop(op("less", v(index), v(explicit)))
        identifier = scan.declare(call(9, 14, a(args, 2), op("multiply", v(index), c(8))),
                                  "Read an explicitly requested node ID.")
        scan.require(op("less", c(0), v(identifier)), state, "bounds_exception")
        earlier = scan.declare(c(0), "Check earlier requested IDs.")
        duplicates = scan.loop(op("less", v(earlier), v(index)))
        duplicates.require(eq(eq(v(identifier), call(9, 14, a(args, 2), op("multiply", v(earlier), c(8)))), c(0)),
                           state, "bounds_exception")
        duplicates.edge(g.assign(earlier, op("add", v(earlier), c(1))))
        scan.edge(g.assign(index, op("add", v(index), c(1))))

        maximum = s.declare(g.call(previous_rooted_key_fn, previous_rooted_key_args,
                                   (a(args, 0), a(args, 1), c(2**63 - 1))),
                            "Find the greatest existing node key.")
        reserved, _ = s.branch(op("less", v(maximum), c(RESERVED_NODE_ID_MAX)))
        reserved.edge(g.assign(maximum, c(RESERVED_NODE_ID_MAX)))
        count = s.declare(c(0), "Count planned automatic node IDs.")
        candidate = s.declare(v(maximum), "Start above both the existing and reserved IDs.")
        plan = s.loop(op("less", v(count), a(args, 3)))
        plan.require(op("less", v(candidate), c(2**63 - 1)), state, "numeric_range_exception")
        plan.edge(g.assign(candidate, op("add", v(candidate), c(1))))
        position = plan.declare(c(0), "Skip every explicitly requested ID.")
        search = plan.loop(op("less", v(position), v(explicit)))
        conflict, distinct = search.branch(eq(v(candidate), call(9, 14, a(args, 2),
                                                                   op("multiply", v(position), c(8)))))
        conflict.require(op("less", v(candidate), c(2**63 - 1)), state, "numeric_range_exception")
        conflict.edge(g.assign(candidate, op("add", v(candidate), c(1))))
        conflict.edge(g.assign(position, c(0)))
        distinct.edge(g.assign(position, op("add", v(position), c(1))))
        plan.edge(call(9, 15, a(args, 5), op("multiply", v(count), c(8)), v(candidate)))
        plan.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    plan_node_ids_fn, plan_node_ids_args = g.function(
        255, ("int64",) * 6, "int64", "Plan automatic node IDs for a stable staged catalog.",
        plan_node_ids,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated node tree.",
                              "Distinct packed complete set of explicitly requested positive node IDs.",
                              "Nonnegative number of automatic node IDs to plan.",
                              "Nonnegative limit on explicit plus automatic node IDs.",
                              "Distinct output sized to exactly eight bytes per automatic node ID."),
        result_intention=("Number of planned IDs. Caller supplies every explicit node ID in the batch, validates "
                          "tree routing, ownership and requested IDs, holds the exclusive view stable through "
                          "staging, and discards output on failure. Planning does not reserve IDs, stage graph "
                          "records or publish."),
        return_argument_intention="Number of planned automatic node IDs.")

    def first_rooted_key(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and tree root.")
        s.edge(call(18, 9, a(args, 0)))
        s.require(op("less", c(1), a(args, 1)), state, "bounds_exception")
        result = s.declare(c(0), "Return zero when the tree is empty.")

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                root, leaf = scratch
                steps.edge(call(18, 4, a(args, 0), a(args, 1), root))
                routes = steps.declare(call(14, 2, root), "Validate and count ordered leaf routes.")
                index = steps.declare(c(0), "Find the first nonempty leaf.")
                scan = steps.loop(op("multiply", op("less", v(index), v(routes)), eq(v(result), c(0))))
                child = scan.declare(call(14, 5, root, v(index)), "Read the next leaf page ID.")
                scan.edge(call(18, 4, a(args, 0), v(child), leaf))
                scan.edge(g.assign(result, call(13, 7, leaf, c(0))))
                scan.edge(g.assign(index, op("add", v(index), c(1))))
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped tree workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, (c(4096), c(4096)))
        return v(result), s.position

    first_rooted_key_fn, first_rooted_key_args = g.function(
        256, ("int64",) * 2, "int64", "Find the first key in a staged tree.",
        first_rooted_key,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of a previously validated tree."),
        result_intention=("Least positive physical key, or zero when absent. Caller validates tree routing "
                          "and ownership and keeps the exclusive view stable. This does not allocate or publish."),
        return_argument_intention="Least positive physical key, or zero when absent.")

    def plan_edge_ids(block, args, sorted_input=False):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and isolate caller-owned buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 4), a(args, 7))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (5, 6):
            s.require(le(c(0), a(args, index)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 4)), "Measure explicitly requested edge IDs.")
        s.require(eq(op("remainder", v(length), c(16)), c(0)), state, "bounds_exception")
        explicit = s.declare(op("divide", v(length), c(16)), "Count explicitly requested edge IDs.")
        s.require(le(v(explicit), a(args, 6)), state, "bounds_exception")
        s.require(le(a(args, 5), op("subtract", a(args, 6), v(explicit))), state, "bounds_exception")
        s.require(le(a(args, 5), c((2**63 - 1) // 16)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 7)), op("multiply", a(args, 5), c(16))),
                  state, "bounds_exception")

        def signed_read(steps, position):
            offset = steps.declare(op("multiply", position, c(16)), "Locate a packed signed ID.")
            sign = steps.declare(call(9, 14, a(args, 4), v(offset)), "Read its sign.")
            steps.require(le(v(sign), c(1)), state, "binary_format_exception")
            value = steps.declare(call(9, 14, a(args, 4), op("add", v(offset), c(8))),
                                  "Read its complemented magnitude.")
            negative, _ = steps.branch(eq(v(sign), c(1)))
            negative.edge(g.assign(value, op("subtract", op("subtract", c(0), v(value)), c(1))))
            return value

        index = s.declare(c(0), "Validate unique explicit IDs.")
        if sorted_input:
            previous = s.declare(c(0), "Remember the previous explicit signed ID.")
        scan = s.loop(op("less", v(index), v(explicit)))
        identifier = signed_read(scan, v(index))
        if sorted_input:
            later, _ = scan.branch(op("less", c(0), v(index)))
            later.require(op("less", v(previous), v(identifier)), state, "bounds_exception")
            scan.edge(g.assign(previous, v(identifier)))
        else:
            earlier = scan.declare(c(0), "Check earlier requested IDs.")
            duplicates = scan.loop(op("less", v(earlier), v(index)))
            prior = signed_read(duplicates, v(earlier))
            duplicates.require(eq(eq(v(identifier), v(prior)), c(0)), state, "bounds_exception")
            duplicates.edge(g.assign(earlier, op("add", v(earlier), c(1))))
        scan.edge(g.assign(index, op("add", v(index), c(1))))

        maximum = s.declare(g.call(previous_rooted_key_fn, previous_rooted_key_args,
                                   (a(args, 0), a(args, 1), c(2**63 - 1))),
                            "Find the largest positive edge ID.")
        no_positive, _ = s.branch(eq(v(maximum), c(0)))
        special = no_positive.declare(g.call(previous_rooted_key_fn, previous_rooted_key_args,
                                             (a(args, 0), a(args, 3), c(2))),
                                      "Find the greatest special edge key.")
        no_zero, _ = no_positive.branch(eq(eq(v(special), c(2)), c(0)))
        negative = no_zero.declare(g.call(first_rooted_key_fn, first_rooted_key_args, (a(args, 0), a(args, 2))),
                                   "Find the smallest negative magnitude.")
        has_negative, no_negative = no_zero.branch(op("less", c(0), v(negative)))
        has_negative.edge(g.assign(maximum, op("subtract", c(0), v(negative))))
        only_minimum, _ = no_negative.branch(eq(v(special), c(1)))
        only_minimum.edge(g.assign(maximum, c(-(2**63))))
        count = s.declare(c(0), "Count planned automatic edge IDs.")
        candidate = s.declare(v(maximum), "Start above the greatest existing signed ID, or zero if empty.")
        if sorted_input:
            position = s.declare(c(0), "Advance through sorted explicit IDs at most once.")
        plan = s.loop(op("less", v(count), a(args, 5)))
        plan.require(op("less", v(candidate), c(2**63 - 1)), state, "numeric_range_exception")
        plan.edge(g.assign(candidate, op("add", v(candidate), c(1))))
        if sorted_input:
            done = plan.declare(c(0), "Find the next candidate outside the explicit set.")
            search = plan.loop(eq(v(done), c(0)))
            exhausted, available = search.branch(eq(v(position), v(explicit)))
            exhausted.edge(g.assign(done, c(1)))
            requested = signed_read(available, v(position))
            earlier, not_earlier = available.branch(op("less", v(requested), v(candidate)))
            earlier.edge(g.assign(position, op("add", v(position), c(1))))
            conflict, later = not_earlier.branch(eq(v(candidate), v(requested)))
            conflict.require(op("less", v(candidate), c(2**63 - 1)), state, "numeric_range_exception")
            conflict.edge(g.assign(candidate, op("add", v(candidate), c(1))))
            conflict.edge(g.assign(position, op("add", v(position), c(1))))
            later.edge(g.assign(done, c(1)))
        else:
            position = plan.declare(c(0), "Skip every explicitly requested ID.")
            search = plan.loop(op("less", v(position), v(explicit)))
            requested = signed_read(search, v(position))
            conflict, distinct = search.branch(eq(v(candidate), v(requested)))
            conflict.require(op("less", v(candidate), c(2**63 - 1)), state, "numeric_range_exception")
            conflict.edge(g.assign(candidate, op("add", v(candidate), c(1))))
            conflict.edge(g.assign(position, c(0)))
            distinct.edge(g.assign(position, op("add", v(position), c(1))))
        offset = plan.declare(op("multiply", v(count), c(16)), "Locate the output ID.")
        sign = plan.declare(c(0), "Encode its sign.")
        magnitude = plan.declare(v(candidate), "Encode its complemented magnitude.")
        negative, _ = plan.branch(op("less", v(candidate), c(0)))
        negative.edge(g.assign(sign, c(1)))
        negative.edge(g.assign(magnitude, op("subtract", c(0), op("add", v(candidate), c(1)))))
        plan.edge(call(9, 15, a(args, 7), v(offset), v(sign)))
        plan.edge(call(9, 15, a(args, 7), op("add", v(offset), c(8)), v(magnitude)))
        plan.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    plan_edge_ids_fn, plan_edge_ids_args = g.function(
        257, ("int64",) * 8, "int64", "Plan automatic signed edge IDs for a stable staged catalog.",
        plan_edge_ids,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated positive edge tree.",
                              "Root page ID of the previously validated negative edge tree.",
                              "Root page ID of the previously validated special edge tree.",
                              "Distinct packed complete set of explicit IDs, each sign and complemented magnitude.",
                              "Nonnegative number of automatic edge IDs to plan.",
                              "Nonnegative limit on explicit plus automatic edge IDs.",
                              "Distinct output sized to exactly sixteen bytes per automatic edge ID, "
                              "using the same signed encoding."),
        result_intention=("Number of planned IDs. Caller supplies every explicit edge ID, validates trees, "
                          "ownership and requested IDs, holds the exclusive view stable through staging and "
                          "discards output on failure. Exhaustion fails rather than using SQLite random IDs. "
                          "Planning does not reserve IDs, stage graph records or publish."),
        return_argument_intention="Number of planned automatic edge IDs.")

    def plan_graph_ids(block, args, node_function=plan_node_ids_fn, node_arguments=plan_node_ids_args,
                       edge_function=plan_edge_ids_fn, edge_arguments=plan_edge_ids_args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and isolate all caller-owned buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 5), a(args, 6), a(args, 10), a(args, 11))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (7, 8, 9):
            s.require(le(c(0), a(args, index)), state, "bounds_exception")
        node_bytes = s.declare(g.native_call(6, 11, a(args, 5)), "Measure explicitly requested node IDs.")
        edge_bytes = s.declare(g.native_call(6, 11, a(args, 6)), "Measure explicitly requested edge IDs.")
        s.require(eq(op("remainder", v(node_bytes), c(8)), c(0)), state, "bounds_exception")
        s.require(eq(op("remainder", v(edge_bytes), c(16)), c(0)), state, "bounds_exception")
        explicit_nodes = s.declare(op("divide", v(node_bytes), c(8)), "Count explicitly requested node IDs.")
        explicit_edges = s.declare(op("divide", v(edge_bytes), c(16)), "Count explicitly requested edge IDs.")
        remaining = s.declare(a(args, 9), "Bound the combined node and edge requests.")
        for count in (v(explicit_nodes), v(explicit_edges), a(args, 7), a(args, 8)):
            s.require(le(count, v(remaining)), state, "bounds_exception")
            s.edge(g.assign(remaining, op("subtract", v(remaining), count)))
        nodes = s.declare(g.call(node_function, node_arguments,
                                 (a(args, 0), a(args, 1), a(args, 5), a(args, 7), a(args, 9), a(args, 10))),
                          "Plan automatic node IDs.")
        edges = s.declare(g.call(edge_function, edge_arguments,
                                 (a(args, 0), a(args, 2), a(args, 3), a(args, 4), a(args, 6), a(args, 8),
                                  a(args, 9), a(args, 11))),
                          "Plan automatic edge IDs.")
        s.require(eq(v(nodes), a(args, 7)), state, "binary_format_exception")
        s.require(eq(v(edges), a(args, 8)), state, "binary_format_exception")
        return op("add", v(nodes), v(edges)), s.position

    g.function(
        258, ("int64",) * 12, "int64", "Plan automatic graph IDs for a stable staged catalog.",
        plan_graph_ids,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated node tree.",
                              "Root page ID of the previously validated positive edge tree.",
                              "Root page ID of the previously validated negative edge tree.",
                              "Root page ID of the previously validated special edge tree.",
                              "Distinct packed complete set of explicitly requested positive node IDs.",
                              "Distinct packed complete set of explicit signed edge IDs as sign and magnitude pairs.",
                              "Nonnegative number of automatic node IDs to plan.",
                              "Nonnegative number of automatic edge IDs to plan.",
                              "Nonnegative combined limit on explicit and automatic node and edge IDs.",
                              "Distinct output sized to exactly eight bytes per automatic node ID.",
                              "Distinct output sized to exactly sixteen bytes per automatic edge ID."),
        result_intention=("Total planned node and edge IDs. Caller supplies complete explicit ID sets, validates "
                          "trees, ownership and requested IDs, holds the exclusive view stable through staging and "
                          "discards both outputs on failure. Edge exhaustion fails rather than using SQLite random "
                          "IDs. Planning does not reserve IDs, stage graph records or publish."),
        return_argument_intention="Total number of planned automatic node and edge IDs.")

    def plan_sorted_node_ids(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and isolate caller-owned buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 2), a(args, 5))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (3, 4):
            s.require(le(c(0), a(args, index)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure explicitly requested node IDs.")
        s.require(eq(op("remainder", v(length), c(8)), c(0)), state, "bounds_exception")
        explicit = s.declare(op("divide", v(length), c(8)), "Count explicitly requested node IDs.")
        s.require(le(v(explicit), a(args, 4)), state, "bounds_exception")
        s.require(le(a(args, 3), op("subtract", a(args, 4), v(explicit))), state, "bounds_exception")
        s.require(le(a(args, 3), c((2**63 - 1) // 8)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), op("multiply", a(args, 3), c(8))),
                  state, "bounds_exception")
        index = s.declare(c(0), "Validate strictly increasing positive explicit IDs.")
        previous = s.declare(c(0), "Remember the previous explicit ID.")
        validate = s.loop(op("less", v(index), v(explicit)))
        identifier = validate.declare(call(9, 14, a(args, 2), op("multiply", v(index), c(8))),
                                      "Read an explicitly requested node ID.")
        validate.require(op("less", v(previous), v(identifier)), state, "bounds_exception")
        validate.edge(g.assign(previous, v(identifier)))
        validate.edge(g.assign(index, op("add", v(index), c(1))))
        maximum = s.declare(g.call(previous_rooted_key_fn, previous_rooted_key_args,
                                   (a(args, 0), a(args, 1), c(2**63 - 1))),
                            "Find the greatest existing node key.")
        reserved, _ = s.branch(op("less", v(maximum), c(RESERVED_NODE_ID_MAX)))
        reserved.edge(g.assign(maximum, c(RESERVED_NODE_ID_MAX)))
        count = s.declare(c(0), "Count planned automatic node IDs.")
        candidate = s.declare(v(maximum), "Start above both the existing and reserved IDs.")
        position = s.declare(c(0), "Advance through sorted explicit IDs at most once.")
        plan = s.loop(op("less", v(count), a(args, 3)))
        plan.require(op("less", v(candidate), c(2**63 - 1)), state, "numeric_range_exception")
        plan.edge(g.assign(candidate, op("add", v(candidate), c(1))))
        done = plan.declare(c(0), "Find the next candidate outside the explicit set.")
        search = plan.loop(eq(v(done), c(0)))
        exhausted, available = search.branch(eq(v(position), v(explicit)))
        exhausted.edge(g.assign(done, c(1)))
        current = available.declare(call(9, 14, a(args, 2), op("multiply", v(position), c(8))),
                                    "Read the next unexamined explicit ID.")
        earlier, not_earlier = available.branch(op("less", v(current), v(candidate)))
        earlier.edge(g.assign(position, op("add", v(position), c(1))))
        conflict, later = not_earlier.branch(eq(v(current), v(candidate)))
        conflict.require(op("less", v(candidate), c(2**63 - 1)), state, "numeric_range_exception")
        conflict.edge(g.assign(candidate, op("add", v(candidate), c(1))))
        conflict.edge(g.assign(position, op("add", v(position), c(1))))
        later.edge(g.assign(done, c(1)))
        plan.edge(call(9, 15, a(args, 5), op("multiply", v(count), c(8)), v(candidate)))
        plan.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    sorted_node_ids_fn, sorted_node_ids_args = g.function(
        259, ("int64",) * 6, "int64", "Plan node IDs against sorted explicit IDs.",
        plan_sorted_node_ids,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated node tree.",
                              "Distinct complete set of explicit positive node IDs in strictly increasing order.",
                              "Nonnegative number of automatic node IDs to plan.",
                              "Nonnegative limit on explicit plus automatic node IDs.",
                              "Distinct output sized to exactly eight bytes per automatic node ID."),
        result_intention=("Number of planned IDs. Caller supplies every explicit node ID, validates the tree, "
                          "ownership and requested IDs, holds the exclusive view stable through staging and "
                          "discards output on failure. Planning does not reserve, stage or publish."),
        return_argument_intention="Number of planned automatic node IDs.")

    g.function(
        260, ("int64",) * 12, "int64", "Plan graph IDs against sorted explicit node IDs.",
        lambda block, args: plan_graph_ids(block, args, sorted_node_ids_fn, sorted_node_ids_args),
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated node tree.",
                              "Root page ID of the previously validated positive edge tree.",
                              "Root page ID of the previously validated negative edge tree.",
                              "Root page ID of the previously validated special edge tree.",
                              "Distinct complete set of explicit positive node IDs in strictly increasing order.",
                              "Distinct packed complete set of explicit signed edge IDs as sign and magnitude pairs.",
                              "Nonnegative number of automatic node IDs to plan.",
                              "Nonnegative number of automatic edge IDs to plan.",
                              "Nonnegative combined limit on explicit and automatic node and edge IDs.",
                              "Distinct output sized to exactly eight bytes per automatic node ID.",
                              "Distinct output sized to exactly sixteen bytes per automatic edge ID."),
        result_intention=("Total planned node and edge IDs. Caller supplies complete explicit ID sets, validates "
                          "trees, ownership and requested IDs, holds the exclusive view stable through staging and "
                          "discards both outputs on failure. Edge exhaustion fails rather than using SQLite random "
                          "IDs. Planning does not reserve IDs, stage graph records or publish."),
        return_argument_intention="Total number of planned automatic node and edge IDs.")

    sorted_edge_ids_fn, sorted_edge_ids_args = g.function(
        261, ("int64",) * 8, "int64", "Plan edge IDs against sorted explicit signed IDs.",
        lambda block, args: plan_edge_ids(block, args, sorted_input=True),
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated positive edge tree.",
                              "Root page ID of the previously validated negative edge tree.",
                              "Root page ID of the previously validated special edge tree.",
                              "Distinct complete signed edge IDs in strictly increasing numerical order, "
                              "each encoded as sign and complemented magnitude.",
                              "Nonnegative number of automatic edge IDs to plan.",
                              "Nonnegative limit on explicit plus automatic edge IDs.",
                              "Distinct output sized to exactly sixteen bytes per automatic edge ID."),
        result_intention=("Number of planned IDs. Caller supplies every explicit edge ID, validates trees, "
                          "ownership and requested IDs, holds the exclusive view stable through staging and "
                          "discards output on failure. Exhaustion fails rather than using SQLite random IDs. "
                          "Planning does not reserve, stage or publish."),
        return_argument_intention="Number of planned automatic edge IDs.")
    sorted_graph_ids_fn, sorted_graph_ids_args = g.function(
        262, ("int64",) * 12, "int64", "Plan graph IDs against sorted explicit node and edge IDs.",
        lambda block, args: plan_graph_ids(block, args, sorted_node_ids_fn, sorted_node_ids_args,
                                          sorted_edge_ids_fn, sorted_edge_ids_args),
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated node tree.",
                              "Root page ID of the previously validated positive edge tree.",
                              "Root page ID of the previously validated negative edge tree.",
                              "Root page ID of the previously validated special edge tree.",
                              "Distinct complete set of explicit positive node IDs in strictly increasing order.",
                              "Distinct complete set of explicit signed edge IDs in strictly increasing numerical "
                              "order, each encoded as sign and complemented magnitude.",
                              "Nonnegative number of automatic node IDs to plan.",
                              "Nonnegative number of automatic edge IDs to plan.",
                              "Nonnegative combined limit on explicit and automatic node and edge IDs.",
                              "Distinct output sized to exactly eight bytes per automatic node ID.",
                              "Distinct output sized to exactly sixteen bytes per automatic edge ID."),
        result_intention=("Total planned node and edge IDs. Caller supplies complete explicit ID sets, validates "
                          "trees, ownership and requested IDs, holds the exclusive view stable through staging and "
                          "discards both outputs on failure. Edge exhaustion fails rather than using SQLite random "
                          "IDs. Planning does not reserve IDs, stage graph records or publish."),
        return_argument_intention="Total number of planned automatic node and edge IDs.")

    def plan_unsorted_graph_ids(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller buffers before allocating workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 5), a(args, 6), a(args, 10), a(args, 11))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (7, 8, 9):
            s.require(le(c(0), a(args, index)), state, "bounds_exception")
        node_bytes = s.declare(g.native_call(6, 11, a(args, 5)), "Measure explicit node requests.")
        edge_bytes = s.declare(g.native_call(6, 11, a(args, 6)), "Measure explicit edge requests.")
        s.require(eq(op("remainder", v(node_bytes), c(8)), c(0)), state, "bounds_exception")
        s.require(eq(op("remainder", v(edge_bytes), c(16)), c(0)), state, "bounds_exception")
        node_count = s.declare(op("divide", v(node_bytes), c(8)), "Count explicit nodes.")
        edge_count = s.declare(op("divide", v(edge_bytes), c(16)), "Count explicit edges.")
        remaining = s.declare(a(args, 9), "Enforce the shared operation limit.")
        for count in (v(node_count), v(edge_count), a(args, 7), a(args, 8)):
            s.require(le(count, v(remaining)), state, "bounds_exception")
            s.edge(g.assign(remaining, op("subtract", v(remaining), count)))
        s.require(le(a(args, 7), c((2**63 - 1) // 8)), state, "bounds_exception")
        s.require(le(a(args, 8), c((2**63 - 1) // 16)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 10)), op("multiply", a(args, 7), c(8))),
                  state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 11)), op("multiply", a(args, 8), c(16))),
                  state, "bounds_exception")
        result = s.declare(c(0), "Count the planned graph IDs.")

        def scoped(steps, allocate, release, intention, callback):
            handle = steps.declare(allocate, intention)
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            callback(body, v(handle))
            cleanup.edge(release(v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def nodes_scope(steps, nodes):
            def edges_scope(steps, edges):
                position = steps.declare(c(0), "Load explicit positive node IDs.")
                load_nodes = steps.loop(op("less", v(position), v(node_count)))
                node = load_nodes.declare(call(9, 14, a(args, 5), op("multiply", v(position), c(8))),
                                          "Read a requested node ID.")
                load_nodes.require(op("less", c(0), v(node)), state, "bounds_exception")
                load_nodes.edge(call(7, 4, nodes, v(position), v(node)))
                load_nodes.edge(g.assign(position, op("add", v(position), c(1))))
                steps.edge(g.assign(position, c(0)))
                load_edges = steps.loop(op("less", v(position), v(edge_count)))
                offset = load_edges.declare(op("multiply", v(position), c(16)), "Locate a signed edge ID.")
                sign = load_edges.declare(call(9, 14, a(args, 6), v(offset)), "Read the edge sign.")
                load_edges.require(le(v(sign), c(1)), state, "binary_format_exception")
                value = load_edges.declare(call(9, 14, a(args, 6), op("add", v(offset), c(8))),
                                           "Read the complemented edge magnitude.")
                negative, _ = load_edges.branch(eq(v(sign), c(1)))
                negative.edge(g.assign(value, op("subtract", op("subtract", c(0), v(value)), c(1))))
                load_edges.edge(call(7, 4, edges, v(position), v(value)))
                load_edges.edge(g.assign(position, op("add", v(position), c(1))))
                steps.edge(call(7, 26, nodes))
                steps.edge(call(7, 26, edges))

                def node_buffer_scope(inner, sorted_nodes):
                    def edge_buffer_scope(inner, sorted_edges):
                        index = inner.declare(c(0), "Encode sorted explicit nodes.")
                        encode_nodes = inner.loop(op("less", v(index), v(node_count)))
                        encode_nodes.edge(call(9, 15, sorted_nodes, op("multiply", v(index), c(8)),
                                               call(7, 3, nodes, v(index))))
                        encode_nodes.edge(g.assign(index, op("add", v(index), c(1))))
                        inner.edge(g.assign(index, c(0)))
                        encode_edges = inner.loop(op("less", v(index), v(edge_count)))
                        value = encode_edges.declare(call(7, 3, edges, v(index)), "Read a sorted signed edge ID.")
                        sign = encode_edges.declare(c(0), "Encode the edge sign.")
                        magnitude = encode_edges.declare(v(value), "Encode its complemented magnitude.")
                        negative, _ = encode_edges.branch(op("less", v(value), c(0)))
                        negative.edge(g.assign(sign, c(1)))
                        negative.edge(g.assign(magnitude, op("subtract", c(0), op("add", v(value), c(1)))))
                        offset = encode_edges.declare(op("multiply", v(index), c(16)), "Locate the output pair.")
                        encode_edges.edge(call(9, 15, sorted_edges, v(offset), v(sign)))
                        encode_edges.edge(call(9, 15, sorted_edges, op("add", v(offset), c(8)), v(magnitude)))
                        encode_edges.edge(g.assign(index, op("add", v(index), c(1))))
                        inner.edge(g.assign(result, g.call(
                            sorted_graph_ids_fn, sorted_graph_ids_args,
                            (*(a(args, index) for index in range(5)), sorted_nodes, sorted_edges,
                             *(a(args, index) for index in range(7, 12))))))
                    scoped(inner, g.native_call(6, 10, v(edge_bytes)),
                           lambda handle: g.native_call(6, 17, handle),
                           "Allocate sorted signed edge fields.", edge_buffer_scope)
                scoped(steps, g.native_call(6, 10, v(node_bytes)),
                       lambda handle: g.native_call(6, 17, handle),
                       "Allocate sorted node fields.", node_buffer_scope)
            scoped(steps, call(7, 1, v(edge_count)), lambda handle: call(7, 10, handle),
                   "Allocate the signed edge sorting vector.", edges_scope)
        scoped(s, call(7, 1, v(node_count)), lambda handle: call(7, 10, handle),
               "Allocate the node sorting vector.", nodes_scope)
        return v(result), s.position

    unsorted_graph_fn, unsorted_graph_args = g.function(
        263, ("int64",) * 12, "int64", "Sort explicit graph IDs and plan automatic identities.",
        plan_unsorted_graph_ids,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated node tree.",
                              "Root page ID of the previously validated positive edge tree.",
                              "Root page ID of the previously validated negative edge tree.",
                              "Root page ID of the previously validated special edge tree.",
                              "Distinct complete set of explicit positive node IDs in any order.",
                              "Distinct complete set of explicit signed edge IDs in any order, "
                              "each encoded as sign and complemented magnitude.",
                              "Nonnegative number of automatic node IDs to plan.",
                              "Nonnegative number of automatic edge IDs to plan.",
                              "Nonnegative combined limit on explicit and automatic node and edge IDs.",
                              "Distinct output sized to exactly eight bytes per automatic node ID.",
                              "Distinct output sized to exactly sixteen bytes per automatic edge ID."),
        result_intention=("Total planned node and edge IDs. Caller supplies complete explicit ID sets, validates "
                          "trees, ownership and requested IDs, holds the exclusive view stable through staging and "
                          "discards both outputs on failure. Edge exhaustion fails rather than using SQLite random "
                          "IDs. Planning does not reserve IDs, stage graph records or publish."),
        return_argument_intention="Total number of planned automatic node and edge IDs.")

    def plan_unsorted_identity(block, args, edge):
        request_index, count_index, limit_index, output_index = (4, 5, 6, 7) if edge else (2, 3, 4, 5)
        stride = 16 if edge else 8
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, request_index), a(args, output_index))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (count_index, limit_index):
            s.require(le(c(0), a(args, index)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, request_index)), "Measure explicit identity requests.")
        s.require(eq(op("remainder", v(length), c(stride)), c(0)), state, "bounds_exception")
        count = s.declare(op("divide", v(length), c(stride)), "Count explicit identity requests.")
        s.require(le(v(count), a(args, limit_index)), state, "bounds_exception")
        s.require(le(a(args, count_index), op("subtract", a(args, limit_index), v(count))),
                  state, "bounds_exception")
        s.require(le(a(args, count_index), c((2**63 - 1) // stride)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, output_index)),
                     op("multiply", a(args, count_index), c(stride))), state, "bounds_exception")
        result = s.declare(c(0), "Count planned identities.")
        vector = s.declare(call(7, 1, v(count)), "Allocate the identity sorting vector.")
        body, release_vector = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        index = body.declare(c(0), "Load explicit identity requests.")
        load = body.loop(op("less", v(index), v(count)))
        offset = load.declare(op("multiply", v(index), c(stride)), "Locate the packed identity.")
        if edge:
            sign = load.declare(call(9, 14, a(args, request_index), v(offset)), "Read the signed edge sign.")
            load.require(le(v(sign), c(1)), state, "binary_format_exception")
            value = load.declare(call(9, 14, a(args, request_index), op("add", v(offset), c(8))),
                                 "Read the complemented edge magnitude.")
            negative, _ = load.branch(eq(v(sign), c(1)))
            negative.edge(g.assign(value, op("subtract", op("subtract", c(0), v(value)), c(1))))
        else:
            value = load.declare(call(9, 14, a(args, request_index), v(offset)), "Read the positive node ID.")
            load.require(op("less", c(0), v(value)), state, "bounds_exception")
        load.edge(call(7, 4, v(vector), v(index), v(value)))
        load.edge(g.assign(index, op("add", v(index), c(1))))
        body.edge(call(7, 26, v(vector)))
        packed = body.declare(g.native_call(6, 10, v(length)), "Allocate the sorted identity stream.")
        encode, release_packed = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        position = encode.declare(c(0), "Encode identities in sorted order.")
        write = encode.loop(op("less", v(position), v(count)))
        offset = write.declare(op("multiply", v(position), c(stride)), "Locate the sorted identity.")
        value = write.declare(call(7, 3, v(vector), v(position)), "Read a sorted identity.")
        if edge:
            sign = write.declare(c(0), "Encode the edge sign.")
            magnitude = write.declare(v(value), "Encode the complemented edge magnitude.")
            negative, _ = write.branch(op("less", v(value), c(0)))
            negative.edge(g.assign(sign, c(1)))
            negative.edge(g.assign(magnitude, op("subtract", c(0), op("add", v(value), c(1)))))
            write.edge(call(9, 15, v(packed), v(offset), v(sign)))
            write.edge(call(9, 15, v(packed), op("add", v(offset), c(8)), v(magnitude)))
        else:
            write.edge(call(9, 15, v(packed), v(offset), v(value)))
        write.edge(g.assign(position, op("add", v(position), c(1))))
        function, definitions = ((sorted_edge_ids_fn, sorted_edge_ids_args) if edge
                                 else (sorted_node_ids_fn, sorted_node_ids_args))
        encode.edge(g.assign(result, g.call(
            function, definitions,
            tuple(v(packed) if index == request_index else a(args, index) for index in range(len(args))))))
        release_packed.edge(g.native_call(6, 17, v(packed)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (encode.block, release_packed.block)))
        release_vector.edge(call(7, 10, v(vector)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_vector.block)))
        return v(result), s.position

    g.function(
        264, ("int64",) * 6, "int64", "Sort explicit node IDs and plan automatic node identities.",
        lambda block, args: plan_unsorted_identity(block, args, False),
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated node tree.",
                              "Distinct complete set of explicit positive node IDs in any order.",
                              "Nonnegative number of automatic node IDs to plan.",
                              "Nonnegative limit on explicit plus automatic node IDs.",
                              "Distinct output sized to exactly eight bytes per automatic node ID."),
        result_intention=("Number of planned IDs. Caller supplies every explicit node ID, validates the tree, "
                          "ownership and requested IDs, holds the exclusive view stable through staging and "
                          "discards output on failure. Planning does not reserve, stage or publish."),
        return_argument_intention="Number of planned automatic node IDs.")
    g.function(
        265, ("int64",) * 8, "int64", "Sort explicit edge IDs and plan automatic edge identities.",
        lambda block, args: plan_unsorted_identity(block, args, True),
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root page ID of the previously validated positive edge tree.",
                              "Root page ID of the previously validated negative edge tree.",
                              "Root page ID of the previously validated special edge tree.",
                              "Distinct complete set of explicit signed edge IDs in any order, "
                              "each encoded as sign and complemented magnitude.",
                              "Nonnegative number of automatic edge IDs to plan.",
                              "Nonnegative limit on explicit plus automatic edge IDs.",
                              "Distinct output sized to exactly sixteen bytes per automatic edge ID."),
        result_intention=("Number of planned IDs. Caller supplies every explicit edge ID, validates trees, "
                          "ownership and requested IDs, holds the exclusive view stable through staging and "
                          "discards output on failure. Exhaustion fails rather than using SQLite random IDs. "
                          "Planning does not reserve, stage or publish."),
        return_argument_intention="Number of planned automatic edge IDs.")

    def remove_then_create_draft(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the shared operation budget and isolate caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 14, 15)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (6, 7, 8):
            s.require(le(c(0), a(args, index)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical removal entries.")
        s.require(eq(op("remainder", v(length), c(24)), c(0)), state, "bounds_exception")
        removals = s.declare(op("divide", v(length), c(24)), "Count logical removals.")
        s.require(le(v(removals), a(args, 6)), state, "bounds_exception")
        remaining = s.declare(op("subtract", a(args, 6), v(removals)), "Bound creation operations.")
        s.require(le(a(args, 7), v(remaining)), state, "bounds_exception")
        s.require(le(a(args, 8), op("subtract", v(remaining), a(args, 7))), state, "bounds_exception")
        removed = s.declare(g.call(
            remove_graph_fn, remove_graph_args,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 6),
             *(a(args, index) for index in range(9, 16)))),
            "Remove explicit graph records and validate the intermediate draft.")
        s.require(eq(v(removed), v(removals)), state)
        inserted = s.declare(g.call(
            create_draft_fn, create_draft_args,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 4), a(args, 5), a(args, 7), a(args, 8),
             *(a(args, index) for index in range(9, 15)))),
            "Create explicit graph records and validate the final draft.")
        return v(inserted), s.position

    g.function(
        266, ("int64",) * 16, "int64", "Remove then create graph records on a private draft.",
        remove_then_create_draft,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed 24-byte logical removal entries.",
                              "Distinct framed logical node-creation stream.",
                              "Distinct packed 56-byte logical edge-creation stream.",
                              "Nonnegative shared logical-operation limit.",
                              "Nonnegative maximum created nodes.", "Nonnegative maximum created edges.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum total catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts."),
        result_intention=("Number of inserted physical records. Each removal and creation phase must leave a "
                          "valid draft. Caller validates complete ownership and table mapping before and after, "
                          "holds the exclusive view stable and discards the private set and both outputs on "
                          "failure. No indexes, overflow allocation or reclamation, splits or publication."),
        return_argument_intention="Number of inserted physical records.")

    def remove_then_plan_identities(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and isolate caller buffers.")
        for index in (6, 7, 8, 9, 10, 11, 12, 13, 19, 20):
            s.require(le(c(0), a(args, index)), state, "bounds_exception")
        s.require(le(a(args, 20), c(1)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 14, 15, 16, 17, 18)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        counts = []
        for index, stride, intention in (
                (3, 24, "Measure logical removals."), (4, 8, "Measure explicit node IDs."),
                (5, 16, "Measure explicit signed edge IDs.")):
            length = s.declare(g.native_call(6, 11, a(args, index)), intention)
            s.require(eq(op("remainder", v(length), c(stride)), c(0)), state, "bounds_exception")
            counts.append(s.declare(op("divide", v(length), c(stride)), "Count bounded input entries."))
        remaining = s.declare(a(args, 6), "Track the shared operation budget.")
        for count in (*[v(value) for value in counts], a(args, 7), a(args, 8)):
            s.require(le(count, v(remaining)), state, "bounds_exception")
            s.edge(g.assign(remaining, op("subtract", v(remaining), count)))
        removal_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 3), v(counts[0]),
                        *(a(args, index) for index in range(9, 16)))
        removed = s.declare(c(0), "Count staged logical removals.")
        reclaim, keep = s.branch(eq(a(args, 20), c(1)))
        reclaim.edge(g.assign(removed, g.call(retire_deleted_graph_fn, retire_deleted_graph_args,
                                               (*removal_args, a(args, 18), a(args, 19)))))
        keep.edge(g.assign(removed, g.call(remove_graph_fn, remove_graph_args, removal_args)))
        s.require(eq(v(removed), v(counts[0])), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated graph tree.")
                 for table in (2, 3, 8, 9)]
        planned = s.declare(g.call(unsorted_graph_fn, unsorted_graph_args,
                                   (a(args, 0), *(v(root) for root in roots), a(args, 4), a(args, 5),
                                    a(args, 7), a(args, 8), op("subtract", a(args, 6), v(counts[0])),
                                    a(args, 16), a(args, 17))),
                            "Plan identities against the validated post-removal draft.")
        return v(planned), s.position

    g.function(
        267, ("int64",) * 21, "int64", "Remove graph records then plan automatic identities.",
        remove_then_plan_identities,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed 24-byte logical removal entries.",
                              "Distinct complete set of explicit positive node IDs.",
                              "Distinct complete set of encoded explicit signed edge IDs.",
                              "Nonnegative shared removal and identity-request limit.",
                              "Nonnegative number of automatic node IDs.",
                              "Nonnegative number of automatic edge IDs.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 16-byte post-removal record totals output.",
                              "Distinct 16-byte removed node and edge counts output.",
                              "Distinct output sized to eight bytes per automatic node ID.",
                              "Distinct output sized to sixteen bytes per automatic edge ID.",
                              "Distinct complete validated bitmap descriptor sequence; required for reclamation.",
                              "Nonnegative maximum overflow pages reclaimed per removed record.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Total planned identities. The removal phase must leave a valid draft. Caller supplies "
                          "complete explicit IDs and reservations, validates ownership and mapping, holds the "
                          "exclusive view stable and discards the private set and all outputs on failure. "
                          "Planning does not reserve IDs; no creation, indexes or publication."),
        return_argument_intention="The number of planned automatic node and edge IDs.")
    document = g.document()
    document["metadata"][0]["library_id"] = 68
    return document


if __name__ == "__main__":
    print_document(build(), compact_rows=True)
