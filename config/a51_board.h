/*
 * a51_board.h — stałe sprzętowe Exynos 9611 (SM-A515F).
 * Wzorzec: a51-ios-port/xnu-overlay/pexpert/pexpert/arm64/B2L.h
 * Źródła adresów: docs/A51_HARDWARE_MAP.md
 *
 * TODO: włączyć do patcha 0001 (zamiast ARM64_BOARD_CONFIG_B2L →
 * ARM64_BOARD_CONFIG_A51) i zmienić IONameMatch na 'samsung,a51-display'.
 */
#ifndef A51_BOARD_H
#define A51_BOARD_H

#define A51 1
#define NO_MONITOR 1
#define __ARM_AMP__ 1
/* UWAGA: brak rdzeni M4 na 9611 — HAS_MCORE musi zniknąć */
#undef HAS_MCORE

#define ARM_ARCH_TIMER 1
#define __ARM_ARCH__ 8
#define __ARM_VMSA__ 8
#define __ARM_VFP__ 4
#define __ARM_COHERENT_CACHE__ 1
#define __ARM_V8_CRYPTO_EXTENSIONS__ 1
/* PAN: do weryfikacji — A53 r0p3/A73 maja PAN? sprawdzić w MIDR/ID_AA64MMFR1 */
#define __ARM_PAN_AVAILABLE__ 0
#define HAS_GIC_V3 0
#define A51_BOOTSTRAP_TABLE_PAGES 16

/* GICv2 — exynos9611.dts: interrupt-controller@12300000 */
#define A51_TIMER_INTID 27          /* PPI 11 (virtual timer) */
#define A51_GICD_PA 0x12301000ULL
#define A51_GICC_PA 0x12302000ULL
#define A51_GICH_PA 0x12304000ULL
#define A51_GICV_PA 0x12306000ULL

/* architected timer — exynos9611.dts: clock-frequency = 0x18cba80 */
#define A51_COUNTER_HZ 26000000ULL

/* CPU: 4x Cortex-A53 (MIDR part 0xD03) + 4x Cortex-A73 (0xD09) */
#define A51_A53_PART 0xd03
#define A51_A73_PART 0xd09
#define A51_CPU_IMPLEMENTER_ARM 0x41
#define A51_MAX_CPUS 8
#define A51_CLUSTER_COUNT 2
#define A51_CLUSTER_CORE_MASK 0x0f    /* 4 rdzenie na klaster */

/* RAM: 3 banki po 2 GiB */
#define A51_RAM_BANK0_BASE 0x0000000080000000ULL
#define A51_RAM_BANK1_BASE 0x0000000880000000ULL
#define A51_RAM_BANK2_BASE 0x0000000900000000ULL
#define A51_RAM_BANK_SIZE  0x0000000080000000ULL

/* Arena (z Arena.h): trzeci bank, zachowujemy górne 40 MiB EL2 */
#define A51_RAM_START 0x900000000ULL
#define A51_RAM_END   0x9FD800000ULL
#define A51_MIN_ARENA (1ULL << 30)
#define A51_MAX_ARENA (2ULL << 30)   /* 6 GiB RAM, nie 8 — zmienione */
#define A51_ALIGNMENT (2ULL << 20)

/* Display — A51 panel 1080x2400, 4 bytes/px => stride 4320 */
#define A51_FB_WIDTH 1080
#define A51_FB_HEIGHT 2400
#define A51_FB_STRIDE 4320
/* DisplayReserved do weryfikacji z firmware'u A51 (B2L: 0xCA000000+20MiB) */
#define A51_FB_RESERVED_BASE 0xCA000000ULL   /* TYMCZASOWO — zmienić po zrzucie */
#define A51_FB_RESERVED_SIZE 0x01400000ULL

/* UFS / DECON / pinctrl / HSI2C */
#define A51_UFS_BASE       0x13520000ULL
#define A51_DECON_F_BASE   0x148B0000ULL
#define A51_DSIM_BASE      0x148E0000ULL
#define A51_PINCTRL_BASE   0x11850000ULL
#define A51_HSI2C0_BASE    0x110C0000ULL

/* Product identity — docelowo iPhone17,2 jak w B2L, ale target-type inny */
#define A51_PRODUCT_MODEL "iPhone17,2"
#define A51_BOARD_COMPAT  "samsung,a51"
#define A51_SOC_COMPAT    "samsung,exynos9611"
#define A51_DISPLAY_COMPAT "samsung,a51-display"

#endif /* A51_BOARD_H */
