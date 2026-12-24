"""Generate a versioned rooted directory with an optional index manifest."""

from scripts.generate_page_io import print_document
from scripts.generate_root_directory import build as build_directory


def build():
    return build_directory(magic=b"GUBIDD03", library_id=76, head_name="bitmap directory head",
                           head_updates=True, manifest_support=True)


if __name__ == "__main__":
    print_document(build())
