"""Compile the decision logic, optionally with the exact patched upstream function."""
import argparse
from pathlib import Path
import subprocess
import tempfile

import prepare

HARNESS = r"""
#include "RP6Defaults.h"
#include <algorithm>
#include <cassert>
#include <climits>
int main() {
    using RP6::DefaultScale;
    const auto model = "Retroid:Retroid Pocket 6";
    constexpr long pages = 7L * 1024 * 1024 / 4;
    assert(DefaultScale(model,1920,1080,pages,4096,2)==3);
    const auto lineage = "RETROIDPOCKET:Retroid Pocket 6";
    assert(DefaultScale(lineage,1920,1080,pages,4096,2)==3);
    assert(DefaultScale(lineage,1920,1080,pages/4,16384,2)==3);
    assert(DefaultScale(lineage,1920,1080,pages*3/2,4096,2)==2);
    assert(DefaultScale(lineage,1920,1080,pages/2,8192,2)==2);
    assert(DefaultScale("Retroid:RP6",1080,1920,pages/4,16384,2)==3);
    assert(DefaultScale(model,1920,1080,pages,4096,1)==1);
    for (long p : {-1L, 0L, pages/2, pages*3/2, LONG_MAX})
        assert(DefaultScale(model,1920,1080,p,4096,2)==2);
    for (long size : {-1L, 0L, LONG_MAX})
        assert(DefaultScale(model,1920,1080,pages,size,2)==2);
    for (auto name : {"Other:RP6", "Retroid:Retroid Pocket 5", "", "Retroid:Pocket 6 Pro"})
        assert(DefaultScale(name,1920,1080,pages,4096,2)==2);
    assert(DefaultScale(model,3840,2160,pages,4096,2)==2);
    assert(DefaultScale(model,0,0,pages,4096,2)==2);
}
"""
STUB = r"""
#include <unistd.h>
long testPages = 7L * 1024 * 1024 / 4;
long simulatedSysconf(int key) {
    if (key == _SC_PHYS_PAGES) return testPages;
    if (key == _SC_PAGESIZE) return 4096;
    return -1;
}
#define sysconf simulatedSysconf
#include "RP6Defaults.h"
#undef sysconf
#include <algorithm>
#include <cassert>
#define PPSSPP_PLATFORM(x) 1
#define INFO_LOG(...)
enum Key { SYSPROP_NAME, SYSPROP_DISPLAY_XRES, SYSPROP_DISPLAY_YRES, SYSPROP_DEVICE_TYPE, DEVICE_TYPE_VR };
int device = 0, width = 1920, height = 1080;
std::string name = "Retroid:Retroid Pocket 6";
int System_GetPropertyInt(Key k) { return k==SYSPROP_DEVICE_TYPE?device:(k==SYSPROP_DISPLAY_XRES?width:height); }
std::string System_GetProperty(Key) { return name; }
"""
PROBE = r"""
int main() {
    assert(DefaultInternalResolution()==3);
    name="RETROIDPOCKET:Retroid Pocket 6";
    assert(DefaultInternalResolution()==3);
    testPages = 11L * 1024 * 1024 / 4;
    assert(DefaultInternalResolution()==2);
    testPages = -1;
    assert(DefaultInternalResolution()==2);
    device=DEVICE_TYPE_VR;
    assert(DefaultInternalResolution()==4);
    device=0; name="Other:RP6";
    assert(DefaultInternalResolution()==2);
    width=800; height=480;
    assert(DefaultInternalResolution()==1);
}
"""


def check(program, goal):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"test.cpp"
        (path.parent/prepare.HEADER.name).write_bytes(prepare.policy(goal))
        expected = {"balanced":3, "battery":2, "quality":4}[goal]
        path.write_text(program.replace("==3);",f"=={expected});"),"utf8")
        binary = Path(d)/"check"
        subprocess.run(["c++","-std=c++17","-Wall","-Wextra","-Werror","-I",str(prepare.HEADER.parent),
                        str(path),"-o",str(binary)],check=True)
        subprocess.run([str(binary)],check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path,nargs="?")
    args = parser.parse_args()
    for goal in prepare.TARGETS:
        check(HARNESS,goal)
    if args.source:
        content = prepare.transform(args.source.read_bytes())
        start = content.index(prepare.FUNCTION)
        end = content.index("\n}", start)+2
        for goal in prepare.TARGETS:
            check(STUB+content[start:end]+PROBE,goal)
    print("C++ checks passed on host. No Android execution.")
