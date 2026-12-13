#!/usr/bin/env python3
"""Build the A51 (SM-A515F, Exynos 9611) ADT for the A51 XNU config.

Derived from ios-a5xelte/tools/mkadt_herolte.py. Addresses come from
arch/arm64/boot/dts/exynos/exynos9611.dts in the universal9611 kernel source
and from the live phone (CPU0 is Cortex-A53, part 0xd03). The kernel is
xnu-12377 (via the B2L patch series renamed to A51), so the bootloader seed
is always 256 bytes.

Identity: iOS 27 (iPhone17,2 / D94) by default, matching beyond2lte-ios.
--ios26 selects the iPhone 11 (N104AP) identity, --ios16 the iPhone X
(D22AP) identity used by the XNULOADER v3 experiments.
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import adt
import mkadt

# XNU RAM window in bank 0, above the UEFI FD (0x90000000 + 9 MiB) and the
# UEFI pool (0x80C50000..), ending below DisplayReserved (0xCA000000).
DRAM_BASE = 0x91000000
DRAM_SIZE = 0x20000000      # 512 MiB, ends at 0xB1000000
# --bank2: the second DRAM bank (memory@880000000), 2 GiB.
BANK2_BASE, BANK2_SIZE = 0x880000000, 0x80000000
SOC_BASE = 0x10000000       # arm-io ranges base; child regs are relative
FB_BASE, FB_WIDTH, FB_HEIGHT = 0xCA000000, 1080, 2400   # UEFI GOP / DisplayReserved
COUNTER_HZ = 26000000


def set_prop(node, name, value):
    for i, (key, flags, _) in enumerate(node.props):
        if key == name:
            node.props[i] = (key, flags, value)
            return
    node.props.append((name, 0, value))


def child(node, name):
    for candidate in node.children:
        if candidate.prop('name') == mkadt.cstr(name):
            return candidate
    raise ValueError(f'missing donor ADT node {name}')


def ensure_child(node, name, props=()):
    """Return the named child, creating it (with props) if the donor lacked it."""
    for candidate in node.children:
        if candidate.prop('name') == mkadt.cstr(name):
            return candidate
    created = mkadt.node(name, list(props))
    node.children.append(created)
    return created


def add_haptics(root):
    """/product/haptics from the iPhone X DeviceTree.d22ap (as in herolte)."""
    product = ensure_child(root, 'product')
    if any(c.prop('name') == mkadt.cstr('haptics') for c in product.children):
        return
    def phandles(n):
        yield int.from_bytes(n.prop('AAPL,phandle') or b'\0\0\0\0', 'little')
        for c in n.children:
            yield from phandles(c)
    handle = max(phandles(root)) + 1
    product.children.append(mkadt.node('haptics', [
        ('AAPL,phandle', mkadt.u32(handle)),
        ('closed-loop', mkadt.u32(1)),
        ('supports-3rd-party-haptics', mkadt.u32(1)),
    ]))


def add_bluetooth_isp(root):
    """Bluetooth + ISP nub nodes under /arm-io (from herolte / Note FE)."""
    arm_io = child(root, 'arm-io')
    names = {c.prop('name') for c in arm_io.children}
    if mkadt.cstr('bluetooth') not in names:
        arm_io.children.append(mkadt.node('bluetooth', [
            ('device_type', mkadt.cstr('bluetooth')),
            ('compatible', mkadt.cstr('bluetooth,n88')),
            ('transport-speed', mkadt.u32(3000000)),
            ('transport-encoding', mkadt.u32(3)),
            ('vendor-id', mkadt.u32(0x05ac)),
            ('product-id', mkadt.u32(0x12a0)),
            ('coex', mkadt.u32(2)),
            ('local-mac-address', bytes((0x02, 0x48, 0x45, 0x52, 0x4f, 0x02))),
        ]))
    if mkadt.cstr('isp') not in names:
        arm_io.children.append(mkadt.node('isp', [
            ('camera-rear', mkadt.u32(1)),
            ('camera-front', mkadt.u32(1)),
        ]))


def build(canvas=(FB_WIDTH, FB_HEIGHT), dram=(DRAM_BASE, DRAM_SIZE),
          scale=3, identity='ios27', donor=None):
    # xnu-12377 wants a 256-byte bootloader seed.
    root = mkadt.build(seed=os.urandom(256), qemu=True, donor=donor)
    if scale == 2:
        set_prop(child(root, 'chosen'), 'display-scale', mkadt.u32(2))
        product = ensure_child(root, 'product')
        set_prop(product, 'artwork-device-subtype', mkadt.u32(1792))
        set_prop(product, 'artwork-scale-factor', mkadt.u32(2))
        canvas = (828, 1792)
    if scale == 8:
        set_prop(child(root, 'chosen'), 'display-scale', mkadt.u32(2))
        product = ensure_child(root, 'product')
        set_prop(product, 'artwork-device-subtype', mkadt.u32(1334))
        set_prop(product, 'artwork-scale-factor', mkadt.u32(2))
        set_prop(ensure_child(root, 'buttons'), 'home-button-type', mkadt.u32(1))
        canvas = (750, 1334)
    # Identity: iOS 27 (iPhone17,2 / D94, as beyond2lte-ios) by default.
    # --ios26 selects the iPhone 11 (N104AP) userland, --ios16 the iPhone X.
    if identity == 'ios16':
        board, machine, target = ('D22AP', 'iPhone10,3', 'D22')
    elif identity == 'ios26':
        board, machine, target = ('N104AP', 'iPhone12,1', 'N104')
    else:
        board, machine, target = ('D94AP', 'iPhone17,2', 'D94')
    set_prop(root, 'compatible', mkadt.cstr(board) + mkadt.cstr(machine) +
             mkadt.cstr('samsung,a51') + mkadt.cstr('samsung,exynos9611') +
             mkadt.cstr('AppleARM'))
    set_prop(root, 'model', mkadt.cstr(machine))
    set_prop(root, 'target-type', mkadt.cstr(target))
    set_prop(root, 'target-sub-type', mkadt.cstr(board))
    chosen = child(root, 'chosen')
    if identity == 'ios26':
        set_prop(chosen, 'chip-id', mkadt.u32(0x8030))      # A13
    # xnu-12377 asserts _unsafe_kernel_text_initialized unless the bootloader
    # says whether it will lock kernel text (machine_routines.c); 1 = read-only.
    set_prop(chosen, 'kernel-ctrr-to-be-enabled', mkadt.u32(1))
    # B2L-derived UFS transport requires the boot LUN from /chosen (LUN 0 on A51).
    set_prop(chosen, 'a51,boot-ufs-lun', mkadt.u32(0))
    set_prop(chosen, 'dram-base', mkadt.u64(dram[0]))
    set_prop(chosen, 'dram-size', mkadt.u64(dram[1]))
    set_prop(chosen, 'firmware-version', mkadt.cstr('a51-entry'))
    set_prop(chosen, 'system-firmware-version', mkadt.cstr('a51-entry'))
    # Synthetic, locally administered MACs (not the phone's): without them
    # MobileGestalt waits for a Wi-Fi/BT driver forever and SpringBoard stalls.
    for name, last in (('wifi0', 1), ('bluetooth0', 2), ('ethernet0', 3)):
        set_prop(chosen, f'mac-address-{name}', bytes((0x02, 0x48, 0x45, 0x52, 0x4f, last)))
    # /product: prefer the real donor node; without an IPSW donor, synthesize
    # the B2L-style minimal set so MobileGestalt still sees a phone product.
    try:
        product = child(root, 'product')
    except ValueError:
        product = ensure_child(root, 'product')
        set_prop(product, 'product-name',
                 mkadt.cstr('iPhone 16 Pro Max' if identity == 'ios27'
                            else 'iPhone 11' if identity == 'ios26'
                            else 'iPhone X'))
        set_prop(product, 'model', mkadt.cstr(machine))
        set_prop(product, 'board-config', mkadt.cstr(board))
        set_prop(product, 'artwork-device-idiom', mkadt.cstr('phone'))
        set_prop(product, 'artwork-device-subtype', mkadt.u32(canvas[1]))
        set_prop(product, 'artwork-scale-factor', mkadt.u32(scale))
        set_prop(product, 'graphics-featureset-class', mkadt.cstr('GLES2,0'))
        set_prop(product, 'graphics-featureset-fallbacks', mkadt.cstr('GLES2,0'))
    set_prop(product, 'artwork-display-gamut', mkadt.cstr('sRGB'))
    add_haptics(root)
    add_bluetooth_isp(root)

    # CPUs: boot CPU is on the A53 cluster (live /proc/cpuinfo: cpu0 part 0xd03).
    # Logical 0..3 = A53 (MPIDR 0x000..0x003), logical 4..7 = A73 (0x100..0x103).
    # Cluster-type chars follow the B2L topology: 'E' = little (A53), 'P' = big (A73).
    cpus = child(root, 'cpus')
    cpu0 = child(cpus, 'cpu0')
    set_prop(cpu0, 'compatible', mkadt.cstr('arm,cortex-a53') + mkadt.cstr('a51,boot-cpu') + mkadt.cstr('ARM,v8'))
    set_prop(cpu0, 'reg', mkadt.u32(0x0))
    set_prop(cpu0, 'cpu-id', mkadt.u32(0))
    set_prop(cpu0, 'cluster-id', mkadt.u32(0))
    set_prop(cpu0, 'die-cluster-id', mkadt.u32(0))
    set_prop(cpu0, 'cluster-core-id', mkadt.u32(0))
    set_prop(cpu0, 'cluster-type', mkadt.u32(ord('E')))
    set_prop(cpu0, 'state', mkadt.cstr('running'))
    set_prop(cpu0, 'timebase-frequency', mkadt.u32(COUNTER_HZ))
    set_prop(cpu0, 'fixed-frequency', mkadt.u32(COUNTER_HZ))
    for logical in range(1, 8):
        big = logical >= 4
        core = logical - 4 if big else logical
        compat = (mkadt.cstr('arm,cortex-a73') if big else mkadt.cstr('arm,cortex-a53')) + \
                 mkadt.cstr('a51,boot-cpu') + mkadt.cstr('ARM,v8')
        cpus.children.append(mkadt.node(f'cpu{logical}', [
            ('device_type', mkadt.cstr('cpu')),
            ('compatible', compat),
            ('reg', mkadt.u32((0x100 | core) if big else core)),
            ('cpu-id', mkadt.u32(logical)),
            ('cluster-id', mkadt.u32(1 if big else 0)),
            ('die-cluster-id', mkadt.u32(1 if big else 0)),
            ('cluster-core-id', mkadt.u32(core)),
            ('cluster-type', mkadt.u32(ord('P') if big else ord('E'))),
            ('l2-cache-id', mkadt.u32(1 if big else 0)),
            ('l3-cache-id', mkadt.u32(0)),
            ('state', mkadt.cstr('stopped')),
            ('timebase-frequency', mkadt.u32(COUNTER_HZ)),
            ('clock-frequency', mkadt.u32(2300000000 if big else 1700000000)),
            ('bus-frequency', mkadt.u32(100000000)),
            ('memory-frequency', mkadt.u32(1794000000)),
            ('peripheral-frequency', mkadt.u32(COUNTER_HZ)),
            ('fixed-frequency', mkadt.u32(COUNTER_HZ)),
        ]))

    arm_io = child(root, 'arm-io')
    set_prop(arm_io, 'device_type', mkadt.cstr('a51-io'))
    set_prop(arm_io, 'compatible', mkadt.cstr('samsung,exynos9611-io') +
             mkadt.cstr('samsung,exynos9611') + mkadt.cstr('arm-io'))
    # Peripherals live in 0x10000000..0x1FFFFFFF on the 9611.
    set_prop(arm_io, 'ranges', mkadt.u64(0, SOC_BASE, 0x10000000))
    arm_io.children = [n for n in arm_io.children if n.prop('name') == mkadt.cstr('wdt')]
    # GICv2 (exynos9611.dts interrupt-controller@12300000):
    # GICD 0x12301000, GICC 0x12302000. Regs are relative to the ranges base.
    arm_io.children.append(mkadt.node('gic', [
        ('compatible', mkadt.cstr('arm,cortex-a15-gic')),
        ('interrupt-controller', mkadt.cstr('master')),
        ('virtual-timer-intid', mkadt.u32(27)),
        ('reg', mkadt.u64(0x12301000 - SOC_BASE, 0x1000, 0x12302000 - SOC_BASE, 0x1000)),
    ]))
    arm_io.children.append(mkadt.node('disp0', [
        ('device_type', mkadt.cstr('display-subsystem')),
        ('compatible', mkadt.cstr('samsung,a51-display')),
        ('canvas-width', mkadt.u32(canvas[0])),
        ('canvas-height', mkadt.u32(canvas[1])),
    ]))
    arm_io.children.append(mkadt.node('wlan', [
        ('device_type', mkadt.cstr('wlan')),
        ('compatible', mkadt.cstr('a51,bcm4359')),
    ]))
    root.children = [n for n in root.children if n.prop('name') not in
                     (mkadt.cstr('sweet-fbcon'), mkadt.cstr('sweet-ufs'))]
    # Exynos 9611 UFSHCI at 0x13520000: HCI +0x0 (0x200), vendor HCI +0x100.
    # Absolute address, read by bsd/dev/a51_ufs.c (ufsprobe=1, rd=ufsroot0).
    root.children.append(mkadt.node('a51-ufs', [
        ('reg', mkadt.u64(0x13520000, 0x300)),
    ]))
    # B2L-style simple framebuffer node (boot_args video is authoritative;
    # this is for early console / fallback).
    root.children.append(mkadt.node('framebuffer', [
        ('device_type', mkadt.cstr('display')),
        ('compatible', mkadt.cstr('simple-framebuffer')),
        ('reg', mkadt.u64(FB_BASE, FB_WIDTH * FB_HEIGHT * 4)),
        ('width', mkadt.u32(FB_WIDTH)),
        ('height', mkadt.u32(FB_HEIGHT)),
        ('stride', mkadt.u32(FB_WIDTH * 4)),
        ('format', mkadt.cstr('x8r8g8b8')),
    ]))
    return root


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--canvas', default=f'{FB_WIDTH}x{FB_HEIGHT}',
                        help='presented display WxH')
    parser.add_argument('--bank2', action='store_true',
                        help='XNU RAM = the second bank instead of the 512 MiB window')
    parser.add_argument('--bank2-mb', type=int, default=BANK2_SIZE >> 20,
                        help='MiB of the second bank to use (1536 is the safe start)')
    parser.add_argument('--scale2', action='store_true',
                        help='iPhone XR screen, 828x1792 @2x (needs a donor ADT)')
    parser.add_argument('--iphone8', action='store_true',
                        help='iPhone 8 screen, 750x1334 @2x, with a home button')
    parser.add_argument('--identity', choices=('ios27', 'ios26', 'ios16'),
                        default='ios27',
                        help='software identity: ios27=iPhone17,2/D94 (default, '
                             'as beyond2lte-ios), ios26=iPhone12,1/N104AP, '
                             'ios16=iPhone10,3/D22AP')
    parser.add_argument('--ios26', action='store_true',
                        help='alias for --identity ios26')
    parser.add_argument('--ios16', action='store_true',
                        help='alias for --identity ios16')
    parser.add_argument('--donor', type=Path,
                        help='real device tree for /product (DeviceTree.d22ap payload)')
    args = parser.parse_args()
    identity = 'ios26' if args.ios26 else 'ios16' if args.ios16 else args.identity
    canvas = tuple(int(v) for v in args.canvas.lower().split('x'))
    dram = (BANK2_BASE, min(args.bank2_mb << 20, BANK2_SIZE)) if args.bank2 else (DRAM_BASE, DRAM_SIZE)
    blob = adt.serialize(build(canvas, dram, 8 if args.iphone8 else 2 if args.scale2 else 3,
                               identity=identity, donor=str(args.donor) if args.donor else None))
    args.output.write_bytes(blob)
    print(f'{args.output}: {len(blob)} bytes')
