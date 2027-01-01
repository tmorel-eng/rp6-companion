package org.citra.citra_emu.features.settings.model;

import android.app.ActivityManager;
import android.os.Build;

import org.citra.citra_emu.CitraApplication;

/** Only called when constructing the resolution setting's fallback. */
public final class RP6Defaults {
    private static final long GIB = 1L << 30;

    private RP6Defaults() {}

    public static int scale(int fallback) {
        if (fallback != 1 || !"Retroid Pocket 6".equals(Build.MODEL)
                || !("RETROIDPOCKET".equalsIgnoreCase(Build.MANUFACTURER)
                || "Retroid".equalsIgnoreCase(Build.MANUFACTURER))) {
            return fallback;
        }
        try {
            ActivityManager manager = CitraApplication.Companion.getAppContext()
                    .getSystemService(ActivityManager.class);
            if (manager == null) {
                return fallback;
            }
            ActivityManager.MemoryInfo info = new ActivityManager.MemoryInfo();
            manager.getMemoryInfo(info);
            // Stock Android 13 reports kernel-visible RAM, not the retail capacity.
            if (info.lowMemory || info.totalMem <= 6 * GIB || info.totalMem > 8 * GIB) {
                return fallback;
            }
            if (Build.VERSION.SDK_INT >= 34
                    && info.advertisedMem != 8 * GIB && info.advertisedMem != 8_000_000_000L) {
                return fallback;
            }
            return 2;
        } catch (RuntimeException unavailable) {
            // App initialization may be incomplete on first enum access.
            return fallback;
        }
    }
}
