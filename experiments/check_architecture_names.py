"""Check the source identifiers named in the Task 1 architecture diagrams."""

import ast
from functools import lru_cache
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
SOURCE = re.compile(
    r"(?P<path>(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+\.(?:py|txt))"
    r"(?:::(?P<symbol>[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)(?:\(\))?)?"
)
CALL = re.compile(r"(?<![\w/])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\(\)")
MERMAID = re.compile(r"^(?P<fence>\x60{3}|~{3})mermaid[ \t]*\n(?P<graph>.*?)^(?P=fence)[ \t]*$",
                     re.MULTILINE | re.DOTALL)
DEFINITION = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def symbols(body, owner=""):
    """Return the set of class and function names defined in an AST body."""
    found = set()
    for node in body:
        if isinstance(node, DEFINITION):
            name = owner + node.name
            found.add(name)
            if isinstance(node, ast.ClassDef):
                found.update(symbols(node.body, name + "."))
    return found


def check_labels(graph, root=ROOT):
    """Verify that every source reference and bare call in a diagram text resolves in the repository."""
    @lru_cache(maxsize=None)
    def source_symbols(path):
        """Return symbols defined in a Python source file, using a per-call cache."""
        return symbols(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)).body)

    refs = list(SOURCE.finditer(graph))
    errors = []
    if not refs:
        errors.append("The diagram contains no source references.")
    for ref in refs:
        name, symbol = ref.group("path", "symbol")
        path = root / name
        if not path.is_file():
            errors.append(f"Missing file {name}.")
        elif symbol and (path.suffix != ".py" or symbol not in source_symbols(path)):
            errors.append(f"Missing definition {name}::{symbol}.")
    calls = set(CALL.findall(SOURCE.sub("", graph)))
    if calls:
        paths = (root / "app.py", *(root / "service_mate").glob("*.py"), *(root / "ui").glob("*.py"))
        known = set().union(*(source_symbols(path) for path in paths if path.is_file()))
        errors.extend(f"Missing definition {call}()." for call in sorted(calls - known))
    return errors


def check_diagrams(root=ROOT):
    """Load the Graphviz and Mermaid diagrams and return all label validation errors."""
    dot = (root / "docs/architecture.dot").read_text(encoding="utf-8")
    markdown = (root / "docs/architecture.md").read_text(encoding="utf-8")
    graphs = [("Graphviz", dot.replace(chr(92) + "n", chr(10)))]
    mermaid = MERMAID.search(markdown)
    if mermaid is None:
        return ["The architecture document contains no Mermaid diagram."]
    graphs.append(("Mermaid", mermaid["graph"]))
    return [f"{name}: {error}" for name, text in graphs for error in check_labels(text, root)]


def main():
    """Run the architecture name checks and exit with a non-zero code on any error."""
    errors = check_diagrams()
    if errors:
        print("\n".join(errors))
        return 1
    print("Verified source names in the Graphviz and Mermaid diagrams.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
