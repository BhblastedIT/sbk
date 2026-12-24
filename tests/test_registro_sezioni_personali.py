""

















from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "tools" / "secondbrain" / "app"
SWIFT = APP / "Sources" / "SecondBrain"
REGISTRO = SWIFT / "RegistroSezioni.swift"
MAIN = SWIFT / "main.swift"
STORE = SWIFT / "Store.swift"
PACCHETTO = APP / "Package.swift"
INSTALLA = ROOT / "tools" / "secondbrain" / "installa.py"


COLLEGAMENTO = "Personal"

OPZIONE = "--prova-personal-example"

ACCESA = "SB_PROVA_COMPILA_APP"

_sb = str(ROOT / "tools" / "secondbrain")
if _sb not in sys.path:
    sys.path.insert(0, _sb)

import sb_personal  # noqa: E402



ESEMPIO = """import SwiftUI

extension Sezione {
    static let personalExample = Sezione(nuova: "personal_example")
}

@objc(PersonalExampleExtension)
final class PersonalExampleExtension: NSObject, EstensionePersonal {
    @MainActor static func registra() {
        RegistroSezioni.aggiungi(SchedaSezione(
            sezione: .personalExample,
            nome: { "Example" },
            aiuto: { "A section from the personal folder." },
            simbolo: "star",
            pagina: { _ in AnyView(Text("Example")) },
            barra: PostoInBarra(parte: 0)
        ))
        RegistroSezioni.prove.append((opzione: "--prova-personal-example", fai: {
            let checks: [(String, Bool)] = [
                ("known to the registry", RegistroSezioni.conosce("personal_example")),
                ("comes from an extension", RegistroSezioni.estensioni.contains(.personalExample)),
                ("in the sidebar", RegistroSezioni.parti([[]]).first?.contains(.personalExample) == true),
                ("raw value resolves", Sezione(rawValue: "personal_example") != nil),
            ]
            for (name, ok) in checks { print("\\(ok ? "OK" : "FAIL") \\(name)") }
            return checks.allSatisfy { $0.1 }
        }))
    }
}
"""


def _codice(testo: str) -> str:
    ""
    return "\n".join(r for r in testo.splitlines() if not r.lstrip().startswith("//"))


def _leggi(percorso: Path) -> str:
    if not percorso.is_file():
        pytest.fail(f"missing: {percorso.relative_to(ROOT)}")
    return _codice(percorso.read_text(encoding="utf-8"))





def test_the_registry_finds_the_classes_of_the_protocol_at_launch():
    codice = _leggi(REGISTRO)
    assert "@objc protocol EstensionePersonal: AnyObject" in codice
    assert re.search(r"@MainActor\s+static func registra\(\)", codice)

    assert "objc_copyClassNamesForImage" in codice
    assert "class_conformsToProtocol" in codice
    assert "as? EstensionePersonal.Type)?.registra()" in codice


def test_the_registry_has_what_a_personal_section_uses():
    codice = _leggi(REGISTRO)
    for firma in (
        r"struct SchedaSezione \{",
        r"let sezione: Sezione",
        r"let nome: \(\) -> String",
        r"let aiuto: \(\) -> String",
        r"let simbolo: String",
        r"let pagina: @MainActor \(Stato\) -> AnyView",
        r"var barra: PostoInBarra\? = nil",
        r"struct PostoInBarra \{",
        r"static func aggiungi\(_ scheda: SchedaSezione, diEstensione: Bool = true\)",
        r"static var prove: \[\(opzione: String, fai: @MainActor \(\) -> Bool\)\]",
        r"static var estensioni: \[Sezione\]",
        r"static func parti\(_ delProdotto: \[\[Sezione\]\]\) -> \[\[Sezione\]\]",
        r"static func conosce\(_ rawValue: String\) -> Bool",
    ):
        assert re.search(firma, codice), f"RegistroSezioni.swift no longer has: {firma}"
    assert re.search(r"init\(nuova rawValue: String\)", _leggi(STORE)), (
        "Sezione(nuova:) is gone from Store.swift"
    )


def test_the_registry_is_filled_before_anything_else_and_runs_extension_tests():
    codice = _leggi(MAIN)
    prima = codice.find("RegistroSezioni.prepara()")
    assert prima != -1, "main.swift does not fill the registry"
    assert prima < codice.find("CommandLine.arguments"), (
        "the registry must be filled before the options are read"
    )
    assert "RegistroSezioni.prove.first(where: { argomenti.contains($0.opzione) })" in codice

    assert "!RegistroSezioni.prove.contains(where: { $0.opzione == arg })" in codice


def test_the_package_compiles_the_whole_sources_folder():
    codice = _leggi(PACCHETTO)
    assert re.search(r'\.executableTarget\(name: "[^"]+", path: "Sources/SecondBrain"\)', codice)
    assert "exclude" not in codice, (
        "a folder excluded from the target would leave the personal sections out"
    )


def test_the_personal_app_folder_is_under_the_personal_place():
    assert sb_personal.CARTELLA == ("personal", "features")
    radice = Path("/data-root")
    assert radice.joinpath(*sb_personal.CARTELLA, "app") == Path("/data-root/personal/features/app")


def test_the_install_links_the_same_folder_where_it_does():
    ""
    if not INSTALLA.is_file():
        pytest.skip("no installa.py")
    testo = INSTALLA.read_text(encoding="utf-8")
    if "PERSONAL_LINK" not in testo:
        pytest.skip("this edition does not link a personal app folder at install")
    assert re.search(
        rf'PERSONAL_LINK = PACCHETTO / "Sources" / "SecondBrain" / "{COLLEGAMENTO}"', testo
    ), "the install links the personal sections under another name"

    assert re.search(
        r'root / "personal" / "features" / "app"|sb_personal\.cartella\(\) / "app"', testo
    )


def test_the_example_uses_only_names_that_exist():
    ""
    nucleo = _leggi(REGISTRO) + _leggi(STORE)
    for nome in (
        "EstensionePersonal",
        "RegistroSezioni",
        "SchedaSezione",
        "PostoInBarra",
        "Sezione",
    ):
        assert nome in ESEMPIO and nome in nucleo
    assert OPZIONE in ESEMPIO and OPZIONE.startswith("--prova-")





def _eseguibile(pacchetto: str) -> str:
    m = re.search(r'\.executableTarget\(name: "([^"]+)"', pacchetto)
    assert m, "no executable target in Package.swift"
    return m.group(1)


@pytest.mark.skipif(
    os.environ.get(ACCESA) != "1", reason=f"a full build of the app: set {ACCESA}=1"
)
@pytest.mark.skipif(shutil.which("swift") is None, reason="no swift toolchain")
def test_a_section_in_the_personal_folder_compiles_and_is_registered(tmp_path):

    copia = tmp_path / "app"
    shutil.copytree(
        APP, copia, symlinks=True, ignore=shutil.ignore_patterns(".build", ".swiftpm", COLLEGAMENTO)
    )

    radice = tmp_path / "data-root"
    cartella = radice.joinpath(*sb_personal.CARTELLA, "app")
    cartella.mkdir(parents=True)
    (cartella / "PersonalExample.swift").write_text(ESEMPIO, encoding="utf-8")

    (copia / "Sources" / "SecondBrain" / COLLEGAMENTO).symlink_to(
        cartella, target_is_directory=True
    )

    casa = tmp_path / "home"
    casa.mkdir()
    env = {
        **os.environ,
        "HOME": str(casa),
        "CFFIXED_USER_HOME": str(casa),

        "SBK_DATA_ROOT": str(radice),
    }
    costruzione = tmp_path / "build"
    fatto = subprocess.run(
        ["swift", "build", "--package-path", str(copia), "--scratch-path", str(costruzione)],
        capture_output=True,
        text=True,
        env=env,
        timeout=3600,
    )
    assert fatto.returncode == 0, "build failed:\n" + (fatto.stdout + fatto.stderr)[-4000:]
    cartella_bin = subprocess.run(
        [
            "swift",
            "build",
            "--package-path",
            str(copia),
            "--scratch-path",
            str(costruzione),
            "--show-bin-path",
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=600,
    ).stdout.strip()
    binario = Path(cartella_bin) / _eseguibile(PACCHETTO.read_text(encoding="utf-8"))
    assert binario.is_file(), f"no binary at {binario}"


    giro = subprocess.run(
        [str(binario), OPZIONE], capture_output=True, text=True, env=env, timeout=300
    )
    righe = giro.stdout.splitlines()
    assert giro.returncode == 0, f"exit {giro.returncode}:\n{giro.stdout}\n{giro.stderr}"
    assert [r for r in righe if r.startswith("OK ")] and not [
        r for r in righe if r.startswith("FAIL ")
    ], righe
