"""Rodada 53 de tempo: configuração das cascas e hash do guardado sem cópias.

- casca_config.efetivo/geral/peso_area: configuração geral guardada pelos valores crus — o mesmo dict de antes (efetivo é
  chamado 2× por área; galpão em cascas, 45 312 cascas);
- solver_casca_cache._hash com os bytes direto da memória do array = o hash de antes (tobytes + texto)."""
import hashlib
import json

import numpy as np

from nucleo import casca_config as CC
from nucleo import solver_casca_cache as SCC

# ---- efetivo / geral -------------------------------------------------------------------------------------------
def _geral_antes(m):
    v = CC._v(m)
    form = str(v.get(CC.K_FORM, "espessa") or "espessa")
    ref = str(v.get(CC.K_REF, "meio") or "meio")
    return {"form": form if form in CC.FORMULACOES else "espessa", "ref": ref if ref in CC.REFERENCIAS else "meio",
            "razao": min(max(CC._num(v.get(CC.K_RAZAO, 0.5), 0.5), 0.0), 1.0),
            "tol": max(CC._num(v.get(CC.K_TOL), CC.TOL_PADRAO), 1e-3),
            "malha": float(getattr(m, "malha_area", 0) or 500.0)}


def _efetivo_antes(m, k):
    a = m.areas.get(k) or {}
    s = m.secoes_area.get(a.get("secao")) or {}
    g, d = _geral_antes(m), CC.da_area(m, k)
    t = float(d.get("t") or s.get("espessura") or 0.0)
    ref = d.get("ref", g["ref"])
    razao = float(d.get("razao", g["razao"]))
    pos = {"meio": 0.5, "topo": 1.0, "fundo": 0.0}.get(ref, razao)
    return {"t": t, "mat": d.get("mat") or s.get("Material", ""), "form": d.get("form", g["form"]), "ref": ref,
            "razao": razao, "malha": float(d.get("malha") or a.get("malha") or 0.0) or g["malha"],
            "inv": bool(d.get("inv", False)), "exc": (0.5 - pos) * t}


def test_efetivo_e_geral_iguais_aos_de_antes():
    from types import SimpleNamespace as NS
    m = NS(verificacao={}, areas={1: {"secao": "S"}, 2: {"secao": "S", "chapa": "C1", "malha": 80.0}, 3: {}},
           secoes_area={"S": {"espessura": 6.3, "Material": "A36"}}, malha_area=0,
           materiais={"A36": {"gama": 7.85e-5}, "X": {"gama": 2.5e-5}})
    valores = [{}, {CC.K_FORM: "fina", CC.K_REF: "topo"}, {CC.K_RAZAO: True}, {CC.K_RAZAO: 1}, {CC.K_RAZAO: "0,3"},
               {CC.K_RAZAO: 1.0, CC.K_TOL: "x"}, {CC.K_REF: "razao", CC.K_RAZAO: 0.25, CC.K_TOL: 2},
               {CC.K_FORM: None, CC.K_REF: ""}, {CC.K_TOL: [1, 2]}, {CC.K_TOL: 1e-9}]
    areas = [{}, {"area:1": {"t": 9.5, "ref": "fundo"}, "chapa:C1": {"razao": 0.8, "ref": "razao", "inv": True}},
             json.dumps({"area:3": {"mat": "X", "malha": 40}})]
    for malha in (0, 250.0, True):
        m.malha_area = malha
        for v in valores:
            for aj in areas:
                m.verificacao = dict(v, **({CC.K_AREAS: aj} if aj else {}))
                g = CC.geral(m)
                assert g == _geral_antes(m) and [type(x) for x in g.values()] == [type(x) for x in
                                                                                    _geral_antes(m).values()]
                g["form"] = "estragado"                       # quem altera o devolvido não estraga o guardado
                for k in (1, 2, 3):
                    e, e0 = CC.efetivo(m, k), _efetivo_antes(m, k)
                    assert e == e0 and repr(e) == repr(e0), (malha, v, aj, k)
                assert CC.tolerancia(m) == CC.TOL_PADRAO
                m.verificacao[CC.K_MODELO] = "cascas"
                assert CC.tolerancia(m) == _geral_antes(m)["tol"]
                for k in (1, 2, 3):                           # peso_area só com "t"/"mat" = o de efetivo inteiro
                    s = m.secoes_area["S"]
                    e0 = _efetivo_antes(m, k)
                    p, p0 = CC.peso_area(m, k, s), (m.materiais.get(e0["mat"], {}).get("gama", 0.0), e0["t"])
                    assert p == p0 and repr(p) == repr(p0), (malha, v, aj, k)


def test_hash_sem_copia_igual_ao_de_antes():
    def antes(*arrs):
        h = hashlib.blake2b(digest_size=20)
        for a in arrs:
            a = np.ascontiguousarray(a)
            h.update(a.tobytes() + str((a.shape, a.dtype.str)).encode())
        return h.hexdigest()
    r = np.random.default_rng(1)
    arrs = (r.normal(size=(7, 3)), np.arange(5, dtype=np.int64), np.zeros(0), np.array([3]), r.normal(size=(4, 4)).T,
            np.frombuffer(b"casca|placa", np.uint8), np.array([True, False]))
    assert SCC._hash(*arrs) == antes(*arrs)
