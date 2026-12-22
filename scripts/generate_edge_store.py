"""Generate a restricted graph-edge store over a bitmap-backed value tree."""

from scripts.generate_node_store import build
from scripts.generate_page_io import print_document


if __name__ == "__main__":
    print_document(build(edge=True))
