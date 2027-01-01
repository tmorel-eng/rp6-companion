# Dolphin per-game profiles

This is an offline PC export for GameCube and Wii. It works with a normal Dolphin installation. The separate [source experiment](experiments/dolphin/README.md) is optional.

## Review and use

1. Audit your local discs in Companion. For a missing or filename-only ID, verify the full six characters in Dolphin and record the confirmed ID with a test note. Run a fresh audit if the collection changed.
2. Review the ID, region and resolution for each proposed profile before exporting. Use one game first.
3. Review the new folder's `README.txt` and `GameSettings/<ID>.ini`. The safest way to test is to enter the single value through Dolphin’s per-game graphics settings. If using a supported user-data import, close Dolphin and make a backup first. Never overwrite an existing profile, replace the whole settings folder or edit Dolphin’s bundled files.
4. Compare the same scene after shader warm-up. Check frame pacing, sound and effects. Restore the prior setting if there is a regression. If you added a new INI, remove only that file to roll back.

| Goal | Untested | Manually validated |
| --- | --- | --- |
| Battery | 1× | 1× |
| Balanced | 1× | 2× |
| Quality | 2× | 2× |

Native 1× is the reference. The 2× proposal is a quality trial. A manual validation applies to the previously tested setup and cannot certify a new scale. No RP6 hardware result is implied. See Dolphin's [performance guide](https://dolphin-emu.org/docs/guides/performance-guide/).

## Eligibility and limits

The exporter uses the original, unlocalized PC cards returned by `conseils.advise`. It accepts a direct disc header ID with a byte revision, or an explicitly recorded manual ID, for ISO, GCM, WIA, RVZ or WBFS. A header identifies the edition without proving image integrity. No reported path is opened. Repeated IDs across PC GameCube and Wii rows are all skipped, including multi-disc sets and multiple revisions. USB-only entries, imported reports without PC provenance, linked conversion copies, receipt-only or filename-only guesses, conflicts, incidents and pending reviews cannot create profiles.

The only key emitted is `InternalResolution` under `[Video_Settings]`. The profile covers every revision with the same full ID. Other corrections, controls, timing and backend remain under Dolphin's control. The tool cannot inspect installed profiles. A user override may supersede a bundled value for the same key. Keep any existing resolution correction and skip that proposal. A revision-specific local INI can also take priority.

## Upstream evidence

Dolphin revision [c0e9ed325a686c258f027355a357ca069d0a6229](https://github.com/dolphin-emu/dolphin/commit/c0e9ed325a686c258f027355a357ca069d0a6229) provides the following behavior.

- [GameConfigLoader.cpp, filenames](https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Core/Core/ConfigLoaders/GameConfigLoader.cpp#L33-L58) orders short, full and revision-specific filenames. Companion only emits the full ID.
- [Section mapping](https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Core/Core/ConfigLoaders/GameConfigLoader.cpp#L108-L118) maps `Video_Settings` to GFX Settings. [GraphicsSettings.cpp](https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Core/Core/Config/GraphicsSettings.cpp#L91) defines `InternalResolution` with native default 1.
- [Separate loaders](https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Core/Core/ConfigLoaders/GameConfigLoader.cpp#L180-L200) read bundled and user game profiles independently.

## Python API

```python
import dolphin_titles

preview = dolphin_titles.plan(cards, goal="balanced", lang="en")
print(preview)
# After reviewing the preview
bundle = dolphin_titles.export(cards, output_folder, expected_preview=preview)
```

Use the same materialized list of cards and options for both calls. Goals are `battery`, `balanced` and `quality`. Languages are `en` and `fr`. Both calls raise `ValueError` without eligible profiles. Export refuses a changed preview and creates a fresh folder under the selected output directory. Run `python3 -B -m unittest test_dolphin_titles` to exercise the disc reader, manual confirmation, ID filtering, collision handling, output content and failure cleanup with synthetic data.
