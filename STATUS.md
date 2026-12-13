# Status — port iOS 27 (xnu-12377) na Galaxy A51 (SM-A515F, Exynos 9611)

Ostatnia aktualizacja: 2026-12-13

## Co działa (zweryfikowane)

- Telefon: SM-A515F w TWRP, `boot` = `/dev/block/sda12` (59 MiB), kopia lokalna `boot_a51.img`.
- CPU0–3 = Cortex-A53 (part 0xd03) — potwierdzone z `/proc/cpuinfo` na telefonie.
- Adresy 9611 z DTS kernela universal9611: GICD `0x12301000`, GICC `0x12302000`,
  timer INTID 27 / 26 MHz, UFS `0x13520000` (VS `0x13521100`), DECON_F `0x148B0000`,
  DSIM `0x148E0000`, pinctrl `0x11850000`, HSI2C0 `0x110C0000`, RAM 3×2 GiB.
- **186/186 patchy aplikuje się czysto** na pristine xnu-12377.121.6
  (59 patchy B2L + 127 overlay, wszystkie ścieżki policyjne zweryfikowane lokalnie w WSL).
- Skrypty stage (DXB `patches/*.sh`) działają: libpthread-539.100.4, BearSSL,
  HFS-715.120.4 są pobierane ze zpinowanych commitów i podmieniane do drzewa XNU.

## Build CI (GitHub Actions, macOS, DXB)

- Run #1 (49123637356): FAIL — wszystkie patche odrzucane. Przyczyna: 6 sedów DXB
  w `patches()` edytowało te same linie, które edytuje patch 0001
  (`make_symbol_aliasing.sh`, `MakeInc.def`) PRZED aplikacją patchy.
- Fix: workflow przenosi te sedy po pętlę patchy w `build.sh` DXB
  i ustawia `A51_DEPSROOT=$WORKSPACE/dxb/fakeroot`.
  Zweryfikowane lokalnie: po patchach sedy DXB nadal działają
  (LDFLAGS/INCFLAGS/MIG → fakeroot; availability pokrywa `A51_DEPSROOT`).
- Run #2 (49124256388, 7f555f6): w trakcie.

## Następne kroki (po zielonym buildzie kernela)

1. Pobrać artefakt `xnu-a51-kernel` (`kernel.development.a51`).
2. `tools/pack_a51_payload.py` → `payload.bin` (SWEETXNU v1 + ADT + boot-args).
3. Wstawić `payload.bin` do UEFI (SimpleInit `payload_data.S` już podłączony),
   przebudować `boot.img` (FD 9 MiB — ujednolicić z `PlatformMemoryMapLib`).
4. Kopia zapasowa BOOT z telefonu → flash TYLKO `boot` → pierwszy log.

## Czego jeszcze NIE ma

- Bootowalnego obrazu iOS na A51 (build kernela w toku, payload nie zbudowany).
- Sterownika dotyku Melfas (jest sec_ts z B2L — inny protokół).
- Ujednolicenia FD_SIZE (FDF/conf 9 MiB vs mapa pamięci/stary tar 7 MiB).
