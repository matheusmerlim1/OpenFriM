"""Desenho da sapata (22/dez, revisão do coordenador): nenhum texto (títulos, cotas, σmax, legenda) encosta em
outro nem sai do quadro, inclusive com valores extremos (h pequeno, aterro grande, A pequeno, pedestal alto); a cota
a0 não invade o título da planta; o texto da cota fica afastado do traço (o realce largo do campo em foco não o
cobre)."""
import pytest

from interface import sapata_esquema as ES
from nucleo import sapatas_dados as D

BASE = {**D.PADRAO, "A": 2000, "B": 1600, "h": 600, "h0": 300, "a0_ef": 400, "b0_ef": 300, "sup": True,
        "n_arr": 4, "phi_arr": 16, "ped": True, "ap": 500, "bp": 400, "hp": 400, "hs": 500,
        "pressao": {"plano": (180, 150, 0), "smax": 330, "combo": "C1"}}
CASOS = {
    "normal": {},
    "h_pequeno_aterro_grande": {"h": 150, "h0": 150, "hs": 3000},
    "A_pequeno": {"A": 450, "B": 450, "a0_ef": 400, "b0_ef": 400, "ap": 420, "bp": 420},
    "A_pequeno_aterro_grande": {"A": 500, "B": 3000, "h": 200, "h0": 100, "hs": 2500, "ped": False},
    "pedestal_alto": {"hp": 4000, "hs": 100},
    "enorme": {"A": 12000, "B": 300, "h": 2500, "h0": 600, "hs": 0},
    "sem_pressao": {"pressao": None, "hs": 0, "ped": False},
    "levanta": {"pressao": {"plano": (50, 400, 0), "smax": 450, "combo": "ELU-12"}},
}


def _medir(t):
    return (7.0 * len(t) + 3, 15.0)


def _textos(prims):
    return [p for p in prims if "rect" in p]


def _cruza(a, b):
    return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])


@pytest.mark.parametrize("caso", CASOS)
@pytest.mark.parametrize("tam", [(460, 560), (360, 420), (300, 380), (700, 800)])
@pytest.mark.parametrize("destaque", [None, "h", "hs", "a0"])
def test_textos_sem_sobreposicao_e_dentro(caso, tam, destaque):
    W, H = tam
    v = {**BASE, **CASOS[caso], "destaque": destaque}
    ts = _textos(ES.esquema(v, W, H, _medir))
    assert {"titulo_planta", "titulo_corte", "legenda"} <= {t["nome"] for t in ts}
    for t in ts:
        x, y, w, h = t["rect"]
        assert x >= 0 and y >= 0 and x + w <= W + 1e-6 and y + h <= H + 1e-6, (caso, t["texto"])
    for i, a in enumerate(ts):
        for b in ts[i + 1:]:
            assert not _cruza(a["rect"], b["rect"]), (caso, tam, a["texto"], b["texto"])


@pytest.mark.parametrize("caso", CASOS)
def test_texto_da_cota_longe_do_traco_e_do_realce(caso):
    W, H = 460, 560
    for p in ES.esquema({**BASE, **CASOS[caso]}, W, H, _medir):
        if p["t"] != "cota":
            continue
        (x1, y1), (x2, y2) = p["p"]
        x, y, w, h = p["rect"]
        realce = 3.0                                             # meia largura do traço de realce (6 px)
        if abs(x1 - x2) < 0.5:                                   # vertical: o texto não toca a faixa do traço
            if min(y1, y2) < y + h and y < max(y1, y2):
                assert x >= x1 + realce + 1 or x + w <= x1 - realce - 1, (caso, p["texto"])
        elif min(x1, x2) < x + w and x < max(x1, x2):
            assert y >= y1 + realce + 1 or y + h <= y1 - realce - 1, (caso, p["texto"])


def test_cota_a0_abaixo_do_titulo_da_planta():
    ps = {p["nome"]: p for p in ES.esquema(BASE, 460, 560, _medir) if "rect" in p}
    t, a0 = ps["titulo_planta"]["rect"], ps["a0"]["rect"]
    assert a0[1] >= t[1] + t[3]


def test_legenda_quebra_em_linhas_sem_perder_texto():
    v = {**BASE, "n_a": 7}
    ps = [p for p in ES.esquema(v, 300, 380, _medir) if p.get("nome", "").startswith("legenda")]
    texto = " ".join(p["texto"] for p in ps)
    assert len(ps) >= 2 and texto == D.texto_armadura(D.normalizar({k: v[k] for k in D.PADRAO}))
