"""Run native policy tests and, with a pinned checkout, exercise both generated source hooks."""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import prepare

POLICY = r"""
#include "RP6Defaults.h"
#include <cassert>
#include <climits>
int main()
{
  using RP6::QualityDefault;
  constexpr long pages = 7L * 1024 * 1024 / 4;
  for (const auto* maker : {"Retroid", "RetroidPocket", "RETROIDPOCKET"})
  {
    assert(QualityDefault(maker, "Retroid Pocket 6", pages, 4096) == 2);
    assert(QualityDefault(maker, "RP6", pages / 4, 16384) == 2);
  }
  for (const auto* name : {"", "RP6 Pro", "Retroid Pocket 5", "Retroid Pocket 6 Pro"})
    assert(QualityDefault("Retroid", name, pages, 4096) == 1);
  assert(QualityDefault("Other", "RP6", pages, 4096) == 1);
  for (long size : {4096L, 16384L})
  {
    long one = (1024L * 1024 * 1024) / size;
    for (long count : {-1L, 0L, 6 * one - 1, 8 * one + 1, 11 * one, LONG_MAX})
      assert(QualityDefault("RETROIDPOCKET", "RP6", count, size) == 1);
    for (long count : {6 * one, 8 * one})
      assert(QualityDefault("Retroid", "RP6", count, size) == 2);
  }
  for (long size : {-1L, 0L, 8192L, LONG_MAX})
    assert(QualityDefault("Retroid", "RP6", pages, size) == 1);
}
"""

# Provide just the Android interfaces touched by the header in this host test.
PROPERTIES = r"""
#pragma once
#include <cstring>
#define PROP_VALUE_MAX 92
const char* manufacturer = "RETROIDPOCKET";
const char* model = "Retroid Pocket 6";
int __system_property_get(const char* key, char* value)
{
  const char* text = std::strcmp(key, "ro.product.manufacturer") == 0 ? manufacturer :
                     std::strcmp(key, "ro.product.model") == 0 ? model : "";
  std::strcpy(value, text);
  return std::strlen(text);
}
"""
ANDROID = r"""
#include <cassert>
#include <optional>
#include <string>
#include <unistd.h>
long pages = 7L * 1024 * 1024 / 4;
long page_size = 4096;
long fake_sysconf(int key) {
  return key == _SC_PHYS_PAGES ? pages : key == _SC_PAGESIZE ? page_size : -1;
}
#define sysconf fake_sysconf
#define __ANDROID__ 1
#ifndef __aarch64__
#define __aarch64__ 1
#endif
#include "RP6Defaults.h"
#undef sysconf
"""
READS = r"""
  assert(RP6::InternalResolutionDefault() == 2);
  pages /= 4; page_size = 16384;
  assert(RP6::InternalResolutionDefault() == 2);
  pages *= 2;
  assert(RP6::InternalResolutionDefault() == 1);
  pages /= 2;
  model = "RP6 Pro";
  assert(RP6::InternalResolutionDefault() == 1);
  manufacturer = "";
  assert(RP6::InternalResolutionDefault() == 1);
"""

STUB = r"""
#define JNIEXPORT
#define JNICALL
using jint = int;
using JNIEnv = void;
using jclass = void*;
using jstring = const char*;
constexpr int LAYER_ACTIVE = 3;
namespace Config {
enum class System { GFX };
struct Location {
  System system;
  std::string section, key;
  bool operator==(const Location& b) const {
    return system == b.system && section == b.section && key == b.key;
  }
};
template <typename T> struct Info {
  Location location;
  T value;
  const Location& GetLocation() const { return location; }
  T GetDefaultValue() const { return value; }
};
"""
LOOKUP = r"""
}
Config::Location GetLocation(JNIEnv*, jstring, jstring section, jstring key) {
  return {Config::System::GFX, section, key};
}
std::optional<int> stored;
int Get(int, const Config::Location&, int fallback) { return stored.value_or(fallback); }
"""
EXERCISE = r"""
int main() {
  const auto read = Java_org_dolphinemu_dolphinemu_features_settings_model_NativeConfig_getInt;
  assert(Config::GFX_EFB_SCALE.GetDefaultValue() == EXPECTED);
  assert(read(nullptr,nullptr,3,"GFX","Settings","InternalResolution",1)==EXPECTED);
  assert(read(nullptr,nullptr,1,"GFX","Settings","InternalResolution",1)==1);
  assert(read(nullptr,nullptr,3,"GFX","Settings","InternalResolution",0)==0);
  assert(read(nullptr,nullptr,3,"GFX","Settings","MSAA",1)==1);
  for (const auto v : {0, 1, 2, 4}) {
    stored = v;
    assert(read(nullptr,nullptr,3,"GFX","Settings","InternalResolution",1)==v);
  }
}
"""


def compile_and_run(program, header=prepare.HEADER):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "sys").mkdir()
        (root / "sys/system_properties.h").write_text(PROPERTIES, "utf8")
        source = root / "probe.cpp"
        source.write_text(program, "utf8")
        binary = root / "probe"
        subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                        "-I", str(root), "-I", str(header.parent), str(source), "-o", str(binary)],
                       check=True)
        subprocess.run([str(binary)], check=True)


def check_hooks(checkout):
    with TemporaryDirectory() as work:
        output = Path(work) / "overlay"
        prepare.generate(checkout, output)
        try:
            prepare.generate(checkout, output)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Unexpected overwrite")
        header = (output / prepare.CORE).with_name(prepare.HEADER.name)
        core = (output / prepare.CORE).read_text("utf8")
        jni = (output / prepare.JNI).read_text("utf8")
        assert '#include "RP6Defaults.h"' in core
        assert '#include "Core/Config/GraphicsSettings.h"' in jni
        a = core.index(prepare.GUARD)
        b = core.index("#endif", a) + len("#endif")
        x = jni.index(prepare.BINDING)
        y = jni.index("\n}", x) + 2
        hooks = STUB + core[a:b] + LOOKUP + jni[x:y] + EXERCISE
        compile_and_run(ANDROID + "#define EXPECTED 2\n" + hooks, header)
        native = "#include <cassert>\n#include <optional>\n#include <string>\n#define EXPECTED 1\n"
        compile_and_run(native + hooks, header)
        print("Verified both pinned files and compiled the generated declarations with host stubs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, nargs="?")
    args = parser.parse_args()
    compile_and_run(POLICY)
    compile_and_run(ANDROID + "int main() {" + READS + "}")
    for source in prepare.PINS:
        try:
            prepare.transform(source, b"wrong revision")
        except ValueError:
            continue
        raise AssertionError("Mismatched input accepted")
    if args.checkout:
        check_hooks(args.checkout)
    print("RP6 Dolphin policy tests passed on host. No Android execution.")
