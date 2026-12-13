# Mapa sprzętu — Exynos 9611 (A51) vs Exynos 9820 (S10+)

Wszystkie wartości A51 pochodzą z DTS w repo kernela, które podałeś:
`arch/arm64/boot/dts/exynos/exynos9611.dts` oraz
`arch/arm64/boot/dts/samsung/exynos9611-a51_eur_open_*.dts`.
Wartości B2L z `beyond2lte-uefi/HARDWARE.md` i `a51-ios-port/xnu-overlay/pexpert/arm64/B2L.h`.

| Blok | B2L / 9820 (S10+) | A51 / 9611 | Źródło A51 |
|---|---|---|---|
| SoC compatible | `samsung,exynos9820` | `samsung,exynos9611` | `exynos9611.dts` |
| GICD | `0x10101000` (4 KiB) | **`0x12301000`** (4 KiB) | `interrupt-controller@12300000`, linia 3110 |
| GICC | `0x10102000` (4 KiB) | **`0x12302000`** (4 KiB) | j.w. |
| GICH / GICV | — | `0x12304000` / `0x12306000` | j.w. |
| Timer INTID | 27 (PPI virtual) | **27** (PPI 11 → INTID 27) | `arm,armv8-timer`, linia 3122 |
| Counter freq | 26 MHz | **26 MHz** (`0x18cba80` = 26 000 000) | `clock-frequency`, linia 3123 |
| CPU | 4×A55 (0xD05) + 2×A75 (0xD0A) + 2×M4 (0x003) | **4×A53 (0xD03) + 4×A73 (0xD09)** | `cpus`, linie 2820–2905 |
| CPU firmware ID | 0..5, M4 = 0x100/0x101 | 4× A53 `0x000..0x003`, A73 `0x100..0x103` | `reg = <0x0 0x0..0x3>` i `<0x0 0x100..0x103>` |
| RAM | 8 GiB, 4 banki | **6 GiB, 3 banki po 2 GiB**: `0x80000000`, `0x880000000`, `0x900000000` | `memory@…`, linie 2718–2727 |
| UFS | `0x13D60000` (HCI), `0x13D61100` (VS), `0x13D50000` (UNIPRO) | **`0x13520000`** (HCI); VS/UNIPRO do weryfikacji w `ufs-exynos.c` | `idle-ip-list` → `13520000.ufs` |
| DECON_F | `0x19030000` | **`0x148B0000`** | `decon_f@0x148B0000`, linia 5600 |
| DSIM | `0x19080000` | **`0x148E0000`** | `dsim@0x148E0000`, linia 5587 |
| Panel | 1440×3040, stride 5760 | **1080×2400** (`0x438 × 0x960`) | `melfas,display_resolution`, A51 dts linia 2405 |
| Pinctrl/GPIO | `0x15850000` | **`0x11850000`** (alternatywny bank `0x11C20000`) | `pinctrl@11850000`, linia 11 |
| HSI2C0 | `0x104b0000` | **`0x110C0000`** (dalej `0x110D0000`, `0x11D00000` …) | `hsi2c@110C0000` |
| Clock/CMU | `0x1A240000` | **`0x12100000`** (`samsung,exynos9610-clock`) | linia 3130 |
| Touch | `sec_ts`, slave `0x48<<10` | **Melfas** (`melfas,display_resolution`) — inny protokół! | A51 dts |
| BOOT partycja | — | `boot` → `/dev/block/sda12`, 61 865 984 B, header v2, page 2048 | ADB z telefonu |

## Wnioski dla portu

1. **Timer i GICv2**: zmieniamy tylko bazę GIC; INTID 27 i 26 MHz zostają — to upraszcza patch 0001.
2. **CPU**: zamiast 3 klastrów (E/M/P) mamy 2 klastry po 4 rdzenie. Trzeba zmienić `b2l_cpu_topology.h`, `b2l_cpu_affinity.h`, `B2LCPU.cpp` (maski `0x0f`, `0x30`, `0xc0` → `0x0f`, `0xf0`), nazwy i MIDR. Patche 0049/0050/0053 tracą sens w obecnej formie.
3. **RAM**: zamiast 8 GiB mamy 6 GiB w 3 bankach. `Arena.h` (`0x900000000..0x9FD800000`) nadal mieści się w trzecim banku — to dobra wiadomość. Trzeba jednak zmienić `b2l_ram_ranges.h` i `beyond2lte-8g-dt.json` na zrzut z A51.
4. **Wyświetlacz**: mniejsza rozdzielczość i inny panel; `GetVideo()` wymaga ≥1184×864 — 1080×2400 **nie przejdzie** tego progu bez zmiany (`XnuLoader.c:29-31`). Trzeba obniżyć limit szerokości do 1080.
5. **Dotyk**: B2L ma sterownik `sec_ts`; A51 ma Melfas. To nie jest zmiana adresu, tylko inny protokół — największa różnica funkcjonalna po UEFI.
6. **UEFI**: brakuje platformy `S5E9611Pkg` w Mu-Silicium. Trzeba ją stworzyć na wzór `S5E9820Pkg`/`S5E9810Pkg`.

## Jak zweryfikować na żywo (TWRP/ADB)

```
adb shell dd if=/dev/block/by-name/boot of=/sdcard/boot.img
adb shell dd if=/dev/block/by-name/dtbo of=/sdcard/dtbo.img   # kopia zapasowa
adb pull /sdcard/boot.img
adb shell getprop ro.product.device            # a51
adb shell getprop ro.boot.bootloader            # np. U8
cat /proc/cpuinfo                               # MIDR: A53 0x410fd030, A73 0x410fd090
```
