"""Generate the provisional table-root directory with a bitmap-chain head."""

from scripts.generate_page_io import print_document
from scripts.generate_root_directory import build as build_directory


MAGIC = b"GUBIDD02"


def build():
    return build_directory(magic=MAGIC, library_id=70, head_name="bitmap directory head",
                           head_updates=True)


if __name__ == "__main__":
    print_document(build())
