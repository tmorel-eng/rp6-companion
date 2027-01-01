# Wii U and Switch trials on the Retroid Pocket 6

The offline guide uses exact base-game IDs and the bilingual checks in [SOURCES-TITRES.md](SOURCES-TITRES.md). Each result includes the primary links for that edition. Goal selection changes the comparison to run. No Pocket 6 benchmark establishes performance, battery life or compatibility.

## Android Cemu profiles

The implementation follows [GameProfile.cpp at 7c2324e](https://github.com/SSimco/Cemu/blob/7c2324eda01a3974ff89aa1e4ee7a594d278662a/src/Cafe/GameProfile/GameProfile.cpp#L183-L228) in the SSimco Android port. Cemu first looks for a user file named with 16 lowercase hex digits. It only falls back to the bundled default when the user profile is absent. A newly generated partial user profile could therefore suppress other bundled settings. The companion always requires an existing exported user profile with an explicit setting.

[Profile saving](https://github.com/SSimco/Cemu/blob/7c2324eda01a3974ff89aa1e4ee7a594d278662a/src/Cafe/GameProfile/GameProfile.cpp#L293-L345) stores `[Graphics] accurateShaderMul`. [The formatter](https://github.com/SSimco/Cemu/blob/7c2324eda01a3974ff89aa1e4ee7a594d278662a/src/config/CemuConfig.h#L242-L249) emits lowercase true or false. [The shader compiler](https://github.com/SSimco/Cemu/blob/7c2324eda01a3974ff89aa1e4ee7a594d278662a/src/Cafe/HW/Latte/Core/LatteShader.cpp#L803) uses this setting for strict multiplication. The preview copies only this value from the pinned edition reference. Restoring it can change effects or performance. The setting is independent of the trial goal.

| Title | Japanese ID | US ID | European ID | accurateShaderMul |
| --- | --- | --- | --- | --- |
| Super Mario 3D World | 0005000010106100 | 0005000010145c00 | 0005000010145d00 | false |
| Captain Toad Treasure Tracker | 0005000010180500 | 0005000010180600 | 0005000010180700 | false |
| Breath of the Wild | Guide only | 00050000101c9400 | 00050000101c9500 | true |

Each eligible result links directly to the corresponding file in [the pinned defaults](https://github.com/SSimco/Cemu/tree/7c2324eda01a3974ff89aa1e4ee7a594d278662a/bin/gameProfiles/default). The Japanese Zelda filename in that snapshot contains an uppercase C. Its lookup on a case-sensitive filesystem is uncertain. No value is inferred for it or for other editions. Bundled profiles in other builds can differ.

1. Confirm the installed Cemu build supports this layout. Close it and privately copy the existing user file from `gameProfiles`. If unavailable, keep the in-app profile. Never use a bundled default as input.
2. Check the ID, reference, current value and proposed value. The reader accepts a restricted [INI syntax](https://github.com/SSimco/Cemu/blob/7c2324eda01a3974ff89aa1e4ee7a594d278662a/src/util/IniParser/IniParser.cpp) up to 128 KiB. It refuses missing or ambiguous keys, unsupported IDs, links and mismatched filenames. A renamed file cannot be authenticated.
3. Review the separate copies in `original` and `proposed`. Keep them private. Only replace the corresponding user file while Cemu is closed and the original still matches. Leave drivers, graphics packs and controllers unchanged during comparison. Restore the original copy with Cemu closed to undo this change and any later profile edits.

## Eden for Switch

Use the guide for the exact ID. Record the installed build, driver and existing per-game values first. Verify whether the build includes the referenced change, then reproduce the named scene. For example, [Eden change 3953](https://git.eden-emu.dev/eden-emu/eden/pulls/3953) concerns a Mario Kart 8 Deluxe rendering issue. Nintendo controller counts describe the original game. Test input independently in Eden. Keep changes local to one title, and return to the recorded value if results worsen.

No stable, version-matched Android profile round trip was verified for [Eden](https://git.eden-emu.dev/eden-emu/eden). The guide writes no Eden files. It excludes Switch 2, updates and add-ons. The tests in `python -m unittest -v test_switch_wiiu` use synthetic files and check exact IDs, English and French output, reversibility, unchanged originals, stale previews and failure cleanup.
