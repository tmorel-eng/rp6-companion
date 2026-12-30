"""Contrôle du parcours des boutons Tk, sans fenêtre ni périphérique."""
from contextlib import ExitStack
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import retroid_audit as r
try:
    import interface as ui
except ImportError as exc:
    if exc.name not in {"tkinter","_tkinter"}: raise
    ui=None


class Variable:
    def __init__(self,value=""):
        self.value=value
    def get(self):
        return self.value
    def set(self,v):
        self.value=v
    def trace_add(self,*args):
        pass


@unittest.skipIf(ui is None,"Tkinter facultatif absent")
class Interface(unittest.TestCase):
    def test_audit_clic_demo_et_recalcul(self):
        with ExitStack() as stack:
            temp=Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
            source=temp/"roms"
            out=temp/"fiches"
            (source/"PSP").mkdir(parents=True)
            (source/"PSP"/"Jeu.cso").write_bytes(b"test")
            controls={}
            fields=[]
            def button(parent,**options):
                controls[options["text"]]=options["command"]
                return MagicMock()
            def entry(parent,**options):
                fields.append(options["textvariable"])
                return MagicMock()
            def mock(obj,name,value):
                stack.enter_context(patch.object(obj,name,value))
            root=MagicMock()
            root.winfo_screenwidth.return_value=1280
            root.winfo_screenheight.return_value=720
            mock(ui.tk,"Tk",lambda:root)
            for name in ("StringVar","BooleanVar"): mock(ui.tk,name,Variable)
            for name in ("Frame","Label"): mock(ui.tk,name,MagicMock())
            mock(ui,"ScrolledText",MagicMock())
            for name in ("Style","Frame","Label","Checkbutton","Progressbar",
                         "Combobox","Treeview","Scrollbar","Notebook"):
                mock(ui.ttk,name,MagicMock())
            mock(ui.ttk,"Button",button)
            mock(ui.ttk,"Entry",entry)
            error=MagicMock()
            mock(ui.messagebox,"showerror",error)
            def sync(target,**kwargs):
                return MagicMock(start=target)
            mock(ui.threading,"Thread",sync)
            ui.show(r)
            fields[0].set(str(out))
            fields[1+len(r.TOOLS)+3].set(str(source))
            for label in ("Démonstration","Auditer","Recalculer"):
                controls[label]()
                pump=root.after.call_args.args[-1]
                pump()
                error.assert_not_called()
            self.assertEqual(len(list(out.glob("audit-*.json"))),1)
            self.assertEqual(len(list(out.glob("exemple-*.html"))),1)
            self.assertEqual(len(list(out.glob("conseils-*.html"))),2)
            self.assertFalse((out/"convertis").exists())
