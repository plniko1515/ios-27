#!/usr/bin/env python3
"""Rename B2L tokens inside generated patch files and their names."""
import sys
from pathlib import Path

d = Path(sys.argv[1])
pairs = [('B2L', 'A51'), ('b2l', 'a51'), ('beyond2lte', 'a51'),
         ('G975F', 'A515F'), ('exynos9820', 'exynos9611'), ('SM-G975F', 'SM-A515F')]
for p in sorted(d.glob('*.patch'), key=lambda x: len(str(x)), reverse=True):
    text = p.read_text(encoding='utf-8', errors='replace')
    new = text
    for old, repl in pairs:
        new = new.replace(old, repl)
    if new != text:
        p.write_text(new, encoding='utf-8')
    name = p.name
    for old, repl in pairs:
        name = name.replace(old, repl)
    if name != p.name:
        p.rename(p.with_name(name))
print('renamed patches in', d)
