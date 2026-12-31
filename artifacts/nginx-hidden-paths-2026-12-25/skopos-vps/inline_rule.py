"""Write the hidden-paths rule into every HTTPS site block of one nginx file: inline_rule.py <file>.

metis-nginx mounts this one file and no snippets folder, so the rule of deploy/nginx/snippets/hidden-paths.conf is
inlined. A block that only redirects is left alone. The file is rewritten in place: it is bind-mounted by inode, and a
file moved over it would stay unseen in the container.
"""
import re
import sys

RULE = r"location ~ /\.(?!well-known(?:/|$)) { return 404; }"
SKIP = ("openazimuth.com", "www.openazimuth.com")  # moved to another host; its block here serves nobody


def server_blocks(text):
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
    if depth:
        raise SystemExit("unbalanced braces")
    return blocks


def patched(text):
    done = []
    for a, b in reversed(server_blocks(text)):
        block = text[a:b]
        names = re.search(r"^[ \t]*server_name[ \t\n]+([^;]+);[^\n]*\n", block, re.M)
        if not names or not re.search(r"^[ \t]*listen[^;]*443", block, re.M) or "location" not in block:
            continue
        if RULE in block or names.group(1).split()[0] in SKIP:
            continue
        indent = re.match(r"[ \t]*", names.group(0)).group(0)
        at = a + names.end()
        text = (text[:at] + f"{indent}# Hidden paths (/.env, /.git/HEAD) are never a page. Same as "
                f"deploy/nginx/snippets/hidden-paths.conf, inlined.\n{indent}{RULE}\n" + text[at:])
        done.append(names.group(1).split()[0])
    return text, done[::-1]


if __name__ == "__main__":
    with open(sys.argv[1], "r+", encoding="utf-8") as f:
        new, names = patched(f.read())
        f.seek(0)
        f.write(new)
        f.truncate()
    print(len(names), "blocks:", " ".join(names))
