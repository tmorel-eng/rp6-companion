"""Compile the real Java helper with minimal host doubles and optionally verify the pinned Kotlin input."""
import argparse
from pathlib import Path
import subprocess
import tempfile

import prepare

STUBS = {
    "Build.java": """
package android.os;
public final class Build {
    public static String MODEL = "Retroid Pocket 6", MANUFACTURER = "RETROIDPOCKET";
    public static class VERSION { public static int SDK_INT = 33; }
}
""",
    "ActivityManager.java": """
package android.app;
public class ActivityManager {
    public static long kernel = 7L << 30, advertised;
    public static boolean pressure;
    public static class MemoryInfo {
        public long totalMem, advertisedMem;
        public boolean lowMemory;
    }
    public void getMemoryInfo(MemoryInfo info) {
        info.totalMem = kernel;
        info.advertisedMem = advertised;
        info.lowMemory = pressure;
    }
}
""",
    "CitraApplication.java": """
package org.citra.citra_emu;
public class CitraApplication {
    public static CitraApplication Companion = new CitraApplication();
    public static boolean missing;
    public CitraApplication getAppContext() { return this; }
    public <T> T getSystemService(Class<T> type) {
        return missing ? null : type.cast(new android.app.ActivityManager());
    }
}
""",
    "Check.java": """
import android.app.ActivityManager;
import android.os.Build;
import org.citra.citra_emu.CitraApplication;
import org.citra.citra_emu.features.settings.model.RP6Defaults;
public class Check {
    public static void main(String[] args) {
        assert RP6Defaults.scale(1) == 2;
        assert RP6Defaults.scale(0) == 0;
        assert RP6Defaults.scale(3) == 3;
        Build.MODEL = "Retroid Pocket 6 Pro";
        assert RP6Defaults.scale(1) == 1;
        Build.MODEL = "Retroid Pocket 6";
        Build.MANUFACTURER = "Other";
        assert RP6Defaults.scale(1) == 1;
        Build.MANUFACTURER = "Retroid";
        for (long gib : new long[]{0, 6, 9, 11, 12}) {
            ActivityManager.kernel = gib << 30;
            assert RP6Defaults.scale(1) == 1;
        }
        ActivityManager.kernel = 8L << 30;
        assert RP6Defaults.scale(1) == 2;
        Build.VERSION.SDK_INT = 34;
        for (long amount : new long[]{0, 12L << 30, 6L << 30}) {
            ActivityManager.advertised = amount;
            assert RP6Defaults.scale(1) == 1;
        }
        for (long amount : new long[]{8L << 30, 8_000_000_000L}) {
            ActivityManager.advertised = amount;
            assert RP6Defaults.scale(1) == 2;
        }
        ActivityManager.pressure = true;
        assert RP6Defaults.scale(1) == 1;
        ActivityManager.pressure = false;
        CitraApplication.missing = true;
        assert RP6Defaults.scale(1) == 1;
        CitraApplication.Companion = null;
        assert RP6Defaults.scale(1) == 1;
    }
}
""",
}


def check(root, source):
    try:
        prepare.transform(prepare.BEFORE.encode())
    except ValueError:
        pass
    else:
        raise AssertionError("Unexpected source accepted")
    if source:
        original = source.read_bytes()
        overlay = prepare.prepare(source, root / "overlay")
        changed = (overlay / source.name).read_text(encoding="utf8")
        if (changed.count(prepare.AFTER) != 1
                or changed.replace(prepare.AFTER, prepare.BEFORE) != original.decode().replace("\r\n", "\n")
                or (overlay / prepare.HELPER.name).read_bytes() != prepare.HELPER.read_bytes()
                or source.read_bytes() != original):
            raise AssertionError("Unexpected overlay contents")
        print("Pinned source and single Kotlin substitution verified.")
    else:
        print("No IntSetting.kt supplied. Pinned Kotlin substitution skipped.")
    files = [str(prepare.HELPER)]
    for name, text in STUBS.items():
        path = root / name
        path.write_text(text, encoding="utf8")
        files.append(str(path))
    subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-source", "17", "-target", "17", "-Xlint:-options",
                    "-d", str(root), *files], check=True)
    subprocess.run(["java", "-ea", "-cp", str(root), "Check"], check=True)
    print("Azahar Java helper passed synthetic host checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", help="Path to the pinned IntSetting.kt")
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), parser.parse_args().source)
