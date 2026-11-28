"""Release checks for defects found in generated operator applications."""
import ast
import re
from pathlib import Path

import yaml

from core.code_discovery import iter_product_files

STORES = {"postgres", "postgresql", "redis", "valkey", "mysql", "mariadb", "mongo", "memcached"}
SECRET_NAMES = {"secret_key", "jwt_secret", "session_secret"}


def publishes_store_port(name: str, service: dict) -> bool:
    image = str(service.get("image") or "").partition("@")[0].rsplit("/", 1)[-1].partition(":")[0]
    return bool(service.get("ports") and (image in STORES or name.lower() in STORES | {"db", "cache"}))


def _literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def _python_issues(source: str):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id.lower() in SECRET_NAMES and _literal(node.value):
                yield "literal_signing_key"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "getattr" and len(node.args) == 3:
                if _literal(node.args[1]).lower() in SECRET_NAMES and _literal(node.args[2]):
                    yield "literal_signing_key"
            if node.func.id == "URLSafeTimedSerializer" and node.args and _literal(node.args[0]):
                yield "literal_signing_key"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in {"getenv", "get", "setdefault"} and len(node.args) >= 2:
                if _literal(node.args[-2]).lower() in SECRET_NAMES and _literal(node.args[-1]):
                    yield "literal_signing_key"
            if node.func.attr == "append" and isinstance(node.func.value, ast.Name):
                if node.func.value.id == "secrets" and node.args and _literal(node.args[0]):
                    yield "literal_verification_key"
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            # Flag the known SPA pattern: a route's path argument enters os.path.join
            # and the resulting local variable is returned directly by FileResponse.
            args = {arg.arg for arg in node.args.args}
            joined = {
                target.id for stmt in node.body if isinstance(stmt, ast.Assign)
                and isinstance(stmt.value, ast.Call) and ast.unparse(stmt.value.func) == "os.path.join"
                and any(isinstance(arg, ast.Name) and arg.id in args for arg in stmt.value.args)
                for target in stmt.targets if isinstance(target, ast.Name)
            }
            if joined and any(isinstance(call, ast.Call) and ast.unparse(call.func) == "FileResponse"
                              and call.args and isinstance(call.args[0], ast.Name) and call.args[0].id in joined
                              for call in ast.walk(node)):
                yield "unchecked_static_file_path"


def product_release_issues(root: Path) -> list[str]:
    issues = set()
    for path in iter_product_files(root):
        rel = path.relative_to(root)
        if {"tests", "__tests__", "e2e", "docs", "migrations", "public", "data"} & set(rel.parts):
            continue
        is_compose = path.name in {"compose.yml", "compose.yaml", "docker-compose.yml", "docker-compose.yaml"}
        if not is_compose and path.suffix not in {".py", ".ts", ".tsx", ".js", ".jsx"}:
            continue
        if path.is_symlink():
            issues.add(f"{rel}: symlink_in_release_source")
            continue
        try:
            source = path.read_text(encoding="utf-8")
            if is_compose:
                doc = yaml.safe_load(source) or {}
                for name, service in doc.get("services", {}).items():
                    if isinstance(service, dict) and publishes_store_port(str(name), service):
                        issues.add(f"{rel}: database_port_published ({name})")
            elif path.suffix == ".py":
                issues.update(f"{rel}: {rule}" for rule in _python_issues(source))
            elif re.search(r"import\.meta\.env\.VITE_\w*PASSWORD\b", source):
                issues.add(f"{rel}: password_in_browser_environment")
        except (OSError, SyntaxError, UnicodeError, yaml.YAMLError, AttributeError):
            issues.add(f"{rel}: unreadable_release_source")
    return sorted(issues)
