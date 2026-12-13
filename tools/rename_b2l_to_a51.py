#!/usr/bin/env python3
"""Systematically rename B2L -> A51 in the transformed XNU tree."""
import sys
import shutil
from pathlib import Path

src = Path(sys.argv[1])
dst = Path(sys.argv[2])
if dst.exists():
    shutil.rmtree(dst)
shutil.copytree(src, dst, ignore=shutil.ignore_patterns('.git', 'out', '__pycache__'))

pairs = [
    ('B2L', 'A51'), ('b2l', 'a51'),
    ('beyond2lte', 'a51'), ('BEYOND2LTE', 'A51'),
    ('G975F', 'A515F'), ('exynos9820', 'exynos9611'),
    ('Exynos9820', 'Exynos9611'), ('SM-G975F', 'SM-A515F'),
]

# Rename files first (deepest first so parent dirs don't break paths).
paths = sorted(dst.rglob('*'), key=lambda p: len(p.parts), reverse=True)
for p in paths:
    if not p.exists():
        continue
    new_name = p.name
    for old, new in pairs:
        new_name = new_name.replace(old, new)
    if new_name != p.name:
        try:
            p.rename(p.with_name(new_name))
        except OSError:
            pass

TEXT = {'.c', '.h', '.cpp', '.S', '.s', '.py', '.sh', '.dsc', '.fdf',
        '.inc', '.toml', '.json', '.md', ''}
for p in dst.rglob('*'):
    if not p.is_file() or p.suffix not in TEXT:
        continue
    try:
        text = p.read_text(encoding='utf-8')
    except (UnicodeDecodeError, OSError):
        continue
    new = text
    for old, repl in pairs:
        new = new.replace(old, repl)
    if new != text:
        p.write_text(new, encoding='utf-8')

print('renamed tree:', dst)
