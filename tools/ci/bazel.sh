#!/usr/bin/env bash
set -euo pipefail

readonly bazel_version=9.4.0
readonly bazel_sha256=f7d70d1e2a3d34957b5dfe9c6af5951d86067c3ae0da424bbd8418c01fad7685
readonly bazel_bin="${RUNNER_TEMP:?}/bazel-$bazel_version"
readonly registry=rattle-registry-261221.web.app

test "$(cat .bazelversion)" = "$bazel_version"
bash tools/ci/rattle.sh verify
if [[ ! -f "$bazel_bin" ]]; then
    curl -fsSL "https://releases.bazel.build/$bazel_version/release/bazel-$bazel_version-linux-x86_64" -o "$bazel_bin"
fi
printf '%s  %s\n' "$bazel_sha256" "$bazel_bin" | sha256sum --check --status
chmod +x "$bazel_bin"

case "${1:-}" in
    build|test) ;;
    *) echo 'usage: bazel.sh build|test [TARGET...]' >&2; exit 2 ;;
esac
targets=("${@:2}")
((${#targets[@]})) || targets=(//...)

# Ignore the project's local-development RC, which sets a different registry.
# Also reject the old host if an archive declaration tries to use it.
downloader="$RUNNER_TEMP/moult-downloader.conf"
printf 'block %s\n' rattle.onle.gs > "$downloader"

# A folder for what this job has built already. With one fault after another the source keeps
# going back, and then nothing is built twice. It starts empty and ends with the job.
built=()
[[ -z "${BUILT:-}" ]] || built=(--disk_cache="$BUILT")

# library.sh builds another folder with the same settings.
helper="$PWD/tools/ci/registry-agent.sh"
cd "${BAZEL_WORKSPACE_DIR:-.}"

exec "$bazel_bin" --nosystem_rc --nohome_rc --noworkspace_rc "$1" \
    --registry="https://$registry" --registry=https://bcr.bazel.build \
    --credential_helper="$registry=$helper" \
    --downloader_config="$downloader" \
    --override_module="rattle=$RUNNER_TEMP/rattle/rattle" \
    --incompatible_strict_action_env --define=checked=off --test_output=errors --jobs=2 \
    ${built[@]+"${built[@]}"} \
    -- "${targets[@]}"
