# RP6 Companion 3.1 preview

[Guide en français](LISEZ-MOI.md) · [Evidence and limits](SOURCES.md) · [Report a finding](CONTRIBUTING.md)

## Start on your computer

**Already have the Windows app?** Extract the whole ZIP. Open **RP6-Companion.exe** and leave **_internal** beside it. Select **Tools → Test application**. Skip the build and launcher instructions below. The preview is unsigned. Keep Windows protections enabled.

| Setup | How to start |
|---|---|
| Windows x64, build the EXE locally | Double-click **Construire_Windows.bat** in the extracted source ZIP. Accept the downloads with **Y** or **O**. The builder tests the app and opens the **RP6-Companion** folder. Start **RP6-Companion.exe**. Keep its folder intact. [Local build guide](WINDOWS.md) |
| Windows x64, completed GitHub build | When the [Windows build](https://github.com/tmorel-eng/rp6-companion/actions/workflows/windows.yml) succeeds, sign in and download **RP6-Companion-3.1-dev-Windows-x64.zip**. Extract it and open **RP6-Companion.exe**. |
| Windows x64 source ZIP, no Python installed | Extract the whole ZIP and open **Start_Windows.bat** on a current Windows system with Windows PowerShell 5.1 and tar.exe. Agree to the first download with **Y** or **O**. The script checks the SHA-256 from the [pinned Astral manifest](https://github.com/astral-sh/uv/blob/26bb5c78b06c26b55bf29f766eeb5ab703ad0f1d/crates/uv-python-managed/download-metadata.json#L82515-L82516). The archive stays in `%LOCALAPPDATA%\RP6Companion` for offline use. The temporary runtime is removed on normal exit. |
| Source with Python installed | Use Python 3.10+ with Tcl/Tk. Run `python3 retroid_audit.py` from the extracted folder. On Windows use `py -3 retroid_audit.py` or **Lancer_Retroid.bat**. |

The app follows the system language for French, otherwise it starts in English. Change **English / Français** in the top right when idle. Open a freshly generated report to see the new language. User notes, game names, paths, public IDs, technical fields and machine-readable status codes keep their original values.

Try **Settings → Demo → Open report** before scanning. The sample library contains eight fictional records, including an original and its conversion. Choose a private output folder, separate from your games. Keep that folder for subsequent scans and tests.

## Check your setup

1. Choose **Tools → Test application**. The app scans a temporary sample, converts WUD to WUX, compares the restored bytes, checks that the original is intact, and generates a combined sample library in English and French. The test runs offline, without your files or console.
2. After [USB setup](#guided-usb-tests), enter the actual games folders in **USB library** and select **Check connection**. It checks the ADB connection, folder visibility and known emulator packages without starting a game. Check storage permissions inside each emulator separately.
3. Look for `check-*.json` in your output folder. This small report omits paths, device serial numbers, game titles and screenshots. A pass here does not establish playability.

For a second Windows PC without Internet access, extract the source ZIP on a connected Windows x64 PC and double-click **Create_Portable.bat**. Approve the first runtime download if prompted. Copy and extract the resulting **Offline-Windows-x64.zip** archive on the other PC, then open **Start_Windows.bat** there. ADB and external converters are separate. See [Windows verification](WINDOWS.md).

You can also run `python3 retroid_audit.py check --out ./checks --lang en`. Add `--folder /sdcard/ROMs` to include USB checks.

## Build one library

1. On a PC or a card reader, use **PC scan → Scan**. Keep the games and output folders separate, for example `E:\ROMs` and `D:\RP6`. Organize games by console. Duplicate checks compare eligible same-size files and leave them in place.
2. On the console, use **USB library → Scan via USB** after the setup below. The scanner reads shared filenames, file metadata and small headers for selected formats. Private installations and games outside the selected folders may be absent.
3. Choose **USB library → PC + USB library** and open the report in **Settings**. It combines the last nonempty inventory of each source in this output folder. Scan again after moving files. Histories follow separate entries for originals, conversions and device copies. A live USB scan uses a device-specific file identity, so older filename-only records can remain separate.
4. To review an earlier inventory, choose **Settings → Import report** and open an `audit-*.json` from v2/v3 or a `bibliotheque-*.csv` up to 64 MiB. Imports do not authorize a launch.

After upgrading, earlier imports and multi-file games may require a new validation. A changed track or Wii U version can create a new entry. Inventory matching uses file metadata.

This is a PC library. To launch games directly on the handheld, configure [ES-DE](https://docs.es-de.org/) with its folders and emulators. For a PS3 game installed in aPS3e, **Profiles & ES-DE → Create PS3 shortcut** writes a .ps3 entry. Copy it to the PS3 folder for ES-DE and select **aPS3e Game Serial (Standalone)** if available.

## Choose a setting

Open a title in **Settings**. Check the game ID, region and revision. Confirm a filename-derived ID in the emulator. A title alone suggests possible IDs. Conflicting evidence suspends targeted advice. Use **Record a test** for a verified ID, app version, driver, changes and results.

Choose the goal and click **Refresh**. Compare one change at a time in a repeatable scene after initial compilation. Check the source on each row. Desktop emulator settings and community reports need verification on your installed Android build. Only mark a game manually verified after checking play, controls, sound, saving and reloading.

**Sources** can read local, trusted PPSSPP or Dolphin data without installing the APK. Optional updates can request DuckStation, PCSX2 and PPSSPP databases from GitHub, specific Dolphin profiles by game ID and revision, or model-level reports from EmuReady. Sites see your IP address. Cache files are kept in `bases`. Keep reports, paths, notes and diagnostics private.

## Guided USB tests

1. Install [Android Platform-Tools](https://developer.android.com/tools/releases/platform-tools) on the PC and select ADB in **Tools**. Connect one unlocked device by USB, enable USB debugging and accept only your trusted computer.
2. In each emulator, grant the games folder, scan it and open one known game. Save and exit. Enter the same folder in **USB library**, such as `/sdcard/ROMs` or `/storage/ABCD-1234/ROMs`. Separate disjoint folders with a semicolon. Use your actual volume ID and exact capitalization.
3. Click **Scan via USB**. Start with one base game. Select more with Ctrl or Shift. If several launchers match, choose the package in **USB diagnostics**. Optional screen sampling checks brightness and changes in memory. Keep private content off the screen.
4. Click **Preview tests**. Review the edition, package, authorized folder and excluded items. **Start tests** sends launch requests for eligible games. See the [11 systems and their restrictions](SOURCES-LANCEURS.md). For PS3, only a verified .ps3 shortcut for an installed game is eligible. Switch 2 is excluded.
5. Check the actual game. After each test, save and exit normally, close the emulator from recent apps if needed and return to the Android home screen. The batch stops after waiting up to two minutes for a safe handover. It never forces an app to close. **Resume batch** skips qualifying observations for the same file and emulator version. Turn it off after changing settings or drivers.
6. Review `serie-*.csv`, `diagnostic-*.json` and the game sheet. **Settings → Linked test** supports manual launches. Disable debugging after use.

An accepted launch request can still end at a menu. Android exits, foreground samples and optional dark or frozen frames help triage failures. A low memory reading alone cannot identify the cause. See [USB measurements](SOURCES-USB.md). For aPS3e closing during compilation with evidence of a memory kill, compare four versus two LLVM compilation threads in a separate profile. Leave PPU threads alone. Revert if this does not help.

## Convert a copy

Back up saves first. Review the [tool links](LISEZ-MOI.md#convertir-une-copie) and select trusted executables in **Tools**. The supported paths include DolphinTool for RVZ, maxcso for CSO, chdman for eligible CHD inputs, ZArchive for WUA and a built-in WUD to WUX converter. NSZ and XCZ are experimental for first-generation Switch base games. Confirm the installed emulator reads the target format. PS3, Vita, Xbox and Switch 2 keep their original formats.

Enable the desired options before scanning. Try one file first. Allow up to twice its size plus 512 MiB of free space. Inspect the conversion CSV. A newly published copy in `convertis` has passed the applicable data comparison and is smaller. An existing output is left alone. Check both versions in the same scene before batch conversion. The original remains in place. Links between versions use conversion records and file metadata. Recreate a copy in a fresh output folder if source data changes.

## Command line

Run from the source directory. Use `py -3` on Windows if needed. The first USB command only previews. The second explicitly requests one launch. Review the preview first.

```sh
python3 retroid_audit.py advice --demo --out ./example
python3 retroid_audit.py conseils --exemple --sortie ./exemple
python3 retroid_audit.py audit --lang en --source ./ROMs --out ./reports --duplicates
python3 retroid_audit.py advice --library --out ./reports --objective balanced
python3 retroid_audit.py usb --folder /sdcard/ROMs --out ./reports --filter "Example"
python3 retroid_audit.py usb --folder /sdcard/ROMs --out ./reports --filter "Example" --run --limit 1 --seconds 60
```

Use `--help` for options and `--lang en` or `--lang fr` to override the default. The `advice` and `usb` commands default to English. The historical `conseils`, `audit` and `convert` commands default to French. Conversion needs `convert --yes`. Test with `--limit 1` first. The exit code for a USB request describes the command. Inspect each observation to judge the result.

## Development

Run `python3 -m unittest discover -v` offline. See [validation](SOURCES.md) for two optional external checks. The local EXE builder and the Windows workflow share the pinned wheels in `windows-build.txt` and the packaging tests in `construire_windows.py`. The portable build does not bundle ADB or converters.
