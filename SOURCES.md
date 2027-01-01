# Sources and validation for RP6 Companion 3.5

The goal is a repeatable starting configuration for the [Retroid Pocket 6](https://www.goretroid.com/collections/frontpage/products/retroid-pocket-6-handheld) with 8 GB of RAM. Start with the emulator's defaults. Compare one change at a time in the same scene after initial compilation. Check that the setting exists in the installed build before trying it.

- [Game-specific sources](SOURCES-TITRES.md) explain which editions and settings the built-in recommendations cover.
- [Android launch contracts](SOURCES-LANCEURS.md) describe supported packages, folder permissions and per-emulator launch requests.
- [USB measurements](SOURCES-USB.md) explain memory samples, exit attribution and inconclusive results.

- [Firmware and display inventory](SOURCES-FIRMWARE.md) covers OTA prerequisites and pre/post retesting.
- [Optimization decisions](SOURCES-OPTIMIZER.md) explains the signal thresholds and fallback rules.
- [Emulator setup](SOURCES-SETUP.md) includes one-time defaults and reversible [PPSSPP](SOURCES-PPSSPP.md) and [Dolphin](SOURCES-DOLPHIN.md) copies.

## 3.5 implementation notes

- [Per-title Dolphin eligibility](SOURCES-PROFILES.md) and [PPSSPP game profiles](SOURCES-PPSSPP.md).
- [Azahar global scope](SOURCES-AZAHAR.md) and [Cemu and Eden edition limits](SOURCES-SWITCH-WIIU.md).
- [Android guide, data boundary and CI tests](https://github.com/tmorel-eng/rp6-companion/blob/develop/3.5/android/README.md). The APK packages only the guide. Source experiments require separate developer builds.

## Android 13 and 17

See the [LineageOS device and vendor review](SOURCES-LINEAGE.md), [8 GB recovery evidence](SOURCES-RESTORE.md) and [paired protocol](GUIDE.md#android-13-and-17). The worksheet uses simulated readings to test behavior without claiming a measured benefit.

## How to read a recommendation

1. **Check the edition.** The app reads available public metadata or consults a local conversion record. It flags IDs inferred from filenames. Conflicting evidence suspends targeted advice. Confirm any title-only candidate in the emulator before using it.
2. **Review local results.** A linked diagnostic can suggest a follow-up test. Android [exit reason 3](https://developer.android.com/reference/android/app/ApplicationExitInfo#REASON_LOW_MEMORY) indicates a low-memory kill for the reported process. Low available RAM alone cannot establish one. For aPS3e, reducing maximum LLVM compilation threads from four to two is a trial for a suspected memory-related exit during compilation. Keep PPU threads unchanged.
3. **Check the emulator profile.** Keep built-in fixes enabled unless there is evidence of a problem. Some Android labels invert the underlying option. A desktop setting may be absent from an Android port.
4. **Compare like with like.** For a format comparison, keep the same game revision, updates, DLC, driver, emulator version and settings. Test the original and the converted copy separately. The app keeps their histories and manual approvals separate. After an emulator or driver update, test again.
5. **Treat community results as leads.** The report distinguishes other owners' observations from local tests. Original console capabilities, including controller counts, do not guarantee Android support.

## Built-in coverage

The [built-in catalog](titres.py) has **214 game IDs for 94 distinct title and system pairs**. A game can have several IDs for different regions or editions. The counts measure available recommendations. They do not measure performance or confirm playability.

| System | Game IDs | Distinct titles |
|---|---:|---:|
| Wii U | 99 | 34 |
| Wii | 48 | 12 |
| Switch | 39 | 38 |
| GameCube | 27 | 9 |
| PS3 | 1 | 1 |
| **Total** | **214** | **94** |

Wii U resolution choices come from [Cemu graphics packs](https://github.com/cemu-project/cemu_graphic_packs). Availability depends on the Android port. Switch entries include controller requirements and multiplayer checks. Wii and GameCube advice can also appear alongside the installed Dolphin profile.

## Optional reference data

These measurements use the reference files below. They are separate from the built-in catalog. A recognized database ID can lack a setting the current reader understands.

| Source | Measured coverage | Limits |
|---|---|---|
| [DuckStation](https://github.com/stenzek/duckstation/blob/master/data/resources/gamedb.yaml) | 10,638 serials recognized, 2,800 with advice | 1,242 have advice beyond controller support. |
| [PCSX2](https://github.com/PCSX2/pcsx2/blob/master/bin/resources/GameIndex.yaml) | 12,909 serials recognized, 3,849 with advice | [Desktop game fixes](https://github.com/PCSX2/pcsx2/blob/master/pcsx2/Docs/GameIndex.md) suggest tests in [NetherSX2](https://github.com/Trixarian/NetherSX2-patch). The tool does not copy internal numeric values. |
| [PPSSPP 2.0.2](https://github.com/hrydgard/ppsspp/blob/v2.0.2/assets/compat.ini) | 971 IDs with an interpreted rule | Prefer data from the installed APK and the [project's recommendations](https://www.ppsspp.org/docs/settings/recommended/). |
| [Dolphin](https://github.com/dolphin-emu/dolphin/tree/master/Data/Sys/GameSettings) | Two applicable settings for RMCP01 in [RMC.ini](https://github.com/dolphin-emu/dolphin/blob/master/Data/Sys/GameSettings/RMC.ini) | The profile reader uses the disc revision when known. Overall coverage depends on the available files. |
| [EmuReady](https://www.emuready.com/docs/api/reference) | Experimental adapter tested against simulated responses and pagination | Live coverage is unknown. Matching requires the normalized title, platform and emulator. Reports missing RAM details are labeled separately. |

Reference updates are optional. A targeted Dolphin request discloses the requested game IDs and sometimes revisions to GitHub. EmuReady searches by device and matches titles locally. Keep reports, paths and player notes out of public issues.

## Reproduce the counts

To check the built-in counts, run the following command from the project directory. To check the optional counts too, first download the PS1, PS2 and PSP catalogs in **Sources** and use the path to the resulting cache.

```sh
python3 verifier_bases.py ./results/bases
```

The program does not redistribute third-party databases. Upstream files can change. SHA-256 checksums for the initial reference snapshot of 30 December 2026 follow.

```text
2448826bd230428820fd75d241081ca81ef16f5f3746ee5fee2709fae1dc7f3e  gamedb.yaml
49fd9f0d90e83f8ed9d173a2ddabceb2ab66376ca25aeff7a1c9c519b54d7e7f  GameIndex.yaml
4dd771e5c64904afff148c881b780719c47b76c04c3aebd3bbe57432275088c5  compat.ini
103b3063b3449be86fe95289b886a8c3c0bf29a2f553ac8db4d4002b8397851a  RMC.ini
```

## Validation boundaries

- **Library.** The combined view displays the most recent local PC and USB snapshots. A saved report does not authorize a launch. A guided test needs a fresh inventory of the connected device. The device check uses file size and modification time. A replacement with identical metadata may go unnoticed.
- **Conversion.** A receipt uses the local path, size and modification time. The link between versions helps navigation. It cannot certify every file in a multi-track disc or Wii U folder after a change. Reconvert changed sources into a fresh output directory and test both versions in the emulator.
- **USB.** Android can accept a request while the emulator shows a menu, blocks on a prompt or loads a different edition. A short observation may miss a delayed crash. Save and exit the running game normally before the next request. Verify audio, input, gameplay and save reload manually.

Run `python3 -m unittest discover -v` offline without a console. Two optional external checks use environment variables.

- `ZARCHIVE_TEST` points to the [ZArchive](https://github.com/Exzap/ZArchive) executable for a synthetic WUA round trip.
- `WUX_READER` points to an independent verifier taking the WUX and original WUD paths. It must return zero only for an exact match. The initial test used a comparator built with the [WudCompress reader](https://github.com/cemu-project/WudCompress).

The tests simulate Tk widgets and ADB responses. The Switch workflow uses synthetic containers and a simulated conversion tool. Repeat the workflow on Windows and the handheld with the actual installed builds before relying on any game-specific result.

## Firmware boundaries

[Retroid's specifications](https://www.goretroid.com/products/retroid-pocket-6-handheld) list Android 13 and incremental OTA support. [Retroid's public software page](https://www.goretroid.com/pages/software) did not supply a verified complete 8 GB RP6 factory image during review. No vendor image was installed or tested. [LineageOS RP6 device configuration](https://github.com/LineageOS/android_device_retroidpocket_RP6) references joystick mapping, vibration, controller firmware and display calibration. These are useful regression checks after an update. The alternative OS cannot establish behavior on stock Android.

The local OTA inspector implements the [AOSP text metadata fields](https://source.android.com/docs/core/ota/tools) for required and target builds. It reads a bounded metadata entry without mounting images, extracting a payload, changing the device or verifying signatures. Proprietary archive formats and binary-only metadata are outside its scope. A matching device name alone is insufficient to identify an 8 GB variant.
