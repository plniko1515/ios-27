# ios-27 — port XNU/iOS 27 na Galaxy A51 (SM-A515F, Exynos 9611)

## Status (szczerze)

To jest **pakiet startowy portu**, nie gotowy system. W tej chwili:

- [x] zrzucony i przeanalizowany `boot.img` z telefonu (`sda12`, 59 MiB, header v2),
- [x] pobrane i zmapowane źródła: `beyond2lte-ios`, `beyond2lte-uefi`, kernel A51,
- [x] wyciągnięte adresy sprzętowe A51 z DTS (`docs/A51_HARDWARE_MAP.md`),
- [x] zmapowane 59 patchy i wszystkie miejsca zależne od 9820 (`docs/PORT_PLAN.md`),
- [ ] nowa platforma UEFI dla 9611 (`S5E9611Pkg`) — **główny bloker**,
- [ ] przepisanie kodu XNU pod 9611,
- [ ] build XNU na macOS runnerze (wymaga KDK/SDK),
- [ ] flash i test na telefonie.

Nie ma jeszcze bootowalnego obrazu. Nie flashuj niczego na telefonie na podstawie tego repo.

## Źródła

| Repo | Rola | Stan |
|---|---|---|
| `orhunnx/beyond2lte-ios` | kod XNU + board B2L | lokalnie: `../a51-ios-port` |
| `orhunnx/beyond2lte-uefi` | BootShim/UEFI wzorzec | lokalnie: `../beyond2lte-uefi` |
| `Roynas-Android-Playground/kernel_samsung_universal9611` | DTS/rejestry A51 | lokalnie: `../a51-dts`, WSL `~/a51-kernel` |
| `plniko1515/ios-27` | to repo + macOS CI | do pusha |

## Co dalej

1. `docs/A51_HARDWARE_MAP.md` — zweryfikowane adresy i różnice 9820 → 9611.
2. `docs/PORT_PLAN.md` — dokładna lista plików do zmiany (z numerami linii).
3. `config/a51_board.h` — stałe boarda do wklejenia w `xnu-overlay/pexpert/arm64/`.
4. `.github/workflows/build-xnu.yml` — szkielet buildu na darmowym macOS runnerze.

Kolejny krok poTwojej stronie: powiedz, czy mam iść w UEFI (bloker nr 1), czy w przepisanie kodu XNU (zrobię to równolegle, ale bez UEFI nie odpali się na telefonie).
