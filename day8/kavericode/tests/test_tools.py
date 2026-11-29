import pytest

from kavericode.tools import OutsideWorkspace, make_tools, resolve_in


def tool(workspace, name):
    return {t.name: t for t in make_tools(workspace)}[name]


def test_paths_must_stay_inside_the_workspace(workspace):
    assert resolve_in(workspace, "calc.py") == (workspace / "calc.py").resolve()
    for bad in ["../secret.txt", "/etc/passwd", "sub/../../x"]:
        with pytest.raises(OutsideWorkspace):
            resolve_in(workspace, bad)


def test_list_files_skips_git(workspace):
    assert tool(workspace, "list_files").invoke({}).splitlines() == ["KAVERICODE.md", "calc.py"]


def test_read_file_numbers_lines(workspace):
    text = tool(workspace, "read_file").invoke({"path": "calc.py"})
    assert text.startswith("calc.py (3 lines)") and "   3 |     return a - b" in text


def test_read_file_outside_or_missing(workspace):
    assert tool(workspace, "read_file").invoke({"path": "../x"}).startswith("Error: ../x is outside")
    assert "not found" in tool(workspace, "read_file").invoke({"path": "nope.py"})


def test_search_code(workspace):
    assert tool(workspace, "search_code").invoke({"text": "RETURN"}) == "calc.py:3: return a - b"
    assert tool(workspace, "search_code").invoke({"text": "zebra"}) == "No lines contain 'zebra'."
