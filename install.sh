#!/bin/sh

install_moult() (
    version='0.6.11'
    linux_sha256='d0742936ce6beb8faf32e34ac5ed1dc11ea9373cd41319083897e5f1df12c1d6'
    mac_sha256='e6228eb9ed82cb9dd28c856e7412f91c11d8234b60954ab64728b8bcdc30df9a'

    fail() {
        printf 'moult: %s\n' "$*" >&2
        exit 1
    }

    case "$(uname -s):$(uname -m)" in
        Linux:x86_64)
            platform=linux-x86_64
            checksum=$linux_sha256
            ;;
        Darwin:arm64)
            platform=macos-arm64
            checksum=$mac_sha256
            mac_version=$(sw_vers -productVersion) || fail 'Could not read the macOS version.'
            if [ "${mac_version%%.*}" -lt 15 ]; then
                fail 'Moult needs macOS 15 or later. Update macOS or see https://github.com/papaonlegs/moult/blob/main/docs/building.md'
            fi
            ;;
        *)
            fail 'There are programs for Linux x86-64 and, experimental, for macOS arm64. See https://github.com/papaonlegs/moult/blob/main/docs/building.md'
            ;;
    esac

    case "$checksum" in
        ''|*[!0123456789abcdef]*) fail 'Use the filled install.sh for a published Moult release.' ;;
    esac
    [ "${#checksum}" -eq 64 ] || fail 'Use the filled install.sh for a published Moult release.'

    if [ -n "${MOULT_BIN:-}" ]; then
        bin_dir=$MOULT_BIN
    else
        [ -n "${HOME:-}" ] || fail 'Set HOME or MOULT_BIN and try again.'
        bin_dir=$HOME/.local/bin
    fi
    case "$bin_dir" in /*) ;; *) bin_dir=$PWD/$bin_dir ;; esac
    mkdir -p "$bin_dir" || fail "Choose a writable folder with MOULT_BIN and try again."
    [ ! -d "$bin_dir/moult" ] || fail "Choose a folder where $bin_dir/moult is available as a file."
    stage=$(mktemp -d "$bin_dir/.moult.XXXXXXXX") ||
        fail "Choose a writable folder with MOULT_BIN and try again."
    trap 'rm -rf "$stage"' 0
    trap 'exit 1' HUP INT TERM

    archive=$stage/release.tar.gz
    base=${MOULT_RELEASE_URL:-https://github.com/papaonlegs/moult/releases/download/v$version}
    url=${base%/}/moult-$version-$platform.tar.gz
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL -o "$archive" -- "$url" || fail "Download failed. Check the connection and try again."
    elif command -v wget >/dev/null 2>&1; then
        wget -q -O "$archive" -- "$url" || fail "Download failed. Check the connection and try again."
    else
        fail 'Install curl or wget and try again.'
    fi

    if command -v sha256sum >/dev/null 2>&1; then
        actual=$(sha256sum < "$archive") || fail 'Could not check the download. Try again.'
    elif command -v shasum >/dev/null 2>&1; then
        actual=$(shasum -a 256 < "$archive") || fail 'Could not check the download. Try again.'
    else
        fail 'Install sha256sum or shasum and try again.'
    fi
    [ "${actual%% *}" = "$checksum" ] || fail 'Checksum mismatch. Get the installer from the official repository and try again.'

    tar -xOf "$archive" moult > "$stage/moult" || fail 'Could not unpack Moult. Download the release again.'
    chmod 755 "$stage/moult" || fail 'Could not set permissions. Choose a writable folder with MOULT_BIN.'
    if reported=$("$stage/moult" --version); then
        [ "$reported" = "moult $version" ] || fail 'The program reports the wrong version. Download the release again.'
    else
        status=$?
        if [ "$platform" = linux-x86_64 ] && [ "$status" -eq 132 ]; then
            fail 'This processor could not run Moult. The Linux build targets x86-64-v3. See https://github.com/papaonlegs/moult/blob/main/docs/building.md'
        fi
        fail 'This machine could not run Moult. Check the operating system and processor in docs/building.md at https://github.com/papaonlegs/moult'
    fi

    mv -f "$stage/moult" "$bin_dir/moult" || fail 'Could not replace Moult. Check the destination permissions and try again.'
    printf 'Installed %s in %s\n' "$reported" "$bin_dir"
    case ":${PATH:-}:" in
        *":$bin_dir:"*) ;;
        *)
            printf '%s\n' "Add $bin_dir to PATH in your shell."
            if [ -n "${MOULT_BIN:-}" ]; then
                printf '%s\n' 'Set MOULT_BIN to that folder in your shell, then run: export PATH="$MOULT_BIN:$PATH"'
            else
                printf '%s\n' 'Run: export PATH="$HOME/.local/bin:$PATH"'
            fi
            ;;
    esac
    if [ "$platform" = macos-arm64 ]; then
        printf '%s\n' 'The program for Macs is experimental: https://github.com/papaonlegs/moult/blob/main/docs/proofs.md#the-program-for-macs'
    fi
    printf '%s\n' 'Next: moult setup'
)

install_moult
