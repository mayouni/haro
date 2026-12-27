#!/bin/bash
# Haro on a Harobanda machine (v0.100, D128): builds the machine site/examples/machine/haro_hello.machine declares and boots it in QEMU.
#
#   bash spike/v100/machine/boot.sh <harobanda checkout> <a static Linux haro> <a folder to write in>
#
# Run on Linux (WSL here). It needs, from the harobanda checkout, what Harobanda's own experiment/os2_image.sh has built for its machine
# qemu_hello: harb for Linux, and the kernel; and gen_init_cpio of that kernel's build under $HOME/harb-kernel. Nothing is written in
# the harobanda checkout. The image is derived by `harb image`; this machine must derive the kernel settings qemu_hello derives, since
# it boots that kernel, and the script stops when it does not. The haro is built by
#   zig build -Dtarget=x86_64-linux-musl -Doptimize=ReleaseFast -Dstrip=true -Dgrammar=false      (in vm/)
# What the console wrote, from harb's first line, is left in <folder>/out/boot.txt; site/examples/machine/boot.txt is the one recorded.
set -eu
HARB_REPO=${1:?the harobanda checkout}
HARO_BIN=${2:?a static Linux haro}
OUT=${3:?a folder to write in}
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$HERE/../../../site/examples/machine
rm -rf "$OUT"
mkdir -p "$OUT/root/app"
cp "$HARB_REPO/zig-out/cross/x86_64-linux-musl/harb" "$OUT/root/harb"
cp "$HARO_BIN" "$OUT/root/haro"
cp "$SRC/hello.haro" "$OUT/root/app/hello.haro"
cp "$SRC/haro_hello.machine" "$OUT/haro_hello.machine"
cd "$OUT"
./root/harb image haro_hello.machine --root root --out out
if ! diff <(tail -n +2 out/kernel.fragment) <(tail -n +2 "$HARB_REPO/zig-out/image/qemu_hello/kernel.fragment") > /dev/null; then
  echo "this machine derives other kernel settings than qemu_hello: its kernel is not this machine's"
  exit 1
fi
GEN=$(ls "$HOME"/harb-kernel/build/x86_64-*/usr/gen_init_cpio | head -1)
"$GEN" out/initramfs.list > out/initramfs.cpio
cp "$HARB_REPO/zig-out/image/qemu_hello/bzImage" out/bzImage
cd out
timeout 120 sh ./boot.cmd < /dev/null > transcript.txt 2>&1 || true
tr -d '\r' < transcript.txt | sed -n '/boot: harb init/,$p' | sed 's/^.*\(boot: harb init\)/\1/' > boot.txt
if grep -q "boot: judge -- the boot matches its expectation" boot.txt && grep -q "^Haro runs on this machine.$" boot.txt; then
  echo "the machine booted and its Haro program ran: $OUT/out/boot.txt"
else
  echo "the boot is not the one expected: $OUT/out/boot.txt"
  exit 1
fi
