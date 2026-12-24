"""The app name of this edition: the short name, the full name and the help line.

Every repo has its own copy of this file: here it is SBK. `sb_parole.py` loads it by path, next to itself, and puts
these values in `APP_IT` and `APP_EN`.

Standard library only, no imports, no side effects on load.
"""

SIGLA = "SBK"
NOME_ESTESO = "Super Brain Kernel"
#: shown when the pointer rests on the head of the sidebar
AIUTO_IT = "Super Brain Kernel, l'app per Mac di SBK"
AIUTO_EN = "Super Brain Kernel, the Mac app of SBK"

#: how the stages that call a model pay in this edition: with one key, `ANTHROPIC_API_KEY` (docs/CONNECTING.md). It is
#: a protocol value between engine and app (`parole_app.edizione.spesa`, `ModoSpesa` in the Swift): never translated
SPESA = "chiave"
#: SBK has no terminal of its own and no programs of its own that take the macOS permissions, so `TERMINALE` and
#: `PROGRAMMI_PERMESSI` are not written: the app says "the terminal" and the permissions line names SBK alone
#: the engine's starting language, "it" or "en", for a process started without `SB_LINGUA` (launchd, the terminal,
#: the tests) and for the fixed `F` lines. SBK speaks English by default, Italian is a choice in Settings
LINGUA = "en"
