"""Exercise the language picker and its callbacks without an actual Tk display."""
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import retroid_audit as r
from test_interface import Variable, ui


@unittest.skipIf(ui is None, "Tkinter is optional")
class LanguagePickerTests(unittest.TestCase):
    def test_change_language_rebuilds_demo_and_preserves_objective(self):
        with ExitStack() as stack:
            out = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            root = MagicMock()
            root.winfo_screenwidth.return_value = 1280
            root.winfo_screenheight.return_value = 720
            fields, combos, trees, buttons = [], {}, {}, {}

            def mock(obj, name, value):
                return stack.enter_context(patch.object(obj, name, value))

            def entry(parent, **kwargs):
                fields.append(kwargs["textvariable"])
                return MagicMock()

            def combo(parent, **kwargs):
                box = MagicMock()
                combos[kwargs["textvariable"].get()] = box, kwargs["textvariable"]
                return box

            def button(parent, **kwargs):
                widget = MagicMock()
                buttons[kwargs["text"]] = widget, kwargs["command"]
                return widget

            def tree(parent, **kwargs):
                widget = MagicMock()
                trees[tuple(kwargs["columns"])] = widget
                return widget

            mock(ui.i18n, "system_language", lambda: "en")
            mock(ui.tk, "Tk", lambda: root)
            for name in ("StringVar", "BooleanVar"):
                mock(ui.tk, name, Variable)
            for name in ("Frame", "Label"):
                mock(ui.tk, name, MagicMock())
            mock(ui, "ScrolledText", MagicMock())
            for name in ("Style", "Frame", "Label", "Checkbutton", "Progressbar", "Scrollbar"):
                mock(ui.ttk, name, MagicMock())
            book = mock(ui.ttk, "Notebook", MagicMock()).return_value
            mock(ui.ttk, "Button", button)
            mock(ui.ttk, "Entry", entry)
            mock(ui.ttk, "Combobox", combo)
            mock(ui.ttk, "Treeview", tree)
            error = mock(ui.messagebox, "showerror", MagicMock())
            mock(ui.threading, "Thread", lambda target, **kw: MagicMock(start=target))
            ui.show(r)

            fields[0].set(str(out))
            widget, demo = buttons["Démonstration"]
            widget.configure.assert_called_with(text="Demo")
            language, choice = combos["English"]
            objectives, objective = combos["Balanced"]
            objective.set("Battery life")
            cards, = (widget for columns, widget in trees.items() if "Première piste" in columns)
            event, change = language.bind.call_args.args
            self.assertEqual(event, "<<ComboboxSelected>>")
            pump = root.after.call_args.args[-1]

            def select(language):
                choice.set(language)
                change(None)
                error.assert_not_called()

            demo()
            # The worker has finished but its result is still queued.
            select("Français")
            self.assertEqual(choice.get(), "English")
            pump()
            error.assert_not_called()
            self.assertEqual(cards.insert.call_args.kwargs["values"][4], "Untested")
            self.assertIn("Settings", [call.kwargs["text"] for call in book.add.call_args_list])

            for name, translated, tab, status, goal in (
                ("Français", "Démonstration", "Conseils", "À tester", "Autonomie"),
                ("English", "Demo", "Settings", "Untested", "Battery life"),
            ):
                old = set(out.glob("exemple-*.json"))
                select(name)
                pump()
                error.assert_not_called()
                widget.configure.assert_called_with(text=translated)
                self.assertIn(tab, [call.kwargs["text"] for call in book.tab.call_args_list])
                self.assertEqual(objective.get(), goal)
                self.assertIn(goal, objectives.configure.call_args.kwargs["values"])
                self.assertEqual(cards.insert.call_args.kwargs["values"][4], status)
                report, = set(out.glob("exemple-*.json")) - old
                games = json.loads(report.read_bytes())["games"]
                self.assertEqual({game["strategy"] for game in games}, {goal})
                self.assertFalse((out / "suivi").exists())


if __name__ == "__main__":
    unittest.main()
