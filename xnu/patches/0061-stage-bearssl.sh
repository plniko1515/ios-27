#!/bin/bash
# dxb runs patches/*.sh from the XNU source root before applying *.patch.
# Stages pinned BearSSL portable AES/MD5 into libkern/crypto/a51_bearssl.
# Adapted from beyond2lte-ios scripts/stage-bearssl.py (dest renamed B2L->A51).
set -euo pipefail

case "${MACHINE_CONFIG:-}" in
    A51) ;;
    *) exit 0 ;;
esac
[[ "${MACOS_VERSION:-26.5}" == 26.5 ]] || {
    echo 'Built-in BearSSL requires xnu-12377.121.6 (macOS 26.5)' >&2
    exit 1
}
[[ "$(git rev-parse HEAD)" == "ac9718fb1af618d5ce8678d0dc6e8a58f252216f" ]] || {
    echo 'Unexpected XNU revision (expected xnu-12377.121.6 ac9718fb)' >&2
    exit 1
}

bearssl_sha=7bea48e5e850ab4cafbe68d3765cdaba13a86d6f
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git init -q "$tmp/repo"
git -C "$tmp/repo" fetch -q --depth 1 \
    https://www.bearssl.org/git/BearSSL "$bearssl_sha"
git -C "$tmp/repo" checkout -q FETCH_HEAD
[[ "$(git -C "$tmp/repo" rev-parse HEAD)" == "$bearssl_sha" ]]

python3 - "$tmp/repo" <<'PY'
import hashlib
import json
import shutil
import sys
from pathlib import Path

source = Path(sys.argv[1]).resolve()
dest = Path('libkern/crypto/a51_bearssl')
if dest.exists():
    raise SystemExit(f'refusing to overwrite existing BearSSL: {dest}')
(dest / 'src/symcipher').mkdir(parents=True)

shutil.copytree(source / 'inc', dest / 'inc')
for name in ('inner.h', 'config.h'):
    shutil.copyfile(source / 'src' / name, dest / 'src' / name)

header = dest / 'src/inner.h'
text = header.read_text()
if text.count('#include <limits.h>') != 1:
    raise SystemExit('Pinned BearSSL inner header changed')
header.write_text(text.replace(
    '#include <limits.h>',
    '#if defined(KERNEL)\n#include <machine/limits.h>\n#else\n#include <limits.h>\n#endif'))

for name in ('aes_ct', 'aes_ct_enc', 'aes_ct_dec', 'aes_ct_cbcenc', 'aes_ct_cbcdec'):
    shutil.copyfile(source / 'src/symcipher' / f'{name}.c',
                    dest / 'src/symcipher' / f'{name}.c')
for name in ('hash/md5.c', 'codec/dec32le.c', 'codec/enc32le.c'):
    output = dest / 'src' / name
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / 'src' / name, output)
shutil.copyfile(source / 'LICENSE.txt', dest / 'LICENSE.txt')

def hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

data = {'format': 2,
        'source_commit': '7bea48e5e850ab4cafbe68d3765cdaba13a86d6f',
        'upstream': 'https://www.bearssl.org/git/BearSSL',
        'files': hashes(dest)}
(dest / 'a51-provider.json').write_text(
    json.dumps(data, sort_keys=True, indent=2) + '\n')
print('staged BearSSL AES/MD5 into libkern/crypto/a51_bearssl')
PY
