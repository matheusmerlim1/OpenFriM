"""Furo como o Hole Wizard do SOLIDWORKS (16/dez): Furo → face da chapa → esboço nessa face com o painel Furo (Tipo /
Posições); Posição: cada clique põe um furo; cota do ponto até uma linha posiciona o furo; ✓ cria os furos com o Ø;
o item Furo1 da árvore reabre e muda o Ø; gravar/abrir mantém."""
import numpy as np
import pytest

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo.relacoes.operacoes import adicionar_cota, adicionar_relacao
from testes.test_chapas import _esboco_ret, app, j  # noqa: F401


def _chapa_com_furo(j, monkeypatch):
    m = j.proj.sap
    CH.nova(m.esboco, _esboco_ret(m, 1000, 600), 10.0, "A36")
    CH.reconstruir(m)
    monkeypatch.setattr(j.esb, "_raio", lambda x, y: [np.array([x, y, 900.0]), np.array([x, y, -900.0])])
    j.ac_furo.trigger()
    assert j.esb.ferr_solda == "furo"
    assert j.esb.clique_solda(500.0, 300.0)                                   # clique na face de cima da chapa
    return m


def test_furo_abre_esboco_na_face_posicao_cota_e_ok(j, monkeypatch):
    m = _chapa_com_furo(j, monkeypatch)
    esb = j.esb
    assert esb.ativo and esb.furo_ativo and not esb.pfu.isHidden() and esb.ferramenta == "ponto"
    assert esb.pfu.bt_posicao.isChecked() and esb.pfu.abas.tabText(0) == "Tipo"
    assert esb.plano.distancia(np.array([0.0, 0.0, 10.0])) == pytest.approx(0.0)   # plano na face (z = 10)
    monkeypatch.setattr(esb, "_tela", lambda P: np.array([np.asarray(q, float)[:2] for q in P]))
    esb.pe.ck_grade.setChecked(False)
    esb.clique(200.0, 150.0)                                                  # modo Posição: um furo
    e = S.esboco_do_modelo(m)
    pts = [o for o in e["pontos"] if o.get("esboco") == esb.esboco_nome]
    assert len(pts) == 1 and np.allclose(pts[0]["p"], [200, 150, 10], atol=1e-6)
    esb.pfu.bt_posicao.setChecked(False)                                      # Esc/botão: ferramentas do esboço
    assert esb.ferramenta == "selecionar"
    k = S.adicionar_linha(m, np.array([0.0, 0.0, 10.0]), np.array([0.0, 600.0, 10.0]), esb.plano.nome,
                          construcao=True)
    e["linhas"][k]["esboco"] = esb.esboco_nome
    adicionar_relacao(m, "fixa", [f"L{e['linhas'][k]['id']}"])             # a borda da chapa (referência fixa)
    adicionar_cota(m, "distancia_ponto_linha", [f"P{pts[0]['id']}", f"L{e['linhas'][k]['id']}"], 50.0)
    assert pts[0]["p"][0] == pytest.approx(50.0, abs=1e-4)                   # 50 mm da borda
    esb.pfu.cb_parafuso.setCurrentIndex(esb.pfu.cb_parafuso.findData("M20"))
    j.desenhar()
    assert "furo_previa" in j.vista.renderer.actors                           # prévia ao vivo
    d = esb.pfu.valores()["d"]
    j.canto._ok()                                                             # ✓ do esboço
    c = CH.lista(m.esboco)[0]
    (fe,) = c["furos_esboco"]
    assert fe["nome"] == "Furo1" and fe["d"] == d and not esb.ativo and esb.pfu.isHidden()
    a = next(a for a in m.areas.values() if a.get("chapa"))
    assert len(a["furos"]) == 1
    furo = np.asarray(a["furos"][0], float)
    assert np.ptp(furo[:, 0]) == pytest.approx(d, rel=0.02) and furo[:, 0].mean() == pytest.approx(50.0, abs=1.0)


def test_furo_na_arvore_reabre_muda_o_diametro_e_grava(j, monkeypatch, tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = _chapa_com_furo(j, monkeypatch)
    monkeypatch.setattr(j.esb, "_tela", lambda P: np.array([np.asarray(q, float)[:2] for q in P]))
    j.esb.pe.ck_grade.setChecked(False)
    j.esb.clique(300.0, 300.0)
    j.canto._ok()
    j.arvore.carregar(m)
    it = j.arvore.item_de(("recurso_chapa", "Chapa1", "furos_esboco", 0))
    assert it is not None and it.text(0).startswith("Furo1")
    j.arvore.itemDoubleClicked.emit(it, 0)
    assert j.esb.ativo and j.esb.furo_ativo == {"chapa": "Chapa1", "nome": "Furo1"}
    j.esb.pfu.cb_parafuso.setCurrentIndex(j.esb.pfu.cb_parafuso.findData("outro"))
    j.esb.pfu.sp_d.setValue(30.0)
    j.canto._ok()
    (fe,) = CH.lista(m.esboco)[0]["furos_esboco"]
    assert fe["d"] == 30.0
    arq = tmp_path / "f.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    assert CH.lista(m2.esboco)[0]["furos_esboco"] == [fe]
    a = next(a for a in m2.areas.values() if a.get("chapa"))
    assert len(a["furos"]) == 1
