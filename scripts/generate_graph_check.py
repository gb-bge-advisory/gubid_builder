"""Generate the graph check of a GUBID database directory (library 83).

The check reads the record trees of library 82 directly, without SQLite. It
verifies that the entry function, constants, public functions, imports and edge
ends name existing nodes, and that containment edges form no cycle.

The work buffer holds int64 words for n nodes and m edges: the node IDs in key
order, then per node its incoming containment count, first outgoing edge and
queue slot, then per edge the next edge of the same source and its target node.

The result buffer holds three int64 words for the first problem found: the
problem code (0 for none), the record table and the record key.
"""

from scripts.builder import Builder
from scripts.generate_deep_tree import LIBRARY_ID as TREE
from scripts.generate_page_io import print_document
from scripts.generate_record_store import CONTEXT, FIRST_ROOT

LIBRARY_ID = 83
METADATA, NODES = 1, 2
EDGE_TABLES = (3, 8, 9)
KEYED_TABLES = (4, 5, 6, 7, 10)
NO_METADATA, MISSING_ENTRY, MISSING_NODE, MISSING_SOURCE, MISSING_TARGET, CYCLE = range(1, 7)
# Byte offsets in a stored tree value: one tag byte, then the record.
ENTRY_PRESENT, ENTRY_NEGATIVE, ENTRY_ID = 9, 12, 17
EDGE_SOURCE, EDGE_TARGET, EDGE_KIND = 25, 33, 41
CONTAINMENT = 1

CTX = "Context buffer of the record session."
WORK = "Work buffer of the check."
RESULT = "Buffer receiving the first problem."


def root(table):
    return FIRST_ROOT + table - 1


def build():
    g = Builder(standard_imports=False)
    buffer, done = "Buffer handle.", "Always 0."
    g.import_buffer(11, (buffer,), "Return a buffer's size in bytes.", "Size in bytes.")
    g.import_buffer(12, (buffer, "Byte offset."), "Return the byte at an offset.", "Byte value.")
    g.import_buffer(14, (buffer, "Byte offset.", "Number of bytes.", "Byte value to fill with."),
                    "Fill a byte range with one value.", done)
    write_set, page, scratch = "Write set holding the staged pages.", "Page buffer.", "16-byte scratch buffer."
    for library, operation, parameters, intention, result in (
        (9, 14, (buffer, "Byte offset."), "Read a little-endian int64 at an offset.", "The value read."),
        (9, 15, (buffer, "Byte offset.", "Value to store."), "Store a little-endian int64 at an offset.", done),
        (TREE, 2, (write_set, "Root page of the tree.", "Record key.", page, scratch, "Buffer receiving the value.",
                   "Offset where the value starts."), "Copy a key's value out of a tree.",
         "Value length, or -1 when absent."),
        (TREE, 6, (write_set, "Root page of the tree.", page, scratch),
         "Verify a whole tree and count its keys.", "Number of keys."),
        (TREE, 7, (write_set, "Root page of the tree.", "Exclusive lower bound.", page, scratch,
                   "Page-sized buffer receiving the entries."),
         "Copy every entry above a bound from the next leaf that has one.", "Number of entries copied."),
    ):
        g.import_source(library, operation, parameters, intention, result)

    c, v, a, call = g.c, g.v, g.a, g.source_call

    def add(left, right):
        return g.binary("add", left, right)

    def sub(left, right):
        return g.binary("subtract", left, right)

    def mul(left, right):
        return g.binary("multiply", left, right)

    def div(left, right):
        return g.binary("divide", left, right)

    def word(context, name):
        return call(9, 14, context, c(8 * CONTEXT.index(name)))

    def read(handle, index):
        return call(9, 14, handle, mul(index, c(8)))

    def write(handle, index, value):
        return call(9, 15, handle, mul(index, c(8)), value)

    def byte(handle, offset):
        return g.native_call(6, 12, handle, offset)

    def count_keys(context, table):
        return call(TREE, 6, word(context, "write_set"), c(root(table)), word(context, "page"),
                    word(context, "scratch"))

    def edge_count(s, context):
        total = s.declare(c(0), "Edge records in the three edge tables.")
        for table in EDGE_TABLES:
            s.edge(g.assign(total, add(v(total), count_keys(context, table))))
        return total

    def workspace(nodes, edges):
        return add(mul(add(mul(nodes, c(4)), mul(edges, c(2))), c(8)), c(8))

    def each_entry(s, context, entries, table, body):
        """Run `body(block, key, value_offset)` for every record of a table in key order."""
        def scan(bound):
            return call(TREE, 7, word(context, "write_set"), c(root(table)), bound, word(context, "page"),
                        word(context, "scratch"), entries)

        bound = s.declare(c(0), "Last key visited.")
        count = s.declare(scan(v(bound)), "Entries in the current leaf.")
        leaves = s.loop(g.less(c(0), v(count)))
        position = leaves.declare(c(0), "Byte offset of the current entry.")
        index = leaves.declare(c(0), "Entry being visited.")
        visit = leaves.loop(g.less(v(index), v(count)))
        key = visit.declare(call(9, 14, entries, v(position)), "Record key.")
        value = visit.declare(add(v(position), c(16)), "Byte offset of the stored value.")
        body(visit, key, value)
        visit.edge(g.assign(bound, v(key)))
        visit.edge(g.assign(position, add(v(value), call(9, 14, entries, add(v(position), c(8))))))
        visit.edge(g.assign(index, add(v(index), c(1))))
        leaves.edge(g.assign(count, scan(v(bound))))

    def note_body(s, args):
        result, code, table, key = g.values(args, 0, 1, 2, 3)
        first, _ = s.when(g.eq(read(result, c(0)), c(0)))
        first.edge(write(result, c(0), code))
        first.edge(write(result, c(1), table))
        first.edge(write(result, c(2), key))
        return c(0)

    note = g.helper((RESULT, "Problem code.", "Record table.", "Record key."), "Keep the first problem found.",
                    note_body, done)

    def find_body(s, args):
        work, count, identifier = g.values(args, 0, 1, 2)
        low = s.declare(c(0), "Start of the range that may hold the ID.")
        high = s.declare(count, "End of the range that may hold the ID.")
        loop = s.loop(g.less(v(low), v(high)))
        middle = loop.declare(div(add(v(low), v(high)), c(2)), "Index compared next.")
        below, above = loop.when(g.less(read(work, v(middle)), identifier))
        below.edge(g.assign(low, add(v(middle), c(1))))
        above.edge(g.assign(high, v(middle)))
        found = s.declare(c(-1), "Index of the node, or -1.")
        inside, _ = s.when(g.less(v(low), count))
        match, _ = inside.when(g.eq(read(work, v(low)), identifier))
        match.edge(g.assign(found, v(low)))
        return v(found)

    find = g.helper((WORK, "Number of node IDs.", "Node ID sought."), "Binary search the sorted node IDs.",
                    find_body, "Node index, or -1 when there is no such node.")

    def size_body(s, args):
        context = a(args, 0)
        nodes = s.declare(count_keys(context, NODES), "Node records.")
        edges = edge_count(s, context)
        return workspace(v(nodes), v(edges))

    g.export(1, (CTX,), "Return the work buffer size the graph check needs.", size_body, "Size in bytes.")

    def check_body(s, args):
        context, entries, work, result = g.values(args, 0, 1, 2, 3)
        nodes = s.declare(count_keys(context, NODES), "Node records.")
        edges = edge_count(s, context)
        s.require(g.less(sub(workspace(v(nodes), v(edges)), c(1)), g.native_call(6, 11, work)),
                  "bounds_exception")
        s.edge(g.native_call(6, 14, work, c(0), workspace(v(nodes), v(edges)), c(0)))
        s.edge(g.native_call(6, 14, result, c(0), c(24), c(0)))
        degrees = s.declare(v(nodes), "First word of the incoming containment counts.")
        heads = s.declare(mul(v(nodes), c(2)), "First word of the first outgoing edges, as edge index plus 1.")
        queue = s.declare(mul(v(nodes), c(3)), "First word of the queue of nodes with no unvisited parent.")
        nexts = s.declare(mul(v(nodes), c(4)), "First word of the next edge of the same source.")
        targets = s.declare(add(v(nexts), v(edges)), "First word of the edge target nodes.")

        loaded = s.declare(c(0), "Node IDs loaded.")

        def load_node(block, key, value):
            block.require(g.less(v(loaded), v(nodes)), "binary_format_exception")
            block.edge(write(work, v(loaded), v(key)))
            block.edge(g.assign(loaded, add(v(loaded), c(1))))

        each_entry(s, context, entries, NODES, load_node)

        def exists(identifier):
            return g.call(*find, (work, v(loaded), identifier))

        def report(code, table, key):
            return g.call(*note, (result, c(code), c(table), key))

        value = word(context, "value")
        metadata = s.declare(call(TREE, 2, word(context, "write_set"), c(root(METADATA)), c(1),
                                  word(context, "page"), word(context, "scratch"), value, c(0)),
                             "Size of the metadata record, or -1.")
        absent, present = s.when(g.less(v(metadata), c(0)))
        absent.edge(report(NO_METADATA, METADATA, c(1)))
        entry, _ = present.when(g.eq(byte(word(context, "value"), c(ENTRY_PRESENT)), c(1)))
        function = entry.declare(call(9, 14, word(context, "value"), c(ENTRY_ID)), "Entry function ID.")
        negative, positive = entry.when(g.eq(byte(word(context, "value"), c(ENTRY_NEGATIVE)), c(1)))
        negative.edge(report(MISSING_ENTRY, METADATA, v(function)))
        unknown, _ = positive.when(g.less(exists(v(function)), c(0)))
        unknown.edge(report(MISSING_ENTRY, METADATA, v(function)))

        for table in KEYED_TABLES:
            def require_node(block, key, value, table=table):
                missing, _ = block.when(g.less(exists(v(key)), c(0)))
                missing.edge(report(MISSING_NODE, table, v(key)))

            each_entry(s, context, entries, table, require_node)

        used = s.declare(c(0), "Containment edges recorded.")
        for table in EDGE_TABLES:
            def take_edge(block, key, value, table=table):
                source = block.declare(call(9, 14, entries, add(v(value), c(EDGE_SOURCE))), "Source node ID.")
                parent = block.declare(exists(v(source)), "Source node index, or -1.")
                real, _ = block.when(g.differs(v(source), c(0)))
                no_source, _ = real.when(g.less(v(parent), c(0)))
                no_source.edge(report(MISSING_SOURCE, table, v(key)))
                child = block.declare(exists(call(9, 14, entries, add(v(value), c(EDGE_TARGET)))),
                                      "Target node index, or -1.")
                no_target, _ = block.when(g.less(v(child), c(0)))
                no_target.edge(report(MISSING_TARGET, table, v(key)))
                contains, _ = block.when(g.eq(call(9, 14, entries, add(v(value), c(EDGE_KIND))),
                                              c(CONTAINMENT)))
                from_node, _ = contains.when(g.less(c(-1), v(parent)))
                linked, _ = from_node.when(g.less(c(-1), v(child)))
                linked.require(g.less(v(used), v(edges)), "binary_format_exception")
                head = add(v(heads), v(parent))
                linked.edge(write(work, add(v(nexts), v(used)), read(work, head)))
                linked.edge(write(work, add(v(targets), v(used)), v(child)))
                linked.edge(write(work, add(v(heads), v(parent)), add(v(used), c(1))))
                linked.edge(write(work, add(v(degrees), v(child)),
                                  add(read(work, add(v(degrees), v(child))), c(1))))
                linked.edge(g.assign(used, add(v(used), c(1))))

            each_entry(s, context, entries, table, take_edge)

        # Remove nodes with no remaining parent; whatever stays is on or below a cycle.
        tail = s.declare(c(0), "Nodes queued.")
        index = s.declare(c(0), "Node being examined.")
        seeding = s.loop(g.less(v(index), v(loaded)))
        free, _ = seeding.when(g.eq(read(work, add(v(degrees), v(index))), c(0)))
        free.edge(write(work, add(v(queue), v(tail)), v(index)))
        free.edge(g.assign(tail, add(v(tail), c(1))))
        seeding.edge(g.assign(index, add(v(index), c(1))))
        done_count = s.declare(c(0), "Queued nodes processed.")
        draining = s.loop(g.less(v(done_count), v(tail)))
        node = draining.declare(read(work, add(v(queue), v(done_count))), "Node being removed.")
        link = draining.declare(read(work, add(v(heads), v(node))), "Outgoing edge index plus 1, or 0.")
        children = draining.loop(g.less(c(0), v(link)))
        edge = children.declare(sub(v(link), c(1)), "Edge index.")
        target = children.declare(read(work, add(v(targets), v(edge))), "Child node index.")
        remaining = children.declare(sub(read(work, add(v(degrees), v(target))), c(1)), "Parents left.")
        children.edge(write(work, add(v(degrees), v(target)), v(remaining)))
        ready, _ = children.when(g.eq(v(remaining), c(0)))
        ready.edge(write(work, add(v(queue), v(tail)), v(target)))
        ready.edge(g.assign(tail, add(v(tail), c(1))))
        children.edge(g.assign(link, read(work, add(v(nexts), v(edge)))))
        draining.edge(g.assign(done_count, add(v(done_count), c(1))))
        cyclic, _ = s.when(g.less(v(tail), v(loaded)))
        position = cyclic.declare(c(0), "Node searched for an unremoved parent.")
        seeking = cyclic.loop(g.less(v(position), v(loaded)))
        stuck, _ = seeking.when(g.less(c(0), read(work, add(v(degrees), v(position)))))
        stuck.edge(report(CYCLE, NODES, read(work, v(position))))
        seeking.edge(g.assign(position, add(v(position), c(1))))
        return read(result, c(0))

    g.export(2, (CTX, "Page-sized buffer for tree entries.", WORK, RESULT),
             "Check the references and containment of the stored graph.", check_body,
             "Problem code, or 0 when the graph is sound.")

    document = g.document()
    document["metadata"][0]["library_id"] = LIBRARY_ID
    return document


if __name__ == "__main__":
    print_document(build())
