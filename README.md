# RP6 Companion

## Companion Kiosk Edition · 0.1 preview

[Configuration en français / English setup](kiosk/README.md) · [Windows](KIOSK-WINDOWS.md) · [Build a signed APK](kiosk/BUILD.md) · [RP6 acceptance checklist](kiosk/HARDWARE.md)

This branch builds a separate, optional Android home screen for a parent-selected library. Map a verified image on the PC, link it on Android, then qualify the exact edition through Argosy. The first run belongs to an adult. Keep the original Retroid launcher available. The PIN only covers Companion settings.

The supplied seven-emulator baseline was commit `72a070b6640cb6ec126eda3fec37f90b39828922`. Its Git tree `7ff6a134e2bf1ede8fe5bc92ef5680515ec0b0c4` is preserved in [the imported baseline](https://github.com/tmorel-eng/rp6-companion/commit/df99b13ac6982d5012c4a08bf403494cb81956cb). The older downloads below predate Kiosk.

## Original Companion

Prepare a game library for the **Retroid Pocket 6 with 8 GB of RAM**. Review settings for each game, compare an original with a smaller copy, and investigate launch problems over USB. You choose whether to transfer a private list of matched IDs to Android. Test history stays on your computer.

**[Download the bilingual 3.5 sources](https://github.com/tmorel-eng/rp6-companion/archive/refs/heads/develop/3.5.zip)** · [English guide](https://github.com/tmorel-eng/rp6-companion/blob/develop/3.5/GUIDE.md) · [Guide en français](https://github.com/tmorel-eng/rp6-companion/blob/develop/3.5/LISEZ-MOI.md) · [Development and testing](https://github.com/tmorel-eng/rp6-companion/pulls)

## Verify all my games on PC

In this branch, **PC scan → Verify all my games** checks the filtered library in one pass, including single-image 7z and ZIP archives. It suggests and remembers local paths for 7-Zip and seven emulators. DolphinTool checks GameCube and Wii files. Eden, Azahar, Cemu, PCSX2, PPSSPP and RPCS3 also support optional short PC load trials. Check the [English guide](GUIDE.md) or [French guide](LISEZ-MOI.md) for portable test profiles, supported formats and [evidence limits](SOURCES.md). The older 3.5 download above predates this preview.

## Which version should I use?

| Version | Language | What you get |
|---|---|---|
| [3.5 preview](https://github.com/tmorel-eng/rp6-companion/tree/develop/3.5) | English and French | Android offline guide, per-game profiles, reversible settings, USB tests and microSD transfers. On-device validation is still required. |
| [3.0 on main](https://github.com/tmorel-eng/rp6-companion/tree/main) | French | The original release with local scans, conversion checks and individual game reports. See the [3.0 guide](https://github.com/tmorel-eng/rp6-companion/blob/41ba67d6d7ddcc5e50741502d8542cf46d531803/LISEZ-MOI.md). |

## New in 3.5

- **[Pocket guide for Android](android/README.md).** Use the standalone HTML from **Home → Pocket guide** or the Android test APK from the [build artifacts](https://github.com/tmorel-eng/rp6-companion/actions/workflows/windows.yml). Browse 94 game and platform combinations, 214 edition IDs and 12 platform guides in French or English. After a scan, transfer the optional private `rp6-games.json` to filter by your catalog matches. The APK can open supported emulator apps.
- **[Dolphin by game](SOURCES-PROFILES.md).** Prepare a batch of GameCube and Wii profiles from unique, confirmed local IDs. The preview skips conflicting rows and keeps the original files untouched.
- **Existing exported settings.** Review [PPSSPP](SOURCES-PPSSPP.md) global and per-game copies, [Azahar](SOURCES-AZAHAR.md) 2127.1.1 global copies and [Cemu profiles for eight editions](SOURCES-SWITCH-WIIU.md). Switch recommendations remain manual. Azahar RF is unverified.
- **Source experiments.** Test guarded defaults for [Dolphin](experiments/dolphin), [PPSSPP](experiments/ppsspp) and [Azahar](experiments/azahar). These are developer experiments. Companion and Kiosk have separate Android packages.

## Android 13 and 17

Use **Home → Android 13 and 17 → Simulation** to try the notebook without a handheld. It shows six fictional PPSSPP observations. The blank worksheet works offline and tracks ten hardware and gameplay checks, including TV output and four controllers. The desktop app can also compare two folders of exported saves and check paired USB measurements.

Keep the family handheld on its existing system while the 8 GB recovery path remains unverified. Installing LineageOS erases internal data. No installation, system image, live experiment or speedup is included.

[LineageOS source review](SOURCES-LINEAGE.md) · [Return to stock and protect saves](SOURCES-RESTORE.md) · [Test protocol](GUIDE.md#android-13-and-17)

## Run the Windows preview

Sign in to GitHub and open a successful [Windows build](https://github.com/tmorel-eng/rp6-companion/actions/workflows/windows.yml). Download **RP6-Companion-3.5-dev-Windows-x64.zip** under **Artifacts**. Extract the whole ZIP and start **RP6-Companion.exe**. Keep the **_internal** folder next to it. Choose **Tools → Test application** to check your installation with sample data. The build is unsigned and works without a separate Python installation.

## Build the Windows app locally

On Windows x64, extract the 3.5 preview ZIP to a short local path such as `C:\RP6`. Double-click **Construire_Windows.bat** and approve the downloads with **Y** or **O**. It uses a temporary private Python runtime and checks the downloaded build tools. After the extracted app passes its self-test, the builder opens the folder containing **RP6-Companion.exe**. Keep the whole folder together. The separate ZIP works on another Windows x64 PC without Python or a build service. [Build details and troubleshooting](WINDOWS.md)

## Try 3.5 with sample games

1. If building from source, download the **3.5 sources** above and extract the entire ZIP. For the Windows source launcher, double-click **Start_Windows.bat**. It asks before downloading a private, checksum-verified Python runtime on first use. If you already have Python 3.10+ and Tk, run `python3 retroid_audit.py` or open **Lancer_Retroid.bat** on Windows.
2. Select **English** or **Français** at the top right. Pick an output folder separate from your games.
3. Choose **Settings → Demo → Open report**. Search for **XCZ**, open Mario Kart 8 Deluxe and follow **View original**. The eight sample records work offline without game files or a console.
4. To scan real games, open **PC scan** and select a games folder. For the handheld, see the [USB setup](https://github.com/tmorel-eng/rp6-companion/blob/develop/3.5/GUIDE.md#guided-usb-tests).

## Try the 3.5 tools without a handheld

- **Home → Emulator presets → Simulation** previews five sample settings files. Compare three goals, then inspect the suggested changes. The app can also prepare reversible copies from your own exported settings.
- **Home → 8 GB optimizer → Open simulation** explores seven fictional USB scenarios and a game without measurements. Select a goal, compare advice, then expand the firmware example. No device or game file is needed.
- **Home → Offline self-test** runs synthetic checks for the device, OTA metadata, conversion, library, child approval, SD backup and A/B comparison.
- **Home → Try demo** opens the offline gallery. Follow a card to its settings. Return to **Home → Kids mode** for a separate, two-game example. Choose **Load my games** after a real scan.
- **Home → Compare settings → Demo** ranks two synthetic profiles. Real comparisons require matched USB measurements. Choose the settings and play the same scene yourself.
- **Home → Sync microSD** works with mounted folders. Start with empty test folders and a sample file. Preview before applying. Read the [safety notes](GUIDE.md#copy-to-a-mounted-microsd).

## How it works

- **Settings for each edition.** The 3.5 catalog covers 214 IDs across 94 game and platform combinations. Sources distinguish emulator fixes, device-specific observations and suggested tests. The app leaves your emulator configuration under your control.
- **Library on your computer.** Search the latest PC and USB inventories together. Each file keeps its own history. Filter by platform, emulator, status or source.
- **Conversion checks.** Keep the original and your saves. Convert a copy, compare restored data, then test both versions in the same scene.
- **USB diagnostics.** Preview supported launches and inspect Android exits, memory use and optional screen samples. Only a player can confirm gameplay, controls, sound, saving and reloading.

[Evidence and limits](https://github.com/tmorel-eng/rp6-companion/blob/develop/3.5/SOURCES.md) · [Contributing](https://github.com/tmorel-eng/rp6-companion/blob/develop/3.5/CONTRIBUTING.md) · [Windows build checks](https://github.com/tmorel-eng/rp6-companion/actions/workflows/windows.yml)

## Firmware and emulator development

The app can compare two device inventories, check local OTA metadata and measure changes across matched runs before and after an update. It never flashes a device. See [firmware limitations](SOURCES-FIRMWARE.md) and [the optimization rules](SOURCES-OPTIMIZER.md).

A separate [PPSSPP source experiment](https://github.com/tmorel-eng/rp6-companion/tree/develop/3.5/experiments/ppsspp) tests a model-specific Android default at build time. The Windows application ships no emulator binary.

## Privacy and project status

Scanning works offline. Optional Dolphin profile lookups send game IDs to GitHub. Keep reports, local paths and notes private. Use only your own authorized game copies. No games, BIOS images, firmware, drivers, keys or licenses are provided. This project is independent of the device manufacturer and emulator teams. The owner has yet to select a code license.
