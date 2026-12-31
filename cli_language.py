"""Language selection for the local CLI. Shared by local and USB commands."""
from __future__ import annotations

import argparse
import sys

import i18n


def command_args(argv):
    """Also accept --lang before a local subcommand."""
    args = list(argv)
    offset = 2 if args[:1] == ["--lang"] else 1 if args and args[0].startswith("--lang=") else 0
    if offset and len(args)>offset and args[offset] in ("audit","convert","advice","conseils","usb","check","gallery","sync-sd","device","compare","ota","optimize","firmware","firmware-test","presets"):
        args.insert(0,args.pop(offset))
    return args


def language(argv, default="fr"):
    """Read the preference before argparse generates help, including --lang=xx."""
    lang=default
    for i, token in enumerate(argv):
        if token=="--": break
        if token=="--lang" and i+1<len(argv): lang=argv[i+1]
        elif token.startswith("--lang="): lang=token.partition("=")[2]
    return lang if lang in ("fr","en") else default


class CLI:
    def __init__(self,argv,default="fr"):
        self.lang=language(argv,default)

    def choose(self,fr,en):
        return en if self.lang=="en" else fr

    def text(self,msg):
        if self.lang=="en" and msg=="Commencer par un audit PC ou une lecture USB.":
            return "Start with a PC audit or USB scan."
        return i18n.text(msg,self.lang)

    def say(self,msg):
        print(self.text(msg))

    def aliases(self,fr,en):
        return (en,fr) if self.lang=="en" else (fr,en)

    def parser(self,**kwargs):
        return _Parser(self,**kwargs)


class _Parser(argparse.ArgumentParser):
    def __init__(self,cli,**kwargs):
        self.cli=cli
        super().__init__(allow_abbrev=False,add_help=False,**kwargs)
        self._positionals.title=cli.choose("Commandes","Commands")
        self._optionals.title=cli.choose("Options","Options")
        self.add_argument("-h","--help",action="help",help=cli.choose("Afficher cette aide","Show this help"))
        self.add_argument("--lang",choices=("fr","en"),default=cli.lang,
                          help=cli.choose("Langue des messages et fiches","Language for console output and game reports"))

    def _localized(self,message):
        if self.cli.lang!="fr": return message
        phrases={
            "usage: ": "Utilisation — ",
            "the following arguments are required: ": "Arguments obligatoires — ",
            "one of the arguments ": "Un des arguments suivants est requis — ",
            "unrecognized arguments: ": "Arguments non reconnus — ",
            "expected one argument": "une valeur est requise",
            "expected at least one argument": "au moins une valeur est requise",
            "invalid choice: ": "choix invalide — ",
            "invalid int value: ": "nombre entier attendu — ",
            "not allowed with argument ": "incompatible avec ",
            "choose from ": "choisir parmi ",
        }
        if message.startswith("one of the arguments ") and message.endswith(" is required"):
            message=message[:-len(" is required")]
        for source,target in phrases.items():
            message=message.replace(source,target)
        return message

    def format_help(self):
        return self._localized(super().format_help())

    def format_usage(self):
        return self._localized(super().format_usage())

    def error(self,message):
        self.print_usage(sys.stderr)
        label=self.cli.choose("Erreur","Error")
        self.exit(2,f"{self.prog} — {label} — {self._localized(message)}\n")
