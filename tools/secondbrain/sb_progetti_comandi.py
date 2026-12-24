""






















































from __future__ import annotations

import contextlib
import functools
import glob
import hashlib
import json
import os
import pickle
import re
import sys
import time
import unicodedata


QUI = os.path.dirname(os.path.abspath(__file__))



if QUI not in sys.path:
    sys.path.insert(0, QUI)





import sb_forma  # noqa: E402
from sb_lingua import F, inglese  # noqa: E402
from sb_lingua import lingua as lingua_app



ORDINE_STATI = (
    "attesa",
    "corso",
    "altri",
    "non_so",
    "nessuno",
    "non_partito",
    "pausa",
    "fermo",
    "chiuso",
)

PESI = {"grande": 3, "media": 2, "piccola": 1}

LINK_IN_TESTATA = 8

SESSIONI_IN_TESTATA = 5

RILEGGERE_IN_TESTATA = 3

STORIA_MAX = 200


def _motore():
    if QUI not in sys.path:
        sys.path.insert(0, QUI)

    import sb_progetti  # noqa: PLC0415

    return sb_progetti


def _task_dei_progetti(pids) -> dict | None:
    ""


    try:
        return _attivita().task_dei_progetti(list(pids))

    except Exception as e:  # noqa: BLE001
        sys.stderr.write(
            F(
                f"progetti: task non lette: {type(e).__name__}: {e}\n",
                f"projects: tasks not read: {type(e).__name__}: {e}\n",
            )[:400]
        )
        return None


def _attivita():
    ""
    if QUI not in sys.path:
        sys.path.insert(0, QUI)

    import sb_attivita  # noqa: PLC0415




    if (sb_attivita.TESTI.get("titolo") == "Tasks") != inglese():
        import importlib  # noqa: PLC0415

        importlib.reload(sb_attivita.C)
        sb_attivita = importlib.reload(sb_attivita)
    return sb_attivita


def _task_senza_progetto(SP) -> dict | None:
    ""



    try:
        A = _attivita()
        ev = A._eventi()
        tutte = A._carica(ev)
        imp = A._imp()
        aree = A.Aree(imp, A._valori_area(ev))
        oggi = A.C._adesso()

    except Exception as e:  # noqa: BLE001
        sys.stderr.write(
            F(
                f"progetti: task senza progetto non lette: {type(e).__name__}: {e}\n",
                f"projects: tasks without a project not read: {type(e).__name__}: {e}\n",
            )[:400]
        )
        return None
    nell_app = _riservati_nell_app()
    voci, ordine = [], {}
    for t in tutte.values():
        if not isinstance(t, dict) or t.get("progetto") or t.get("eliminata"):
            continue
        if A._chiuso(imp, t.get("stato")):
            continue
        aid = aree.finale(t.get("area") or "")
        personale = A._area_personale(t.get("area"), aree)
        sd = A._stato_di(imp, t.get("stato"))
        voci.append(
            {
                "id": t["id"],
                "titolo": (t.get("titolo") or "")
                if (nell_app or not personale)
                else SP._t("task.personale_tua"),
                "area": "" if aid == A.SENZA_AREA else aid,
                "area_nome": aree.nome(aid),
                "personale": personale,
                "stato": {"chiave": sd["id"], "nome": sd["nome"]},
                "priorita": A.PRIORITA.get(t.get("priorita"), "P2"),
                "scadenza": A._breve(t.get("scadenza"), oggi, True)[0] or None,
                "_ordine": (
                    t.get("priorita", 2),
                    t.get("scadenza") is None,
                    t.get("scadenza") or "",
                ),
            }
        )
        ordine[aid] = ordine.get(aid, 0) + 1
    if not voci:
        return None
    voci.sort(
        key=lambda v: (-ordine[v["area"] or A.SENZA_AREA], v["area_nome"].lower(), v["_ordine"])
    )
    for v in voci:
        del v["_ordine"]
    per_area = []
    for v in voci:
        if not per_area or per_area[-1]["area"] != v["area"]:
            per_area.append({"area": v["area"], "nome": v["area_nome"], "n": 0})
        per_area[-1]["n"] += 1
    return {"conta": len(voci), "per_area": per_area, "voci": voci}


def _parole() -> dict:
    ""
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location(
        "sb_progetti_parole", os.path.join(QUI, "sb_progetti_parole.py")
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.PROGETTI





def _quando(SP, v, W: dict) -> str | None:
    ""
    d = SP._dt(v)
    if d is None:
        return None
    d = d.astimezone(SP._fuso())

    return sb_forma.data_ora(d, W["mesi"])


def _f(W: dict, chiave: str, **kw) -> str:
    ""
    testo = str(W[chiave]).format(**kw)
    if W.get("mesi", [""])[0] == "gen":
        testo = re.sub(r"\bdal (8|11)\b", r"dall'\1", testo)
        testo = re.sub(r"\bil (8|11)\b", r"l'\1", testo)
    return testo


def _uno_o_piu(W: dict, base: str, n: int, **kw) -> str:
    ""
    if n == 1:
        return _f(W, base + "_uno" if base + "_uno" in W else base + "_una", n=n, **kw)
    return _f(W, base + "_n", n=n, **kw)


def _valore(v):
    return v.get("valore") if isinstance(v, dict) and "valore" in v else v



_DIARIO = re.compile(r"^\s*diario\s*\[[^\]]*\]\s*,?\s*", re.IGNORECASE)

_SIGLA = re.compile(r"\s*\(R\d+\)|\s+R\d+\b|^R\d+\b[,.]?\s*")

_PERCORSO = re.compile(r"(?:~|/Users/[^/\s]+|/private|/opt|/tmp)(?:/[^\s`'\"«»,;)]+)+/?")


def _pulisci(testo, W: dict | None = None) -> str:
    ""


    t = str(testo or "")
    if _DIARIO.match(t):
        t = _DIARIO.sub("", t)
        if W:
            t = f"{W['dal_diario']} · {t}"
    t = _SIGLA.sub("", t.strip())
    t = _PERCORSO.sub(lambda m: m.group(0).rstrip("/").rsplit("/", 1)[-1], t)

    t = t.replace("`", "").replace("**", "").replace("__", "")
    return re.sub(r"\s{2,}", " ", t).strip().rstrip(":").strip()


def _nome_sessione(s: dict, SP=None) -> str:
    ""

    if s.get("pannello") or s.get("nome"):
        return str(s.get("pannello") or s.get("nome"))
    if s.get("nome_a_vista"):
        return str(s["nome_a_vista"])
    if SP is not None:
        return SP.nome_sessione({"prima": s.get("prima"), "ultima": s.get("ultima")})
    return ""


def _testo(x) -> str:
    ""
    if isinstance(x, str):
        return x
    if isinstance(x, dict):
        for k in ("testo", "cosa", "rischio", "titolo", "nome", "domanda", "chi"):
            if isinstance(x.get(k), str) and x[k].strip():
                return x[k]
    return "" if x is None else str(x)





def _segmenti(t: dict, L: dict, W: dict) -> list[dict]:
    ""



    pc = t.get("percentuale") or {}


    da_mis = W.get("da_misurare") or "da misurare"
    if isinstance(pc.get("parti"), list) and (pc.get("misto") or pc.get("chiave") == "conto"):
        conta = {
            tp.get("nome"): tp.get("conta") for tp in pc.get("tappe") or [] if isinstance(tp, dict)
        }


        posto = {f.get("id"): i for i, f in enumerate(t.get("figli") or []) if isinstance(f, dict)}
        parti = sorted(
            enumerate(pc["parti"]),
            key=lambda x: (
                (1, posto.get(x[1].get("id"), len(posto)), x[0])
                if isinstance(x[1], dict) and x[1].get("tipo") == "figlio"
                else (0, x[0], 0)
            ),
        )
        out = []
        for _, p in parti:
            if not isinstance(p, dict):
                continue
            q = p.get("quota")
            q = max(0.0, min(1.0, float(q))) if isinstance(q, int | float) else 0.0
            peso = p.get("peso")
            titolo = f"{p.get('nome') or ''} · {round(q * 100)}%"
            if p.get("da_misurare"):
                tipo, titolo = "da_misurare", f"{p.get('nome') or ''} · {da_mis}"
            elif p.get("tipo") == "figlio":
                tipo = "figlio"
            elif p.get("tipo") == "misura":

                tipo = "prova" if p.get("da") == "conto del cruscotto" else "dichiarata"
            else:
                tipo = "prova" if conta.get(p.get("nome")) == "con prova" else "dichiarata"
            out.append(
                {
                    "peso": float(peso) if isinstance(peso, int | float) else 1.0,
                    "quota": q,
                    "tipo": tipo,
                    "esterna": False,
                    "titolo": titolo,
                }
            )
        return out
    if pc.get("chiave") == "programma" or (pc.get("chiave") == "da_misurare" and t.get("figli")):
        out = []
        pesi = pc.get("pesi_figli") or {}
        for f in t.get("figli") or []:
            if f.get("fuori"):
                continue
            q = (f.get("valore") or 0) / 100
            mis = f.get("valore") is None
            out.append(
                {
                    "peso": float(pesi.get(f.get("id")) or f.get("peso") or 1),
                    "quota": 0.0 if mis else max(0.0, min(1.0, q)),
                    "tipo": "da_misurare" if mis else "figlio",
                    "esterna": False,
                    "titolo": f"{f.get('nome') or ''} · {da_mis if mis else str(f.get('valore')) + '%'}",
                }
            )
        return out
    if pc.get("chiave") == "da_misurare":
        return [
            {"peso": 1.0, "quota": 0.0, "tipo": "da_misurare", "esterna": False, "titolo": da_mis}
        ]
    if pc.get("chiave") == "analisi":
        domande = (_valore(L.get("analisi")) or {}).get("domande") or []
        return [
            {
                "peso": 1.0,
                "quota": 1.0 if d.get("risposta") else 0.0,
                "tipo": "analisi",
                "esterna": False,
                "titolo": f"{d.get('domanda') or ''} · {W['analisi_si'] if d.get('risposta') else W['analisi_no']}",
            }
            for d in domande
            if isinstance(d, dict)
        ]
    out = []
    for tp in pc.get("tappe") or []:
        if not isinstance(tp, dict):
            continue
        q = tp.get("quota")
        q = float(q) if isinstance(q, int | float) else 0.0
        prova = tp.get("conta") == "con prova"
        out.append(
            {
                "peso": float(PESI.get(tp.get("peso"), 1)),
                "quota": max(0.0, min(1.0, q)),
                "tipo": "prova" if prova else "dichiarata",
                "esterna": bool(tp.get("esterna")),


                "titolo": str(tp.get("nome") or ""),
            }
        )
    return out


def _e_te(chi) -> bool:
    ""
    return str(chi or "").strip().lower() in ("te", "tu", "")


def _vista_attesa(
    SP, a: dict, W: dict, tipo: str, etichetta: str | None = None, testo=None
) -> dict:
    ""

    return {
        "tipo": tipo,
        "etichetta": etichetta or "",
        "testo": _pulisci(testo if testo is not None else a.get("che_cosa"), W),
        "quando": _f(W, "dal", quando=_quando(SP, a.get("dal"), W)) if a.get("dal") else None,
        "fonte": _pulisci(a.get("fonte"), W) or None,
        "nota": W["forse_nota"] if tipo == "forse" else None,
        "forse": tipo == "forse",
    }


def _dai_figli(t: dict, tutte: dict, visti=()) -> list[tuple[dict, dict]]:
    ""
    out = []
    for f in t.get("figli") or []:
        if not isinstance(f, dict) or f.get("fuori") or f.get("id") in visti:
            continue
        ft = tutte.get(f.get("id"))
        if not ft:
            continue
        p = (ft.get("attese") or {}).get("prima")
        if (
            (ft.get("stato") or {}).get("chiave") == "attesa"
            and isinstance(p, dict)
            and _e_te(p.get("chi"))
        ):
            out.append((ft, p))
        out += _dai_figli(ft, tutte, (*visti, t.get("id")))
    return out


def _testate_dentro(t: dict, tutte: dict, visti=()) -> list[dict]:
    ""

    out = []
    for f in t.get("figli") or []:
        if not isinstance(f, dict) or f.get("fuori") or f.get("id") in visti:
            continue
        ft = tutte.get(f.get("id"))
        if not ft:
            continue
        out.append(ft)
        out += _testate_dentro(ft, tutte, (*visti, t.get("id")))
    return out



NOMI_DENTRO = 3


def _figli_che_aspettano(dentro: list) -> list[dict]:
    ""
    visti, out = set(), []
    for ft, _ in dentro:
        k = ft.get("id") or id(ft)
        if k not in visti:
            visti.add(k)
            out.append(ft)
    return out


def _nomi_dentro(figli: list[dict], W: dict, virgolette: bool) -> str:
    ""
    nomi = [str(f.get("nome") or "") for f in figli[:NOMI_DENTRO]]
    if virgolette:

        nomi = [sb_forma.virgolette(x) for x in nomi]
    testo = ", ".join(x for x in nomi if x)
    resto = len(figli) - NOMI_DENTRO
    if resto > 0:
        testo += " " + _uno_o_piu(W, "dentro_altri", resto)
    return testo









RICHIESTA_CARATTERI = 125
_RX_DAL_REGISTRO = re.compile(r"^registro delle richieste\b")


_PAROLE_CHE_REGGONO = frozenset(
    "il lo la i gli le un uno una di a da in con su per tra fra del dello della dei degli delle al allo alla ai agli "
    "alle dal dallo dalla dai dagli dalle nel nello nella nei negli nelle sul sullo sulla sui sugli sulle col coi e ed o "
    "od ma se che come quando dove perché perche non mi ti ci si vi ne anche già gia più piu ogni tutto tutti tutta "
    "tutte quello quella quelli quelle questo questa questi queste suo sua suoi sue mio mia nostro nostra è e' poi "
    "ho hai ha abbiamo avete hanno sono sei siamo siete era erano sia vari varie vario varia alcuni alcune molti molte "
    "pochi poche diversi diverse altri altre altro altra qualche ciascun nessun certi certe tanti tante troppi "
    "uno due tre quattro cinque sei sette otto nove dieci venti trenta cento mille mezzo mezza".split()
)


def _parola_piena(p: str) -> bool:
    ""
    w = p.strip(' ,;:·…«»()"').lower()
    return (
        bool(w)
        and w not in _PAROLE_CHE_REGGONO
        and not w.endswith("'")
        and not any(c.isdigit() for c in w)
    )


def _richiesta_corta(v: dict, a: dict, W: dict) -> dict:
    ""



    if not _RX_DAL_REGISTRO.match(str(a.get("fonte") or "")):
        return v
    testo = v["testo"]
    if len(testo) <= RICHIESTA_CARATTERI:
        return v
    parole = testo[: RICHIESTA_CARATTERI + 1].rsplit(" ", 1)[0].split(" ")
    while len(parole) > 1 and not _parola_piena(parole[-1]):
        parole.pop()


    segni = dict.fromkeys(("«»", sb_forma.virgolette("")))
    corto = " ".join(parole).rstrip(" ,;:(·…" + "".join(s[0] for s in segni)) + "…"
    for s in segni:
        corto += s[1] * max(0, corto.count(s[0]) - corto.count(s[1]))
    corto += ")" * max(0, corto.count("(") - corto.count(")"))
    return dict(v, testo=corto, intero=testo)


def _attesa(SP, t: dict, W: dict, dentro: list | None = None) -> dict | None:
    a = t.get("attese") or {}
    p = a.get("prima")
    if isinstance(p, dict) and _e_te(p.get("chi")):
        return _richiesta_corta(_vista_attesa(SP, p, W, "te", W["aspetta_te"]), p, W)
    if dentro:



        figli = _figli_che_aspettano(dentro)
        n = len(figli)


        et = _f(W, "aspetta_dentro_un_progetto") if n == 1 else _f(W, "aspetta_dentro_n", n=n)



        piu_vecchia = min(
            dentro,
            key=lambda x: (
                not x[1].get("dal"),
                _ts(SP, x[1].get("dal")) if x[1].get("dal") else 0.0,
            ),
        )
        v = _vista_attesa(SP, piu_vecchia[1], W, "dentro", et, _nomi_dentro(figli, W, False))
        v["fonte"] = None
        v["progetti"] = [{"id": f.get("id"), "nome": f.get("nome") or ""} for f in figli]
        return v
    if isinstance(p, dict):
        return _richiesta_corta(
            _vista_attesa(SP, p, W, "altri", _f(W, "aspetta", chi=str(p.get("chi")).strip())), p, W
        )
    forse = a.get("forse_tue") or []
    if forse and isinstance(forse[0], dict):
        return _richiesta_corta(_vista_attesa(SP, forse[0], W, "forse", W["forse_te"]), forse[0], W)
    return None


def _chi(t: dict, W: dict, SP=None) -> dict:
    ""
    forti = [s for s in t.get("sessioni") or [] if s.get("forte")]
    vive = _senza_doppi([_nome_sessione(s, SP) for s in forti if s.get("viva")])
    chiuse = _senza_doppi([_nome_sessione(s, SP) for s in forti if not s.get("viva")])
    testo_chiuse = None
    if chiuse:
        testo_chiuse = ", ".join(chiuse[:SESSIONI_IN_TESTATA])
        if len(chiuse) > SESSIONI_IN_TESTATA:
            testo_chiuse += " " + _uno_o_piu(W, "chiuse_altre", len(chiuse) - SESSIONI_IN_TESTATA)
    passate = int(t.get("ci_sono_passate") or 0)
    return {
        "testo": ", ".join(vive[:SESSIONI_IN_TESTATA]) if vive else W["chi_nessuno"],
        "vive": bool(vive),
        "chiuse": testo_chiuse,
        "passate": _uno_o_piu(W, "passate", passate) if passate else None,
    }


def _senza_doppi(nomi: list[str]) -> list[str]:
    ""
    conti: dict[str, int] = {}
    for n in nomi:
        conti[n] = conti.get(n, 0) + 1
    return [n if c == 1 else f"{n} ({c})" for n, c in conti.items()]


def _link(t: dict, W: dict) -> list[dict]:
    ""

    out = []
    for x in t.get("link") or []:
        if not isinstance(x, dict):
            continue
        et = str(x.get("etichetta") or "")
        dove = str(x.get("dove") or "")
        web = dove.startswith(("http://", "https://"))
        cartella = dove.startswith(("/", "~/"))
        if et == "Sessione" or not (web or cartella):
            continue
        out.append(
            {
                "etichetta": W.get("link_" + et, et),
                "titolo": _pulisci(x.get("titolo"), W) or dove.rstrip("/").rsplit("/", 1)[-1],
                "dove": dove,
                "web": web,
                "cartella": cartella,
                "_ordine": 0 if et == "Pagina" else 1 if et == "Cartella" else 2,
            }
        )
    out.sort(key=lambda x: x["_ordine"])
    for x in out:
        del x["_ordine"]
    return out


def _rileggere(t: dict, W: dict) -> str | None:
    ""
    campi = [c for c in t.get("da_rileggere") or [] if isinstance(c, str)]
    if not campi:
        return None
    return _uno_o_piu(W, "rileggere", len(campi))


def _fase(t: dict, W: dict, fasi_it: list[str]) -> dict | None:
    v = _valore(t.get("fase"))
    if not isinstance(v, str) or not v.strip():
        return None
    k = fasi_it.index(v) if v in fasi_it else -1
    return {
        "passi": W["fasi"],
        "passi_corti": W["fasi_corte"],
        "indice": k,
        "parola": W["fasi"][k] if k >= 0 else v,
        "parola_corta": W["fasi_corte"][k] if k >= 0 else v,
        "da_rileggere": bool((t.get("fase") or {}).get("da_rileggere")),
    }


def _di_che_cosa(pc: dict, W: dict) -> str:
    ""


    s = pc.get("di_che_cosa") or ""
    n = pc.get("figli_da_misurare")
    if isinstance(n, int) and n > 0 and pc.get("chiave") != "da_misurare":
        s += " · " + _f(W, "fuori_da_misurare_uno" if n == 1 else "fuori_da_misurare", n=n)
    return s


def _riga_percentuale(pc: dict, W: dict) -> str:
    ""

    if pc.get("chiave") == "obiettivo":
        tappe = [x for x in pc.get("tappe") or [] if isinstance(x, dict)]
        fatte = sum(1 for x in tappe if isinstance(x.get("quota"), int | float) and x["quota"] >= 1)
        return _f(W, "tappe_fatte_uno" if fatte == 1 else "tappe_fatte_n", f=fatte, n=len(tappe))
    return pc.get("come") or ""


def _tipo(t: dict, W: dict) -> str:
    if t.get("padre"):
        return W["tipo_figlio"]
    v = _valore(t.get("tipo"))


    figli = [f for f in t.get("figli") or [] if isinstance(f, dict) and f.get("id")]
    if (t.get("percentuale") or {}).get("chiave") == "programma" or (v == "programma" and figli):
        return W["tipo_programma"]
    if v == "fronte":
        return W["tipo_fronte"]
    return W["tipo_progetto"]


def gesti_di(stato_s: str | None) -> list[str]:
    ""

    s = str(stato_s or "aperto")
    if s.startswith("chiuso:"):
        return ["riapri"]
    if s == "pausa":
        return ["riprendi", "chiudi"]
    return ["chiudi", "pausa"]


def _rif(pid, nome) -> dict | None:
    ""

    if not nome:
        return None
    return {"id": str(pid or ""), "nome": str(nome)}


def _parola_tipo(W: dict, tipo) -> str:
    ""
    t = str(tipo or "")
    return W.get("tipo_chiusura_" + t.replace("-", "_"), t)


def _adesso(t: dict, W: dict) -> dict | None:
    ""

    a = t.get("adesso") if isinstance(t.get("adesso"), dict) else {}
    v = a.get("valore")
    voci = v if isinstance(v, list) else ([v] if v else [])
    righe = []
    for x in voci:
        testo = _pulisci((x.get("cosa") or _testo(x)) if isinstance(x, dict) else _testo(x), W)
        if testo:
            chi = (
                _pulisci(_testo(x.get("chi")), W) if isinstance(x, dict) and x.get("chi") else None
            )

            if chi and _e_la_persona(chi):
                chi = W["tocca_a_te"]
            righe.append((testo, chi or None))
    if not righe:
        return None
    return {
        "testo": righe[0][0],
        "chi": righe[0][1],
        "altre": len(righe) - 1,
        "da_rileggere": bool(a.get("da_rileggere")),

        "tocca_a_te": bool(t.get("tocca_a_te")),

        "tocca_a_te_task": _task_tua(t),
    }


def _task_tua(t: dict) -> dict | None:
    ""

    x = t.get("tocca_a_te_task")
    return dict(x) if isinstance(x, dict) and x.get("id") else None


def _piega(s) -> str:
    ""
    t = unicodedata.normalize("NFD", str(s or ""))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.lower().split())


@functools.lru_cache(maxsize=1)
def _nomi_della_persona() -> frozenset:
    ""

    radice = os.path.dirname(QUI)
    if radice not in sys.path:
        sys.path.append(radice)
    try:

        import dati_propri  # noqa: PLC0415



        nomi = dati_propri.carica("sb_comandi_progetti", "NOMI_DELLA_PERSONA", [], facoltativa=True)

    except Exception:  # noqa: BLE001
        return frozenset()
    return frozenset(_piega(n) for n in nomi or () if isinstance(n, str) and n.strip())


def _e_la_persona(chi) -> bool:
    ""
    p = _piega(chi)
    return p in ("te", "tu", "you", "a te", "da te") or p in _nomi_della_persona()


def _misura(t: dict, W: dict, L: dict | None = None) -> dict | None:
    ""

    m = t.get("misura") if isinstance(t.get("misura"), dict) else {}
    su = m.get("su")
    if not isinstance(su, int | float) or isinstance(su, bool) or not su:
        return None
    fatti = m.get("fatti") if isinstance(m.get("fatti"), int | float) else 0
    letta = _valore((L or {}).get("misura")) if L else None
    unita = letta.get("unita") if isinstance(letta, dict) and m.get("da") == "letta" else None
    unita = _pulisci(unita, W) if isinstance(unita, str) else ""
    testo = (
        _f(W, "misura_testo_unita", f=int(fatti), n=int(su), unita=unita)
        if unita
        else _f(W, "misura_testo", f=int(fatti), n=int(su))
    )
    return {
        "fatti": int(fatti),
        "su": int(su),


        "da": W.get(_DA_MISURA.get(str(m.get("da") or ""), ""), None)
        or (_pulisci(m.get("da"), W) or None),
        "da_chiave": m.get("da"),
        "unita": unita or None,
        "testo": testo,
    }



_DA_MISURA = {"letta": "misura_da_letta", "conto del cruscotto": "misura_da_cruscotto"}


def _segnali(SP, ch: dict, W: dict) -> list[dict]:
    ""
    out = []
    for s in (ch or {}).get("segnali") or []:
        if not isinstance(s, dict):
            continue
        testo = _pulisci(s.get("segnale"), W)
        if testo:
            out.append(
                {
                    "testo": testo,
                    "tipo": s.get("tipo"),
                    "quando": _quando(SP, s.get("quando"), W),
                    "prova": _pulisci(_testo(s.get("prova")), W) or None,
                }
            )
    return out


def _proposta(p, W: dict) -> dict | None:
    ""


    if not isinstance(p, dict):
        return None
    sd = p.get("superato_da")
    out = {
        "tipo": p.get("tipo"),
        "letta": _pulisci(_testo(p.get("letta")), W) or None,
        "residuo": _pulisci(_testo(p.get("residuo")), W) or None,
        "superato_da": None,
        "superato_testo": None,
        "da_rileggere": bool(p.get("da_rileggere")),
    }
    if isinstance(sd, dict):
        if sd.get("id"):
            out["superato_da"] = _rif(sd["id"], sd.get("nome") or "")
        else:
            out["superato_testo"] = _pulisci(sd.get("nome") or sd.get("testo"), W) or None
    return out


def _data_detta(SP, v, W: dict) -> str | None:
    ""
    d = v.get("data") if isinstance(v, dict) else None
    return _quando(SP, d.get("iso") if isinstance(d, dict) else d, W) if d else None


def _chiusura_detta(SP, t: dict, nomi: dict, W: dict) -> dict | None:
    ""

    cd = t.get("chiusura_detta")
    if not isinstance(cd, dict) or not cd.get("valore"):
        return None
    dove = cd.get("in")
    return {
        "tipo": str(cd["valore"]),
        "parola": _parola_tipo(W, cd["valore"]),
        "prova": _pulisci(_testo(cd.get("prova")), W),
        "residuo": _pulisci(_testo(cd.get("residuo")), W),
        "in": _rif(dove, nomi.get(dove)) if dove in nomi else None,
        "quando": _data_detta(SP, cd, W),
        "spostati": cd.get("spostati") if isinstance(cd.get("spostati"), dict) else None,
    }



VOCI_IN_TESTATA = 3


def _vuoto(v) -> bool:
    return v is None or (isinstance(v, str | list | dict) and not v)


def _dagli_strati(S: dict | None, L: dict | None, campo: str) -> tuple:
    ""

    for strato, d in (("S", S), ("L", L)):
        c = (d or {}).get(campo)
        v = _valore(c) if isinstance(c, dict) else c
        if not _vuoto(v):
            return v, strato
    return None, None


def _proposto(v) -> bool:
    ""

    if isinstance(v, dict):
        return bool(v.get("proposto"))
    if isinstance(v, list) and v:
        return all(isinstance(x, dict) and x.get("proposto") for x in v)
    return False


def _breve(v, strato, W: dict, chiave_altre: str) -> dict | None:
    ""
    voci = v.get("criteri") if isinstance(v, dict) and "criteri" in v else v
    if isinstance(voci, str):
        voci = [voci]
    if not isinstance(voci, list):
        return None
    testi = [t for t in (_pulisci(_testo(x), W) for x in voci) if t]
    if not testi:
        return None
    resto = len(testi) - VOCI_IN_TESTATA
    return {
        "righe": testi[:VOCI_IN_TESTATA],

        "n": len(testi),
        "altre": _uno_o_piu(W, chiave_altre, resto) if resto > 0 else None,
        "strato": strato,
        "parole_tue": strato == "S",


        "proposto": strato == "L",
    }


def _frase(v, strato, W: dict) -> dict | None:
    ""

    testo = _pulisci(_testo(v), W)
    if not testo:
        return None
    return {
        "testo": testo,
        "strato": strato,
        "parole_tue": strato == "S",
        "proposto": strato == "L",
    }


def _carta_corta(t: dict, L: dict | None, S: dict | None, W: dict) -> dict:
    ""


    L = L if isinstance(L, dict) else (t.get("L") or {})
    S = S if isinstance(S, dict) else (t.get("S") or {})
    ob = _frase(*_dagli_strati(S, L, "obiettivo"), W)
    return {
        "scopo": _frase(*_dagli_strati(S, L, "scopo"), W),
        "obiettivo": ob
        or {
            "testo": W["obiettivo_manca"],
            "strato": None,
            "parole_tue": False,
            "proposto": False,
            "manca": True,
        },
        "esce": _breve(*_dagli_strati(S, L, "output_atteso"), W, "esce_altre"),
        "chiuso": _breve(*_dagli_strati(S, L, "quando_chiuso"), W, "chiuso_altri"),
    }


def testata(
    SP,
    t: dict,
    L: dict,
    area: str,
    nomi: dict,
    W: dict,
    fasi_it: list[str],
    dentro: list | None = None,
    task: dict | None = None,
    nascoste: frozenset | set = frozenset(),
    forti: list | tuple | set = (),
    S: dict | None = None,
    vista: dict | None = None,
) -> dict:
    ""





    st = t.get("stato") or {}
    pc = t.get("percentuale") or {}
    dsa = t.get("dove_si_arriva") or {}
    meta = [_tipo(t, W), area]
    if t.get("padre") and t["padre"] in nomi:
        meta.append(_f(W, "dentro", nome=nomi[t["padre"]]))

    if t.get("fuori_campione"):
        meta.append(W["fuori_dall_elenco"])
    a = t.get("attese") or {}
    attesa = _attesa(SP, t, W, dentro)



    altre = int(a.get("altre") or 0) + (
        0 if attesa and attesa["tipo"] == "dentro" else len(dentro or [])
    )
    hr = [x for x in a.get("hai_risposto") or [] if isinstance(x, dict)]
    pr = [x for x in a.get("proposte_aperte") or [] if isinstance(x, dict)]
    uc = t.get("ultima_cosa") or {}
    ch = t.get("chiusura_proposta") or {}
    seg = (ch.get("segnali") or [{}])[0] if isinstance(ch, dict) else {}
    link = _link(t, W)
    nota_perc = None
    if (
        pc.get("chiave") not in ("programma", "analisi")
        and not pc.get("con_prova")
        and pc.get("dichiarate")
    ):
        nota_perc = W["tappe_dichiarate"]
    ss = t.get("stato_s") or "aperto"
    cpd = st.get("ci_e_passata_dopo")
    vista = vista or {}
    cm = vista.get("cammino") if isinstance(vista.get("cammino"), dict) else None
    return {
        "meta": " · ".join(x for x in meta if x),
        "nome": t.get("nome") or "",



        "codice": vista.get("codice"),
        "cammino": cm,
        "prossima_tappa": _f(W, "prossima_tappa", nome=cm["prossima"]["nome"])
        if cm and isinstance(cm.get("prossima"), dict) and cm["prossima"].get("nome")
        else None,
        "movimento": vista.get("movimento"),
        "grandezza": vista.get("grandezza"),
        "autonomia": vista.get("autonomia"),
        "riparte_con": vista.get("riparte_con"),
        "situazioni": vista.get("situazioni") or [],

        "stato_s": ss,
        "gesti": gesti_di(ss),

        "priorita": _priorita_a_vista(SP, t.get("priorita"), W, chiuso=ss.startswith("chiuso:")),

        "padre": _rif(t["padre"], nomi.get(t["padre"])) if t.get("padre") in nomi else None,
        "adesso": _adesso(t, W),
        "misura": _misura(t, W, L),

        "fuori_campione": bool(t.get("fuori_campione")),


        "sessioni_forti": _sessioni_forti(SP, t, forti, nascoste),
        "chiusura_detta": _chiusura_detta(SP, t, nomi, W),

        "chiusura_rifiutata": {"quando": _data_detta(SP, t["chiusura_rifiutata"], W)}
        if isinstance(t.get("chiusura_rifiutata"), dict)
        else None,
        "task": {"aperte": task["conti"]["aperte"], "per_tipo": task.get("per_tipo") or {}}
        if isinstance(task, dict)
        else None,
        "dove": {
            "testo": dsa.get("testo") or dsa.get("nota") or "",
            "parole_tue": bool(dsa.get("parole_della_persona")),
            "manca": not dsa.get("testo"),
            "da_rileggere": bool(dsa.get("da_rileggere")),
        },

        **_carta_corta(t, L, S, W),
        "fase": _fase(t, W, fasi_it),
        "alla_scoperta": _valore(t.get("modo")) == "alla scoperta",
        "stato": {
            "chiave": st.get("chiave") or "non_so",
            "parola": st.get("parola") or "",


            "dal": _f(W, "dal", quando=_quando(SP, st.get("dal"), W))
            if st.get("dal") and st.get("chiave") != "fermo"
            else None,
            "perche": st.get("perche"),

            "su_chi": vista.get("su_chi"),

            "ci_e_passata_dopo": {
                "frase": _pulisci(cpd.get("frase"), W),
                "quando": _quando(SP, cpd.get("quando"), W),
            }
            if isinstance(cpd, dict) and cpd.get("frase") and cpd.get("sessione") not in nascoste
            else None,
        },
        "attesa": attesa,
        "altre": _uno_o_piu(W, "altre", altre) if altre > 0 else None,
        "hai_risposto": _f(
            W,
            "hai_risposto",
            quando=_quando(SP, hr[0].get("hai_risposto_il") or hr[0].get("dal"), W),
        )
        if hr
        else None,
        "proposta": _pulisci(pr[0].get("che_cosa"), W) if pr else None,
        "ultima": {"testo": _pulisci(uc.get("cosa"), W), "quando": _quando(SP, uc.get("quando"), W)}
        if uc.get("cosa")
        else None,
        "chi": _chi(t, W, SP),
        "percentuale": {
            "valore": pc.get("valore"),
            "di_che_cosa": _di_che_cosa(pc, W),
            "come": _riga_percentuale(pc, W),

            "analisi": pc.get("analisi") if pc.get("chiave") != "analisi" else None,
            "nota": nota_perc,
            "segmenti": _segmenti(t, L, W),

            "solo_con_prova": round(pc["solo_con_prova"])
            if isinstance(pc.get("solo_con_prova"), int | float)
            else None,

            "da_misurare": pc.get("chiave") == "da_misurare",
            "parola": W.get("da_misurare") if pc.get("chiave") == "da_misurare" else None,



            "in_corso": _f(
                W,
                "tappe_in_corso_uno" if pc.get("in_corso") == 1 else "tappe_in_corso",
                n=pc["in_corso"],
            )
            if pc.get("in_corso")
            else None,
        },
        "link": link[:LINK_IN_TESTATA],
        "link_altri": _uno_o_piu(W, "link_altri", len(link) - LINK_IN_TESTATA)
        if len(link) > LINK_IN_TESTATA
        else None,
        "rileggere": _rileggere(t, W),

        "chiusura": {
            "titolo": W["chiusura"],
            "testo": _pulisci(seg.get("segnale"), W),
            "nota": W["chiusura_vale"],

            "segnali": _segnali(SP, ch, W),
            "proposta": _proposta(ch.get("proposta"), W),
        }
        if ch
        else None,
    }


def _corto_di(v, chiavi: tuple) -> dict | None:
    ""
    return {k: v.get(k) for k in chiavi} if isinstance(v, dict) else None


def _riga(SP, t: dict, testa: dict, W: dict) -> dict:
    ""
    at = testa["attesa"]
    tipo_at = (at or {}).get("tipo")
    if tipo_at == "te" and testa["stato"]["chiave"] == "attesa":

        dettaglio, tipo = at["testo"], "attesa"
    elif tipo_at == "dentro":


        figli = at.get("progetti") or []
        dettaglio, tipo = (
            _f(W, "dentro_riga", nome=figli[0]["nome"])
            if len(figli) == 1
            else _f(W, "dentro_riga_tanti", nomi=_nomi_dentro(figli, W, True)),
            "dentro",
        )
    elif at:
        dettaglio, tipo = f"{at['etichetta']} · {at['testo']}", tipo_at or "forse"
    elif testa["ultima"]:
        u = testa["ultima"]
        dettaglio, tipo = " · ".join(x for x in (u["testo"], u["quando"]) if x), "ultima"
    else:
        dettaglio, tipo = "", ""
    figli = [f for f in t.get("figli") or [] if not f.get("fuori")]
    pc = testa["percentuale"]
    return {
        "id": t["id"],
        "vecchio_id": t.get("vecchio_id"),
        "nome": t.get("nome") or "",
        "nome_tuo": bool(t.get("nome_della_persona")),
        "stato": testa["stato"]["chiave"],
        "stato_parola": testa["stato"]["parola"],
        "stato_dal": testa["stato"]["dal"],

        "aspetta_te": testa["stato"]["chiave"] == "attesa" or tipo == "dentro",



        "tocca_a_te": bool(t.get("tocca_a_te")),
        "tocca_a_te_task": _task_tua(t),
        "dettaglio": dettaglio,
        "dettaglio_tipo": tipo,
        "percentuale": pc["valore"],


        "da_misurare": bool(pc.get("da_misurare")),
        "di_che_cosa": W.get("da_misurare_sotto") if pc.get("da_misurare") else pc["di_che_cosa"],
        "segmenti": pc["segmenti"],


        "in_corso": pc.get("in_corso"),
        "fase": (testa["fase"] or {}).get("parola_corta"),
        "chip": _uno_o_piu(W, "programma", len(figli)) if figli and not t.get("padre") else None,

        "stato_s": testa["stato_s"],
        "gesti": testa["gesti"],
        "adesso": testa["adesso"],
        "task_aperte": (testa["task"] or {}).get("aperte"),
        "padre": testa["padre"],


        "codice": testa.get("codice"),
        "movimento": _corto_di(
            testa.get("movimento"), ("finestra", "parola", "da_ore", "aiuto", "tipo")
        ),
        "su_chi": _corto_di(testa["stato"].get("su_chi"), ("chi", "parola", "dal", "giorni")),
        "grandezza": {
            k: (testa.get("grandezza") or {}).get(k) for k in ("punti", "taglia", "taglia_parola")
        }
        if testa.get("grandezza")
        else None,
        "prossima_tappa": testa.get("prossima_tappa"),
        "riparte_con": testa.get("riparte_con"),
        "situazioni": testa.get("situazioni") or [],
        "testata": testa,
    }







FOTO_SECONDI = 120
FOTO_FILE = "fotografia-v1.pickle"

_ULTIMA_LETTURA = {"riusata": False}


def _cartella_task() -> str:
    ""

    A = sys.modules.get("sb_attivita")
    if A is not None and getattr(A, "CARTELLA", None):
        return str(A.CARTELLA)
    return os.environ.get("SB_ATTIVITA_DIR") or os.path.join(
        os.path.expanduser("~"), ".sbk-data", "attivita"
    )


def _chiave_foto(SP) -> str | None:
    ""


    try:
        st = os.stat(SP._file())
    except OSError:
        return None
    parti = [f"registro {st.st_size}:{st.st_mtime_ns}"]
    cache = os.path.join(SP.cartella_dati(), "cache")
    for f in [
        os.path.join(SP.cartella_dati(), "impostazioni.json"),
        os.path.abspath(__file__),
        *sorted(glob.glob(os.path.join(QUI, "sb_progetti*.py"))),


        os.path.join(_cartella_task(), "eventi.jsonl"),

        *sorted(glob.glob(os.path.join(cache, "gh-v2-*.json"))),
        os.path.join(cache, "prove-gh-v1.json"),
    ]:
        with contextlib.suppress(OSError):
            s = os.stat(f)
            parti.append(f"{f} {s.st_size}:{s.st_mtime_ns}")
    for k in sorted(os.environ):
        if k.startswith(("SB_PROGETTI_", "SB_PAGINE", "SB_ATTIVITA", "SB_LINGUA")) or k == "TZ":
            parti.append(f"{k}={os.environ[k]}")
    return hashlib.sha256("\n".join(parti).encode("utf-8")).hexdigest()


def _foto_file(SP) -> str:
    return os.path.join(SP.cartella_dati(), "cache", FOTO_FILE)


def _foto_accesa() -> bool:
    return os.environ.get("SB_PROGETTI_FOTO", "1") != "0"


def _foto_leggi(SP, chiave: str | None):
    ""

    if not chiave or not _foto_accesa():
        return None
    try:
        with open(_foto_file(SP), "rb") as fh:

            d = pickle.load(fh)  # noqa: S301

    except Exception:  # noqa: BLE001
        return None
    if not isinstance(d, dict) or d.get("chiave") != chiave:
        return None
    eta = time.time() - float(d.get("letta_alle") or 0)
    if eta < -5 or eta > FOTO_SECONDI:
        return None
    return d.get("dati")


def _foto_scrivi(SP, chiave: str | None, letta_alle: float, dati) -> None:
    ""
    if not chiave or not _foto_accesa():
        return
    f = _foto_file(SP)
    tmp = f"{f}.{os.getpid()}.tmp"
    try:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(tmp, "wb") as fh:
            pickle.dump(
                {"chiave": chiave, "letta_alle": letta_alle, "dati": dati},
                fh,
                protocol=pickle.HIGHEST_PROTOCOL,
            )
        os.replace(tmp, f)
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(
            F(
                f"progetti: fotografia non scritta: {type(e).__name__}\n",
                f"projects: snapshot not written: {type(e).__name__}\n",
            )
        )
        with contextlib.suppress(OSError):
            os.unlink(tmp)


@contextlib.contextmanager
def _una_lettura(SP, riusa: bool = False):
    ""






    inizio = time.time()
    chiave = _chiave_foto(SP)
    dati = _foto_leggi(SP, chiave) if riusa else None
    _ULTIMA_LETTURA["riusata"] = dati is not None
    if dati is None:
        dati = SP.leggi()
        _foto_scrivi(SP, chiave, inizio, dati)
    prima = SP.leggi
    SP.leggi = lambda: dati
    try:
        yield dati[0]
    finally:
        SP.leggi = prima


def _aree_dei_moduli(SP) -> list:
    ""
    mods, _guasti = SP._moduli()
    out = []
    for m in mods:
        if callable(getattr(m, "area", None)):




            if callable(getattr(m, "area_detta", None)):
                m.area.detta = m.area_detta
            out.append(m.area)
    return out


def _area(pid: str, t: dict, P: dict, funzioni: list, W: dict, visti=()) -> dict:
    ""
    p = P.get(pid) or {}
    padre = p.get("padre")
    if padre and padre in P and padre not in visti:
        return _area(padre, None, P, funzioni, W, (*visti, pid))
    detta = _valore((p.get("S") or {}).get("area"))
    if isinstance(detta, str) and detta.strip():
        for fai in funzioni:
            del_modulo = getattr(fai, "detta", None)
            try:
                a = del_modulo(detta) if callable(del_modulo) else None

            except Exception:  # noqa: BLE001
                a = None
            if isinstance(a, dict) and a.get("nome"):
                return {"nome": str(a["nome"]), "ordine": int(a.get("ordine") or 0)}
        return {"nome": detta.strip(), "ordine": -1}
    if t is not None:
        for fai in funzioni:
            try:
                a = fai(t)

            except Exception:  # noqa: BLE001
                a = None
            if isinstance(a, dict) and a.get("nome"):
                return {"nome": str(a["nome"]), "ordine": int(a.get("ordine") or 0)}
    return {"nome": W["area_altri"], "ordine": 10_000}


def _senza_figli_riservati(SP, P: dict, t: dict) -> dict:
    ""

    figli = t.get("figli") or []
    tenuti = [
        f
        for f in figli
        if not (isinstance(f, dict) and f.get("id") in P and SP._riservato_su(P, f["id"]))
    ]
    return t if len(tenuti) == len(figli) else dict(t, figli=tenuti)


def _sessioni_forti(SP, t: dict, forti, nascoste) -> list[dict]:
    ""


    nomi = {
        s.get("sessione"): _nome_sessione(s, SP) or None
        for s in t.get("sessioni") or []
        if isinstance(s, dict) and s.get("sessione")
    }
    out = []
    for k in sorted(k for k in forti if isinstance(k, str) and k.startswith("sessione:")):
        sid = k.split(":", 1)[1]
        if sid in nascoste:
            continue
        out.append({"chiave": k, "nome": nomi.get(sid)})
    return out


def _sessioni_riservate(SP, P: dict) -> set:
    ""

    return {
        k.split(":", 1)[1]
        for pid, p in P.items()
        if SP._riservato_su(P, pid)
        for k in p.get("chiavi") or []
        if isinstance(k, str) and k.startswith("sessione:")
    }




_DALLE_FONTI = (
    "attesa",
    "altre",
    "hai_risposto",
    "proposta",
    "ultima",
    "adesso",
    "rileggere",
    "chiusura",
    "link_altri",
)


def _riga_riservata(riga: dict, W: dict) -> dict:
    ""



    t = riga["testata"]
    for k in _DALLE_FONTI:
        t[k] = None


    for k in ("scopo", "obiettivo", "esce", "chiuso"):
        t[k] = None
    t["link"] = []

    t["sessioni_forti"] = [dict(s, nome=None) for s in t.get("sessioni_forti") or []]
    t["stato"] = dict(t["stato"], perche=None, ci_e_passata_dopo=None)

    pr = t.get("priorita")
    if isinstance(pr, dict):
        pd = pr.get("proposta_diversa")
        t["priorita"] = dict(
            pr,
            perche=None,
            fatto=None,
            proposta_diversa=dict(pd, perche=None, fatto=None) if isinstance(pd, dict) else None,
        )
    if isinstance(riga.get("scadenza_vicina"), dict):
        riga["scadenza_vicina"] = dict(riga["scadenza_vicina"], cosa=None)
    t["chi"] = {"testo": W["riservato_dettagli"], "vive": False, "chiuse": None, "passate": None}
    riga.update(
        dettaglio=W["riservato_dettagli"],
        dettaglio_tipo="",
        adesso=None,
        tocca_a_te=False,
        tocca_a_te_task=None,


        area=None,
        p0_dentro=None,
    )
    riga["figli"] = [_riga_riservata(f, W) for f in riga.get("figli") or []] or None
    if riga["figli"] is None:
        del riga["figli"]
    return riga


def _righe_di(
    SP,
    insieme: dict,
    P: dict,
    funzioni: list,
    W: dict,
    fasi_it,
    task,
    nascoste=frozenset(),
    chiavi: dict | None = None,
    senza_p0_dentro: bool = False,
) -> list:
    ""










    k_ord = _chiavi_ordine(SP, insieme, P, task, W)
    if senza_p0_dentro:
        for b in k_ord.values():
            b["p0_dentro"] = None
            if not b["chiuso"]:
                b["ordine"] = b["livello"] if b["livello"] is not None else SENZA_PRIORITA
    if chiavi is not None:
        chiavi.update(k_ord)
    insieme = {
        pid: dict(t, figli=_in_ordine(t["figli"], k_ord, _id_figlio))
        if isinstance(t.get("figli"), list) and t["figli"]
        else t
        for pid, t in insieme.items()
    }
    nomi = {pid: t.get("nome") or "" for pid, t in insieme.items()}
    cima = [pid for pid, t in insieme.items() if not t.get("padre") or t["padre"] not in insieme]
    aree_cima = {pid: _area(pid, insieme[pid], P, funzioni, W) for pid in cima}

    def area_di(pid):
        visti = {pid}
        while pid not in aree_cima and insieme[pid].get("padre") in insieme:
            pid = insieme[pid]["padre"]
            if pid in visti:
                break
            visti.add(pid)
        return aree_cima.get(pid) or {"nome": W["area_altri"], "ordine": 10_000}

    testate = {}
    SV = _vista_mod()
    tagli = _tagli(SV, list(insieme.values())) if SV else None
    for pid, t in insieme.items():
        L = (P.get(pid) or {}).get("L") or {}
        vista = _vista_di(
            SP,
            t,
            W,
            task=task.get(pid) if isinstance(task, dict) else None,
            P=P,
            tagli=tagli,
            dentro=_testate_dentro(t, insieme),
        )
        if pid in k_ord:

            k_ord[pid]["riparte"] = vista.get("riparte_con")
        testate[pid] = testata(
            SP,
            t,
            L,
            area_di(pid)["nome"],
            nomi,
            W,
            fasi_it,
            _dai_figli(t, insieme),
            task=task.get(pid) if isinstance(task, dict) else None,
            nascoste=nascoste,
            forti=(P.get(pid) or {}).get("forti") or (),
            S=(P.get(pid) or {}).get("S") or {},
            vista=vista,
        )

    def riga_di(pid, visti):
        r = _riga(SP, insieme[pid], testate[pid], W)


        r["testata"] = dict(
            {k: v for k, v in r["testata"].items() if k not in VISTA_SOLO_SCHEDA},
            grandezza=_corto_di(
                r["testata"].get("grandezza"),
                ("punti", "tappe", "figli", "task", "taglia", "taglia_parola"),
            ),
            percentuale={k: v for k, v in r["testata"]["percentuale"].items() if k != "segmenti"},
        )
        _campi_d_ordine(r, k_ord.get(pid), area_di(pid)["nome"])
        dentro = [
            f["id"]
            for f in insieme[pid].get("figli") or []
            if isinstance(f, dict) and f.get("id") in insieme and f["id"] not in visti
        ]
        if dentro:
            r["figli"] = [riga_di(f, visti | {f}) for f in dentro]
            _metti_in_ordine(r["figli"], k_ord)
        return r

    return [(riga_di(pid, {pid}), aree_cima[pid]) for pid in cima]


_RX_SOLO_GIORNO = re.compile(r"\d{4}-\d{2}-\d{2}")


def _quando_detto(SP, v, W: dict) -> str | None:
    ""

    s = v.get("iso") if isinstance(v, dict) else v
    if isinstance(s, str) and _RX_SOLO_GIORNO.fullmatch(s.strip()):
        return _giorno_corto(s.strip(), W)
    return _quando(SP, v, W)


def _priorita_a_vista(SP, pr, W: dict, chiuso: bool = False) -> dict | None:
    ""




    if chiuso or not isinstance(pr, dict) or pr.get("livello") not in (0, 1, 2, 3):
        return None
    n = pr["livello"]
    tua = pr.get("strato") == "S"
    quando = pr.get("detta_il") if tua else pr.get("letto_il")
    pd = pr.get("proposta_diversa")
    diversa = None
    if isinstance(pd, dict) and pd.get("livello") in (0, 1, 2, 3):
        diversa = {
            "livello": pd["livello"],
            "nome": f"P{pd['livello']}",
            "parola": W[f"priorita_parola_{pd['livello']}"],
            "perche": _pulisci(pd.get("perche"), W) or None,
            "fatto": _pulisci(pd.get("fatto"), W) or None,
            "quando": _quando_detto(SP, pd.get("letto_il"), W),
        }
    return {
        "livello": n,
        "nome": f"P{n}",
        "parola": W[f"priorita_parola_{n}"],
        "voce": W[f"priorita_progetto_{n}"],
        "strato": "S" if tua else "L",
        "tua": tua,
        "proposta": not tua,
        "perche": None if tua else (_pulisci(pr.get("perche"), W) or None),
        "fatto": None if tua else (_pulisci(pr.get("fatto"), W) or None),
        "quando": _quando_detto(SP, quando, W) if quando else None,
        "da_rileggere": bool(pr.get("da_rileggere")),
        "proposta_diversa": diversa,
    }





ORDINI = (
    "priorita",
    "tocca",

    "una_risposta",
    "scadenza",
    "ultima",
    "avanzamento_meno",
    "avanzamento_piu",
    "nome",
)
ORDINE_DI_PARTENZA = "priorita"



def _RIPARTE_DAL(rc) -> float:  # noqa: N802
    ""
    if not isinstance(rc, dict) or not rc.get("dal"):
        return float("inf")
    try:
        d = _motore()._dt(rc["dal"])
        return d.timestamp() if d is not None else float("inf")
    except Exception:  # noqa: BLE001
        return float("inf")



SENZA_PRIORITA = 4


def _ordini(W: dict) -> list[dict]:
    ""
    return [{"id": o, "nome": W[f"ordine_{o}"], "aiuto": W[f"ordine_{o}_aiuto"]} for o in ORDINI]


def _giorno_locale(SP, v) -> str | None:
    ""
    d = SP._dt(v.get("iso") if isinstance(v, dict) else v)
    return d.astimezone(SP._fuso()).date().isoformat() if d is not None else None


def _giorno_corto(giorno: str, W: dict) -> str:
    ""
    try:
        a, m, g = (int(x) for x in giorno[:10].split("-"))
    except ValueError:
        return giorno
    return f"{g} {W['mesi'][m - 1]}" if 1 <= m <= 12 else giorno


def _scadenze(
    SP, p: dict, aperte: list, oggi: str, W: dict
) -> tuple[dict | None, int | None, str | None]:
    ""



    cand = []
    scadute = 0
    for x in aperte:
        g = str(x.get("scadenza_iso") or "")[:10]
        if not g:
            continue
        if g < oggi:
            scadute += 1
        else:
            cand.append((g, None if x.get("personale") else (x.get("titolo") or None), "task"))
    sc, _strato = _dagli_strati(p.get("S"), p.get("L"), "scadenze")
    for d in sc if isinstance(sc, list) else []:
        if not isinstance(d, dict) or d.get("tipo") != "scadenza":
            continue
        g = _giorno_locale(SP, d.get("data"))
        if g and g >= oggi:
            cand.append((g, _pulisci(d.get("cosa"), W) or None, "progetto"))
    if not cand:
        return None, scadute, None
    g, cosa, da = min(cand, key=lambda x: (x[0], x[2] != "progetto"))
    return {"giorno": g, "testo": _giorno_corto(g, W), "cosa": cosa, "da": da}, scadute, g



MOSSA_TI_ASPETTA, MOSSA_TOCCA, MOSSA_NESSUNA = 0, 1, 2


def _mossa_tua(t: dict, dentro: list) -> int:
    ""



    st = (t.get("stato") or {}).get("chiave")
    p = (t.get("attese") or {}).get("prima")
    te = isinstance(p, dict) and _e_te(p.get("chi"))
    if st == "attesa" or (bool(dentro) and not te):
        return MOSSA_TI_ASPETTA
    return MOSSA_TOCCA if t.get("tocca_a_te") else MOSSA_NESSUNA


def _testo_p0_dentro(task: int, progetti: list, W: dict) -> str:
    if progetti:
        if len(progetti) == 1:
            return _f(W, "priorita_progetto_p0_dentro", nome=progetti[0]["nome"])
        return _f(W, "priorita_progetto_p0_dentro_tanti", n=len(progetti))
    if task == 1:
        return W["priorita_progetto_p0_task_una"]
    return _f(W, "priorita_progetto_p0_task_n", n=task)


def _chiavi_ordine(SP, insieme: dict, P: dict, task, W: dict) -> dict:
    ""




    oggi = SP.adesso().astimezone(SP._fuso()).date().isoformat()
    base: dict[str, dict] = {}
    for pid, t in insieme.items():
        ss = str(t.get("stato_s") or "aperto")
        chiuso = ss.startswith("chiuso:")
        pr = t.get("priorita") if isinstance(t.get("priorita"), dict) else None
        livello = pr.get("livello") if pr and not chiuso else None
        livello = livello if livello in (0, 1, 2, 3) else None
        tk = task.get(pid) if isinstance(task, dict) else None
        aperte = [x for x in (tk or {}).get("aperte") or [] if isinstance(x, dict)]
        vicina, scadute, giorno = _scadenze(SP, P.get(pid) or {}, aperte, oggi, W)
        d = SP._dt((t.get("ultima_cosa") or {}).get("quando"))
        pc = (t.get("percentuale") or {}).get("valore")
        base[pid] = {
            "livello": livello,
            "chiuso": chiuso,
            "pausa": ss == "pausa",
            "p0_task": 0 if chiuso else sum(1 for x in aperte if x.get("priorita") == "P0"),
            "vicina": vicina,
            "scadute": scadute if tk is not None else None,
            "scad": giorno,
            "mossa": _mossa_tua(t, _dai_figli(t, insieme)),
            "ultima": d.timestamp() if d is not None else None,
            "perc": float(pc) if isinstance(pc, int | float) and not isinstance(pc, bool) else None,
            "nome": _piega(t.get("nome")),
        }

    def ordine_di(pid, visti):
        b = base[pid]
        if "ordine" in b:
            return b["ordine"]
        figli0 = []
        for f in insieme[pid].get("figli") or []:
            fid = f.get("id") if isinstance(f, dict) else None
            if fid not in base or fid in visti:
                continue
            fb = base[fid]
            if fb["chiuso"] or fb["pausa"]:
                continue
            if ordine_di(fid, visti | {fid}) == 0:
                figli0.append({"id": fid, "nome": insieme[fid].get("nome") or ""})
        p0 = None
        if not b["chiuso"] and (b["p0_task"] or figli0):
            p0 = {
                "task": b["p0_task"],
                "progetti": figli0,
                "testo": _testo_p0_dentro(b["p0_task"], figli0, W),
            }
        b["p0_dentro"] = p0
        if b["chiuso"]:
            b["ordine"] = SENZA_PRIORITA
        elif b["livello"] == 0 or p0:
            b["ordine"] = 0
        else:
            b["ordine"] = b["livello"] if b["livello"] is not None else SENZA_PRIORITA
        return b["ordine"]

    for pid in base:
        ordine_di(pid, {pid})
    return base


def _chiave(ordine: str, k: dict, pid: str) -> tuple:
    ""



    sc = (k["scad"] is None, k["scad"] or "")
    ul = (k["ultima"] is None, -(k["ultima"] or 0.0))


    fondo = (k.get("chiuso", False), k["pausa"])
    if ordine == "tocca":
        return (*fondo, k["mossa"], k["ordine"], *sc, *ul, k["nome"], pid)
    if ordine == "una_risposta":
        rc = k.get("riparte")
        d = _RIPARTE_DAL(rc)
        return (*fondo, rc is None, d, k["mossa"], k["ordine"], k["nome"], pid)
    if ordine == "scadenza":
        return (*fondo, *sc, k["ordine"], k["nome"], pid)
    if ordine == "ultima":
        return (*fondo, *ul, k["nome"], pid)
    if ordine == "avanzamento_meno":
        return (*fondo, k["perc"] is None, k["perc"] or 0.0, k["ordine"], k["nome"], pid)
    if ordine == "avanzamento_piu":
        return (*fondo, k["perc"] is None, -(k["perc"] or 0.0), k["ordine"], k["nome"], pid)
    if ordine == "nome":
        return (k["nome"], pid)
    return (*fondo, k["ordine"], k["mossa"], *sc, *ul, k["nome"], pid)


def _in_ordine(voci: list, chiavi: dict, id_di, ordine: str = ORDINE_DI_PARTENZA) -> list:
    ""
    return [
        v
        for _, v in sorted(
            enumerate(voci),
            key=lambda x: (
                (0, _chiave(ordine, chiavi[id_di(x[1])], id_di(x[1])))
                if id_di(x[1]) in chiavi
                else (1, x[0])
            ),
        )
    ]


def _id_figlio(f) -> str | None:
    return f.get("id") if isinstance(f, dict) else None


def _nome_priorita(livello) -> str | None:
    ""
    return f"P{livello}" if livello in (0, 1, 2, 3) else None


def _discendenti(t: dict, tutte: dict) -> list[str]:
    ""
    out: list[str] = []
    visti = {t.get("id")}
    pila = list(t.get("figli") or [])
    while pila:
        fid = _id_figlio(pila.pop(0))
        if fid in tutte and fid not in visti:
            visti.add(fid)
            out.append(fid)
            pila += tutte[fid].get("figli") or []
    return out


def _metti_in_ordine(righe: list[dict], chiavi: dict) -> None:
    ""


    _posti(righe, chiavi, "posti")
    righe.sort(key=lambda r: r["posti"][ORDINE_DI_PARTENZA])


def _posti(righe: list[dict], chiavi: dict, campo: str) -> None:
    ""
    for o in ORDINI:
        for i, r in enumerate(_in_ordine(righe, chiavi, lambda x: x["id"], o)):
            r.setdefault(campo, {})[o] = i


def _posti_lista(aree: list[dict], chiavi: dict) -> None:
    ""



    _posti([r for a in aree for r in a["progetti"]], chiavi, "posti_lista")


def _campi_d_ordine(riga: dict, k: dict | None, area: str) -> None:
    ""
    k = k or {}
    riga.update(
        priorita_ordine=k.get("ordine", SENZA_PRIORITA),
        p0_dentro=k.get("p0_dentro"),
        scadenza_vicina=k.get("vicina"),
        task_scadute=k.get("scadute"),
        area=area,
    )


def _tutte_le_righe(righe: list[dict]) -> int:
    ""
    pila, n = list(righe), 0
    while pila:
        x = pila.pop()
        n += 1
        pila += x.get("figli") or []
    return n


def _conta_gruppo(righe: list[dict], W: dict, solo_aperti: bool = False) -> str:
    ""




    tutti = _aperte([{"progetti": righe}]) if solo_aperti else _tutte_le_righe(righe)
    dentro = tutti - len(righe)
    if dentro:
        chiave = "progetti_dentro_uno" if dentro == 1 else "progetti_dentro_n"
        conta = _f(W, chiave, n=tutti, d=dentro)
    else:
        conta = _uno_o_piu(W, "progetti", tutti)
    asp = sum(1 for x in righe if x["aspetta_te"])
    if asp:
        conta += ", " + _f(W, "aspetta_te_uno" if asp == 1 else "aspettano_te_n", n=asp)
    return conta


def _gruppo(nome: str, righe: list[dict], W: dict, chiavi: dict) -> dict | None:
    ""

    if not righe:
        return None
    _metti_in_ordine(righe, chiavi)
    return {"nome": nome, "conta": _conta_gruppo(righe, W), "progetti": righe}


def elenco() -> dict:
    SP = _motore()
    W = _parole()
    with _una_lettura(SP) as P:
        r = SP.cmd_elenco()
        dati = SP.leggi()

        sessioni = {s.get("sid"): s for s in (dati[1].get("sessioni") or []) if s.get("sid")}
        R = dati[2]


        visibili = {t["id"]: t for t in r.get("progetti") or []}
        sotto = {pid for pid in visibili if SP._riservato_su(P, pid)}


        riservati = {}
        if _riservati_nell_app():
            riservati = {pid: visibili[pid] for pid in sotto}
            for pid, p in P.items():
                if p.get("riservato") and not p.get("fuori_campione") and pid in R["progetti"]:
                    riservati[pid] = SP._con_forse(SP.testata(p, R["progetti"][pid], P), R, P)
    funzioni = _aree_dei_moduli(SP)
    fasi_it = _fasi_italiane()
    tutte = {
        pid: _senza_figli_riservati(SP, P, t) for pid, t in visibili.items() if pid not in sotto
    }
    task = _task_dei_progetti([*tutte, *riservati])
    gruppi: dict[str, dict] = {}
    chiusi: list[dict] = []
    aree_id: dict[str, str] = {}
    nascoste = _sessioni_riservate(SP, P)

    chiavi: dict = {}
    for riga, a in _righe_di(SP, tutte, P, funzioni, W, fasi_it, task, nascoste, chiavi):
        pila = [riga]
        while pila:
            x = pila.pop()
            aree_id[x["id"]] = a["nome"]
            pila += x.get("figli") or []

        if riga["stato_s"].startswith("chiuso:"):
            chiusi.append(riga)
            continue
        g = gruppi.setdefault(a["nome"], {"nome": a["nome"], "ordine": a["ordine"], "progetti": []})
        g["progetti"].append(riga)
    aree = sorted(gruppi.values(), key=lambda g: (g["ordine"], g["nome"].lower()))
    for g in aree:

        _metti_in_ordine(g["progetti"], chiavi)
        g["conta"] = _conta_gruppo(g["progetti"], W, solo_aperti=True)
        del g["ordine"]
    _posti_lista(aree, chiavi)
    chiavi_ris: dict = {}
    righe_ris = [
        _riga_riservata(x, W)
        for x, _ in _righe_di(
            SP,
            riservati,
            P,
            funzioni,
            W,
            fasi_it,
            task,
            frozenset(),
            chiavi_ris,
            senza_p0_dentro=True,
        )
    ]

    aspettano = sum(1 for g in aree for x in g["progetti"] if x["aspetta_te"])
    nomi = {pid: t.get("nome") or "" for pid, t in tutte.items()}
    return {
        "ok": True,
        "letto_alle": r.get("letto_alle"),
        "testi": {k: v for k, v in W.items() if isinstance(v, str)},
        "aspettano_te": aspettano,



        "tocchi_a_te": _conta_righe(aree, "tocca_a_te"),
        "aiuto_numero": _f(W, "aiuto_numero_zero")
        if not aspettano
        else _uno_o_piu(W, "aiuto_numero", aspettano),
        "progetti": len(tutte),




        "conta_tutti": _uno_o_piu(W, "conta_tutti", _aperte(aree)),
        "aree": aree,
        "chiusi": _gruppo(W["gruppo_chiusi"], chiusi, W, chiavi),
        "riservati": _gruppo(W["gruppo_riservati"], righe_ris, W, chiavi_ris),


        "ordini": _ordini(W),
        "ordine_di_partenza": ORDINE_DI_PARTENZA,
        "conti_priorita": _conti_priorita(aree),
        "domande_senza_progetto": _domande_senza_progetto(
            SP, r.get("attese_senza_progetto") or [], sessioni, W, P
        ),
        "chiusure_proposte": _chiusure_proposte(SP, r, tutte, nomi, aree_id, W, fasi_it, P),
        "da_collegare": _da_collegare(SP, r.get("da_collegare") or [], W, sessioni, R, P),
        "scartate": _scartate(SP, r.get("scartate") or [], W),
        "freschezza": _freschezza(SP, r.get("conti") or {}, W),


        "nomi_progetti": [
            {"id": pid, "nome": p.get("nome") or "", "piegato": _piega(p.get("nome"))}
            for pid, p in P.items()
            if p.get("nome") and not SP._riservato_su(P, pid)
        ],

        "task_senza_progetto": _task_senza_progetto(SP),
        "guasti": _guasti(r.get("guasti") or [], W),



        "conti_situazioni": _conti_situazioni(aree),
        "situazioni": _situazioni_a_parole(aree, W),
        "indice_firma": _indice_firma(),
    }


def _righe_aperte(aree: list) -> list[dict]:
    ""
    out, pila = [], [x for g in aree for x in g.get("progetti") or []]
    while pila:
        x = pila.pop()
        if not str(x.get("stato_s") or "").startswith("chiuso:"):
            out.append(x)
        pila += x.get("figli") or []
    return out


def _conti_situazioni(aree: list) -> dict:
    SV = _vista_mod()
    liste = [r.get("situazioni") or [] for r in _righe_aperte(aree)]
    if SV is not None and hasattr(SV, "conti_situazioni"):
        try:
            return SV.conti_situazioni(liste)
        except Exception:  # noqa: BLE001
            pass
    out: dict = {}
    for xs in liste:
        for k in set(xs):
            out[k] = out.get(k, 0) + 1
    return out


def _situazioni_a_parole(aree: list, W: dict) -> list[dict]:
    SV = _vista_mod()
    chiavi = list(getattr(SV, "SITUAZIONI", ()) or ()) if SV is not None else []
    conti = _conti_situazioni(aree)
    return [
        {"id": k, "nome": W.get("sit_" + k) or k, "conta": conti.get(k, 0)}
        for k in chiavi
        if W.get("sit_" + k)
    ]


def _ricerca_mod():
    ""
    if QUI not in sys.path:
        sys.path.insert(0, QUI)
    try:
        import sb_progetti_ricerca_indice  # noqa: PLC0415

        return sb_progetti_ricerca_indice

    except Exception as e:  # noqa: BLE001
        sys.stderr.write(
            F(
                f"progetti: ricerca non letta: {type(e).__name__}: {e}\n",
                f"projects: search module not loaded: {type(e).__name__}: {e}\n",
            )[:300]
        )
        return None


def _indice_firma() -> str | None:
    RI = _ricerca_mod()
    try:
        return RI.indice_firma() if RI is not None else None
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(
            F(
                f"progetti: firma dell'indice: {type(e).__name__}: {e}\n",
                f"projects: index signature: {type(e).__name__}: {e}\n",
            )[:300]
        )
        return None





def _aperte(aree: list) -> int:
    ""
    pila = [x for g in aree for x in g.get("progetti") or []]
    n = 0
    while pila:
        x = pila.pop()
        n += not (str(x.get("stato_s") or "").startswith("chiuso") or x.get("stato") == "chiuso")
        pila += x.get("figli") or []
    return n


def _conti_priorita(aree: list) -> dict:
    ""

    out = {"0": 0, "1": 0, "2": 0, "3": 0, "senza": 0, "proposte": 0}
    pila = [x for g in aree for x in g.get("progetti") or []]
    while pila:
        x = pila.pop()
        pila += x.get("figli") or []
        if str(x.get("stato_s") or "").startswith("chiuso") or x.get("stato") == "chiuso":
            continue
        pr = (x.get("testata") or {}).get("priorita")
        if isinstance(pr, dict) and pr.get("livello") in (0, 1, 2, 3):
            out[str(pr["livello"])] += 1
            out["proposte"] += bool(pr.get("proposta"))
        else:
            out["senza"] += 1
    return out


def _conta_righe(aree: list, campo: str) -> int:
    ""
    pila = [x for g in aree for x in g.get("progetti") or []]
    n = 0
    while pila:
        x = pila.pop()
        n += bool(x.get(campo))
        pila += x.get("figli") or []
    return n


def _legate_ai_riservati(SP, P: dict, progetti: dict) -> dict:
    ""


    m: dict = {}
    cartelle: dict = {}
    for pid, p in P.items():
        if not SP._riservato_su(P, pid):
            continue
        chiavi = [k for k in p.get("chiavi") or [] if isinstance(k, str)]
        c = progetti.get(pid) or {}
        chiavi += [
            f"sessione:{s['sessione']}"
            for s in c.get("sessioni") or []
            if isinstance(s, dict) and s.get("sessione")
        ]
        for o in c.get("pagine") or []:
            if isinstance(o, dict):
                chiavi += [k for k in o.get("chiavi") or [] if str(k).startswith("pagina:")]
        chiavi += [
            f"cartella:{o['dove']}"
            for o in c.get("cartelle") or []
            if isinstance(o, dict) and o.get("dove")
        ]
        for k in chiavi:
            m.setdefault(k, set()).add(pid)
            if k.startswith("cartella:"):
                cartelle.setdefault(k.split(":", 1)[1].rstrip("/"), set()).add(pid)
    return {"chiavi": m, "cartelle": cartelle}



TRACCIA_MIN = 12


def _tracce_dei_riservati(legate: dict) -> set:
    ""

    out = set()
    for q in legate.get("cartelle") or {}:
        out.add(q)
        base = os.path.basename(q.rstrip("/"))
        if len(base) >= TRACCIA_MIN:
            out.add(base)
    return out


def _ha_traccia(riga, tracce: set) -> bool:
    ""

    if not tracce or not isinstance(riga, dict):
        return False
    testi = [v for v in riga.values() if isinstance(v, str)]
    return any(tr in s for s in testi for tr in tracce)


def _riservati_di(k: str, legate: dict) -> set:
    ""
    out = set(legate["chiavi"].get(k) or ())
    if k.startswith("cartella:"):
        q = k.split(":", 1)[1].rstrip("/")
        while q and q != "/":
            out |= legate["cartelle"].get(q) or set()
            nuovo = os.path.dirname(q)
            if nuovo == q:
                break
            q = nuovo
    return out


def _in_progetti(SP, P: dict, pids, nell_app: bool) -> list[dict] | None:
    ""

    out = []
    for pid in sorted(set(pids)):
        if pid not in P:
            continue
        if SP._riservato_su(P, pid) and not nell_app:
            return None
        out.append({"id": pid, "nome": P[pid].get("nome") or ""})
    return out


def _voce_aggiungi(chiave, nome, quando, dove, dentro, per, **altro) -> dict:
    return dict(
        {
            "chiave": chiave,
            "nome": nome,
            "quando": quando,
            "dove": dove,
            "in": dentro,
            "qui": bool(per) and any(x["id"] == per for x in dentro),
        },
        **altro,
    )


def aggiungi(chiave: str | None = None, fresca: bool = False) -> dict:
    ""






    SP = _motore()
    W = _parole()
    nell_app = _riservati_nell_app()
    with _una_lettura(SP, riusa=not fresca) as P:
        _P, seg, R, ora, _imp = SP.leggi()
    per = SP._trova(P, chiave) if chiave else None
    if per and SP._riservato_su(P, per) and not nell_app:
        return {"ok": False, "errore": W["scheda_errore"]}
    progetti = R.get("progetti") or {}
    ix = SP.Indice(P)
    legate_ris = _legate_ai_riservati(SP, P, progetti)

    def dentro_di(k: str, pids) -> list[dict] | None:
        ""


        ris = _riservati_di(k, legate_ris)
        if ris and not nell_app:
            return None
        return _in_progetti(SP, P, set(pids) | ris, nell_app)

    def forti_per(tipo: str) -> dict:
        ""
        m: dict = {}
        for pid, c in progetti.items():
            for o in c.get(tipo) or []:
                if isinstance(o, dict):
                    m.setdefault(o.get("dove"), set()).add(pid)
        return m


    forte_s: dict = {}
    for pid, c in progetti.items():
        for s in c.get("sessioni") or []:
            if isinstance(s, dict) and s.get("forte") and s.get("sessione"):
                forte_s.setdefault(s["sessione"], set()).add(pid)
    sessioni = []
    for s in seg.get("sessioni") or []:
        if not isinstance(s, dict) or s.get("di_servizio") or not s.get("sid"):
            continue
        dentro = dentro_di(f"sessione:{s['sid']}", forte_s.get(s["sid"], ()))
        if dentro is None:
            continue
        sessioni.append(
            (
                _voce_aggiungi(
                    f"sessione:{s['sid']}",
                    _nome_sessione(s, SP),
                    _quando(SP, s.get("ultima") or s.get("prima"), W),
                    None,
                    dentro,
                    per,
                    viva=bool(s.get("viva")),
                ),
                (not (s.get("viva") and not dentro), -(_ts(SP, s.get("ultima") or s.get("prima")))),
            )
        )
    sessioni = [v for v, _ in sorted(sessioni, key=lambda x: x[1])]

    def oggetti(tipo: str, forti: dict, chiave_di, nome_di, dove_di) -> list:
        righe, viste = [], set()
        for o in seg.get("oggetti") or []:
            if not isinstance(o, dict) or o.get("tipo") != tipo:
                continue
            k = chiave_di(o)
            if not k or k in viste:
                continue
            viste.add(k)
            pids = set(forti.get(o.get("dove"), ())) if forti is not None else set(ix.abbina([k]))
            dentro = dentro_di(k, pids)
            if dentro is None:
                continue
            q = o.get("ultima") or o.get("prima")
            righe.append(
                (
                    _voce_aggiungi(k, nome_di(o), _quando(SP, q, W), dove_di(o), dentro, per),
                    -_ts(SP, q),
                )
            )
        return [v for v, _ in sorted(righe, key=lambda x: x[1])]

    pagine = oggetti(
        "pagina",
        forti_per("pagine"),
        lambda o: next((k for k in o.get("chiavi") or [] if k.startswith("pagina:")), None),
        lambda o: _pulisci(o.get("titolo"), W) or W.get("pagina_senza_titolo", ""),
        lambda o: o.get("dove"),
    )
    cartelle = oggetti(
        "cartella",
        forti_per("cartelle"),
        lambda o: f"cartella:{o['dove']}" if o.get("dove") else None,
        lambda o: _nome_cosa(o.get("dove") or o.get("titolo"), W),
        lambda o: "/".join(str(o.get("dove") or "").rstrip("/").split("/")[-3:-1]) or None,
    )
    repo = oggetti(
        "repo",
        None,
        lambda o: next((k for k in o.get("chiavi") or [] if k.startswith("repo:")), None),
        lambda o: str(o.get("titolo") or ""),
        lambda o: o.get("dove"),
    )

    viste = {v["chiave"] for v in repo}
    for k in sorted(
        {k for p in P.values() for k in p.get("chiavi") or [] if k.startswith("repo:")}
    ):
        if k in viste:
            continue
        dentro = dentro_di(k, ix.abbina([k]))
        if dentro is not None:
            r = k.split(":", 1)[1]
            repo.append(_voce_aggiungi(k, r, None, f"https://github.com/{r}", dentro, per))
    ts = _task_senza_progetto(SP)
    task = (ts or {}).get("voci") or []
    return {
        "ok": True,
        "letto_alle": SP.iso(ora),
        "lettura_riusata": _ULTIMA_LETTURA["riusata"],
        "per": _rif(per, P[per].get("nome")) if per else None,
        "task": task,
        "sessioni": sessioni,
        "pagine": pagine,
        "cartelle": cartelle,
        "repo": repo,
        "conti": {
            "task": len(task),
            "sessioni": len(sessioni),
            "pagine": len(pagine),
            "cartelle": len(cartelle),
            "repo": len(repo),
        },
    }


def _ts(SP, v) -> float:
    d = SP._dt(v)
    return d.timestamp() if d else 0.0


def _chiusure_proposte(
    SP, r: dict, tutte: dict, nomi: dict, aree_id: dict, W: dict, fasi_it, P
) -> list:
    ""



    out = []
    for c in r.get("chiusure_proposte") or []:
        pid = c.get("id")
        t = tutte.get(pid)
        if t is None:
            continue
        L = (P.get(pid) or {}).get("L") or {}
        dsa = t.get("dove_si_arriva") or {}
        u = c.get("ultima_cosa") if isinstance(c.get("ultima_cosa"), dict) else None
        perc = c.get("percentuale")
        out.append(
            {
                "id": pid,
                "nome": c.get("nome") or "",
                "area": aree_id.get(pid),
                "padre": _rif(t["padre"], nomi.get(t["padre"])) if t.get("padre") in nomi else None,
                "percentuale": round(perc) if isinstance(perc, int | float) else None,
                "di_che_cosa": c.get("di_che_cosa"),

                "da_misurare": bool(c.get("da_misurare")),
                "parola": W.get("da_misurare") if c.get("da_misurare") else None,
                "ultima": {
                    "testo": _pulisci(u.get("cosa"), W),
                    "quando": _quando(SP, u.get("quando"), W),
                }
                if u and u.get("cosa")
                else None,
                "segnali": _segnali(SP, c, W),



                "fermo": any(
                    isinstance(s, dict) and s.get("tipo") == "fermo" for s in c.get("segnali") or []
                )
                and not (isinstance(c.get("proposta"), dict) and c["proposta"].get("tipo")),
                "proposta": _proposta(c.get("proposta"), W),
                "stato_s": c.get("stato_s") or "aperto",
                "dove_si_arriva": _pulisci(dsa.get("testo"), W) or None,
                "segmenti": _segmenti(t, L, W),


                "priorita": _priorita_a_vista(
                    SP,
                    t.get("priorita"),
                    W,
                    chiuso=str(c.get("stato_s") or "").startswith("chiuso:"),
                ),
            }
        )


        out[-1]["rimesso_a_vista"] = bool(c.get("rimesso_a_vista")) and out[-1]["fermo"]
    return out



_PERCHE_PROPOSTA = {
    "la sessione e' nominata nella scheda": "perche_nominata",
    "stessa coppia di cartelle": "perche_coppia",


    "dal tema di una riunione": "perche_tema",
}




_TIPI_COSA = {
    "sessione con nome dato da te": "cosa_sessione_nome",
    "cartella con HANDOFF": "cosa_cartella_consegne",
    "pagina nuova": "cosa_pagina_nuova",
    "richiesta nuova nel registro": "cosa_richiesta_nuova",
    "richiesta": "cosa_richiesta",


    "tema di una riunione": "cosa_tema",
}



_PROVA_TEMA = re.compile(r"^conversazione .+?(?: (min|battute) (\d+-\d+))?$")

_DATA_IN_TESTA = re.compile(r"^\d{4}-\d{2}-\d{2}[-_ ]*")


def _quando_cosa(SP, v: dict, W: dict) -> str | None:
    ""


    q = v.get("quando")
    if str(v.get("tipo") or "") == "tema di una riunione" and isinstance(q, str) and len(q) >= 10:
        return _giorno_corto(q[:10], W)
    return _quando(SP, q, W)


def _tipo_cosa(tipo, W: dict) -> str:
    k = _TIPI_COSA.get(str(tipo or ""))
    return W[k] if k and k in W else _pulisci(tipo, W)


def _prova_cosa(v: dict, W: dict) -> str | None:
    ""

    prova = _testo(v.get("prova"))
    if str(v.get("tipo") or "") == "tema di una riunione" and isinstance(prova, str):
        m = _PROVA_TEMA.match(prova.strip())
        if m:
            if not m.group(1):
                return W["prova_tema"]
            chiave = "prova_tema_battute" if m.group(1) == "battute" else "prova_tema_minuti"
            return _f(W, chiave, testo=m.group(2))
    return _pulisci(prova, W) or None




_PARERI = {
    "nessuno": "parere_nessuno",
    "troppi": "parere_troppi",
    "nuovo": "parere_nuovo_senza_nome",
}


def _parere_cosa(v: dict, W: dict) -> str | None:
    ""

    p = v.get("parere")
    if not isinstance(p, dict):
        return None
    esito = str(p.get("esito") or "")
    nome = _pulisci(p.get("nome"), W) if esito == "nuovo" else None
    if nome:
        return _f(W, "parere_nuovo", nome=nome)
    k = _PARERI.get(esito)
    return W[k] if k and k in W else None


def _nome_cosa(nome, W: dict) -> str:
    ""


    n = str(nome or "").strip()

    if n.count("/") < 2 or " " in n:
        return _pulisci(n, W)
    pezzi = [p for p in n.rstrip("/").split("/") if p]
    for p in reversed(pezzi):
        corto = _DATA_IN_TESTA.sub("", p).replace("-", " ").replace("_", " ").strip()
        if corto:
            return corto
    return _pulisci(n, W)




COPPIA_MAX_PROGETTI = 2

RIASSUNTO_MAX = 300


def _pagine_delle_sessioni(SP) -> dict[str, dict]:
    ""


    out: dict[str, dict] = {}
    try:
        with open(SP._registro_pagine(), encoding="utf-8") as fh:
            righe = fh.read().splitlines()
    except (OSError, AttributeError):
        return out
    for r in righe:
        try:
            d = json.loads(r)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        pid = d.get("id") or SP._norm_url(d.get("url") or "")
        if not pid:
            continue
        sid = d.get("sessione")
        vs = d.get("versioni") if isinstance(d.get("versioni"), list) else []
        for v in reversed(vs):
            if not sid and isinstance(v, dict) and v.get("sessione"):
                sid = v["sessione"]
        out[str(pid)] = {
            "sessione": sid if isinstance(sid, str) and sid else None,
            "descrizione": d.get("descrizione") if isinstance(d.get("descrizione"), str) else None,
        }
    return out


def _progetto_della_sessione(SP, R: dict, P: dict) -> dict[str, str]:
    ""

    per_sid: dict[str, set] = {}
    for pid, c in (R.get("progetti") or {}).items():
        for s in c.get("sessioni") or []:
            if isinstance(s, dict) and s.get("forte") and s.get("sessione"):
                per_sid.setdefault(s["sessione"], set()).add(pid)
    out = {}
    for sid, pids in per_sid.items():
        if any(SP._riservato_su(P, x) for x in pids if x in P):
            continue
        radici = {SP._radice_di(P, x) for x in pids if x in P}
        if len(radici) != 1:
            continue
        out[sid] = next(iter(pids)) if len(pids) == 1 else radici.pop()
    return out


def _corto(testo, W: dict) -> str | None:
    ""
    t = _senza_id(_pulisci(testo, W))
    if not t:
        return None
    return t if len(t) <= RIASSUNTO_MAX else t[: RIASSUNTO_MAX - 1].rstrip() + "…"


def _prima_riga(percorso: str) -> str | None:
    ""
    try:
        with open(percorso, encoding="utf-8", errors="replace") as fh:
            for r in fh.read(20_000).splitlines():
                r = r.strip().lstrip("#").strip()
                if r:
                    return r
    except OSError:
        return None
    return None


def _apre_e_riassunto(
    v: dict, sessioni: dict, pagine: dict, W: dict
) -> tuple[str | None, str | None]:
    ""



    prova = v.get("prova") if isinstance(v.get("prova"), str) else ""
    chiavi = [k for k in v.get("chiavi") or [] if isinstance(k, str)]
    apre = riassunto = None
    if prova.startswith(("https://", "http://")) or (
        os.path.isabs(prova) and os.path.exists(prova)
    ):
        apre = prova
    if prova.startswith(("https://", "http://")):
        pid = next((k.split(":", 1)[1] for k in chiavi if k.startswith("pagina:")), None)
        riassunto = _corto((pagine.get(pid) or {}).get("descrizione"), W)
    elif apre and os.path.basename(apre).startswith("HANDOFF"):
        riassunto = _corto(_prima_riga(apre), W)
    sid = next((k.split(":", 1)[1] for k in chiavi if k.startswith("sessione:")), None)
    if riassunto is None and sid:
        tu = (sessioni.get(sid) or {}).get("turno") or {}
        riassunto = _corto(tu.get("testo"), W)
    return apre, riassunto


def _da_collegare(
    SP,
    voci: list,
    W: dict,
    sessioni: dict | None = None,
    R: dict | None = None,
    P: dict | None = None,
) -> list:
    ""








    SP_ammesse = tuple(
        getattr(SP, "CHIAVI_AMMESSE", ("sessione", "pagina", "cartella", "repo", "pannello"))
    )
    sessioni = sessioni or {}
    pagine = _pagine_delle_sessioni(SP)
    dove_sta = _progetto_della_sessione(SP, R or {}, P or {}) if R and P else {}
    out = []
    for v in voci:
        if not isinstance(v, dict):
            continue
        tutte = [k for k in v.get("chiavi") or [] if isinstance(k, str) and ":" in k]
        proposta = [
            {
                "id": q["id"],
                "nome": q.get("nome") or "",
                "perche": W.get(_PERCHE_PROPOSTA.get(q.get("perche"), ""), None)
                or _pulisci(q.get("perche"), W)
                or None,
                "_perche": q.get("perche"),
            }
            for q in v.get("proposta") or []
            if isinstance(q, dict) and q.get("id")
        ]
        if (
            proposta
            and all(q["_perche"] == "stessa coppia di cartelle" for q in proposta)
            and len(proposta) > COPPIA_MAX_PROGETTI
        ):
            proposta = []
        for q in proposta:
            del q["_perche"]
        apre, riassunto = _apre_e_riassunto(v, sessioni, pagine, W)
        parere = _parere_cosa(v, W)
        out.append(
            {

                **({"parere": parere} if parere else {}),
                "chiavi": [k for k in tutte if k.split(":", 1)[0] in SP_ammesse],
                "chiavi_scarta": tutte,
                "tipo": _tipo_cosa(v.get("tipo"), W),
                "nome": _nome_cosa(v.get("nome"), W),
                "quando": _quando_cosa(SP, v, W),
                "prova": _prova_cosa(v, W),
                "apre": apre,
                "riassunto": riassunto,
                "da_confermare": bool(v.get("da_confermare")),
                "anche": [
                    {"tipo": _tipo_cosa(a.get("tipo"), W), "nome": _nome_cosa(a.get("nome"), W)}
                    for a in v.get("anche") or []
                    if isinstance(a, dict)
                ],
                "proposta": proposta,
            }
        )
    return _pagine_con_la_sessione(out, pagine, dove_sta, P or {}, W)


def _pagine_con_la_sessione(out: list, pagine: dict, dove_sta: dict, P: dict, W: dict) -> list:
    ""


    per_sessione = {}
    for i, v in enumerate(out):
        for k in v["chiavi_scarta"]:
            if k.startswith("sessione:"):
                per_sessione.setdefault(k.split(":", 1)[1], i)
    tolte = set()
    for i, v in enumerate(out):
        pid = next(
            (k.split(":", 1)[1] for k in v["chiavi_scarta"] if k.startswith("pagina:")), None
        )
        if not pid or any(k.startswith("sessione:") for k in v["chiavi_scarta"]):
            continue
        sid = (pagine.get(pid) or {}).get("sessione")
        if not sid:
            continue
        j = per_sessione.get(sid)
        if j is not None and j != i:
            dest = out[j]
            for campo in ("chiavi", "chiavi_scarta"):
                dest[campo] += [k for k in v[campo] if k not in dest[campo]]
            dest["anche"] += [{"tipo": v["tipo"], "nome": v["nome"]}, *v["anche"]]
            tolte.add(i)
            continue
        casa = dove_sta.get(sid)
        if casa and casa in P:
            v["proposta"] = [
                {
                    "id": casa,
                    "nome": P[casa].get("nome") or "",
                    "perche": W.get("perche_sessione_pagina"),
                }
            ] + [q for q in v["proposta"] if q["id"] != casa][:2]
    return [v for i, v in enumerate(out) if i not in tolte]


def _scartate(SP, voci: list, W: dict) -> list:
    ""

    return [
        {
            "tipo": _tipo_cosa(v.get("tipo"), W),
            "nome": _nome_cosa(v.get("nome"), W),
            "quando": _quando_cosa(SP, v, W),
            "chiavi": [k for k in v.get("chiavi") or [] if isinstance(k, str)],
        }
        for v in voci
        if isinstance(v, dict)
    ]


def _freschezza(SP, c: dict, W: dict) -> dict:
    ""


    def n(k):
        v = c.get(k)
        return v if isinstance(v, int) and not isinstance(v, bool) else None

    saltate = c.get("righe_del_registro_saltate") or {}
    return {
        "letto_alle": c.get("letto_alle"),
        "a_vista": n("progetti"),
        "fuori_campione": n("progetti_fuori_campione"),
        "riservati": n("progetti_riservati"),
        "con_parti_da_rileggere": n("progetti_con_campi_da_rileggere"),
        "campi_vecchi": n("campi_L_piu_vecchi_della_fonte"),
        "sessioni_vive_senza_progetto": n("sessioni_vive_senza_progetto"),
        "sessioni_vive_solo_deboli": n("sessioni_vive_solo_deboli"),
        "cose_nuove": n("cose_nuove_da_collegare"),
        "da_confermare": n("cose_legate_solo_per_nome_da_confermare"),
        "fermi": n("progetti_senza_eventi_oltre_soglia"),
        "non_so": n("progetti_con_stato_non_so"),
        "chiusure_in_attesa": n("proposte_di_chiusura_in_attesa"),
        "righe_saltate": sum(x for x in saltate.values() if isinstance(x, int))
        if isinstance(saltate, dict)
        else 0,
        "task_ultimo_evento": _quando(SP, c.get("task_ultimo_evento"), W),
    }




_UUID = re.compile(
    r"(?<![0-9A-Za-z])[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}(?![0-9A-Za-z])"
)
_ESADECIMALE = re.compile(r"(?<![0-9A-Za-z])[0-9a-fA-F]{8,}(?![0-9A-Za-z])")


def _senza_id(testo: str | None) -> str | None:
    ""
    if not testo:
        return testo
    return _ESADECIMALE.sub("…", _UUID.sub("…", testo))


def _tocca_un_riservato(a: dict, P: dict) -> bool:
    ""
    for q in a.get("progetti_possibili") or []:
        pid, visti = q.get("id") if isinstance(q, dict) else None, set()
        while pid and pid in P and pid not in visti:
            if P[pid].get("riservato"):
                return True
            visti.add(pid)
            pid = P[pid].get("padre")
    return False



_RIGA_RICHIESTE = re.compile(r"registro delle richieste\s+(R\d+)\b")


def _domande_senza_progetto(
    SP, attese: list[dict], sessioni: dict, W: dict, P: dict | None = None
) -> dict | None:
    ""





    P = P or {}
    voci, riservate = [], 0
    for a in attese:
        domanda = _senza_id(_pulisci(a.get("che_cosa"), W))
        if not domanda:
            continue
        if _tocca_un_riservato(a, P):
            riservate += 1
            continue
        sid = a.get("sessione")



        m_ric = _RIGA_RICHIESTE.search(str(a.get("fonte") or ""))
        chiave = (
            a.get("chiave")
            or (f"sessione:{sid}" if sid else None)
            or (f"richiesta:{m_ric.group(1)}" if m_ric else None)
        )
        if not chiave:
            continue
        if sid:
            s = sessioni.get(sid) or {}
            nome = s.get("titolo_pannello") or SP.nome_sessione(s)
            da_dove = _f(W, "domanda_dalla_sessione", nome=nome)
        else:
            da_dove = _pulisci(a.get("fonte"), W)
        quando = _quando(SP, a.get("dal"), W)
        d = SP._dt(a.get("dal"))
        voci.append(
            {
                "domanda": domanda,
                "da_dove": _senza_id(da_dove),
                "dal": _f(W, "dal", quando=quando) if quando else None,



                "chiave": chiave,
                "progetti_possibili": [
                    r
                    for q in a.get("progetti_possibili") or []
                    if isinstance(q, dict)
                    and q.get("id") in P
                    and not P[q["id"]].get("riservato")
                    and (r := _rif(q["id"], q.get("nome")))
                ],
                "forte_su": [
                    r
                    for q in a.get("forte_su") or []
                    if isinstance(q, dict) and (r := _rif(q.get("id"), q.get("nome")))
                ],
                "_ordine": d.timestamp() if d else 0,
            }
        )
    if not voci and not riservate:
        return None
    voci.sort(key=lambda v: v["_ordine"], reverse=True)
    for v in voci:
        del v["_ordine"]
    return {
        "titolo": W["domande_senza_progetto"],
        "aiuto": W["domande_senza_progetto_aiuto"],
        "conta": _uno_o_piu(W, "domande", len(voci)) if voci else None,
        "voci": voci,
        "riservate": _uno_o_piu(W, "domande_riservate", riservate) if riservate else None,
    }


def _guasti(guasti: list, W: dict) -> str | None:
    ""
    nomi: list[str] = []
    for g in guasti:
        if not isinstance(g, dict):
            continue
        fonte = str(g.get("fonte") or g.get("modulo") or "")
        sys.stderr.write(
            F(
                f"progetti: fonte non letta {fonte}: {g.get('errore')}\n",
                f"projects: source not read {fonte}: {g.get('errore')}\n",
            )
        )
        n = W["fonti"].get(fonte, W["fonte_altra"])
        if n not in nomi:
            nomi.append(n)
    if not nomi:
        return None
    elenco = nomi[0] if len(nomi) == 1 else ", ".join(nomi[:-1]) + f" {W['e']} " + nomi[-1]
    testo = _f(W, "guasti_una" if len(nomi) == 1 else "guasti_n", fonti=elenco)
    return testo[0].upper() + testo[1:]


def _fasi_italiane() -> list[str]:
    ""
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location(
        "sb_progetti_parole_it", os.path.join(QUI, "sb_progetti_parole.py")
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return list(m._IT["fasi"])


def _carta(
    titolo: str,
    righe: list[dict],
    campo: dict | None,
    SP,
    W: dict,
    larga: bool = False,
    aggiungi: str | None = None,
    proposto: bool = False,
    parole_tue: bool = False,
    in_testata: str | None = None,
) -> dict | None:
    ""





    righe = [r for r in righe if r and (r.get("testo") or r.get("nota"))]
    if not righe and not aggiungi:
        return None
    nota = None
    if isinstance(campo, dict) and campo.get("letto_il"):
        g = _quando(SP, campo.get("letto_il"), W)
        nota = _f(W, "letto_il_campo", giorno=g) if g else None

    if proposto:
        nota = " · ".join(x for x in (W["proposto"], nota) if x)

    elif parole_tue:
        nota = " · ".join(x for x in (W["parole_tue"], nota) if x)
    return {
        "titolo": titolo,
        "righe": righe,
        "nota": nota,
        "da_rileggere": bool(isinstance(campo, dict) and campo.get("da_rileggere")),
        "larga": larga,
        **({"aggiungi": aggiungi} if aggiungi else {}),
        **({"in_testata": in_testata} if in_testata else {}),
    }


def _r(testo, nota=None, **altro) -> dict:
    out = {"testo": str(testo or ""), "nota": nota}
    out.update({k: v for k, v in altro.items() if v is not None})
    return out


def _tratti_del_tema(intervalli, W: dict, unita: str | None = None) -> str | None:
    ""

    tratti = []
    for x in intervalli if isinstance(intervalli, list) else []:
        if not (isinstance(x, list | tuple) and len(x) == 2):
            continue
        if not all(isinstance(y, int | float) and not isinstance(y, bool) and y >= 0 for y in x):
            continue
        a, b = int(x[0]), int(x[1])
        if b < a:
            continue
        if unita == "battute":
            tratti.append(f"{a}-{b}")
        else:
            tratti.append(f"{a // 60}-{max(b // 60, a // 60)}")
    if not tratti:
        return None
    return _f(W, "tema_battute" if unita == "battute" else "tema_minuti", testo=", ".join(tratti))


def _righe_dei_temi(temi: list, W: dict) -> list[dict]:
    ""





    voci = [
        x
        for x in temi or []
        if isinstance(x, dict)
        and isinstance(x.get("chiave"), str)
        and x["chiave"].startswith("tema:")
    ]
    voci.sort(
        key=lambda x: (str(x.get("quando") or x.get("data") or ""), str(x.get("dove") or "")),
        reverse=True,
    )
    out = []
    for x in voci:
        confermato = bool(x.get("confermato"))
        superato = bool(x.get("superato_da"))
        giorno = _giorno_corto(x["data"], W) if isinstance(x.get("data"), str) else None
        nota = " · ".join(
            y
            for y in (
                giorno,
                _tratti_del_tema(x.get("intervalli"), W, x.get("unita_confini")),
                None if confermato else W["proposto"],
                W["tema_superato"] if superato else None,
            )
            if y
        )
        conv = x.get("conversazione")
        out.append(
            _r(
                _pulisci(x.get("titolo"), W) or W["tema_senza_titolo"],
                nota or None,
                slega=x["chiave"],
                lega=x["chiave"] if not confermato and not superato else None,
                audio=conv if isinstance(conv, str) and conv.startswith("c:") else None,
            )
        )
    return out


def _lista(v, W: dict, segna_proposto: bool = True) -> list[dict]:
    ""

    v = _valore(v)
    if isinstance(v, str):
        return [_r(v)]
    if not isinstance(v, list):
        return []
    out = []
    for x in v:
        nota = None
        if isinstance(x, dict):
            if x.get("proposto") and segna_proposto:
                nota = W["proposto"]
            elif isinstance(x.get("strada"), str):
                nota = _f(W, "strada", testo=x["strada"])
            elif isinstance(x.get("che_cosa_dice"), str):
                nota = x["che_cosa_dice"]
        link = x.get("link") if isinstance(x, dict) else None
        out.append(_r(_testo(x), nota, link=link if isinstance(link, str) and link else None))
    return out


def _task_del_nodo(task, pid: str) -> tuple[int | None, int | None]:
    ""

    tk = task.get(pid) if isinstance(task, dict) else None
    if not isinstance(tk, dict):
        return None, None
    aperte = [x for x in tk.get("aperte") or [] if isinstance(x, dict)]
    tue = sum(1 for x in aperte if (x.get("stato") or {}).get("chiave") == "s-aspetta-te")
    return int((tk.get("conti") or {}).get("aperte") or len(aperte)), tue






VISTA_SOLO_SCHEDA = ("cammino", "autonomia")


def _vista_mod():
    ""
    if QUI not in sys.path:
        sys.path.insert(0, QUI)
    try:
        import sb_progetti_vista  # noqa: PLC0415

        return sb_progetti_vista

    except Exception as e:  # noqa: BLE001
        sys.stderr.write(
            F(
                f"progetti: vista non letta: {type(e).__name__}: {e}\n",
                f"projects: view module not loaded: {type(e).__name__}: {e}\n",
            )[:300]
        )
        return None


def _tagli(SV, testate) -> tuple | None:
    ""
    try:
        return SV.soglie(testate)

    except Exception:  # noqa: BLE001
        return None


def _vista_di(
    SP, t: dict, W: dict, task=None, P: dict | None = None, tagli=None, dentro=None
) -> dict:
    ""




    p = (P or {}).get(t.get("id")) or {}
    out: dict = {"codice": p.get("codice") or t.get("codice")}
    SV = _vista_mod()
    if SV is None:
        return out
    try:
        passi = None
        f_passi = getattr(SP, "passi", None)
        if callable(f_passi) and p:
            try:
                passi = f_passi(p)

            except Exception:  # noqa: BLE001
                passi = None
        out.update(
            SV.vista(
                t,
                SP.adesso(),
                W,
                task=task,
                L=p.get("L") if p else t.get("L"),
                S=p.get("S") if p else t.get("S"),
                tagli=tagli,
                passi=passi,
                fuso=SP._fuso(),
                dentro=dentro,
            )
        )
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(
            F(
                f"progetti: vista di {t.get('id')}: {type(e).__name__}: {e}\n",
                f"projects: view of {t.get('id')}: {type(e).__name__}: {e}\n",
            )[:400]
        )
    return out


def _carte_nuove(SP, t: dict, testa: dict, W: dict, P: dict, riservata: bool) -> list:
    ""



    carte = []
    cm = testa.get("cammino")
    if isinstance(cm, dict):
        righe = []
        for tp in cm.get("tappe") or []:
            pezzi = [W.get("cammino_" + str(tp.get("stato")), "")]
            if tp.get("presa_il"):
                pezzi.append(_f(W, "cammino_presa_il", giorno=tp["presa_il"]))
            if tp.get("entro"):
                pezzi.append(_f(W, "cammino_entro", giorno=tp["entro"]))
            righe.append(_r(tp.get("nome"), " · ".join(x for x in pezzi if x) or None))
        if not righe:
            righe.append(_r(W["cammino_nessuna"]))
        if cm.get("obiettivo"):
            righe.append(_r(_f(W, "cammino_obiettivo", testo=_pulisci(cm["obiettivo"], W))))
        c = _carta(W["carta_cammino"], righe, None, SP, W, larga=True)
        if c:
            c["nota"] = cm.get("nota") or (None if cm.get("con_date") else W["cammino_senza_date"])
            c["figura"] = "cammino"
            c["cammino"] = cm
            carte.append(c)
    mv = testa.get("movimento")
    if isinstance(mv, dict):
        testo = mv.get("parola") or W.get("movimento_nessuno")
        nota = " · ".join(
            x
            for x in (
                mv.get("cosa") if mv.get("cosa") != testo else None,
                mv.get("tipo_parola"),
                mv.get("quando"),
            )
            if x
        )
        c = _carta(W["carta_movimento"], [_r(testo, nota or None)], None, SP, W)
        if c:
            c["figura"] = "movimento"
            c["movimento"] = mv
            carte.append(c)
    sc = (testa.get("stato") or {}).get("su_chi")
    if isinstance(sc, dict) and sc.get("chi") and sc.get("chi") != "lavoro":
        su = sc.get("parola") or W.get("su_chi_" + sc["chi"], "")


        if sc["chi"] == "nessuno":
            ness = W.get("su_chi_nessuno", su)
            riga = (
                _f(W, "fermo_nessuno", dal=sc["dal"], nessuno=ness)
                if sc.get("dal")
                else _f(W, "fermo_nessuno_senza_data", nessuno=ness)
            )
        else:
            riga = (
                _f(W, "fermo_su", su=su, dal=sc["dal"])
                if sc.get("dal")
                else _f(W, "fermo_su_senza_data", su=su)
            )
        c = _carta(W["carta_stallo"], [_r(riga, _pulisci(sc.get("cosa"), W) or None)], None, SP, W)
        if c:
            carte.append(c)
    gr = testa.get("grandezza")
    if isinstance(gr, dict):


        punti = gr.get("punti")
        taglia = gr.get("taglia_parola") or ""
        conti = [
            _uno_o_piu(W, base, n) if n == 1 else _f(W, base, n=n)
            for base, n in (
                ("grandezza_tappe", gr.get("tappe")),
                ("grandezza_figli", gr.get("figli")),
                ("grandezza_task", gr.get("task")),
            )
            if isinstance(n, int) and not isinstance(n, bool) and n > 0
        ]
        righe = [
            _r(
                taglia
                if gr.get("taglia") == "da_misurare" or not punti
                else _f(W, "grandezza_riga", taglia=taglia, punti=punti),
                ", ".join(conti) or None,
            )
        ]
        mc = gr.get("mancano") or {}
        if mc.get("frase"):
            righe.append(_r(mc["frase"]))
        for x in [*(mc.get("tappe") or []), *(mc.get("figli") or [])][:6]:
            righe.append(_r(x.get("nome") if isinstance(x, dict) else x))
        for x in (mc.get("criteri") or [])[:3]:
            righe.append(_r(_f(W, "mancano_criteri", testo=_pulisci(x, W))))
        c = _carta(W["carta_grandezza"], righe, None, SP, W)
        if c:
            c["nota"] = W.get("grandezza_aiuto")
            carte.append(c)
    au = testa.get("autonomia")
    if isinstance(au, list) and au:
        righe = []
        for x in au:
            if not isinstance(x, dict):
                continue
            da = x.get("da")
            nota = (
                _f(W, "autonomia_da_ruolo", ruolo=x["ruolo"])
                if da == "ruolo" and x.get("ruolo")
                else W.get("autonomia_da_" + str(da))
                or (W["autonomia_lettura"] if da == "lettura" else None)
            )
            righe.append(_r(_pulisci(x.get("testo") or x.get("cosa"), W), nota))
        c = _carta(W["carta_autonomia"], righe, None, SP, W, larga=True)
        if c:
            carte.append(c)
    utili = []
    ch = testa.get("chi") or {}
    if isinstance(ch, dict):
        ultima = ch.get("testo") if ch.get("vive") else (ch.get("chiuse") or "").split(", ")[0]
        if ultima:
            utili.append(_r(_f(W, "utili_sessione", nome=ultima)))
        if ch.get("passate"):
            utili.append(_r(ch["passate"]))
    if testa.get("prossima_tappa"):
        utili.append(_r(testa["prossima_tappa"]))
    c = _carta(W["carta_utili"], utili, None, SP, W)
    if c:
        c["nota"] = W["utili_aiuto"]
        carte.append(c)

    f_col = getattr(SP, "collegati_vista", None)
    if not callable(f_col):
        try:
            import sb_progetti_legami as _LG  # noqa: PLC0415

            f_col = getattr(_LG, "collegati_vista", None)

        except Exception:  # noqa: BLE001
            f_col = None
    if callable(f_col) and t.get("id") in P:
        try:
            ctx = {"P": P, "lingua": lingua_app(), "solo_owner": bool(riservata)}
            col = f_col(P[t["id"]], ctx)
        except Exception as e:  # noqa: BLE001
            sys.stderr.write(
                F(
                    f"progetti: collegati non letti: {type(e).__name__}: {e}\n",
                    f"projects: linked items not read: {type(e).__name__}: {e}\n",
                )[:300]
            )
            col = []
        righe = []
        for x in col or []:
            if not isinstance(x, dict):
                continue
            al = x.get("altro") if isinstance(x.get("altro"), dict) else x
            nome = al.get("nome") or al.get("id") or ""
            if al.get("codice"):
                nome = f"{al['codice']} · {nome}"
            forza = W.get("collegato_" + str(x.get("forza")), "")
            nota = " · ".join(y for y in (x.get("parola"), forza) if y)
            righe.append(
                _r(nome, nota or None, apre=al.get("id") if al.get("tipo") == "progetto" else None)
            )
        c = _carta(W["carta_collegamenti"], righe, None, SP, W, larga=True)
        if c:
            c["figura"] = "collegamenti"
            carte.append(c)
    return carte


def _grafo(
    t: dict, L: dict, tutte: dict, W: dict, fasi_it: list[str], task: dict | None = None
) -> dict | None:
    ""



    figli = [f for f in t.get("figli") or [] if isinstance(f, dict) and f.get("id")]
    if not figli:
        return None
    per_vecchio = {str(f.get("vecchio_id")): f["id"] for f in figli if f.get("vecchio_id")}
    ids = {f["id"] for f in figli}
    seq = _valore(L.get("sequenza")) or []
    linee = []
    for e in seq if isinstance(seq, list) else []:
        if not isinstance(e, dict):
            continue
        da = per_vecchio.get(str(e.get("da")), e.get("da"))
        a = per_vecchio.get(str(e.get("a")), e.get("a"))
        if da in ids and a in ids and da != a and {"da": da, "a": a} not in linee:
            linee.append({"da": da, "a": a})
    livello = dict.fromkeys(ids, 0)
    for _ in range(len(ids)):
        cambiato = False
        for e in linee:
            if livello[e["a"]] < livello[e["da"]] + 1 <= len(ids):
                livello[e["a"]] = livello[e["da"]] + 1
                cambiato = True
        if not cambiato:
            break
    colonne: list[list[dict]] = [[] for _ in range(max(livello.values()) + 1)]
    for f in figli:
        ft = tutte.get(f["id"]) or {}
        v = _valore(ft.get("fase"))
        k = fasi_it.index(v) if isinstance(v, str) and v in fasi_it else -1
        chiave = (ft.get("stato") or {}).get("chiave") or ""
        n_task, n_tue = _task_del_nodo(task, f["id"])
        colonne[livello[f["id"]]].append(
            {
                "id": f["id"],
                "nome": f.get("nome") or "",
                "fase": W["fasi_corte"][k] if k >= 0 else "",
                "fase_chiave": fasi_it[k] if k >= 0 else "",
                "valore": f.get("valore"),
                "stato": chiave,
                "fuori": bool(f.get("fuori")),


                "da_misurare": bool(f.get("da_misurare")) and f.get("valore") is None,
                "task_aperte": n_task,
                "task_tue": n_tue,
                "task_aiuto": _f(W, "nodo_task_aiuto", n=n_task, t=n_tue) if n_task else None,
            }
        )
    return {
        "titolo": W["carta_ordine"],
        "nota": W["carta_ordine_nota"] if linee else None,
        "colonne": colonne,
        "linee": linee,
    }


def _scheda_del_motore(SP, chiave: str, intera: bool = True) -> dict:
    ""



    t = SP.cmd_scheda(chiave)
    if not t.get("riservato") or not intera:
        return t
    P, _seg, R, ora, _imp = SP.leggi()
    pid = t["id"]
    p, c = P[pid], R["progetti"][pid]
    t = SP._con_forse(SP.testata(p, c, P), R, P)
    t.update(
        S=p["S"],
        L={
            k: dict(v, da_rileggere=k in c["da_rileggere"]) if isinstance(v, dict) else v
            for k, v in p["L"].items()
        },
        chiavi=p["chiavi"],
        attese_aperte=c["attese"]["aperte"],
        eventi=c["eventi"],
        fuori_campione=p["fuori_campione"],
        riservato=True,
        letto_alle=SP.iso(ora),
    )
    return t


def _chiave_legata(o: dict, chiavi_del_progetto: set) -> str | None:
    ""

    return next((k for k in o.get("chiavi") or [] if k in chiavi_del_progetto), None)


def _task_della_scheda(t: dict, task: dict | None, nomi: dict) -> dict | None:
    ""


    if task is None:
        return None
    vuoto = {"aperte": [], "chiuse": [], "conti": {"aperte": 0, "chiuse": 0}}
    mio = task.get(t["id"]) or vuoto
    aperte, chiuse = list(mio["aperte"]), list(mio["chiuse"])
    conti = dict(mio["conti"])
    per_figlio = []
    for f in t.get("figli") or []:
        fid = f.get("id") if isinstance(f, dict) else None
        if not fid or fid not in nomi or fid not in task:
            continue
        ft = task[fid]
        aperte += [dict(v, progetto_nome=nomi[fid]) for v in ft["aperte"]]
        chiuse += [dict(v, progetto_nome=nomi[fid]) for v in ft["chiuse"]]
        conti["aperte"] += ft["conti"]["aperte"]
        conti["chiuse"] += ft["conti"]["chiuse"]
        per_figlio.append({"id": fid, "nome": nomi[fid], "aperte": ft["conti"]["aperte"]})
    return {
        "aperte": aperte,
        "chiuse": chiuse,
        "conti": conti,
        "per_figlio": per_figlio,
        "filtro": t["id"],
    }



_VERSIONE = re.compile(r"^versione (\d+) della pagina «(.+)»$")
_VIRGOLETTE = re.compile(r"«([^»]+)»")


_VIRGOLETTE_EN = re.compile(r"“(.+)”")


def _tra_virgolette(testo: str) -> str:
    m = _VIRGOLETTE.search(testo or "") or _VIRGOLETTE_EN.search(testo or "")
    return m.group(1) if m else ""


def storia(SP, t: dict, W: dict, nascoste=frozenset(), nomi_nascosti=()) -> list[dict]:
    ""









    voci = []
    pagine: dict[tuple, dict] = {}
    turni: dict[tuple, dict] = {}
    for e in t.get("eventi") or []:
        if not isinstance(e, dict) or e.get("tipo") == "detto":
            continue
        if e.get("sessione") and e["sessione"] in nascoste:
            continue
        d = SP._dt(e.get("quando"))
        giorno = d.astimezone(SP._fuso()).date() if d else None
        cosa = str(e.get("cosa") or "")
        m = _VERSIONE.match(cosa)
        if m and giorno:
            g = pagine.setdefault((giorno, m.group(2)), {"numeri": [], "quando": e.get("quando")})
            g["numeri"].append(int(m.group(1)))
            if (SP._dt(g["quando"]) or d) <= d:
                g["quando"] = e.get("quando")
            continue
        if e.get("tipo") in ("sessione", "turno") and e.get("sessione") and giorno:
            g = turni.setdefault(
                (giorno, e["sessione"]),
                {"nome": _tra_virgolette(cosa), "n": 0, "quando": e.get("quando")},
            )
            g["n"] += 1
            if (SP._dt(g["quando"]) or d) <= d:
                g["quando"] = e.get("quando")
            continue
        link = e.get("pr") if isinstance(e.get("pr"), str) else None
        voci.append(
            (
                e.get("quando"),
                {
                    "testo": _copri(_pulisci(cosa, W), nomi_nascosti, W),
                    "tipo": e.get("tipo"),
                    "chi": None,
                    "link": link if link and link.startswith(("http://", "https://")) else None,
                },
            )
        )
    for (_g, titolo), g in pagine.items():
        a, b = min(g["numeri"]), max(g["numeri"])
        testo = (
            _f(W, "storia_versione", n=a, titolo=titolo)
            if a == b
            else _f(W, "storia_versioni", a=a, b=b, titolo=titolo)
        )
        voci.append(
            (
                g["quando"],
                {"testo": _pulisci(testo, W), "tipo": "pagina", "chi": None, "link": None},
            )
        )
    for (_g, _sid), g in turni.items():
        testo = (
            _f(W, "storia_sessione", nome=g["nome"]) if g["nome"] else W["storia_sessione_senza"]
        )
        voci.append(
            (
                g["quando"],
                {
                    "testo": _copri(testo, nomi_nascosti, W),
                    "tipo": "sessione",
                    "chi": None,
                    "link": None,
                },
            )
        )
    try:
        registro = SP.storia_registro(t["id"])
    except SP.Errore:
        registro = []
    for v in registro:
        voci.append(
            (
                v.get("quando"),
                {
                    "testo": _pulisci(v.get("testo"), W),
                    "tipo": v.get("tipo"),
                    "chi": v.get("chi") or None,
                    "link": None,
                },
            )
        )
    zero = SP._dt("1970-01-01T00:00:00+00:00")
    voci.sort(key=lambda x: SP._dt(x[0]) or zero, reverse=True)
    out = []
    for quando, v in voci[:STORIA_MAX]:
        if not v["testo"]:
            continue
        d = SP._dt(quando)
        locale = d.astimezone(SP._fuso()) if d else None
        v.update(

            quando=(
                _giorno_corto(quando[:10], W)
                if v.get("tipo") == "tema" and isinstance(quando, str) and len(quando) >= 10
                else _quando(SP, quando, W)
            ),
            iso=SP.iso(d) if d else None,
            giorno=f"{locale.day} {W['mesi'][locale.month - 1]}" if locale else None,
        )
        out.append(v)
    return out


def storia_del_progetto(chiave: str, fresca: bool = False) -> dict:
    ""
    SP = _motore()
    W = _parole()
    nell_app = _riservati_nell_app()
    with _una_lettura(SP, riusa=not fresca) as P:
        t = _scheda_del_motore(SP, chiave, nell_app)
        if SP._riservato_su(P, t["id"]) and not nell_app:
            return {"ok": False, "errore": W["scheda_errore"]}
        nascoste = set() if SP._riservato_su(P, t["id"]) else _nascoste_qui(SP, P, t["id"])
        nomi_nascosti = _nomi_di_sessioni(SP.leggi()[1], nascoste)
    return {
        "ok": True,
        "id": t["id"],
        "storia": storia(SP, t, W, nascoste, nomi_nascosti),
        "lettura_riusata": _ULTIMA_LETTURA["riusata"],
    }


def _nascoste_qui(SP, P: dict, pid: str) -> set:
    ""


    mie = set((P.get(pid) or {}).get("chiavi") or [])
    return {sid for sid in _sessioni_riservate(SP, P) if f"sessione:{sid}" not in mie}


def _nomi_di_sessioni(segnali: dict, sids: set) -> list[str]:
    ""
    nomi = set()
    for s in (segnali or {}).get("sessioni") or []:
        if isinstance(s, dict) and s.get("sid") in sids:
            for k in ("nome", "titolo_pannello"):
                if isinstance(s.get(k), str) and len(s[k].strip()) >= 3:
                    nomi.add(s[k].strip())
    return sorted(nomi, key=len, reverse=True)


def _copri(testo, nomi: list[str], W: dict):
    ""




    if not isinstance(testo, str) or not nomi:
        return testo
    for n in nomi:
        testo = testo.replace(f"«{n}»", W["sessione_riservata"])

        testo = testo.replace(f"“{n}”", W["sessione_riservata"])
    return testo


def scheda(chiave: str, fresca: bool = False) -> dict:
    ""

    SP = _motore()
    W = _parole()
    nell_app = _riservati_nell_app()
    with _una_lettura(SP, riusa=not fresca) as P:
        t = _scheda_del_motore(SP, chiave, nell_app)


        if SP._riservato_su(P, t["id"]) and not nell_app:
            return {"ok": False, "errore": W["scheda_errore"]}

        pt = _scheda_del_motore(SP, t["padre"]) if t.get("padre") and t["padre"] in P else None


        tutte_le_testate = SP.cmd_elenco().get("progetti") or []
        tutte = {x["id"]: x for x in tutte_le_testate} if t.get("figli") else {}

        calcolato = SP.leggi()[2]["progetti"].get(t["id"]) or {}
        segnali_letti = SP.leggi()[1]
        legate_ris = _legate_ai_riservati(SP, P, SP.leggi()[2].get("progetti") or {})


    riservata = SP._riservato_su(P, t["id"])
    nascoste_qui: set = set()
    nomi_nascosti: list[str] = []
    if not riservata:
        t = _senza_figli_riservati(SP, P, t)

        nascoste_qui = _nascoste_qui(SP, P, t["id"])
        nomi_nascosti = _nomi_di_sessioni(segnali_letti, nascoste_qui)
        t = dict(
            t,
            sessioni=[s for s in t.get("sessioni") or [] if s.get("sessione") not in nascoste_qui],
        )
    nomi = {
        pid: p.get("nome") or ""
        for pid, p in P.items()
        if riservata or not SP._riservato_su(P, pid)
    }
    funzioni = _aree_dei_moduli(SP)
    a = _area(t["padre"], pt, P, funzioni, W) if pt else _area(t["id"], t, P, funzioni, W)
    L = t.get("L") or {}
    S = t.get("S") or {}
    figli_ids = [f["id"] for f in t.get("figli") or [] if isinstance(f, dict) and f.get("id")]


    discendenti = _discendenti(t, tutte)
    task = _task_dei_progetti([t["id"], *figli_ids, *discendenti])
    chiavi_figli: dict = {}
    if figli_ids:
        sotto = {pid: tutte[pid] for pid in discendenti}
        sotto[t["id"]] = t
        chiavi_figli = _chiavi_ordine(SP, sotto, P, task, W)
        t = dict(t, figli=_in_ordine(t["figli"], chiavi_figli, _id_figlio))
    dentro = _dai_figli(t, tutte)


    SV = _vista_mod()
    tagli = (
        _tagli(SV, [x for x in tutte_le_testate if not SP._riservato_su(P, x.get("id"))])
        if SV
        else None
    )
    vista = _vista_di(
        SP,
        t,
        W,
        task=task.get(t["id"]) if isinstance(task, dict) else None,
        P=P,
        tagli=tagli,
        dentro=_testate_dentro(t, tutte),
    )
    testa = testata(
        SP,
        t,
        L,
        a["nome"],
        nomi,
        W,
        _fasi_italiane(),
        dentro,
        task=task.get(t["id"]) if isinstance(task, dict) else None,
        nascoste=frozenset() if riservata else _sessioni_riservate(SP, P),
        forti=(P.get(t["id"]) or {}).get("forti") or (),
        S=S,
        vista=vista,
    )


    chiavi_del_progetto = set((P.get(t["id"]) or {}).get("chiavi") or [])
    legate = {
        (o.get("tipo"), o.get("dove")): _chiave_legata(o, chiavi_del_progetto)
        for o in [*(calcolato.get("pagine") or []), *(calcolato.get("cartelle") or [])]
        if isinstance(o, dict)
    }
    q = lambda k: L.get(k) if isinstance(L.get(k), dict) else None  # noqa: E731



    righe_att = []
    for x in t.get("attese_aperte") or []:
        if not isinstance(x, dict):
            continue
        te = _e_te(x.get("chi"))
        v = _vista_attesa(
            SP,
            x,
            W,
            "te" if te else "altri",
            W["aspetta_te"] if te else _f(W, "aspetta", chi=x.get("chi")),
        )
        righe_att.append(
            _r(
                v["testo"],
                " · ".join(y for y in (v["etichetta"], v["quando"], v["fonte"]) if y),
                colore=v["tipo"],
            )
        )
    for ft, fa in dentro:
        v = _vista_attesa(SP, fa, W, "dentro", _f(W, "aspetta_dentro_uno"))
        righe_att.append(
            _r(
                f"{ft.get('nome') or ''} · {v['testo']}",
                " · ".join(y for y in (v["etichetta"], v["quando"]) if y),
                colore="dentro",
                apre=ft.get("id"),
            )
        )
    for x in (t.get("attese") or {}).get("forse_tue") or []:
        if isinstance(x, dict):
            v = _vista_attesa(SP, x, W, "forse", W["forse_te"])
            righe_att.append(
                _r(
                    v["testo"],
                    " · ".join(y for y in (v["etichetta"], v["quando"], v["nota"]) if y),
                    colore="forse",
                )
            )
    for x in (t.get("attese") or {}).get("proposte_aperte") or []:
        if isinstance(x, dict):
            v = _vista_attesa(SP, x, W, "proposta", W["proposta"])
            righe_att.append(
                _r(
                    v["testo"],
                    " · ".join(y for y in (v["etichetta"], v["quando"]) if y),
                    colore="proposta",
                )
            )
    for x in (t.get("attese") or {}).get("hai_risposto") or []:
        if isinstance(x, dict):
            g = _quando(SP, x.get("hai_risposto_il"), W)
            righe_att.append(
                _r(_pulisci(x.get("che_cosa"), W), _f(W, "hai_risposto", quando=g) if g else None)
            )






    def qs(k):
        s = S.get(k)
        if isinstance(s, dict) and not _vuoto(_valore(s)):
            return s, "S"
        return q(k), "L"

    c_scopo, st_scopo = qs("scopo")
    c_ob, st_ob = qs("obiettivo")
    c_out, st_out = qs("output_atteso")
    c_qc, st_qc = qs("quando_chiuso")
    scopo = _valore(c_scopo) or {}
    righe_scopo = []
    if isinstance(scopo, dict):
        righe_scopo.append(_r(scopo.get("testo")))
        for c in (scopo.get("parole_owner") or [])[:3]:
            if isinstance(c, dict):
                d = c.get("data")
                g = _quando(SP, d.get("iso") if isinstance(d, dict) else d, W) if d else None
                righe_scopo.append(
                    _r(
                        sb_forma.virgolette(str(c.get("testo") or "").strip("«»")),
                        " · ".join(x for x in (g, c.get("fonte")) if x),
                        citazione=True,
                    )
                )
    elif isinstance(scopo, str):
        righe_scopo.append(_r(scopo))
    ob = _valore(c_ob)
    righe_ob = [_r(_testo(ob))] if ob else []
    qc = _valore(c_qc)
    righe_qc = _lista(qc.get("criteri") if isinstance(qc, dict) else qc, W, segna_proposto=False)
    an = _valore(q("analisi")) or {}
    righe_an = [
        _r(d.get("domanda"), d.get("dove"), segno="si" if d.get("risposta") else "no")
        for d in (an.get("domande") or [] if isinstance(an, dict) else [])
        if isinstance(d, dict)
    ]
    dv = _valore(q("divisione")) or {}
    righe_dv = []
    if isinstance(dv, dict) and dv.get("proposta") not in (None, "", "nessuna"):
        righe_dv.append(_r(dv.get("perche")))
        righe_dv += [
            _r(f.get("nome"), f.get("cosa")) for f in dv.get("figli") or [] if isinstance(f, dict)
        ]
    righe_adesso = (
        [
            _r(x.get("cosa"), x.get("chi")) if isinstance(x, dict) else _r(x)
            for x in (_valore(q("adesso")) or [])
        ]
        if isinstance(_valore(q("adesso")), list)
        else _lista(q("adesso"), W)
    )




    at = testa.get("attesa") or {}
    gia_detta = {_pulisci(at.get("testo"), W)} if at.get("testo") else set()
    tolta = False
    righe_att_altre = []
    for r in righe_att:
        if not tolta and _pulisci(r.get("testo"), W) in gia_detta:
            tolta = True
            continue
        righe_att_altre.append(r)


    panoramica = [
        _carta(
            W["carta_scopo"],
            righe_scopo,
            c_scopo,
            SP,
            W,
            larga=True,
            proposto=st_scopo == "L",
            parole_tue=st_scopo == "S",
            in_testata="scopo",
        ),
        _carta(
            W["carta_obiettivo"],
            righe_ob,
            c_ob,
            SP,
            W,
            proposto=st_ob == "L",
            parole_tue=st_ob == "S",
            in_testata="obiettivo",
        ),
        _carta(
            W["carta_output"],
            _lista(c_out, W, segna_proposto=False),
            c_out,
            SP,
            W,
            proposto=st_out == "L",
            parole_tue=st_out == "S",
            in_testata="esce",
        ),



        _carta(
            W["carta_chiuso"],
            righe_qc,
            c_qc,
            SP,
            W,
            proposto=st_qc == "L",
            parole_tue=st_qc == "S",
            in_testata="chiuso",
        ),
        _carta(W["carta_attese"], righe_att_altre, None, SP, W, larga=True),
        _carta(W["carta_adesso"], righe_adesso, q("adesso"), SP, W, larga=True),
        _carta(W["carta_analisi"], righe_an, q("analisi"), SP, W, larga=True),
        _carta(W["carta_dividere"], righe_dv, q("divisione"), SP, W, larga=True),
    ]



    panoramica = [*_carte_nuove(SP, t, testa, W, P, riservata), *panoramica]
    if not any(c and not c.get("in_testata") and c.get("righe") for c in panoramica):
        panoramica.append(
            _carta(W["sez_panoramica"], [_r(W["panoramica_in_alto"])], None, SP, W, larga=True)
        )


    pc = t.get("percentuale") or {}
    righe_tappe = []
    for tp in pc.get("tappe") or []:
        if not isinstance(tp, dict):
            continue
        quota = float(tp.get("quota") or 0) if isinstance(tp.get("quota"), int | float) else 0.0

        avviata = quota <= 0 and tp.get("stato") in SP.STATI_IN_CORSO
        st = (
            W["tappa_fatta"]
            if quota >= 1
            else (
                W["tappa_meta"]
                if quota > 0
                else W["tappa_avviata"]
                if avviata
                else W["tappa_da_fare"]
            )
        )
        prova = tp.get("conta") == "con prova"
        nota = " · ".join(
            x
            for x in (
                W.get("peso_" + str(tp.get("peso")), ""),
                W["tappa_con_prova"] if prova else W["tappa_dichiarata"],
                W["tappa_esterna"] if tp.get("esterna") else "",
            )
            if x
        )
        righe_tappe.append(
            _r(
                tp.get("nome"),
                nota,
                quota=max(0.0, min(1.0, quota)),
                peso=float(PESI.get(tp.get("peso"), 1)),
                stato=st,
                tipo="prova" if prova else "dichiarata",
            )
        )
    tappe = [_carta(W["carta_tappe"], righe_tappe, q("tappe"), SP, W, larga=True)]


    pe = _valore(q("persone")) or {}
    righe_pe = []
    if isinstance(pe, dict):
        for k in ("sponsor", "chi_decide"):
            if pe.get(k):
                righe_pe.append(_r(_testo(pe[k]), W[k]))
        for k in ("chi_gestisce", "ci_lavorano"):
            for x in pe.get(k) or []:
                righe_pe.append(_r(_testo(x), W[k]))
        for x in pe.get("stakeholder") or []:
            if isinstance(x, dict):
                righe_pe.append(
                    _r(x.get("chi"), " · ".join(y for y in (W["stakeholder"], x.get("ruolo")) if y))
                )
            else:
                righe_pe.append(_r(x, W["stakeholder"]))
    dec = S.get("decisioni") if isinstance(S.get("decisioni"), dict) else None
    righe_dec = []
    for d in (_valore(dec) or []) if dec else []:
        if isinstance(d, dict):
            dd = d.get("data")
            righe_dec.append(
                _r(
                    d.get("testo"),
                    _quando(SP, dd.get("iso") if isinstance(dd, dict) else dd, W) if dd else None,
                )
            )
    sca = S.get("scadenze") if isinstance(S.get("scadenze"), dict) else None
    righe_sca = []
    for d in (_valore(sca) or []) if sca else []:
        if isinstance(d, dict):
            dd = d.get("data")
            righe_sca.append(
                _r(
                    d.get("cosa"),
                    _quando(SP, dd.get("iso") if isinstance(dd, dict) else dd, W) if dd else None,
                )
            )
    persone = [
        _carta(W["carta_persone"], righe_pe, q("persone"), SP, W),
        _carta(W["carta_decisioni"], righe_dec, None, SP, W, larga=True),
        _carta(W["carta_scadenze"], righe_sca, None, SP, W),
    ]




    righe_pag = [
        _r(
            p.get("titolo"),
            _quando(SP, p.get("ultima"), W),
            link=p.get("dove"),
            slega=legate.get(("pagina", p.get("dove"))),
        )
        for p in t.get("pagine") or []
    ]
    righe_ses = [
        _r(
            _nome_sessione(s, SP),
            " · ".join(
                x
                for x in (
                    W["sessione_viva"] if s.get("viva") else W["sessione_chiusa"],
                    None if s.get("forte") else W["sessione_debole"],
                    _quando(SP, s.get("ultima"), W),
                )
                if x
            ),
            slega=f"sessione:{s['sessione']}" if s.get("sessione") else None,
        )
        for s in t.get("sessioni") or []
    ]

    righe_car = [
        _r(_pulisci(c, W) or c, None, link=c, slega=legate.get(("cartella", c)))
        for c in t.get("cartelle") or []
        if isinstance(c, str)
    ]


    righe_repo = [
        _r(
            r.get("titolo"),
            None,
            link=r.get("dove"),
            slega=f"repo:{r.get('titolo')}"
            if f"repo:{r.get('titolo')}" in chiavi_del_progetto
            else None,
        )
        for r in calcolato.get("repo") or []
        if isinstance(r, dict) and r.get("titolo")
    ]


    gia = {r["testo"] for r in righe_repo}
    for k in sorted(chiavi_del_progetto):
        if isinstance(k, str) and k.startswith("repo:") and k.split(":", 1)[1] not in gia:
            nome_r = k.split(":", 1)[1]
            righe_repo.append(_r(nome_r, None, link=f"https://github.com/{nome_r}", slega=k))
    righe_link = [
        _r(x["titolo"], x["etichetta"], link=x["dove"] if (x["web"] or x["cartella"]) else None)
        for x in _link(t, W)
        if x["etichetta"]
        not in (W["link_Pagina"], W["link_Cartella"], W["link_Sessione"])
        + ((W["link_Repo"],) if righe_repo else ())
    ]



    righe_temi = _righe_dei_temi(
        [
            x
            for x in t.get("temi") or []
            if isinstance(x, dict)
            and (riservata or x.get("chiave") not in (legate_ris.get("chiavi") or {}))
        ],
        W,
    )
    materiali = [
        _carta(
            W["carta_documentazione"],
            _lista(q("documentazione"), W),
            q("documentazione"),
            SP,
            W,
            larga=True,
        ),
        _carta(W["carta_requisiti"], _lista(q("requisiti"), W), q("requisiti"), SP, W, larga=True),

        _carta(W["carta_pagine"], righe_pag, None, SP, W, aggiungi="pagine"),
        _carta(W["carta_sessioni"], righe_ses, None, SP, W, aggiungi="sessioni"),
        _carta(W["carta_riunioni"], righe_temi, None, SP, W, larga=True),
        _carta(
            W["carta_cartelle"],
            righe_car,
            None,
            SP,
            W,
            larga=True,
            aggiungi="cartelle",
        ),
        _carta(
            W.get("carta_repo") or W["link_Repo"],
            righe_repo,
            None,
            SP,
            W,
            aggiungi="repo",
        ),
        _carta(W["carta_link"], righe_link, None, SP, W),
    ]


    per = _valore(q("perimetro")) or {}
    righe_per = []
    if isinstance(per, dict):
        righe_per = [_r(_testo(x), W["dentro_perimetro"]) for x in per.get("dentro") or []]
        righe_per += [_r(_testo(x), W["fuori_perimetro"]) for x in per.get("fuori") or []]
    fonti = sorted(
        {
            f
            for v in L.values()
            if isinstance(v, dict)
            for f in v.get("fonti") or []
            if isinstance(f, str)
        }
    )
    righe_ril = [
        _r(W["campi"].get(c, c)) for c in t.get("da_rileggere") or [] if isinstance(c, str)
    ]
    carta_ril = _carta(W["carta_rileggere"], righe_ril, None, SP, W, larga=True)
    if carta_ril:
        carta_ril["nota"] = W["rileggere_nota"]
    dettagli = [
        carta_ril,
        _carta(W["carta_perimetro"], righe_per, q("perimetro"), SP, W, larga=True),
        _carta(W["carta_vincoli"], _lista(q("vincoli"), W), q("vincoli"), SP, W),
        _carta(W["carta_rischi"], _lista(q("rischi"), W), q("rischi"), SP, W),
        _carta(W["carta_dipende"], _lista(q("dipende_da"), W), q("dipende_da"), SP, W),
        _carta(W["carta_blocca"], _lista(q("blocca"), W), q("blocca"), SP, W),
        _carta(
            W["carta_come"], _lista(q("come_si_lavora"), W), q("come_si_lavora"), SP, W, larga=True
        ),

        _carta(W["carta_fonti"], [_r(_pulisci(f, W) or f) for f in fonti], None, SP, W, larga=True),
    ]



    sezioni = [{"titolo": W["sez_panoramica"], "carte": [c for c in panoramica if c]}]
    figli = [f for f in t.get("figli") or [] if isinstance(f, dict)]
    if figli:
        righe_f = [
            _r(
                f.get("nome"),
                " · ".join(
                    x
                    for x in (

                        _nome_priorita((chiavi_figli.get(f.get("id")) or {}).get("livello")),
                        f.get("stato"),

                        _f(W, "peso_figlio", peso=f"{float(f['peso']):g}")
                        if f.get("peso")
                        else None,
                    )
                    if x
                ),
                quota=max(0.0, min(1.0, (f.get("valore") or 0) / 100)),
                valore=f.get("valore"),
                apre=f.get("id"),
            )
            for f in figli
            if not f.get("fuori")
        ]
        sezioni.append(
            {
                "titolo": W["sez_dentro"],
                "grafo": _grafo(t, L, tutte, W, _fasi_italiane(), task),
                "carte": [
                    c for c in [_carta(W["carta_dentro"], righe_f, None, SP, W, larga=True)] if c
                ],
            }
        )
    for titolo, carte in (
        (W["sez_tappe"], tappe),
        (W["sez_persone"], persone),
        (W["sez_materiali"], materiali),
        (W["sez_dettagli"], dettagli),
    ):
        carte = [c for c in carte if c]
        if carte:
            sezioni.append({"titolo": titolo, "carte": carte})
    righe_storia = storia(SP, t, W, nascoste_qui, nomi_nascosti)


    if not riservata and not _riservati_nell_app():
        tracce = _tracce_dei_riservati(legate_ris)
        for sz in sezioni:
            for c in sz["carte"]:
                c["righe"] = [r for r in c["righe"] if not _ha_traccia(r, tracce)]
        testa["link"] = [x for x in testa.get("link") or [] if not _ha_traccia(x, tracce)]
        righe_storia = [r for r in righe_storia if not _ha_traccia(r, tracce)]
    return {
        "ok": True,
        "id": t["id"],
        "letto_alle": t.get("letto_alle"),
        "testata": testa,
        "sezioni": sezioni,

        "task": _task_della_scheda(t, task, nomi),
        "storia": righe_storia,
        "riservato": bool(riservata),

        "lettura_riusata": _ULTIMA_LETTURA["riusata"],
    }







VERBI: dict[str, tuple] = {
    "chiudi": (
        2,
        {"--prova", "--residuo", "--in", "--era", "--spostati", "--riporta-in"},
        {"--sposta-chiave"},
        set(),
    ),
    "riapri": (1, {"--perche", "--era"}, set(), {"--riporta"}),
    "pausa": (1, {"--era"}, set(), set()),
    "riprendi": (1, {"--era"}, set(), set()),
    "tieni": (1, {"--era"}, set(), set()),
    "lega": (2, set(), set(), {"--debole", "--sposta"}),
    "slega": (2, set(), set(), {"--debole", "--sposta"}),
    "ritira": (2, {"--riporta-in", "--torna"}, set(), set()),
    "nasce": (1, {"--padre", "--area", "--dove"}, {"--da", "--da-candidato"}, {"--sposta"}),
    "dice": (3, {"--fonte", "--data"}, set(), {"--aggiungi", "--togli"}),
    "scarta": (None, set(), set(), set()),
    "ripesca": (None, set(), set(), set()),
}



COMUNI = {"--gesto", "--via", "--annulla-di"}


class _Uso(Exception):
    ""


def _argomenti(verbo: str, args: list[str]) -> tuple[list[str], dict]:
    n, valori, ripetute, senza = VERBI[verbo]
    pos: list[str] = []
    op: dict = {}
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--") and len(a) > 2:
            if a in senza:
                op[a] = True
                i += 1
                continue
            if a in valori or a in ripetute or a in COMUNI:
                if i + 1 >= len(args):
                    raise _Uso(a)
                if a in ripetute:
                    op.setdefault(a, []).append(args[i + 1])
                else:
                    op[a] = args[i + 1]
                i += 2
                continue
            raise _Uso(a)
        pos.append(a)
        i += 1
    if (n is None and not pos) or (n is not None and len(pos) != n):
        raise _Uso(verbo)
    return pos, op


def _nome_dopo(SP, pid) -> str:
    ""
    if not pid:
        return ""
    try:
        p = SP.proiezione(SP.eventi()).get(pid)
    except SP.Errore:
        return ""
    return str((p or {}).get("nome") or "")


def _priorita_dopo(SP, pid) -> dict | None:
    ""
    if not pid:
        return None
    try:
        p = SP.proiezione(SP.eventi()).get(pid)
    except SP.Errore:
        return None
    return SP.priorita_di(p) if p else None


def _esito(W: dict, verbo: str, r: dict, nome: str) -> str:
    ""
    if r.get("gia_fatto"):
        return W["esito_gia_fatto"]
    if not r.get("cambiato"):
        return W["esito_niente"]
    if verbo == "chiudi":
        return _f(
            W,
            "esito_chiudi",
            nome=nome,
            tipo=_parola_tipo(W, (r.get("chiuso") or {}).get("valore")),
        )
    if verbo == "lega" and r.get("debole"):
        return _f(W, "esito_lega_debole", nome=nome)
    detto = r.get("detto") if isinstance(r.get("detto"), dict) else {}
    if verbo == "dice" and isinstance(detto.get("priorita"), dict):

        n = detto["priorita"].get("valore")
        if n in (0, 1, 2, 3):
            return _f(W, "esito_priorita", nome=nome, p=f"P{n}")
        proposta = r.get("_priorita_dopo")
        if isinstance(proposta, dict) and proposta.get("livello") in (0, 1, 2, 3):
            return _f(W, "esito_priorita_tolta", nome=nome, p=f"P{proposta['livello']}")
        return _f(W, "esito_priorita_nessuna", nome=nome)
    return _f(W, "esito_" + verbo, nome=nome)


def _senza_id_nulli(xs) -> list[dict]:
    ""
    return [r for x in xs or [] if isinstance(x, dict) and (r := _rif(x.get("id"), x.get("nome")))]


def gesto(verbo: str, args: list[str]) -> dict:
    ""


    SP = _motore()
    W = _parole()
    pos, op = _argomenti(verbo, args)
    g = {"via": SP.VIA_APP, "gesto": op.get("--gesto")}
    if op.get("--annulla-di"):
        g["annulla_di"] = op["--annulla-di"]


    for opzione, kw in (("--riporta-in", "riporta_in"), ("--torna", "torna")):
        if op.get(opzione):
            g[kw] = op[opzione]
    da = SP.DA_PERSONA
    try:
        if verbo == "chiudi":
            spostati = None
            if op.get("--spostati"):
                try:
                    spostati = json.loads(op["--spostati"])
                except ValueError:
                    raise SP.Errore(
                        F("«spostati» non si legge", "“spostati” cannot be read"),
                        codice="valore_non_valido",
                    ) from None
            r = SP.cmd_chiudi(
                pos[0],
                pos[1],
                op.get("--prova", ""),
                op.get("--residuo", ""),
                op.get("--in"),
                da,
                era=op.get("--era"),
                sposta_chiavi=op.get("--sposta-chiave", []),
                spostati=spostati,
                **g,
            )
        elif verbo == "riapri":
            r = SP.cmd_riapri(
                pos[0],
                op.get("--perche"),
                da,
                era=op.get("--era"),
                riporta=bool(op.get("--riporta")),
                **g,
            )
        elif verbo in ("pausa", "riprendi"):
            r = SP.cmd_pausa(pos[0], verbo == "pausa", da, era=op.get("--era"), **g)
        elif verbo == "tieni":
            r = SP.cmd_tieni(pos[0], da, era=op.get("--era"), **g)
        elif verbo in ("lega", "slega"):
            r = SP.cmd_lega(
                pos[0],
                pos[1],
                bool(op.get("--debole")),
                verbo == "slega",
                da,
                sposta=bool(op.get("--sposta")),
                **g,
            )
        elif verbo == "ritira":
            r = SP.cmd_ritira(pos[0], pos[1], da, **g)
        elif verbo == "nasce":
            r = SP.cmd_nasce(
                pos[0],
                op.get("--padre"),
                [*op.get("--da", []), *op.get("--da-candidato", [])],
                da,
                area=op.get("--area"),
                dove=op.get("--dove"),
                sposta=bool(op.get("--sposta")),
                **g,
            )
        elif verbo == "dice":
            r = SP.cmd_dice(
                pos[0],
                pos[1],
                pos[2],
                op.get("--fonte") or SP.VIA_APP,
                op.get("--data"),
                da,
                aggiungi=bool(op.get("--aggiungi")),
                togli=bool(op.get("--togli")),

                dall_app=_dall_app(),
                **g,
            )
        else:
            r = SP.cmd_scarta(pos, da, ripesca=verbo == "ripesca", **g)
    except SP.Errore as e:
        return _rifiuto(W, e)
    out = dict(r)
    out["ok"] = True
    out["annulla"] = ["progetti", *r["annulla"]] if r.get("annulla") else None
    st = r.get("stato")
    if isinstance(st, dict):
        out["stato"] = dict(
            st, dal=_f(W, "dal", quando=_quando(SP, st["dal"], W)) if st.get("dal") else None
        )
    if r.get("stato_s"):
        out["gesti"] = gesti_di(r["stato_s"])
    if "forte_su" in out:
        out["forte_su"] = _senza_id_nulli(out["forte_su"])
    if verbo == "dice" and pos[1] == "priorita" and r.get("cambiato"):

        out["_priorita_dopo"] = _priorita_dopo(SP, r.get("id"))
    out["esito"] = _esito(W, verbo, out, _nome_dopo(SP, r.get("id")))
    out.pop("_priorita_dopo", None)
    return out


def _rifiuto(W: dict, e) -> dict:
    ""

    codice = getattr(e, "codice", None)
    dati = dict(getattr(e, "dati", None) or {})
    if codice == "non_trovato" and dati.get("righe_saltate"):
        frase = W["errore_non_letto"]
    elif codice == "forte_altrove":
        nomi = [x["nome"] for x in _senza_id_nulli(dati.get("forte_su"))]
        frase = _f(W, "errore_forte_altrove", nomi=", ".join(sb_forma.virgolette(n) for n in nomi))
    elif codice == "non_trovato":
        frase = W["non_trovato"]
    else:
        frase = W.get(f"errore_{codice}") if codice else None
    out = {
        "ok": False,
        "errore": frase or W["errore_gesto"],
        "codice": codice,
        "dettaglio": str(e)[:300],
    }
    for k, v in dati.items():
        out[k] = _senza_id_nulli(v) if k == "forte_su" else v
    return out





def _riservati_nell_app() -> bool:
    ""



    return _dall_app() and not os.environ.get("SB_PROGETTI_DIR")


def _dall_app() -> bool:
    ""




    return (
        os.environ.get("SB_APP_RUN_UNICO") == "1"
        and os.path.basename(sys.argv[0] if sys.argv else "")
        in ("sb-motore.py", "sb-app.py", "sb_progetti_comandi.py")
        and not os.isatty(0)
        and _segno_dell_app()
    )


def _cartella_segni() -> str:
    ""

    try:
        base = os.confstr(65537)
    except (ValueError, OSError):
        base = None
    if not base:
        import tempfile  # noqa: PLC0415

        base = tempfile.gettempdir()
    return os.path.join(base, "secondbrain-segni")


def _segno_ricevuto() -> str:
    ""


    if QUI not in sys.path:
        sys.path.insert(0, QUI)
    try:
        import sb_segno_app  # noqa: PLC0415
    except ImportError:
        return os.environ.pop("SB_APP_SEGNO", "") or ""
    return sb_segno_app.prendi()





_APP_NEL_PACCHETTO = re.compile(r"/([^/]+)\.app/Contents/MacOS/([^/]+)$")
_APP_DELL_ALBERO = re.compile(r"/tools/secondbrain/app/\.build/(?:[^/]+/)*SecondBrain$")


def _eseguibile(pid: int) -> str | None:
    ""

    import ctypes  # noqa: PLC0415

    try:
        lib = ctypes.CDLL("/usr/lib/libproc.dylib")
        buf = ctypes.create_string_buffer(4096)
        n = lib.proc_pidpath(ctypes.c_int(pid), buf, ctypes.c_uint32(len(buf)))
    except (OSError, AttributeError, ValueError):
        return None
    return os.fsdecode(buf.raw[:n]) if n > 0 else None




_POSTI_DEL_PACCHETTO = (
    "/Applications/",
    os.path.expanduser("~/Library/Application Support/local.sbk.secondbrain/in-arrivo.noindex")
    + "/",
)


def _e_l_app(percorso: str) -> bool:
    ""




    if _APP_DELL_ALBERO.search(percorso):
        return bool(os.environ.get("SB_PROGETTI_DIR"))
    m = _APP_NEL_PACCHETTO.search(percorso)
    if not m or not percorso.startswith(_POSTI_DEL_PACCHETTO):
        return False
    nomi = {"SecondBrain"}
    try:
        if QUI not in sys.path:
            sys.path.insert(0, QUI)

        import sb_nome_app  # noqa: PLC0415

        nomi.add(str(sb_nome_app.SIGLA))

    except Exception:  # noqa: BLE001,S110
        pass
    return m.group(1) in nomi and m.group(2) in nomi


def _padre_e_l_app(pid: int) -> bool:
    ""




    if pid <= 1 or pid != os.getppid():
        return False
    percorso = _eseguibile(pid)
    return bool(percorso) and _e_l_app(percorso)


def _segno_dell_app() -> bool:
    ""






    import stat  # noqa: PLC0415

    pid, _, segno = _segno_ricevuto().partition(":")
    if not pid.isdigit() or len(segno) < 32:
        return False
    if not _padre_e_l_app(int(pid)):
        return False
    cartella = _cartella_segni()
    try:
        sc = os.lstat(cartella)
        if (
            not stat.S_ISDIR(sc.st_mode)
            or sc.st_uid != os.getuid()
            or stat.S_IMODE(sc.st_mode) & 0o077
        ):
            return False
        fd = os.open(os.path.join(cartella, pid), os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return False
    try:
        sf = os.fstat(fd)
        if (
            not stat.S_ISREG(sf.st_mode)
            or sf.st_uid != os.getuid()
            or stat.S_IMODE(sf.st_mode) != 0o600
        ):
            return False
        vero = os.read(fd, 4096).decode("utf-8", "replace").strip()
    except OSError:
        return False
    finally:
        os.close(fd)
    import hmac  # noqa: PLC0415

    return len(vero) >= 32 and hmac.compare_digest(vero, segno)


def _figli_si_chiudono() -> bool:
    ""



    import signal  # noqa: PLC0415

    try:
        if os.getpgid(0) != os.getpid():
            os.setpgid(0, 0)
        if os.getpgid(0) != os.getpid():
            return False
    except OSError:
        return False

    def chiudi(segnale, _frame):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        with contextlib.suppress(OSError):
            os.killpg(os.getpid(), signal.SIGTERM)
        raise SystemExit(128 + segnale)

    signal.signal(signal.SIGTERM, chiudi)
    return True


def _sessione(args: list[str]) -> dict:
    ""

    if QUI not in sys.path:
        sys.path.insert(0, QUI)
    try:
        import sb_progetti_sessione  # noqa: PLC0415

    except Exception as e:  # noqa: BLE001
        sys.stderr.write(
            F(
                f"progetti: sessione non letta: {type(e).__name__}: {e}\n",
                f"projects: session module not loaded: {type(e).__name__}: {e}\n",
            )[:300]
        )
        return {"ok": False, "errore": _parole()["sessione_non_c_e"]}
    out = sb_progetti_sessione.verbo(args, comandi=sys.modules.get(__name__))
    if out is None or out.get("codice") == "uso":
        return {"ok": False, "errore": _parole()["uso"], "codice": "uso"}
    return out


def _progetti(argv: list[str]) -> int | None:
    if argv[1:2] != ["progetti"]:
        return None
    if _dall_app():
        _figli_si_chiudono()

    args = [unicodedata.normalize("NFC", a) for a in argv[2:]]
    try:

        fresca = args[2:] == ["--fresca"]
        if not args:
            out = elenco()
        elif args[0] == "scheda" and (len(args) == 2 or (len(args) == 3 and fresca)):
            out = scheda(args[1], fresca)
        elif args[0] == "storia" and (len(args) == 2 or (len(args) == 3 and fresca)):
            out = storia_del_progetto(args[1], fresca)
        elif args[0] == "aggiungi" and len([a for a in args[1:] if a != "--fresca"]) <= 1:

            resto = [a for a in args[1:] if a != "--fresca"]
            out = aggiungi(resto[0] if resto else None, "--fresca" in args[1:])
        elif args[0] in ("contesto", "sessione"):


            out = _sessione(args)
        elif args[0] == "indice" and len(args) <= 2 and set(args[1:]) <= {"--rifai"}:

            RI = _ricerca_mod()
            out = (
                {"ok": True, **RI.indice(rifai="--rifai" in args[1:])}
                if RI is not None
                else {"ok": False, "errore": _parole()["indice_non_c_e"]}
            )
        elif args[0] == "cerca" and len(args) >= 2:
            RI = _ricerca_mod()
            out = (
                {"ok": True, **RI.cerca(" ".join(args[1:]))}
                if RI is not None
                else {"ok": False, "errore": _parole()["indice_non_c_e"]}
            )
        elif args[0] in VERBI:
            try:
                out = gesto(args[0], args[1:])
            except _Uso:
                out = {"ok": False, "errore": _parole()["uso"], "codice": "uso"}
        else:
            out = {"ok": False, "errore": _parole()["uso"]}
    except SystemExit as e:


        sys.stderr.write(F(f"progetti: uscita {e.code}\n", f"progetti: exit {e.code}\n"))
        out = {
            "ok": False,
            "errore": _parole()["errore_memoria" if e.code == 75 else "errore_motore"],
            "dettaglio": F(f"uscita {e.code}", f"exit {e.code}"),
        }

    except Exception as e:  # noqa: BLE001
        dettaglio = f"{type(e).__name__}: {e}"[:300]
        sys.stderr.write(f"progetti: {dettaglio}\n")


        if type(e).__name__ == "Errore" and getattr(e, "codice", None):
            out = _rifiuto(_parole(), e)
        else:
            chiave = (
                "non_trovato"
                if type(e).__name__ == "Errore" and "non trovato" in str(e)
                else "errore_motore"
            )
            out = {"ok": False, "errore": _parole()[chiave], "dettaglio": dettaglio}
    sys.stdout.write(json.dumps(out, ensure_ascii=False, allow_nan=False, default=str) + "\n")
    sys.stdout.flush()
    return 0 if out.get("ok") else 1


def registra_veloci(registra) -> None:
    ""
    registra("progetti", _progetti)


if __name__ == "__main__":
    raise SystemExit(_progetti(["sb_progetti_comandi.py", "progetti", *sys.argv[1:]]) or 0)
