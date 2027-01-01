# USB launch contracts for 3.5

The launcher builds a single Android intent for a title already present on the device. It requests a launch and leaves control of the current game and save data with the player. **Save and exit the running game normally before the next request.** Never use a batch of launches as a compatibility score.

## Device setup

1. Set up each emulator on the console. Grant access to the games folder in that emulator and scan its library. Open one known working game, then save and close it.
2. Use the same folder as the storage access framework (SAF) root. If access was granted to `/storage/ABCD-0123/ROMs`, keep that root even for a game in `/storage/ABCD-0123/ROMs/PSP/Action`. The microSD volume ID and case must match the device. For the primary Android user, `/sdcard` and `/storage/emulated/0` refer to the same volume.
3. Check that the right game and edition appear. On a refusal, a warning, an old game reopening or a permissions dialog, use manual observation and review the folder and package. After updating an emulator, repeat the check.

RP6 Companion supports the Android external storage provider on the primary user profile. The precise root matters because the tree URI denotes the folder granted to the **emulator**. The second URI segment identifies the complete document relative to the volume. The launcher encodes these separately and does not grant permissions. There is no fallback to raw file paths, cloud providers or arbitrary activities. See [DocumentsContract](https://developer.android.com/reference/android/provider/DocumentsContract#buildDocumentUriUsingTree(android.net.Uri,java.lang.String)) and [AOSP ExternalStorageProvider](https://github.com/aosp-mirror/platform_frameworks_base/blob/main/packages/ExternalStorageProvider/src/com/android/externalstorage/ExternalStorageProvider.java).

## Evidence and limits

The table describes intent inputs. It does not certify format support in an installed version, performance on the Pocket 6, or game compatibility. [Daijishō launcher definitions](https://github.com/TapiocaFox/Daijishou/wiki/Start-Arguments) provide useful evidence for package names, alternate builds and interfaces with no public Android code. The utility deliberately omits task clearing and process termination flags. These omissions can prevent a repeat launch in a still-running emulator.

| Platform | Intent and evidence | What to check |
|---|---|---|
| GameCube, Wii | Dolphin's [StartupHandler](https://github.com/dolphin-emu/dolphin/blob/master/Source/Android/app/src/main/java/org/dolphinemu/dolphinemu/utils/StartupHandler.kt) reads `AutoStartFile` on [MainActivity](https://github.com/dolphin-emu/dolphin/blob/master/Source/Android/app/src/main/AndroidManifest.xml). The Daijishō configuration supplies the URI in this field. | ISO, RVZ, WIA, GCM for GameCube or WBFS for Wii. Check multi-disc transitions manually. |
| PSP | [PPSSPP manifest](https://github.com/hrydgard/ppsspp/blob/master/android/AndroidManifest.xml) and [PpssppActivity](https://github.com/hrydgard/ppsspp/blob/master/android/src/org/ppsspp/ppsspp/PpssppActivity.java) accept VIEW with URI data. Standard and Gold share the activity class. | ISO, CSO and CHD. Confirm the installed version supports the format. |
| PS1, PS2 | Daijishō documents `bootPath` with a SAF URI for DuckStation and AetherSX2 variants. [NetherSX2](https://github.com/Trixarian/NetherSX2-patch) builds can use the AetherSX2 package. | Experimental. PS1 CHD or CUE with its tracks, PS2 CHD or ISO. The package alone cannot establish the specific fork. Some DuckStation beta builds require a different path convention. |
| PS3 | [aPS3e EmulatorActivity](https://github.com/aenu1/aps3e/blob/main2/app/src/main/java/aenu/aps3e/EmulatorActivity.java) accepts `game_dir`. The [ES-DE Android definition](https://gitlab.com/es-de/emulationstation-de/-/blob/master/resources/systems/android/es_systems.xml) derives the installation directory from a game serial. | Only a verified .ps3 shortcut for an installed game using aPS3e's default location. The shortcut can be on a microSD card. The app itself opens the installation on internal storage. Check the game beforehand. No package installation. |
| Wii U | The [Cemu Android port](https://github.com/SSimco/Cemu/blob/android-port/src/android/app/src/main/java/info/cemu/cemu/emulation/EmulationActivity.kt) reads VIEW data for its [declared formats](https://github.com/SSimco/Cemu/blob/android-port/src/android/app/src/main/AndroidManifest.xml). | WUA, WUX, WUD. Confirm installed updates and DLC in Cemu. |
| Switch | Daijishō specifies the Eden package, its activity and TECH_DISCOVERED action. | Experimental. NSP and XCI or NSZ and XCZ if the installed build supports them. Confirm a base game before launch. The extension cannot distinguish updates or DLC. No Switch 2. |
| 3DS | Azahar's [Game model](https://github.com/azahar-emu/azahar/blob/master/src/android/app/src/main/java/org/citra/citra_emu/model/Game.kt) sends a VIEW URI to EmulationActivity. The [build variants](https://github.com/azahar-emu/azahar/blob/master/src/android/app/build.gradle.kts) use two package names. | CCI only. Installed titles and CIA packages are excluded. |
| DS | [melonDS Android](https://github.com/rafaelvcaetano/melonDS-android#integration-with-third-party-frontends) documents the legacy `uri` string for the LAUNCH_ROM intent. | NDS. Scan the game inside melonDS first to avoid using a different save folder. Use manual mode if the installed version no longer accepts this string. |
| N64 | [Mupen64Plus AE](https://github.com/mupen64plus-ae/mupen64plus-ae/blob/master/app/src/main/java/paulscode/android/mupen64plusae/ActivityHelper.java) forwards the URI from SplashActivity to the gallery. Daijishō documents the FZ variants. | N64, Z64, V64. Check the game starts beyond the gallery. |

## Interpreting Android output

[ADB](https://developer.android.com/tools/adb#am) waits for the activity with `am start -W`. [Android's Activity Manager](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/am/ActivityManagerShellCommand.java) can report both a warning and an OK status. The parser rejects warnings, errors, timeouts, hot resumes and contradictory statuses. An accepted request still requires checking the game, picture, audio, input and save handling.

Run `python3 -m unittest -v test_lanceurs_usb` to check the contracts, path handling and sample Android replies offline. The tests use synthetic data.
