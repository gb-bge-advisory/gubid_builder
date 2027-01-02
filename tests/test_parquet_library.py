"""The Parquet library shipped in libraries/parquet.gub.

The files in tests/parquet/ were written by pyarrow, so reading them checks the
library against another implementation without needing pyarrow here.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.test_c_bindings import AR, CC, ROOT, ProgramFailed, Workspace, committed
from tests.test_gubid_link import build_gubid

CLIENT = """program
use "out/compiled-data/parquet.library.json"
    import write = 1 (_, _) -> _
    import read = 2 (_) -> _

fn main  # Read files written elsewhere, then write one and read it back.
    out int64  # Status.
    print(read("snappy_dictionary.parquet"))
    print(read("gzip_pages_v2.parquet"))
    print(add(int_to_text(write("own.parquet", "name\\tcount\\tratio\\tcode\\nfoo\\t3\\t0.5\\t007\\n\\t\\t-2\\t\\n")), "\\n"))
    print(read("own.parquet"))
    try:
        print(read("nested.parquet"))
    catch exception:
        print("refused\\n")
    return 0

entry main
"""

TABLE = [
    "city\tcount\tratio\tok\tday\tat\tprice\tsmall",
    "Paris\t1\t0.5\ttrue\t2024-02-29\t2024-01-02 03:04:05\t-0.05\t1.5",
    "Paris\t-2\t\tfalse\t1969-12-31\t\t12.30\t2.0",
    "Lyon\t\t-2.25\t\t\t1969-12-31 23:59:59.500000\t\t",
    "\t9000000000\t1e+30\ttrue\t2000-03-01\t2000-01-01 00:00:00\t0.00\t-0.25",
    "Paris\t5\t0.1\ttrue\t1900-01-01\t2000-01-01 00:00:00\t1.00\t0.0",
    "Lyon\t6\t3.0\tfalse\t2100-12-31\t2000-01-01 00:00:00\t1.00\t65536.0",
]


@unittest.skipUnless(CC and AR, "C toolchain required")
class ParquetLibraryTests(unittest.TestCase):
    def test_reads_other_files_and_writes_its_own(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            for fixture in (ROOT / "tests" / "parquet").glob("*.parquet"):
                shutil.copy(fixture, directory)
            compress = workspace.library("compress", committed("compress"))
            workspace.gubid("store-init", "parquet")
            workspace.apply("parquet", committed("parquet"))
            workspace.gubid("library-build", "parquet", "--name", "parquet", "--output", "out",
                            "--library", compress)
            workspace.gubid("store-init", "client")
            workspace.apply("client", CLIENT)
            output = workspace.run_program("client", ["out/compiled-data/parquet.library.json", compress])
            # A missing value is an empty cell; codes with leading zeros stay text.
            own = ["name\tcount\tratio\tcode", "foo\t3\t0.5\t007", "\t\t-2.0\t"]
            self.assertEqual(output.splitlines(), [*TABLE, *TABLE, "2", *own, "refused"])


if __name__ == "__main__":
    unittest.main()
