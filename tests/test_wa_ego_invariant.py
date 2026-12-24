""







from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timedelta, timezone  # noqa: UP017
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))


def _carica(nome: str, relpath: str):
    spec = importlib.util.spec_from_file_location(nome, REPO / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


wa = _carica("wa_l1_enrich", "tools/whatsapp/wa-l1-enrich.py")
presidio = _carica("wa_check_ego", "tools/whatsapp/wa-check-ego-invariant.py")

EGO = "Titolare Esempio"


TERZI = [
    "Persona Uno",
    "Persona Due",
    "Persona Tre",
    "Persona Quattro",
    "Persona Cinque",
    "Persona Sei",
]


def _chat(nome: str, partecipanti: list[str], mittenti: list[str], is_group: bool) -> dict:
    t0 = datetime(2026, 8, 20, 9, 0, tzinfo=timezone.utc)  # noqa: UP017
    return {
        "chat_name": nome,
        "participants": partecipanti,
        "is_group": is_group,
        "messages": [
            {"sender": s, "timestamp": t0 + timedelta(minutes=i)} for i, s in enumerate(mittenti)
        ],
    }


def _chat_grande(n_partecipanti: int, n_messaggi_terzi: int, n_messaggi_ego: int) -> dict:
    ""
    altri = [f"Membro {i:04d}" for i in range(n_partecipanti - 1 - len(TERZI))]
    partecipanti = [EGO, *TERZI, *altri]
    mittenti = [TERZI[i % len(TERZI)] for i in range(n_messaggi_terzi)]
    mittenti += [EGO] * n_messaggi_ego
    return _chat("GRUPPO ESEMPIO 3", partecipanti, mittenti, is_group=True)





def _fanout_completo(chats: list[dict]) -> pd.DataFrame:
    ""
    righe = []
    for chat in chats:
        for msg in chat["messages"]:
            altri = [p for p in chat["participants"] if p != msg["sender"]]
            if not chat["is_group"]:
                if altri:
                    righe.append((msg["sender"], altri[0], chat["chat_name"], False, 1.0))
            else:
                w = round(1.0 / len(altri), 4) if altri else 1.0
                for other in altri:
                    righe.append((msg["sender"], other, chat["chat_name"], True, w))
    return pd.DataFrame(righe, columns=["from_name", "to_name", "chat_name", "is_group", "weight"])


def _tocca_ego(df: pd.DataFrame) -> pd.DataFrame:
    return df[(df["from_name"] == EGO) | (df["to_name"] == EGO)].reset_index(drop=True)





def test_nessuna_riga_senza_ego():
    ""
    chats = [
        _chat_grande(200, 50, 5),
        _chat("Gruppo Alfa", [EGO, *TERZI], TERZI * 3, is_group=True),
        _chat("Persona Due", [EGO, "Persona Due"], [EGO, "Persona Due", EGO], is_group=False),
    ]
    df = wa.build_interactions(chats)
    assert len(df) > 0
    fuori = df[(df["from_name"] != EGO) & (df["to_name"] != EGO)]
    assert fuori.empty, f"{len(fuori)} righe violano I-WA: {fuori.head().to_dict('records')}"


def test_esplosione_rimossa_con_i_numeri_del_caso_reale():
    ""





    chat = _chat_grande(1000, 200, 0)
    prima = _fanout_completo([chat])
    dopo = wa.build_interactions([chat])

    assert len(prima) == 200 * 999 == 199_800
    assert len(dopo) == 200
    assert len(dopo) / len(prima) < 0.002





def test_controllo_positivo_le_righe_dell_ego_sono_tutte_li():
    ""





    chats = [
        _chat_grande(60, 40, 12),
        _chat("Gruppo Alfa", [EGO, *TERZI], [*TERZI, EGO, EGO], is_group=True),
        _chat("Persona Due", [EGO, "Persona Due"], [EGO, "Persona Due"], is_group=False),
        _chat("Gruppo Beta", [EGO, "Persona Cinque", "Persona Sei"], ["Persona Cinque", EGO], True),
    ]
    atteso = _tocca_ego(_fanout_completo(chats))
    ottenuto = wa.build_interactions(chats)

    chiave = ["from_name", "to_name", "chat_name", "is_group", "weight"]
    a = atteso[chiave].sort_values(chiave).reset_index(drop=True)
    b = ottenuto[chiave].sort_values(chiave).reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b, check_dtype=False)


def test_il_peso_resta_uno_su_n_meno_uno():
    ""




    chat = _chat_grande(50, 10, 0)
    df = wa.build_interactions([chat])
    atteso = round(1.0 / 49, 4)
    assert (df["weight"] == atteso).all()
    assert round(1 + 1 / df["weight"].iloc[0]) == 50


def test_ego_mittente_conserva_il_fanout_uscente():
    ""
    chat = _chat_grande(20, 0, 3)
    df = wa.build_interactions([chat])
    assert len(df) == 3 * 19
    assert (df["from_name"] == EGO).all()





def test_chat_senza_ego_contata_non_taciuta():
    ""
    chats = [
        _chat(
            "Gruppo Gamma",
            ["Persona Sette", "Persona Otto", "Persona Nove"],
            ["Persona Sette", "Persona Otto"],
            is_group=True,
        ),
        _chat("Persona Due", [EGO, "Persona Due"], [EGO], is_group=False),
    ]
    df = wa.build_interactions(chats)
    stats = wa.INTERACTION_EGO_STATS

    assert stats["chat_senza_ego"] == 1
    assert stats["righe_chat_senza_ego"] == 2 * 2
    assert (df["chat_name"] == "Gruppo Gamma").sum() == 0
    assert len(df) == 1


def test_omonimi_non_sono_l_ego():
    ""




    from sbk_config import is_own_name

    assert is_own_name(EGO)
    assert is_own_name(f"  {EGO.lower()}  ")
    for omonimo in (
        "Titolare Altro",
        "Titolare Prova",
        "Persona Esempio",
        "titolareesempio62",
    ):
        assert not is_own_name(omonimo), omonimo


def _scrivi_parquet(df: pd.DataFrame, path: Path) -> None:
    fuori = df.copy()
    fuori["timestamp"] = "2026-08-20T09:00:00+00:00"
    fuori["source"] = "whatsapp"
    fuori.to_parquet(path, index=False)





def test_self_edge_da_doppia_grafia_impossibile():
    ""



    chat = _chat(
        "Persona D\u2019Esempio",
        [EGO, "Persona D\u2019Esempio", "Persona D\u2019esempio"],
        ["Persona D\u2019esempio", EGO],
        is_group=True,
    )
    df = wa.build_interactions([chat])

    sotto = df.assign(
        f=df["from_name"].str.strip().str.lower(), t=df["to_name"].str.strip().str.lower()
    )
    assert (sotto["f"] == sotto["t"]).sum() == 0, "self-edge sopravvissuto"


def test_esca_self_edge_visto_rosso(tmp_path):
    ""
    chats = [_chat_grande(30, 10, 2)]
    esca = pd.DataFrame(
        [
            {
                "from_name": EGO,
                "to_name": EGO.lower(),
                "chat_name": "GRUPPO ESEMPIO 3",
                "is_group": True,
                "weight": round(1.0 / 29, 4),
            }
        ]
    )
    p = tmp_path / "interactions-whatsapp.parquet"
    _scrivi_parquet(pd.concat([wa.build_interactions(chats), esca], ignore_index=True), p)

    esito = presidio.verifica_parquet(p)

    assert esito["violazioni"] == 0
    assert esito["self_edge"] == 1, "ESCA NON VISTA: I-WA3 e' cieco ai self-edge"


def test_mittente_broadcast_fuori_dai_partecipanti():
    ""





    chat = _chat(
        "Persona Dieci",
        ["Persona Dieci", EGO],
        ["Persona Dieci (Broadcast)", "Persona Dieci", EGO],
        is_group=False,
    )
    df = wa.build_interactions([chat])
    fuori = df[(df["from_name"] != EGO) & (df["to_name"] != EGO)]
    assert fuori.empty, f"broadcast sfuggito: {fuori.to_dict('records')}"
    assert (df["from_name"] == "Persona Dieci (Broadcast)").sum() == 1
    assert df.loc[df["from_name"] == "Persona Dieci (Broadcast)", "to_name"].iloc[0] == EGO





def test_gate_lascia_passare_output_conforme():
    chats = [_chat_grande(40, 15, 3), _chat("Persona Due", [EGO, "Persona Due"], [EGO], False)]
    wa.verifica_invariante_iwa(wa.build_interactions(chats))


def test_gate_blocca_la_scrittura_di_righe_fra_terzi():
    ""
    df = pd.DataFrame(
        [
            {
                "from_name": "Persona Uno",
                "to_name": "Persona Tre",
                "chat_name": "GRUPPO ESEMPIO 3",
                "is_group": True,
                "weight": 0.001,
            }
        ]
    )
    with pytest.raises(RuntimeError, match="I-WA1"):
        wa.verifica_invariante_iwa(df)


def test_gate_blocca_i_self_edge():
    ""
    df = pd.DataFrame(
        [
            {
                "from_name": EGO,
                "to_name": EGO.lower(),
                "chat_name": "GRUPPO ESEMPIO 3",
                "is_group": True,
                "weight": 0.001,
            }
        ]
    )
    with pytest.raises(RuntimeError, match="I-WA3"):
        wa.verifica_invariante_iwa(df)





def test_presidio_verde_su_output_conforme(tmp_path):
    chats = [_chat_grande(30, 20, 4), _chat("Persona Due", [EGO, "Persona Due"], [EGO], False)]
    p = tmp_path / "interactions-whatsapp.parquet"
    _scrivi_parquet(wa.build_interactions(chats), p)

    esito = presidio.verifica_parquet(p)
    assert esito["violazioni"] == 0
    assert esito["self_edge"] == 0
    assert esito["righe"] == len(pd.read_parquet(p))


def test_esca_il_presidio_deve_diventare_rosso(tmp_path):
    ""




    chats = [_chat_grande(30, 20, 4)]
    df = wa.build_interactions(chats)


    esca = pd.DataFrame(
        [
            {
                "from_name": "Persona Uno",
                "to_name": "Persona Tre",
                "chat_name": "GRUPPO ESEMPIO 3",
                "is_group": True,
                "weight": round(1.0 / 29, 4),
            }
        ]
    )
    p = tmp_path / "interactions-whatsapp.parquet"
    _scrivi_parquet(pd.concat([df, esca], ignore_index=True), p)

    esito = presidio.verifica_parquet(p)
    assert esito["violazioni"] == 1, "ESCA NON VISTA: il presidio e' cieco"
    assert esito["esempi"][0]["from_name"] == "Persona Uno"


def test_esca_flag_da_rosso_anche_su_parquet_pulito(tmp_path):
    ""
    chats = [_chat_grande(30, 20, 4)]
    p = tmp_path / "interactions-whatsapp.parquet"
    _scrivi_parquet(wa.build_interactions(chats), p)

    assert presidio.verifica_parquet(p)["violazioni"] == 0
    assert presidio.verifica_parquet(p, esca=True)["violazioni"] == 1


def test_esca_contatore_sparito_dal_summary(tmp_path):
    ""
    assert presidio.verifica_contatore(tmp_path / "assente.json")["stato"] == "assente"

    s = tmp_path / "_whatsapp_summary.json"
    s.write_text(json.dumps({"total_chats": 1000}))
    assert presidio.verifica_contatore(s)["stato"] == "non_riportato"

    s.write_text(json.dumps({"ego_invariant": {"chat_senza_ego": 120}}))
    c = presidio.verifica_contatore(s)
    assert c["stato"] == "presente"
    assert c["chat_senza_ego"] == 120
    assert c["chat_senza_ego"] <= presidio.SOGLIA_CHAT_SENZA_EGO


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
