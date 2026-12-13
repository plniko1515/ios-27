# Integracja XNULOADER v3 z UEFI A51 — co zrobiłem

Drzewo: `C:\Users\Niko\Downloads\edk2-exynos-backup-20261104\edk2-exynos`

## Zmiany (już zapisane)

1. `GPLDrivers/Library/SimpleInit/src/main/xnuloader_launch.c` (NOWY)
   - `StartXnuLoader()` wywołuje `gBS->LoadImage()` na `gXnuLoaderData[]`
     (68 096 B, PE32+ AArch64, `XNULOADER v3`) i `gBS->StartImage()`.
   - Jeśli loader zawiedzie, `post_main()` leci dalej do zwykłego menu SimpleInit.

2. `GPLDrivers/Library/SimpleInit/src/main/SimpleInitMain.inf`
   - `-DENABLE_XNULOADER=1` w `CC_FLAGS`,
   - `-DXNU_PAYLOAD_FILE="/mnt/c/.../payload.bin"` w `ASM_FLAGS`
     (EDK2 assembler ma CWD = katalog buildu, więc `.incbin` potrzebuje pełnej ścieżki),
   - dodana biblioteka `UefiBootServicesTableLib`,
   - dodane źródła: `xnuloader_data.c`, `payload_data.S`, `xnuloader_launch.c`.

3. `GPLDrivers/Library/SimpleInit/src/main/uefimain.c`
   - `extern StartXnuLoader()` i wywołanie na początku `post_main()`.

4. `GPLDrivers/Library/SimpleInit/src/main/payload_data.S`
   - `.incbin XNU_PAYLOAD_FILE` zamiast twardego `/home/niko/...`.

5. `GPLDrivers/Library/SimpleInit/src/main/payload.bin`
   - **PLACEHOLDER** (tekst). Trzeba zastąpić prawdziwym payloadem z `mkpayload.py`.

## Co jest nadal niezrobione (blokery)

- [ ] **Prawdziwy payload.bin** — XNU Mach-O + ADT + boot-args zbudowany przez
      `ios-a5xelte/tools/mkpayload.py`, ale z konfiguracją A51:
      GIC `0x12301000/0x12302000`, timer 26 MHz, CPU 4×A53+4×A73,
      RAM 3 banki po 2 GiB, panel 1080×2400.
- [ ] **Odkrycie payloadu przez loader** — skompilowany `XNULOADER v3` ma stringi
      `ufs: part %s`, `userdata`, `etc/ramfb`, `no kernel in payload`. Nie wiadomo,
      czy czyta `gXnuPayloadData` z aplikacji, czy z GPT. To trzeba zweryfikować
      po pierwszym buildzie z logu.
- [ ] **Zbudowanie XNU** — workflow `ios-a5xelte/.github/workflows/xnu.yml`
      (`blacktop/darwin-xnu-build`, macOS 26.5 → xnu-12377) z nowym
      `MACHINE_CONFIG=A51`.
- [ ] **Niespójność FD** — `configs/exynos9611.conf` i FDF mówią `0x900000`,
      ale `PlatformMemoryMapLib.c` i stary `boot-a51.tar` mają `0x700000`.
      Trzeba ujednolicić i przebudować BootShim (`make UEFI_BASE=0x90000000 UEFI_SIZE=<nowy>`).
- [ ] **Kod debugowy** — 6× `gBS->Stall(2000000)` w `uefimain.c`, 5 s stall
      i cyan paint w `ExynosUfsHcDxe.c`. Do usunięcia po pierwszym logu.
- [ ] **xHCI wyłączony** do bisectu shell crash (linia 139 FDF).
- [ ] **`boot-a51.tar` jest stale** (7 MB, brak DTB). Po buildzie przepakować.

## Jak zbudować (WSL Ubuntu)

```bash
cd /mnt/c/Users/Niko/Downloads/edk2-exynos-backup-20261104/edk2-exynos
chmod +x build.sh tools/BootShim/Makefile   # kopia zgubiła bit +x
sudo apt install -y clang nasm iasl uuid-dev gettext
./build.sh --device a51          # RELEASE
# debug: ./build.sh --device a51 -r DEBUG
```

Wynik: `FV/exynos9611_UEFI.fd` + `boot.img` z BootShimem.

## Jak flashować (tylko BOOT!)

```
adb shell dd if=/dev/block/by-name/boot of=/sdcard/boot.stock.img
adb pull /sdcard/boot.stock.img          # KOPIA ZAPASOWA
# potem Odin AP: boot.img  LUB  TWRP -> flash boot.img
```

Nigdy nie pisz `efs`, `sec_efs`, `param`, `uh`, `vbmeta`, `bootloader`.

## Status

To jest **podłączony szkielet**, nie bootowalny system. Pierwszy build i pierwszy
log z ekranu/ramoops powie, czy loader w ogóle startuje i gdzie szuka payloadu.
Nie flashuj bez kopii BOOT.
