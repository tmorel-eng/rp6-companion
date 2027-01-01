"""Generate a private, source-only Android quality experiment for a pinned Dolphin checkout."""
import argparse
from hashlib import sha256
from pathlib import Path

REVISION = "c0e9ed325a686c258f027355a357ca069d0a6229"
CORE = "Source/Core/Core/Config/GraphicsSettings.cpp"
JNI = "Source/Android/jni/Config/NativeConfig.cpp"
HEADER = Path(__file__).with_name("RP6Defaults.h")
PINS = {
    CORE: "39f7159c7d59ac5ee17fce0a1e5ea766b71e496fb4dde7e528e99f503004b51c",
    JNI: "1fd2a9fb81c5ff9d2239cef2592543159db692f671c09eb322399e1cbfdbdc78",
}
GUARD = "#if defined(__ANDROID__) && defined(__aarch64__)"
SETTING = "const Info<int> GFX_EFB_SCALE"
BINDING = "JNIEXPORT jint JNICALL Java_org_dolphinemu_dolphinemu_features_settings_model_NativeConfig_getInt("


def transform(path, data):
    raw = data.replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != PINS[path]:
        raise ValueError(f"Expected clean {path} from Dolphin {REVISION}")
    content = raw.decode("utf8")
    core_include = '#include "Core/Config/GraphicsSettings.h"'
    if path == CORE:
        # Keep the upstream definition unchanged for every other architecture.
        start = content.index(SETTING)
        end = content.index("\n", start)
        original = content[start:end]
        if not original.endswith(", 1};"):
            raise ValueError("Unexpected resolution default")
        proposed = original[:-3] + "RP6::InternalResolutionDefault()};"
        content = content[:start] + f"{GUARD}\n{proposed}\n#else\n{original}\n#endif" + content[end:]
        return content.replace(core_include, core_include + '\n#include "RP6Defaults.h"', 1)

    # The Android UI supplies its own fallback for active-layer reads. Keep
    # Dolphin's layered Get function in charge of all stored values.
    start = content.index("\n{", content.index(BINDING)) + 2
    end = content.index("\n}", start)
    content = content[:start] + """
  const auto location = GetLocation(env, file, section, key);
  if (layer == LAYER_ACTIVE && default_value == 1 &&
      location == Config::GFX_EFB_SCALE.GetLocation())
    default_value = Config::GFX_EFB_SCALE.GetDefaultValue();
  return Get(layer, location, default_value);""" + content[end:]
    anchor = '#include "Common/Config/Config.h"'
    return content.replace(anchor, anchor + "\n" + core_include, 1)


def generate(root, output):
    """Check all touched files before creating the new overlay. Never overwrite."""
    root = root.resolve(strict=True)
    if output.resolve().is_relative_to(root):
        raise ValueError("Choose a destination outside the source tree")
    generated = {}
    for path in PINS:
        item = root / path
        if (item.is_symlink() or not item.is_file() or not item.resolve().is_relative_to(root)
                or item.stat().st_size > 512 * 1024):
            raise ValueError(f"Expected regular source file at {path}")
        generated[path] = transform(path, item.read_bytes()).encode("utf8")
    generated[str(Path(CORE).with_name(HEADER.name))] = HEADER.read_bytes()
    output.mkdir(exist_ok=False)
    for path, data in generated.items():
        dest = output / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Dolphin source root at the pinned revision")
    parser.add_argument("output", type=Path, help="New directory outside the checkout")
    args = parser.parse_args()
    generate(args.checkout, args.output)
    print(f"Generated {args.output}. No Android application was built.")
