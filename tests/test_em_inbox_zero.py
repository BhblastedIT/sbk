""

import importlib.util
import json
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "tools/email/em-util-inbox-zero.py"
S = "s@x.example.net"
B = "b@x.example.net"


@pytest.fixture
def iz(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_INBOX_ZERO_DIR", str(tmp_path))
    spec = importlib.util.spec_from_file_location("em_util_inbox_zero", SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def dato(mittenti, speciali=(), da_togliere=()):
    return {
        "caselle": {"B": B},
        "categorie": ["PRINCIPALE", "DA DECIDERE", "@Newsletter", "@Notifiche", "@Cold"],
        "mittenti": list(mittenti),
        "speciali": list(speciali),
        "da_togliere": list(da_togliere),
    }


def m(s, cat, lista=True, principale=False, casella=B):
    return {
        "casella": casella,
        "mittente": s,
        "categoria": cat,
        "lista": lista,
        "in_principale": principale,
        "mail_90gg": 1,
        "motivo": "nota vecchia",
    }


def sp(id_, query, cat="@Notifiche", mittente=None):
    return {"id": id_, "casella": B, "query": query, "categoria": cat, "mittente": mittente}


def scrivi(tmp_path, d):
    (tmp_path / "regole.json").write_text(json.dumps(d))


def test_compila_divide_sotto_il_limite_e_non_perde_mittenti(iz):
    tanti = [m(f"mittente{i:04d}@esempio-lungo.example", "@Newsletter") for i in range(200)]
    voluti = iz.compila(dato(tanti), B)
    assert len(voluti) > 1
    assert all(len(v["query"]) <= iz.LIMITE_QUERY for v in voluti)
    assert sorted(s for v in voluti for s in v["mittenti"]) == sorted(e["mittente"] for e in tanti)


def test_principale_e_da_decidere_senza_regola_salvo_in_principale(iz):
    d = dato(
        [
            m("a@x.example", "PRINCIPALE", lista=False),
            m("b@x.example", "DA DECIDERE", lista=False),
            m("c@x.example", "PRINCIPALE", lista=False, principale=True),
            m("d@x.example", "@Cold"),
            m("e@x.example", "@Cold", casella="altra@x.example.net"),
        ]
    )
    assert [(v["categoria"], v["query"]) for v in iz.compila(d, B)] == [
        ("@Cold", "from:(d@x.example)"),
        ("PRINCIPALE", "from:(c@x.example)"),
    ]


def test_speciale_troppo_lunga_si_ferma_con_una_frase(iz):
    with pytest.raises(iz.Fermo):
        iz.compila(dato([], speciali=[sp("S1", "from:a@x.example " + "x" * 1600)]), B)


def test_piano_riconosce_il_vivo_e_cancella_solo_i_nostri(iz):
    d = dato([m("d@x.example", "@Cold")])
    et = {"@Cold": "Label_1"}
    v = iz.compila(d, B)[0]
    az = {"addLabelIds": ["Label_1"], "removeLabelIds": ["INBOX"]}
    vivi = [
        {"id": "F1", "criteria": {"query": "from:(d@x.example)"}, "action": az},
        {"id": "F2", "criteria": {"query": "vecchio"}, "action": az},
        {"id": "F3", "criteria": {"query": "non nostro"}, "action": az},
    ]
    p = iz.piano(
        d, B, vivi, et, {"vecchia": {"id": "F2", "criteria": {"query": "vecchio"}, "action": az}}
    )
    assert p["presenti"] == {v["chiave"]: "F1"}
    assert p["da_creare"] == [] and p["da_cancellare"] == ["F2"] and p["cambiati_a_mano"] == []


def test_filtro_nostro_cambiato_a_mano_non_si_cancella(iz):
    az = {"addLabelIds": ["Label_1"], "removeLabelIds": ["INBOX"]}
    vivi = [{"id": "F2", "criteria": {"query": "from:(z@x.example) cambiato a mano"}, "action": az}]
    p = iz.piano(
        dato([]),
        B,
        vivi,
        {},
        {"k": {"id": "F2", "criteria": {"query": "from:(z@x.example)"}, "action": az}},
    )
    assert p["da_cancellare"] == [] and p["cambiati_a_mano"] == ["F2"]

    assert iz.piano(dato([]), B, vivi, {}, {"k": "F2"})["da_cancellare"] == ["F2"]


def test_da_togliere_si_ferma_se_il_criterio_e_cambiato(iz):
    t = {
        "casella": B,
        "id": "F9",
        "criteria": {"query": "acme"},
        "action": {"removeLabelIds": ["INBOX"]},
    }
    d = dato([], da_togliere=[t])
    uguale = [{"id": "F9", "criteria": {"query": "acme"}, "action": {"removeLabelIds": ["INBOX"]}}]
    cambiato = [
        {
            "id": "F9",
            "criteria": {"query": "acme OR altro"},
            "action": {"removeLabelIds": ["INBOX"]},
        }
    ]
    assert iz.piano(d, B, uguale, {}, {})["vecchi_da_togliere"] == [t]
    p = iz.piano(d, B, cambiato, {}, {})
    assert p["vecchi_da_togliere"] == [] and p["bloccati"] == [t]


def test_etichetta_mancante_va_creata_prima(iz):
    p = iz.piano(dato([m("d@x.example", "@Newsletter")]), B, [], {}, {})
    assert p["etichette_da_creare"] == ["@Newsletter"] and len(p["da_creare"]) == 1


def test_sposta_rilegge_il_dato_tiene_com_era_e_scrive_la_storia(iz, tmp_path):
    scrivi(tmp_path, dato([m("a@x.example", "@Cold")]))
    out = iz.sposta(B, "A@x.example", "PRINCIPALE", "e' un cliente", principale=True)
    assert out == {"mittente": "a@x.example", "prima": "@Cold", "dopo": "PRINCIPALE"}
    e = json.loads((tmp_path / "regole.json").read_text())["mittenti"][0]
    assert e["categoria"] == "PRINCIPALE" and e["in_principale"] and not e["lista"]
    assert e["prima"][0]["motivo"] == "nota vecchia" and e["prima"][0]["categoria"] == "@Cold"
    voce = json.loads((tmp_path / "storia.jsonl").read_text().splitlines()[0])
    assert voce["perche"] == "e' un cliente" and voce["com_era"]["lista"] is True


def test_sposta_rifiuta_casella_categoria_e_perche_vuoto(iz, tmp_path):
    scrivi(tmp_path, dato([m("a@x.example", "@Cold")]))
    for args in [
        ("B", "a@x.example", "@Cold", "x"),
        (B, "a@x.example", "@Etichetta", "x"),
        (B, "a@x.example", "@Cold", " "),
    ]:
        with pytest.raises(ValueError):
            iz.sposta(*args)


def test_sposta_rifiuta_i_mittenti_decisi_da_una_regola_speciale(iz, tmp_path):
    ""
    d = dato(
        [
            m("persona.n1@esempio.example", "@Notifiche", lista=False),
            m("no-reply-abc@mail.servizio.example", "@Notifiche", lista=False),
            m("persona.n2@esempio.example", "PRINCIPALE", lista=False),
        ],
        speciali=[
            sp(
                "B09",
                'from:persona.n1@esempio.example subject:"spam report"',
                mittente="persona.n1@esempio.example",
            ),
            sp("B21", 'from:mail.servizio.example subject:("secure link")'),
            sp("B25", 'subject:("codice") -from:(aziendauno.example OR aziendatre.example)'),
        ],
    )
    scrivi(tmp_path, d)
    assert iz.legate(d, B, "persona.n1@esempio.example") == ["B09"]
    assert iz.legate(d, B, "no-reply-abc@mail.servizio.example") == ["B21"]
    assert (
        iz.legate(d, B, "persona.n2@esempio.example") == []
    )
    assert (
        iz.legate(d, B, "persona.n3@esempio.example") == []
    )
    for s in ("persona.n1@esempio.example", "no-reply-abc@mail.servizio.example"):
        with pytest.raises(ValueError):
            iz.sposta(B, s, "PRINCIPALE", "prova")
    assert iz.sposta(B, "persona.n2@esempio.example", "@Cold", "prova")["dopo"] == "@Cold"


def test_storia_salta_le_righe_rovinate(iz, tmp_path):
    (tmp_path / "storia.jsonl").write_text('{"azione": "a"}\nrovinata\n{"azione": "b"}\n')
    assert [v["azione"] for v in iz.leggi_storia(5)] == ["a", "b"]


def test_registro_pulizia_si_legge_nei_due_formati(iz, tmp_path):
    (tmp_path / ("20261023-120000-" + S + ".jsonl")).write_text(
        '{"id": "1", "aggiunte": ["L"], "tolte": ["INBOX"]}\n'
    )
    (tmp_path / "vecchio.json").write_text(
        json.dumps(
            {"casella": "s@x.example.net", "mail": [{"id": "2", "aggiunte": [], "tolte": []}]}
        )
    )
    assert iz.leggi_registro(tmp_path / ("20261023-120000-" + S + ".jsonl")) == (
        "s@x.example.net",
        [{"id": "1", "aggiunte": ["L"], "tolte": ["INBOX"]}],
    )
    assert iz.leggi_registro(tmp_path / "vecchio.json")[0] == "s@x.example.net"


def test_azione(iz):
    assert iz.azione("PRINCIPALE", {}) == {"addLabelIds": ["CATEGORY_PERSONAL"]}
    assert iz.azione("@Cold", {"@Cold": "L"}) == {"addLabelIds": ["L"], "removeLabelIds": ["INBOX"]}


def test_gia_vivo_cerca_per_id_prima_di_creare(iz):
    ""
    import httplib2
    from googleapiclient.errors import HttpError

    body = {
        "criteria": {"query": "from:(a@x.example)"},
        "action": {"addLabelIds": ["L"], "removeLabelIds": ["INBOX"]},
    }

    class Chiamata:
        def __init__(self, esito):
            self.esito = esito

        def execute(self):
            if isinstance(self.esito, Exception):
                raise self.esito
            return self.esito

    class Fs:
        def __init__(self, esito):
            self.esito = esito

        def get(self, userId, id):
            return Chiamata(self.esito)

    assert iz.gia_vivo(Fs({"id": "F1", **body}), "F1", body)
    assert not iz.gia_vivo(
        Fs({"id": "F1", "criteria": {"query": "altro"}, "action": body["action"]}), "F1", body
    )
    assert not iz.gia_vivo(Fs(HttpError(httplib2.Response({"status": 404}), b"")), "F1", body)
