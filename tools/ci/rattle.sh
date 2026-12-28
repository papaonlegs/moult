#!/usr/bin/env bash
set -euo pipefail

readonly commit=3237c1496bb7566637d2bacf51c67d8c984d4e56
readonly digest=f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0
readonly source_dir="${RATTLE_SOURCE_DIR:-${RUNNER_TEMP:?}/rattle}"
readonly binary="$source_dir/rattle/build/rattle"

verify() {
    printf '%s  %s\n' "$digest" "$binary" | sha256sum --check --status ||
        { echo "Missing or incorrect Rattle compiler for $commit" >&2; exit 1; }
}

case "${1:?usage: rattle.sh source|first|compile|verify}" in
    source)
        git init -q "$source_dir"
        git -C "$source_dir" fetch --no-tags --depth 1 https://github.com/anthropics/rattle.git "$commit"
        git -C "$source_dir" checkout -q --detach FETCH_HEAD
        test "$(git -C "$source_dir" rev-parse HEAD)" = "$commit"
        ;;
    # GitHub ends a job after six hours, and stage 1 alone can take almost five. So `first` ends after it,
    # and `compile` goes on from its result if build/ has one. The checksum at the end covers both.
    first|compile)
        if [[ -f "$binary" ]]; then
            verify
            exit
        fi
        grep -qw avx2 /proc/cpuinfo
        command -v musl-gcc >/dev/null
        (cd "$source_dir/antt" && rustup target add x86_64-unknown-linux-musl)
        cd "$source_dir/rattle"
        # Upstream's separate stages give us timestamps and let us check the
        # fixed point before making anything visible to a cache reader.
        # shellcheck disable=SC1091
        source bootstrap/steps.sh
        export ANTT_CACHE_DIR=$PWD/build/stage1/antt-cache JOBS=3 CARGO_BUILD_JOBS=4
        mkdir -p build/stage{1..5}
        if [[ ! -f build/stage1/done ]]; then
            printf 'Stage 0 at %s\n' "$(date -u)"
            build_antt
            generate_sources
            bootstrap/mounts/generate.sh
            printf 'Stage 1 at %s\n' "$(date -u)"
            compile_with_antt build/stage1/bootstrap
            touch build/stage1/done
        fi
        [[ $1 == compile ]] || exit 0
        printf 'Stage 2 at %s\n' "$(date -u)"
        compile_with_prover build/stage1/bootstrap build/stage2
        build_image
        link build/stage1/bootstrap build/stage2 rattle --image "$image"
        printf 'Stage 3 at %s\n' "$(date -u)"
        optimize build/stage2/rattle build/stage3
        link build/stage2/rattle build/stage3 rattle --image "$image"
        for stage in 4 5; do
            printf 'Stage %s at %s\n' "$stage" "$(date -u)"
            previous=build/stage$((stage - 1))/rattle
            optimize "$previous" "build/stage$stage" -O3 --profile compiler/cli/rattle/profile.txt
            link "$previous" "build/stage$stage" rattle --image "$image"
        done
        diff --recursive --brief build/stage4 build/stage5
        install build/stage5/rattle "$binary"
        verify
        stat --format '%s Rattle compiler bytes' "$binary"
        ;;
    verify)
        verify
        ;;
    *) exit 2 ;;
esac
