"""Rodada 33 de tempo — flambagem do KL global em segundo plano depois do Analisar (nucleo.flambagem_fundo e
interface/janela/flambagem_fundo): o F6 encontra as rodadas "flamb" prontas. Galpão de 278 barras (7 combinações de
verificação): verificar_aisc 1,03 → 0,07 s com a flambagem já feita. Resultado igual ao da verificação síncrona;
editar o modelo durante a conta descarta o λ; outro trabalho (F6) espera a conta em curso sem recomeçar; fechar a
janela durante a conta não cai; os sólidos da vista de resultados são montados com a tela parada."""
import os

import pytest

from nucleo import flambagem_fundo as NF
from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _proj(tmp_path, nome="g", kl=True):
    d = tmp_path / nome
    d.mkdir()
    m = galpao(3, 6, n_combos=6, n_strength=4, kl_global=kl)
    p = Projeto.abrir(str(M.escrever_s2k(m, d / "g.$2k")), d / "trab")
    p.rodar_varias(p.combos, "1a", "interno")
    return p


def _assinatura(res):
    return {f: repr(r) for f, r in res.items()}


def test_resultado_igual_ao_sincrono(tmp_path):
    sinc = _proj(tmp_path, "a")
    esperado = _assinatura(sinc.verificar_aisc("1a", motor="interno"))
    p = _proj(tmp_path, "b")
    combos = NF.faltam(p)
    assert combos == p.combos_aco() and len(combos) == 4
    tarefa = NF.preparar(p, combos)
    rods = NF.calcular(tarefa)
    assert not any(k[1] == "flamb" for k in p.rodadas)          # a conta não mexe no Projeto da janela
    assert NF.aplicar(p, tarefa, rods) == 4 and NF.faltam(p) == []
    feitas = {c: p.rodadas[(c, "flamb")] for c in combos}
    res = p.verificar_aisc("1a", motor="interno")
    assert all(p.rodadas[(c, "flamb")] is r for c, r in feitas.items())   # o F6 usou as de fundo
    assert _assinatura(res) == esperado
    assert any("kl_global" in (r.get("detalhes") or {}) for r in res.values())


def test_edicao_durante_o_calculo_descarta(tmp_path):
    p = _proj(tmp_path)
    tarefa = NF.preparar(p, NF.faltam(p))
    p.sap.juntas[next(iter(p.sap.juntas))][2] += 10.0          # edição na tela durante a conta
    p.atualizar()
    rods = NF.calcular(tarefa)                                  # a cópia é a de antes da edição
    assert rods
    assert NF.aplicar(p, tarefa, rods) == 0 and not p.rodadas
    outro = _proj(tmp_path, "c")
    assert NF.aplicar(outro, tarefa, rods) == 0                 # outro projeto aberto: também descarta


def test_sem_a_opcao_nada_a_calcular(tmp_path):
    assert NF.faltam(_proj(tmp_path, kl=False)) == []
    assert NF.faltam(None) == []


# ---- janela ------------------------------------------------------------------------------------------------------
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def janela(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(_proj(tmp_path))
    yield j
    j.modificado = False
    j.close()


def test_f6_espera_a_conta_em_curso(janela, monkeypatch):
    from interface.janela import flambagem_fundo as FF
    contas = []
    orig = NF.calcular
    monkeypatch.setattr(NF, "calcular", lambda t: (contas.append(1), orig(t))[1])
    assert FF.iniciar(janela)
    FF.esperar(janela)                                          # o que o F6 faz antes de verificar
    assert contas == [1] and NF.faltam(janela.proj) == []
    chamadas = []
    rv = janela.proj.rodar_varias
    monkeypatch.setattr(janela.proj, "rodar_varias", lambda c, a, *k, **kw: (chamadas.append(a), rv(c, a, *k, **kw))[1])
    janela.proj.verificar_aisc("1a", motor="interno")
    assert "flamb" not in chamadas                              # não recomeçou
    assert not FF.iniciar(janela)                               # nada mais a calcular


def test_conta_termina_sozinha_e_aplica(app, janela):
    import time
    from interface.janela import flambagem_fundo as FF
    assert FF.iniciar(janela)
    t0 = time.perf_counter()
    while (FF.rodando(janela) or FF._estado(janela).get("th") is not None) and time.perf_counter() - t0 < 60:
        app.processEvents()
        time.sleep(0.005)
    assert not FF.rodando(janela) and NF.faltam(janela.proj) == []        # sinal na linha da tela aplicou
    assert all(x[0].isRunning() for x in janela._threads)                 # a linha de fundo saiu da lista


def test_edicao_na_janela_durante_a_conta(janela):
    from interface.janela import flambagem_fundo as FF
    assert FF.iniciar(janela)
    janela.proj.atualizar()                                     # _modelo_mudou chama atualizar()
    FF.esperar(janela)
    assert not janela.proj.rodadas


def test_fechar_durante_a_conta_nao_cai(app, tmp_path):
    from interface.app import Janela
    from interface.janela import flambagem_fundo as FF
    j = Janela(fora_da_tela=True)
    j._carregar(_proj(tmp_path))
    assert FF.iniciar(j) and FF.rodando(j)
    j.modificado = False
    j.close()
    assert not FF.rodando(j)
    app.processEvents()


def test_solidos_com_a_tela_parada(janela):
    from interface.janela import flambagem_fundo as FF
    janela.ck_perfis_res.setChecked(True)
    janela.cb_combo.setCurrentText(janela.proj.combos[0])
    assert FF.aquecer_solidos(janela)
    assert getattr(janela, "_solidos_base", None) is not None
    assert not FF.aquecer_solidos(janela)                       # já montados: nada a fazer


def test_f6_com_a_mesma_norma_nao_descarta_as_analises(janela):
    from nucleo.normas import norma_do_modelo
    p = janela.proj
    n = norma_do_modelo(p.sap)
    rod = p.rodadas[(p.combos[0], "1a")]
    janela.verificar(escolher=lambda pai, sap: (n, None))   # a aba Norma é regravada ("Yes" → "Sim", Cm, …)
    janela.esperar_trabalhos()
    assert janela.proj.rodadas[(p.combos[0], "1a")] is rod
    janela.verificar(escolher=lambda pai, sap: (n, "LRFD"))  # método mudou: o modelo mudou, como antes
    janela.esperar_trabalhos()
    assert janela.proj.rodadas.get((p.combos[0], "1a")) is not rod
