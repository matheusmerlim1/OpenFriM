"""Aparar/Estender de perfil (Trim/Extend dos Weldments do SOLIDWORKS, 18/dez) no núcleo: até plano, até a face de
outro perfil, estender com e sem "Permitir extensão", os 4 tipos de canto, folga, editar/excluir (volta ao
comprimento), ida e volta pelo .$2k e regeneração da treliça."""
import numpy as np
import pytest

from nucleo import aparar_perfil as AP
from nucleo import cantos as K
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo import perfil_3d as P3

SEC = "W200X26.6"


def _sec(m):
    from nucleo.edicao.secoes import secao_para
    return secao_para(m, SEC, "A36")


def _barra(m, a, b):
    return MD.adicionar_barra(m, MD.adicionar_no(m, *a), MD.adicionar_no(m, *b), _sec(m))


def _solido(m, f):
    """Pontos do sólido cortado da barra (anéis das duas pontas)."""
    cortes = K.planos_de_corte(m, S.esboco_do_modelo(m))
    rs, vet = P3.solido(m, f)
    ai, aj = K.cortar(rs, vet, cortes.get((f, "i")), cortes.get((f, "j")))
    return np.vstack(ai), np.vstack(aj)


def _ponta(m, f, k):
    return np.asarray(m.juntas[m.barras[f][k]], float)


def _alcance(m, g, P, d):
    rs, _ = P3.solido(m, g)
    return max(float(((np.asarray(r, float) - P) @ d).max()) for r in rs)


def _gravar(m, *a, **k):
    e = S.esboco_do_modelo(m)
    feat, avisos = AP.gravar(m, e, AP.montar(m, *a, **k))
    return e, feat, avisos


def test_aparar_ate_plano_com_folga_e_excluir_volta():
    m = MD.novo_modelo()
    f = _barra(m, (0, 0, 0), (2000, 0, 0))
    e, a, av = _gravar(m, "fim", [f], "plano", plano={"o": (1500, 0, 0), "n": (1, 0, 0), "ref": "Plano X"})
    assert not av and np.allclose(_ponta(m, f, "j"), [1500, 0, 0])            # eixo analítico até o plano
    assert np.allclose(_solido(m, f)[1][:, 0], 1500)                           # sólido cortado no plano
    a2 = AP.montar(m, "fim", [f], "plano", plano={"o": (1500, 0, 0), "n": (1, 0, 0)}, folga=5.0, nome=a["nome"])
    a2["corpos"] = a["corpos"]                                                 # editar: mesmo corpo (eixo original)
    AP.gravar(m, e, a2)
    assert np.allclose(_solido(m, f)[1][:, 0], 1495) and len(AP.lista(e)) == 1
    AP.remover(m, e, a["nome"])
    assert np.allclose(_ponta(m, f, "j"), [2000, 0, 0]) and not AP.lista(e)    # excluir: volta ao comprimento
    assert len(m.juntas) == 2                                                  # sem nó solto


def test_estender_ate_plano_so_com_permitir_extensao():
    m = MD.novo_modelo()
    f = _barra(m, (0, 0, 0), (2000, 0, 0))
    pl = {"o": (2500, 0, 0), "n": (-1, 0, 0)}
    e, a, av = _gravar(m, "fim", [f], "plano", plano=pl, estender=False)
    assert av and np.allclose(_ponta(m, f, "j"), [2000, 0, 0])                # não chega e não pode estender
    assert np.allclose(_solido(m, f)[1][:, 0], 2000)
    AP.remover(m, e, a["nome"])
    _gravar(m, "fim", [f], "plano", plano=pl, estender=True)
    assert np.allclose(_ponta(m, f, "j"), [2500, 0, 0])
    assert np.allclose(_solido(m, f)[1][:, 0], 2500)


def test_aparar_na_face_de_outro_perfil_liga_no_eixo():
    m = MD.novo_modelo()
    pil = _barra(m, (1000, 0, 0), (1000, 0, 2000))
    viga = _barra(m, (0, 0, 1000), (1500, 0, 1000))                           # atravessa o pilar
    e, a, av = _gravar(m, "fim", [viga], "corpos", limites=[pil])
    assert not av and np.allclose(_ponta(m, viga, "j"), [1000, 0, 1000])
    no = m.barras[viga]["j"]
    assert sum(no in (b["i"], b["j"]) for b in m.barras.values()) == 3        # pilar partido: nó comum
    face = 1000 - _alcance(m, pil, np.array([1000.0, 0, 1000]), np.array([-1.0, 0, 0]))
    assert np.allclose(_solido(m, viga)[1][:, 0], face, atol=1e-6) and face < 1000 - 50
    AP.aplicar(m, a)                                                          # aplicar de novo não muda nada
    assert np.allclose(_ponta(m, viga, "j"), [1000, 0, 1000]) and len(m.barras) == 3


def test_face_de_perfil_como_plano_e_estender_ate_corpo():
    m = MD.novo_modelo()
    pil = _barra(m, (1000, 0, 0), (1000, 0, 2000))
    viga = _barra(m, (0, 0, 1000), (600, 0, 1000))                            # não chega no pilar
    face = 1000 - _alcance(m, pil, np.array([1000.0, 0, 1000]), np.array([-1.0, 0, 0]))
    e, a, av = _gravar(m, "fim", [viga], "corpos", limites=[pil], estender=False)
    assert av and np.allclose(_ponta(m, viga, "j"), [600, 0, 1000])
    assert np.allclose(_solido(m, viga)[1][:, 0], 600)
    AP.remover(m, e, a["nome"])
    _gravar(m, "fim", [viga], "plano", plano={"o": (face, 0, 1000), "n": (-1, 0, 0), "ref": "Face", "barra": pil})
    assert np.allclose(_ponta(m, viga, "j"), [1000, 0, 1000])                 # face de perfil: liga no eixo dele
    assert np.allclose(_solido(m, viga)[1][:, 0], face)


@pytest.mark.parametrize("tipo", ["esquadria", "topo1", "topo2"])
def test_canto_entre_dois_corpos(tipo):
    m = MD.novo_modelo()
    viga = _barra(m, (0, 0, 0), (900, 0, 0))                                  # nenhuma chega ao canto (1000, 0, 0)
    pil = _barra(m, (1000, 0, 100), (1000, 0, 1000))
    _gravar(m, tipo, [viga], "corpos", limites=[pil])
    assert np.allclose(_ponta(m, viga, "j"), [1000, 0, 0]) and np.allclose(_ponta(m, pil, "i"), [1000, 0, 0])
    assert m.barras[viga]["j"] == m.barras[pil]["i"]                          # nó comum no canto
    xv = _solido(m, viga)[1][:, 0]
    zp = _solido(m, pil)[0][:, 2]
    if tipo == "esquadria":
        pv_, pp = _solido(m, viga)[1], _solido(m, pil)[0]
        assert np.allclose(pv_[:, 0] - 1000, -pv_[:, 2], atol=1e-6) and np.allclose(pp[:, 0] - 1000, -pp[:, 2])
    elif tipo == "topo1":                                                     # o limite (pilar) passa
        assert xv.max() < 1000 - 50 and zp.min() < -50
    else:                                                                     # o corpo (viga) passa
        assert xv.max() > 1000 + 50 and zp.min() > 50


def test_validacao():
    m = MD.novo_modelo()
    f, g, h = _barra(m, (0, 0, 0), (900, 0, 0)), _barra(m, (1000, 0, 0), (1000, 0, 900)), _barra(m, (0, 0, 500), (900, 0, 500))
    with pytest.raises(ValueError):
        AP.montar(m, "esquadria", [f, h], "corpos", limites=[g])              # meia-esquadria: um corpo só
    with pytest.raises(ValueError):
        AP.montar(m, "fim", [f], "corpos", limites=[f])
    with pytest.raises(ValueError):
        AP.montar(m, "fim", [], "plano", plano={"o": (0, 0, 0), "n": (1, 0, 0)})


def test_ida_e_volta_pelo_s2k(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = MD.novo_modelo()
    pil = _barra(m, (1000, 0, 0), (1000, 0, 2000))
    viga = _barra(m, (0, 0, 1000), (1500, 0, 1000))
    f2 = _barra(m, (0, 0, 1500), (2000, 0, 1500))
    e, a, _ = _gravar(m, "fim", [viga], "corpos", limites=[pil], folga=2.0)
    _gravar(m, "fim", [f2], "plano", plano={"o": (1800, 0, 0), "n": (1, 0, 0), "ref": "Plano1"}, estender=False)
    antes = {k: (np.round(o, 6).tolist(), np.round(n, 6).tolist()) for k, (o, n) in K.planos_de_corte(m, e).items()}
    arq = tmp_path / "aparo.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    e2 = S.esboco_do_modelo(m2)
    assert [(x["nome"], x["tipo"], x["modo"], x["folga"], x["estender"]) for x in AP.lista(e2)] == \
           [(x["nome"], x["tipo"], x["modo"], x["folga"], x["estender"]) for x in AP.lista(e)]
    assert AP.lista(e2)[1]["plano"]["ref"] == "Plano1"
    depois = {k: (np.round(o, 6).tolist(), np.round(n, 6).tolist()) for k, (o, n) in K.planos_de_corte(m2, e2).items()}
    assert depois == antes


def test_previa_nao_vai_para_o_arquivo():
    m = MD.novo_modelo()
    f = _barra(m, (0, 0, 0), (2000, 0, 0))
    e = S.esboco_do_modelo(m)
    a = AP.montar(m, "fim", [f], "plano", plano={"o": (1500, 0, 0), "n": (1, 0, 0)})
    AP.lista(e).append({**a, "nome": "x", "_previa": True})
    assert AP.linhas_s2k(e) == [] and (f, "j") in K.planos_de_corte(m, e)      # prévia corta a vista, não grava


def test_regenerar_a_trelica_reaplica():
    from nucleo import trelica3d as T3
    m = MD.novo_modelo()
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (6000, 0, 0))
    t = T3.nova(m, "linha", [ln["id"]], tubos=2, b0=600.0, h0=600.0, painel=1500.0)
    pl = {"o": (5900, 0, 0), "n": (1, 0, 0), "ref": "Plano"}
    f = next(f for f in t["barras"] if max(_ponta(m, f, k)[0] for k in "ij") > 5950 and
             min(_ponta(m, f, k)[0] for k in "ij") < 5000)                   # banzo que passa pelo plano
    ponta = "j" if _ponta(m, f, "j")[0] > _ponta(m, f, "i")[0] else "i"
    e, a, _ = _gravar(m, "fim", [f], "plano", plano=pl)
    assert _ponta(m, f, ponta)[0] == pytest.approx(5900)
    T3.editar(m, t["nome"], painel=1500.0)                                    # regenera: barras novas
    g = AP.achar(m, a["corpos"][0], AP._perto_de_limites(m, a))
    assert g is not None
    xs = sorted(_ponta(m, g, k)[0] for k in ("i", "j"))
    assert xs[1] == pytest.approx(5900)                                       # a feature reaplicou
    assert any(k[0] == g for k in K.planos_de_corte(m, e))


def test_clique_no_solido_do_perfil():
    from nucleo.perfil_raio import perfil_no_raio
    m = MD.novo_modelo()
    viga = _barra(m, (0, 0, 0), (2000, 0, 0))
    pil = _barra(m, (1000, 0, 500), (1000, 0, 2500))
    topo = _alcance(m, viga, np.zeros(3), np.array([0.0, 0, 1]))
    h = perfil_no_raio(m, (300, 0, 5000), (300, 0, -5000))                   # de cima: mesa de cima da viga
    assert h["barra"] == viga and h["ponto"][2] == pytest.approx(topo) and np.allclose(h["normal"], [0, 0, 1])
    h = perfil_no_raio(m, (1000, -5000, 1500), (1000, 5000, 1500))           # de frente, na altura do pilar
    assert h["barra"] == pil and h["normal"][1] < -0.99
    assert perfil_no_raio(m, (5000, 0, 5000), (5000, 0, -5000)) is None
