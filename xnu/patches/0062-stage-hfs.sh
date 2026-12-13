#!/bin/bash
# dxb runs patches/*.sh from the XNU source root before applying *.patch.
# Stages pinned Apple OSS HFS (hfs-715.120.4) into bsd/a51_hfs/upstream for the
# explicitly unencrypted A51 root. Adapted from beyond2lte-ios
# scripts/stage-hfs.py (dest and board macro renamed B2L->A51).
set -euo pipefail

case "${MACHINE_CONFIG:-}" in
    A51) ;;
    *) exit 0 ;;
esac
[[ "${MACOS_VERSION:-26.5}" == 26.5 ]] || {
    echo 'Built-in HFS requires xnu-12377.121.6 (macOS 26.5)' >&2
    exit 1
}
[[ "$(git rev-parse HEAD)" == "ac9718fb1af618d5ce8678d0dc6e8a58f252216f" ]] || {
    echo 'Unexpected XNU revision (expected xnu-12377.121.6 ac9718fb)' >&2
    exit 1
}

hfs_sha=124b970fd5390f1c2cd6f985478616a04f6eeb1f
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git init -q "$tmp/repo"
git -C "$tmp/repo" fetch -q --depth 1 \
    https://github.com/apple-oss-distributions/hfs.git "$hfs_sha"
git -C "$tmp/repo" checkout -q FETCH_HEAD
[[ "$(git -C "$tmp/repo" rev-parse HEAD)" == "$hfs_sha" ]]

python3 - "$tmp/repo" <<'PY'
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

source = Path(sys.argv[1]).resolve()
dest = Path('bsd/a51_hfs/upstream')
if dest.exists():
    raise SystemExit(f'refusing to overwrite existing HFS: {dest}')
dest.parent.mkdir(parents=True, exist_ok=True)

for directory in ('core', 'hfs_encodings'):
    shutil.copytree(source / directory, dest / directory)

path = dest / 'core/hfs_iokit.h'
text = path.read_text()
include = '#include <AppleKeyStore/AppleKeyStoreFSServices.h>\n'
first = 'int hfs_unwrap_key('
if text.count(include) != 1 or text.count(first) != 1 or text.count('__END_DECLS') != 1:
    raise SystemExit('Pinned HFS key-service header changed')
text = text.replace(include, '#if CONFIG_PROTECT\n' + include + '#endif\n')
begin, end = text.index(first), text.index('__END_DECLS')
text = text[:begin] + '#if CONFIG_PROTECT\n' + text[begin:end] + '#endif\n' + text[end:]
path.write_text(text)

sdk = subprocess.check_output(
    ['xcrun', '--sdk', 'macosx', '--show-sdk-path'], text=True).strip()
header = Path(sdk) / 'usr/include/TargetConditionals.h'
if not header.is_file():
    raise SystemExit('Public SDK TargetConditionals.h is missing')
shutil.copyfile(header, dest / 'TargetConditionals.h')

def unencrypted_getattr(text):
    """Revision 1: historical read-only query hook for the unencrypted root."""
    start = text.index('#if CONFIG_PROTECT\n\tif (VATTR_IS_ACTIVE(vap, va_dataprotect_class))')
    end = text.index('\n#endif', start) + len('\n#endif')
    old = text[start:end]
    if 'CP_CLASS(cp->c_cpentry->cp_pclass)' not in old or old.count('VATTR_SET_SUPPORTED') != 1:
        raise SystemExit('Pinned HFS protection getattr changed')
    new = old.replace('#if CONFIG_PROTECT',
                      '#if CONFIG_PROTECT || defined(ARM64_BOARD_CONFIG_A51)', 1)
    line = next(l for l in old.splitlines() if 'vap->va_dataprotect_class =' in l)
    new = new.replace(
        line,
        '#if CONFIG_PROTECT\n' + line +
        '\n#else\n\t\tvap->va_dataprotect_class = 0; /* explicitly unencrypted */\n#endif')
    return text[:start] + new + text[end:]

def upgrade_to_none(root):
    """Revision 2: report explicit FileProtectionNone (class D)."""
    path = root / 'core/hfs_vnops.c'
    text = path.read_text()
    text = unencrypted_getattr(text)
    old = 'vap->va_dataprotect_class = 0; /* explicitly unencrypted */'
    if text.count(old) != 1:
        raise SystemExit('Pinned A51 unencrypted HFS query changed')
    text = text.replace(old,
        'vap->va_dataprotect_class = PROTECTION_CLASS_D; /* FileProtectionNone */')
    text = text.replace('#include <sys/namei.h>',
                        '#include <sys/namei.h>\n#include <sys/content_protection.h>', 1)
    begin = text.index('int\nhfs_vnop_setattr(')
    at = text.index('\torig_ctime = VTOC(vp)->c_ctime;', begin)
    check = """#if defined(ARM64_BOARD_CONFIG_A51) && !CONFIG_PROTECT
    /* The explicitly unencrypted A51 volume can satisfy only None. Never
     * acknowledge an encrypted protection class or persist a fake class. */
    int class_error = hfs_a51_unencrypted_setclass(vap);
    if (class_error) return class_error;
#endif

"""
    text = text[:at] + check + text[at:]
    helper = """#if defined(ARM64_BOARD_CONFIG_A51) && !CONFIG_PROTECT
static int hfs_a51_unencrypted_setclass(struct vnode_attr *vap)
{
    if (!VATTR_IS_ACTIVE(vap, va_dataprotect_class)) return 0;
    if (vap->va_dataprotect_class != PROTECTION_CLASS_D) return ENOTSUP;
    VATTR_SET_SUPPORTED(vap, va_dataprotect_class);
    return 0;
}
#endif

"""
    text = text[:begin] + helper + text[begin:]
    path.write_text(text)

upgrade_to_none(dest)

def hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

# Recompute after the upgrade so the manifest matches the tree.
import json
data = {'format': 1, 'release': 'hfs-715.120.4',
        'source_commit': '124b970fd5390f1c2cd6f985478616a04f6eeb1f',
        'upstream': 'https://github.com/apple-oss-distributions/hfs.git',
        'unencrypted_getattr_revision': 2,
        'files': hashes(dest)}
(dest / 'a51-provider.json').write_text(
    json.dumps(data, indent=2, sort_keys=True) + '\n')
print('staged hfs-715.120.4 into bsd/a51_hfs/upstream')
PY
