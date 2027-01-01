// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <string_view>

#if defined(__ANDROID__) && defined(__aarch64__)
#include <sys/system_properties.h>
#include <unistd.h>
#endif

namespace RP6
{
// Policy for the fallback only. Never pass a saved setting to this function.
constexpr int QualityDefault(std::string_view manufacturer, std::string_view model,
                             long pages, long page_size)
{
  if (manufacturer != "Retroid" && manufacturer != "RetroidPocket" &&
      manufacturer != "RETROIDPOCKET")
    return 1;
  if (model != "Retroid Pocket 6" && model != "RP6")
    return 1;
  if (pages <= 0 || (page_size != 4096 && page_size != 16384))
    return 1;

  // Usable memory can be smaller than the installed capacity. Compare page
  // counts directly so even an impossible page count cannot overflow.
  constexpr long long gib = 1024LL * 1024 * 1024;
  return pages >= 6 * gib / page_size && pages <= 8 * gib / page_size ? 2 : 1;
}

#if defined(__ANDROID__) && defined(__aarch64__)
inline int InternalResolutionDefault()
{
  char manufacturer[PROP_VALUE_MAX]{};
  char model[PROP_VALUE_MAX]{};
  // This pinned Android project supports API 24. Read only short product properties.
  if (__system_property_get("ro.product.manufacturer", manufacturer) <= 0 ||
      __system_property_get("ro.product.model", model) <= 0)
    return 1;
  return QualityDefault(manufacturer, model, sysconf(_SC_PHYS_PAGES), sysconf(_SC_PAGESIZE));
}
#endif
}  // namespace RP6
