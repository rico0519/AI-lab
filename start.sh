#!/bin/sh
set -eu

if [ "$(uname -s)-$(uname -m)" != "Linux-x86_64" ]; then
    printf '%s\n' '這份 DEMO 包適用於 Linux x86_64（Intel／AMD 64 位元）。' >&2
    exit 1
fi

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$HERE/app"
exec "$HERE/python/bin/python3" -I -B "$HERE/app/run_linux_demo.py" "$@"
