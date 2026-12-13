#!/usr/bin/env python3
"""
Mechaniczny pierwszy krok portu B2L (9820) -> A51 (9611).

Kopiuje drzewo beyond2lte-ios i wykonuje JAWNE, sprawdzalne podstawienia
stałych sprzętowych. To NIE jest kompletny port: część zmian (CPU topology,
Melfas zamiast sec_ts, nowa platforma UEFI, DTB) wymaga ręcznej pracy —
zostały wypisane w raporcie jako TODO.

Użycie:
  python3 tools/port_b2l_to_a51.py --source ../a51-ios-port --out work/a51-xnu
  python3 tools/port_b2l_to_a51.py --source ../a51-ios-port --out work/a51-xnu --apply
"""
import argparse
import json
import os
import shutil
from pathlib import Path

# (stara wartosc, nowa wartosc, powod)
REPLACEMENTS = [
    ("0x10101000", "0x12301000", "GICD: 9820 -> 9611"),
    ("0x10102000", "0x12302000", "GICC: 9820 -> 9611"),
    ("samsung,exynos9820", "samsung,exynos9611", "SoC compatible"),
    ("samsung,beyond2lte", "samsung,a51", "board compatible"),
    ("beyond2lte-display", "a51-display", "display IONameMatch"),
    ("0x15850000", "0x11850000", "GPIO/pinctrl base"),
    ("0x104b0000", "0x110C0000", "HSI2C0 base"),
    ("0x13D60000", "0x13520000", "UFS HCI base"),
    ("0x19030000", "0x148B0000", "DECON_F base"),
    ("0x19080000", "0x148E0000", "DSIM base"),
    ("1440", "1080", "panel width"),
    ("3040", "2400", "panel height"),
    ("5760", "4320", "panel stride (1080*4)"),
    ("1184", "1080", "GetVideo min width"),
    ("864", "800", "GetVideo min height"),
]

# Pliki, w ktorych WOLNO wykonac zamiany (zeby nie ruszac np. historii w docs).
TEXT_SUFFIXES = {".c", ".h", ".cpp", ".S", ".s", ".py", ".sh", ".dsc", ".fdf", ".inc", ".toml", ".json", ""}

MANUAL_TODO = [
    "Nowa platforma UEFI S5E9611Pkg / a51Pkg (WP1) — nie da sie wygenerowac automatem.",
    "CPU topology: 3 klastry E/M/P -> 2 klastry A53/A73; MIDR 0xD03/0xD09.",
    "Dotyk: sec_ts -> Melfas (inny protokol, inne rejestry).",
    "target-type 'D94' -> wlasciwy target A51 (do ustalenia z DTB/telefonu).",
    "RAM: zrzut live DTB z A51 zamiast beyond2lte-8g-dt.json (6 GiB / 3 banki).",
    "DisplayReserved: nowe okno pamieci z firmware'u A51.",
    "UFS vendor GUID w BootDevicePath.h — sprawdzic w a51 UfsDxe.",
    "package-boot.py: --board a51, model SM-A515F, a51.dtb, nazwa tar.",
    "Testy: zaktualizowac oczekiwane stale w tests/.",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="katalog z klonem beyond2lte-ios")
    ap.add_argument("--out", required=True, help="katalog wyjsciowy")
    ap.add_argument("--apply", action="store_true", help="faktycznie zapisz zmiany (domyslnie tylko suchy bieg)")
    args = ap.parse_args()

    src = Path(args.source)
    out = Path(args.out)
    if not src.is_dir():
        raise SystemExit(f"Brak katalogu zrodlowego: {src}")

    # Suchy bieg czyta prosto ze zrodla i nic nie kopiuje.
    work_root = out if args.apply else src
    if args.apply:
        if not out.exists():
            shutil.copytree(src, out, ignore=shutil.ignore_patterns(".git", "out", "__pycache__"))
            print(f"Skopiowano {src} -> {out}")
        else:
            print(f"Uzywam istniejacego katalogu: {out}")

    changes = []
    for path in work_root.rglob("*"):
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="strict")
        except (UnicodeDecodeError, OSError):
            continue
        original = text
        rel = str(path.relative_to(work_root))
        # Nie ruszaj dokumentacji historycznej ani logow.
        # Wektory testowe ARM64e to liczby, nie rozdzielczosc — nie ruszaj ich.
        if rel.startswith("docs/") or rel.startswith("tests\\arm64e") or rel.startswith("tests/arm64e") or "tests/test_package" in rel:
            continue
        hits = []
        for old, new, why in REPLACEMENTS:
            n = text.count(old)
            if n:
                text = text.replace(old, new)
                hits.append({"from": old, "to": new, "count": n, "why": why})
        if text != original:
            changes.append({"file": rel, "replacements": hits})
            if args.apply:
                path.write_text(text, encoding="utf-8")

    report = {
        "source": str(src),
        "out": str(out),
        "mode": "apply" if args.apply else "dry-run",
        "changed_files": len(changes),
        "changes": changes,
        "manual_todo": MANUAL_TODO,
        "warning": "To jest mechaniczny pierwszy krok. Nie flashuj wygenerowanego obrazu bez review i WP1.",
    }
    report_path = Path("port-report.json")
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Zmienione pliki: {len(changes)} (tryb: {report['mode']})")
    print(f"Raport: {report_path}")
    for todo in MANUAL_TODO:
        print("  TODO:", todo)


if __name__ == "__main__":
    main()
