"""Create an isolated two-file source overlay for a private Azahar Android 2127.1.1 trial."""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil

VERSION = "5f885223e336d9059835cc37255a3999f7dcb042"
DIGEST = "5d83b8dcfd9c02f72017917928f41f01fb441af2dbd232cd35768b16740cdb6e"
MODEL = Path("src/android/app/src/main/java/org/citra/citra_emu/features/settings/model")
HELPER = Path(__file__).with_name("RP6Defaults.java")
BEFORE = "RESOLUTION_FACTOR(SettingKeys.resolution_factor(), CitraSettings.SECTION_RENDERER, 1),"
AFTER = BEFORE.replace(", 1),", ", RP6Defaults.scale(1)),")


def transform(content):
    raw = content.replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError(f"Expected clean Azahar IntSetting.kt at {VERSION}")
    source = raw.decode("utf8")
    if source.count(BEFORE) != 1:
        raise ValueError("Unexpected resolution default")
    return source.replace(BEFORE, AFTER)


def prepare(src, out):
    if src.name != "IntSetting.kt" or src.is_symlink() or not src.is_file() or src.stat().st_size > 512 * 1024:
        raise ValueError("Select the pinned regular IntSetting.kt source file")
    result = transform(src.read_bytes())
    helper = HELPER.read_bytes()
    out.mkdir(exist_ok=False)
    try:
        folder = out / MODEL
        folder.mkdir(parents=True)
        for name, data in ((src.name, result.encode("utf8")), (HELPER.name, helper)):
            with (folder / name).open("xb") as stream:
                stream.write(data)
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Path to IntSetting.kt")
    parser.add_argument("output", type=Path, help="New directory for an overlay")
    args = parser.parse_args()
    print(f"Generated {prepare(args.source, args.output)}. No APK created.")
