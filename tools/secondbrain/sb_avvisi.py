""























from __future__ import annotations

import fcntl
import json
import os
import sys
import time
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path



if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sb_lingua import F  # noqa: E402

SCHEMA = 1
GRAVITA = ("info", "attenzione", "errore")

POSTI_FISSI = ("generale", "notifica", "pillola")
NOTIFICA_DA = ("app", "fuori", "nessuno")
LIVELLI_NOTIFICA = ("passivo", "attivo", "urgente")
STATI = ("aperto", "nascosto", "chiuso")
SEP = "|"

TENUTA_GIORNI = 30

ULTIMO_VISTO_OGNI_S = 600

LUCCHETTO_TENTATIVI = 20
LUCCHETTO_PAUSA_S = 0.05

NOCCIOLO = "_nocciolo"


def _rango(gravita: str | None) -> int:
    return GRAVITA.index(gravita) if gravita in GRAVITA else -1


def _ora(t: str | None) -> datetime | None:
    ""
    if not t or not isinstance(t, str):
        return None
    try:
        d = datetime.fromisoformat(t)
    except ValueError:
        return None
    return d if d.tzinfo else d.astimezone()


def _iso(d: datetime) -> str:
    return d.isoformat(timespec="seconds")


@dataclass(frozen=True)
class TipoAvviso:
    ""

    id: str
    area: str
    gravita: tuple[str, ...]
    dove: tuple[str, ...]
    nascondibile: bool = True

    notifica_da: str = "nessuno"
    livello_notifica: str = "attivo"

    chiudi_dopo_s: int = 0

    base_minima: dict = field(default_factory=dict)

    dove_per_gravita: dict = field(default_factory=dict)

    def posti(self, gravita: str) -> tuple[str, ...]:
        return tuple(self.dove_per_gravita.get(gravita, self.dove))

    def controlla(self) -> None:
        if not self.id or SEP in self.id:
            raise ValueError(
                F(
                    f"tipo senza id o con «{SEP}» nell'id: {self.id!r}",
                    f"type without an id or with “{SEP}” in the id: {self.id!r}",
                )
            )
        if not self.gravita or any(g not in GRAVITA for g in self.gravita):
            raise ValueError(
                F(
                    f"{self.id}: gravità fuori da {GRAVITA}: {self.gravita}",
                    f"{self.id}: severity outside {GRAVITA}: {self.gravita}",
                )
            )
        if self.notifica_da not in NOTIFICA_DA:
            raise ValueError(
                F(
                    f"{self.id}: notifica_da fuori da {NOTIFICA_DA}",
                    f"{self.id}: notifica_da outside {NOTIFICA_DA}",
                )
            )
        if self.livello_notifica not in LIVELLI_NOTIFICA:
            raise ValueError(
                F(
                    f"{self.id}: livello_notifica fuori da {LIVELLI_NOTIFICA}",
                    f"{self.id}: livello_notifica outside {LIVELLI_NOTIFICA}",
                )
            )
        for g, posti in [(None, self.dove), *self.dove_per_gravita.items()]:
            if g is not None and g not in self.gravita:
                raise ValueError(
                    F(
                        f"{self.id}: dove_per_gravita per una gravità non ammessa: {g}",
                        f"{self.id}: dove_per_gravita for a severity not allowed: {g}",
                    )
                )
            for p in posti:
                if p not in POSTI_FISSI and not (p.startswith("sezione:") and len(p) > 8):
                    raise ValueError(
                        F(f"{self.id}: posto sconosciuto {p!r}", f"{self.id}: unknown place {p!r}")
                    )


@dataclass
class Fatto:
    ""

    tipo: str
    oggetto: dict
    gravita: str
    titolo: str
    testo: str = ""

    da: str | None = None

    serie: str | None = None

    azione: dict | None = None

    base: dict | None = None
    ordine: tuple = ()
    nome_oggetto: str = ""

    @property
    def id(self) -> str:
        return SEP.join(
            (self.tipo, str(self.oggetto.get("tipo", "")), str(self.oggetto.get("id", "")))
        )


Emittente = Callable[[dict], "Iterable[Fatto] | None"]


TIPO_EMITTENTE_ROTTO = TipoAvviso(
    id="emittente_rotto",
    area="app",
    gravita=("attenzione",),
    dove=("generale", "pillola"),
    nascondibile=False,
)

TIPO_REGISTRO_ILLEGGIBILE = TipoAvviso(
    id="registro_illeggibile",
    area="app",
    gravita=("attenzione",),
    dove=("generale", "pillola"),
    nascondibile=True,
    chiudi_dopo_s=86400,
)


class Registro:
    ""

    def __init__(self, percorso: Path | None = None):
        self._percorso = Path(percorso) if percorso else None
        self.tipi: dict[str, TipoAvviso] = {}
        self.emittenti: dict[str, Emittente] = {}


        self.gia_detto: Callable[[str, str], bool] | None = None
        for t in (TIPO_EMITTENTE_ROTTO, TIPO_REGISTRO_ILLEGGIBILE):
            self.registra_tipo(t)



    def registra_tipo(self, t: TipoAvviso) -> None:
        ""
        t.controlla()
        prima = self.tipi.get(t.id)
        if prima is not None and prima != t:
            raise ValueError(
                F(
                    f"il tipo {t.id!r} è già dichiarato in un altro modo",
                    f"the type {t.id!r} is already declared in another way",
                )
            )
        self.tipi[t.id] = t

    def registra_emittente(self, nome: str, funzione: Emittente) -> None:
        ""
        if not nome or nome == NOCCIOLO:
            raise ValueError(
                F(f"nome di emittente non valido: {nome!r}", f"invalid emitter name: {nome!r}")
            )
        prima = self.emittenti.get(nome)
        if prima is not None and _firma(prima) != _firma(funzione):
            raise ValueError(
                F(
                    f"l'emittente {nome!r} è già dichiarato con un'altra funzione",
                    f"the emitter {nome!r} is already declared with another function",
                )
            )
        self.emittenti[nome] = funzione

    def registra_detti(self, funzione: Callable[[str, str], bool] | None) -> None:
        self.gia_detto = funzione



    @property
    def percorso(self) -> Path:
        if self._percorso is not None:
            return self._percorso

        da_env = os.environ.get("SB_AVVISI_REGISTRO", "").strip()
        if da_env:
            return Path(da_env)
        import sbk_config

        return Path(sbk_config.DATA_ROOT) / "system" / "avvisi" / "registro.json"

    @property
    def diario(self) -> Path:
        return self.percorso.with_name("storia.jsonl")

    @contextmanager
    def _lucchetto(self):
        ""
        self.percorso.parent.mkdir(parents=True, exist_ok=True)
        with open(self.percorso.with_name("registro.lock"), "a+") as fh:
            preso = False
            for _ in range(LUCCHETTO_TENTATIVI):
                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    preso = True
                    break
                except BlockingIOError:
                    time.sleep(LUCCHETTO_PAUSA_S)
            try:
                yield preso
            finally:
                if preso:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)

    def _leggi(self, rinomina: bool, adesso: datetime) -> tuple[dict, str, str | None]:
        ""
        p = self.percorso
        try:
            testo = p.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}, "assente", None
        except OSError:
            testo = None
        try:
            dato = json.loads(testo) if testo is not None else None
            voci = dato.get("voci") if isinstance(dato, dict) else None
            if (
                isinstance(dato, dict)
                and dato.get("schema") == SCHEMA
                and isinstance(voci, dict)
                and all(isinstance(v, dict) for v in voci.values())
            ):
                return voci, "ok", None
        except ValueError:
            pass
        if not rinomina:
            return {}, "illeggibile", None
        nome = f"registro.rotto-{adesso.strftime('%Y%m%d-%H%M%S')}.json"
        try:
            os.replace(p, p.with_name(nome))
        except OSError:
            return {}, "illeggibile", None
        return {}, "rinominato", nome

    def _scrivi(self, voci: dict, adesso: datetime, eventi: list[dict]) -> None:
        import sbk_config

        sbk_config.scrivi_atomico(
            self.percorso,
            json.dumps(
                {"schema": SCHEMA, "scritto": _iso(adesso), "voci": voci},
                ensure_ascii=False,
                indent=1,
                sort_keys=True,
            )
            + "\n",
        )
        if eventi:
            with open(self.diario, "a", encoding="utf-8") as fh:
                for e in eventi:
                    fh.write(json.dumps(e, ensure_ascii=False) + "\n")



    def raccogli(
        self, contesto: dict, *, adesso: datetime | None = None, scrivi: bool = True
    ) -> dict:
        ""
        adesso = adesso or datetime.now().astimezone()
        letti: set[str] = {NOCCIOLO}
        fatti: list[tuple[str, Fatto]] = []
        for nome, funzione in list(self.emittenti.items()):
            try:
                uscita = funzione(contesto)

            except Exception as e:  # noqa: BLE001
                fatti.append(
                    (
                        NOCCIOLO,
                        Fatto(
                            tipo="emittente_rotto",
                            oggetto={"tipo": "emittente", "id": nome},
                            gravita="attenzione",
                            titolo="",
                            testo=f"{type(e).__name__}: {e}"[:200],
                            nome_oggetto=nome,
                        ),
                    )
                )
                continue
            if uscita is None:
                continue
            letti.add(nome)
            fatti += [(nome, f) for f in uscita]

        scartati: list[dict] = []
        buoni: dict[str, tuple[str, Fatto]] = {}
        for nome, f in fatti:
            perche = self._scarto(f)
            if perche:
                scartati.append({"emittente": nome, "tipo": f.tipo, "perche": perche})
                continue
            prima = buoni.get(f.id)

            if prima is None:
                buoni[f.id] = (nome, f)
            elif _rango(f.gravita) > _rango(prima[1].gravita):
                buoni[f.id] = (prima[0], f)

        if not scrivi:
            voci, esito_file, rinominato = self._leggi(False, adesso)
            nuove, eventi = self._unisci(voci, buoni, letti, adesso, esito_file)
            return self._vista(nuove, buoni, scartati, letti, adesso, esito_file, rinominato, False)

        with self._lucchetto() as preso:
            voci, esito_file, rinominato = self._leggi(preso, adesso)
            nuove, eventi = self._unisci(voci, buoni, letti, adesso, esito_file)
            scritto = False
            if preso and (nuove != voci or esito_file == "rinominato"):
                self._scrivi(nuove, adesso, eventi)
                scritto = True
            vista = self._vista(
                nuove, buoni, scartati, letti, adesso, esito_file, rinominato, scritto
            )
            if not preso:
                vista["lucchetto"] = "occupato"
            return vista

    def _scarto(self, f: Fatto) -> str | None:
        t = self.tipi.get(f.tipo)
        if t is None:
            return F("tipo sconosciuto", "unknown type")
        if f.gravita not in t.gravita:
            return F(f"gravità {f.gravita} non ammessa", f"severity {f.gravita} not allowed")
        if not isinstance(f.oggetto, dict) or not f.oggetto.get("tipo") or not f.oggetto.get("id"):
            return F("oggetto senza tipo o id", "object without a type or id")
        if t.base_minima and (f.base or {}).get("predice"):
            b = f.base or {}
            if b.get("misure", 0) < t.base_minima.get("misure", 0) or b.get(
                "finestra_s", 0
            ) < t.base_minima.get("finestra_s", 0):
                return F("previsione con poche misure", "forecast with too few measures")
        return None

    def _unisci(
        self,
        voci: dict,
        buoni: dict[str, tuple[str, Fatto]],
        letti: set[str],
        adesso: datetime,
        esito_file: str,
    ) -> tuple[dict, list[dict]]:
        nuove = {k: dict(v) for k, v in voci.items()}
        eventi: list[dict] = []
        if esito_file in ("rinominato", "illeggibile"):
            buoni = {
                **buoni,
                f"registro_illeggibile{SEP}file{SEP}registro": (
                    NOCCIOLO,
                    Fatto(
                        tipo="registro_illeggibile",
                        oggetto={"tipo": "file", "id": "registro"},
                        gravita="attenzione",
                        titolo="",
                        nome_oggetto=self.percorso.name,
                    ),
                ),
            }
        ora = _iso(adesso)

        def evento(chiave: str, v: dict, cosa: str) -> None:
            eventi.append(
                {
                    "ora": ora,
                    "chiave": chiave,
                    "evento": cosa,
                    "tipo": v.get("tipo"),
                    "oggetto": v.get("oggetto"),
                    "gravita": v.get("gravita"),
                    "serie": v.get("serie"),
                    "nome_oggetto": v.get("nome_oggetto", ""),
                }
            )

        for chiave, (nome, f) in buoni.items():
            v = nuove.get(chiave)
            serie_fonte = _ora(f.serie)
            if v is None or v.get("stato") == "chiuso":
                v = {
                    "tipo": f.tipo,
                    "oggetto": {"tipo": f.oggetto["tipo"], "id": f.oggetto["id"]},
                    "emittente": nome,
                    "serie": _iso(serie_fonte) if serie_fonte else ora,
                    "gravita": f.gravita,
                    "primo_visto": ora,
                    "ultimo_visto": ora,
                    "stato": "aperto",
                    "nascosto_il": None,
                    "gravita_nascosta": None,
                    "notificato_il": None,
                    "chiuso_il": None,
                    "nome_oggetto": f.nome_oggetto,
                }
                nuove[chiave] = v
                evento(chiave, v, "aperto")
                continue
            v["emittente"] = nome
            visto = _ora(v.get("ultimo_visto"))
            if serie_fonte and visto and serie_fonte > visto:

                v.update(
                    serie=_iso(serie_fonte),
                    stato="aperto",
                    nascosto_il=None,
                    gravita_nascosta=None,
                    notificato_il=None,
                    primo_visto=ora,
                    ultimo_visto=ora,
                )
                v["gravita"] = f.gravita
                evento(chiave, v, "serie_nuova")
            elif v.get("stato") == "nascosto" and _rango(f.gravita) > _rango(
                v.get("gravita_nascosta")
            ):
                v.update(stato="aperto", nascosto_il=None, gravita_nascosta=None)
                v["gravita"] = f.gravita
                evento(chiave, v, "riaperto")
            if v.get("gravita") != f.gravita:
                v["gravita"] = f.gravita
                evento(chiave, v, "gravita")
            if f.nome_oggetto and v.get("nome_oggetto") != f.nome_oggetto:
                v["nome_oggetto"] = f.nome_oggetto
            if visto is None or (adesso - visto).total_seconds() >= ULTIMO_VISTO_OGNI_S:
                v["ultimo_visto"] = ora

        for chiave, v in nuove.items():
            if v.get("stato") == "chiuso" or chiave in buoni:
                continue
            emittente = v.get("emittente")
            tipo = self.tipi.get(v.get("tipo", ""))
            perso = tipo is None or (emittente not in self.emittenti and emittente != NOCCIOLO)
            if not perso and emittente not in letti:
                continue
            if not perso and tipo.chiudi_dopo_s:
                visto = _ora(v.get("ultimo_visto"))
                if visto and (adesso - visto).total_seconds() < tipo.chiudi_dopo_s:
                    continue
            v.update(stato="chiuso", chiuso_il=ora)
            evento(chiave, v, "chiuso")

        limite = adesso - timedelta(days=TENUTA_GIORNI)
        for chiave in [
            k
            for k, v in nuove.items()
            if v.get("stato") == "chiuso" and (_ora(v.get("chiuso_il")) or adesso) < limite
        ]:
            del nuove[chiave]
        return nuove, eventi

    def _vista(
        self,
        voci: dict,
        buoni: dict[str, tuple[str, Fatto]],
        scartati: list[dict],
        letti: set[str],
        adesso: datetime,
        esito_file: str,
        rinominato: str | None,
        scritto: bool,
    ) -> dict:
        aperte, passati = [], []
        limite = adesso - timedelta(days=TENUTA_GIORNI)
        for chiave, v in voci.items():
            tipo = self.tipi.get(v.get("tipo", ""))
            if v.get("stato") == "chiuso":
                if (_ora(v.get("chiuso_il")) or adesso) >= limite:
                    passati.append(
                        {
                            "id": chiave,
                            "tipo": v.get("tipo"),
                            "area": tipo.area if tipo else None,
                            "oggetto": v.get("oggetto"),
                            "nome_oggetto": v.get("nome_oggetto", ""),
                            "gravita": v.get("gravita"),
                            "serie": v.get("serie"),
                            "primo_visto": v.get("primo_visto"),
                            "chiuso_il": v.get("chiuso_il"),
                            "era_nascosto": bool(v.get("nascosto_il")),
                        }
                    )
                continue
            if tipo is None:
                continue
            f = buoni.get(chiave, (None, None))[1]
            posti = tipo.posti(v.get("gravita", ""))
            voce = {
                "id": chiave,
                "tipo": v["tipo"],
                "area": tipo.area,
                "gravita": v.get("gravita"),
                "titolo": f.titolo if f else "",
                "testo": f.testo if f else "",
                "da": f.da if f else None,
                "oggetto": v.get("oggetto"),
                "nome_oggetto": v.get("nome_oggetto", ""),
                "azione": f.azione if f else None,
                "dove": list(posti),
                "notifica_da": tipo.notifica_da,
                "livello_notifica": tipo.livello_notifica,
                "nascondibile": tipo.nascondibile,
                "stato": v.get("stato"),
                "serie": v.get("serie"),
                "primo_visto": v.get("primo_visto"),
                "ultimo_visto": v.get("ultimo_visto"),
                "nascosto_il": v.get("nascosto_il"),
                "notificato_il": v.get("notificato_il"),
                "emittente": v.get("emittente"),
                "base": f.base if f else None,

                "muto": f is None,
                "ordine": list(f.ordine) if f else [],
            }
            voce["da_notificare"] = (
                tipo.notifica_da == "app"
                and voce["stato"] == "aperto"
                and "notifica" in posti
                and not voce["notificato_il"]
                and not (self.gia_detto and self._detto(chiave, voce["serie"] or ""))
            )
            aperte.append(voce)
        aperte.sort(key=lambda x: (-_rango(x["gravita"]), x["serie"] or "", x["ordine"], x["id"]))
        passati.sort(key=lambda x: x["chiuso_il"] or "", reverse=True)
        return {
            "schema": SCHEMA,
            "letto_alle": _iso(adesso),
            "voci": aperte,
            "passati": passati,
            "conti": conti(aperte),
            "scartati": len(scartati),
            "scartati_perche": scartati,
            "muti": sorted(n for n in self.emittenti if n not in letti),
            "file": esito_file,
            "rinominato": rinominato,
            "scritto": scritto,
        }

    def _detto(self, chiave: str, impronta: str) -> bool:
        try:
            return bool(self.gia_detto(chiave, impronta))

        except Exception:  # noqa: BLE001
            return False



    def _gesto(self, chiave: str, cambia: Callable[[dict, TipoAvviso | None], str | None]) -> dict:
        adesso = datetime.now().astimezone()
        with self._lucchetto() as preso:
            if not preso:
                return {
                    "ok": False,
                    "id": chiave,
                    "errore": F("registro occupato, riprova", "register busy, try again"),
                }
            voci, esito_file, _ = self._leggi(False, adesso)
            if esito_file not in ("ok",):
                return {
                    "ok": False,
                    "id": chiave,
                    "errore": F(f"registro {esito_file}", f"register {esito_file}"),
                }
            v = voci.get(chiave)
            if v is None:
                return {
                    "ok": False,
                    "id": chiave,
                    "errore": F("avviso sconosciuto", "unknown notice"),
                }
            errore = cambia(v, self.tipi.get(v.get("tipo", "")))
            if errore:
                return {"ok": False, "id": chiave, "errore": errore}
            evento_nome = v.pop("_evento")
            self._scrivi(
                voci,
                adesso,
                [
                    {
                        "ora": _iso(adesso),
                        "chiave": chiave,
                        "evento": evento_nome,
                        "tipo": v.get("tipo"),
                        "oggetto": v.get("oggetto"),
                        "gravita": v.get("gravita"),
                        "serie": v.get("serie"),
                        "nome_oggetto": v.get("nome_oggetto", ""),
                    }
                ],
            )
            return {"ok": True, "id": chiave, "stato": v.get("stato")}

    def nascondi(self, chiave: str) -> dict:
        def cambia(v: dict, tipo: TipoAvviso | None) -> str | None:
            if v.get("stato") == "chiuso":
                return F("avviso già chiuso", "notice already closed")
            if tipo is None or not tipo.nascondibile:
                return F("questo avviso non si nasconde", "this notice can't be hidden")
            v.update(
                stato="nascosto",
                nascosto_il=_iso(datetime.now().astimezone()),
                gravita_nascosta=v.get("gravita"),
                _evento="nascosto",
            )
            return None

        return self._gesto(chiave, cambia)

    def mostra(self, chiave: str) -> dict:
        def cambia(v: dict, tipo: TipoAvviso | None) -> str | None:
            if v.get("stato") != "nascosto":
                return F("avviso non nascosto", "notice not hidden")
            v.update(stato="aperto", nascosto_il=None, gravita_nascosta=None, _evento="mostrato")
            return None

        return self._gesto(chiave, cambia)

    def notificato(self, chiave: str) -> dict:
        def cambia(v: dict, tipo: TipoAvviso | None) -> str | None:
            if v.get("stato") == "chiuso":
                return F("avviso già chiuso", "notice already closed")
            v.update(notificato_il=_iso(datetime.now().astimezone()), _evento="notificato")
            return None

        return self._gesto(chiave, cambia)



    def leggi(self) -> dict:
        ""
        adesso = datetime.now().astimezone()
        voci, esito_file, _ = self._leggi(False, adesso)
        return self._vista(voci, {}, [], set(), adesso, esito_file, None, False)

    def storia(self, giorni: int = 30) -> list[dict]:
        ""
        limite = datetime.now().astimezone() - timedelta(days=giorni)
        try:
            righe = self.diario.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        out = []
        for r in righe:
            try:
                e = json.loads(r)
            except ValueError:
                continue
            t = _ora(e.get("ora")) if isinstance(e, dict) else None
            if t and t >= limite:
                out.append(e)
        out.reverse()
        return out


def conti(voci: list[dict]) -> dict:
    ""
    vive = [v for v in voci if v.get("stato") == "aperto"]
    per_sezione: dict[str, int] = {}
    per_area: dict[str, int] = {}
    for v in vive:
        per_area[v["area"]] = per_area.get(v["area"], 0) + 1
        for p in v.get("dove", []):
            if p.startswith("sezione:"):
                per_sezione[p[8:]] = per_sezione.get(p[8:], 0) + 1
    gravi = [v for v in vive if v.get("gravita") in ("attenzione", "errore")]
    peggiore = max((v.get("gravita") for v in vive), key=_rango, default=None)
    return {
        "pillola": sum("pillola" in v.get("dove", []) for v in gravi),
        "generale": sum("generale" in v.get("dove", []) for v in vive),
        "per_sezione": per_sezione,
        "per_area": per_area,
        "peggiore": peggiore,
        "nascosti": sum(v.get("stato") == "nascosto" for v in voci),
        "da_notificare": sum(bool(v.get("da_notificare")) for v in vive),
    }


def _firma(f: Callable) -> tuple[str, str]:
    return getattr(f, "__module__", ""), getattr(f, "__qualname__", repr(f))


def chiave(f: Fatto) -> str:
    return f.id



REGISTRO = Registro()
registra_tipo = REGISTRO.registra_tipo
registra_emittente = REGISTRO.registra_emittente
registra_detti = REGISTRO.registra_detti
raccogli = REGISTRO.raccogli
nascondi = REGISTRO.nascondi
mostra = REGISTRO.mostra
notificato = REGISTRO.notificato
storia = REGISTRO.storia
leggi = REGISTRO.leggi
