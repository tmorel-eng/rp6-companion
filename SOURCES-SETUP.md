# One-time emulator setup

Choose **Balanced**, **Image quality** or **Battery life**. With a USB inventory, the checklist lists recognized packages and their reported versions at capture time. Without one it shows examples. A package name alone cannot identify every fork or reveal the settings in use. The checklist makes no device changes and reads no app-private files.

## Start with one global setup

1. Save a backup. With the game closed, configure the controller and graphics in the emulator’s main settings. Keep the emulator’s built-in compatibility fixes enabled.
2. Where local preset preparation is available, use an **exported copy from the installed build**. Review the proposed changes. Check the effective settings in the app after applying them yourself. Keep exported files private because they can contain paths and other personal settings.
3. Try a typical title and a demanding one after compilation. Check motion, sound, text, controls and in-game saves. Test battery life separately without USB, at equal brightness and duration.
4. If only one title has trouble, check whether it already has a custom profile. Test one change in that profile where supported. If several games regress, restore the previous global settings.

A global setting supplies a default. Built-in compatibility rules can adjust behavior automatically for matching titles. Personal game profiles may override global values. Exact behavior varies with the emulator and version. Keep existing game profiles and avoid applying a single game’s workaround to the whole library.

## Local preset targets

| Exported file | Balanced | Image quality | Battery life |
| --- | --- | --- | --- |
| Official Dolphin · GFX.ini | Cap at 2×, retain 1× and use 1× for Auto | 2× | 1× |
| PPSSPP · ppsspp.ini | 3× PSP | 4× PSP | 2× PSP |

For Dolphin, the checklist also recommends disabling extra anti-aliasing where supported by the export (MSAA 1 and SSAA off). PPSSPP changes concern rendering resolution only. The [game adapter](SOURCES-PPSSPP.md) can also use an existing exported game profile. See [Azahar](SOURCES-AZAHAR.md) for additional global controls. These are starting points chosen for this project. The upstream references establish which settings exist. They do not establish measured speed, temperature or battery gains on an 8 GB Retroid Pocket 6.

## Project references

| Emulator | Supported guidance and limits |
| --- | --- |
| Dolphin | The [performance guide](https://dolphin-emu.org/docs/guides/performance-guide/) describes resolution costs on mobile GPUs. The [graphics configuration](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Config/GraphicsSettings.cpp) defines the settings. The [FAQ](https://dolphin-emu.org/docs/faq/) explains built-in GameINI files. |
| PPSSPP and Gold | The [recommended settings](https://www.ppsspp.org/docs/settings/recommended/) explain resolution choices. The [compatibility loader](https://github.com/hrydgard/ppsspp/blob/master/Core/Compatibility.cpp) reads the bundled compat.ini. [Custom game configurations](https://www.ppsspp.org/docs/reference/custom-game-configs/) explain the gear icon and separate overrides. |
| AetherSX2 and NetherSX2 | The [NetherSX2 FAQ](https://github.com/Trixarian/NetherSX2-patch/blob/main/assets/faq.html) discusses GameDB, defaults, risks of changing cycle timing and individual game properties. Check the installed fork. |
| Azahar, Lime3DS and Citra | [Azahar’s Android configuration](https://github.com/azahar-emu/azahar/blob/master/src/android/app/src/main/jni/default_ini.h) defines resolution factors. [Azahar 2127.0](https://github.com/azahar-emu/azahar/discussions/2853) added Android game profiles. Older versions and other forks can differ. |
| Eden | The [Android scaling fix](https://git.eden-emu.dev/eden-emu/eden/pulls/3361) illustrates a build-specific risk of downscaling. Check the installed build against [project releases](https://git.eden-emu.dev/eden-emu/eden/releases) before experimenting. |
| Cemu Android | The [Android port](https://github.com/SSimco/Cemu) is experimental. [Cemu graphic packs](https://github.com/cemu-project/cemu_graphic_packs) are title-specific. Confirm availability on Android before relying on them. |
| aPS3e | The [Android FAQ](https://github.com/aenu1/aps3e/wiki/FAQ-for-aPS3e_EN) describes long-press custom configuration. [RPCS3 configuration](https://github.com/RPCS3/rpcs3/blob/master/rpcs3/Emu/system_config.h) provides upstream defaults. Check whether the Android build exposes each control. |
| Vita3K | [Android releases](https://github.com/Vita3K/Vita3K-Android/releases) document fractional scaling and the optional touch toggle. |
| Other recognized apps | See [DuckStation game fixes](https://github.com/stenzek/duckstation/blob/master/src/core/game_database.cpp), [RetroArch override precedence](https://docs.libretro.com/guides/overrides/), [melonDS Android settings](https://github.com/rafaelvcaetano/melonDS-android/blob/master/app/src/main/res/values/strings.xml) and [Flycast rendering defaults](https://github.com/flyinghead/flycast/blob/master/core/cfg/option.cpp). Packages without specific guidance keep their defaults. |
