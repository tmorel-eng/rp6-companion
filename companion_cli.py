"""Bilingual command entry points shared with the desktop companion."""
from pathlib import Path

from cli_language import CLI


def main(r, cmd, argv):
    c = CLI(argv, "en")
    t = c.choose
    parser = c.parser(prog="retroid_audit.py " + cmd)
    if cmd == "sync-sd":
        import sync_sd
        return sync_sd.cli(argv)
    if cmd == "ota":
        import ota_info
        parser.add_argument("file", type=Path, help=t("ZIP OTA ou fichier metadata Android", "Android OTA ZIP or metadata file"))
        a = parser.parse_args(argv)
        print(ota_info.describe(ota_info.inspect(a.file, a.lang), a.lang))
    elif cmd == "device":
        import device_rp6
        import diagnostic_usb
        parser.add_argument("--adb", default="")
        parser.add_argument("--out", type=Path, help=t("Enregistrer aussi le bilan", "Also save a report"))
        a = parser.parse_args(argv)
        dev = diagnostic_usb.Device(r.find_tool("adb", a.adb))
        info = device_rp6.inspect(dev)
        print(device_rp6.report(info, a.lang))
        if a.out:
            print(device_rp6.save(info, a.out, a.lang))
    elif cmd == "compare":
        import benchmarks as b
        parser.add_argument("--scene", help=t("Même séquence de jeu", "Same scene or checkpoint"))
        parser.add_argument("--revision", help=t("Version du jeu", "Loaded game version"))
        parser.add_argument("--run", nargs=2, action="append", metavar=(t("RÉGLAGE","SETTING"), "JSON"),
                            help=t("Répéter pour chaque diagnostic USB lié", "Repeat per linked USB diagnostic"))
        parser.add_argument("--demo", action="store_true", help=t("Essais fictifs", "Synthetic runs"))
        a = parser.parse_args(argv)
        if a.demo and not (a.run or a.scene or a.revision):
            trials = b.example()
        elif not a.demo and a.run and a.revision and a.scene:
            trials = [b.trial(b.read(Path(path), a.lang), option, a.scene, a.revision, a.lang)
                      for option, path in a.run]
        else:
            parser.error("--demo | --scene … --revision … --run … … --run … …")
        print(b.format_result(b.compare(trials, a.lang), a.lang))
    elif cmd == "gallery":
        import atelier
        import collection_rp6
        import gallery
        parser.add_argument("--out", type=Path, required=True, help=t("Dossier de résultats", "Library output directory"))
        parser.add_argument("--kids", action="store_true", help=t("Sélection enfant", "Kids shelf"))
        parser.add_argument("--demo", action="store_true", help=t("Exemple fictif", "Synthetic library"))
        a = parser.parse_args(argv)
        out = a.out.expanduser().resolve()
        raw = atelier.example() if a.demo else collection_rp6.load(r, out)
        if a.kids:
            # Do not publish a parent report alongside a child-only export.
            import conseils
            games, _ = conseils.advise(r, raw, out, say=lambda _:None, lang=a.lang)
            report = None
        else:
            _, games, report = atelier.build(r, raw, out, say=c.say, demo=a.demo, lang=a.lang)
        print(gallery.export(out, games, demo=a.demo, kids=a.kids, lang=a.lang, report=report))
