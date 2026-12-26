"""Tempo r36: Verificar norma depois de uma análise de 2ª ordem (usuário simulado andaime: F5 em 2ª ordem, depois F6
em 1ª) — Projeto.malha trocava a malha leve guardada pelo Modelo completo e a 1ª ordem do F6 não ia mais em lote
(superposição / OpenSees em lote): 40 processos do OpenSees, ~1,2 s → 0,35 s. Agora o completo fica ao lado e a
verificação depois da 2ª ordem é a MESMA, bit a bit, da verificação sem 2ª ordem antes."""
import copy

from nucleo import superposicao as SP
from nucleo.projeto import Projeto
from nucleo.sap.malha_leve import MalhaLeve
from testes.modelos_grandes import andaime_grande


def _verificar(p):
    r = p.verificar_aisc("1a", True, "opensees")
    return {f: {k: v for k, v in x.items() if isinstance(v, (int, float, str))} for f, x in r.items()}


def test_verificacao_depois_da_2a_igual_e_em_lote(tmp_path, monkeypatch):
    m = andaime_grande(2, 1, 2, n_combos=6)
    sem = _verificar(Projeto(tmp_path / "a.$2k", tmp_path / "a", copy.deepcopy(m)))
    p = Projeto(tmp_path / "b.$2k", tmp_path / "b", m)
    assert not any(isinstance(r, Exception) for r in p.rodar_varias(p.combos_aco(), "2a", "opensees"))
    c = p.combos_aco()[0]
    completo, mapa = p.malha(c)
    assert not isinstance(completo, MalhaLeve) and p.malha(c)[0] is completo      # o completo é guardado
    assert isinstance(p._entrada(c)[0], MalhaLeve) and p.mapa(c) is mapa          # a leve continua
    vezes = []
    orig = SP.rodar
    monkeypatch.setattr(SP, "rodar", lambda *a, **k: vezes.append(1) or orig(*a, **k))
    depois = _verificar(p)
    assert vezes                                                                  # 1ª ordem em lote
    assert depois == sem


def test_atualizar_solta_o_completo(tmp_path):
    p = Projeto(tmp_path / "a.$2k", tmp_path / "a", andaime_grande(1, 1, 1, n_combos=2))
    c = p.combos_aco()[0]
    a = p.malha(c)[0]
    p.atualizar()
    assert "_completos" not in p.__dict__ and p.malha(c)[0] is not a
