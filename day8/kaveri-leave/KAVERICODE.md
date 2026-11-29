# Project rules for KaveriCode (and for any other coding assistant)

- KaveriLeave is a small Python library: `leave.py` has the functions, `POLICY.md` has the rules. POLICY.md is the source of truth.
- Python 3.10 or later, standard library only.
- Every function has type hints and a one-line docstring.
- Tests use pytest and live in `tests/`. Add or update a test for every change, and run the tests before you say you're done.
- Never change a test just to make it pass, unless the test contradicts POLICY.md.
