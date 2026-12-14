"""Layering rule: database access (the ORM session, `select`/`update`/`insert`/`delete`/`text`) lives only in `<module>_repo.py` files.

Services hold business rules and routers hold HTTP; both call the module's repo instead of touching the session.
`NOT_YET_MOVED` lists files still to be converted; the test fails if a listed file is already clean (so the list can only shrink)
or if any other file reaches for the database.
"""
from __future__ import annotations

import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SESSION_NAMES = {"s", "session", "self.s", "self.session", "uow.session", "self.uow.session", "ctx.uow.session", "db"}
DB_METHODS = {"execute", "scalars", "scalar", "add", "add_all", "delete", "merge", "refresh", "query", "get", "expunge"}
SQL_BUILDERS = {"select", "update", "insert", "delete", "text"}

NOT_YET_MOVED: set[str] = {
}


def violations(path: pathlib.Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    sql_names: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] == "sqlalchemy":
            sql_names |= {(a.asname or a.name) for a in n.names if a.name in SQL_BUILDERS}
    found = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if isinstance(f, ast.Attribute) and f.attr in DB_METHODS and ast.unparse(f.value) in SESSION_NAMES:
            found.append(f"line {n.lineno}: {ast.unparse(f)}(…)")
        elif isinstance(f, ast.Name) and f.id in sql_names:
            found.append(f"line {n.lineno}: {f.id}(…)")
    return found


def module_files() -> list[pathlib.Path]:
    return sorted(p for p in (ROOT / "modules").rglob("*.py") if p.name != "__init__.py" and not p.name.endswith("_repo.py") and not p.name.endswith("_dto.py"))


def test_database_access_stays_in_repo_files():
    unexpected, stale = {}, []
    for p in module_files():
        rel = p.relative_to(ROOT).as_posix()
        v = violations(p)
        if v and rel not in NOT_YET_MOVED:
            unexpected[rel] = v[:3]
        if not v and rel in NOT_YET_MOVED:
            stale.append(rel)
    assert not unexpected, f"Move these database calls into the module's _repo.py: {unexpected}"
    assert not stale, f"Already clean — remove from NOT_YET_MOVED: {stale}"


def test_errors_are_declared_in_exceptions_files():
    """Errors are raised as named classes from `modules/<m>/<m>_exceptions.py` / `utils/exceptions.py`; nothing builds an error by hand,
    and no code outside the app-level handlers turns a database or HTTP-client error into an API error."""
    import re

    root = pathlib.Path(__file__).resolve().parent.parent
    bad = []
    for path in [*root.glob("modules/**/*.py"), *root.glob("clients/*.py"), *root.glob("utils/*.py"), root / "main.py"]:
        if path.name.endswith("exceptions.py") or path.name == "exception_handlers.py":
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"error_util|raise ApiError\(|raise (bad_request|not_found|conflict|unprocessable)\(", text):
            bad.append(f"{path.relative_to(root)}: raise a class from an exceptions.py instead of building the error here")
    assert not bad, "\n".join(bad)
    assert not (root / "utils" / "error_util.py").exists()
