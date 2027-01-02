import os
import random
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from tests.test_c_bindings import AR, CC, Workspace, committed
from tests.test_gubid_link import build_gubid

ZIP_CLIENT = """program
use "out/compiled-data/compress.library.json"
    import unzlib = 2 (_) -> _
    import zlib = 3 (_) -> _

fn main  # Compress and expand in.raw; expand a stream made elsewhere.
    out int64  # Status.
    let packed: bytes = zlib(read_file("in.raw"))  # Compressed.
    replace_file("in.z", packed)
    replace_file("back.bin", unzlib(packed))
    replace_file("other.bin", unzlib(read_file("other.z")))
    return 0

entry main
"""

PDF_CLIENT = """program
use "out/compiled-data/pdf.library.json"
    import new_document = 1 (_, _) -> document: record
    import add_page = 2 (document) -> _
    import draw_text = 3 (document, _, _, _, _, _, _) -> _
    import text_width = 4 (_, _, _) -> _
    import paragraph = 5 (document, _, _, _, _, _, _, _) -> _
    import table_row = 8 (document, _, _, widths: list, cells: list, _, _) -> _
    import image = 9 (document, _, _, _, _, _) -> _
    import save = 10 (document, _) -> _

fn main  # Write a two page document and print measures.
    out int64  # Status.
    let doc: document = new_document(595, 842)  # A4.
    draw_text(doc, 50, 40, "Été (100 €) \\\\ ☺", 18, 1, 16711680)
    let below: int64 = paragraph(doc, 50, 80, 100, "one two three four five six seven\\nend", 10, 0, 0)  # Next y.
    let widths: widths = new widths()  # Columns.
    widths.push(widths, 80)
    let cells: cells = new cells()  # Cells.
    cells.push(cells, "cell")
    let after: int64 = table_row(doc, 50, below, widths, cells, 10, 0)  # Next y.
    add_page(doc)
    image(doc, 10, 10, 0, 0, "alpha.png")
    save(doc, "out.pdf")
    print(add(int_to_text(below), " "))
    print(add(int_to_text(after), " "))
    print(int_to_text(text_width("abc", 1000, 0)))
    return 0

entry main
"""


def png(width, height, pixels):
    """An RGBA PNG whose rows use every filter type."""
    stride = width * 4
    rows = [pixels[y * stride:(y + 1) * stride] for y in range(height)]
    data = bytearray()
    previous = bytes(stride)
    for y, row in enumerate(rows):
        kind = y % 5
        data.append(kind)
        for i, value in enumerate(row):
            left = row[i - 4] if i >= 4 else 0
            above = previous[i]
            corner = previous[i - 4] if i >= 4 else 0
            estimate = left + above - corner
            paeth = min((abs(estimate - left), 0, left), (abs(estimate - above), 1, above),
                        (abs(estimate - corner), 2, corner))[2]
            guess = (0, left, above, (left + above) // 2, paeth)[kind]
            data.append((value - guess) & 255)
        previous = row

    def chunk(name, body):
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(data))) + chunk(b"IEND", b"")


class CompressionAndPdfTests(unittest.TestCase):
    def workspace(self, directory):
        workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
        workspace.library("compress", committed("compress"))
        return workspace

    def test_zlib_agrees_with_python_both_ways(self):
        random.seed(3)
        data = b"GUBID " * 3000 + bytes(random.randrange(256) for _ in range(3000)) + bytes(70000)
        with tempfile.TemporaryDirectory() as directory:
            workspace = self.workspace(directory)
            workspace.gubid("store-init", "client")
            workspace.apply("client", ZIP_CLIENT)
            Path(directory, "in.raw").write_bytes(data)
            Path(directory, "other.z").write_bytes(zlib.compress(data, 9))
            workspace.run_program("client", ["out/compiled-data/compress.library.json"])
            packed = Path(directory, "in.z").read_bytes()
            self.assertEqual(zlib.decompress(packed), data)
            self.assertLess(len(packed), len(data) // 2)
            self.assertEqual(Path(directory, "back.bin").read_bytes(), data)
            self.assertEqual(Path(directory, "other.bin").read_bytes(), data)

    def test_pdf_text_layout_and_transparent_picture(self):
        random.seed(4)
        width, height = 13, 11
        pixels = bytes(random.randrange(256) for _ in range(width * height * 4))
        with tempfile.TemporaryDirectory() as directory:
            workspace = self.workspace(directory)
            workspace.gubid("store-init", "pdf")
            workspace.apply("pdf", committed("pdf"))
            workspace.gubid("library-build", "pdf", "--name", "pdf", "--output", "out",
                            "--library", "out/compiled-data/compress.library.json")
            workspace.gubid("store-init", "client")
            workspace.apply("client", PDF_CLIENT)
            Path(directory, "alpha.png").write_bytes(png(width, height, pixels))
            output = workspace.run_program("client", ["out/compiled-data/compress.library.json",
                                                      "out/compiled-data/pdf.library.json"])
            data = Path(directory, "out.pdf").read_bytes()
        below, after, measured = map(int, output.split())
        self.assertEqual(measured, 556 + 556 + 500)
        self.assertEqual((below - 80) % 12, 0)
        self.assertGreaterEqual(below, 80 + 3 * 12)
        self.assertEqual(after, below + 12 + 8)
        self.assertTrue(data.startswith(b"%PDF-1.4"))
        start = int(data.rsplit(b"startxref\n", 1)[1].split()[0])
        lines = data[start:].split(b"\n")
        self.assertEqual(lines[0], b"xref")
        count = int(lines[1].split()[1])
        for number in range(1, count):
            offset = int(lines[2 + number].split()[0])
            self.assertTrue(data[offset:].startswith(b"%d 0 obj" % number), number)
        self.assertIn(b"(\xc9t\xe9 \\(100 \x80\\) \\\\ ?) Tj", data)
        streams = {}
        for part in data.split(b" 0 obj\n")[1:]:
            if b"/Subtype /Image" in part:
                head, body = part.split(b">>\nstream\n", 1)
                gray = b"/DeviceGray" in head
                streams[gray] = zlib.decompress(body.split(b"\nendstream", 1)[0])
        self.assertEqual(streams[True], pixels[3::4])
        self.assertEqual(streams[False], bytes(v for i, v in enumerate(pixels) if i % 4 != 3))


if __name__ == "__main__":
    unittest.main()
