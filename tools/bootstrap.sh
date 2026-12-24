#!/bin/sh
# Install only into this checkout. The compiler and logic must come from the same port.
set -eu
cd "$(dirname "$0")/.."
if [ "$(uname -sm)" != "Darwin arm64" ]; then
    echo "The proof driver requires native Apple Silicon macOS. Use make test for the portable demo." >&2
    exit 1
fi
revision=23e1d86d50aeb44bf79bbd6028bfda08609e6bea
digest=9a5509aff0d32562e3c45ddf3293a9a030670eb198faaffacbdf5c41589b61a4
release=https://github.com/xymoxy/rattle/releases/download/v0.1.4-arm64-macos
if [ -e .toolchain ]; then
    echo "Move the existing .toolchain directory aside before reinstalling." >&2
    exit 1
fi
tmp=$(mktemp -d ./.toolchain.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 3 "$release/rattle-v0.1.4-arm64-macos.tar.gz" -o "$tmp/rattle.tar.gz"
(
    cd "$tmp"
    printf '%s  rattle.tar.gz\n' "$digest" | shasum -a 256 -c -
    tar -xzf rattle.tar.gz rattle libantt_facade.dylib LICENSE NOTICE SHA256SUMS.txt
    shasum -a 256 -c SHA256SUMS.txt
    codesign --verify --strict rattle
    codesign --verify --strict libantt_facade.dylib
    rm rattle.tar.gz
    git clone -q --filter=blob:none --sparse --depth=1 --branch v0.1.4-arm64-macos \
        https://github.com/xymoxy/rattle.git src
    test "$(git -C src rev-parse HEAD)" = "$revision"
    git -C src sparse-checkout set antt/lib antt/port antt/third_party rattle/antt \
        rattle/bazel rattle/bootstrap rattle/compiler rattle/library rattle/logic \
        rattle/reference rattle/third_party x86-model
)
mv "$tmp" .toolchain
trap - EXIT
