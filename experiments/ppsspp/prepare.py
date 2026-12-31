"""Generate two source files for a private PPSSPP v2.0.2 build. No network or in-place edits."""
from hashlib import sha256
from pathlib import Path
import argparse

VERSION = "facf1f401c5fe1cf56c66463352c80ec1f2f7419"
DIGEST = "6f17baf9673cea565d797c6e624b86c52e673560c6e7f9e2af70bb8eb0dd6bbe"
HEADER = Path(__file__).with_name("RP6Defaults.h")
FUNCTION = "static int DefaultInternalResolution() {"
INCLUDE = '#include "ppsspp_config.h"'
GUARD = '#if PPSSPP_PLATFORM(ANDROID)\n#include "RP6Defaults.h"\n#endif'
HOOK = """\tscale = RP6::AndroidScale(System_GetProperty(SYSPROP_NAME),
\t\tSystem_GetPropertyInt(SYSPROP_DISPLAY_XRES), System_GetPropertyInt(SYSPROP_DISPLAY_YRES), scale);
"""


def transform(content):
    raw = content.replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError(f"Expected clean PPSSPP Core/Config.cpp from {VERSION}")
    source = raw.decode("utf8")
    start = source.index(FUNCTION)
    end = source.index("#elif PPSSPP_PLATFORM(IOS)",start)
    pos = source.index("\tINFO_LOG(",start,end)
    if source.count(INCLUDE) != 1 or source.index(INCLUDE) >= start:
        raise ValueError("Unexpected include layout")
    patched = source[:pos] + HOOK + source[pos:]
    return patched.replace(INCLUDE, INCLUDE + "\n" + GUARD)


def prepare(src, out):
    if src.is_symlink() or not src.is_file() or src.stat().st_size > 512*1024:
        raise ValueError("Choose the regular Core/Config.cpp from the pinned source tree")
    result = transform(src.read_bytes())
    header = HEADER.read_bytes()
    out.mkdir(exist_ok=False)
    core = out / "Core"
    core.mkdir()
    with (core / "Config.cpp").open("xb") as f:
        f.write(result.encode("utf8"))
    with (core / HEADER.name).open("xb") as f:
        f.write(header)
    print(f"Generated {core}. No APK created. Your checkout is unchanged.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path,help="PPSSPP/Core/Config.cpp")
    parser.add_argument("output",type=Path,help="New directory for an overlay")
    args = parser.parse_args()
    prepare(args.source,args.output)
