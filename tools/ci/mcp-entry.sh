#!/usr/bin/env bash
# Writes the entry of the latest release for the MCP Registry, and only if the public
# files fit: mcp-entry.sh OUT [TAG]. TAG is the release that the caller expects.
# Exit 3: the Registry has this version already.
set -euo pipefail

out=${1:?usage: mcp-entry.sh OUT [TAG]}
expected=${2:-}
repo=https://github.com/papaonlegs/moult
name=io.github.papaonlegs/moult
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

latest=$(curl -fsS -o /dev/null -w '%{redirect_url}' "$repo/releases/latest")
tag=${latest##*/}
[[ $latest == "$repo/releases/tag/$tag" && $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || {
    echo "unexpected address of the latest release: $latest" >&2; exit 1; }
[[ -z $expected || $expected == "$tag" ]] || {
    echo "the latest release is $tag and not $expected" >&2; exit 1; }
version=${tag#v}
bundle="moult-$version.mcpb"

# The entry as it stands in the tagged source, with the checksum of the public bundle.
curl -fsSL "https://raw.githubusercontent.com/papaonlegs/moult/$tag/server.json" -o "$work/server.json"
curl -fsSL "$repo/releases/download/$tag/SHA256SUMS" -o "$work/SHA256SUMS"
curl -fsSL "$repo/releases/download/$tag/$bundle" -o "$work/$bundle"
checksum=$(awk -v name="$bundle" '$2 == name || $2 == "*" name { print $1 }' "$work/SHA256SUMS")
[[ $checksum =~ ^[0-9a-f]{64}$ ]] || { echo "no single SHA-256 for $bundle" >&2; exit 1; }
printf '%s  %s\n' "$checksum" "$work/$bundle" | sha256sum --check --quiet
[[ $(grep -c '@MCPB_SHA256@' "$work/server.json") == 1 ]] || {
    echo "server.json has no single place for the checksum" >&2; exit 1; }
sed "s/@MCPB_SHA256@/$checksum/" "$work/server.json" > "$out"
jq -e --arg name "$name" --arg v "$version" --arg url "$repo/releases/download/$tag/$bundle" '
    .name == $name and .version == $v and (.packages | length) == 1
    and .packages[0].version == $v and .packages[0].identifier == $url' "$out" > /dev/null || {
    echo "server.json of $tag doesn't fit the release" >&2; exit 1; }

curl -fsS "https://registry.modelcontextprotocol.io/v0/servers?search=$name&version=$version" -o "$work/there.json"
if jq -e --arg name "$name" --arg v "$version" \
    '[.servers[]?.server | select(.name == $name and .version == $v)] | length > 0' "$work/there.json" > /dev/null; then
    echo "the MCP Registry has $name $version already"
    exit 3
fi
echo "ready: $name $version, $checksum"
