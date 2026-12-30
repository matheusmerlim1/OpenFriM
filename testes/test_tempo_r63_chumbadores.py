"""Tempo r63 (2): 1ª troca de combinação depois da verificação (galpão 24 apoios: 552 → ~305 ms) — o cone (17.6.2)
guarda tudo o que não depende das trações (só ψec,N é refeito), a chave do chumbador é feita uma vez por
resistencias() e aceita listas (o grupo de ressalto, com "pontos", não era guardado) e o fator de cálculo de cada
combinação é lido uma vez por resultados(). As mesmas resistências, razões e resultados — a conta antiga do cone
está copiada abaixo."""
import math
import random

import numpy as np

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_geom as G
from nucleo import comparacao as CP

RES = {"ligacao": "ressalto", "n": 4, "raio": 100 * math.sqrt(2), "tipo": "pre", "d": "5/8", "material": "F1554-36",
       "hef": 200, "fc": 25, "bx": 300, "by": 300, "hp": 300, "laje": 150}
PLACA = {"ligacao": "placa", "tipo": "pos", "d": "3/4", "material": "F1554-36", "hef": 150, "fc": 30,
         "colunas": 2, "linhas": 3, "sx": 150, "sy": 120, "borda": 120, "fissurado": False}


def _cone_antigo(ch, P, T=None, kc=False):
    c = G.bordas(ch, P)
    hef = A.hef_efetiva(ch, P, c)
    lado = {f: 1.5 * hef if v is None else min(1.5 * hef, max(v, 0.0)) for f, v in c.items()}
    lx = float(P[:, 0].max() - P[:, 0].min())
    ly = float(P[:, 1].max() - P[:, 1].min())
    ANc = (lx + lado["-x"] + lado["+x"]) * (ly + lado["-y"] + lado["+y"])
    ANco = 9.0 * hef * hef
    psi_ec = 1.0
    if T is not None and T.sum() > 0:
        for k in (0, 1):
            e = abs(float((T * P[:, k]).sum() / T.sum() - P[:, k].mean()))
            psi_ec *= min(1.0, 1.0 / (1.0 + e / (1.5 * hef)))
    ca = G.c_min(ch, P)
    psi_ed = 1.0 if ca is None or ca >= 1.5 * hef else 0.7 + 0.3 * max(ca, 0.0) / (1.5 * hef)
    psi_c = 1.0 if ch["fissurado"] else (1.25 if ch["tipo"] == "pre" else 1.4)
    psi_cp = 1.0
    cmin = G.c_min(ch)
    if ch["tipo"] == "pos" and not ch["fissurado"] and cmin is not None:
        cac = 4.0 * float(ch["hef"])
        psi_cp = 1.0 if cmin >= cac else max(cmin, 1.5 * hef) / cac
    return min(ANc, len(P) * ANco) / ANco * psi_ec * psi_ed * psi_c * psi_cp * A._nb(ch, hef)


def test_cone_igual_ao_antigo():
    rnd = random.Random(63)
    for var in (RES, {**RES, "n": 6, "raio": 110.0}, {**RES, "tipo": "pos", "np": 30}, PLACA,
                {**PLACA, "borda": None}, {**PLACA, "tipo": "pre", "hef": 300, "fissurado": True}):
        ch = CH.normalizar(dict(var))
        A._CONE.clear()
        for _ in range(12):
            R = [rnd.uniform(-5e4, 5e4) for _ in range(3)] + [rnd.uniform(-2e7, 2e7) for _ in range(3)]
            f = A.forcas(ch, R)
            P, T = f["P"], f["T"]
            tr = T > 1e-9
            for args in ((P,), (P[tr], T[tr])) if tr.any() else ((P,),):
                assert repr(A.cone(ch, *args)) == repr(_cone_antigo(ch, *args))
        assert 1 <= len(A._CONE) <= 1 + 2 ** len(f["P"])


def test_grupo_de_ressalto_igual_e_guardado(tmp_path, monkeypatch):
    from testes.test_chumbadores_memoria_grupo import modelo
    p = modelo(tmp_path)
    rods = [p.rodar("C1", "1a", "interno"), p.rodar("C2", "1a", "interno")]
    CH._CACHE.clear()
    A._CONE.clear()
    A._FIXOS.clear()
    novo = CH.resultados(p, rods)
    assert any(r.get("grupo") for r in novo)
    gch = next(r["grupo"]["ch"] for r in novo if r.get("grupo"))
    assert A._chave_ch(gch) is not None                     # com "pontos" (lista): guardado
    CH._CACHE.clear()
    monkeypatch.setattr(A, "cone", _cone_antigo)
    monkeypatch.setattr(A, "_chave_ch", lambda ch: None)    # nada guardado: a conta de antes
    velho = CH.resultados(p, rods)
    assert _norm(novo) == _norm(velho)
    for ch in p.sap.chumbadores.values():
        ch.pop("fator", None)                               # fator pela combinação (combos_majoradas)
    n = []
    orig = CP.combos_majoradas
    monkeypatch.setattr(CP, "combos_majoradas", lambda m, c: (n.append(1), orig(m, c))[1])
    CH._CACHE.clear()
    r = CH.resultados(p, rods)
    assert len(n) == 2 and len(r) == 4                      # uma vez por combinação (eram apoios × combinações)
    assert {c: fat for c, _, fat in r[0]["cargas"]} == {c: CH.fator(p.sap, c, r[0]["ch"]) for c in ("C1", "C2")}


def _norm(x):
    if isinstance(x, dict):
        return {k: _norm(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_norm(v) for v in x]
    if isinstance(x, np.ndarray):
        return ("arr", x.dtype.str, x.shape, x.tobytes())
    return repr(x) if isinstance(x, float) else x
