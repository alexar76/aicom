"""Add the hidden-paths include to one HTTPS server block: patch_block.py <nginx file> <server name>.

A file may hold several sites; only the block that listens on 443 and names exactly this server is changed.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patch_site import INCLUDE, server_blocks  # noqa: E402


def main(path: str, name: str) -> None:
    text = open(path, encoding="utf-8").read()
    found = []
    for a, b in server_blocks(text):
        block = text[a:b]
        names = re.search(r"^[ \t]*server_name[ \t]+([^;]+);", block, re.M)
        if (names and name in names.group(1).split() and re.search(r"^[ \t]*listen[^;]*443", block, re.M)
                and re.search(r"(^|\n)[ \t]*server$", text[:a].rstrip())):
            found.append((a, b, names))
    if len(found) != 1:
        raise SystemExit(f"{name}: expected one HTTPS server block, found {len(found)}")
    a, b, names = found[0]
    if INCLUDE in text[a:b]:
        raise SystemExit(f"{name}: the include is already there")
    end = text.index("\n", a + names.end()) + 1
    indent = re.match(r"[ \t]*", names.group(0)).group(0)
    add = (f"{indent}# /.env, /.git/HEAD and other hidden paths are never a page: the fallback to index.html answered\n"
           f"{indent}# them with a 200 (2026-12-25).\n{indent}{INCLUDE}\n")
    open(path, "w", encoding="utf-8").write(text[:end] + add + text[end:])
    print(f"{name}: include added after line {text.count(chr(10), 0, end)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
