"""Arestas dos perfis como referência no esboço (16/dez, como as arestas do modelo no SOLIDWORKS): quadro 4000 × 2000
visto de topo, chapa (retângulo) dentro; a linha de construção sai do canto da chapa e é presa na aresta INTERNA da aba
do perfil da esquerda; a cota 800 passa a medir da face do perfil até a chapa — e continua certa ao trocar o perfil."""
import numpy as np
import pytest

from nucleo import arestas_perfil as AP
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo.geo_esboco.entidades import retangulo_canto
from nucleo.relacoes.operacoes import adicionar_cota, adicionar_relacao

XY = "Plano XY (Z = 0)"


def _quadro(perfil="W200X26.6"):
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    sec = secao_para(m, perfil, "A36")
    P = [(0, 0, 0), (4000, 0, 0), (4000, 2000, 0), (0, 2000, 0)]
    n = [MD.adicionar_no(m, *p) for p in P]
    fs = [MD.adicionar_barra(m, n[k], n[(k + 1) % 4], sec) for k in range(4)]
    return m, fs


def _plano(m):
    return next(p for p in S.planos_do_modelo(m) if p.nome == XY)


def test_arestas_do_perfil_no_plano():
    m, fs = _quadro()
    esq = fs[3]                                                     # (0, 2000) → (0, 0)
    ls = AP.arestas(m, esq, _plano(m))
    xs = sorted({round(float(a[0]), 3) for a, _ in ls})
    assert len(xs) >= 2 and xs[0] == pytest.approx(-xs[-1], abs=1e-6)  # simétricas em volta do eixo (x = 0)
    assert all(np.allclose([a[2], b[2]], 0.0) for a, b in ls)      # no plano do esboço
    assert all(abs(a[1] - b[1]) == pytest.approx(2000) for a, b in ls)


def _caso_do_usuario(m, fs):
    e = S.esboco_do_modelo(m)
    pl = _plano(m)
    retangulo_canto(m, pl, (1000.0, 500.0), (3000.0, 1500.0))      # a chapa
    refs = AP.criar(m, pl, None, [fs[3]])                          # arestas do perfil da esquerda
    xmax = max(float(next(x for x in e["linhas"] if f"L{x['id']}" == r)["a"][0]) for r in refs)
    interna = next(r for r in refs if float(next(x for x in e["linhas"] if f"L{x['id']}" == r)["a"][0]) == xmax)
    k = S.adicionar_linha(m, np.array([1000.0, 1500.0, 0.0]), np.array([300.0, 1500.0, 0.0]), XY, construcao=True)
    ln = f"L{e['linhas'][k]['id']}"
    adicionar_relacao(m, "horizontal", [ln])
    adicionar_relacao(m, "coincidente", [f"{ln}.b", interna])      # ponta presa na face interna do perfil
    adicionar_cota(m, "comprimento", [ln], 800.0)
    return e, interna, k


def test_cota_800_da_face_interna_ate_a_chapa():
    m, fs = _quadro()
    e, interna, k = _caso_do_usuario(m, fs)
    face = float(next(x for x in e["linhas"] if f"L{x['id']}" == interna)["a"][0])
    assert face > 0                                                 # é a face de dentro do quadro
    canto = e["linhas"][k]["a"]
    assert canto[0] - face == pytest.approx(800.0, abs=1e-4)       # distância face → chapa = 800
    assert np.allclose(e["linhas"][k]["b"][0], face, atol=1e-4)


def test_trocar_o_perfil_mantem_a_cota_e_gravar_abrir(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.edicao.secoes import secao_para
    m, fs = _quadro()
    e, interna, k = _caso_do_usuario(m, fs)
    face0 = float(next(x for x in e["linhas"] if f"L{x['id']}" == interna)["a"][0])
    m.barras[fs[3]]["secao"] = secao_para(m, "W310X38.7", "A36")   # perfil maior
    assert AP.atualizar_e_resolver(m) > 0
    face1 = float(next(x for x in e["linhas"] if f"L{x['id']}" == interna)["a"][0])
    assert face1 > face0
    assert e["linhas"][k]["a"][0] - face1 == pytest.approx(800.0, abs=1e-4)   # a chapa acompanhou a face
    arq = tmp_path / "q.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    ln2 = next(x for x in S.esboco_do_modelo(m2)["linhas"] if f"L{x['id']}" == interna)
    assert ln2["ref_perfil"]["barra"] == fs[3] and ln2["construcao"]


from testes.test_chapas import app, j  # noqa: F401,E402


def test_botao_arestas_snap_na_face_e_cota_na_interface(j, monkeypatch):
    from nucleo.arvore_modelo import chave_membro
    from nucleo.edicao.secoes import secao_para
    m = j.proj.sap
    sec = secao_para(m, "W200X26.6", "A36")
    n = [MD.adicionar_no(m, *p) for p in ((0, 0, 0), (4000, 0, 0), (4000, 2000, 0), (0, 2000, 0))]
    fs = [MD.adicionar_barra(m, n[k], n[(k + 1) % 4], sec) for k in range(4)]
    j.editor.recarregar()
    j._modelo_mudou()
    j._arvore_editar(("plano", XY))                                       # esboço novo no XY
    j.esb.pe.bt_arestas.click()
    e = S.esboco_do_modelo(m)
    refs = [ln for ln in e["linhas"] if ln.get("ref_perfil")]
    assert refs and all(ln["construcao"] and ln["esboco"] == j.esb.esboco_nome for ln in refs)
    assert {ln["ref_perfil"]["barra"] for ln in refs} == set(fs)
    esq = [ln for ln in refs if ln["ref_perfil"]["barra"] == fs[3]]
    interna = max(esq, key=lambda ln: ln["a"][0])
    face = float(interna["a"][0])
    monkeypatch.setattr(j.esb, "_tela", lambda P: np.array([np.asarray(q, float)[:2] for q in P]))
    monkeypatch.setattr(j.esb, "_raio", lambda x, y: [np.array([x, y, 1000.0]), np.array([x, y, -1000.0])])
    uv, _, enc = j.esb.ponto(face + 3.0, 700.0)                          # cursor perto da face: gruda nela
    assert enc == "sobre a linha" and uv[0] == pytest.approx(face) and j.esb._snap_ref == f"L{interna['id']}"
    j.esb.pe.ck_construcao.setChecked(True)
    j.esb.usar("linha")
    j.esb.clique(1000.0, 1500.0)
    j.esb.clique(face + 3.0, 1500.0)                                      # ponta da linha na face do perfil
    nova = e["linhas"][-1]
    assert any(r["tipo"] == "coincidente" and f"L{interna['id']}" in r["refs"] for r in e["relacoes"])
    adicionar_cota(m, "comprimento", [f"L{nova['id']}"], 800.0)
    assert min(nova["a"][0], nova["b"][0]) == pytest.approx(face, abs=1e-4)
    assert abs(nova["a"][0] - nova["b"][0]) == pytest.approx(800.0, abs=1e-4)
    j.esb.fim_cadeia()
    af = j.arvore_flutuante()                                             # perfil clicado na árvore flutuante
    assert not af.isHidden()
    k0 = len(e["linhas"])
    assert j.esb.referencia_da_arvore(("membro",) + chave_membro(m, fs[0])) is None   # já estão no esboço
    assert len(e["linhas"]) == k0
    j.esb.sair(True)
