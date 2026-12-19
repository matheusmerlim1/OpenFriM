"""Girar o perfil barra por barra (nucleo.giro_barra, pedido de 19/dez): barra solta e de Membro estrutural (giro
próprio que sobrevive a editar o membro), barra de Treliça (exceção guardada na feature por tubo, que sobrevive a
refazer a feature), .$2k gravado e reaberto, barra partida e a análise usando o eixo local girado (I33 ↔ I22)."""
import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import giro_barra as GB
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.arvore_modelo import chave_membro, grupos_membros
from nucleo.projeto import Projeto

L1 = 'L 1.1/2"x1/8"'


def _viga(ang=0.0, L=4000.0):
    """Balanço W ao longo de X, engastado em x = 0, carga −Z na ponta."""
    m = M.novo_modelo()
    from nucleo.edicao.secoes import secao_para
    sec = secao_para(m, "W200X26.6", "A36")
    a, b = M.adicionar_no(m, 0.0, 0.0, 0.0), M.adicionar_no(m, L, 0.0, 0.0)
    f = M.adicionar_barra(m, a, b, sec)
    M.definir_apoio(m, a, (True,) * 6)
    M.carga_nodal(m, "DEAD", b, [0, 0, -1000.0, 0, 0, 0])
    if ang:
        GB.girar(m, [f], ang=ang)
    return m, f, b, sec


def _flecha(m, j):
    from nucleo.conversor_sap import montar_mastan
    from nucleo.solver import resolver_1a_ordem
    mod, mapa = montar_mastan(m, "DEAD")
    r = resolver_1a_ordem(mod)
    d = np.array(r.desloc)
    return float(np.linalg.norm(d[:, :3], axis=1).max())          # o solver tem eixos próprios (Y para cima)


def test_analise_troca_I33_por_I22_com_o_perfil_girado_90():
    m0, _, b0, sec = _viga()
    m9, f9, b9, _ = _viga(90.0)
    assert m9.barras[f9]["ang"] == 90.0 and m9.barras[f9]["giro"] == 90.0
    w0, w9 = _flecha(m0, b0), _flecha(m9, b9)
    s = m0.secoes[sec]
    assert w9 / w0 == pytest.approx(float(s["I33"]) / float(s["I22"]), rel=0.03)   # PL³/3EI, eixo fraco


def test_girar_soma_delta_e_angulo_absoluto_e_cardinal():
    m, f, _, _ = _viga()
    GB.girar(m, [f], delta=90.0)
    GB.girar(m, [f], delta=-180.0)
    assert m.barras[f]["ang"] == 270.0 and m.barras[f]["giro"] == 270.0
    GB.girar(m, [f], ang=0.0, cardinal=8)
    assert m.barras[f]["ang"] == 0.0 and "giro" not in m.barras[f] and m.barras[f]["cardinal"] == 8
    with pytest.raises(ValueError):
        GB.girar(m, [f], ang=0.0, cardinal=99)


def test_membro_estrutural_editado_mantem_o_giro_da_barra():
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (2000, 0, 0))
    S.nova_linha(e, (2000, 0, 0), (2000, 0, 2000))
    S.membro_estrutural(m, [0, 1], "W150X29.8", ang=0.0)
    f0, f1 = sorted(m.barras)
    GB.girar(m, [f1], delta=90.0)
    assert chave_membro(m, f0) == chave_membro(m, f1)               # o membro continua um só na árvore
    assert len(grupos_membros(m)) == 1
    S.membro_estrutural(m, [0, 1], "W150X29.8", ang=30.0)            # editar o membro: 30° + o giro da barra
    assert m.barras[f0]["ang"] == pytest.approx(30.0) and m.barras[f1]["ang"] == pytest.approx(120.0)
    assert GB.base(m, f1) == pytest.approx(30.0)


def test_barra_partida_leva_o_giro():
    from nucleo.edicao.nos_barras import partir_barra
    m, f, _, _ = _viga(45.0)
    b = m.barras[f]
    nova = partir_barra(m, f, M.adicionar_no(m, *(m.juntas[b["i"]] + m.juntas[b["j"]]) / 2))
    assert m.barras[nova]["ang"] == 45.0 and m.barras[nova]["giro"] == 45.0


def test_gravar_reabrir_s2k_barra_solta(tmp_path):
    m, f, _, _ = _viga(90.0)
    arq = tmp_path / "g.$2k"
    M.escrever_s2k(m, arq)
    assert GB.TABELA in arq.read_text(encoding="utf-8")
    m2 = Projeto.abrir(arq).sap
    (f2,) = m2.barras
    assert m2.barras[f2]["ang"] == pytest.approx(90.0) and m2.barras[f2]["giro"] == pytest.approx(90.0)


def _trelica(**par):
    m = M.novo_modelo()
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (3000, 0, 0))
    t = T3.nova(m, "linha", [ln["id"]], tubos=2, h0=400.0, painel=500.0, padrao="warren_m", pontas="nenhuma",
                p_banzo=L1, p_montante=L1, p_diagonal=L1, **par)
    return m, t


def _montante(m, t, x=1000.0):
    """Barra vertical (montante) da treliça em x."""
    return next(f for f in t["barras"] if abs(m.juntas[m.barras[f]["i"]][0] - x) < 1 and
                abs(m.juntas[m.barras[f]["j"]][0] - x) < 1)


def _angs(m, t):
    return {tuple(np.round(np.r_[m.juntas[m.barras[f]["i"]], m.juntas[m.barras[f]["j"]]])): m.barras[f].get("ang", 0)
            for f in t["barras"]}


def test_trelica_giro_fica_na_feature_e_sobrevive_a_refazer(tmp_path):
    m, t = _trelica()
    f = _montante(m, t)
    a0 = m.barras[f]["ang"]
    r = GB.girar(m, [f], delta=90.0, cardinal=10)
    assert r["features"] == [t["nome"]] and f in r["barras"]
    assert m.barras[f]["ang"] == pytest.approx((a0 + 90.0) % 360) and "giro" not in m.barras[f]
    assert len(t["giros"]) == 1
    antes = _angs(m, t)
    T3.editar(m, t["nome"], rotuladas=not t["rotuladas"])            # refaz todas as barras
    assert _angs(m, t) == pytest.approx(antes)
    g = _montante(m, t)
    assert m.barras[g]["ang"] == pytest.approx((a0 + 90.0) % 360)
    arq = tmp_path / "t.$2k"                                          # gravar e reabrir: a exceção vem junto
    M.escrever_s2k(m, arq)
    m2 = Projeto.abrir(arq).sap
    t2 = S.esboco_do_modelo(m2)["trelicas"][0]
    assert t2["giros"] == t["giros"]
    T3.editar(m2, t2["nome"], rotuladas=t2["rotuladas"])
    assert m2.barras[_montante(m2, t2)]["ang"] == pytest.approx((a0 + 90.0) % 360)


def test_trelica_tubo_que_some_vira_orfao_e_volta():
    m, t = _trelica()
    GB.girar(m, [_montante(m, t)], delta=180.0)
    T3.editar(m, t["nome"], painel=600.0)                             # outro passo: o montante de x = 1000 sumiu
    assert len(GB.orfaos(m, t)) == 1 and len(t["giros"]) == 1        # guardado, sem aplicar
    T3.editar(m, t["nome"], painel=500.0)
    assert not GB.orfaos(m, t)
    m0, t0 = _trelica()
    assert m.barras[_montante(m, t)]["ang"] == pytest.approx((m0.barras[_montante(m0, t0)]["ang"] + 180) % 360)


def test_remover_tubo_tira_a_excecao():
    m, t = _trelica()
    f = _montante(m, t)
    GB.girar(m, [f], delta=90.0)
    T3.remover_tubos(m, [f])
    assert not t["giros"]


def test_texto_e_leitura_da_coluna_da_feature():
    t = {"giros": {"0_0_0/0_0_400": [90.0, 0], "-5_0_0/5_0_-400": [270.5, 8]}}
    assert GB.ler_feature(GB.texto_feature(t)) == t["giros"]
    assert GB.texto_feature({}) == "-" and GB.ler_feature("-") == {}
    m, t = _trelica()
    assert "2 barra(s)" in GB.resumo(m, t["barras"][:2]) and "feature" in GB.resumo(m, t["barras"][:2])


def test_opensees_recebe_o_eixo_local_girado():
    """O vetor do geomTransf do OpenSees (z' do elemento) gira junto com o perfil: 90° troca y' por z'."""
    from nucleo.conversor_sap import montar_mastan
    from nucleo.opensees import eixos_z
    from nucleo.solver import eixos_locais
    zs = []
    for ang in (0.0, 90.0):
        m, *_ = _viga(ang)
        mod, _ = montar_mastan(m, "DEAD")
        xyz = {n.id: (n.x, n.y, n.z) for n in mod.nos}
        b = mod.barras[0]
        xi, xj = np.array([xyz[b.ni]], float), np.array([xyz[b.nj]], float)
        z = eixos_z(xi, xj, np.array([b.beta]))[0]
        assert np.allclose(z, eixos_locais(xi[0], xj[0], b.beta)[2])
        zs.append(z)
    assert abs(float(zs[0] @ zs[1])) < 1e-9                           # perpendiculares: o perfil girou 90°
