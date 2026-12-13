#!/bin/bash
# dxb runs patches/*.sh from the XNU source root before applying *.patch.
# Stages pinned Apple OSS libpthread-539.100.4 (paired with xnu-12377.121.6)
# into bsd/pthread/a51_libpthread for the built-in A51 pthread provider.
# Adapted from beyond2lte-ios scripts/stage-libpthread.py (dest renamed B2L->A51).
set -euo pipefail

case "${MACHINE_CONFIG:-}" in
    A51) ;;
    *) exit 0 ;;
esac
[[ "${MACOS_VERSION:-26.5}" == 26.5 ]] || {
    echo 'Built-in libpthread requires xnu-12377.121.6 (macOS 26.5)' >&2
    exit 1
}
[[ "$(git rev-parse HEAD)" == "ac9718fb1af618d5ce8678d0dc6e8a58f252216f" ]] || {
    echo 'Unexpected XNU revision (expected xnu-12377.121.6 ac9718fb)' >&2
    exit 1
}
[[ -d bsd/pthread ]] || exit 1

pthread_sha=1f4f5265b319111142f1bf3a27d4484ef5a98314
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git init -q "$tmp/repo"
git -C "$tmp/repo" fetch -q --depth 1 \
    https://github.com/apple-oss-distributions/libpthread "$pthread_sha"
git -C "$tmp/repo" checkout -q FETCH_HEAD
[[ "$(git -C "$tmp/repo" rev-parse HEAD)" == "$pthread_sha" ]]

python3 - "$tmp/repo" <<'PY'
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

source = Path(sys.argv[1]).resolve()
dest = Path('bsd/pthread/a51_libpthread')
if dest.exists():
    raise SystemExit(f'refusing to overwrite existing provider: {dest}')

for directory in ('kern', 'private', 'include'):
    shutil.copytree(source / directory, dest / directory)

def replace(file, old, new, count):
    path = dest / 'kern' / file
    text = path.read_text()
    if text.count(old) != count:
        raise SystemExit(f'libpthread source changed: {file}: {old!r}')
    path.write_text(text.replace(old, new))

# Kext source addresses cross the stricter built-in XNU callback ABI.
replace('kern_trace.h', 'vm_kernel_unslide_or_perm_external(ptr,',
        'vm_kernel_unslide_or_perm_external((vm_offset_t)ptr,', 1)
for callback, count in (('psynch_wait_update_owner', 4),
                        ('psynch_wait_complete', 1), ('psynch_wait_wakeup', 2)):
    replace('kern_synch.c', f'pthread_kern->{callback}(kwq,',
            f'pthread_kern->{callback}((uintptr_t)kwq,', count)
replace('kern_support.c', '*kevent_list_out = NULL;', '*kevent_list_out = 0;', 1)
replace('kern_support.c', 'user_addr_t kevent_list = NULL;',
        'user_addr_t kevent_list = 0;', 2)
replace('kern_support.c', 'workq_kevent(p, &th_addrs, NULL,',
        'workq_kevent(p, &th_addrs, 0,', 1)
replace('kern_support.c',
        'panic(__func__ ": thread_set_wq_state failed: %d", error);',
        'panic("%s: thread_set_wq_state failed: %d", __func__, error);', 4)

sdk = subprocess.check_output(
    ['xcrun', '--sdk', 'macosx', '--show-sdk-path'], text=True).strip()
header = Path(sdk) / 'usr/include/TargetConditionals.h'
if not header.is_file():
    raise SystemExit('Public SDK has no TargetConditionals.h')
shutil.copyfile(header, dest / 'TargetConditionals.h')

def hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

data = {'format': 1, 'release': 'libpthread-539.100.4',
        'source_commit': '1f4f5265b319111142f1bf3a27d4484ef5a98314',
        'upstream': 'https://github.com/apple-oss-distributions/libpthread.git',
        'files': hashes(dest)}
(dest / 'a51-provider.json').write_text(
    json.dumps(data, indent=2, sort_keys=True) + '\n')
print('staged libpthread-539.100.4 into bsd/pthread/a51_libpthread')
PY
