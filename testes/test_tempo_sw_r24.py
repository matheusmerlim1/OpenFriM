"""Rodada 24 de tempo do SOLIDWORKS: (1) conectar à instância própria não pede o objeto COM das outras (o
SOLIDWORKS do usuário ocupado custava 1,8 s por conexão); (2) corte_corpos com as caixas dos corpos pula os corpos
longe do corte sem mudar o contorno escolhido."""
from __future__ import annotations

import sys
import types

import numpy as np

from nucleo import sw_com as SC
from nucleo.sw_corte import caixas, corte_corpos


class _Mk:
    def __init__(self, nome):
        self.nome = nome

    def GetDisplayName(self, ctx, outro):
        return self.nome


class _Obj:
    def __init__(self, nome):
        self.nome = nome

    def QueryInterface(self, iid):
        return self.nome


class _Rot:
    def __init__(self, nomes):
        self.nomes, self.pedidos = nomes, []

    def EnumRunning(self):
        return [_Mk(n) for n in self.nomes]

    def GetObject(self, mk):
        self.pedidos.append(mk.nome)
        return _Obj(mk.nome)


def _rot_falso(monkeypatch, nomes):
    rot = _Rot(nomes)
    pc = types.SimpleNamespace(GetRunningObjectTable=lambda: rot, CreateBindCtx=lambda n: None, IID_IDispatch=1)
    monkeypatch.setattr(SC, "_pc", lambda: pc)
    cl = types.SimpleNamespace(Dispatch=lambda o: ("sw", o))
    monkeypatch.setitem(sys.modules, "win32com", types.SimpleNamespace(client=cl))
    monkeypatch.setitem(sys.modules, "win32com.client", cl)
    return rot


def test_instancias_so_pede_o_objeto_dos_pids_pedidos(monkeypatch):
    rot = _rot_falso(monkeypatch, ["SolidWorks_PID_10", "Outro", "SolidWorks_PID_20", "SolidWorks_PID_30"])
    assert SC.pids_abertos() == {10, 20, 30}
    assert rot.pedidos == []                                  # só nomes
    out = SC.instancias({20})
    assert list(out) == [20] and rot.pedidos == ["SolidWorks_PID_20"]
    rot.pedidos.clear()
    assert set(SC.instancias()) == {10, 20, 30} and len(rot.pedidos) == 3   # sem pids: todas (como antes)


def _caixa(c, h=(10.0, 10.0, 200.0)):
    """Prisma (12 triângulos) centrado em c, comprido em z."""
    c, h = np.asarray(c, float), np.asarray(h, float) / 2
    v = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], float) * h + c
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1),
         (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return np.array([[v[i] for i in t] for t in f])


def test_corte_corpos_com_caixas_da_o_mesmo_contorno():
    rng = np.random.default_rng(24)
    corpos = [_caixa((x, y, 0.0)) for x, y in rng.uniform(-300, 300, (40, 2))] + [_caixa((0.0, 0.0, 0.0))]
    corpos.append(np.zeros((0, 3, 3)))                        # corpo sem malha
    cx = caixas(corpos)
    for (a, b, raio, t) in [((0, 0, -100), (0, 0, 100), 30.0, 0.5), ((0, 0, -100), (0, 0, 100), 30.0, 0.3),
                            ((5, 3, -90), (5, 3, 90), 400.0, 0.7), ((1000, 0, -50), (1000, 0, 50), 20.0, 0.5)]:
        sem = corte_corpos(corpos, a, b, raio, t)
        com = corte_corpos(corpos, a, b, raio, t, cx)
        assert sem.shape == com.shape and np.array_equal(sem, com)
