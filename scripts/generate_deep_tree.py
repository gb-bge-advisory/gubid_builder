"""Generate the B+tree of any depth, staged in a write set (library 81).

The root page never moves. Routing pages (library 14) point to children; leaves
are numeric-key map pages (library 13) holding values of at most MAX_VALUE bytes.
Full nodes are split on the way down, so one pass never splits a parent twice.
"""

from scripts.builder import Builder
from scripts.generate_page_io import PAGE_SIZE, print_document
from scripts.generate_record_page import HEADER as RECORD_HEADER, SLOT
from scripts.generate_routing_page import ENTRY, HEADER, MAX_ENTRIES, MAX_KEY

LIBRARY_ID = 81
MAX_VALUE = 1024
MAX_DEPTH = 16
HALF = MAX_ENTRIES // 2
LEAF_MARK = ord("S")  # byte 5 of the map page magic; routing pages hold "I"

WS = "Write set holding the staged pages."
ROOT = "Page number of the tree root, which never moves."
KEY = "Positive numeric key."
PAGE = "Page buffer for the tree page being read."
SCRATCH = "16-byte buffer receiving the leaf's inclusive upper key."
BITMAP = "Page number of the allocation bitmap."
FREED = "Buffer receiving a count and the page numbers that left the tree, as int64 values."
ALLOCATION = ("Page buffer for the bitmap.", "Page buffer for the allocator's target check.",
              "16-byte buffer for the allocator's page pair.", "Two-page buffer for the staged images.")


def build():
    g = Builder(standard_imports=False)
    buffer, offset, length = "Buffer handle.", "Byte offset.", "Number of bytes."
    leaf_page, routing_page = "Leaf map page buffer.", "Routing page buffer."
    write_set, page_id = "Write set handle.", "Page number."
    done = "Always 0."
    for operation, parameters, intention, result in (
        (11, (buffer,), "Return a buffer's size in bytes.", "Size in bytes."),
        (12, (buffer, offset), "Return the byte at an offset.", "Byte value."),
        (14, (buffer, offset, length, "Byte value to fill with."), "Fill a byte range with one value.", done),
        (15, ("Source buffer.", "Source byte offset.", "Target buffer.", "Target byte offset.", length),
         "Copy bytes between buffers.", done),
    ):
        g.import_buffer(operation, parameters, intention, result)
    for library, operation, parameters, intention, result in (
        (9, 14, (buffer, offset), "Read a little-endian int64 at an offset.", "The value read."),
        (9, 15, (buffer, offset, "Value to store."), "Store a little-endian int64 at an offset.", done),
        (12, 9, (leaf_page,), "Return a record page's contiguous free bytes.", "Free bytes."),
        (13, 1, (leaf_page,), "Validate a leaf map and return its key count.", "Key count."),
        (13, 2, (leaf_page, KEY), "Find a key's slot in a leaf, or minus one.", "Slot, or -1."),
        (13, 3, (leaf_page, KEY), "Return the length of a leaf value.", "Value length in bytes."),
        (13, 4, (leaf_page, KEY, "Target buffer.", "Target byte offset."), "Copy a leaf value into a buffer.",
         "Value length in bytes."),
        (13, 5, (leaf_page, KEY, "Buffer holding the value.", "Value start offset.", "Value length in bytes.",
                 "Page buffer for record assembly."), "Insert or replace a leaf value.", "1 for a new key."),
        (13, 6, (leaf_page, KEY), "Delete a leaf key if present.", "1 when the key was removed."),
        (13, 7, (leaf_page, "Exclusive lower bound."), "Return the smallest leaf key above a bound, or zero.",
         "The key, or 0."),
        (13, 9, (leaf_page, "Inclusive upper bound."), "Return the greatest leaf key at or below a bound, or zero.",
         "The key, or 0."),
        (13, 10, (leaf_page,), "Initialize an empty leaf map.", done),
        (13, 11, (leaf_page, "Page buffer for keys up to the pivot.", "Page buffer for keys above the pivot.",
                  "Pivot key."), "Partition a leaf around a pivot key into two pages.", "Keys in the left page."),
        (13, 12, (leaf_page, "Second disjoint leaf page buffer.", "Output page buffer."),
         "Merge two disjoint leaves into a distinct page.", "Merged key count."),
        (14, 1, (routing_page, "Child page number."), "Initialize a routing page with one child.", done),
        (14, 2, (routing_page,), "Validate a routing page and return its entry count.", "Entry count."),
        (14, 6, (routing_page, "Entry to split.", "Inclusive upper key of the left part.",
                 "Child page number for the right part."), "Split a routing entry at a pivot, adding a right child.",
         done),
        (14, 7, (routing_page, "Left entry of the adjacent pair."),
         "Merge two adjacent routing ranges, keeping the left child.", "The removed right child page."),
        (14, 8, (routing_page, "Entry to change.", "New child page number."),
         "Replace the child of a routing entry.", "The former child page."),
        (18, 4, (write_set, page_id, "Page buffer receiving the page."),
         "Read a staged or stored page into a buffer.", "1 when the page was already staged."),
        (18, 5, (write_set, page_id, "Page buffer to stage."), "Stage a page image in the write set.",
         "Staged page count."),
        (26, 1, (write_set, "Bitmap page number.", "Image for the new page.", "Page buffer for the bitmap.",
                 "Page buffer for the target check.", "16-byte page pair buffer.", "Two-page image buffer."),
         "Stage a claim of a free page with its new image; zero if none.", "New page number, or 0."),
    ):
        g.import_source(library, operation, parameters, intention, result)

    c, v, a, call = g.c, g.v, g.a, g.source_call

    def copy(source, source_offset, target, target_offset, length):
        return g.native_call(6, 15, source, source_offset, target, target_offset, length)

    def field(buffer, offset):
        return call(9, 14, buffer, offset)

    def read(write_set, page_id, buffer):
        return call(18, 4, write_set, page_id, buffer)

    def stage(write_set, page_id, buffer):
        return call(18, 5, write_set, page_id, buffer)

    def entry_offset(index):
        return g.binary("add", c(HEADER), g.binary("multiply", index, c(ENTRY)))

    def add(left, right):
        return g.binary("add", left, right)

    def sub(left, right):
        return g.binary("subtract", left, right)

    def at_most(left, right):
        return g.eq(g.less(right, left), c(0))

    def is_leaf(buffer):
        return g.eq(g.native_call(6, 12, buffer, c(5)), c(LEAF_MARK))

    def next_leaf_key(buffer, bound):
        return call(13, 7, buffer, bound)

    def index_body(s, args):
        page, key = g.values(args, 0, 1)
        index = s.declare(c(0), "Entry whose range covers the key; the last bound covers every key.")
        loop = s.loop(g.less(field(page, entry_offset(v(index))), key))
        loop.edge(g.assign(index, add(v(index), c(1))))
        return v(index)

    index_fn = g.helper(("Validated routing page buffer.", KEY), "Find the routing entry covering a key.",
                        index_body, "Zero-based entry index.")

    def fits_body(s, args):
        page, key, length = g.values(args, 0, 1, 2)
        fits = s.declare(c(1), "Whether the leaf can take the value.")
        # A new slot and record in the contiguous free space always fit; only a fuller leaf is measured.
        tight, _ = s.when(g.less(call(12, 9, page), add(length, c(8 + SLOT))))
        count = tight.declare(call(13, 1, page), "Count the leaf's keys.")
        total = tight.declare(c(0), "Measure the live record bytes, including each key.")
        current = tight.declare(next_leaf_key(page, c(0)), "Visit each key in order.")
        loop = tight.loop(g.less(c(0), v(current)))
        loop.edge(g.assign(total, add(v(total), add(call(13, 3, page, v(current)), c(8)))))
        loop.edge(g.assign(current, next_leaf_key(page, v(current))))
        present, _ = tight.when(at_most(c(0), call(13, 2, page, key)))
        present.edge(g.assign(total, sub(v(total), add(call(13, 3, page, key), c(8)))))
        present.edge(g.assign(count, sub(v(count), c(1))))
        needed = add(add(c(RECORD_HEADER), g.binary("multiply", add(v(count), c(1)), c(SLOT))),
                     add(v(total), add(length, c(8))))
        tight.edge(g.assign(fits, at_most(needed, c(PAGE_SIZE))))
        return v(fits)

    fits_fn = g.helper(("Leaf page buffer.", KEY, "Value length in bytes."),
                       "Check that a compacted leaf can hold the key with a value of this length.",
                       fits_body, "1 when it fits, else 0.")

    def full_body(s, args):
        page, key, length = g.values(args, 0, 1, 2)
        full = s.declare(c(0), "Whether the node must split before an insert passes through it.")
        leaf, routing = s.when(is_leaf(page))
        leaf.edge(g.assign(full, g.eq(g.call(*fits_fn, (page, key, length)), c(0))))
        routing.edge(g.assign(full, g.eq(call(14, 2, page), c(MAX_ENTRIES))))
        return v(full)

    full_fn = g.helper(("Tree page buffer.", KEY, "Value length in bytes."),
                       "Check whether a node is too full for this insert, validating routing pages.",
                       full_body, "1 when the node must split, else 0.")

    def allocate_body(s, args):
        write_set, bitmap, image, bitmap_page, target, header, images = g.values(args, *range(7))
        page = s.declare(call(26, 1, write_set, bitmap, image, bitmap_page, target, header, images),
                         "Claim a free page holding the new image.")
        s.require(g.less(c(0), v(page)), "bounds_exception")
        return v(page)

    allocate_fn = g.helper((WS, BITMAP, "Page buffer with the new page's image.", *ALLOCATION),
                           "Stage a new page, raising when the bitmap has no free page.",
                           allocate_body, "New page number.")

    def split_leaf(s, left_source, left, right, pivot):
        count = s.declare(call(13, 1, left_source), "Count the full leaf's keys.")
        s.require(at_most(c(2), v(count)), "binary_format_exception")
        position = s.declare(c(1), "Index of the candidate pivot, starting at the first key.")
        s.edge(g.assign(pivot, next_leaf_key(left_source, c(0))))
        loop = s.loop(g.less(add(add(v(position), v(position)), c(1)), v(count)))
        loop.edge(g.assign(pivot, next_leaf_key(left_source, v(pivot))))
        loop.edge(g.assign(position, add(v(position), c(1))))
        s.edge(call(13, 11, left_source, left, right, v(pivot)))

    def split_routing(s, source, left, right, pivot):
        s.edge(g.assign(pivot, field(source, entry_offset(c(HALF - 1)))))
        s.edge(call(14, 1, right, field(source, add(entry_offset(c(HALF)), c(8)))))
        s.edge(copy(source, entry_offset(c(HALF)), right, c(HEADER), c(HALF * ENTRY)))
        s.edge(call(9, 15, right, c(8), c(HALF)))
        s.edge(copy(source, c(0), left, c(0), c(PAGE_SIZE)))
        # A routing page's last bound is always the maximum key; the parent keeps the real bound.
        s.edge(call(9, 15, left, entry_offset(c(HALF - 1)), c(MAX_KEY)))
        s.edge(call(9, 15, left, c(8), c(HALF)))
        s.edge(g.native_call(6, 14, left, entry_offset(c(HALF)), c(HALF * ENTRY), c(0)))
        s.edge(call(14, 2, left))
        s.edge(call(14, 2, right))

    def split_body(s, args):
        (write_set, bitmap, parent_id, index, child_id, parent, child, right, left,
         bitmap_page, target, header, images) = g.values(args, *range(13))
        pivot = s.declare(c(0), "Inclusive upper key of the left half.")
        leaf, routing = s.when(is_leaf(child))
        split_leaf(leaf, child, left, right, pivot)
        split_routing(routing, child, left, right, pivot)
        new = s.declare(g.call(*allocate_fn, (write_set, bitmap, right, bitmap_page, target, header, images)),
                        "Stage the right half on a new page.")
        s.edge(stage(write_set, child_id, left))
        s.edge(call(14, 6, parent, index, v(pivot), v(new)))
        s.edge(stage(write_set, parent_id, parent))
        return v(new)

    split_fn = g.helper(
        (WS, BITMAP, "Page number of the non-full parent.", "Parent entry of the full child.",
         "Page number of the full child.", "Page buffer with the parent.", "Page buffer with the full child.",
         "Page buffer for the right half.", "Page buffer for the left half.", *ALLOCATION),
        "Split a full child of a routing page into two staged pages.", split_body, "New right page number.")

    def put_leaf_body(s, args):
        leaf, key, value, offset, length, work, left, right = g.values(args, *range(8))
        present = s.declare(at_most(c(0), call(13, 2, leaf, key)), "Whether the key already exists.")
        replacing, _ = s.when(v(present))
        replacing.edge(call(13, 6, leaf, key))
        compact, _ = s.when(g.less(call(12, 9, leaf), add(length, c(8 + SLOT))))
        compact.edge(call(13, 10, left))
        compact.edge(call(13, 12, leaf, left, right))
        compact.edge(copy(right, c(0), leaf, c(0), c(PAGE_SIZE)))
        s.edge(call(13, 5, leaf, key, value, offset, length, work))
        return g.eq(v(present), c(0))

    put_leaf_fn = g.helper(
        ("Leaf page buffer with room for the value.", KEY, "Buffer holding the value.", "Value start offset.",
         "Value length in bytes.", "Page buffer for record assembly.", "Page buffer for an empty map.",
         "Page buffer for the compacted map."),
        "Insert or replace a value in a leaf, compacting it first when needed.", put_leaf_body,
        "1 for a new key, 0 for a replacement.")

    def locate_body(s, args):
        write_set, root, key, page, scratch = g.values(args, *range(5))
        s.require(g.less(c(0), key), "numeric_range_exception")
        current = s.declare(root, "Page currently held in the buffer.")
        upper = s.declare(c(MAX_KEY), "Inclusive upper key of the current subtree.")
        depth = s.declare(c(0), "Reject cycles and impossibly deep trees.")
        s.edge(read(write_set, root, page))
        loop = s.loop(g.eq(is_leaf(page), c(0)))
        loop.require(g.less(v(depth), c(MAX_DEPTH)), "binary_format_exception")
        loop.edge(call(14, 2, page))
        offset = loop.declare(entry_offset(g.call(*index_fn, (page, key))), "Routing entry covering the key.")
        lower_bound, _ = loop.when(g.less(field(page, v(offset)), v(upper)))
        lower_bound.edge(g.assign(upper, field(page, v(offset))))
        loop.edge(g.assign(current, field(page, add(v(offset), c(8)))))
        loop.edge(read(write_set, v(current), page))
        loop.edge(g.assign(depth, add(v(depth), c(1))))
        s.edge(call(13, 1, page))
        s.edge(call(9, 15, scratch, c(0), v(upper)))
        return v(current)

    locate_fn = g.helper((WS, ROOT, KEY, PAGE, SCRATCH), "Load the leaf that covers a key.", locate_body,
                         "Leaf page number.")

    def init_body(s, args):
        write_set, root, page = g.values(args, 0, 1, 2)
        s.edge(call(13, 10, page))
        s.edge(stage(write_set, root, page))
        return c(0)

    g.export(1, (WS, ROOT, PAGE), "Stage an empty tree at a caller-owned root page.", init_body, "Always 0.")

    def get_body(s, args):
        write_set, root, key, page, scratch, output, offset = g.values(args, *range(7))
        s.edge(g.call(*locate_fn, (write_set, root, key, page, scratch)))
        length = s.declare(c(-1), "Value length, or minus one when the key is absent.")
        present, _ = s.when(at_most(c(0), call(13, 2, page, key)))
        present.edge(g.assign(length, call(13, 4, page, key, output, offset)))
        return v(length)

    g.export(2, (WS, ROOT, KEY, PAGE, SCRATCH, "Buffer receiving the value.", "Offset where the value starts."),
             "Copy a key's value out of the tree.", get_body, "Value length, or -1 when absent.")

    distinct = g.distinct_handles((WS, "Value buffer.", "Parent page buffer.", "Child page buffer.",
                                   "Right page buffer.", "Left page buffer.", "Bitmap page buffer.",
                                   "Work page buffer.", "Page pair buffer.", "Staged images buffer."))

    def put_body(s, args):
        (write_set, bitmap, root, key, value, offset, length, page, child, right, left,
         bitmap_page, work, header, images) = g.values(args, *range(15))
        s.edge(g.call(*distinct, (write_set, value, page, child, right, left, bitmap_page, work, header, images)))
        s.require(g.less(c(0), key), "numeric_range_exception")
        s.require(at_most(c(0), length), "numeric_range_exception")
        s.require(at_most(length, c(MAX_VALUE)), "numeric_range_exception")
        s.require(at_most(c(0), offset), "bounds_exception")
        s.require(at_most(length, sub(g.native_call(6, 11, value), offset)), "bounds_exception")
        inserted = s.declare(c(0), "Set to 1 when a new key is inserted.")
        done = s.declare(c(0), "Set once the value is staged in its leaf.")
        current = s.declare(root, "Routing page currently held in the parent buffer.")
        outer = s.loop(g.eq(v(done), c(0)))
        outer.edge(g.assign(current, root))
        outer.edge(read(write_set, root, page))
        root_full, root_open = outer.when(g.call(*full_fn, (page, key, length)))
        new = root_full.declare(
            g.call(*allocate_fn, (write_set, bitmap, page, bitmap_page, work, header, images)),
            "Move the full root's content to a new child.")
        root_full.edge(call(14, 1, page, v(new)))
        root_full.edge(stage(write_set, root, page))
        root_leaf, root_routing = root_open.when(is_leaf(page))
        root_leaf.edge(g.assign(inserted, g.call(*put_leaf_fn, (page, key, value, offset, length, work, left, right))))
        root_leaf.edge(stage(write_set, root, page))
        root_leaf.edge(g.assign(done, c(1)))
        descending = root_routing.declare(c(1), "Cleared when a split requires restarting or the value is stored.")
        depth = root_routing.declare(c(0), "Reject cycles and impossibly deep trees.")
        loop = root_routing.loop(v(descending))
        loop.require(g.less(v(depth), c(MAX_DEPTH)), "binary_format_exception")
        index = loop.declare(g.call(*index_fn, (page, key)), "Entry of the child covering the key.")
        below = loop.declare(field(page, add(entry_offset(v(index)), c(8))), "Child page number.")
        loop.edge(read(write_set, v(below), child))
        split_needed, fitting = loop.when(g.call(*full_fn, (child, key, length)))
        split_needed.edge(g.call(*split_fn, (write_set, bitmap, v(current), v(index), v(below), page, child,
                                             right, left, bitmap_page, work, header, images)))
        split_needed.edge(g.assign(descending, c(0)))
        leaf, routing = fitting.when(is_leaf(child))
        leaf.edge(g.assign(inserted, g.call(*put_leaf_fn, (child, key, value, offset, length, work, left, right))))
        leaf.edge(stage(write_set, v(below), child))
        leaf.edge(g.assign(done, c(1)))
        leaf.edge(g.assign(descending, c(0)))
        routing.edge(copy(child, c(0), page, c(0), c(PAGE_SIZE)))
        routing.edge(g.assign(current, v(below)))
        loop.edge(g.assign(depth, add(v(depth), c(1))))
        return v(inserted)

    g.export(3, (WS, BITMAP, ROOT, KEY, "Buffer holding the value.", "Value start offset.",
                 "Value length in bytes, at most 1024.", PAGE, "Page buffer for the child being visited.",
                 "Page buffer for a right half or compacted leaf.", "Page buffer for a left half or empty map.",
                 ALLOCATION[0], "Page buffer for record assembly and allocation checks.", *ALLOCATION[2:]),
             "Stage an insert or replacement, splitting full nodes; on error the write set must be discarded.",
             put_body, "1 for a new key, 0 for a replacement.")

    def child_at(page, index):
        return field(page, add(entry_offset(index), c(8)))

    def note_body(s, args):
        freed, page_id = g.values(args, 0, 1)
        count = s.declare(field(freed, c(0)), "Pages already listed.")
        s.edge(call(9, 15, freed, add(c(8), g.binary("multiply", v(count), c(8))), page_id))
        s.edge(call(9, 15, freed, c(0), add(v(count), c(1))))
        return c(0)

    note_fn = g.helper((FREED, "Page number leaving the tree."), "Add a page to the list of freed pages.",
                       note_body, "Always 0.")

    def prune_body(s, args):
        write_set, root, key, page, freed = g.values(args, *range(5))
        anchor = s.declare(c(0), "Lowest routing page with another child beside the empty leaf.")
        anchor_index = s.declare(c(0), "Entry of the anchor leading to the empty leaf.")
        current = s.declare(root, "Page currently held in the buffer.")
        s.edge(read(write_set, root, page))
        walk = s.loop(g.eq(is_leaf(page), c(0)))
        index = walk.declare(g.call(*index_fn, (page, key)), "Routing entry covering the key.")
        shared, _ = walk.when(g.less(c(1), call(14, 2, page)))
        shared.edge(g.assign(anchor, v(current)))
        shared.edge(g.assign(anchor_index, v(index)))
        walk.edge(g.assign(current, child_at(page, v(index))))
        walk.edge(read(write_set, v(current), page))
        removed = s.declare(c(0), "Next page of the chain that leaves the tree.")
        # A routing root always has two or more children, so such a page exists.
        s.require(g.less(c(0), v(anchor)), "binary_format_exception")
        s.edge(read(write_set, v(anchor), page))
        later, first = s.when(g.less(c(0), v(anchor_index)))
        later.edge(g.assign(removed, call(14, 7, page, sub(v(anchor_index), c(1)))))
        # The first entry has no left neighbor: merge the second into it, then take over its child.
        second = first.declare(child_at(page, c(1)), "Child that takes over the first range.")
        first.edge(call(14, 7, page, c(0)))
        first.edge(g.assign(removed, call(14, 8, page, c(0), v(second))))
        s.edge(stage(write_set, v(anchor), page))
        walking = s.declare(c(1), "Cleared after listing the leaf.")
        chain = s.loop(v(walking))
        chain.edge(g.call(*note_fn, (freed, v(removed))))
        chain.edge(read(write_set, v(removed), page))
        last, inner = chain.when(is_leaf(page))
        last.edge(g.assign(walking, c(0)))
        inner.edge(g.assign(removed, child_at(page, c(0))))
        s.edge(read(write_set, root, page))
        shrinking = s.declare(c(1), "Cleared once the root is a leaf or has several children.")
        collapse = s.loop(v(shrinking))
        leaf, routing = collapse.when(is_leaf(page))
        leaf.edge(g.assign(shrinking, c(0)))
        single, several = routing.when(g.eq(call(14, 2, page), c(1)))
        child = single.declare(child_at(page, c(0)), "Only child, whose content moves into the root.")
        single.edge(g.call(*note_fn, (freed, v(child))))
        single.edge(read(write_set, v(child), page))
        single.edge(stage(write_set, root, page))
        several.edge(g.assign(shrinking, c(0)))
        return c(0)

    prune_fn = g.helper((WS, ROOT, KEY, PAGE, FREED), "Unlink the empty leaf covering a key and shorten the tree.",
                        prune_body, "Always 0.")

    def delete_body(s, args):
        write_set, root, key, page, scratch, freed = g.values(args, *range(6))
        s.edge(call(9, 15, freed, c(0), c(0)))
        leaf = s.declare(g.call(*locate_fn, (write_set, root, key, page, scratch)), "Leaf covering the key.")
        removed = s.declare(c(0), "Set to 1 when the key existed.")
        present, _ = s.when(at_most(c(0), call(13, 2, page, key)))
        present.edge(call(13, 6, page, key))
        present.edge(stage(write_set, v(leaf), page))
        present.edge(g.assign(removed, c(1)))
        emptied, _ = present.when(g.eq(call(13, 1, page), c(0)))
        below, _ = emptied.when(g.eq(g.eq(v(leaf), root), c(0)))
        below.edge(g.call(*prune_fn, (write_set, root, key, page, freed)))
        return v(removed)

    g.export(4, (WS, ROOT, KEY, PAGE, SCRATCH, FREED),
             "Stage removal of a key, unlinking an emptied leaf; the caller must release the listed pages.",
             delete_body, "1 when the key was removed, 0 when absent.")

    def next_body(s, args):
        write_set, root, bound, page, scratch = g.values(args, *range(5))
        s.require(at_most(c(0), bound), "numeric_range_exception")
        lower = s.declare(bound, "Every key at or below this has been excluded.")
        found = s.declare(c(0), "Smallest key above the bound, or zero.")
        searching = s.declare(g.less(bound, c(MAX_KEY)), "Cleared once a key or the end is reached.")
        loop = s.loop(v(searching))
        loop.edge(g.call(*locate_fn, (write_set, root, add(v(lower), c(1)), page, scratch)))
        key = loop.declare(next_leaf_key(page, v(lower)), "First later key in this leaf.")
        hit, miss = loop.when(g.less(c(0), v(key)))
        hit.edge(g.assign(found, v(key)))
        hit.edge(g.assign(searching, c(0)))
        miss.edge(g.assign(lower, field(scratch, c(0))))
        miss.edge(g.assign(searching, g.less(v(lower), c(MAX_KEY))))
        return v(found)

    g.export(5, (WS, ROOT, "Exclusive lower bound, zero or positive.", PAGE, SCRATCH),
             "Return the smallest key above a bound; the leaf holding it stays in the page buffer.", next_body,
             "The key, or 0 when there is none.")

    def verify_body(s, args):
        write_set, root, page, scratch = g.values(args, *range(4))
        lower = s.declare(c(0), "Exclusive lower key of the next leaf.")
        total = s.declare(c(0), "Count the keys in visited leaves.")
        searching = s.declare(c(1), "Cleared after the last leaf.")
        loop = s.loop(v(searching))
        loop.edge(g.call(*locate_fn, (write_set, root, add(v(lower), c(1)), page, scratch)))
        upper = loop.declare(field(scratch, c(0)), "Inclusive upper key of this leaf.")
        loop.require(g.less(v(lower), v(upper)), "binary_format_exception")
        count = loop.declare(call(13, 1, page), "Keys in this leaf.")
        filled, _ = loop.when(g.less(c(0), v(count)))
        filled.require(g.less(v(lower), next_leaf_key(page, c(0))), "binary_format_exception")
        filled.require(at_most(call(13, 9, page, c(MAX_KEY)), v(upper)), "binary_format_exception")
        filled.edge(g.assign(total, add(v(total), v(count))))
        loop.edge(g.assign(lower, v(upper)))
        loop.edge(g.assign(searching, g.less(v(upper), c(MAX_KEY))))
        return v(total)

    g.export(6, (WS, ROOT, PAGE, SCRATCH), "Check every leaf against its key range and count the keys.",
             verify_body, "Total number of keys.")

    def scan_body(s, args):
        write_set, root, bound, page, scratch, output = g.values(args, *range(6))
        s.require(at_most(c(0), bound), "numeric_range_exception")
        lower = s.declare(bound, "Every key at or below this has been listed or excluded.")
        count = s.declare(c(0), "Entries written to the output.")
        position = s.declare(c(0), "Output byte offset of the next entry.")
        searching = s.declare(g.less(bound, c(MAX_KEY)), "Cleared once a leaf yields entries or none remain.")
        loop = s.loop(v(searching))
        loop.edge(g.call(*locate_fn, (write_set, root, add(v(lower), c(1)), page, scratch)))
        key = loop.declare(next_leaf_key(page, v(lower)), "Visit the later keys of this leaf in order.")
        entries = loop.loop(g.less(c(0), v(key)))
        length = entries.declare(call(13, 4, page, v(key), output, add(v(position), c(16))),
                                 "Value length, copied after the entry's key and length.")
        entries.edge(call(9, 15, output, v(position), v(key)))
        entries.edge(call(9, 15, output, add(v(position), c(8)), v(length)))
        entries.edge(g.assign(position, add(v(position), add(c(16), v(length)))))
        entries.edge(g.assign(count, add(v(count), c(1))))
        entries.edge(g.assign(key, next_leaf_key(page, v(key))))
        found, empty = loop.when(g.less(c(0), v(count)))
        found.edge(g.assign(searching, c(0)))
        empty.edge(g.assign(lower, field(scratch, c(0))))
        empty.edge(g.assign(searching, g.less(v(lower), c(MAX_KEY))))
        return v(count)

    g.export(7, (WS, ROOT, "Exclusive lower bound, zero or positive.", PAGE, SCRATCH,
                 "Page-sized buffer receiving, per entry, int64 key, int64 length and the value bytes."),
             "Copy every entry above a bound from the next leaf that has one.", scan_body,
             "Number of entries copied, or 0 when there is none.")

    document = g.document()
    document["metadata"][0]["library_id"] = LIBRARY_ID
    return document


if __name__ == "__main__":
    print_document(build())
