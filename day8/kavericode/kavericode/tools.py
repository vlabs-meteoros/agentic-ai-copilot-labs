"""The assistant's tools. Every path is relative to the workspace, and nothing outside it can be read or written.

| Tool         | Changes something? | Needs your approval? |
|--------------|--------------------|----------------------|
| list_files   | no                 | no                   |
| read_file    | no                 | no                   |
| search_code  | no                 | no                   |
| run_tests    | no (runs pytest)   | no                   |
| write_file   | yes                | yes: the graph pauses (interrupt) until you answer |
"""
import difflib
import subprocess
import sys
from pathlib import Path

from langchain_core.tools import tool
from langgraph.types import interrupt

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", ".vscode"}
MAX_READ_LINES = 400


class OutsideWorkspace(ValueError):
    pass


def resolve_in(workspace: Path, path: str) -> Path:
    """The absolute path of `path` inside the workspace. Raises OutsideWorkspace for anything that leaves it."""
    root = workspace.resolve()
    target = (root / path).resolve()
    if target != root and root not in target.parents:
        raise OutsideWorkspace(f"{path} is outside the workspace")
    return target


def project_files(workspace: Path) -> list[Path]:
    """Every file in the workspace, skipping Git, virtual environments and caches."""
    root = workspace.resolve()
    return sorted(p for p in root.rglob("*")
                  if p.is_file() and not any(part in SKIP_DIRS for part in p.relative_to(root).parts))


def make_tools(workspace: Path) -> list:
    """The tools, bound to one workspace folder."""
    root = workspace.resolve()

    def rel(p: Path) -> str:
        return p.relative_to(root).as_posix()

    @tool
    def list_files() -> str:
        """List the files in the project (paths relative to the project folder)."""
        files = project_files(root)
        return "\n".join(rel(p) for p in files[:200]) or "(the project folder is empty)"

    @tool
    def read_file(path: str) -> str:
        """Read a text file from the project. Lines are numbered."""
        try:
            target = resolve_in(root, path)
        except OutsideWorkspace as e:
            return f"Error: {e}"
        if not target.is_file():
            return f"Error: {path} not found. Use list_files to see the files."
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        shown = "\n".join(f"{i:4} | {line}" for i, line in enumerate(lines[:MAX_READ_LINES], start=1))
        more = f"\n... ({len(lines) - MAX_READ_LINES} more lines)" if len(lines) > MAX_READ_LINES else ""
        return f"{rel(target)} ({len(lines)} lines)\n{shown}{more}"

    @tool
    def search_code(text: str) -> str:
        """Find lines that contain `text` (not case-sensitive) in the project's files."""
        hits = []
        for p in project_files(root):
            try:
                for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
                    if text.lower() in line.lower():
                        hits.append(f"{rel(p)}:{i}: {line.strip()}")
            except (UnicodeDecodeError, OSError):
                continue
        return "\n".join(hits[:40]) or f"No lines contain {text!r}."

    @tool
    def run_tests() -> str:
        """Run the project's tests with pytest and return the end of the output."""
        try:
            done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=root,
                                  capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired:
            return "Error: the tests took longer than 3 minutes and were stopped."
        output = (done.stdout + done.stderr).strip().splitlines()
        return "\n".join(output[-60:])

    @tool
    def write_file(path: str, content: str) -> str:
        """Create or replace a file in the project. `content` is the COMPLETE new file. The user must approve every change."""
        try:
            target = resolve_in(root, path)
        except OutsideWorkspace as e:
            return f"Error: {e}"
        old = target.read_text(encoding="utf-8") if target.is_file() else ""
        diff = "".join(difflib.unified_diff(old.splitlines(keepends=True), content.splitlines(keepends=True),
                                            fromfile=f"a/{rel(target)}", tofile=f"b/{rel(target)}"))
        # The graph stops here and is saved by the checkpointer. It goes on when the user answers (Command(resume=...)).
        approved = interrupt({"tool": "write_file", "path": rel(target), "new_file": not target.exists(), "diff": diff})
        if not approved:
            return "The user did NOT approve this change: nothing was written. Ask them what they want instead."
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"Wrote {rel(target)} ({len(content.splitlines())} lines)."

    return [list_files, read_file, search_code, run_tests, write_file]
