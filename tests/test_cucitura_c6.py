""








from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SB = ROOT / "tools" / "secondbrain"
SWIFT = SB / "app" / "Sources" / "SecondBrain"


def _swift(nome: str) -> str:
    return (SWIFT / nome).read_text(encoding="utf-8")


def _corpo(testo: str, inizio: str) -> str:
    ""
    i = testo.index(inizio)
    j = testo.index("{", i)
    livello = 0
    for k in range(j, len(testo)):
        if testo[k] == "{":
            livello += 1
        elif testo[k] == "}":
            livello -= 1
            if livello == 0:
                return testo[i : k + 1]
    raise AssertionError(f"graffa non chiusa dopo {inizio}")


def _pagine_dati(lingua: str) -> dict:
    ""
    codice = (
        "import json,sys; sys.path.insert(0,'tools/secondbrain'); import sb_parole as P; "
        "print(json.dumps({'file': P.__file__, 'pd': P.PAGINE_DATI}))"
    )
    r = subprocess.run(
        [sys.executable, "-B", "-c", codice],
        cwd=ROOT,


        env={
            "SB_LINGUA": lingua,
            "PATH": "/usr/bin:/bin",
            "HOME": str(Path.home()),
            "SBK_DATA_ROOT": os.environ["SBK_DATA_ROOT"],
            "SBK_DATA": os.environ["SBK_DATA"],
        },
        capture_output=True,
        text=True,
        check=True,
    )
    d = json.loads(r.stdout)
    assert Path(d["file"]).resolve().parents[2] == ROOT
    return d["pd"]





def test_il_run_unico_lo_decide_un_posto_solo_in_azioni():
    m = _swift("Model.swift")
    assert "var runUnico: Bool { vocePrincipale != nil }" in m
    fuori = re.search(r"static let fuoriColRunUnico: Set<String> = \[([^\]]*)\]", m)
    assert fuori, "manca l'elenco delle voci che escono col run unico"
    assert set(re.findall(r'"(\w+)"', fuori.group(1))) == {
        "full",
        "full_completa",
        "tutto",
        "ingest",
    }


def test_col_run_unico_le_voci_visibili_non_hanno_la_completa_ne_chi_spende():
    corpo = _corpo(_swift("Model.swift"), "var vociVisibili: [VoceMenu]")
    assert "if runUnico" in corpo
    assert "Azioni.fuoriColRunUnico.contains($0.id)" in corpo and "!$0.spesa" in corpo

    assert 'menu.contains { $0.id == "rileggi" }' in corpo





def test_il_menu_run_non_scrive_la_completa_col_run_unico():
    corpo = _corpo(_swift("App.swift"), 'CommandMenu("Run")')
    i = corpo.index('Button(L.l("Full run completa…"')
    prima = corpo[:i]
    assert (
        "if store.stato?.azioni.runUnico != true {"
        in prima[prima.rindex("ForEach(altri.filter { !$0.spesa })") :]
    )


def test_la_freccia_non_aggiunge_la_completa_e_non_mette_la_linea_vuota():
    b = _swift("BarraPulita.swift")
    voci = _corpo(b, "static func vociMenu(")
    assert "if let stato, !stato.azioni.runUnico {" in voci
    for nome in ("struct VociMenuRun", "private struct MenuDisegnato"):
        corpo = _corpo(b, nome)
        assert "if !sotto.isEmpty {" in corpo, nome


def test_l_aiuto_del_pulsante_non_nomina_la_completa_col_run_unico():
    corpo = _corpo(_swift("BarraPulita.swift"), "static func aiutoRun(")
    i = corpo.index("if stato?.azioni.runUnico == true")
    riga = corpo[i : corpo.index("\n", i)]
    assert "nomeCompleta" not in riga and "freccia" not in riga


def test_il_pulsante_completa_non_si_disegna_col_run_unico():
    f = _swift("Finestra.swift")
    assert "!stato.azioni.runUnico" in _corpo(f, "struct PulsanteCompleta: View")
    barra = _corpo(f, "struct BarraInAlto: ToolbarContent")
    i = barra.index("PulsanteCompleta()")
    assert "if store.stato?.azioni.runUnico != true {" in barra[:i][-400:]

    assert "func apriSpesa(" in _swift("Store.swift")
    assert "struct FoglioCompleta" in _swift("Fogli.swift")





def test_la_pagina_pipeline_col_run_unico_non_ha_la_nota_ne_il_pulsante_della_completa():
    corpo = _corpo(_swift("PaginaPipeline.swift"), "@ViewBuilder private var contenuto")
    i = corpo.index("if fase.pagata && stato.azioni.runUnico {")
    j = corpo.index("} else if fase.pagata {")

    ramo = "\n".join(r for r in corpo[i:j].splitlines() if not r.strip().startswith("//"))
    assert "apriSpesa" not in ramo and "Completa" not in ramo and "completa" not in ramo

    assert "fase.perche" in ramo and "EmptyView()" in ramo


def test_il_foglio_della_spesa_col_run_unico_apre_il_foglio_del_run():

    corpo = _corpo(_swift("Store.swift"), "func apriSpesa(")
    assert "if stato?.azioni.runUnico == true { foglio = .fullRun; return }" in corpo
    assert corpo.index("runUnico") < corpo.index("spesaScelta = []")


def test_guida_e_tessera_leggono_le_frasi_del_motore_col_run_unico():
    assert 'ParoleCornice.frase("pagine_dati", "guida_run_unico")' in _swift("Fogli.swift")
    assert 'ParoleCornice.frase("pagine_dati", "tessera_pipeline_aiuto")' in _swift(
        "Panoramica.swift"
    )


def test_le_frasi_nuove_stanno_nel_motore_nelle_due_lingue_senza_la_completa():
    vietate = re.compile(
        r"Complet[ae]\b|You decide|Decidi tu|No spending|Senza spesa|Conferma 1 di 2|\b1 of 2\b|:|—",
        re.IGNORECASE,
    )
    for lingua in ("it", "en"):
        pd = _pagine_dati(lingua)
        for chiave in ("guida_run_unico", "tessera_pipeline_aiuto"):
            frase = pd[chiave]
            assert frase.strip(), (lingua, chiave)
            assert not vietate.search(frase), (lingua, chiave, frase)
    assert _pagine_dati("it")["guida_run_unico"] != _pagine_dati("en")["guida_run_unico"]


def test_il_banco_disegna_il_foglio_7_col_motore_di_prima():
    m = _swift("main.swift")
    assert "BancoC6.senzaVocePrincipale" in m
    assert "if case .completa = foglio" in m





def test_trust_conta_solo_le_righe_dei_dati():
    m = _swift("Model.swift")
    assert (
        "var righeDatiDaSistemare: [RigaDaSistemare] { dati_da_sistemare?.valore ?? da_sistemare }"
        in m
    )
    assert "var altri_dati_da_sistemare: Int? = nil" in m
    corpo = _corpo(_swift("Panoramica.swift"), "struct Panoramica: View")
    assert "stato.righeDatiDaSistemare" in corpo
    assert "SezioneDaSistemare(righe: stato.da_sistemare" not in corpo

    assert "st.righeDatiDaSistemare" in _swift("BarraPulita.swift")


def test_il_numero_di_overview_e_disegnato_a_mano_e_rosso_solo_su_un_guasto():
    f = _swift("Finestra.swift")
    voce = _corpo(f, "struct VoceBarra: View")

    assert "private var numeroAMano: Bool { sezione == .generale || sezione == .progetti }" in voce
    assert (
        'guasto: sezione == .generale && store.stato?.avvisi_conti?.valore?.peggiore == "errore"'
        in voce
    )
    assert ".badge(numeroAMano ? 0 : conteggio)" in voce
    assert 'peggiore == "errore"' in voce
    numero = _corpo(f, "struct NumeroOverview: View")
    assert "guasto ? Salute.errore.colore" in numero
    assert ".drawingGroup()" in numero


def test_settings_general_ha_la_sua_scena_nel_banco():
    m = _swift("main.swift")
    assert 'Scena(nome: "44-impostazioni-generali")' in m
    assert 'scena.nome == "44-impostazioni-generali" { PannelloGenerali() }' in m
    assert 'Scena(nome: "84-barra-overview-attenzione")' in m


def test_la_copertura_conta_i_pannelli_delle_impostazioni():
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("sb_istantanee_c6", SB / "sb-istantanee.py")
    mod = importlib.util.module_from_spec(spec)

    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    m = _swift("main.swift")
    for scena in mod.PANNELLI_IMPOSTAZIONI.values():
        assert f'Scena(nome: "{scena}")' in m, scena
    cop = mod.copertura_impostazioni(["1-panoramica", "44-impostazioni-generali"])
    assert cop["impostazioni:generali"] == ["44-impostazioni-generali"]
    assert cop["impostazioni:avanzate"] == []
    assert "impostazioni:generali\t44-impostazioni-generali" in mod.scrivi_copertura(cop)


def test_la_riga_dei_foglietti_sta_nella_colonna_col_dettaglio_aperto():

    corpo = _corpo(_swift("PaginaDati.swift"), "struct BarraFoglietti: View")
    assert "HStack(spacing: 2) {" in corpo
    assert ".padding(.horizontal, 28)" in corpo
    assert ".padding(.horizontal, 9)" in _corpo(
        _swift("PaginaDati.swift"), "struct Foglietto: View"
    )
