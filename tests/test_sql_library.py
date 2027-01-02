"""The SQLite library shipped in libraries/sql.gub."""
import tempfile
import unittest
from pathlib import Path

from tests.test_c_bindings import AR, CC, Workspace, committed, headers_present
from tests.test_gubid_link import build_gubid

CLIENT = """program
use "out/compiled-data/sql.library.json"
    import open = 1 (_) -> _
    import close = 2 (_) -> _
    import error = 3 (_) -> _
    import execute = 4 (_, _, values: list) -> _
    import script = 5 (_, _) -> _
    import query = 6 (_, _, values: list) -> _
    import insert = 7 (_, _, _) -> _

fn main  # Use a database in memory.
    out int64  # Status.
    let db: int64 = open(":memory:")  # Database.
    let done: int64 = script(db, "create table t(a integer, b text); insert into t values (1, 'x')")  # Done.
    let v: values = list_new(values)  # Values.
    list_push(v, "2")
    list_push(v, "two\\tlines\\n")
    print(add(int_to_text(execute(db, "insert into t values (?, ?)", v)), "\\n"))
    let none: values = list_new(values)  # None.
    print(query(db, "select a, b, null as z from t order by a", none))
    print(add(int_to_text(insert(db, "sales", "region\\tamount\\tcode\\nnorth\\t10\\t007\\nsouth\\t9.5\\t010\\nwest\\t\\t1\\n")), "\\n"))
    print(query(db, "select sum(amount), max(amount), typeof(code), code from sales", none))
    print(query(db, "select region from sales where amount > 9.7", none))
    try:
        done = execute(db, "insert into nowhere values (1)", none)
    catch exception:
        print(add(error(db), "\\n"))
    try:
        done = insert(db, "sales", "region\\tamount\\tcode\\neast\\t1\\t1\\nbad\\n")
    catch exception:
        print("refused\\n")
    print(query(db, "select count(*) from sales", none))
    return close(db)

entry main
"""


@unittest.skipUnless(CC and AR and headers_present("sqlite3.h", ["sqlite3"]), "C toolchain and SQLite required")
class SqlLibraryTests(unittest.TestCase):
    def test_statements_queries_and_inserted_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("sql", committed("sql"))
            workspace.gubid("store-init", "client")
            workspace.apply("client", CLIENT)
            output = workspace.run_program("client", ["out/compiled-data/sql.library.json"])
            self.assertEqual(output.splitlines(), [
                "1",
                "a\tb\tz", "1\tx\t", "2\ttwo lines \t",
                # Numbers compare as numbers; codes with leading zeros stay text.
                "3", "sum(amount)\tmax(amount)\ttypeof(code)\tcode", "19.5\t10\ttext\t007",
                "region", "north",
                "no such table: nowhere",
                # A bad line inserts nothing.
                "refused", "count(*)", "3"])


if __name__ == "__main__":
    unittest.main()
