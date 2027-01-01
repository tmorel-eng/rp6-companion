# RP6 Companion 3.5 preview

[Guide en français](LISEZ-MOI.md) · [Evidence and limits](SOURCES.md) · [Report a finding](CONTRIBUTING.md)

## Verify all my games on PC

Extract the complete offline Windows ZIP into a new folder and run **Start_Windows.bat**. No handheld is required.

1. In **PC scan**, choose a folder of finished downloads and a separate results directory. Choose **Verify all my games**. The first click runs the scan automatically. The batch covers the current filter. Clear the search and select **All** for the whole library.
2. Check the suggested paths. Discovery searches common Windows locations without launching anything. Use **Browse** for missing or ambiguous installations. Choose **7z.exe** for archives and **DolphinTool.exe** for GameCube and Wii. Leave other paths blank if you only want file checks.
3. **Save paths** stores the paths locally in `%LOCALAPPDATA%\RP6-Companion\emulators.json`. Starting a batch saves them too. A saved empty field stays empty until you use **Detect** or browse again. **OK** means the path was found. Check that you trust each program.
4. Optionally select **Also try loading on PC** and uncheck any unwanted **PC trial** boxes. This option starts off each time. Choose **Verify batch**. Review the local HTML, CSV or JSON report for each title. Check the file result and the load result separately.

| Program | Scope of local file checks |
| --- | --- |
| DolphinTool · GameCube and Wii | Disc verification and NKit warnings. File checks only. |
| Eden · Switch | NSP and XCI tables and selected NCA hashes against filenames. Add-ons, ambiguous base games, NSZ and XCZ need review. Switch 2 is excluded. |
| Azahar · 3DS | Supported 3DS, CCI and CXI layouts and selected executable hashes. No CIA installation. |
| Cemu · Wii U | WUA index and checksum, WUD signatures and size, WUX sector references or a base folder with code, content, meta and one RPX. |
| PCSX2 · PS2 | Supported ISO, BIN, IMG and CSO layouts, BOOT2 target and executable. CHD, ZSO and multi-track sets require review. |
| PPSSPP · PSP | ISO or supported CSO disc structure, metadata and boot header. Every supported CSO block is read. PBP and ZSO require review. |
| RPCS3 · PS3 | Supported disc ISO or folder with `PS3_DISC.SFB`, `PS3_GAME/PARAM.SFO` and `PS3_GAME/USRDIR/EBOOT.BIN`. PKG checks cover headers and bounds only. No package installation. |

**Local reference** is separate from the load trial. The batch can read existing databases alongside selected executables even with trials disabled. It does not download catalogs or automate menu clicks.

- PCSX2 ships `resources/RedumpDatabase.yaml`. Compare size and MD5 for single-track PS2 ISOs. For a manual disc check use game properties and **Summary → Verify** in PCSX2.
- PPSSPP ships `assets/redump.csv`. Compare ID, size, CRC32 and SHA-1 of the logical PSP UMD for ISO and CSO. You can also calculate a CRC in the game information screen.
- RPCS3 may have `redump.dat` and `psn_*.dat` in `portable/config` or `config`. Compare size and MD5 for eligible ISOs and PKGs. RPCS3 also offers a manual file comparison against a matching IRD for PS3 disc folders.

A match identifies a known copy in the local database. A different revision, modified image or incomplete catalog can explain an unmatched file. These results never override the launch or retention checks. Cemu offers a separate integrity check in the title manager’s context menu. Eden offers one in the game list. Neither native menu is invoked by the batch.

**Before a load trial**, close the emulators and use only trusted games. Keep each distribution complete. Azahar, Cemu and PPSSPP use temporary test profiles. Use dedicated, configured portable test copies for Eden (`user`), PCSX2 (`portable.txt`, `inis/PCSX2.ini` and a separate BIOS copy) and RPCS3 (`portable` with firmware and default paths). They can update these profiles and access the network. If Eden asks for keys, skip its trial. Never share keys. Recognized setup problems pause that emulator’s remaining trials while file checks continue.

The batch observes one eligible title at a time for up to 35 seconds. It may force its own process to close. Missing or stale logs and timeouts can leave a trial inconclusive. A load signal cannot confirm gameplay or Pocket 6 performance. A folder’s SHA-256 covers only the RPX or EBOOT.BIN. File checks alone cannot prove completeness or authenticity.

**Extraction** supports one image per 7z or ZIP without links, passwords, split volumes or nested archives. Allow the largest extracted file plus 512 MiB, extra room for trial data and any retained copies. Image limits are 64 GiB overall and 9 GiB for Dolphin. Originals stay in place. **Keep copies after checks** places accepted extractions in `images`. Only Dolphin can retain recognized warnings in `review`. No conversion or transfer occurs.

## GameCube and Wii batch verification

For the offline Windows build, extract the entire ZIP into a fresh folder and run **Start_Windows.bat** next to **runtime**. Python is included. Use current trusted installations of [Dolphin](https://dolphin-emu.org/download/) and [7-Zip](https://www.7-zip.org/).

1. In the PC scan tab select a source folder and a separate results folder. Scan, then filter the list to one title for your first test.
2. Choose **Dolphin batch**, check the number of candidates, and locate **DolphinTool.exe** in the complete Dolphin folder. Archives also require **7z.exe**. Selecting Dolphin.exe or 7zFM.exe locates the sibling utility.
3. Choose **Verify batch**. Review the local HTML, CSV and JSON files. Stopping keeps partial results. Clear the search and select all formats for a full run.

The batch checks ISO, GCM, RVZ, WBFS, GCZ, WIA, CISO and NKit images, either loose or in single-file 7z/ZIP archives. Only raw images with GameCube or Wii headers qualify. For some other systems the report suggests a PC emulator based on the single member’s extension or the ISO header. Such rows remain skipped and untested. The batch skips or flags split WBFS files, protected archives, links, unsafe names, multi-file archives and images over 9 GiB. One extracted image at a time needs its declared size plus 512 MiB of free space on the results drive. Multiple hash passes can take minutes.

Originals stay in place. By default only reports remain. **Keep extracted images after verification** places clear copies in `images` and recognized warnings in `review`, in a fresh run directory. Repeated runs with this option can use more disk space. Failed and interrupted checks publish no image. No conversion receipt or automatic transfer is created.

Only select finished downloads. The batch skips `EN COURS`, `Torrent-Migration-Test`, temporary files and files modified less than a minute ago. File age and hash checks cannot replace a download client's completion check. The tool does not contact qBittorrent.

**Review** includes NKit images, archive tails, low space and incomplete diagnostics. Detected NKit sources are excluded from automatic conversion, including stale RVZ jobs. Wrapping NKit in RVZ preserves NKit. **No issue reported** describes the DolphinTool file check. Test gameplay and frame pacing separately on the handheld.

## Pocket guide and per-game files

Open **Home → Pocket guide** without a console to browse the offline catalog. Use the search box or filter by platform. **Emulators** also works for PSP and 3DS. For a personal list, run **PC scan** or load your games first. Transfer the resulting private `rp6-games.json` to the [Android guide](https://github.com/tmorel-eng/rp6-companion/blob/develop/3.5/android/README.md) or import it in the HTML page. It contains only recognized edition IDs, their platform and a confirmation flag. Check IDs guessed from names. Missing games, unknown editions, extras and conflicts stay out of this list. The desktop library remains complete.

**Home → Emulator presets** prepares local trial files. Choose a goal and read the preview before exporting. Review README.txt in the new output folder. Try one change in the emulator before using any batch. A higher resolution can cost battery life and performance.

| Action | Accepted input and result |
|---|---|
| Dolphin by game | Unique, eligible PC disc IDs. New one-setting GameSettings files. Preserve existing per-game fixes. [Eligibility](SOURCES-PROFILES.md) |
| Open exported INI · PPSSPP | Global `ppsspp.ini` or existing `ULUS01234_ppsspp.ini` style file with game settings and mappings. [Checks](SOURCES-PPSSPP.md) |
| Open exported INI · Azahar | Official Android 2127.1.1 global `config/config.ini`. Confirm that build first. Skip RF and Citra. [Scope](SOURCES-AZAHAR.md) |
| Open exported INI · Cemu | Existing user profile with exactly matching lowercase filename. Eight editions support an accurateShaderMul check. [IDs and reasons](SOURCES-SWITCH-WIIU.md) |
| Pocket guide · Switch | Select the base game ID and check the available options inside the installed Eden version. No exported profile. |

## Android 13 and 17

Open **Home → Android 13 and 17**. The app creates local HTML worksheets. **Open checklist** gives you a blank preparation sheet. **Simulation** uses two synthetic inventories and six simulated PPSSPP runs. Open each tab and try marking a working feature on Android 13 and an issue on Android 17. **Save answers** writes only the preparation checks, hardware selections and notes as JSON. Keep the matching HTML. Load answers only into the same type of sheet and verify the session. No automatic storage or upload occurs.

1. **Start on Retroid Android 13.** Check the RAM variant from purchase information. Run **Home → Device & emulators**, then **Prepare → Use Android 13 inventory**. Inspect the Measurements tab. An ARM 32-bit reading deserves an ARM64 compatibility check before considering LineageOS. A dash or unknown ABI means no usable evidence. This inventory does not make a backup.
2. **Preserve two exports off the console.** Export normal saves, memory cards, emulator profiles and settings. In **Check saves** select two existing, quiet local folders. Paths and file data are compared recursively by SHA-256. Links, overlapping folders, nonportable names and some synchronized folders are rejected. Empty directory structure, timestamps, permissions and files outside the selected trees are outside this check. Use separate media and actually load a copy.
3. **Record the baseline.** Keep first launch and compilation failures separate. Warm up one game and repeat a fixed 60–120 second scene at least three times. Use linked observations from the USB library. Use the same PC, handheld, copy, paths, emulator build, driver, revision, renderer, controls, power source, brightness, cooling, scene and refresh rate. Keep a log of unsuccessful runs and in-game FPS. Complete the Hardware tab before any OS change.
4. **Compare only if you already have both sets.** In **Compare runs**, choose one device inventory and 3–12 linked JSON diagnostics per OS. Describe the game revision, route and settings. Confirm the same 8 GB unit running Retroid Android 13 and LineageOS 24.0 on Android 17. Changed game or device identifiers can prevent pairing after a reset. Keep those data sets separate. The worksheet cannot certify the OS or confirm identical play.
5. **Interpret the charts.** Each scale spans observed values for one metric. The line covers the range and the marker indicates the median. Equal values share a dot. Lower Android P95 means shorter long intervals. Lower peak PSS or higher minimum available memory may improve headroom. Sample spread is descriptive. Overlapping ranges do not establish equivalence. Incompatible timing yields a memory-only result. Keep crashes and controller regressions in the decision even when smooth runs look promising.

Review the [source investigation](SOURCES-LINEAGE.md) and [recovery findings](SOURCES-RESTORE.md) before considering any change. There is no verified manufacturer rollback for the 8 GB version in this research. The application cannot install or restore Android.

## Start on your computer

**Already have the Windows app?** Extract the whole ZIP. Open **RP6-Companion.exe** and leave **_internal** beside it. Select **Tools → Test application**. Skip the build and launcher instructions below. The preview is unsigned. Keep Windows protections enabled.

| Setup | How to start |
|---|---|
| Windows x64, build the EXE locally | Double-click **Construire_Windows.bat** in the extracted source ZIP. Accept the downloads with **Y** or **O**. The builder tests the app and opens the **RP6-Companion** folder. Start **RP6-Companion.exe**. Keep its folder intact. [Local build guide](WINDOWS.md) |
| Windows x64, completed GitHub build | When the [Windows build](https://github.com/tmorel-eng/rp6-companion/actions/workflows/windows.yml) succeeds, sign in and download **RP6-Companion-3.5-dev-Windows-x64.zip**. Extract it and open **RP6-Companion.exe**. |
| Windows x64 source ZIP, no Python installed | Extract the whole ZIP and open **Start_Windows.bat** on a current Windows system with Windows PowerShell 5.1 and tar.exe. Agree to the first download with **Y** or **O**. The script checks the SHA-256 from the [pinned Astral manifest](https://github.com/astral-sh/uv/blob/26bb5c78b06c26b55bf29f766eeb5ab703ad0f1d/crates/uv-python-managed/download-metadata.json#L82515-L82516). The archive stays in `%LOCALAPPDATA%\RP6Companion` for offline use. The temporary runtime is removed on normal exit. |
| Source with Python installed | Use Python 3.10+ with Tcl/Tk. Run `python3 retroid_audit.py` from the extracted folder. On Windows use `py -3 retroid_audit.py` or **Lancer_Retroid.bat**. |

The app follows the system language for French, otherwise it starts in English. Change **English / Français** in the top right when idle. Open a freshly generated report to see the new language. User notes, game names, paths, public IDs, technical fields and machine-readable status codes keep their original values.

Try **Settings → Demo → Open report** before scanning. The sample library contains eight fictional records, including an original and its conversion. Choose a private output folder, separate from your games. Keep that folder for subsequent scans and tests.

## Set up the emulators once

1. Open **Home → Emulator presets**. The first screen lists common emulator families. **USB inventory** narrows it to apps recognized in a saved device JSON. Choose **Simulation** to preview five fictional files offline.
2. Select Balanced, Battery or Quality. Open an exported **ppsspp.ini** or **GFX.ini** from the installed build. Review the exact changes. **Export copies** creates a fresh local folder with the original, a proposed copy and recovery instructions. Keep this folder private.
3. Back up your settings and saves. Apply the suggested values once in the emulator’s global menu or use its authorized configuration access as explained in the exported README. Test a representative game and a demanding one. Automatic fixes and existing per-game overrides still apply. Keep exceptions for the few games that need them.

[Target values and limits](SOURCES-SETUP.md) · [Dolphin](SOURCES-DOLPHIN.md) · [PPSSPP](SOURCES-PPSSPP.md)

## Choose the next test

**Home → 8 GB optimizer → Open simulation** works offline. The seven incidents and measurements are invented to illustrate decisions. One Wii U example has no measurement. The firmware comparison under each example uses the same two fictional inventories. Changing goals never writes to Android.

**My library** uses the last nonempty PC and USB scans in the output folder. Each copy keeps its own observations. The newest local record by modification time must be a supported, matching USB diagnostic. A newer manual record or tied times can require a fresh test. The tool cannot verify that an old observation is still valid after changing device, driver or firmware. Re-test after changes. For one file choose its emulated platform and **Open diagnostic**. These private HTML files contain game titles, configuration advice and selected device readings.

The plan prioritizes thermal warnings and recorded exits. It suggests one test, a success check and how to undo it. Review title fixes before changing a setting. Readings are optional. Missing values remain unknown. Battery temperature describes the battery. Android P95 is an interval between frames observable by Android. Confirm actual game speed in the emulator and test battery drain separately without USB.

## Home and family library

**Home → Try demo** opens a sample gallery. With demo active, **Kids mode** shows two fictional selections. Return to **Load my games** or run a real scan. **Gallery** combines your last nonempty PC and USB inventories. Choose a tile to open its settings. Use arrow keys, search, system filter, favorites and the compatibility sort. The report and gallery should stay together.

1. Choose a scanned base game in **Settings → Favorite & access**. Set a favorite or attach your own JPEG or PNG up to 2 MiB. Keep the parent gallery private. It embeds images with their metadata up to a total of 48 MiB before encoding. Other covers use initials.
2. Play the exact copy, check controls, sound, saving and reloading, then use **Record a test**. Confirm the ID where needed and enter the emulator version and notes. After manual validation, explicitly approve that copy under **Favorite & access**. An automated launch can never grant access.
3. Reopen **Home → Kids mode**. This standalone HTML shelf lists approved, manually verified games with initials and console names. No artwork, file paths, parent links, test notes or emulator controls are included. It is an offline chooser. Launch games in the emulator or frontend. Android and other apps remain accessible.
4. New scans, linked tests and changes to approval clear generated local kids pages. Regenerate after each change. Close old browser tabs and replace previously shared copies yourself. Empty scans keep historical data for recovery and exclude the affected inventory from the kids shelf. Rescan after changes on disk. A new copy or manual test needs its own approval.

## Device and firmware

After setting up ADB, **Home → Device & emulators** reads the connected device and saves a private text report with model, build, Android security patch, usable memory, visible external volumes and known emulator versions. A missing entry can reflect Android permissions or a different package name. There is no need to change the firmware.

**Inspect OTA** reads only the text metadata from an Android update ZIP or a standalone metadata file. The fields describe required and target builds. They cannot establish authenticity, memory variant, installation safety or performance. The tool never installs the update or extracts the payload. After a vendor update, record a fresh baseline. Check stick directions, vibration, display orientation and TV output. Only compare settings within one firmware revision.

Detection also saves a companion **device-*.json** with selected build and package information. In **8 GB optimizer**, choose **Compare inventories** to compare two captures, or **Check OTA requirements** to compare one with local update metadata. Missing requirements stay unknown. Keep the two inventory files and check the same device was used. The Android battery saver flag and internal panel refresh rate are snapshots. A 120 Hz reading cannot establish game FPS.

In **Compare settings → Before / after update**, add three complete linked runs from each of two builds using **Add before** and **Add after**. Keep the same settings, emulator version and game scene. Peak PSS changes are shown alongside Android interval changes when coverage permits. A difference cannot identify the cause. The ordinary A/B mode continues to require one build.

## Compare settings

1. Set a single option in your emulator. Start a linked test or a guided USB test. Repeat the same scene for the same duration after the initial compilation. Keep cooling, power mode and capture options consistent.
2. In **Home → Compare settings**, fill in the scene, actual game version and first setting. Confirm and add the corresponding 3.5 diagnostic JSON files. Repeat for the next setting. Alternate at least three independent runs per setting. The app cannot verify what scene or options you used.
3. The tool rejects mismatched runs, duplicate IDs and inconclusive or incident reports. Review rejected runs separately and rule out unstable settings even if other runs were faster. The comparator ranks the median of Android frame-interval 95th percentiles when all samples qualify. Otherwise it ranks only median peak foreground PSS memory. Android timing can include menus and cannot establish game FPS. Ranges may overlap. Save a private comparison JSON for retesting. No emulator settings are overwritten.

Keep USB reports private. Diagnostics include a stable device matching hash derived from the USB serial, package versions and game labels. The raw serial is omitted. Self-tests and demos use synthetic inputs.

## Copy to a mounted microSD

Use **Home → Sync microSD** with a card reader. For a practice run, use two empty PC folders and one small sample file. Choose separate game folders and close other apps writing to them. For conversions, select `convertis` or one of its subfolders. Selecting the parent folder would include private reports and receipts. Hidden files and sidecars are included. The tool skips temporary working files and known partial downloads (`.part`, `.crdownload`, `.!qB`). Keep ongoing downloads separate, as some already have their final names. A missing or mismatched receipt under `convertis` blocks the transfer. Recheck the conversion against its sources before retrying. MTP devices and ADB paths cannot be used here.

Choose **Preview**. Matching files and card-only files are untouched. By default, different files at the same path are kept on the card. Only enable replacement with a third separate backup directory, preferably on another disk. The app checks available space, rechecks the plan, verifies SHA-256 backups under a fresh RP6 folder, then applies file by file after confirmation. Allow extra space for filesystem overhead. FAT32 cannot store individual files of 4 GiB or more. Repeated reads of a large library take time.

If interrupted, previously completed files remain. Keep backups. Inspect any partial file, preview again and restore originals from the backup folder if necessary. Eject safely. The tool does not move saves out of private emulator folders or synchronize deletions.

## Command line examples for 3.5

From the source folder with Python installed, run any of the following. Add `--lang fr` for French.

```text
python retroid_audit.py presets --demo
python retroid_audit.py presets --ini ppsspp.ini --goal balanced --export results
python retroid_audit.py presets --ini ULUS01234_ppsspp.ini --goal battery
python retroid_audit.py presets --ini 00050000101c9400.ini
python retroid_audit.py presets --ini config.ini --azahar-2127 --export results
python retroid_audit.py presets --inventory device-example.json
python retroid_audit.py optimize --demo --out results
python retroid_audit.py optimize --out results --goal battery
python retroid_audit.py optimize --out results --system ps3 --diagnostic diagnostic-example.json
python retroid_audit.py firmware --demo
python retroid_audit.py firmware --before device-a.json --after device-b.json
python retroid_audit.py firmware --before device-a.json --ota update.zip
python retroid_audit.py firmware-test --settings 1x --revision 1.0 --scene Bridge --before a1.json a2.json a3.json --after b1.json b2.json b3.json
python retroid_audit.py gallery --demo --out results
python retroid_audit.py gallery --kids --out results
python retroid_audit.py compare --demo
python retroid_audit.py compare --scene Bridge --revision 1.0 --run 1x diagnostic-a.json --run 2x diagnostic-b.json
python retroid_audit.py device --out results
python retroid_audit.py ota update.zip
python retroid_audit.py sync-sd --source Games --card Card
```

The last command previews. Add `--apply` to copy. To replace conflicts, add both `--replace --backup Backups` and preview again before applying.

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

Back up saves first. Review the [tool links](LISEZ-MOI.md#convertir-une-copie) and select trusted executables in **Tools**. The supported paths include DolphinTool for RVZ, maxcso for CSO, chdman for eligible CHD inputs, ZArchive for WUA and a built-in WUD to WUX converter. Switch files are audit-only. NSZ/XCZ conversion is paused pending a verified round trip. Confirm the installed emulator reads the target format. PS3, Vita, Xbox and Switch 2 keep their original formats.

Each conversion checks its tool before writing output. Use chdman 0.265+ or maxcso 1.13.0+. For tools without a version command, use the exact verified builds of [Dolphin 2612 x64](https://dl.dolphin-emu.org/releases/2612/dolphin-2612-x64.7z) and [ZArchive 0.1.2](https://github.com/Exzap/ZArchive/releases/tag/v0.1.2). Keep DolphinTool with the other files from its archive. Linux integration tests use `usr/bin/dolphin-tool` from the official [2612 x64 AppImage](https://dl.dolphin-emu.org/releases/2612/dolphin-2612-x64.AppImage). Other builds, including newer ones, can be rejected. Auditing requires none of these tools.

Enable the desired options before scanning. Try one file first. Allow up to twice its size plus 512 MiB of free space. Inspect the conversion CSV. Keep the originals and test both versions in the same scene before batch conversion.

- Each verified result gets an atomic receipt in `correspondances` with the method, tool version and SHA-256 of both the source data and the exact output. This includes CD tracks and Wii U components. Keep this folder private and the sources available.
- Auditing, microSD preview, copying and USB diagnostics recheck files under `convertis`, including subfolders. **An output file alone does not prove a successful conversion.** Files moved outside this tree have no automatic provenance check. Verify independent originals separately.
- A recheck withdraws the existing authorization. If a known output hash differs, the program refuses reuse before starting the converter. Legacy receipts need a full recheck. For WUA a fresh archive must match byte for byte, so another valid encoding may be refused. Use a fresh output folder if source data changes.
- A timeout means verification was interrupted. Each external process has a time limit. CHD verification and extraction budgets scale with size. `RP6_CONVERTER_TIMEOUT_SECONDS` overrides the conversion deadline for testing. The version check has its own ten-second limit. After a failure or cancellation, repeat the full check before transferring.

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
