"""Generate fixed-file, multi-bitmap staging operations.

All calls require an exclusively locked, stable file/cache and a stable, complete
descriptor sequence. Verification protects bitmap pages, not other metadata or
references. Releasing requires the caller to prove that no live or staged
reference needs the page and that it is not otherwise reserved. A released
page must not have a staged image; remove it explicitly only when safe.

Byte handles (including the cache and write set) must all be distinct. The
numeric vector uses a separate registry. Scratch, vector and cache state may
change on failure; sequence, input image and file do not. Operations 1-3 also
preserve the write set on failure; operations 4-8 require a disposable private
write set. This is staging only, not a commit, resize, persistent directory or ownership proof.
The caller must keep every handle live and prohibit concurrent changes to the
file, cache, sequence, write set and workspaces, using a correctly refreshed
cache for the exclusively locked file. The allocation map must be authoritative:
verification cannot establish that an ordinary page marked free is unreferenced
or unreserved. The caller must ensure this before claiming it as well.

1: claim(write_set, sequence, descriptor, vector, verify_page, page_id,
          image, bitmap, target, indexes16, images8192) -> page_id
2: find_claim(write_set, sequence, descriptor, vector, verify_page,
               image, bitmap, target, indexes16, images8192) -> page_id or 0
3: release(write_set, sequence, descriptor, vector, verify_page, page_id,
            bitmap, target, indexes8, images4096) -> newly staged count
4: find_claim_many(write_set, sequence, descriptor, vector, verify_page,
                   image, bitmap, target, indexes16, images8192, output, max_staged)
   -> number selected
5: claim_many(write_set, sequence, descriptor, vector, verify_page,
              image, bitmap, target, indexes16, images8192, page_ids) -> count
6: retire_many(write_set, sequence, descriptor, vector, verify_page,
               bitmap, target, indexes8, images4096, page_ids) -> count
7: retire_vector(write_set, sequence, descriptor, vector, verify_page,
                 bitmap, target, indexes8, images4096, page_ids_vector) -> count
8: find_claim_many_scoped(write_set, sequence, output, max_staged) -> number selected
9: plan_free_pages(write_set, sequence, output, max_staged) -> number selected

Find-claim selects the lowest free page, but fails rather than skipping it if
it already has a staged image. All page and index buffers have exact sizes.
Operations 4-8 modify their supplied write set incrementally; use a
private write set and discard it on failure or short selection. Operation 4's
output must also be discarded in these cases. Operations 6 and 7 remove staged
page images before releasing those pages: the caller must retire all references.
"""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_bitmap_range_descriptor import SIZE
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document


def build():
    g = Graph()
    imports = {}
    for library, operation, count, source, version in (
        (6, 15, 5, 1, 7), (7, 2, 1, 0, None), (7, 3, 2, 0, None),
        (9, 14, 2, 0, None), (9, 15, 3, 0, None),
        (18, 3, 1, 0, None), (18, 4, 3, 0, None), (18, 6, 2, 0, None),
        (18, 9, 1, 0, None), (18, 12, 3, 0, None),
        (25, 2, 1, 0, None), (25, 3, 2, 0, None), (25, 4, 2, 0, None),
        (26, 1, 7, 0, None), (60, 5, 1, 0, None),
        (61, 2, 4, 0, None), (62, 2, 5, 0, None),
    ):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call library {library} operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library,
                          "external_id": operation, "source": source, "bundle_version": version})
        imports[library, operation] = function, definitions

    def c(number):
        return g.constant(number)

    def a(args, position):
        return g.argument_value(args[position])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def eq(left, right):
        return op("equal", left, right)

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
            variable = g.declare(self.block, self.position, expression, intention)
            self.position += 1
            return variable

        def require(self, condition, state, exception="bounds_exception"):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, yes, no))

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def copy_record(s, args, index):
        s.edge(call(6, 15, a(args, 1), op("multiply", index, c(SIZE)),
                    a(args, 2), c(0), c(SIZE)))

    def prepare(s, args, sizes):
        state = s.declare(c(0), "Check all byte-buffer aliases before modifying scratch.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 2), a(args, 4),
                   *(a(args, i) for i in sizes))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index, size in sizes.items():
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        count = s.declare(call(62, 2, *(a(args, i) for i in range(5))),
                          "Verify complete staged coverage and every bitmap owner.")
        return state, count

    def protect(s, args, count, page, state):
        cursor = s.declare(c(0), "Reject every bitmap page, including cross-range owners.")
        scan = s.loop(op("less", v(cursor), v(count)))
        copy_record(scan, args, v(cursor))
        scan.require(eq(eq(call(60, 5, a(args, 2)), page), c(0)), state)
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))

    def locate(s, args, state):
        index = s.declare(call(61, 2, a(args, 1), a(args, 2), a(args, 3), a(args, 5)),
                          "Locate the target in the checked sequence.")
        s.require(op("less", c(-1), v(index)), state)
        copy_record(s, args, v(index))
        return s.declare(call(60, 5, a(args, 2)), "Read the owner's bitmap ID.")

    def explicit(block, args, release):
        s = Steps(block)
        sizes = ({6: PAGE_SIZE, 7: PAGE_SIZE, 8: 8, 9: PAGE_SIZE} if release else
                 {6: PAGE_SIZE, 7: PAGE_SIZE, 8: PAGE_SIZE, 9: 16, 10: 2 * PAGE_SIZE})
        state, count = prepare(s, args, sizes)
        protect(s, args, count, a(args, 5), state)
        bitmap_id = locate(s, args, state)
        bitmap, target, indexes, images = (6, 7, 8, 9) if release else (7, 8, 9, 10)
        s.require(eq(call(18, 4, a(args, 0), a(args, 5), a(args, target)), c(0)), state)
        s.edge(call(18, 4, a(args, 0), v(bitmap_id), a(args, bitmap)))
        s.edge(call(25, 4 if release else 3, a(args, bitmap), a(args, 5)))
        if release:
            s.edge(call(9, 15, a(args, indexes), c(0), v(bitmap_id)))
            s.edge(call(6, 15, a(args, bitmap), c(0), a(args, images), c(0), c(PAGE_SIZE)))
        else:
            before, after = s.branch(op("less", v(bitmap_id), a(args, 5)))
            for branch, first, second, first_image, second_image in (
                (before, v(bitmap_id), a(args, 5), a(args, bitmap), a(args, 6)),
                (after, a(args, 5), v(bitmap_id), a(args, 6), a(args, bitmap)),
            ):
                branch.edge(call(9, 15, a(args, indexes), c(0), first))
                branch.edge(call(9, 15, a(args, indexes), c(8), second))
                branch.edge(call(6, 15, first_image, c(0), a(args, images), c(0), c(PAGE_SIZE)))
                branch.edge(call(6, 15, second_image, c(0), a(args, images), c(PAGE_SIZE), c(PAGE_SIZE)))
        result = s.declare(call(18, 12, a(args, 0), a(args, indexes), a(args, images)),
                           "Publish the ordered batch atomically.")
        return (v(result) if release else a(args, 5)), s.position

    contract = (
        " Fixed-size file; caller supplies stable sequence, live distinct byte buffers and vector, "
        "active write set and correctly refreshed exclusively locked cache. Verify the complete "
        "staged bitmap view and all bitmap-page allocations, not ordinary-page ownership or "
        "references. Caller must ensure claimed pages are genuinely free and unreserved, and "
        "released pages have no live or staged references and are not reserved. Never release "
        "a bitmap page; neither claim nor release accepts a target with a staged image. "
        "No resize or commit. Sequence, input "
        "image, write set and file are unchanged on failure; scratch, vector and cache may change."
    )
    claim_function, claim_args = g.function(1, ("int64",) * 11, "int64",
               "Claim(write_set, sequence, descriptor32, vector, verify_page4096, page_id, "
               "image4096, bitmap4096, target4096, indexes16, images8192) returns page_id."
               + contract,
               lambda block, args: explicit(block, args, False))

    def find_claim(block, args):
        s = Steps(block)
        _, count = prepare(s, args, {5: PAGE_SIZE, 6: PAGE_SIZE, 7: PAGE_SIZE,
                                    8: 16, 9: 2 * PAGE_SIZE})
        index = s.declare(c(0), "Visit ranges in physical order.")
        result = s.declare(c(0), "Return zero when every range is full.")
        scan = s.loop(op("multiply", op("less", v(index), v(count)), eq(v(result), c(0))))
        copy_record(scan, args, v(index))
        bitmap = scan.declare(call(60, 5, a(args, 2)), "Read this range's bitmap ID.")
        scan.edge(call(18, 4, a(args, 0), v(bitmap), a(args, 6)))
        free = scan.declare(call(25, 2, a(args, 6)), "Count free pages in the staged view.")
        found, _ = scan.branch(op("less", c(0), v(free)))
        found.edge(g.assign(result, call(26, 1, a(args, 0), v(bitmap),
                                         *(a(args, i) for i in range(5, 10)))))
        scan.edge(g.assign(index, op("add", v(index), c(1))))
        return v(result), s.position

    find_function, find_args = g.function(2, ("int64",) * 10, "int64",
               "Find_claim(write_set, sequence, descriptor32, vector, verify_page4096, image4096, "
               "bitmap4096, target4096, indexes16, images8192) returns the lowest free page, "
               "or zero if full. A staged image at that page causes failure rather than a skip."
               + contract, find_claim)
    release_function, release_args = g.function(3, ("int64",) * 10, "int64",
               "Release(write_set, sequence, descriptor32, vector, verify_page4096, page_id, "
               "bitmap4096, target4096, indexes8, images4096) returns newly staged page count."
               + contract,
               lambda block, args: explicit(block, args, True))

    def find_claim_many(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the output before modifying the private write set.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        for index in (0, 1, 2, 4, 5, 6, 7, 8, 9):
            s.require(eq(eq(a(args, 10), a(args, index)), c(0)), state)
        s.require(eq(eq(a(args, 10), v(cache)), c(0)), state)
        s.require(eq(op("less", a(args, 11), c(0)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 10)), "Measure the page-ID output buffer.")
        s.require(eq(op("remainder", v(length), c(8)), c(0)), state)
        s.require(eq(op("less", a(args, 11), call(18, 3, a(args, 0))), c(0)), state)
        prepare(s, args, {5: PAGE_SIZE, 6: PAGE_SIZE, 7: PAGE_SIZE, 8: 16, 9: 2 * PAGE_SIZE})
        count = s.declare(op("divide", v(length), c(8)), "Count the requested page IDs.")
        selected = s.declare(c(0), "Count pages selected in the private write set.")
        available = s.declare(c(1), "Stop when no free page remains.")
        loop = s.loop(op("multiply", op("less", v(selected), v(count)), v(available)))
        page = loop.declare(g.call(find_function, find_args, tuple(a(args, i) for i in range(10))),
                            "Claim the next lowest free page in the private write set.")
        found, exhausted = loop.branch(op("less", c(0), v(page)))
        found.require(eq(op("less", a(args, 11), call(18, 3, a(args, 0))), c(0)), state)
        found.edge(call(9, 15, a(args, 10), op("multiply", v(selected), c(8)), v(page)))
        found.edge(g.assign(selected, op("add", v(selected), c(1))))
        exhausted.edge(g.assign(available, c(0)))
        return v(selected), s.position

    find_many_function, find_many_args = g.function(4, ("int64",) * 12, "int64",
               "Find and claim as many lowest free pages as fit the packed output in a private write set. "
               "The return count may be short if no free pages remain. The write set and output can "
               "change on failure or short selection; discard both. The caller must validate ownership, "
               "hold the exclusive stable view, and provide distinct live byte buffers including cache.",
               find_claim_many,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.",
                                     "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct 4096-byte image for each claimed page.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 16-byte index batch scratch buffer.",
                                     "Distinct 8192-byte image batch scratch buffer.",
                                     "Distinct packed 8-byte page-ID output buffer; length sets requested count.",
                                     "Nonnegative maximum staged-page count."),
               result_intention="Number selected, possibly less than requested when free pages run out.",
               return_argument_intention="Number of selected page IDs.")

    def claim_many(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the packed page IDs before modifying the private write set.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        for index in (0, 1, 2, 4, 5, 6, 7, 8, 9):
            s.require(eq(eq(a(args, 10), a(args, index)), c(0)), state)
        s.require(eq(eq(a(args, 10), v(cache)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 10)), "Measure the packed page-ID input.")
        s.require(eq(op("remainder", v(length), c(8)), c(0)), state)
        prepare(s, args, {5: PAGE_SIZE, 6: PAGE_SIZE, 7: PAGE_SIZE, 8: 16, 9: 2 * PAGE_SIZE})
        count = s.declare(op("divide", v(length), c(8)), "Count the requested page IDs.")
        selected = s.declare(c(0), "Count page IDs claimed in the private write set.")
        loop = s.loop(op("less", v(selected), v(count)))
        page = loop.declare(call(9, 14, a(args, 10), op("multiply", v(selected), c(8))),
                            "Read the next page ID.")
        loop.edge(g.call(claim_function, claim_args, tuple(
            [*(a(args, index) for index in range(5)), v(page), *(a(args, index) for index in range(5, 10))])))
        loop.edge(g.assign(selected, op("add", v(selected), c(1))))
        return v(selected), s.position

    g.function(5, ("int64",) * 11, "int64",
               "Claim each packed page ID in a disposable private write set. The caller must validate "
               "ownership and hold the exclusive stable view. Discard the private write set on failure.",
               claim_many,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.",
                                     "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct 4096-byte image for each claimed page.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 16-byte index batch scratch buffer.",
                                     "Distinct 8192-byte image batch scratch buffer.",
                                     "Distinct packed 8-byte little-endian page IDs."),
               result_intention="Number of claimed page IDs.",
               return_argument_intention="Number of page IDs claimed.")

    def retire_many(block, args, vector_input=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the page-ID input before modifying the private write set.")
        if vector_input:
            s.require(eq(eq(a(args, 9), a(args, 3)), c(0)), state)
            count = s.declare(call(7, 2, a(args, 9)), "Count page IDs in the distinct input vector.")
        else:
            cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
            for index in (0, 1, 2, 4, 5, 6, 7, 8):
                s.require(eq(eq(a(args, 9), a(args, index)), c(0)), state)
            s.require(eq(eq(a(args, 9), v(cache)), c(0)), state)
            length = s.declare(g.native_call(6, 11, a(args, 9)), "Measure the packed page-ID input.")
            s.require(eq(op("remainder", v(length), c(8)), c(0)), state)
            count = s.declare(op("divide", v(length), c(8)), "Count the retired page IDs.")
        prepare(s, args, {5: PAGE_SIZE, 6: PAGE_SIZE, 7: 8, 8: PAGE_SIZE})
        retired = s.declare(c(0), "Count page IDs released in the private write set.")
        loop = s.loop(op("less", v(retired), v(count)))
        page = loop.declare(call(7, 3, a(args, 9), v(retired)) if vector_input else
                            call(9, 14, a(args, 9), op("multiply", v(retired), c(8))),
                            "Read the next retired page ID.")
        loop.edge(call(18, 6, a(args, 0), v(page)))
        loop.edge(g.call(release_function, release_args, tuple(
            [*(a(args, index) for index in range(5)), v(page), *(a(args, index) for index in range(5, 9))])))
        loop.edge(g.assign(retired, op("add", v(retired), c(1))))
        return v(retired), s.position

    g.function(6, ("int64",) * 10, "int64",
               "Remove staged images and release packed page IDs in a disposable private write set. "
               "The caller must retire all references and validate ownership under the exclusive stable view. "
               "Discard the private write set on failure.",
               retire_many,
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.",
                                     "Numeric vector for bitmap IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 8-byte index batch scratch buffer.",
                                     "Distinct 4096-byte image batch scratch buffer.",
                                     "Distinct packed 8-byte little-endian retired page IDs."),
               result_intention="Number of retired page IDs.",
               return_argument_intention="Number of page IDs retired.")

    g.function(7, ("int64",) * 10, "int64",
               "Remove staged images and release vector page IDs in a disposable private write set. "
               "The caller must retire all references and validate ownership under the exclusive stable view. "
               "Discard the private write set on failure.",
               lambda block, args: retire_many(block, args, True),
               parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                                     "Complete stable bitmap descriptor sequence.",
                                     "Distinct 32-byte descriptor scratch buffer.",
                                     "Numeric vector for bitmap IDs, distinct from page IDs.",
                                     "Distinct 4096-byte verification scratch buffer.",
                                     "Distinct 4096-byte bitmap scratch buffer.",
                                     "Distinct 4096-byte target scratch buffer.",
                                     "Distinct 8-byte index batch scratch buffer.",
                                     "Distinct 4096-byte image batch scratch buffer.",
                                     "Distinct numeric vector of retired page IDs."),
               result_intention="Number of retired page IDs.",
               return_argument_intention="Number of page IDs retired.")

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
    for operation in (1, 10):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call library 7 operation {operation}.")
        prototype, definitions = g.prototype(("int64",), "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 7,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[7, operation] = function, definitions

    def find_claim_many_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller-owned buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 2))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(op("less", a(args, 3), c(0)), c(0)), state)
        sequence_length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure the bitmap descriptors.")
        s.require(eq(op("remainder", v(sequence_length), c(SIZE)), c(0)), state)
        output_length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the packed page-ID output.")
        s.require(eq(op("remainder", v(output_length), c(8)), c(0)), state)
        selected = s.declare(c(0), "Return the number selected by the staging primitive.")
        vector = s.declare(call(7, 1, op("divide", v(sequence_length), c(SIZE))),
                           "Allocate the bitmap-owner vector.")
        body, release_vector = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))

        def allocate(steps, depth, scratch):
            sizes = (SIZE, PAGE_SIZE, PAGE_SIZE, PAGE_SIZE, PAGE_SIZE, 16, 2 * PAGE_SIZE)
            if depth == len(sizes):
                descriptor, verify, image, bitmap, target, indexes, images = scratch
                steps.edge(g.native_call(6, 14, image, c(0), c(PAGE_SIZE), c(0)))
                steps.edge(g.assign(selected, g.call(find_many_function, find_many_args,
                    (a(args, 0), a(args, 1), descriptor, v(vector), verify, image,
                     bitmap, target, indexes, images, a(args, 2), a(args, 3)))))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[depth])),
                                   f"Allocate free-page planning workspace {depth + 1}.")
            work, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(work, depth + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (work.block, cleanup.block)))

        allocate(body, 0, ())
        release_vector.edge(call(7, 10, v(vector)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_vector.block)))
        return v(selected), s.position

    scoped_find_function, scoped_find_args = g.function(8, ("int64",) * 4, "int64",
               "Select and claim lowest free pages with internally scoped workspaces.",
               find_claim_many_scoped,
               parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                     "Distinct complete stable bitmap descriptor sequence.",
                                     "Distinct packed eight-byte page-ID output; length sets requested count.",
                                     "Nonnegative maximum staged-page count."),
               result_intention="Number selected, possibly short when free pages run out. Caller validates ownership "
                                "and reservations and keeps the view stable. The private write set and output may "
                                "change on failure or short selection and must then be discarded. No commit or resize.",
               return_argument_intention="Number of selected page IDs.")

    def plan_free_pages(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller-owned buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 2))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(op("less", a(args, 3), c(0)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the active write set.")
        private = s.declare(g.native_call(6, 10, v(length)), "Allocate the disposable write-set copy.")
        selected = s.declare(c(0), "Return the number selected on the private copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(6, 15, a(args, 0), c(0), v(private), c(0), v(length)))
        body.edge(g.assign(selected, g.call(scoped_find_function, scoped_find_args,
                                            (v(private), a(args, 1), a(args, 2), a(args, 3)))))
        cleanup.edge(g.native_call(6, 17, v(private)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(selected), s.position

    g.function(9, ("int64",) * 4, "int64", "Plan lowest free pages without changing the source write set.",
               plan_free_pages,
               parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                                     "Distinct complete stable bitmap descriptor sequence.",
                                     "Distinct packed eight-byte page-ID output; length sets requested count.",
                                     "Nonnegative maximum staged-page count."),
               result_intention="Number selected, possibly short when free pages run out. Caller validates ownership "
                                "and reservations and keeps the view stable through actual claims. The source write "
                                "set and file are unchanged; output may change on failure or short selection and "
                                "must then be discarded. Planning does not reserve pages, commit or resize.",
               return_argument_intention="Number of selected page IDs.")
    document = g.document()
    document["metadata"][0]["library_id"] = 64
    return document


if __name__ == "__main__":
    print_document(build())
