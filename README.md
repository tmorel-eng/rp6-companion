# RP6 Companion

Prepare a game library for the **Retroid Pocket 6 with 8 GB of RAM**. Review settings for each game, compare an original with a smaller copy, and investigate launch problems over USB. Your library and test history stay on your computer.

**[Download the bilingual 3.1 sources](https://github.com/tmorel-eng/rp6-companion/archive/refs/heads/develop/comparaison-conversions.zip)** · [English guide](https://github.com/tmorel-eng/rp6-companion/blob/develop/comparaison-conversions/GUIDE.md) · [Guide en français](https://github.com/tmorel-eng/rp6-companion/blob/develop/comparaison-conversions/LISEZ-MOI.md) · [Development and testing](https://github.com/tmorel-eng/rp6-companion/pull/1)

## Which version should I use?

| Version | Language | What you get |
|---|---|---|
| [3.1 preview](https://github.com/tmorel-eng/rp6-companion/tree/develop/comparaison-conversions) | English and French | Expanded game profiles, a combined PC and USB library, guided launch tests and a Windows launcher. On-device validation is still required. |
| [3.0 on main](https://github.com/tmorel-eng/rp6-companion/tree/main) | French | The original release with local scans, conversion checks and individual game reports. See the [3.0 guide](https://github.com/tmorel-eng/rp6-companion/blob/41ba67d6d7ddcc5e50741502d8542cf46d531803/LISEZ-MOI.md). |

## Run the Windows preview

Sign in to GitHub and open a successful [Windows build](https://github.com/tmorel-eng/rp6-companion/actions/workflows/windows.yml). Download **RP6-Companion-3.1-dev-Windows-x64.zip** under **Artifacts**. Extract the whole ZIP and start **RP6-Companion.exe**. Keep the **_internal** folder next to it. Choose **Tools → Test application** to check your installation with sample data. The build is unsigned and works without a separate Python installation.

## Build the Windows app locally

On Windows x64, extract the 3.1 preview ZIP to a short local path such as `C:\RP6`. Double-click **Construire_Windows.bat** and approve the downloads with **Y** or **O**. It uses a temporary private Python runtime and checks the downloaded build tools. After the extracted app passes its self-test, the builder opens the folder containing **RP6-Companion.exe**. Keep the whole folder together. The separate ZIP works on another Windows x64 PC without Python or a build service. [Build details and troubleshooting](WINDOWS.md)

## Try 3.1 with sample games

1. If building from source, download the **3.1 sources** above and extract the entire ZIP. For the Windows source launcher, double-click **Start_Windows.bat**. It asks before downloading a private, checksum-verified Python runtime on first use. If you already have Python 3.10+ and Tk, run `python3 retroid_audit.py` or open **Lancer_Retroid.bat** on Windows.
2. Select **English** or **Français** at the top right. Pick an output folder separate from your games.
3. Choose **Settings → Demo → Open report**. Search for **XCZ**, open Mario Kart 8 Deluxe and follow **View original**. The eight sample records work offline without game files or a console.
4. To scan real games, open **PC scan** and select a games folder. For the handheld, see the [USB setup](https://github.com/tmorel-eng/rp6-companion/blob/develop/comparaison-conversions/GUIDE.md#guided-usb-tests).

## How it works

- **Settings for each edition.** The 3.1 catalog covers 214 IDs across 94 game and platform combinations. Sources distinguish emulator fixes, device-specific observations and suggested tests. The app leaves your emulator configuration under your control.
- **Library on your computer.** Search the latest PC and USB inventories together. Each file keeps its own history. Filter by platform, emulator, status or source.
- **Conversion checks.** Keep the original and your saves. Convert a copy, compare restored data, then test both versions in the same scene.
- **USB diagnostics.** Preview supported launches and inspect Android exits, memory use and optional screen samples. Only a player can confirm gameplay, controls, sound, saving and reloading.

[Evidence and limits](https://github.com/tmorel-eng/rp6-companion/blob/develop/comparaison-conversions/SOURCES.md) · [Contributing](https://github.com/tmorel-eng/rp6-companion/blob/develop/comparaison-conversions/CONTRIBUTING.md) · [Windows build checks](https://github.com/tmorel-eng/rp6-companion/actions/workflows/windows.yml)

## Privacy and project status

Scanning works offline. Optional Dolphin profile lookups send game IDs to GitHub. Keep reports, local paths and notes private. Use only your own authorized game copies. No games, BIOS images, firmware, drivers, keys or game licenses are provided. This project is independent of the device manufacturer and emulator teams.

## License

RP6 Companion's original code and documentation are available under the [MIT License](LICENSE). Files with their own license notices retain those terms. Third-party tools, emulators, and external data remain subject to their respective licenses.
