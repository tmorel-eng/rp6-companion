# Returning a Retroid Pocket 6 8 GB to stock Android

**Evidence reviewed December 31, 2026 · RP6 Companion 3.4**

**If a reliable way back matters, keep stock Android until Retroid confirms a recovery route for your unit.** The public sources reviewed here did not establish a Retroid factory image and matching instructions for restoring the 8 GB Pocket 6 from LineageOS. Retroid may offer files or service privately. Availability and cost remain unconfirmed. No firmware was downloaded, flashed or tested on hardware.

## Choose the next step

| Current situation | What to do |
| --- | --- |
| Still on Retroid Android 13 | Save the original build details and game data. Ask Retroid for the recovery procedure before deciding whether to switch. |
| LineageOS boots | Keep it running while you export data and obtain the correct recovery procedure. A factory reset deletes data and leaves the installed OS in place. |
| Only recovery or the boot menu opens | Record the exact screen and errors. Ask Retroid about recovery for this boot state before wiping anything. |
| No usable boot menu | Ask Retroid about service or an authorized repair route. Avoid experimenting with another unit’s emergency loader or partition images. |
| You already have a full backup made on this unit before the switch | Keep the original unchanged and make a working copy. Ask the backup tool’s author and Retroid to confirm coverage, integrity, compatibility and the recovery method for your current state. |

### Ask Retroid for the exact recovery package

[Retroid’s contact page](https://www.goretroid.com/pages/about-us) lists **sales@goretroid.com** for customer service and links to the company’s Discord. Use a private support channel for order details. A post by another user in a support server does not establish a file’s origin.

> I have a Retroid Pocket 6 with 8 GB of RAM and ___ GB of storage. I want to return from LineageOS to Retroid’s original Android 13. My current build is ___ and the console currently boots to ___. My original Retroid build was ___, if known. Can you confirm a supported recovery procedure for my hardware revision and button layout? Please provide the matching complete package, its verification details, the required tool and version, expected data loss and any downgrade restrictions. If recovery requires service, what are my options?

If still on stock, explain that the change is only planned. Confirm the model and RAM variant from purchase information. Include the D-pad position and any previous bootloader changes. Do not send passwords, account recovery codes, full storage images or game files.

## Why the available downloads are insufficient

- [Retroid’s RP6 specifications](https://www.goretroid.com/products/retroid-pocket-6-handheld) list Android 13, both RAM options and incremental OTA support. The [public software page](https://www.goretroid.com/pages/software) documents the Pocket 2. [Android’s incremental OTA documentation](https://source.android.com/docs/core/ota/tools) requires an exact starting build. A stock incremental update cannot reconstruct the original system from LineageOS.
- The [LineageOS RP6 page](https://wiki.lineageos.org/devices/RP6/) lists 24.0 based on Android 17 and the previous 23.2 based on Android 16. The [RP6 installation guide](https://lineageos.github.io/lineage_wiki/devices/RP6/install/) requires up-to-date stock Android 13 at the start, replaces boot components and recovery, then formats internal storage. Its suggestion to return to stock gives no reverse procedure. The [RP6 downloads](https://download.lineageos.org/devices/RP6/builds) and [updater](https://lineageos.github.io/lineage_wiki/devices/RP6/update/) supply LineageOS.
- The maintainers’ [RP6 device record](https://github.com/LineageOS/lineage_wiki/blob/main/_data/devices/RP6.yml) identifies an A/B device. The [RP6 firmware list](https://github.com/LineageOS/android_device_retroidpocket_RP6/blob/lineage-24.0/proprietary-firmware.txt) includes ABL, UEFI and XBL. The [shared board configuration](https://github.com/LineageOS/android_device_ayn_qcs8550-common/blob/lineage-24.0/BoardConfigCommon.mk) also lists system, vendor and recovery for A/B updates. [Android can reuse the other slot](https://source.android.com/docs/core/ota/ab/ab_implement) during updates. These sources give no assurance that either slot still contains a complete bootable Retroid system. Avoid switching slots or relocking the bootloader as a recovery experiment.
- The [RP6 component manifest](https://github.com/LineageOS/android_device_retroidpocket_RP6/blob/lineage-24.0/proprietary-files.txt) names `RP6.20260615.223211` as the source for most listed components. That identifier documents their origin. It provides no evidence that a complete matching factory image is available or suitable for your unit.

### Community tools and backup claims

[ROCKNIX’s RP6 guide](https://rocknix.org/devices/retroid/retroid-pocket-6/) backs up the Android bootloader component called ABL. That copy alone cannot restore the OS partitions. The [community RP6 emergency recovery project](https://github.com/nibiru5/Retroid-Pocket-6_12gb_EDL-Factory-Image#readme) explicitly targets a **12 GB** device. The [Gamma recovery guide](https://github.com/TheGammaSqueeze/Retroid_Pocket_Stock_Firmware#readme) covers the Mini and Pocket 5. Neither establishes compatibility with this 8 GB model. Community file shares remain unverified. A checksum supplied with a third-party archive cannot authenticate its origin.

## Protect saves before any reset

1. Keep a private [USB inventory](SOURCES-FIRMWARE.md) and emulator versions. A device JSON, settings preset or microSD synchronization log contains no restorable system image.
2. Make an in-game save and close each emulator. Export saves, memory cards, controller profiles and settings using each app’s own tools. Copy them off the handheld and preserve a second copy. Check that the archives open and test a save from a copy where possible.
3. Check both internal storage and microSD. For example, [PPSSPP on Android](https://www.ppsspp.org/docs/getting-started/save-data-and-storage/) can store data in an app-specific folder. Its [ordinary saves and save states](https://www.ppsspp.org/docs/faq/) are separate. Preserve ordinary saves even if you have states.
4. Keep account recovery access available separately. [Google’s Android backup guide](https://support.google.com/android/answer/2819582?hl=en) rules out restoring a higher-version backup to a lower Android version. [Seedvault’s FAQ](https://github.com/seedvault-app/seedvault/wiki/FAQ) also describes app exclusions. Check individual exports before relying on any backup.
5. After a vendor-guided recovery, confirm the expected Retroid build and updater. Check both sticks, triggers, vibration, orientation, fan, audio, Wi-Fi and microSD access. Restore one game save first. Keep the backups until the game loads and saves again.
