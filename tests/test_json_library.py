import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from gubid.build import build_library
from gubid.interchange import import_json

OUTPUT = Path(__file__).resolve().parents[1] / "gubid/data/tools/json.json"

# Runs in another process, so that Windows can delete the loaded libraries afterwards.
_CLIENT = r"""
import ctypes, json, sys

EXPORTS = ("parse", "error", "error_line", "error_column", "create", "free", "root", "set_root", "kind",
           "size", "first", "next", "element", "member", "key", "text", "is_int", "int", "new",
           "set_string", "set_int", "set_kind", "append", "put", "remove", "write", "error_message",
           "float", "set_float")


class Bytes(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("length", ctypes.c_size_t)]

library = ctypes.CDLL(sys.argv[1])
keep = []

def call(name, *arguments, result=int):
    function = getattr(library, f"gubid_lib_1000_fn_{EXPORTS.index(name) + 1}")
    out = {bytes: Bytes, float: ctypes.c_double}.get(result, ctypes.c_int64)()
    values = []
    for value in arguments:
        if isinstance(value, bytes):
            keep.append(ctypes.create_string_buffer(value, len(value)))
            value = Bytes(ctypes.cast(keep[-1], ctypes.c_void_p), len(value))
        elif isinstance(value, float):
            value = ctypes.c_double(value)
        else:
            value = ctypes.c_int64(value)
        values.append(value)
    function.restype = ctypes.c_int64
    status = function(*values, ctypes.byref(out))
    if status:
        raise ValueError(status)
    return ctypes.string_at(out.data, out.length) if result is bytes else out.value

def status(name, *arguments):
    try:
        call(name, *arguments)
    except ValueError as error:
        return error.args[0]
    return 0

def parse(data):
    d = call("parse", data)
    error = call("error", d)
    if error:
        found = [error, call("error_line", d), call("error_column", d),
                 call("error_message", error, result=bytes).decode()]
    else:
        found = [0] + [call("write", d, call("root", d), indent, result=bytes).decode()
                       for indent in (-1, 2)]
    call("free", d)
    return found

def edit():
    d = call("parse", b'{"a": [1, 2, 3], "n": null, "big": 9223372036854775807, '
                      b'"small": -9223372036854775808, "over": 9223372036854775808, "real": 1.0}')
    top = call("root", d)
    a = call("member", d, top, b"a")
    second = call("element", d, a, 1)
    result = [call("size", d, a), call("int", d, second), call("kind", d, a),
              call("int", d, call("member", d, top, b"big")),
              call("int", d, call("member", d, top, b"small")),
              call("is_int", d, call("member", d, top, b"over")),
              call("is_int", d, call("member", d, top, b"real")),
              status("int", d, call("member", d, top, b"over")),
              call("member", d, top, b"absent"), call("element", d, a, 3)]
    call("remove", d, a, second)
    text = call("new", d, 4)
    call("set_string", d, text, "é\n\u0001".encode())
    call("append", d, a, text)
    holder = call("new", d, 6)
    number = call("new", d, 3)
    call("set_int", d, number, -5)
    call("put", d, holder, b"x", number)
    call("put", d, top, b"n", holder)
    flag = call("new", d, 2)
    call("put", d, top, b"added", flag)
    call("set_kind", d, call("member", d, top, b"big"), 5)
    result.append(call("write", d, top, -1, result=bytes).decode())
    result.append([call("key", d, node, result=bytes).decode()
                   for node in (call("first", d, top), call("next", d, call("first", d, top)))])
    result.append(call("text", d, text, result=bytes).decode())
    inner = call("new", d, 5)
    call("append", d, a, inner)
    result.append([status("append", d, a, flag), status("append", d, inner, a),
                   status("append", d, top, call("new", d, 0)), status("kind", d, 999),
                   status("set_string", d, text, b"\xff")])
    other = call("create")
    result.append(call("write", other, call("root", other), 2, result=bytes).decode())
    call("set_root", other, call("new", other, 6))
    result.append(call("write", other, call("root", other), 2, result=bytes).decode())
    call("free", other)
    reals = []
    for text in (b"1.5", b"-0", b"1E3", b"7", b"1e-999", b"1e999", b'"2"'):
        parsed_one = call("parse", text)
        try:
            value = call("float", parsed_one, call("root", parsed_one), result=float)
            call("set_float", parsed_one, call("root", parsed_one), value)
            reals.append([repr(value), call("write", parsed_one, call("root", parsed_one), -1,
                                            result=bytes).decode()])
        except ValueError as error:
            reals.append(error.args[0])
        call("free", parsed_one)
    result.append(reals)
    call("free", d)
    return result

request = json.load(sys.stdin)
json.dump({"parsed": [parse(bytes.fromhex(item)) for item in request], "edited": edit()}, sys.stdout)
"""


def _value(generator, depth):
    kind = generator.randrange(8 if depth < 4 else 6)
    if kind < 2:
        return [None, True, False][generator.randrange(3)]
    if kind == 2:
        return generator.choice([0, -1, 7, 2**63 - 1, -2**63, 2**70, 0.5, -1.25e-07, 1e+30])
    if kind < 6:
        return "".join(generator.choice('ab "\\/\b\f\n\r\t\x00\x1f\x7fé€𝄞\ud7ff\ue000')
                       for _ in range(generator.randrange(6)))
    if kind == 6:
        return [_value(generator, depth + 1) for _ in range(generator.randrange(4))]
    return {f"k{generator.randrange(6)}é": _value(generator, depth + 1) for _ in range(generator.randrange(4))}


class JsonLibraryTests(unittest.TestCase):
    def test_reads_writes_and_edits_like_python(self):
        generator = random.Random(23)
        valid = ['null', ' true ', '[]', '{}', '"\\u00e9\\ud834\\udd1e\\/"', '-0', '12.50E+3', '0.1e-2',
                 json.dumps(["é€𝄞" * 9, "abcdefg€" * 5], ensure_ascii=False),
                 '{"a": 1, "b": 2, "a": {"c": []}}', "[" * 500 + "]" * 500, '\t{\r\n"":""}\n']
        for _ in range(150):
            value = _value(generator, 0)
            valid.append(json.dumps(value, ensure_ascii=generator.random() < 0.5,
                                    indent=generator.choice([None, 1])))
        invalid = ['', ' ', '[1,]', '{"a":}', '{a:1}', '[1 2]', '01', '-', '1.', '.5', '+1', '1e', 'tru',
                   'nul', '"abc', '"\x01"', '"\\x"', '"\\u12g4"', '"\\ud800"', '"\\udc00"', '{"a" 1}',
                   '{"a":1,}', '[', '{', '1 1', 'NaN', "[" * 502 + "]" * 502]
        raw = [b'"\x80"', b'"\xc0\xaf"', b'"\xed\xa0\x80"', b'"\xf4\x90\x80\x80"', b'"\xe2\x82"']
        cases = [item.encode() for item in valid + invalid] + raw

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            import_json(root / "json.sqlite", OUTPUT.read_text(encoding="utf-8"))
            _, _, library, _ = build_library(root / "json.sqlite", "json", output_root=root, linkage="shared")
            completed = subprocess.run(
                [sys.executable, "-c", _CLIENT, str(library)], input=json.dumps([item.hex() for item in cases]),
                capture_output=True, text=True, encoding="utf-8",
                cwd=Path(__file__).resolve().parents[1], check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        output = json.loads(completed.stdout)
        parsed = output["parsed"]

        for text, found in zip(valid, parsed):
            # Numbers keep their text, so compare with what Python reads and writes.
            expected = json.loads(text)
            self.assertEqual(found[0], 0, (text, found))
            for written, options in zip(found[1:], ({"separators": (",", ":")}, {"indent": 2})):
                self.assertEqual(json.loads(written), expected, text)
                if not any(mark in text for mark in ("12.50E+3", "0.1e-2", "-0")):
                    self.assertEqual(written, json.dumps(expected, ensure_ascii=False, **options), text)
        self.assertEqual(parsed[valid.index('12.50E+3')][1], '12.50E+3')
        for data, found in zip(cases[len(valid):], parsed[len(valid):]):
            self.assertNotEqual(found[0], 0, data)
        self.assertEqual(parsed[len(valid) + invalid.index('{"a":}')],
                         [1, 1, 6, "unexpected character"])
        self.assertEqual(parsed[len(valid) + invalid.index('[1,]')], [1, 1, 4, "unexpected character"])

        self.assertEqual(output["edited"], [
            3, 2, 5, 2**63 - 1, -2**63, 0, 0, 18, 0, 0,
            '{"a":[1,3,"é\\n\\u0001"],"n":{"x":-5},"big":[],"small":-9223372036854775808,'
            '"over":9223372036854775808,"real":1.0,"added":true}',
            ["a", "n"], "é\n\u0001", [16, 16, 16, 16, 9], "null", "{}",
            [["1.5", "1.5"], ["-0.0", "-0.0"], ["1000.0", "1000.0"], ["7.0", "7.0"], ["0.0", "0.0"], 18, 18]])


if __name__ == "__main__":
    unittest.main()
