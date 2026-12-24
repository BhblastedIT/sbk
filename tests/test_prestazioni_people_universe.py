""









from __future__ import annotations

import importlib.util
import random
import sys
import time
from pathlib import Path

import pytest
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
CS = TOOLS / "cross-source"
for _p in (str(TOOLS), str(CS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


@pytest.fixture(scope="module")
def pu():
    spec = importlib.util.spec_from_file_location(
        "xs_l2_people_universe_prestazioni", CS / "xs-l2-people-universe.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_people_universe_prestazioni"] = mod
    spec.loader.exec_module(mod)
    return mod


def _cluster_di_prima(pu, all_mentions):
    ""
    PersonEntity = pu.PersonEntity
    email_groups = {}
    name_only = []
    for m in all_mentions:
        if m.email and "@" in m.email and m.email != "nan":
            email_key = m.email.lower().strip()
            if email_key not in email_groups:
                email_groups[email_key] = PersonEntity(canonical_name=m.name)
            entity = email_groups[email_key]
            entity.emails.add(email_key)
            entity.aliases.add(m.name)
            entity.sources.add(m.source_id)
            entity.source_types.add(m.source_type)
            if m.context and len(entity.contexts) < 5:
                entity.contexts.append(m.context)
            entity.mention_count += 1
            if m.date:
                if not entity.first_seen or m.date < entity.first_seen:
                    entity.first_seen = m.date
                if not entity.last_seen or m.date > entity.last_seen:
                    entity.last_seen = m.date
            if len(m.name) > len(entity.canonical_name):
                entity.canonical_name = m.name
        else:
            name_only.append(m)

    remaining = []
    for m in name_only:
        matched = False
        for entity in email_groups.values():
            for alias in entity.aliases:
                if pu._names_match(m.name, alias):
                    entity.aliases.add(m.name)
                    entity.sources.add(m.source_id)
                    entity.source_types.add(m.source_type)
                    if m.context and len(entity.contexts) < 5:
                        entity.contexts.append(m.context)
                    entity.mention_count += 1
                    if len(m.name) > len(entity.canonical_name):
                        entity.canonical_name = m.name
                    matched = True
                    break
            if matched:
                break
        if not matched:
            remaining.append(m)

    name_blocks = {}
    for m in remaining:
        last = pu._get_last_name(m.name)
        key = last[0] if last else "?"
        name_blocks.setdefault(key, []).append(m)

    name_entities = []
    for _block_key, block_mentions in name_blocks.items():
        block_entities = []
        for m in block_mentions:
            matched = False
            m_lower = m.name.lower()
            for entity in block_entities:
                for alias in entity.aliases:
                    if fuzz.token_sort_ratio(m_lower, alias.lower()) >= pu.FUZZY_THRESHOLD:
                        entity.aliases.add(m.name)
                        entity.sources.add(m.source_id)
                        entity.source_types.add(m.source_type)
                        if m.context and len(entity.contexts) < 5:
                            entity.contexts.append(m.context)
                        entity.mention_count += 1
                        if len(m.name) > len(entity.canonical_name):
                            entity.canonical_name = m.name
                        matched = True
                        break
                if matched:
                    break
            if not matched:
                entity = PersonEntity(
                    canonical_name=m.name,
                    aliases={m.name},
                    sources={m.source_id} if m.source_id else set(),
                    source_types={m.source_type},
                    contexts=[m.context] if m.context else [],
                    mention_count=1,
                    first_seen=m.date,
                    last_seen=m.date,
                )
                block_entities.append(entity)
        name_entities.extend(block_entities)

    all_entities = list(email_groups.values()) + name_entities
    all_entities.sort(key=lambda e: e.mention_count, reverse=True)
    return all_entities


def _firma(ents):
    return [
        (
            e.canonical_name,
            sorted(e.aliases),
            sorted(e.emails),
            sorted(e.sources),
            sorted(e.source_types),
            list(e.contexts),
            e.mention_count,
            e.first_seen,
            e.last_seen,
        )
        for e in ents
    ]


NOMI = ["Marco", "Marca", "Giulia", "Giulio", "Anna", "Annamaria", "Luca", "Lucia", "Sara", "Zoe"]
COGNOMI = [
    "Rossi",
    "Rosi",
    "Russo",
    "Bianchi",
    "Bianco",
    "Verdi",
    "Neri",
    "Nero",
    "De Santis",
    "Esposito",
]


def _refuso(rnd: random.Random, s: str) -> str:
    if len(s) < 3 or rnd.random() < 0.6:
        return s
    i = rnd.randrange(1, len(s) - 1)
    return s[:i] + rnd.choice("aeioutrs") + s[i + 1 :]


def _menzioni(pu, seme: int, n: int, quota_email: float = 0.4):
    rnd = random.Random(seme)
    out = []
    for k in range(n):
        forma = rnd.random()
        nome, cognome = rnd.choice(NOMI), rnd.choice(COGNOMI)
        if forma < 0.6:
            name = f"{_refuso(rnd, nome)} {_refuso(rnd, cognome)}"
        elif forma < 0.75:
            name = f"{cognome} {nome}"
        elif forma < 0.85:
            name = nome
        elif forma < 0.92:
            name = f"{nome} {rnd.choice(NOMI)} {cognome}"
        else:
            name = f"{nome}  {cognome}".upper()
        email = ""
        if rnd.random() < quota_email:
            email = f"{nome}.{cognome}{rnd.randint(0, 3)}@esempio.example".replace(" ", "")
            if rnd.random() < 0.1:
                email = email.upper() + " "
        out.append(
            pu.PersonMention(
                name=name,
                email=email,
                source_type=rnd.choice(["email", "whatsapp", "calendar"]),
                source_id=f"s{rnd.randint(0, 50)}",
                context=rnd.choice(["", f"contesto {k}"]),
                date=rnd.choice(["", f"2026-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d}"]),
            )
        )
    return out


def test_parole_ordinate_e_token_sort_ratio_sono_la_stessa_misura(pu):
    casi = [
        "marco rossi",
        "rossi marco",
        "  marco   rossi  ",
        "marco\trossi",
        "marco\u00a0rossi",
        "marco\u00a0rossi\u0100",
        "marco\x85rossi",
        "de santis anna",
        "josé garcía",
        "a",
        "",
        "zoe zoe zoe",
    ]
    for a in casi:
        for b in casi:
            assert fuzz.token_sort_ratio(a, b) == fuzz.ratio(
                pu._parole_ordinate(a), pu._parole_ordinate(b)
            ), (a, b)


    rnd = random.Random(19)
    alfabeto = list("abAéz") + [
        "\x85",
        "\xa0",
        " ",
        "\t",
        "\x1c",
        "\u1680",
        "\u2000",
        "\u3000",
        "\u0100",
        "\U0001f600",
    ]
    for _ in range(20_000):
        a = "".join(rnd.choice(alfabeto) for _ in range(rnd.randint(0, 9)))
        b = "".join(rnd.choice(alfabeto) for _ in range(rnd.randint(0, 9)))
        assert fuzz.token_sort_ratio(a, b) == fuzz.ratio(
            pu._parole_ordinate(a), pu._parole_ordinate(b)
        ), (a, b)


@pytest.mark.parametrize("seme", [1, 2, 3, 4, 5, 6])
def test_stessa_uscita_della_versione_di_prima(pu, seme):
    menzioni = _menzioni(pu, seme, 700)
    prima = _cluster_di_prima(pu, menzioni)
    dopo = pu.cluster_mentions(menzioni)
    assert _firma(dopo) == _firma(prima)

    assert any(e.emails and len(e.aliases) > 1 for e in dopo)
    assert any(not e.emails and e.mention_count > 1 for e in dopo)

    assert pu.build_dataframe(dopo).equals(pu.build_dataframe(prima))


def test_casi_al_bordo(pu):
    M = pu.PersonMention
    menzioni = [
        M(name="Anna Rossi", email="anna@esempio.example", source_type="email", source_id="1"),
        M(
            name="Anna Rossi", email="altra@esempio.example", source_type="email", source_id="2"
        ),
        M(
            name="anna rossi", source_type="whatsapp", source_id="3"
        ),
        M(name="Anna Rosi", source_type="whatsapp", source_id="4"),
        M(
            name="Anna Russo", source_type="whatsapp", source_id="5"
        ),
        M(
            name="Anna Rossa", source_type="whatsapp", source_id="6"
        ),
        M(name="Zoe", source_type="calendar", source_id="7"),
        M(name="ZOE", source_type="calendar", source_id="8"),
        M(
            name="Mario", email="nan", source_type="calendar", source_id="9"
        ),
        M(name="Mario", email="senza-chiocciola", source_type="calendar", source_id="10"),
    ]
    assert _firma(pu.cluster_mentions(menzioni)) == _firma(_cluster_di_prima(pu, menzioni))
    assert pu.cluster_mentions([]) == []
    solo_email = [M(name="A B", email="a@esempio.example", source_type="email", source_id="1")]
    assert _firma(pu.cluster_mentions(solo_email)) == _firma(_cluster_di_prima(pu, solo_email))


def test_piu_veloce_della_versione_di_prima(pu):
    ""
    menzioni = _menzioni(pu, 99, 1600, quota_email=0.5)
    t = time.perf_counter()
    prima = _cluster_di_prima(pu, menzioni)
    t_prima = time.perf_counter() - t
    t = time.perf_counter()
    dopo = pu.cluster_mentions(menzioni)
    t_dopo = time.perf_counter() - t
    assert _firma(dopo) == _firma(prima)
    assert t_dopo * 3 < t_prima, (t_prima, t_dopo)
