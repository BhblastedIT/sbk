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

VIETATE = re.compile(
    r"Complet[ae]\b|Full run free|You decide|Decidi tu|No spending|Senza spesa|Conferma 1 di 2|\b1 of 2\b|:|—",
    re.IGNORECASE,
)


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
    raise AssertionError(f"brace not closed after {inizio}")


def _senza_commenti(testo: str) -> str:
    return "\n".join(r for r in testo.splitlines() if not r.strip().startswith("//"))


def _processo(codice: str, lingua: str) -> dict:
    ""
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
    return json.loads(r.stdout.strip().splitlines()[-1])


def _parole(lingua: str) -> dict:
    codice = (
        "import json,sys; sys.path.insert(0,'tools/secondbrain'); import sb_parole as P; "
        "print(json.dumps({'file': P.__file__, 'pd': P.PAGINE_DATI, 'legenda': P.GUIDA.get('legenda') or [], "
        "'run': P.RUN['run']['nome']}))"
    )
    d = _processo(codice, lingua)
    assert Path(d["file"]).resolve().parents[2] == ROOT
    return d


def _catena(lingua: str) -> dict:
    ""

    codice = (
        "import json,sys,importlib.util\n"
        "for p in ('tools','tools/cross-source','tools/secondbrain'): sys.path.insert(0,p)\n"
        "s=importlib.util.spec_from_file_location('sb_app_c7','tools/secondbrain/sb-app.py')\n"
        "m=importlib.util.module_from_spec(s); sys.modules['sb_app_c7']=m; s.loader.exec_module(m)\n"
        "P=m.P\n"
        "out={'file': m.__file__, 'voci': list(m.VOCI_RUN_UNICO), 'passi': {}}\n"
        "for p in m.XPR.CATENA:\n"
        "    out['passi'][p.id]={'nomi':[P.RUN[v]['nome'] for v in m.VOCI_RUN_UNICO if m._nel_run_unico(p,v)],"
        "'ids':[v for v in m.VOCI_RUN_UNICO if m._nel_run_unico(p,v)],"
        "'tutto':p.nel_perimetro('tutto'),'fuori':bool(getattr(p,'fuori_dal_regime','')),"
        "'modelli':bool(p.coi_modelli)}\n"
        "out['nomi_fuori']=[P.RUN[v]['nome'] for v in ('full','full_completa','tutto')]\n"
        "print(json.dumps(out))\n"
    )
    d = _processo(codice, lingua)
    assert Path(d["file"]).resolve() == (SB / "sb-app.py").resolve()
    return d





def test_il_motore_manda_gira_con_run_unico_accanto_a_gira_con():
    sorgente = (SB / "sb-app.py").read_text(encoding="utf-8")

    assert '"gira_con": [' in sorgente

    compatto = re.sub(r"\s+", "", sorgente)
    assert (
        '"gira_con_run_unico":[P.RUN[m]["nome"]forminVOCI_RUN_UNICOif_nel_run_unico(p,m)]'
        in compatto
    )


def test_le_voci_del_run_unico_sono_quelle_che_lo_swift_lascia_a_vista():
    m = _swift("Model.swift")
    fuori = re.search(r"static let fuoriColRunUnico: Set<String> = \[([^\]]*)\]", m)
    assert fuori
    fuori_ids = set(re.findall(r'"(\w+)"', fuori.group(1)))
    voci = _catena("it")["voci"]
    assert voci == ["run", "l0", "rileggi", "propaga", "ricostruisci"]
    assert not fuori_ids & set(voci)


def test_ogni_step_gira_con_i_run_giusti_del_menu_del_run_unico():
    d = _catena("it")
    passi = d["passi"]
    assert passi["l0_download"]["ids"] == ["run", "l0"]
    for pid, p in passi.items():
        if p["fuori"]:

            assert p["ids"] == [], pid
            continue
        if pid != "l0_download":
            assert "l0" not in p["ids"], pid

            assert ("rileggi" in p["ids"]) == p["tutto"], pid

    modelli = [p for p in passi.values() if p["modelli"] and not p["fuori"]]
    assert modelli
    for p in modelli:
        assert p["ids"] == ["run", "rileggi"]


def test_i_nomi_del_dettaglio_non_dicono_la_completa_ne_il_free_nelle_due_lingue():
    for lingua in ("it", "en"):
        d = _catena(lingua)
        for pid, p in d["passi"].items():
            for nome in p["nomi"]:
                assert not VIETATE.search(nome), (lingua, pid, nome)
                assert nome not in d["nomi_fuori"], (lingua, pid, nome)


def test_lo_swift_legge_la_lista_del_run_unico_e_senza_ripiega_sul_filtro_del_menu():
    assert "let gira_con_run_unico: [String]?" in _swift("Model.swift")
    corpo = _corpo(_swift("Ispettore.swift"), "struct DettaglioStadio: View")
    gira = _senza_commenti(_corpo(corpo, "private var giraCon: [String]"))
    assert "guard let az = store.stato?.azioni, az.runUnico else { return stadio.gira_con }" in gira
    assert "stadio.gira_con_run_unico" in gira

    assert "Azioni.fuoriColRunUnico.contains($0.id)" in gira and "az.menu" in gira
    assert ".subtracting(aVista)" in gira
    assert (
        'Paragrafo(titolo: L.l("Gira con", "Runs with"), testo: giraCon.joined(separator: " · "))'
        in corpo
    )
    assert "stadio.gira_con.joined" not in corpo





def test_il_distintivo_dei_modelli_col_run_unico_legge_la_frase_della_legenda():
    corpo = _corpo(_swift("Regole.swift"), "struct CartaRegoleStadio: View")
    aiuto = _senza_commenti(_corpo(corpo, "private var aiutoModelli: String"))
    i = aiuto.index("store.stato?.azioni.runUnico == true")
    j = aiuto.index("return L.l(")
    assert 'legenda.first(where: { $0.simbolo == "a_pagamento" })?.frase' in aiuto[i:j]

    assert "Full run completa" in aiuto[j:] and "Full run completa" not in aiuto[:j]
    assert "Distintivo.aPagamento.help(aiutoModelli)" in corpo


def test_la_frase_della_legenda_dei_modelli_non_nomina_la_completa():
    for lingua in ("it", "en"):
        legenda = _parole(lingua)["legenda"]
        voce = [v for v in legenda if isinstance(v, dict) and v.get("simbolo") == "a_pagamento"]
        assert len(voce) == 1, lingua
        frase = voce[0]["frase"]
        assert frase.strip()
        assert not VIETATE.search(frase), (lingua, frase)





def test_il_vuoto_di_run_col_run_unico_legge_la_frase_del_motore():
    p = _swift("PaginaRun.swift")
    i = p.index("case .vuoto:")
    vuoto = p[i : p.index(".scheda()", i)]
    assert (
        '(stato.azioni.runUnico ? ParoleCornice.frase("pagine_dati", "run_vuoto_run_unico") : nil) ?? L.l('
        in vuoto
    )


def test_la_frase_del_vuoto_sta_nel_motore_nelle_due_lingue_e_nomina_il_run():
    it, en = _parole("it"), _parole("en")
    for d in (it, en):
        frase = d["pd"]["run_vuoto_run_unico"]
        assert d["run"] in frase
        assert not VIETATE.search(frase), frase
    assert it["pd"]["run_vuoto_run_unico"] != en["pd"]["run_vuoto_run_unico"]
