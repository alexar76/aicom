"""Add `include /etc/nginx/snippets/hidden-paths.conf;` to the server block that listens on 443.

The file on the host has blocks the repository template lacks, so it is edited in place: three lines after the
server_name line of the one top-level `server { }` block that has `listen 443`. Braces inside quoted strings
(a regex location with `{1,63}`) and comments are not counted.
"""
import sys

INCLUDE = "include /etc/nginx/snippets/hidden-paths.conf;"


def server_blocks(text: str) -> list[tuple[int, int]]:
    """(start, end) of every top-level block, by brace matching outside quotes and comments."""
    blocks, depth, start, i, n = [], 0, 0, 0, len(text)
    while i < n:
        c = text[i]
        if c == "#":
            i = text.find("\n", i)
            if i < 0:
                break
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j
        elif c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                blocks.append((start, i))
        i += 1
    if depth != 0:
        raise SystemExit("unbalanced braces")
    return blocks


def main(path: str) -> None:
    text = open(path, encoding="utf-8").read()
    if INCLUDE in text:
        raise SystemExit("the include is already in the file")
    tls = [(a, b) for a, b in server_blocks(text) if "listen 443" in text[a:b] and text[:a].rstrip().endswith("server")]
    if len(tls) != 1:
        raise SystemExit(f"expected one server block that listens on 443, found {len(tls)}")
    a, b = tls[0]
    at = text.find("server_name ", a, b)
    if at < 0:
        raise SystemExit("no server_name in that block")
    end = text.index("\n", at) + 1
    line_start = text.rfind("\n", 0, at) + 1
    indent = text[line_start:at]
    add = (f"{indent}# /.env, /.git/HEAD and other hidden paths are never a page: the app's catch-all answered them\n"
           f"{indent}# with its home page and a 200 (2026-12-25).\n"
           f"{indent}{INCLUDE}\n")
    open(path, "w", encoding="utf-8").write(text[:end] + add + text[end:])
    print(f"include added after line {text.count(chr(10), 0, end)}")


if __name__ == "__main__":
    main(sys.argv[1])
