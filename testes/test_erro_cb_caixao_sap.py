"""Erros-22: Cb do tubo retangular / caixão na AISC 360 exibido como o SAP2000 26.

O detalhe da verificação do Box/Tube (nucleo.normas.aisc_tubo_ret.verificar) gravava Cb = 1; o SAP2000 mostra o Cb
da F1-1 (1,667 no balanço; 3,0 e 2,2006 nas barras do caixao() que se cruzam). O Mn da F7 não depende do Cb (razões
já iguais — test_erro_caixao_inclinada_sap); agora o Cb é o mesmo cb() das outras formas, com os M3 da combinação
que governa. Valores do SAP2000 em erros21_sap.json (projeto/caixao)."""
import json
import tempfile
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erros21_sap.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("metodo", ["ASD", "LRFD"])
def test_cb_do_caixao_igual_ao_sap(metodo):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros21 import caixao
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(caixao(), Path(t) / "m.$2k", limpo=True), Path(t) / "p")
        res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo=metodo, combos=["C1"])
        of = {pj.sap.nome_barra(f): r for f, r in res.items()}
    for fr, s in SAP["projeto"][f"caixao|{metodo}"].items():
        assert of[fr]["detalhes"]["Cb"] == pytest.approx(s["Cb"], rel=1e-5), fr     # antes: 1,0 em todas


def test_sem_cb_continua_1():
    """Chamada direta sem a função de Cb (outros usos de aisc_tubo_ret.verificar): Cb = 1 como antes."""
    import inspect
    from nucleo.normas import aisc_tubo_ret
    assert inspect.signature(aisc_tubo_ret.verificar).parameters["cb"].default is None
