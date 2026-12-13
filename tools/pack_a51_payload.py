#!/usr/bin/env python3
"""Pack the A51 XNU payload.bin (kernel Mach-O + A51 ADT + boot-args).

Wraps mkpayload.py (SWEETXNU v1 format consumed by XNULOADER v3 in the
A51 UEFI tree) with the A51 defaults:

  * ADT from mkadt_a51.py (512 MiB window at 0x91000000 by default,
    --bank2 for the second DRAM bank),
  * boot-args from the B2L XnuLoader defaults, renamed to A51.

Usage:
  python3 pack_a51_payload.py KERNEL_MACHO OUT payload.bin
  python3 pack_a51_payload.py KERNEL_MACHO OUT payload.bin --bank2
  python3 pack_a51_payload.py KERNEL_MACHO OUT payload.bin --cpus 1
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

DEFAULT_CMDLINE = (
    "-v debug=0x14e serial=3 cpus={cpus} keepsyms=1 -enable_kprintf_spam "
    "rd=a51-userdata a51_root_rw=1 a51_unsealed_root=1 a51_arm64e_compat=1 "
    "a51_pacga_siphash=1 a51_pacga_pair=1 cs_enforcement_disable=1 "
    "launchd_unsecure_cache=1 a51_system_log=1 a51_native_cache=1 a51_diag=1 "
    "a51_userspace_bootstrap=1 exception_log_max_pid=4096"
)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('kernel', type=Path, help='DXB kernel.development.a51 Mach-O')
    ap.add_argument('out', type=Path, help='payload.bin to write')
    ap.add_argument('--adt', type=Path, help='prebuilt ADT (default: generate one)')
    ap.add_argument('--bank2', action='store_true', help='use second DRAM bank in ADT')
    ap.add_argument('--bank2-mb', type=int, default=1536)
    ap.add_argument('--cpus', type=int, default=8)
    ap.add_argument('--cmdline', help='override boot-args entirely')
    ap.add_argument('--ramdisk', type=Path, help='root image for md0 (rd=md0)')
    args = ap.parse_args()

    adt_path = args.adt
    if adt_path is None:
        adt_path = args.out.with_name('a51.adt')
        cmd = [sys.executable, str(HERE / 'mkadt_a51.py'), str(adt_path)]
        if args.bank2:
            cmd += ['--bank2', '--bank2-mb', str(args.bank2_mb)]
        subprocess.run(cmd, check=True)

    cmdline = args.cmdline or DEFAULT_CMDLINE.format(cpus=args.cpus)
    mk = [sys.executable, str(HERE / 'mkpayload.py'),
          str(args.kernel), str(adt_path), str(args.out),
          '--cmdline', cmdline]
    if args.ramdisk:
        mk += ['--ramdisk', str(args.ramdisk)]
    subprocess.run(mk, check=True)
    print(f'payload: {args.out} ({args.out.stat().st_size} bytes)')


if __name__ == '__main__':
    main()
