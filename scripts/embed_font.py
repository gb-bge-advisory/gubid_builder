"""Write libraries/gubid_font.h, the font that the graphics library embeds.

The font is a subset of Inter 4.1 (https://github.com/rsms/inter), made with
fonttools from extras/ttf/Inter-Regular.ttf of its release archive:

    pyftsubset Inter-Regular.ttf --output-file=sub.ttf --layout-features=kern \\
        --no-hinting --desubroutinize --unicodes="U+0020-024F,U+0370-03FF,U+0400-04FF,\\
U+2010-2044,U+20A0-20C0,U+2100-214F,U+2190-21FF,U+2200-22FF,U+25A0-25FF,U+2713-2717,U+FFFD"
    python3 scripts/embed_font.py sub.ttf LICENSE.txt
"""

from pathlib import Path
import sys

HEADER = Path(__file__).resolve().parents[1] / "libraries" / "gubid_font.h"


def main(font, licence):
    data = Path(font).read_bytes()
    text = Path(licence).read_text(encoding="utf-8").strip().replace("*/", "* /")
    lines = ["/*", " * A subset of the Inter font, embedded by scripts/embed_font.py. Its licence:", " *"]
    lines += [f" * {line}".rstrip() for line in text.splitlines()]
    lines += [" */", "static const unsigned char gubid_font_data[] = {"]
    lines += [",".join(map(str, data[start:start + 32])) + "," for start in range(0, len(data), 32)]
    lines.append("};")
    HEADER.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
