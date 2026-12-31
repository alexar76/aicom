"""Cut the openazimuth.com and demo.openazimuth.com server blocks out of the metis-nginx file: remove_azimuth.py <file>.

They sit together between two section comments. The file is rewritten in place, because the container mounts its inode.
"""
import re
import sys

START = "# --- Azimuth land (openazimuth.com) ---\n"
OURS = {"openazimuth.com", "www.openazimuth.com", "demo.openazimuth.com"}
NOTE = re.compile(r"# DO NOT copy this file onto the host wholesale\..*?one block at a time\.\n", re.S)
NEW_NOTE = """# DO NOT copy this file onto the host wholesale: the live /opt/metis/deploy/nginx.conf is patched on
# the host, one block at a time, and carries changes of its own. The openazimuth.com and
# demo.openazimuth.com blocks were removed on 2026-09-11, came back from this file within three days,
# and were removed again, here too, on 2026-12-25: that site lives on another host.
"""


def cut(text):
    a = text.index(START)
    names, end = set(), None
    for m in re.finditer(r"^server\s*\{.*?^\}\n", text[a:], re.S | re.M):
        found = set(re.search(r"^\s*server_name\s+([^;]+);", m.group(0), re.M).group(1).split())
        if not found <= OURS:
            break
        names |= found
        end = a + m.end()
    if names != OURS:
        raise SystemExit(f"unexpected blocks: {sorted(names)}")
    out = text[:a].rstrip("\n") + "\n\n" + text[end:].lstrip("\n")
    out, n = NOTE.subn(NEW_NOTE, out)
    if n != 1:
        raise SystemExit("the header note is not the expected one")
    code = "\n".join(line for line in out.splitlines() if not line.lstrip().startswith("#"))
    if "openazimuth" in code:
        raise SystemExit("a directive still names openazimuth")
    return out


if __name__ == "__main__":
    with open(sys.argv[1], "r+", encoding="utf-8") as f:
        new = cut(f.read())
        f.seek(0)
        f.write(new)
        f.truncate()
    print("cut", sys.argv[1])
