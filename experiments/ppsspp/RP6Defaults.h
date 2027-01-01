// Experimental Android defaults for a separate, opt-in PPSSPP build.
#pragma once

#include <cstdint>
#include <string>
#include <unistd.h>

namespace RP6 {
inline constexpr int target = 3;
inline int DefaultScale(const std::string &name, int x, int y, long pages, long pageSize, int fallback) {
    // All values are hints. Avoid matching the Pocket 5, Mini, 12 GB SKU,
    // unknown manufacturers or an uninitialized screen.
    if (name != "Retroid:Retroid Pocket 6" && name != "Retroid:Pocket 6" &&
        name != "Retroid:RP6" && name != "RetroidPocket:Retroid Pocket 6" &&
        name != "RETROIDPOCKET:Retroid Pocket 6")
        return fallback;
    if (!((x == 1920 && y == 1080) || (x == 1080 && y == 1920)))
        return fallback;
    if (pages <= 0 || (pageSize != 4096 && pageSize != 16384) || fallback != 2)
        return fallback;
    constexpr std::int64_t gib = 1024LL * 1024 * 1024;
    // Compare before multiplication. Linux reports usable physical pages,
    // not the advertised capacity or current free memory.
    if (pages > 8 * gib / pageSize || pages < 6 * gib / pageSize)
        return fallback;
    return target;
}

inline int AndroidScale(const std::string &name, int x, int y, int fallback) {
    return DefaultScale(name, x, y, sysconf(_SC_PHYS_PAGES), sysconf(_SC_PAGESIZE), fallback);
}
}  // namespace RP6
