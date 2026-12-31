set -eu
kit=$1 c=$2 tag=$3
cd "$kit"; chmod -R a+rX tree; old=$(docker inspect -f '{{.Image}}' "$c"); oldref=$(docker inspect -f '{{.Config.Image}}' "$c")
printf '%s\n' "$old $oldref" > old-image
[ "$(docker image inspect -f '{{.Id}}' "$oldref")" = "$old" ]
u=$(docker image inspect -f '{{.Config.User}}' "$oldref")
printf 'FROM %s\nUSER root\nCOPY tree/ /\nUSER %s\n' "$oldref" "${u:-root}" > Dockerfile
docker build --pull=false --network none -q -t "$tag" . 
docker run --rm --network none --entrypoint sh -v "$kit/expect.txt:/tmp/expect.txt:ro" "$tag" -c 'sha256sum -c /tmp/expect.txt 2>&1 | grep -vc ": OK$" || true' | sed 's/^/files not matching main: /'
echo "$c: $oldref -> $tag; user=${u:-root}; health now: $(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$c")"
