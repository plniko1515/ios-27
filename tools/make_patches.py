#!/usr/bin/env python3
"""Convert the A51 XNU overlay tree into git patches for blacktop/darwin-xnu-build."""
import sys
from pathlib import Path

src_root = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
out_dir.mkdir(parents=True, exist_ok=True)

MAPPING = {
    'xnu-overlay': '',
    'common/smp': 'iokit/Kernel/arm',
    'common/cache': 'bsd/kern',
}

n = 0
for prefix, dest in MAPPING.items():
    base = src_root / prefix
    if not base.is_dir():
        continue
    for p in sorted(base.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(base).as_posix()
        target = f'{dest}/{rel}' if dest else rel
        lines = p.read_text(encoding='utf-8', errors='replace').splitlines()
        body = ''.join('+' + l + '\n' for l in lines)
        patch = (
            f'diff --git a/{target} b/{target}\n'
            f'new file mode 100644\n'
            f'--- /dev/null\n'
            f'+++ b/{target}\n'
            f'@@ -0,0 +1,{len(lines)} @@\n'
            f'{body}'
        )
        name = f'{3000 + n:04d}-a51-overlay-{rel.replace("/", "_")}.patch'
        (out_dir / name).write_text(patch, encoding='utf-8')
        n += 1

# Copy the existing B2L patch series (already targeting xnu-12377).
b2l = src_root / 'patches'
copied = 0
if b2l.is_dir():
    for p in sorted(b2l.glob('*.patch')):
        (out_dir / p.name).write_bytes(p.read_bytes())
        copied += 1

print(f'generated overlay patches: {n}, copied B2L patches: {copied}')
