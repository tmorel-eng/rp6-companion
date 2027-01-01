"""Presentation only. Keep file names, identifiers and private notes verbatim."""
from __future__ import annotations

import locale
import titres_en
import translate_advice
import translate_data
import translate_conversion
from ui_en import LABELS

def system_language():
    try:
        # Windows UI locale can differ from its active code page.
        import sys
        if sys.platform=="win32":
            import ctypes
            code=locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(),"en")
        else:
            code=locale.getlocale()[0] or "en"
    except (ValueError,AttributeError,OSError): code="en"
    return "fr" if code.lower().startswith("fr") else "en"

def text(s,lang):
    if lang!="en" or not isinstance(s,str) or not s: return s
    if s in LABELS: return LABELS[s]
    if s in titres_en.TEXT: return titres_en.TEXT[s]
    msg=translate_advice.translate(s)
    if msg!=s: return msg
    msg=translate_data.translate(s)
    return msg if msg!=s else translate_conversion.translate(s)

def localized(games,lang):
    if lang=="fr": return games
    if lang!="en": raise ValueError("Invalid language")
    def t(s): return text(s,lang)
    localized=[]
    for g in games:
        row=dict(g)
        for key in ("identity","strategy","status","console","emu"):
            if key in g: row[key]=t(g[key])
        row["notes"]=[t(n) for n in g.get("notes",[])]
        row["recommendations"]=[{k:t(v) if k!="source" else v for k,v in a.items()}
                                for a in g.get("recommendations",[])]
        localized.append(row)
    return localized
