# usage: pack.sh BASE LIST ARCHIVE  - pack, compare byte by byte, and only then delete the listed folders
set -euo pipefail
B=$1; L=$2; A=$3; umask 077
cd "$B"
[ ! -e "$A" ] || { echo "$A exists"; exit 1; }
lsattr -Rda $(cat "$L") 2>/dev/null | grep -E "^-*[ia]-* " && { echo "protected file, stop"; exit 1; } || true
odd=$(xargs -a "$L" -I{} find {} \( -type s -o -type p -o -type b -o -type c \) | wc -l); [ "$odd" = 0 ] || { echo "special files: $odd"; exit 1; }
n=$(xargs -a "$L" -I{} find {} | wc -l)
tar --numeric-owner --xattrs --acls -cf - -T "$L" | nice -n 10 zstd -T0 -9 -q -o "$A.part"
zstd -tq "$A.part"
m=$(zstd -dcq "$A.part" | tar -tf - | wc -l); [ "$n" = "$m" ] || { echo "entries differ: disk $n archive $m"; exit 1; }
zstd -dcq "$A.part" | tar --numeric-owner -df - > "$A.diff" 2>&1 || { echo "content differs"; head -5 "$A.diff"; exit 1; }
[ ! -s "$A.diff" ] || { echo "compare said:"; head -5 "$A.diff"; exit 1; }
rm "$A.diff"; mv "$A.part" "$A"; sha256sum "$A" | tee "$A.sha256"
echo "same: $n entries, $(stat -c %s "$A") bytes"
xargs -a "$L" -d '\n' rm -rf --
echo "deleted $(wc -l < "$L") folders"; df -h / | tail -1
