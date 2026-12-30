"""Build the `gubid` program from the committed C seed, without the Python compiler."""

from scripts.make_bootstrap import compile_seed


def build_gubid(output_root, *, cc="cc", ar="ar"):
    """Return the executable; `ar` is accepted like the Python builder it replaces."""
    return compile_seed(output_root, cc=cc)
