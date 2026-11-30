"""The repository's tests. A package so `python3 -m unittest test/<name>_test.py` resolves to
this folder rather than to the standard library's own `test` package (cycle v2, lane L1)."""
# Marks test/ as a package so `python3 -m unittest test/<name>_test.py` finds it (cycle v2 WP-1 acceptance).
