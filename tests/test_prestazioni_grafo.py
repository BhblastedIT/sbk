""










from __future__ import annotations

import importlib.util
import random
import sys
import time
from pathlib import Path

import networkx as nx
import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
CS = TOOLS / "cross-source"
for _p in (str(TOOLS), str(CS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

TOLLERANZA = 1e-3


@pytest.fixture(scope="module")
def gr():
    spec = importlib.util.spec_from_file_location("xs_l3_graph_prestazioni", CS / "xs-l3-graph.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l3_graph_prestazioni"] = mod
    spec.loader.exec_module(mod)
    return mod


def _norm(d: dict) -> dict:
    m = max(d.values()) if d else 0
    return {k: (v / m if m else 0.0) for k, v in d.items()}


def _grafo(seme: int, n: int, m: int, decimali: bool) -> nx.Graph:
    rnd = random.Random(seme)
    G = nx.gnm_random_graph(n, m, seed=seme)
    G = nx.relabel_nodes(G, {i: f"p_{i}" for i in G.nodes()})
    for u, v in G.edges():
        G[u][v]["weight"] = round(rnd.uniform(0.1, 9.0), 3) if decimali else rnd.randint(1, 6)
    return G


def test_la_tolleranza_e_quella_scritta_nello_stadio(gr):
    assert gr.BETWEENNESS_TOLLERANZA == TOLLERANZA


@pytest.mark.parametrize("seme", [1, 2, 3])
def test_pesi_interi_valori_uguali(gr, seme):
    G = _grafo(seme, 120, 400, decimali=False)
    G.add_node("p_isolato")
    a = _norm(gr._betweenness(G))
    b = _norm(nx.betweenness_centrality(G, weight="weight"))
    assert a.keys() == b.keys()
    assert max(abs(a[k] - b[k]) for k in a) < 1e-9


@pytest.mark.parametrize("seme", [4, 5, 6])
def test_pesi_decimali_valori_entro_la_tolleranza(gr, seme):
    G = _grafo(seme, 120, 400, decimali=True)
    a = _norm(gr._betweenness(G))
    b = _norm(nx.betweenness_centrality(G, weight="weight"))
    assert a.keys() == b.keys()
    assert max(abs(a[k] - b[k]) for k in a) <= TOLLERANZA


def test_pesi_che_igraph_non_prende_restano_su_networkx(gr):
    G = _grafo(7, 60, 150, decimali=False)
    u, v = next(iter(G.edges()))
    G[u][v]["weight"] = 0
    assert gr._betweenness(G) == nx.betweenness_centrality(G, weight="weight")
    vuoto = nx.Graph()
    vuoto.add_node("p_solo")
    assert _norm(gr._betweenness(vuoto)) == {"p_solo": 0.0}


def test_compute_centrality_stesse_chiavi_e_valori_entro_la_tolleranza(gr, monkeypatch):
    G = _grafo(8, 150, 500, decimali=True)
    for n in G.nodes():
        G.nodes[n]["node_type"] = "person"
        G.nodes[n]["name"] = n
    G.add_node("o_azienda", node_type="organization", name="azienda")
    for n in list(G.nodes())[:20]:
        if n != "o_azienda":
            G.add_edge(n, "o_azienda", edge_type="works_at", weight=1)
    G.add_node("p_senza_archi", node_type="person", name="p_senza_archi")

    G.add_edge("p_1", "p_2", edge_type="works_at", weight=1)

    dopo = gr.compute_centrality(G)
    monkeypatch.setattr(gr, "_betweenness", lambda H: nx.betweenness_centrality(H, weight="weight"))
    prima = gr.compute_centrality(G)

    assert dopo.keys() == prima.keys()
    for k in prima:
        assert dopo[k].keys() == prima[k].keys()
        assert dopo[k]["pagerank"] == prima[k]["pagerank"]
        assert dopo[k]["eigenvector"] == prima[k]["eigenvector"]
        assert abs(dopo[k]["betweenness"] - prima[k]["betweenness"]) <= TOLLERANZA
        assert abs(dopo[k]["composite"] - prima[k]["composite"]) <= 0.3 * TOLLERANZA + 1e-6


def test_piu_veloce_di_networkx(gr):
    ""
    G = _grafo(9, 300, 1500, decimali=True)
    t = time.perf_counter()
    nx.betweenness_centrality(G, weight="weight")
    t_nx = time.perf_counter() - t
    t = time.perf_counter()
    gr._betweenness(G)
    t_ig = time.perf_counter() - t
    assert t_ig * 10 < t_nx, (t_nx, t_ig)
