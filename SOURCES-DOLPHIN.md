# One global Dolphin preset for GameCube and Wii

The companion prepares a proposed copy of Dolphin’s global graphics file. Use it for games that inherit the global settings. A title can still have a built-in or user override. The [Dolphin performance guide](https://dolphin-emu.org/docs/guides/performance-guide/) describes the tradeoff between resolution, anti-aliasing and GPU load. Even 2× can slow a mobile device. The values below are starting points for the RP6 8 GB. No speed, battery life or compatibility result has been measured on the console.

## Prepare and apply once

1. Close Dolphin, back up its user data and obtain a fresh local copy of `Config/GFX.ini` through the access available in your build. A full backup archive is outside this reader’s scope. Select the extracted `GFX.ini` file from your own backup.
2. Select a goal and read the preview. It lists the relevant values from `[Settings]` and the SHA-256 of your source. The tool leaves missing keys absent. If the file contains none of the supported options, check the global enhancements in Dolphin and export a fresh copy.
3. Export into a separate local results folder. Each export creates a new `dolphin-<goal>-…` folder. It holds an exact backup in `original/Config/GFX.ini`, the trial in `proposed/Config/GFX.ini` and instructions in `README.txt`. Keep both copies private. They may include paths or personal settings.
4. To apply the trial, confirm that Dolphin is closed, you are using the same build and the active file still matches the original. With authorized configuration access, use only the proposed file in place of the active `Config/GFX.ini`. Do not replace the entire user folder. If your build restricts file access, enter the displayed values once in its global graphics settings. The companion does not install a file or change Android permissions.
5. Reopen Dolphin and check the global settings. Compare a repeatable scene after compilation, ideally in a game without an override. Check speed, audio, menus and effects. If needed, close Dolphin and restore the original file. A whole-file restore also reverses later unrelated edits. If you have made other changes, restore only the original values shown in the preview.

## Which values can change

| Existing key in `[Settings]` | Battery | Balanced | Quality |
| --- | --- | --- | --- |
| `InternalResolution` | 1× native | 1× for Auto or 1×, otherwise 2× | 2× |
| `MSAA` | 1 (off) | 1 (off) | 1 (off) |
| `SSAA` | False | False | False |

Quality targets a modest 2× trial and can lower a prior setting above 2×. Balanced avoids raising a known fixed resolution. Returning anti-aliasing to the upstream defaults can make diagonal edges look rougher. The tool never selects a graphics backend, disables a compatibility fix, alters an EFB hack or writes to `GameSettings`. Leave game-specific controls and overrides in place.

## Scope and verification

The reader accepts a regular local UTF-8 `GFX.ini` file of at most 512 KiB, with an optional UTF-8 BOM. It preserves unrelated bytes, comments on their own lines, letter case in key names, quotes, spacing, LF or CRLF endings and the presence or absence of a final newline. It accepts internal resolution 0 through 12, MSAA 1, 2, 4 or 8 and Boolean SSAA values including 0 and 1. Versions and forks may support different formats. An ambiguous section, duplicate key, unsupported target value or inline annotation on a targeted value stops the export. Links and paths through Android private data or game settings directories are rejected. No path stored inside the INI is followed.

The proposal is parsed again and each output is read back for byte comparison. When a preview is supplied, changes to the goal, language or file contents invalidate it. Synthetic tests cover exact recovery, repeat exports, missing options, private values, stale previews and invalid input. They do not run Dolphin or verify performance on the RP6.

## Upstream references

- The [global configuration loader](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/ConfigLoaders/BaseConfigLoader.cpp), [file path mapping](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Common/FileUtil.cpp) and [file names](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Common/CommonPaths.h) establish where Dolphin loads graphics settings. The [game configuration loader](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/ConfigLoaders/GameConfigLoader.cpp) distinguishes per-game sections.
- [Graphics settings](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Config/GraphicsSettings.cpp) defines the three keys and their defaults. The internal C++ name `GFX_EFB_SCALE` maps to the INI key `InternalResolution`. [Video configuration](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/VideoCommon/VideoConfig.h) identifies 0 as automatic scaling.
- [Android integer settings](https://github.com/dolphin-emu/dolphin/blob/master/Source/Android/app/src/main/java/org/dolphinemu/dolphinemu/features/settings/model/IntSetting.kt), the [settings presenter](https://github.com/dolphin-emu/dolphin/blob/master/Source/Android/app/src/main/java/org/dolphinemu/dolphinemu/features/settings/ui/SettingsFragmentPresenter.kt) and [Android choices](https://github.com/dolphin-emu/dolphin/blob/master/Source/Android/app/src/main/res/values/arrays.xml) map the resolution multipliers and MSAA values to user-facing choices.
- The [INI reader](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Common/IniFile.cpp), [key comparison](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Common/IniFile.h) and [Boolean conversion](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Common/StringUtil.cpp) inform the supported subset of exported files.
