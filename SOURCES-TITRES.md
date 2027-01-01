# Built-in game recommendations

This reference covers the offline catalogue in `titres.py`. The English display text lives in `titres_en.py`. Each recommendation carries its own source URL. The pinned references below identify the source versions checked on 30 December 2026.

| Platform | Exact IDs | Distinct titles on that platform |
|---|---:|---:|
| GameCube | 27 | 9 |
| Wii | 48 | 12 |
| Wii U | 99 | 34 |
| Switch | 39 | 38 |
| PS3 | 1 | 1 |
| **Total** | **214** | **94** |

One title can have several regional IDs. A game released on two platforms counts once on each. There are 90 distinct displayed names and 231 recommendation records across the 214 IDs. The totals exclude downloadable databases, user profiles and diagnostic suggestions.

**These are documentation-based checks.** None of the counts measures playable games or successful tests on a Retroid Pocket 6. The test scenes are suggestions for comparing two runs. Keep the emulator version, game update, controls, driver and scene the same, then change one option at a time. Test save and reload separately for each file.

## How to check an entry

1. Confirm the full game ID in the emulator. Title suggestions include all known regions, even if a filename mentions a region.
2. Open the source in the game's report. A Nintendo page documents the original game. A project profile documents a setting or change in that emulator.
3. For an emulator update or a different game revision, give priority to the profile supplied with the installed version. Avoid overriding global options to address one title.

## GameCube and Wii

The disc IDs come from headers in [Dolphin's GameSettings directory](https://github.com/dolphin-emu/dolphin/tree/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings). Only explicitly listed six-character codes are included. For example, the European Brawl disc is listed in its own file, and the US Mario Power Tennis disc has a separate header. These entries do not infer missing region codes from a shared prefix.

| Game | Dolphin ID source | What to check |
|---|---|---|
| Super Mario Galaxy | [RMG.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/RMG.ini#L1) | Pointer and CPU access to the EFB |
| Super Mario Galaxy 2 | [SB4.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/SB4.ini#L1) | Pointer and deferred cache invalidation |
| Donkey Kong Country Returns | [SF8.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/SF8.ini#L1) | Texture filtering and character outlines |
| New Super Mario Bros. Wii | [SMN.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/SMN.ini#L1) | Vertex rounding and animation |
| The Legend of Zelda: Twilight Princess (GameCube) | [GZ2.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/GZ2.ini#L1) | Map rendering and VBI Skip |
| The Legend of Zelda: Twilight Princess (Wii) | [RZD.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/RZD.ini#L1) | Map rendering and VBI Skip |
| The Legend of Zelda: The Wind Waker | [GZL.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/GZL.ini#L1) | EFB copies when using the Picto Box |
| Super Mario Sunshine | [GMS.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/GMS.ini#L1) | Cleaning surfaces and EFB access |
| Mario Party 5 | [GP5.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/GP5.ini#L1) | Dialog boxes and Pushy Penguins |
| Super Paper Mario | [R8P.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/R8P.ini#L1) | Bounding box and 2D/3D transitions |
| Paper Mario: The Thousand-Year Door | [G8M.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/G8M.ini#L1) | Bounding box and paper effects |
| Wii Sports | [RSP.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/RSP.ini#L1) | Dual Core and motion controls |
| Wii Play | [RHA.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/RHA.ini#L1) | Dual Core and aiming |
| Mario Power Tennis | [GOM.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/GOM.ini#L1), [GOME01.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/GOME01.ini#L1) | [GameCube buttons and Power Shots](https://www.nintendo.com/fr-fr/Jeux/Nintendo-GameCube/Mario-Power-Tennis-268324.html) |
| Kirby Air Ride | [GKY.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/GKY.ini#L1) | [Automatic acceleration and charging](https://www.nintendo.com/fr-fr/Jeux/Nintendo-GameCube/Kirby-Air-Ride-268214.html) |
| Super Smash Bros. Melee | [GAL.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/GAL.ini#L1) | [Trigger inputs and multiple controllers](https://www.nintendo.com/fr-fr/Jeux/Nintendo-GameCube/Super-Smash-Bros-Melee-268951.html) |
| Mario Kart: Double Dash!! | [GM4.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/GM4.ini#L1) | [Z for switching and L/R for drifting](https://www.nintendo.com/fr-fr/Jeux/Nintendo-GameCube/Mario-Kart-Double-Dash--268269.html) |
| Mario Kart Wii | [RMC.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/RMC.ini#L1) | [GameCube or Classic Controller](https://www.nintendo.com/fr-fr/Jeux/Wii/Mario-Kart-Wii-281848.html) |
| Super Smash Bros. Brawl | [RSB.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/RSB.ini#L1), [RSBP01.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/RSBP01.ini#L1) | [GameCube or Classic Controller](https://www.nintendo.com/fr-fr/Jeux/Wii/Super-Smash-Bros-Brawl-283366.html) |
| Wii Sports Resort | [RZT.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/RZT.ini#L1) | [MotionPlus support and calibration](https://www.nintendo.com/fr-fr/Jeux/Wii/Wii-Sports-Resort-283982.html) |
| The Legend of Zelda: Skyward Sword | [SOU.ini](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Data/Sys/GameSettings/SOU.ini#L1) | [MotionPlus sword direction](https://www.nintendo.com/fr-fr/Jeux/Wii/The-Legend-of-Zelda-Skyward-Sword-283531.html) |

Android uses negative labels for some positive settings. For example, `EFBAccessEnable = True` means the option to skip CPU access should be off. See the [Dolphin Android settings presenter](https://github.com/dolphin-emu/dolphin/blob/eb282819b2cf1a1fe8dcfa58a36354a777b3c0d0/Source/Android/app/src/main/java/org/dolphinemu/dolphinemu/features/settings/ui/SettingsFragmentPresenter.kt). The built-in checks do not install INI files, patches or cheats.

## Wii U

All 99 IDs are present in the `titleIds` fields of 32 [Cemu graphics pack definitions](https://github.com/cemu-project/cemu_graphic_packs/tree/496df20311147cfd22523445eea71961115602ab). The rules for New Super Mario Bros. U cover three base-game editions. The LEGO City Undercover definition omits the leading zeroes, so the catalogue represents its IDs as 16 hexadecimal digits. The resolution check reads TV presets only. The GamePad screen has a different resolution.

These additional packs provide the following comparison points.

| Reference | TV preset | Suggested comparison |
|---|---|---|
| [Super Mario Maker](https://github.com/cemu-project/cemu_graphic_packs/blob/496df20311147cfd22523445eea71961115602ab/Resolutions/SuperMarioMaker_Resolution/rules.txt) | 1280 × 720 | Creating a stage on the GamePad and playing it |
| [Paper Mario: Color Splash](https://github.com/cemu-project/cemu_graphic_packs/blob/496df20311147cfd22523445eea71961115602ab/Resolutions/ColorSplash_Resolution/rules.txt) | 1280 × 720 | Card selection and battle effects |
| [Nintendo Land](https://github.com/cemu-project/cemu_graphic_packs/blob/496df20311147cfd22523445eea71961115602ab/Resolutions/NintendoLand_Resolution/rules.txt) | 1280 × 720 | TV and GamePad views |
| [LEGO Star Wars: The Force Awakens](https://github.com/cemu-project/cemu_graphic_packs/blob/496df20311147cfd22523445eea71961115602ab/Resolutions/LegoStarWars_Resolution/rules.txt) | 1280 × 720 | Split-screen co-op |
| [DuckTales: Remastered](https://github.com/cemu-project/cemu_graphic_packs/blob/496df20311147cfd22523445eea71961115602ab/Resolutions/DucktalesRemastered_Resolution/rules.txt) | 1920 × 1080 | Sprite edges and jump timing |
| [Shovel Knight](https://github.com/cemu-project/cemu_graphic_packs/blob/496df20311147cfd22523445eea71961115602ab/Resolutions/ShovelKnight_Resolution/rules.txt) | 1920 × 1080 | Text and scrolling backgrounds |
| [Minecraft: Story Mode](https://github.com/cemu-project/cemu_graphic_packs/blob/496df20311147cfd22523445eea71961115602ab/Resolutions/MinecraftStoryMode_Resolution/rules.txt) | 1280 × 720 | Timed dialogue and resuming an episode |
| [Star Fox Guard](https://github.com/cemu-project/cemu_graphic_packs/blob/496df20311147cfd22523445eea71961115602ab/Resolutions/StarFoxGuard_Resolution/rules.txt) | 1280 × 720 | Switching cameras by touch |
| [The Wonderful 101](https://github.com/cemu-project/cemu_graphic_packs/blob/496df20311147cfd22523445eea71961115602ab/Resolutions/Wonderful101_Resolution/rules.txt) | 1280 × 720 | Formations and camera framing |

The optional lower preset reduces sharpness. Try it only if the Android port supports that pack and the original setting is too slow. The catalogue excludes the demo IDs beginning with `00050002`.

## Switch

The [3decker-NX Switch 1 ID table](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md) provides the title-to-ID cross-check. It is a third-party index. None of its performance claims, emulator settings or benchmarks is imported. The original-game controls and version requirements come from Nintendo. Eden-specific fixes link to the relevant project change in each recommendation.

| Game | Base ID | Official reference |
|---|---|---|
| Donkey Kong Country Returns HD | [`01009D901BC56000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1633) | [Modern mode](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Donkey-Kong-Country-Returns-HD-2590475.html) |
| Mario vs. Donkey Kong | [`0100B99019412000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1862) | [Local co-op](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Mario-vs-Donkey-Kong-2445644.html) |
| Kirby Star Allies | [`01007E3006DDA000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1809) | [Recruiting an ally](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Kirby-Star-Allies-1233956.html) |
| Kirby’s Return to Dream Land Deluxe | [`01006B601380E000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1811) | [Helper Magolor](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Kirby-s-Return-to-Dream-Land-Deluxe-2267334.html) |
| Kirby’s Dream Buffet | [`0100A8E016236000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1810) | [Players on one system](https://www.nintendo.com/fr-fr/Jeux/Jeux-a-telecharger-sur-Nintendo-Switch/Kirby-s-Dream-Buffet-2238462.html) |
| Yoshi’s Crafted World | [`01006000040C2000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L2398) | [Mellow Mode](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Yoshi-s-Crafted-World-1233953.html) |
| New Super Mario Bros. U Deluxe | [`0100EA80032EA000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1944) | [Nabbit](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/New-Super-Mario-Bros-U-Deluxe-1438640.html) |
| Mario Golf: Super Rush | [`0100C9C00E25C000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1857) | [Golf Adventure controls](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Mario-Golf-Super-Rush-1923515.html) |
| Luigi’s Mansion 3 | [`0100DCA0064A6000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1848) | [Unlocking Gooigi](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Luigi-s-Mansion-3-1437312.html) |
| Captain Toad: Treasure Tracker | [`01009BF0072D4000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1544) | [Two-player adventure from 1.1.0](https://www.nintendo.com/fr-fr/Assistance/Achats-et-abonnements/Jeux/Comment-mettre-a-jour-Captain-Toad-Treasure-Tracker-1514930.html) |
| Pikmin 3 Deluxe | [`0100F4C009322000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L2038) | [Co-op story](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Pikmin-3-Deluxe-1821101.html) |
| Pikmin 4 | [`0100B7C00933A000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L2039) | [Pebble Pitcher](https://fr-americas-support.nintendo.com/app/answers/detail/a_id/62789/p/989) |
| Super Mario Maker 2 | [`01009B90006DC000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L2217) | [Creating courses together](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Super-Mario-Maker-2-1514009.html) |
| Super Mario 3D All-Stars | [`010049900F546000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L2212) | [Camera inversion from 1.1.0](https://www.nintendo.com/fr-fr/Assistance/Nintendo-Switch/Mises-a-jour-des-logiciels/Comment-mettre-a-jour-Super-Mario-3D-All-Stars-1844226.html) |
| The Legend of Zelda: Echoes of Wisdom | [`01008CF01BAAC000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L2281) | [Tri Rod echoes](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/The-Legend-of-Zelda-Echoes-of-Wisdom-2590490.html) |
| Animal Crossing: New Horizons | [`01006F8002326000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1444) | [Island save data](https://www.nintendo.com/fr-fr/Assistance/Achats-et-abonnements/Jeux/FAQ-aide-relative-aux-donnees-de-sauvegarde-et-au-mode-multijoueur-Animal-Crossing-New-Horizons--1747790.html) |
| Nintendo Switch Sports | [`0100D2F00D5C0000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L1956) | [Handheld and controller restrictions](https://www.nintendo.com/fr-fr/Assistance/Achats-et-abonnements/Jeux/FAQ-de-Nintendo-Switch-Sports-2213194.html) |
| Pokémon: Let’s Go, Pikachu! | [`010003F003A34000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L2057) | [Joy-Con and Support Play](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Pokemon-Let-s-Go-Pikachu-1382836.html) |
| Pokémon: Let’s Go, Eevee! | [`0100187003A36000`](https://github.com/3decker/3decker-NX/blob/394c73cd26b57378ad193066db816ca9e8e93de6/README.md#L2056) | [Joy-Con and Support Play](https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/Pokemon-Let-s-Go-Evoli-1382835.html) |

For [Skyward Sword HD](https://www.nintendo.com/en-gb/Games/Nintendo-Switch-games/The-Legend-of-Zelda-Skyward-Sword-HD-1923575.html), the right stick controls the sword in button mode. This control scheme belongs to the Switch edition. The Wii edition requires MotionPlus. Controller support on an original console does not guarantee that an Android emulator can reproduce it.

## PS3

FIFA 19's `NPEB02461` came from the submitted game log. The [aPS3e FAQ](https://github.com/aenu1/aps3e/wiki/FAQ-for-aPS3e_EN) and [settings labels](https://github.com/aenu1/aps3e/blob/main/app/src/main/res/values-fr/strings.xml) document game profiles and the LLVM setting. Reducing the compilation thread count from four to two is a reversible experiment for a reported low-memory exit during compilation. It has no demonstrated effect on the user's device.

## Automated checks

Run `python -m unittest -v test_titres` from the project directory. Tests cover exact IDs, region ambiguity, similar titles across platforms, example demo and update IDs, read-only lookup results, source URL constraints and full English coverage of recommendation text. They use no network connection or game files.
