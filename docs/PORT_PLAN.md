# Plan portu B2L → A51 (konkretne pliki)

Mapa powstała z przeczytania całego repo `a51-ios-port`. 59 patchy w `prepare-xnu.sh`.
Poniżej tylko miejsca zależne od SoC — resztę patchy (ARM64e, AMFI, HFS, keystore) można zostawić.

## WP1 — UEFI (bloker nr 1)

Cel: `S-Boot → BootShim → UEFI(9611) → XnuLoader → XNU`.

| Co | Skąd wzorzec | Co zmienić |
|---|---|---|
| `Platforms/Samsung/a51Pkg/` | `beyond2ltePkg/` | dsc/fdf, mapa pamięci, FD_BASE, keypad |
| `Silicon/Samsung/S5E9611Pkg/` | `S5E9820Pkg` (B2L) / `S5E9810Pkg` (S9) | GIC `0x12301000`, UFS `0x13520000`, DECON `0x148B0000`, HSI2C `0x110C0000` |
| `Resources/Configs/a51.toml` | `beyond2lte.toml` | panel 1080×2400, format boot.img |
| `Resources/DTBs/a51.dtb` | stock firmware A51 | DTB z `dt.img` + overlay `dtbo.img` z telefonu |
| BootShim | `BootShim.S` | FD_BASE/FD_SIZE z nowej mapy pamięci |
| sterownik UFS | `UfsDxe` + `ufs-exynos.c` | UNIPRO/PHY init dla 9611 |

Splatki: `scripts/prepare-boot-firmware.py` (ścieżki `beyond2ltePkg`, `S5E9820Pkg`, `B2LTouchDxe`, maski timerów PPI 27/30), `scripts/build-boot-firmware.sh` (`DSC_PATH`, `FD_BASE`).

**Bez tego nie ma czego flashować — nawet jeśli XNU się zbuduje.**

## WP2 — XNU board config

| Plik | Zmiana |
|---|---|
| `xnu-overlay/pexpert/arm64/B2L.h` | `B2L_GICD_PA 0x12301000`, `B2L_GICC_PA 0x12302000`, `B2L_TIMER_INTID 27`, `B2L_COUNTER_HZ 26000000`, nowy `DisplayReserved` |
| `common/smp/b2l_cpu_topology.h` | 2 klastry po 4: `c<4?0:1`, core `c<4?c:c-4`, typy `E`/`P` |
| `xnu-overlay/osfmk/arm64/b2l_cpu_affinity.h` | A53 `0xD03`, A73 `0xD09`, mapowanie `0x000..0x003` i `0x100..0x103`, usunąć M4 |
| `xnu-overlay/iokit/Kernel/arm/B2LCPU.cpp` | maski `0x0f`/`0xf0`, 2 klastry, nazwy „Exynos 9611 Cortex-A53/A73", `static_assert(MAX_CPUS==8)` zostaje |
| `patches/0049/0050/0053` | MAX_CPUS 8 bez M4, brak 3 tierów, `+pan` do weryfikacji na A53/A73 |
| `common/memory/b2l_ram_ranges.h` (×2) | allowlist pod 6 GiB / 3 banki |
| `uefi/XnuLoader/Arena.h` | `0x900000000..0x9FD800000` zostaje, `B2L_MAX_ARENA` 4 GiB → ~2 GiB |
| `uefi/XnuLoader/DeviceTree.c` | `compatible="samsung,a51"`, `arm-io="samsung,exynos9611"`, nowy `target-type`, `disp0="samsung,a51-display"`, 2 klastry w `/cpus`, 1080×2400 |
| `uefi/XnuLoader/XnuLoader.c` | próg `GetVideo()` 1184×864 → 1080×800; napisy „a51"; `cpus=8` |
| `xnu-overlay/iokit/Kernel/arm/B2LInput.cpp` | GPIO `0x11850000`, HSI2C `0x110C0000`, sterownik Melfas zamiast sec_ts |
| `scripts/package-boot.py` | `--board a51`, model `SM-A515F`, plik `a51.dtb`, tar `a51-xnu-boot.tar` |
| `scripts/pull-b2l-log*.py` | `ro.product.device == 'a51'` |

## WP3 — build (Twój macOS runner)

- `scripts/fetch-xnu.sh` → pin `ac9718fb1af618d5ce8678d0dc6e8a58f252216f`.
- `scripts/prepare-xnu.sh` → 59 patchy + overlay.
- `scripts/build-kernel.sh` → **wymaga KDK 26.5 (build 25F71) i Xcode 27.1**. Bez KDK się nie zbuduje — runner GitHub go nie ma. Trzeba wrzucić KDK jako secret/artifact albo użyć własnego Maca.
- `scripts/build-efi.sh` → EDK2 + CLANGPDB (może iść w WSL/Linux).
- `scripts/package-boot.py` → boot.img z trailera `B2LXNU02`.

## WP4 — testy (zmienić oczekiwane stałe)

`tests/device_tree_test.c`, `arena_test.c`, `cpu_affinity_test.c`, `test_edge_topology.py`, `test-ram-ranges.py`, `secondary_entry_test.c`, `test_prepare_boot_firmware.py`, potem `scripts/test-loader.sh`.

## WP5 — flash i pętla bring-up

1. Kopia zapasowa: `adb shell dd if=/dev/block/sda12 of=/sdcard/boot.orig.img; adb pull ...`.
2. Flash przez TWRP/ Odin (tylko BOOT, nigdy `efs`/`param`/`uh`).
3. Logi: `scripts/pull-b2l-log.py` po zmianie device gate.
4. Iteracja: GIC → timer → CPU0 → SMP → UFS → framebuffer → dotyk → userspace.

## Realistyczny porządek

WP1 (UEFI), potem WP2+WP4 równolegle, WP3 gdy jest KDK, WP5 na końcu.
Każdy z WP1–WP2 to osobny projekt; nie wykonam ich w jednej sesji.
