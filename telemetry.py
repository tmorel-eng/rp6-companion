"""Read-only, optional Android thermal and battery snapshots for Device.observe.

All metrics apply to the device as a whole. Store only numeric readings and
flags, never the source dumps or sensor names. See SOURCES-USB.md.
"""
from __future__ import annotations

import re


POLL_SECONDS = 10
_SENSOR = re.compile(
    r"Temperature\{mValue=[^,{}]{1,24},\s*mType=([01]),\s*"
    r"mName=[^,{}]{1,128},\s*mStatus=([0-6])\}"
)


def _fields(raw):
    """Only unambiguous single-line values can supply a reading."""
    fields = {}
    for line in raw.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            key = key.strip()
            fields[key] = value.strip() if key not in fields else ""
    return fields


def thermal(raw):
    """Keep global severity separate from the current typed HAL sensors."""
    result = dict(thermique=None, thermique_cpu=None, thermique_gpu=None)
    fields = _fields(raw)
    if fields.get("IsStatusOverride") != "false" or fields.get("HAL Ready") != "true":
        return result
    status = fields.get("Thermal Status", "")
    if re.fullmatch("[0-6]", status):
        result["thermique"] = int(status)
    # The dump also contains cached readings and thresholds. Only read the
    # current HAL section. Type IDs are specified by TemperatureType.aidl.
    lines = [line.strip() for line in raw.splitlines()]
    start = "Current temperatures from HAL:"
    end = "Current cooling devices from HAL:"
    if lines.count(start) == lines.count(end) == 1:
        for line in lines[lines.index(start) + 1:lines.index(end)]:
            hit = _SENSOR.fullmatch(line)
            if hit:
                key = "thermique_cpu" if hit[1] == "0" else "thermique_gpu"
                result[key] = max(result[key] or 0, int(hit[2]))
    return result


def battery(raw):
    """BatteryService reports tenths of a degree and a scaled level."""
    result = dict(batterie_c=None, batterie_pct=None, alimentation_externe=None,
                  batterie_en_charge=None)
    fields = _fields(raw)
    if ("Current Battery Service state" not in fields or "UPDATES STOPPED" in raw
            or fields.get("present") != "true"):
        return result
    temperature = fields.get("temperature", "")
    if re.fullmatch(r"-?[0-9]{1,4}", temperature) and -500 <= int(temperature) <= 1000:
        result["batterie_c"] = int(temperature) / 10
    level, scale = fields.get("level", ""), fields.get("scale", "")
    if (re.fullmatch("[0-9]{1,6}", level) and re.fullmatch("[1-9][0-9]{0,5}", scale)
            and int(level) <= int(scale)):
        result["batterie_pct"] = round(100 * int(level) / int(scale), 1)
    status = fields.get("status")
    if status in {"2", "3", "4", "5"}:
        result["batterie_en_charge"] = status == "2"
    power = [fields.get(name + " powered") for name in ("AC", "USB", "Wireless", "Dock")]
    if "true" in power:
        result["alimentation_externe"] = True
    elif all(value == "false" for value in power) and status != "2":
        result["alimentation_externe"] = False
    return result


def poll(dev, stop):
    """Each service is optional. Do not retry a failed call in this sample."""
    def read(service):
        if stop():
            return ""
        raw = dev.call("shell", "dumpsys", service, optional=True, timeout=2)
        if re.search(r"permission deni(?:al|ed)|securityexception|dump timeout", raw, re.I):
            return ""
        return raw

    return {**thermal(read("thermalservice")), **battery(read("battery"))}


def metrics(focused):
    """Summarize only attempted polls. Missing endpoints stay unavailable."""
    readings = [row["telemetrie"] for row in focused if "telemetrie" in row]
    result = {}
    for field in ("thermique", "thermique_cpu", "thermique_gpu"):
        values = [r[field] for r in readings if r[field] is not None]
        result[field + "_max"] = max(values, default=None)
        result[field + "_echantillons"] = len(values)
    temperatures = [r["batterie_c"] for r in readings if r["batterie_c"] is not None]
    result.update(batterie_max_c=max(temperatures, default=None),
                  batterie_echantillons=len(temperatures))
    for unit in ("c", "pct"):
        field = "batterie_" + unit
        result["batterie_debut_" + unit] = readings[0][field] if readings else None
        result["batterie_fin_" + unit] = readings[-1][field] if len(readings) > 1 else None
    for field in ("alimentation_externe", "batterie_en_charge"):
        values = [r[field] for r in readings]
        result[field] = True if any(values) else (False if values and None not in values else None)
    return result


def summary(result, lang="en"):
    """Human-readable device context for the manual and guided observers."""
    fr = lang == "fr"
    missing = "indisponible" if fr else "unavailable"
    levels = (("aucune", "légère", "modérée", "sévère", "critique", "urgence", "arrêt")
              if fr else ("none", "light", "moderate", "severe", "critical", "emergency", "shutdown"))

    def severity(key):
        value = result.get(key)
        return levels[value] if type(value) is int and 0 <= value < len(levels) else missing

    def flag(key):
        value = result.get(key)
        if type(value) is not bool:
            return missing
        return ("non", "oui")[value] if fr else ("no", "yes")[value]

    title = "Limitation thermique maximale" if fr else "Peak thermal throttling"
    thermal = (f'{title} · Android {severity("thermique_max")} · CPU {severity("thermique_cpu_max")}'
               f' · GPU {severity("thermique_gpu_max")}')
    temp = result.get("batterie_max_c")
    peak = missing if temp is None else f"{temp} °C"
    power = flag("alimentation_externe")
    charging = flag("batterie_en_charge")
    if fr:
        return (f"{thermal}\nBatterie max. · {peak} · Alimentation externe observée · {power}"
                f" · Charge observée · {charging}")
    return (f"{thermal}\nBattery peak · {peak} · External power observed · {power}"
            f" · Charging observed · {charging}")
