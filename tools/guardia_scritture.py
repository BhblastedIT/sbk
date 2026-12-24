#!/usr/bin/env python3
""






















































































from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
import time
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

MODI = ("rifatto", "stato", "cresce", "storia", "a_mano")

CHE_NON_SCENDONO = ("cresce", "storia")

RE_RISCARICO = re.compile(r"mai|cambiati|inventario|finestra (\d+) giorni")

JSON_TETTO_BYTE = 64 * 1024 * 1024

NOMI_TETTO = 400_000



SOGLIA_VUOTI = ("guardia", "colonna_svuotata_pct", 1, 0, 100)


VUOTI_TESTO = frozenset({"", "nan", "NaN", "None", "null", "[]", "{}"})

CARTELLA_MESSE_DA_PARTE = "messe-da-parte"
ELENCO_MESSE_DA_PARTE = "messe-da-parte.tsv"


def soglia_vuoti(radice: Path) -> int:
    ""

    sezione, chiave, partenza, minimo, massimo = SOGLIA_VUOTI
    try:
        d = json.loads((Path(radice) / "system" / "impostazioni-pipeline.json").read_text("utf-8"))
        v = d[sezione][chiave]
    except (OSError, ValueError, KeyError, TypeError):
        return partenza
    if isinstance(v, bool) or not isinstance(v, int) or not minimo <= v <= massimo:
        return partenza
    return v


@dataclass(frozen=True)
class Misura:
    ""

    percorso: str
    esiste: bool
    genere: str = ""
    righe: int | None = None
    colonne: tuple[str, ...] | None = None
    file: int | None = None
    nomi: frozenset[str] | None = None
    tabelle: tuple[tuple[str, int], ...] = ()
    byte: int = 0
    mtime: float = 0.0


    chiavi: object = field(default=None, compare=False, hash=False, repr=False)

    illeggibile: bool = False


    forma: str = ""

    def impronta(self) -> tuple:
        ""
        return (self.esiste, self.byte, self.mtime, self.righe, self.file, self.tabelle)


def _genere(p: Path) -> str:
    nome = p.name
    if nome.endswith(".parquet"):
        return "parquet"
    if nome.endswith(".jsonl"):
        return "jsonl"
    if nome.endswith(".json"):
        return "json"
    if nome.endswith((".db", ".sqlite", ".sqlite3")):
        return "sqlite"
    return "file"


def _conta_righe(p: Path) -> int:
    n = 0
    ultimo = b"\n"
    with p.open("rb") as fh:
        while blocco := fh.read(1 << 20):
            n += blocco.count(b"\n")
            ultimo = blocco[-1:]
    return n + (0 if ultimo == b"\n" else 1)


def _file_della_cartella(radice: Path) -> Iterable[str]:
    ""
    pile = [radice]
    while pile:
        cur = pile.pop()
        try:
            voci = list(os.scandir(cur))
        except OSError:
            continue
        for e in voci:
            if e.name.startswith("."):
                continue
            try:
                if e.is_dir(follow_symlinks=False):
                    pile.append(Path(e.path))
                else:
                    yield os.path.relpath(e.path, radice)
            except OSError:
                continue


def impronte_chiavi(p: Path, colonne: Iterable[str]):
    ""



    import numpy as np

    from sbk_config import _impronte_chiavi

    try:
        righe = _impronte_chiavi(Path(p), list(colonne))

    except Exception:  # noqa: BLE001
        return None
    return None if righe is None else np.unique(righe)


def _pieni(serie):
    ""
    import numpy as np
    import pandas as pd

    pieno = serie.notna().to_numpy()

    if pd.api.types.is_object_dtype(serie) or pd.api.types.is_string_dtype(serie):
        testo = serie[pieno].astype(str).str.strip()
        pieno = pieno.copy()
        pieno[np.flatnonzero(pieno)] = ~testo.isin(VUOTI_TESTO).to_numpy()
    return pieno


def _impronte_df(df):
    ""

    import pandas as pd

    df = df.astype(object).where(df.notna(), "").astype(str)
    return pd.util.hash_pandas_object(df, index=False).to_numpy()


def valori_svuotati(
    vecchio: Path, nuovo: Path, chiave: Iterable[str], soglia_pct: int
) -> list[str]:
    ""









    import numpy as np
    import pandas as pd
    import pyarrow.parquet as pq

    chiave = list(chiave)
    nomi_v = pq.ParquetFile(vecchio).schema_arrow.names
    nomi_n = set(pq.ParquetFile(nuovo).schema_arrow.names)
    if not chiave or not all(c in nomi_v and c in nomi_n for c in chiave):
        return []
    colonne = [c for c in nomi_v if c in nomi_n and c not in chiave]
    if not colonne:
        return []
    v = pd.read_parquet(vecchio, columns=[*chiave, *colonne])
    n = pd.read_parquet(nuovo, columns=[*chiave, *colonne])
    kv, kn = _impronte_df(v[chiave]), _impronte_df(n[chiave])
    comuni = np.intersect1d(kv, kn)
    if not len(comuni):
        return []
    tv, tn = np.isin(kv, comuni), np.isin(kn, comuni)
    v, kv = v[tv].reset_index(drop=True), kv[tv]
    n, kn = n[tn].reset_index(drop=True), kn[tn]


    rv, rn = _impronte_df(v[[*chiave, *colonne]]), _impronte_df(n[[*chiave, *colonne]])
    cambiate = np.union1d(kv[~np.isin(rv, rn)], kn[~np.isin(rn, rv)])
    if not len(cambiate):
        return []
    piene_v: dict[str, np.ndarray] = {}
    piene_n: dict[str, np.ndarray] = {}
    base: dict[str, int] = {}
    sostituite: list[np.ndarray] = []
    cv_, cn_ = np.isin(kv, cambiate), np.isin(kn, cambiate)
    for c in colonne:
        pv_tutte = _pieni(v[c])
        base[c] = len(np.unique(kv[pv_tutte]))
        pv = pv_tutte & cv_
        pn = _pieni(n[c][cn_].reset_index(drop=True))
        piene_v[c], piene_n[c] = np.unique(kv[pv]), np.unique(kn[cn_][pn])
        if not pn.any():
            continue

        cv = _impronte_df(pd.DataFrame({"k": kv[pv], "x": v[c][pv].to_numpy()}))
        cn = _impronte_df(pd.DataFrame({"k": kn[cn_][pn], "x": n[c][cn_].to_numpy()[pn]}))
        nuove = ~np.isin(cn, cv)
        if nuove.any():
            sostituite.append(kn[cn_][pn][nuove])
    rifatte = np.unique(np.concatenate(sostituite)) if sostituite else np.empty(0, dtype="uint64")
    fuori = []
    for c in colonne:
        svuotate = np.setdiff1d(np.setdiff1d(piene_v[c], piene_n[c]), rifatte)
        if len(svuotate) and len(svuotate) * 100 > soglia_pct * base[c]:
            fuori.append(
                f"{c} {len(svuotate)} valori svuotati ({base[c]} → {base[c] - len(svuotate)} pieni)"
            )
    return fuori


def _voci_dentro(d) -> tuple[tuple[str, int], ...]:
    ""
    return tuple(sorted((str(k), len(v)) for k, v in d.items() if isinstance(v, dict | list)))


def _forma(d) -> str:
    if isinstance(d, dict):
        return "oggetto"
    if isinstance(d, list):
        return "lista"
    return "null" if d is None else "valore"


def _tolti_per_nome(prima: set[str], dopo: set[str]) -> tuple[list[str], list[str]]:
    ""


    nati = Counter(Path(n).name for n in dopo - prima)
    nomi_dopo = {Path(n).name for n in dopo}
    spariti: list[str] = []
    doppioni: list[str] = []
    for rel in sorted(prima - dopo):
        nome = Path(rel).name
        if nati[nome] > 0:
            nati[nome] -= 1
        elif nome in nomi_dopo:
            doppioni.append(rel)
        else:
            spariti.append(rel)
    return spariti, doppioni


def file_spariti(
    prima: Iterable[str], dopo: Iterable[str], *, nome_e_identita: bool = False
) -> list[str]:
    ""










    spariti, doppioni = _tolti_per_nome(set(prima), set(dopo))
    return spariti if nome_e_identita else sorted(spariti + doppioni)


def doppioni_tolti(prima: Iterable[str], dopo: Iterable[str]) -> list[str]:
    ""

    return _tolti_per_nome(set(prima), set(dopo))[1]


def misura(
    p: Path,
    *,
    con_nomi: bool = False,
    con_righe: bool = True,
    chiave: tuple[str, ...] = (),
    voci_dentro: bool = False,
) -> Misura:
    ""








    p = Path(p)
    try:
        st = p.stat()
    except OSError:
        return Misura(str(p), False)
    if p.is_dir():
        nomi = list(_file_della_cartella(p))
        tieni = con_nomi and len(nomi) <= NOMI_TETTO
        return Misura(
            str(p),
            True,
            "cartella",
            file=len(nomi),
            nomi=frozenset(nomi) if tieni else None,
            mtime=st.st_mtime,
        )
    genere = _genere(p)
    base = {"byte": st.st_size, "mtime": st.st_mtime}
    try:
        if genere == "parquet":
            import pyarrow.parquet as pq

            meta = pq.read_metadata(p)
            return Misura(
                str(p),
                True,
                genere,
                righe=meta.num_rows,
                colonne=tuple(meta.schema.names),
                chiavi=impronte_chiavi(p, chiave) if chiave else None,
                **base,
            )
        if genere in ("jsonl", "json") and not con_righe:
            return Misura(str(p), True, genere, **base)
        if genere == "jsonl":
            return Misura(str(p), True, genere, righe=_conta_righe(p), **base)
        if genere == "json" and st.st_size <= JSON_TETTO_BYTE:
            d = json.loads(p.read_text(encoding="utf-8"))
            forma = _forma(d)
            if voci_dentro and isinstance(d, dict):
                sezioni = _voci_dentro(d)
                return Misura(
                    str(p),
                    True,
                    genere,
                    righe=sum(n for _, n in sezioni),
                    tabelle=sezioni,
                    forma=forma,
                    **base,
                )


            righe = len(d) if isinstance(d, dict | list) else 0
            return Misura(str(p), True, genere, righe=righe, forma=forma, **base)
        if genere == "sqlite":
            con = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
            try:
                nomi = [
                    r[0]
                    for r in con.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                    )
                ]
                tabelle = tuple(
                    (n, con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0])
                    for n in sorted(nomi)
                )
            finally:
                con.close()
            return Misura(
                str(p), True, genere, righe=sum(n for _, n in tabelle), tabelle=tabelle, **base
            )

    except Exception:  # noqa: BLE001

        return Misura(str(p), True, genere, illeggibile=genere != "file", **base)
    return Misura(str(p), True, genere, **base)


def perdita(
    prima: Misura, dopo: Misura, *, svuotate: Iterable[str] = (), nome_e_identita: bool = False
) -> str:
    ""


    if not prima.esiste:
        return ""
    if not dopo.esiste:
        return "non c'è più"
    if dopo.illeggibile and not prima.illeggibile:

        return "non si legge più"
    pezzi = []
    if prima.genere == "cartella":
        if prima.nomi is not None and dopo.nomi is not None:

            spariti = file_spariti(prima.nomi, dopo.nomi, nome_e_identita=nome_e_identita)
            if spariti:
                pezzi.append(f"{len(spariti)} file spariti")
        elif prima.file is not None and dopo.file is not None and dopo.file < prima.file:
            pezzi.append(f"{prima.file - dopo.file} file in meno ({prima.file} → {dopo.file})")
        return ", ".join(pezzi)
    if prima.tabelle:

        che = "tabella" if prima.genere == "sqlite" else "sezione"
        unita = "righe" if prima.genere == "sqlite" else "voci"
        d = dict(dopo.tabelle)
        for nome, n in prima.tabelle:
            if nome not in d:
                pezzi.append(f"{che} {nome} sparita")
            elif d[nome] < n:
                pezzi.append(f"{n - d[nome]} {unita} in meno nella {che} {nome} ({n} → {d[nome]})")
        return ", ".join(pezzi)
    if prima.chiavi is not None and dopo.chiavi is not None:


        import numpy as np

        perse = int(np.isin(prima.chiavi, dopo.chiavi, invert=True).sum())
        if perse:
            pezzi.append(
                f"{perse} chiavi perse ({len(prima.chiavi)} → {len(dopo.chiavi)} distinte, "
                f"righe {prima.righe} → {dopo.righe})"
            )
    elif prima.righe is not None and dopo.righe is not None and dopo.righe < prima.righe:
        pezzi.append(f"{prima.righe - dopo.righe} righe in meno ({prima.righe} → {dopo.righe})")
    if prima.colonne and dopo.colonne is not None:
        perse = [c for c in prima.colonne if c not in set(dopo.colonne)]
        if perse:
            pezzi.append(f"{len(perse)} colonne perse ({', '.join(perse[:6])})")
    if svuotate := list(svuotate):
        pezzi.append(f"{len(svuotate)} colonne con valori svuotati ({'; '.join(svuotate[:6])})")
    return ", ".join(pezzi)


def calo(prima: Misura, dopo: Misura) -> int:
    ""
    a = prima.righe if prima.genere != "cartella" else prima.file
    b = dopo.righe if dopo.genere != "cartella" else dopo.file
    if a is None or b is None or not dopo.esiste:
        return 0
    return max(0, a - b)


def crescita(prima: Misura, dopo: Misura) -> int:
    a = (prima.righe if prima.genere != "cartella" else prima.file) or 0
    b = (dopo.righe if dopo.genere != "cartella" else dopo.file) or 0
    return max(0, b - a)


def righe_dei_file_nuovi(prima: Misura | None, dopo: Misura) -> int:
    ""

    if dopo.nomi is None:
        return 0
    if prima is not None and prima.esiste:
        if prima.nomi is None:
            return crescita(prima, dopo)
        nuovi = dopo.nomi - prima.nomi
    else:
        nuovi = dopo.nomi
    tot = 0
    for rel in sorted(nuovi):
        m = misura(Path(dopo.percorso) / rel)
        if m.genere in ("parquet", "jsonl") and m.righe:
            tot += m.righe
    return tot


def copia_leggera(p: Path, cartella: Path) -> Path | None:
    ""
    p = Path(p)
    if not p.is_file():
        return None
    cartella.mkdir(parents=True, exist_ok=True)
    dest = cartella / f"{len(list(cartella.iterdir())):03d}-{p.name}"
    try:
        r = subprocess.run(["/bin/cp", "-c", str(p), str(dest)], capture_output=True, timeout=120)
        if r.returncode == 0 and dest.exists():
            return dest
    except (OSError, subprocess.SubprocessError):
        pass
    shutil.copy2(p, dest)
    return dest


def rimetti(copia: Path, p: Path) -> None:
    ""
    p = Path(p)
    tmp = p.with_name(f".{p.name}.guardia-{os.getpid()}")
    try:
        r = subprocess.run(
            ["/bin/cp", "-c", str(copia), str(tmp)], capture_output=True, timeout=120
        )
        if r.returncode != 0:
            raise OSError(r.stderr.decode(errors="replace"))
    except (OSError, subprocess.SubprocessError):
        shutil.copy2(copia, tmp)
    os.replace(tmp, p)


def deposita(
    cartella_copie: Path,
    p: Path,
    stadio: str,
    versione: str,
    rel: str,
    *,
    accanto: Iterable[str] = (),
) -> Path | None:
    ""








    p = Path(p)
    cartella_copie = Path(cartella_copie)
    if not p.exists():
        return None
    if not p.is_file():
        raise OSError(f"{rel}: not a file, it is not set aside")
    quando = time.strftime("%Y%m%d-%H%M%S")
    base = cartella_copie / CARTELLA_MESSE_DA_PARTE / f"{quando}-{stadio}" / versione
    dest = base / rel
    n = 1
    while dest.exists():
        dest = base / f"{rel}.{n}"
        n += 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    for da, a in ((p, dest), *((Path(f"{p}{s}"), Path(f"{dest}{s}")) for s in accanto)):
        if da is not p and not da.is_file():
            continue
        try:
            r = subprocess.run(["/bin/cp", "-c", str(da), str(a)], capture_output=True, timeout=120)
            fatto = r.returncode == 0 and a.exists()
        except (OSError, subprocess.SubprocessError):
            fatto = False
        if not fatto:
            shutil.copy2(da, a)
    dove = os.path.relpath(dest, cartella_copie)
    try:
        with (cartella_copie / ELENCO_MESSE_DA_PARTE).open("a", encoding="utf-8") as fh:
            ora = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            fh.write(f"{ora}\t{stadio}\t{rel}\t{versione}\t{dove}\n")
    except OSError:
        pass
    return dest





@dataclass(frozen=True)
class Voce:
    ""

    id: str
    percorsi: tuple[str, ...]
    modo: str

    deposito: str = ""

    di_altri: bool = False


    chiavi: tuple[tuple[str, tuple[str, ...]], ...] = ()

    voci_dentro: bool = False


    delle_persone: bool = False


    nome_e_identita: bool = False

    @property
    def lo_correggono_le_persone(self) -> bool:
        return self.delle_persone or self.modo == "a_mano"


def espandi(radice: Path, percorsi: Iterable[str]) -> list[Path]:
    fuori: list[Path] = []
    for rel in percorsi:
        if rel in ("*", ""):
            continue
        if any(c in rel for c in "*?["):
            fuori += sorted(
                q
                for q in radice.glob(rel)
                if not any(x.startswith(".") for x in q.relative_to(radice).parts)
            )
        else:
            fuori.append(radice / rel)
    return fuori


@dataclass
class Prima:
    ""

    stadio: str
    misure: dict[str, Misura]
    copie: dict[str, Path] = field(default_factory=dict)
    secondi: float = 0.0


@dataclass
class Esito:
    ""

    rimesse: list[str] = field(default_factory=list)
    da_rimettere_a_mano: list[str] = field(default_factory=list)

    non_dichiarate: list[str] = field(default_factory=list)
    segni_rimessi: list[str] = field(default_factory=list)

    file_rimessi: list[str] = field(default_factory=list)


    messe_da_parte: list[str] = field(default_factory=list)

    depositi: list[str] = field(default_factory=list)

    alla_sua_rete: list[str] = field(default_factory=list)


    doppioni_tolti: list[str] = field(default_factory=list)


    cartelle_con_doppioni: list[str] = field(default_factory=list)


    cartelle_perse: list[str] = field(default_factory=list)
    secondi: float = 0.0

    @property
    def perdita_rimessa(self) -> bool:
        return bool(self.rimesse)


CURA_KB = "uv run python tools/util/sb-kb-ripara.py --entita <id> --apply"


CARTELLE_RIPARABILI = ("knowledge/entities", "knowledge/episodes")


def si_ripara_dal_tar(rel: str) -> bool:
    ""
    return any(rel == c or rel.startswith(c + "/") for c in CARTELLE_RIPARABILI)


class Guardia:
    ""

    def __init__(self, radice: Path, voci: Iterable[Voce], cartella_copie: Path):
        self.radice = Path(radice)
        self.voci = {v.id: v for v in voci}
        self.cartella_copie = Path(cartella_copie)

        self.soglia_vuoti_pct = soglia_vuoti(self.radice)



        self._copie_correnti: dict[str, tuple[tuple, Path]] = {}

    def _rel(self, p: Path) -> str:
        try:
            return str(Path(p).relative_to(self.radice))
        except ValueError:
            return str(p)

    def _fotografa(self, scrive: set[str]) -> dict[str, Misura]:
        misure: dict[str, Misura] = {}
        for v in self.voci.values():
            nomi = v.id in scrive and v.modo in CHE_NON_SCENDONO

            righe = v.modo in CHE_NON_SCENDONO or (
                v.lo_correggono_le_persone and (v.id in scrive or not v.di_altri)
            )

            chiavi = dict(v.chiavi) if v.id in scrive and v.modo in CHE_NON_SCENDONO else {}
            for percorso in v.percorsi:
                for p in espandi(self.radice, [percorso]):
                    misure[f"{v.id}|{self._rel(p)}"] = misura(
                        p,
                        con_nomi=nomi,
                        con_righe=righe,
                        chiave=tuple(chiavi.get(percorso, ())),
                        voci_dentro=v.voci_dentro,
                    )
        return misure

    def _copia(self, chiave: str, m: Misura, cartella: Path) -> Path | None:
        ""
        gia = self._copie_correnti.get(chiave)
        if gia is not None and gia[0] == m.impronta() and gia[1].exists():
            return gia[1]
        c = copia_leggera(Path(m.percorso), cartella)
        if c is not None:
            self._copie_correnti[chiave] = (m.impronta(), c)
        return c

    def metti_da_parte(self, p: Path, stadio: str, versione: str, rel: str) -> Path:
        ""




        dest = deposita(self.cartella_copie, p, stadio, versione, rel)
        if dest is None:
            raise OSError(f"{rel}: there is no file to set aside")
        return dest

    def _rimetti_tenendo(self, copia: Path, p: Path, stadio: str, rel: str, esito: Esito) -> None:
        ""





        if not Path(p).exists():
            rimetti(copia, p)
            return
        dest = self.metti_da_parte(p, stadio, "dopo", rel)
        esito.depositi.append(os.path.relpath(dest, self.cartella_copie))
        rimetti(copia, p)

    def prima(self, stadio: str, scrive: Iterable[str]) -> Prima:
        t0 = time.time()
        scrive = set(scrive or ())
        misure = self._fotografa(scrive)
        copie: dict[str, Path] = {}
        cartella = self.cartella_copie / stadio
        for chiave, m in misure.items():
            vid = chiave.split("|", 1)[0]
            v = self.voci[vid]
            if not m.esiste or m.genere in ("cartella", "sqlite"):
                continue


            guardato = v.modo in CHE_NON_SCENDONO or v.lo_correggono_le_persone
            serve = (guardato and (vid in scrive or not v.di_altri)) or (
                v.modo == "stato" and vid in scrive
            )
            if serve:
                c = self._copia(chiave, m, cartella)
                if c is not None:
                    copie[chiave] = c
        return Prima(stadio, misure, copie, time.time() - t0)

    def rimetti_segni(
        self,
        prima: Prima,
        scrive: Iterable[str],
        esito: Esito | None = None,
        *,
        con_rete: Iterable[str] = (),
    ) -> list[str]:
        ""







        scrive = set(scrive or ())
        con_rete = set(con_rete or ())
        esito = esito if esito is not None else Esito()
        rimessi = []
        for chiave, copia in prima.copie.items():
            vid, rel = chiave.split("|", 1)
            if self.voci[vid].modo != "stato" or vid not in scrive or rel in con_rete:
                continue
            m1 = misura(Path(prima.misure[chiave].percorso), con_righe=False)
            if m1.impronta() != prima.misure[chiave].impronta():
                p = Path(prima.misure[chiave].percorso)
                if m1.esiste:
                    self._rimetti_tenendo(copia, p, prima.stadio, rel, esito)
                else:
                    rimetti(copia, p)
                rimessi.append(rel)
        return rimessi

    def _due_versioni(self, prima: Prima, chiave: str, rel: str, esito: Esito) -> str:
        ""



        fatte: set[str] = set()
        adesso = Path(prima.misure[chiave].percorso)
        for versione, sorgente in (("prima", prima.copie.get(chiave)), ("dopo", adesso)):
            if sorgente is None or not Path(sorgente).is_file():
                continue
            try:
                dest = self.metti_da_parte(Path(sorgente), prima.stadio, versione, rel)
            except OSError:
                continue
            esito.depositi.append(os.path.relpath(dest, self.cartella_copie))
            fatte.add(versione)
        if fatte == {"prima", "dopo"}:
            return "due"
        if "prima" in fatte:
            return "prima"
        return "niente"

    def dopo(
        self, prima: Prima, scrive: Iterable[str], nome: str = "", *, con_rete: Iterable[str] = ()
    ) -> Esito:
        ""

        t0 = time.time()
        scrive = set(scrive or ())
        con_rete = set(con_rete or ())
        nome = nome or prima.stadio
        dopo = self._fotografa(scrive)
        esito = Esito()

        cresciuto: dict[str, int] = {}
        depositi = {v.deposito for v in self.voci.values() if v.deposito}
        for chiave, m in dopo.items():
            vid = chiave.split("|", 1)[0]
            if vid in depositi and m.genere == "cartella" and m.nomi is not None:


                cresciuto[vid] = cresciuto.get(vid, 0) + righe_dei_file_nuovi(
                    prima.misure.get(chiave), m
                )
            elif chiave in prima.misure:
                cresciuto[vid] = cresciuto.get(vid, 0) + crescita(prima.misure[chiave], m)
            elif m.esiste:
                cresciuto[vid] = cresciuto.get(vid, 0) + (
                    (m.righe if m.genere != "cartella" else m.file) or 0
                )
        da_rimettere: list[tuple[str, str]] = []
        for chiave, m0 in prima.misure.items():
            vid, rel = chiave.split("|", 1)
            v = self.voci[vid]
            m1 = dopo.get(chiave, Misura(m0.percorso, False))
            dichiarato = vid in scrive
            if not dichiarato:
                if v.di_altri:
                    continue
                if m0.impronta() != m1.impronta():
                    esito.non_dichiarate.append(f"{rel} ({nome})")
            if v.modo not in CHE_NON_SCENDONO and not v.lo_correggono_le_persone:
                continue
            if (
                v.nome_e_identita
                and m0.genere == "cartella"
                and m0.nomi is not None
                and m1.nomi is not None
            ):


                doppi = doppioni_tolti(m0.nomi, m1.nomi)
                if doppi:
                    esempi = ", ".join(Path(s).stem for s in doppi[:5])
                    esito.doppioni_tolti.append(
                        f"{nome} ha tolto {len(doppi)} copie doppie in {rel}, lo stesso nome resta in un'altra "
                        f"cartella (fra queste {esempi})"
                    )
                    esito.cartelle_con_doppioni.append(rel)
            svuotate: list[str] = []
            chiave_parquet = next(
                (tuple(cols) for perc, cols in v.chiavi if rel == perc or fnmatch(rel, perc)), ()
            )
            if (
                dichiarato
                and chiave_parquet
                and m0.genere == "parquet"
                and m1.esiste
                and not m1.illeggibile
                and m0.impronta() != m1.impronta()
                and chiave in prima.copie
            ):

                try:
                    svuotate = valori_svuotati(
                        prima.copie[chiave],
                        Path(m1.percorso),
                        chiave_parquet,
                        self.soglia_vuoti_pct,
                    )

                except Exception:  # noqa: BLE001
                    svuotate = []
            cosa = perdita(m0, m1, svuotate=svuotate, nome_e_identita=v.nome_e_identita)
            if not cosa:
                continue
            dentro = bool(
                (m0.colonne and m1.colonne is not None and set(m0.colonne) - set(m1.colonne))
                or svuotate
                or m1.illeggibile
            )
            if (
                v.deposito
                and m1.esiste
                and not dentro
                and calo(m0, m1) <= cresciuto.get(v.deposito, 0)
            ):

                cresciuto[v.deposito] -= calo(m0, m1)
                continue
            if m0.genere == "cartella":
                if not dichiarato:
                    cosa += ", senza dichiararlo"
                spariti = file_spariti(
                    m0.nomi or (), m1.nomi or (), nome_e_identita=v.nome_e_identita
                )
                esempi = ", ".join(Path(s).stem for s in spariti[:5])

                cura = (
                    f" Si rimettono a mano dalla copia del cervello: {CURA_KB}"
                    if si_ripara_dal_tar(rel)
                    else ""
                )
                esito.da_rimettere_a_mano.append(
                    f"{nome} left {rel} with {cosa}"
                    + (f" (fra questi {esempi})" if esempi else "")
                    + "."
                    + cura
                )
                esito.cartelle_perse.append(rel)
                continue
            if m0.genere == "sqlite" and rel in con_rete:


                esito.alla_sua_rete.append(
                    f"{rel} went down during {nome} ({cosa}), its own safety net judges it"
                )
                continue
            if chiave not in prima.copie:
                if not dichiarato:
                    cosa += ", senza dichiararlo"
                esito.da_rimettere_a_mano.append(
                    f"{nome} left {rel} with {cosa}: there was no copy to put back"
                    + (" (database: its net watches it)" if m0.genere == "sqlite" else "")
                )
                continue
            if not dichiarato or v.lo_correggono_le_persone:



                perche = (
                    "lo correggono le persone e non si rimette da solo"
                    if v.lo_correggono_le_persone
                    else "che non lo dichiara"
                )
                tenute = self._due_versioni(prima, chiave, rel, esito)
                if tenute == "due":
                    esito.messe_da_parte.append(
                        f"{rel} è sceso mentre girava {nome}, {perche}: le due versioni sono messe da parte ({cosa})"
                    )
                elif tenute == "prima":


                    adesso = (
                        "il file è rimasto com'era dopo lo stadio"
                        if Path(m0.percorso).exists()
                        else "non c'è più"
                    )
                    esito.messe_da_parte.append(
                        f"{rel} è sceso mentre girava {nome}, {perche}: {adesso}, la versione di prima è messa da "
                        f"parte ({cosa})"
                    )
                else:


                    adesso = (
                        ", il file è rimasto com'era dopo lo stadio"
                        if Path(m0.percorso).exists()
                        else " e il file non c'è più"
                    )
                    esito.messe_da_parte.append(
                        f"{rel} è sceso mentre girava {nome}, {perche}: la versione di prima non si è potuta mettere "
                        f"da parte{adesso} ({cosa})"
                    )
                continue
            da_rimettere.append((chiave, cosa))
        for chiave, m in dopo.items():
            vid, rel = chiave.split("|", 1)
            if (
                chiave not in prima.misure
                and m.esiste
                and vid not in scrive
                and not self.voci[vid].di_altri
            ):
                esito.non_dichiarate.append(f"{rel} ({nome})")
        for chiave, cosa in da_rimettere:
            rel = chiave.split("|", 1)[1]


            depositi_prima = len(esito.depositi)
            try:
                self._rimetti_tenendo(
                    prima.copie[chiave],
                    Path(prima.misure[chiave].percorso),
                    prima.stadio,
                    rel,
                    esito,
                )
            except OSError as e:

                esito.messe_da_parte.append(
                    f"{rel} è sceso mentre girava {nome}, ma la sua versione non si è potuta mettere da parte ({e}): "
                    f"non è stato rimesso ({cosa})"
                )
                continue
            esito.rimesse.append(
                f"{nome} aveva lasciato {rel} con {cosa}: rimesso com'era prima dello stadio, "
                + (
                    "la sua versione è messa da parte"
                    if len(esito.depositi) > depositi_prima
                    else "that had removed it"
                )
            )
            esito.file_rimessi.append(rel)
        if esito.rimesse:


            try:
                esito.segni_rimessi.extend(
                    self.rimetti_segni(prima, scrive, esito, con_rete=con_rete)
                )
            except OSError as e:
                esito.messe_da_parte.append(
                    f"i segni di {nome} non sono stati rimessi, la loro versione non si è potuta mettere da parte ({e})"
                )
        esito.secondi = time.time() - t0
        return esito





def file_del_dato(
    radice: Path, modelli: Iterable[str], non_e_dato: Iterable[str] = ()
) -> list[Path]:
    ""

    import sorgenti

    non_e_dato = tuple(non_e_dato)
    return [
        f
        for f in sorgenti.file_del_dato(radice, modelli)
        if not any(fnmatch(f.name, n) for n in non_e_dato)
    ]


def fotografa_scarico(radice: Path, modelli: Iterable[str], non_e_dato: Iterable[str] = ()) -> dict:
    ""
    t0 = time.time()
    ff = file_del_dato(radice, modelli, non_e_dato)
    righe = {}
    for f in ff:
        if _genere(f) in ("parquet", "jsonl"):
            m = misura(f)
            righe[os.path.relpath(f, radice)] = (m.righe, list(m.colonne or ()))
    return {
        "file": sorted(os.path.relpath(f, radice) for f in ff),
        "righe": righe,
        "secondi": round(time.time() - t0, 3),
    }


def _messe_da_parte(prima: dict, dopo: dict, rel: str, accanto: str | None) -> int:
    ""

    if not accanto:
        return 0
    vicino = os.path.join(os.path.dirname(rel), accanto)
    dopo_r = (dopo.get("righe") or {}).get(vicino)
    if dopo_r is None or dopo_r[0] is None:
        return 0
    prima_r = (prima.get("righe") or {}).get(vicino)
    n_prima = prima_r[0] if prima_r is not None and prima_r[0] is not None else 0
    return max(0, dopo_r[0] - n_prima)


def perdite_scarico(
    prima: dict, dopo: dict, messi_da_parte: dict[str, str] | None = None
) -> list[str]:
    ""





    fuori = []
    messi_da_parte = messi_da_parte or {}
    spariti = sorted(set(prima.get("file", ())) - set(dopo.get("file", ())))
    if spariti:
        fuori.append(f"{len(spariti)} files of the data are no longer there")
    for rel, (n0, col0) in (prima.get("righe") or {}).items():
        if rel not in (dopo.get("righe") or {}):
            continue
        n1, col1 = dopo["righe"][rel]
        if n0 is not None and n1 is not None and n1 < n0:
            accanto = messi_da_parte.get(os.path.basename(rel))
            spostate = _messe_da_parte(prima, dopo, rel, accanto)
            mancano = (n0 - n1) - spostate
            if mancano > 0 and spostate:

                fuori.append(
                    f"{rel} ha {mancano} righe in meno ({n0} → {n1}), {spostate} messe da parte in {accanto}"
                )
            elif mancano > 0:
                fuori.append(f"{rel} ha {n0 - n1} righe in meno ({n0} → {n1})")
        perse = [c for c in col0 or () if c not in set(col1 or ())]
        if perse:



            fuori.append(f"{rel} ha perso {len(perse)} colonne ({', '.join(perse)})")
    return fuori





def elenchi_messe_da_parte(radice: Path) -> list[Path]:
    ""


    radice = Path(radice)
    trovati = [
        *radice.glob(f"work/sbk/pipeline-fullrun/*/guardia/{ELENCO_MESSE_DA_PARTE}"),
        *radice.glob(f"system/guardia-stadi/*/{ELENCO_MESSE_DA_PARTE}"),
    ]
    return sorted(trovati, key=lambda p: p.stat().st_mtime, reverse=True)


def main(argv: list[str]) -> int:
    ""



    if not argv or argv[0] != "messe-da-parte":
        print(main.__doc__)
        return 2
    resto = [a for a in argv[1:] if a != "--apri"]
    if resto:
        elenco = Path(resto[0]) / ELENCO_MESSE_DA_PARTE
    else:
        radice = Path(os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data")
        trovati = elenchi_messe_da_parte(radice)
        if not trovati:
            print("No version set aside in the runs that exist.")
            return 0
        elenco = trovati[0]
    if not elenco.is_file():
        print(f"No version set aside in {elenco.parent}.")
        return 0
    print(f"Versioni messe da parte, in {elenco.parent / CARTELLA_MESSE_DA_PARTE}:")
    for riga in elenco.read_text(encoding="utf-8").splitlines():
        campi = riga.split("\t")
        if len(campi) >= 5:
            ora, stadio, file, versione, dove = campi[:5]
            print(f"  {ora}  {stadio}  {file}  ({versione})  {dove}")
    if "--apri" in argv:
        subprocess.run(["/usr/bin/open", str(elenco.parent / CARTELLA_MESSE_DA_PARTE)], check=False)
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main(sys.argv[1:]))
