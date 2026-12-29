"""Generate the record store of a GUBID database directory (library 82).

A record is (table, key) with a byte value of any length, kept in one deep B+tree
(library 81) per table. A stored tree value is the byte 0 and the record, or the
byte 1, the record length and the key of its first chunk; larger records live in
consecutive chunks of the chunk tree, whose key 1 holds the next free chunk key.

Callers pass one context buffer of int64 words (CONTEXT) holding the handles and
the state of a session, so that no operation needs a long list of work buffers.
"""

from scripts.builder import Builder
from scripts.generate_deep_tree import LIBRARY_ID as TREE, MAX_VALUE
from scripts.generate_page_io import print_document

LIBRARY_ID = 82
TABLES = 10
FIRST_ROOT = 3
CHUNK_ROOT = FIRST_ROOT + TABLES
FIRST_MANAGED = CHUNK_ROOT + 1
BITMAP = 2
RESERVE = 8
INLINE = MAX_VALUE - 1
CHUNKED_SIZE = 17

CONTEXT = ("write_set", "page", "child", "right", "left", "bitmap", "work", "header", "images", "scratch",
           "value", "source", "freed_page", "freed", "pages", "segment", "current", "headroom", "freed_count")

CTX = "Context buffer of the record session."
TABLE = "Record table, 1 to 10."
KEY = "Positive record key."
ROOT = "Root page of the tree."


def build():
    g = Builder(standard_imports=False)
    buffer, done = "Buffer handle.", "Always 0."
    for operation, parameters, intention, result in (
        (11, (buffer,), "Return a buffer's size in bytes.", "Size in bytes."),
        (12, (buffer, "Byte offset."), "Return the byte at an offset.", "Byte value."),
        (14, (buffer, "Byte offset.", "Number of bytes.", "Byte value to fill with."),
         "Fill a byte range with one value.", done),
        (15, ("Source buffer.", "Source byte offset.", "Target buffer.", "Target byte offset.", "Number of bytes."),
         "Copy bytes between buffers.", done),
    ):
        g.import_buffer(operation, parameters, intention, result)
    write_set, page_number = "Write set holding the staged pages.", "Page number."
    pages = ("Page buffer for the node being read.", "Page buffer for the child being visited.",
             "Page buffer for a right half or compacted leaf.", "Page buffer for a left half or empty map.",
             "Page buffer for the allocation bitmap.", "Page buffer for record assembly and allocation checks.",
             "16-byte buffer for the allocator's page pair.", "Two-page buffer for the staged images.")
    for library, operation, parameters, intention, result in (
        (9, 14, (buffer, "Byte offset."), "Read a little-endian int64 at an offset.", "The value read."),
        (9, 15, (buffer, "Byte offset.", "Value to store."), "Store a little-endian int64 at an offset.", done),
        (18, 4, (write_set, page_number, "Page buffer receiving the page."),
         "Read a staged or stored page into a buffer.", "1 when the page was already staged."),
        (25, 2, ("Bitmap page buffer.",), "Count the free pages of an allocation bitmap.", "Free pages."),
        (26, 2, (write_set, "Bitmap page number.", page_number, "Page buffer for the bitmap."),
         "Stage the release of a used page.", done),
        (TREE, 1, (write_set, ROOT, "Page buffer."), "Stage an empty tree at a root page.", done),
        (TREE, 2, (write_set, ROOT, KEY, "Page buffer.", "16-byte scratch buffer.", "Buffer receiving the value.",
                   "Offset where the value starts."), "Copy a key's value out of a tree.",
         "Value length, or -1 when absent."),
        (TREE, 3, (write_set, "Bitmap page number.", ROOT, KEY, "Buffer holding the value.", "Value start offset.",
                   "Value length in bytes.", *pages), "Insert or replace a key's value in a tree.",
         "1 for a new key."),
        (TREE, 4, (write_set, ROOT, KEY, "Page buffer.", "16-byte scratch buffer.",
                   "Buffer receiving the freed page numbers."), "Remove a key from a tree.",
         "1 when the key was removed."),
        (TREE, 6, (write_set, ROOT, "Page buffer.", "16-byte scratch buffer."),
         "Verify a whole tree and count its keys.", "Number of keys."),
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

    def set_word(context, name, value):
        return call(9, 15, context, c(8 * CONTEXT.index(name)), value)

    def size(handle):
        return g.native_call(6, 11, handle)

    def set_byte(handle, value):
        return g.native_call(6, 14, handle, c(0), c(1), value)

    def copy(source, source_offset, target, target_offset, length):
        return g.native_call(6, 15, source, source_offset, target, target_offset, length)

    def chunks_of(length):
        return div(add(length, c(MAX_VALUE - 1)), c(MAX_VALUE))

    def bitmap_page_body(s, args):
        context, index = g.values(args, 0, 1)
        page = s.declare(c(BITMAP), "The first bitmap has a fixed page.")
        later, _ = s.when(g.less(c(0), index))
        later.edge(g.assign(page, add(add(c(FIRST_MANAGED), word(context, "segment")),
                                      mul(sub(index, c(1)), add(word(context, "segment"), c(1))))))
        return v(page)

    bitmap_page = g.helper((CTX, "Zero-based bitmap index."), "Return the page number of an allocation bitmap.",
                           bitmap_page_body, "Page number.")

    def choose_body(s, args):
        context = a(args, 0)
        empty, _ = s.when(g.eq(word(context, "headroom"), c(0)))
        count = empty.declare(c(1), "Number of bitmaps the file has.")
        beyond = empty.declare(sub(word(context, "pages"), add(c(FIRST_MANAGED), word(context, "segment"))),
                               "Pages from the second bitmap onwards.")
        several, _ = empty.when(g.less(c(0), v(beyond)))
        several.edge(g.assign(count, add(div(sub(v(beyond), c(1)), add(word(context, "segment"), c(1))), c(2))))
        step = empty.declare(c(0), "Bitmaps examined, starting with the current one.")
        searching = empty.declare(c(1), "Cleared once a bitmap has room.")
        loop = empty.loop(v(searching))
        index = loop.declare(g.binary("remainder", add(word(context, "current"), v(step)), v(count)),
                             "Bitmap being examined.")
        loop.edge(call(18, 4, word(context, "write_set"), g.call(*bitmap_page, (context, v(index))),
                       word(context, "bitmap")))
        free = loop.declare(call(25, 2, word(context, "bitmap")), "Free pages it covers.")
        roomy, _ = loop.when(g.less(c(RESERVE - 1), v(free)))
        roomy.edge(set_word(context, "current", v(index)))
        roomy.edge(set_word(context, "headroom", div(v(free), c(RESERVE))))
        roomy.edge(g.assign(searching, c(0)))
        loop.edge(g.assign(step, add(v(step), c(1))))
        exhausted, _ = loop.when(g.eq(v(step), v(count)))
        exhausted.edge(g.assign(searching, c(0)))
        used, _ = s.when(g.less(c(0), word(context, "headroom")))
        used.edge(set_word(context, "headroom", sub(word(context, "headroom"), c(1))))
        return g.call(*bitmap_page, (context, word(context, "current")))

    choose = g.helper((CTX,), "Choose a bitmap with room for one more tree insertion.", choose_body,
                      "Bitmap page number.")

    def put_tree_body(s, args):
        context, root, key, data, offset, length = g.values(args, *range(6))
        bitmap = s.declare(g.call(*choose, (context,)), "Bitmap to claim split pages from.")
        buffers = [word(context, name) for name in
                   ("page", "child", "right", "left", "bitmap", "work", "header", "images")]
        s.edge(call(TREE, 3, word(context, "write_set"), v(bitmap), root, key, data, offset, length, *buffers))
        return c(0)

    put_tree = g.helper((CTX, ROOT, KEY, "Buffer holding the value.", "Value start offset.",
                         "Value length in bytes."), "Insert or replace one tree value.", put_tree_body, done)

    def get_tree_body(s, args):
        context, root, key = g.values(args, 0, 1, 2)
        return call(TREE, 2, word(context, "write_set"), root, key, word(context, "page"),
                    word(context, "scratch"), word(context, "value"), c(0))

    get_tree = g.helper((CTX, ROOT, KEY), "Copy a tree value into the context's value buffer.", get_tree_body,
                        "Value length, or -1 when absent.")

    def delete_tree_body(s, args):
        context, root, key = g.values(args, 0, 1, 2)
        removed = s.declare(call(TREE, 4, word(context, "write_set"), root, key, word(context, "page"),
                                 word(context, "scratch"), word(context, "freed_page")),
                            "Remove the key, listing pages that left the tree.")
        count = s.declare(call(9, 14, word(context, "freed_page"), c(0)), "Pages that left the tree.")
        some, _ = s.when(g.less(c(0), v(count)))
        total = some.declare(word(context, "freed_count"), "Pages already waiting for release.")
        some.require(g.less(mul(add(v(total), v(count)), c(8)), add(size(word(context, "freed")), c(1))),
                     "bounds_exception")
        some.edge(copy(word(context, "freed_page"), c(8), word(context, "freed"), mul(v(total), c(8)),
                       mul(v(count), c(8))))
        some.edge(set_word(context, "freed_count", add(v(total), v(count))))
        return v(removed)

    delete_tree = g.helper((CTX, ROOT, KEY), "Delete a tree key and remember freed pages until commit.",
                           delete_tree_body, "1 when the key was removed.")

    def delete_chunks_body(s, args):
        context, first, count = g.values(args, 0, 1, 2)
        index = s.declare(c(0), "Chunk being removed.")
        loop = s.loop(g.less(v(index), count))
        loop.edge(g.call(*delete_tree, (context, c(CHUNK_ROOT), add(first, v(index)))))
        loop.edge(g.assign(index, add(v(index), c(1))))
        return c(0)

    delete_chunks = g.helper((CTX, "First chunk key.", "Number of chunks."), "Delete consecutive record chunks.",
                             delete_chunks_body, done)

    def require_table(s, table):
        s.require(g.less(c(0), table), "numeric_range_exception")
        s.require(g.less(table, c(TABLES + 1)), "numeric_range_exception")

    def initialize_body(s, args):
        context = a(args, 0)
        root = s.declare(c(FIRST_ROOT), "Root being initialized.")
        loop = s.loop(g.less(v(root), c(CHUNK_ROOT + 1)))
        loop.edge(call(TREE, 1, word(context, "write_set"), v(root), word(context, "page")))
        loop.edge(g.assign(root, add(v(root), c(1))))
        s.edge(call(9, 15, word(context, "source"), c(0), c(2)))
        s.edge(g.call(*put_tree, (context, c(CHUNK_ROOT), c(1), word(context, "source"), c(0), c(8))))
        return c(0)

    g.export(1, (CTX,), "Stage the empty record trees and the first free chunk key.", initialize_body, done)

    def put_body(s, args):
        context, table, key, data, length, new = g.values(args, *range(6))
        require_table(s, table)
        s.require(g.less(c(-1), length), "numeric_range_exception")
        s.require(g.less(length, add(size(data), c(1))), "bounds_exception")
        s.require(g.differs(data, word(context, "value")), "bounds_exception")
        s.require(g.differs(data, word(context, "source")), "bounds_exception")
        root = s.declare(add(table, c(FIRST_ROOT - 1)), "Root page of the record's table.")
        old_first = s.declare(c(0), "First chunk key of the replaced record.")
        old_count = s.declare(c(0), "Chunks of the replaced record.")
        replacing, _ = s.when(g.eq(new, c(0)))
        found = replacing.declare(g.call(*get_tree, (context, v(root), key)), "Stored value length, or -1.")
        present, _ = replacing.when(g.less(c(0), v(found)))
        chunked, _ = present.when(g.eq(g.native_call(6, 12, word(context, "value"), c(0)), c(1)))
        chunked.edge(g.assign(old_first, call(9, 14, word(context, "value"), c(9))))
        chunked.edge(g.assign(old_count, chunks_of(call(9, 14, word(context, "value"), c(1)))))
        count = s.declare(c(0), "Chunks the new record needs.")
        large, _ = s.when(g.less(c(INLINE), length))
        large.edge(g.assign(count, chunks_of(length)))
        first = s.declare(v(old_first), "First chunk key of the new record.")
        unused = s.declare(add(v(old_first), v(count)), "First replaced chunk that is no longer used.")
        unused_count = s.declare(sub(v(old_count), v(count)), "Number of replaced chunks to delete.")
        grows, _ = s.when(g.less(v(old_count), v(count)))
        grows.edge(g.call(*get_tree, (context, c(CHUNK_ROOT), c(1))))
        grows.edge(g.assign(first, call(9, 14, word(context, "value"), c(0))))
        grows.edge(call(9, 15, word(context, "source"), c(0), add(v(first), v(count))))
        grows.edge(g.call(*put_tree, (context, c(CHUNK_ROOT), c(1), word(context, "source"), c(0), c(8))))
        grows.edge(g.assign(unused, v(old_first)))
        grows.edge(g.assign(unused_count, v(old_count)))
        s.edge(g.call(*delete_chunks, (context, v(unused), v(unused_count))))
        index = s.declare(c(0), "Chunk being written.")
        loop = s.loop(g.less(v(index), v(count)))
        offset = loop.declare(mul(v(index), c(MAX_VALUE)), "Byte offset of the chunk in the record.")
        part = loop.declare(sub(length, v(offset)), "Bytes of the chunk.")
        full, _ = loop.when(g.less(c(MAX_VALUE), v(part)))
        full.edge(g.assign(part, c(MAX_VALUE)))
        loop.edge(g.call(*put_tree, (context, c(CHUNK_ROOT), add(v(first), v(index)), data, v(offset), v(part))))
        loop.edge(g.assign(index, add(v(index), c(1))))
        inline, pointer = s.when(g.eq(v(count), c(0)))
        inline.edge(set_byte(word(context, "source"), c(0)))
        nonempty, _ = inline.when(g.less(c(0), length))
        nonempty.edge(copy(data, c(0), word(context, "source"), c(1), length))
        inline.edge(g.call(*put_tree, (context, v(root), key, word(context, "source"), c(0), add(length, c(1)))))
        pointer.edge(set_byte(word(context, "source"), c(1)))
        pointer.edge(call(9, 15, word(context, "source"), c(1), length))
        pointer.edge(call(9, 15, word(context, "source"), c(9), v(first)))
        pointer.edge(g.call(*put_tree, (context, v(root), key, word(context, "source"), c(0), c(CHUNKED_SIZE))))
        return c(0)

    g.export(2, (CTX, TABLE, KEY, "Buffer starting with the record bytes.", "Record length in bytes.",
                 "1 when the key is known to be absent, else 0."),
             "Stage an inserted or replaced record, chunking it when large.", put_body, done)

    def delete_body(s, args):
        context, table, key = g.values(args, 0, 1, 2)
        require_table(s, table)
        root = s.declare(add(table, c(FIRST_ROOT - 1)), "Root page of the record's table.")
        found = s.declare(g.call(*get_tree, (context, v(root), key)), "Stored value length, or -1.")
        removed = s.declare(c(0), "Set to 1 when the record existed.")
        present, _ = s.when(g.less(c(0), v(found)))
        chunked, _ = present.when(g.eq(g.native_call(6, 12, word(context, "value"), c(0)), c(1)))
        first = chunked.declare(call(9, 14, word(context, "value"), c(9)), "First chunk key.")
        count = chunked.declare(chunks_of(call(9, 14, word(context, "value"), c(1))), "Number of chunks.")
        chunked.edge(g.call(*delete_chunks, (context, v(first), v(count))))
        present.edge(g.assign(removed, g.call(*delete_tree, (context, v(root), key))))
        return v(removed)

    g.export(3, (CTX, TABLE, KEY), "Stage the removal of a record and its chunks.", delete_body,
             "1 when the record existed, else 0.")

    def get_body(s, args):
        context, table, key, output = g.values(args, *range(4))
        require_table(s, table)
        s.require(g.differs(output, word(context, "value")), "bounds_exception")
        found = s.declare(g.call(*get_tree, (context, add(table, c(FIRST_ROOT - 1)), key)),
                          "Stored value length, or -1.")
        length = s.declare(c(-1), "Record length, or -1 when absent.")
        present, _ = s.when(g.less(c(0), v(found)))
        inline, chunked = present.when(g.eq(g.native_call(6, 12, word(context, "value"), c(0)), c(0)))
        inline.edge(g.assign(length, sub(v(found), c(1))))
        fits, _ = inline.when(g.less(v(length), add(size(output), c(1))))
        nonempty, _ = fits.when(g.less(c(0), v(length)))
        nonempty.edge(copy(word(context, "value"), c(1), output, c(0), v(length)))
        chunked.edge(g.assign(length, call(9, 14, word(context, "value"), c(1))))
        first = chunked.declare(call(9, 14, word(context, "value"), c(9)), "First chunk key.")
        room, _ = chunked.when(g.less(v(length), add(size(output), c(1))))
        index = room.declare(c(0), "Chunk being read.")
        offset = room.declare(c(0), "Byte offset of the chunk in the record.")
        loop = room.loop(g.less(v(offset), v(length)))
        expected = loop.declare(sub(v(length), v(offset)), "Bytes the chunk must hold.")
        full, _ = loop.when(g.less(c(MAX_VALUE), v(expected)))
        full.edge(g.assign(expected, c(MAX_VALUE)))
        read = loop.declare(call(TREE, 2, word(context, "write_set"), c(CHUNK_ROOT), add(v(first), v(index)),
                                 word(context, "page"), word(context, "scratch"), output, v(offset)),
                            "Bytes the stored chunk holds.")
        loop.require(g.eq(v(read), v(expected)), "binary_format_exception")
        loop.edge(g.assign(index, add(v(index), c(1))))
        loop.edge(g.assign(offset, add(v(offset), v(expected))))
        return v(length)

    g.export(4, (CTX, TABLE, KEY, "Buffer receiving the record when it is large enough."),
             "Read a record; a too small buffer is left unchanged and only the length returned.", get_body,
             "Record length, or -1 when absent.")

    def release_body(s, args):
        context = a(args, 0)
        boundary = s.declare(add(c(FIRST_MANAGED + 1), word(context, "segment")),
                             "First page covered by the second bitmap.")
        count = s.declare(word(context, "freed_count"), "Pages waiting for release.")
        index = s.declare(c(0), "Freed page being released.")
        loop = s.loop(g.less(v(index), v(count)))
        page = loop.declare(call(9, 14, word(context, "freed"), mul(v(index), c(8))), "Page that left a tree.")
        owner = loop.declare(c(0), "Bitmap covering the page.")
        later, _ = loop.when(g.less(sub(v(boundary), c(1)), v(page)))
        later.edge(g.assign(owner, add(div(sub(v(page), v(boundary)), add(word(context, "segment"), c(1))), c(1))))
        loop.edge(call(26, 2, word(context, "write_set"), g.call(*bitmap_page, (context, v(owner))), v(page),
                       word(context, "bitmap")))
        loop.edge(g.assign(index, add(v(index), c(1))))
        s.edge(set_word(context, "freed_count", c(0)))
        return v(count)

    g.export(5, (CTX,), "Stage the release of freed pages, just before a commit.", release_body,
             "Number of pages released.")

    def check_body(s, args):
        context = a(args, 0)
        total = s.declare(c(0), "Keys counted so far.")
        root = s.declare(c(FIRST_ROOT), "Root being verified.")
        loop = s.loop(g.less(v(root), c(CHUNK_ROOT + 1)))
        loop.edge(g.assign(total, add(v(total), call(TREE, 6, word(context, "write_set"), v(root),
                                                     word(context, "page"), word(context, "scratch")))))
        loop.edge(g.assign(root, add(v(root), c(1))))
        return v(total)

    g.export(6, (CTX,), "Verify every record tree and count the stored keys.", check_body, "Number of keys.")

    document = g.document()
    document["metadata"][0]["library_id"] = LIBRARY_ID
    return document


if __name__ == "__main__":
    print_document(build())
