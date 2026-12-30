# Contributing to RP6 Companion

A reproducible failure on one device is useful. Open **Issues → New issue → Game settings report** or add to an existing report for the same edition. Cover one game and one change per report. Reports in English or French are welcome.

## Compare two runs

1. Record the base game's public ID, region, version, file format, updates and patches. Include the handheld model, RAM, Android version, performance mode, emulator build and graphics driver version.
2. Start with configuration A. Pick a repeatable scene, such as a lap on the same track with the same number of players. Record first-run compilation separately from later launches.
3. For configuration B, change one option in the game's profile. Repeat the scene under the same conditions. If possible, switch back to A to see whether the difference repeats. To compare file formats, change only the file and keep every setting the same.
4. State how long each run lasted and how often the issue occurred. Separate measurements from impressions. A visible title screen or a successful USB observation leaves gameplay, controls, audio and save handling unverified.

## Protect personal information

Share a short written summary. Leave out raw logs, screenshots with personal details, local paths, account or device IDs, serial numbers and inventory exports. The public game ID is enough. Never attach games, BIOS images, firmware, saves, keys, licenses, tokens or download links for these items.

## Propose code or data

Explain what changes, the evidence for it and the limits of the claim. Check rights to code and data separately. Public access alone does not grant redistribution rights. For third-party material, provide the original link, revision, reuse terms and required attribution. When uncertain, share a link and your own observations. Avoid assuming a license where none is stated.

- Include synthetic tests for the intended case and a similar case that should remain excluded.
- Provide both English and French wording for new advice. Preserve original game IDs, user-entered notes and filenames.
- For new launchers, document the emulator's exported activity, input format and supported package names. Keep the manual fallback available. A launcher must never terminate another game, grant itself access or change system settings.
- From the repository root, run `python -m unittest discover -v` with Python 3.10 or later. Include skipped checks and failures in the report. Distinguish simulations from on-device testing.

See [Sources and validation](SOURCES.md) for the evidence behind the current recommendations.
