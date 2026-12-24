"""Rodada 25 de tempo do SOLIDWORKS (sem SOLIDWORKS: objetos COM falsos que contam as idas ao servidor).

(1) sw_invoca: o DISPID de cada (interface, nome) é pedido uma vez só; (2) sw_malha.triangulos pelo Invoke direto
dá a mesma malha, por corpo e na mesma ordem, que o caminho antigo, pedindo o nome de cada corpo uma vez;
(3) SemRedesenho desliga vista/árvore/esboço durante a gravação e devolve tudo como estava, mesmo com erro."""
from __future__ import annotations

import numpy as np
import pytest

from nucleo import sw_com, sw_invoca as I, sw_malha


class _Cru:
    """PyIDispatch falso: GetIDsOfNames + Invoke, contando as chamadas (cada uma é uma ida ao SOLIDWORKS)."""
    log: list = []

    def __init__(self, **metodos):
        self.metodos = metodos
        self._ids = {n: k + 100 for k, n in enumerate(sorted(metodos))}

    def GetIDsOfNames(self, nome):
        _Cru.log.append(("ids", nome))
        return self._ids[nome]

    def Invoke(self, dispid, lcid, flags, quer, *args):
        nome = next(n for n, k in self._ids.items() if k == dispid)
        _Cru.log.append(("inv", nome))
        v = self.metodos[nome]
        return v(*args) if callable(v) else v


def _peca(rng, n_corpos=3, faces_por_corpo=4):
    corpos = [_Cru(Name=f"Corpo{k}") for k in range(n_corpos)]
    faces, esperado = [], {}
    for f in range(n_corpos * faces_por_corpo):
        c = corpos[(f * 7) % n_corpos]                       # faces de corpos intercalados
        t = rng.uniform(-1, 1, (int(rng.integers(1, 5)), 9)) if f != 5 else ()   # face 5: sem malha
        faces.append(_Cru(GetTessTriangles=lambda _, t=tuple(np.ravel(t)): t, GetBody=c))
        if len(t):
            esperado.setdefault(c.metodos["Name"], []).append(np.asarray(t).reshape(-1, 3, 3) * 1000)
    return _Cru(GetFaces=tuple(faces)), {k: np.vstack(v) for k, v in esperado.items()}, corpos


@pytest.fixture(autouse=True)
def _limpo():
    I.limpar()
    _Cru.log = []
    yield
    I.limpar()


def test_dispid_pedido_uma_vez_por_interface_e_nome():
    a, b = _Cru(Name="a"), _Cru(Name="b")
    assert [I.chamar(o, "corpo", "Name") for o in (a, b, a, b)] == ["a", "b", "a", "b"]
    assert [x for x in _Cru.log if x[0] == "ids"] == [("ids", "Name")]
    assert sum(x[0] == "inv" for x in _Cru.log) == 4


def test_cru_aceita_cdispatch():
    class _Embrulho:
        _oleobj_ = _Cru(Name="x")
    assert I.chamar(_Embrulho(), "corpo", "Name") == "x"


def test_triangulos_mesma_malha_por_corpo_e_nome_uma_vez():
    feat, esperado, corpos = _peca(np.random.default_rng(25))
    nomes, primeiro = set(), []
    tri = sw_malha.triangulos(feat, nomes, primeiro)
    assert nomes == set(esperado)
    assert len(tri) == len(esperado)
    for t, (k, e) in zip(tri, esperado.items()):            # mesma ordem (1ª face de cada corpo)
        assert np.array_equal(t, e), k
    assert sum(x == ("inv", "Name") for x in _Cru.log) == len(corpos)   # antes: 1 por face
    assert primeiro == [corpos[0]]
    assert sw_com.triangulos is sw_malha.triangulos           # nome importável de sempre


def test_triangulos_corpo_da_primeira_face_sem_malha():
    c = _Cru(Name="C")
    f0 = _Cru(GetTessTriangles=(), GetBody=c)
    f1 = _Cru(GetTessTriangles=tuple(range(9)), GetBody=c)
    primeiro = []
    tri = sw_malha.triangulos(_Cru(GetFaces=(f0, f1)), None, primeiro)
    assert primeiro == [c] and len(tri) == 1 and tri[0].shape == (1, 3, 3)


def test_malha_corpo():
    f = _Cru(GetTessTriangles=tuple(float(x) for x in range(18)))
    vazio = _Cru(GetTessTriangles=())
    ts = sw_malha.malha_corpo(_Cru(GetFaces=(f, vazio)))
    assert len(ts) == 1 and ts[0].shape == (2, 3, 3) and ts[0][1, 2, 2] == 17000.0


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def test_sem_redesenho_desliga_e_devolve():
    vista = _Obj(EnableGraphicsUpdate=True)
    fm = _Obj(EnableFeatureTree=True, EnableFeatureTreeWindow=True)
    skm = _Obj(DisplayWhenAdded=True)
    doc, sw = _Obj(ActiveView=vista, FeatureManager=fm, SketchManager=skm), _Obj(CommandInProgress=False)
    with pytest.raises(ValueError):
        with I.SemRedesenho(sw, doc):
            assert not vista.EnableGraphicsUpdate and not fm.EnableFeatureTree and not fm.EnableFeatureTreeWindow
            assert not skm.DisplayWhenAdded and sw.CommandInProgress
            raise ValueError("erro no meio")
    assert vista.EnableGraphicsUpdate and fm.EnableFeatureTree and fm.EnableFeatureTreeWindow
    assert skm.DisplayWhenAdded and not sw.CommandInProgress


def test_sem_redesenho_versao_sem_as_propriedades():
    doc, sw = _Obj(ActiveView=None, FeatureManager=_Obj(), SketchManager=_Obj()), _Obj()
    with I.SemRedesenho(sw, doc) as s:
        assert s.feitos == []
    assert not hasattr(sw, "CommandInProgress")


def test_call_do_gravar_guarda_o_dispid():
    from nucleo import sw_gravar as G
    fm = _Cru(InsertWeldmentFeature=lambda: 7)
    assert G._call(fm, "InsertWeldmentFeature") == 7 and G._call(fm, "InsertWeldmentFeature") == 7
    assert [x for x in _Cru.log if x[0] == "ids"] == [("ids", "InsertWeldmentFeature")]


def _pt(x, y, z):
    return _Cru(X=x, Y=y, Z=z)


def test_linhas_do_segmento_cru_esboco_lido_uma_vez():
    from nucleo import sw_membro as M
    sk = _Cru(Is3D=True)
    s1 = _Cru(GetType=0, GetSketch=sk, GetStartPoint2=_pt(0.0, 0.0, 0.0), GetEndPoint2=_pt(1.0, 0.0, 0.0))
    s2 = _Cru(GetType=0, GetSketch=sk, GetStartPoint2=_pt(1.0, 0.0, 0.0), GetEndPoint2=_pt(1.0, 2.0, 0.0))
    esbocos = []
    (a1, b1), = M.linhas_do_segmento(s1, esbocos)
    (a2, b2), = M.linhas_do_segmento(s2, esbocos)
    assert np.allclose(b1, [1000, 0, 0]) and np.allclose(b2, [1000, 2000, 0])
    assert sum(x == ("inv", "Is3D") for x in _Cru.log) == 1       # o esboço 3D comum: uma vez
    assert sum(x == ("ids", "GetType") for x in _Cru.log) == 2     # tipo: sem DISPID guardado (linha × arco)
    assert sw_com.linhas_do_segmento is M.linhas_do_segmento and sw_com._membro is M._membro


def test_linhas_do_segmento_arco_cru():
    from nucleo import sw_membro as M
    sk = _Cru(Is3D=True)
    arco = _Cru(GetType=1, GetSketch=sk, GetCenterPoint2=_pt(0.0, 0.0, 0.0), GetStartPoint2=_pt(1.0, 0.0, 0.0),
                GetEndPoint2=_pt(0.0, 1.0, 0.0), Direction=1, GetNormalVector=(0, 0, 1))
    L = M.linhas_do_segmento(arco)
    assert len(L) == 9 and np.allclose(L[0][0], [1000, 0, 0]) and np.allclose(L[-1][1], [0, 1000, 0])


def test_chamar_objeto_falso_sem_invoke():
    class F:
        Name = "x"

        def GetType(self):
            return 3
    assert I.chamar(F(), "recurso", "Name") == "x" and I.chamar_sem_cache(F(), "GetType") == 3


def test_perfil_igual_nao_e_regravado(tmp_path):
    """Perfil com o mesmo contorno já gravado na pasta: gravar_perfil nem abre peça; contorno diferente: refaz."""
    from nucleo import sw_gravar as G
    from nucleo import sw_perfil_gravar as SP
    anel = [np.array([[0.0, 0.0], [100.0, 0.0], [100.0, 50.0], [0.0, 50.0]])]
    arq = tmp_path / "perfis" / "R100x50.sldlfp"
    assert not G.perfil_igual(arq, anel)
    arq.parent.mkdir()
    arq.write_bytes(b"x")
    SP._registrar_perfil(arq, anel)
    assert G.perfil_igual(arq, anel) and G.perfil_igual(arq, [a + 1e-6 for a in anel])
    assert not G.perfil_igual(arq, [anel[0] * 1.01])

    class SWNaoUsar:
        def __getattr__(self, n):
            raise AssertionError(f"o SOLIDWORKS não devia ser chamado ({n})")
    assert G.gravar_perfil(SWNaoUsar(), anel, arq) == ""
    arq.unlink()
    assert not G.perfil_igual(arq, anel)                     # o arquivo sumiu: refaz
    assert G.gravar_perfil is SP.gravar_perfil and G.segmentos_perfil is SP.segmentos_perfil
