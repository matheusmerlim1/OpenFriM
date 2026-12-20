"""Merge paridade-area + composto-fechado (20/dez): KL global, sobrecarga alternada e comprimentos destravados
convivem — as combinações "<combo>" + MARCA herdam o λ da combinação de origem."""
from types import SimpleNamespace

from nucleo.normas import kl_global as KG
from nucleo.normas.sobrecarga_alternada import MARCA


def test_sem_kl_global_opcoes_inalteradas():
    opc = {"lz": 500}
    assert KG.preparar_opcoes(None, [], [], opc) is opc


def test_combos_alternados_herdam_lambda(monkeypatch):
    monkeypatch.setattr(KG, "lambdas", lambda proj, nomes: ({n: 3.5 for n in nomes}, ["aviso"]))
    dados = [SimpleNamespace(nome="C1"), SimpleNamespace(nome="C2")]
    extra = [SimpleNamespace(nome="C1" + MARCA)]
    opc = KG.preparar_opcoes(None, dados, extra, {"kl_global": True, "lz": 500})
    assert opc["kl_global"] == {"C1": 3.5, "C2": 3.5, "C1" + MARCA: 3.5}
    assert opc["kl_avisos"] == ["aviso"] and opc["lz"] == 500


def test_lote_aceita_destravado_e_composto():
    import inspect
    from nucleo.normas import lote
    src = inspect.getsource(lote.verificar_modelo)
    for trecho in ("fatores(sap", "verificavel(s)", "verificar_kl", "_cortante(out"):
        assert trecho in src
