"""Ligação da chapa com as vigas (15/dez): soldada (nós comuns, transmite momento) ou rotulada na borda (nó próprio
da chapa preso ao da viga só nas translações — gira livre em torno da borda)."""
import numpy as np
import pytest

from nucleo import chapas as CH
from nucleo import modelador as MD
from nucleo.conversor_sap import montar_mastan
from nucleo.solver import resolver_1a_ordem
from testes.test_chapas import _esboco_ret, app, j  # noqa: F401


def _laje(ligacao):
    m = MD.novo_modelo()
    from nucleo.edicao.secoes import secao_para
    sec = secao_para(m, "W200X26.6", "A36")
    c = [MD.adicionar_no(m, x, y, 0.0) for x, y in ((0, 0), (2000, 0), (2000, 2000), (0, 2000))]
    for a, b in zip(c, c[1:] + c[:1]):
        MD.adicionar_barra(m, a, b, sec)
    for k in c:
        MD.definir_apoio(m, k, (True,) * 6)                      # engastes: a viga segura o giro da borda
    CH.nova(m.esboco, _esboco_ret(m), 8.0, "A36", malha=250, ligacao=ligacao)
    CH.reconstruir(m)
    mod, mapa = montar_mastan(m, "DEAD")
    return m, mod, resolver_1a_ordem(mod)


def test_rotulada_amarra_so_as_translacoes_e_a_chapa_flete_mais():
    _, mod_s, r_s = _laje("soldada")
    _, mod_r, r_r = _laje("rotulada")
    assert not mod_s.vinculos
    assert len(mod_r.vinculos) >= 4 * 8                          # todos os nós da borda (malha 250 mm em 2 m)
    assert all(tuple(g) == (True,) * 3 + (False,) * 3 for _, _, g in mod_r.vinculos)
    d_r = np.array(r_r.desloc)
    a, b, _ = mod_r.vinculos[len(mod_r.vinculos) // 2]
    assert np.allclose(d_r[a - 1, :3], d_r[b - 1, :3], atol=1e-4 * np.abs(d_r[:, :3]).max())  # mesmo lugar
    w_s, w_r = np.abs(np.array(r_s.desloc)[:, :3]).max(), np.abs(d_r[:, :3]).max()
    assert w_r > 1.05 * w_s                                      # sem o engaste das vigas, flete mais
    assert w_r == pytest.approx(4.35, rel=0.03)                  # = placa apoiada de Timoshenko (2 m, 8 mm)


def test_ligacao_grava_e_volta(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, _, _ = _laje("rotulada")
    escrever_s2k(m, tmp_path / "l.$2k")
    assert CH.lista(ler_sap(tmp_path / "l.$2k").esboco)[0]["ligacao"] == "rotulada"
    with pytest.raises(ValueError):
        CH.nova(m.esboco, "Esboço1", 8.0, "A36", ligacao="colada")


def test_painel_tem_a_ligacao(j):
    from nucleo import esboco as S
    m = j.proj.sap
    j._arvore_editar(("plano", "Plano XY (Z = 0)"))
    P = [(0, 0), (1500, 0), (1500, 800), (0, 800)]
    for k in range(4):
        S.adicionar_linha(m, np.array([*P[k], 0.0]), np.array([*P[(k + 1) % 4], 0.0]), "Plano XY (Z = 0)")
    j.ac_chapa.trigger()
    pc = j.esb.pch
    assert pc.cb_ligacao.currentData() == "soldada"
    pc.cb_ligacao.setCurrentIndex(pc.cb_ligacao.findData("rotulada"))
    j.esb.aplicar_chapa()
    assert CH.lista(m.esboco)[0]["ligacao"] == "rotulada"
    j._arvore_editar(("chapa", "Chapa1"))
    assert pc.cb_ligacao.currentData() == "rotulada"
