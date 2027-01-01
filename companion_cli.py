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
    if cmd == "presets":
        import presets
        parser.add_argument("--goal", choices=("balanced","quality","battery"), default="balanced")
        inputs = parser.add_mutually_exclusive_group()
        inputs.add_argument("--demo",action="store_true",help=t("Fichiers fictifs","Fictional files"))
        inputs.add_argument("--inventory",type=Path,help=t("Inventaire device-*.json","Device inventory JSON"))
        inputs.add_argument("--ini",type=Path,help=t("Copie INI de Dolphin, PPSSPP, Azahar ou Cemu","Exported Dolphin, PPSSPP, Azahar or Cemu INI"))
        parser.add_argument("--export",type=Path,help=t("Créer les deux copies dans ce dossier","Create two copies under this directory"))
        parser.add_argument("--azahar-2127",action="store_true",help=t("Confirmer Azahar Android officiel 2127.1.1","Confirm official Azahar Android 2127.1.1"))
        a = parser.parse_args(argv)
        if a.export and not a.ini:
            parser.error("--export … + --ini …")
        if a.ini:
            module = presets.select(a.ini,a.lang)
            if a.export and module is presets.azahar_profile and not a.azahar_2127:
                parser.error(t("Confirmer Azahar officiel 2127.1.1 avec --azahar-2127. Exclure RF et Citra.",
                               "Confirm official Azahar 2127.1.1 with --azahar-2127. Exclude RF and Citra."))
            text = module.preview(a.ini,a.goal,a.lang)
            print(text)
            if a.export:
                print(module.export(a.ini,a.export,a.goal,a.lang,expected_preview=text))
        else:
            print(presets.demo(a.goal,a.lang) if a.demo else presets.overview(a.inventory,a.goal,a.lang))
    elif cmd == "optimize":
        import coach
        import optimizer
        parser.add_argument("--out", type=Path, required=True, help=t("Dossier de résultats", "Library output directory"))
        inputs = parser.add_mutually_exclusive_group()
        inputs.add_argument("--demo", action="store_true", help=t("Cas fictifs isolés", "Isolated synthetic cases"))
        inputs.add_argument("--diagnostic", type=Path, help=t("Diagnostic USB JSON", "JSON USB observation"))
        parser.add_argument("--system", choices=[s for s in optimizer.SYSTEMS if optimizer.supported_packages(s)])
        parser.add_argument("--goal", choices=optimizer.GOALS, default="balanced")
        a = parser.parse_args(argv)
        if bool(a.diagnostic) != bool(a.system):
            parser.error("--diagnostic … + --system …")
        print(coach.export(r,a.out,lang=a.lang,goal=a.goal,demo=a.demo,diagnostic=a.diagnostic,system=a.system))
    elif cmd == "firmware":
        import firmware
        import coach
        parser.add_argument("--demo",action="store_true",help=t("Inventaires fictifs", "Synthetic inventories"))
        parser.add_argument("--before",type=Path,help=t("Inventaire initial", "Original inventory"))
        inputs = parser.add_mutually_exclusive_group()
        inputs.add_argument("--after",type=Path,help=t("Nouvel inventaire", "New inventory"))
        inputs.add_argument("--ota",type=Path,help=t("ZIP OTA ou métadonnées", "OTA ZIP or metadata"))
        a = parser.parse_args(argv)
        if a.demo and not (a.before or a.after or a.ota):
            print(t("DÉMO · Données fictives","DEMO · Synthetic data"))
            print(coach.firmware_demo(a.lang))
        elif a.before and (a.after or a.ota) and not a.demo:
            fn = firmware.compare_ota if a.ota else firmware.compare_snapshots
            print(fn(a.before,a.after or a.ota,a.lang))
        else:
            parser.error("--demo | --before … (--after … | --ota …)")
    elif cmd == "firmware-test":
        import benchmarks as b
        parser.add_argument("--settings", required=True, help=t("Réglages inchangés","Unchanged settings"))
        parser.add_argument("--scene", required=True, help=t("Même séquence de jeu","Same scene or checkpoint"))
        parser.add_argument("--revision", required=True, help=t("Version du jeu","Loaded game revision"))
        for phase in ("before","after"):
            parser.add_argument("--"+phase, type=Path, nargs="+", required=True, metavar="JSON",
                                help=t("Au moins trois diagnostics liés","At least three linked diagnostics"))
        a = parser.parse_args(argv)
        def trials(paths):
            return [b.trial(b.read(p,a.lang),a.settings,a.scene,a.revision,a.lang) for p in paths]
        print(b.compare_firmware(trials(a.before),trials(a.after),a.lang))
    elif cmd == "ota":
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
            path = device_rp6.save(info, a.out, a.lang)
            print(path)
            print(path.with_suffix(".json"))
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
