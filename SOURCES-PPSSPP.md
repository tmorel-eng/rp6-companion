# PPSSPP global and per-game profiles for the Retroid Pocket 6

A single change to the global rendering resolution can cover games that inherit it. Previously saved per-game settings can still override the global value. The companion reads **one exported copy** of either the global INI or an existing game profile and creates a separate proposal and recovery copy. It never writes into the running emulator or selects a driver.

## Choose a starting value

| Goal | InternalResolution | Render size |
| --- | ---: | ---: |
| Battery | 2 | 960 × 544 |
| Balanced | 3 | 1440 × 816 |
| Quality | 4 | 1920 × 1088 |

These are local trial values. The [PPSSPP graphics guide](https://www.ppsspp.org/docs/settings/graphics/) explains the 480 × 272 PSP base, how 4× fits a 1080p screen, the software renderer's 1× limit and potential graphics artifacts. The [recommended settings](https://www.ppsspp.org/docs/settings/recommended/) include 2× as a lighter option. The middle 3× step is a compromise chosen here. No battery savings, game speed or compatibility have been measured on the handheld. A proposed multiplier above your current one can increase rendering cost even with the Battery preset.

## Global trial and recovery

1. Locate your existing Memory Stick folder in PPSSPP. See [Android storage](https://www.ppsspp.org/docs/getting-started/save-data-and-storage/) and the [official configuration path](https://www.ppsspp.org/docs/settings/hidden/). Close PPSSPP normally and copy the global `PSP/SYSTEM/ppsspp.ini` to a private PC folder. If Android does not expose it, use the global rendering resolution control in PPSSPP instead. Do not move save data or change storage permissions for this test.
2. Preview the intended change. The source fingerprint identifies the exact input bytes. Export creates a unique folder containing `original/ppsspp.ini`, `proposed/ppsspp.ini` and `README.txt`. A matching current value produces identical copies. Keep both files private because the INI can include recent game paths, account settings and network details.
3. Before applying the proposal, close PPSSPP and check the active file against the original. If the file changed or came from a different build or device, export a fresh copy. Use only the proposed file in place of the active global INI. Leave controls, game-specific files and saves in place.
4. Reopen PPSSPP and verify the rendering resolution. Try the same scene in a game without a custom profile. Check full speed, text, menu edges, audio and input. To undo, close PPSSPP and restore the original global file. Restoring the file also resets unrelated settings changed since export. If those changes matter, manually return only the rendering resolution to the preview's initial value.

## Existing game profile and recovery

1. Use PPSSPP itself to save a game configuration first. Close the emulator. Privately export the entire existing `PSP/SYSTEM/<ID>_ppsspp.ini` from your own device without renaming it. Use the separate game profile preview. The accepted ID is four uppercase ASCII letters followed by five digits, for example `ULUS01234_ppsspp.ini`. Other IDs, VR profiles and global files are excluded.
2. Verify the ID and the existing multiplier. Export keeps the exact filename under both `original` and `proposed`. Close PPSSPP and compare your active profile to the original before replacing just this game's file. If it changed, start with a fresh copy. Keep the global file intact.
3. Replay the same scene. Check text, motion, audio, input and effects. If needed, close PPSSPP and return the matching original to its former location. This restores all settings as they were at export. Keep the files private.

The [game path builder](https://github.com/hrydgard/ppsspp/blob/facf1f401c5fe1cf56c66463352c80ec1f2f7419/Core/Util/PathUtil.cpp#L221-L226) selects the filename. The [graphics settings](https://github.com/hrydgard/ppsspp/blob/facf1f401c5fe1cf56c66463352c80ec1f2f7419/Core/Config.cpp#L992-L1009) mark `InternalResolution` and `SoftwareRenderer` as per-game settings. [Saving and loading](https://github.com/hrydgard/ppsspp/blob/facf1f401c5fe1cf56c66463352c80ec1f2f7419/Core/Config.cpp#L2517-L2632) also handles post-processing and [control mappings](https://github.com/hrydgard/ppsspp/blob/facf1f401c5fe1cf56c66463352c80ec1f2f7419/Core/KeyMap.cpp#L855-L910). Creating a one-key game profile could reset those preferences. The companion never generates a missing profile.

The reader checks for nonempty settings in General, CPU, Graphics, Sound, SystemParam and ControlMapping (Cross, Circle, Start and Select). An existing standard title comment must match the filename. [PPSSPP omits empty sections](https://github.com/hrydgard/ppsspp/blob/facf1f401c5fe1cf56c66463352c80ec1f2f7419/Common/Data/Format/IniFile.cpp#L518-L540), so an empty shader chain may be absent. These structural checks reject common incomplete exports. They cannot establish provenance or guarantee completeness. If your build, mapping or older export is rejected, use the resolution control within PPSSPP for that title.

## Scope and verification

[PPSSPP's configuration table](https://github.com/hrydgard/ppsspp/blob/master/Core/Config.cpp) defines the internal resolution choices from automatic (0) through 10× and allows per-game overrides. The exporter only replaces a single decimal token in an existing `[Graphics]` section. It preserves key spelling, comments, line endings, unknown settings and UTF-8 byte order marks. It leaves graphics backend, clock, frame skipping, audio, compatibility and controller settings unchanged.

Each reader accepts its own filename pattern and a regular local UTF-8 file up to 2 MiB. Both refuse ambiguous graphics keys, duplicate graphics sections, malformed resolution values, explicit software rendering (`SoftwareRenderer` and the previously checked `SoftwareRendering` spelling), hard links, symlinks, Windows reparse points and parent traversal. Neither interprets paths inside the INI. Use an ordinary private output folder outside the emulator's data directories. Only use exported files from your own device. A renamed file cannot be authenticated by the parser.

Run `python -m unittest -v test_psp_profile` to exercise synthetic English and French previews, all three goals, exact byte reversal, repeated exports, invalid inputs, changed previews and failed file verification. File checks cannot establish whether a particular PPSSPP build will accept or retain the setting.
