"""Área de chapa removida não volta ao reabrir o .$2k (22/dez: depois de remover_area, a tabela OPENSEES
INTERFACE - CHAPAS recriava as áreas ao reler o arquivo): a região sai da seleção da chapa."""
import numpy as np

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo.conversor_sap import ler_sap
from nucleo.edicao.areas import remover_area
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.esboco_modelo import esbocos as ES

XY = "Plano XY (Z = 0)"


def _modelo_duas_regioes():
    """Esboço com dois retângulos separados → uma chapa com duas áreas."""
    m = MD.novo_modelo()
    e = S.esboco_do_modelo(m)
    nome = ES.novo(e, XY)
    for x0 in (0.0, 3000.0):
        P = [(x0, 0), (x0 + 1000, 0), (x0 + 1000, 600), (x0, 600)]
        for k in range(4):
            S.adicionar_linha(m, np.array([*P[k], 0.0]), np.array([*P[(k + 1) % 4], 0.0]), XY)
    ES.marcar(e, nome, XY)
    c = CH.nova(m.esboco, nome, 10.0, "A36", "cego")
    novas = CH.reconstruir(m)[c["nome"]]
    assert len(novas) == 2
    return m, c, novas


def _x_medio(m, k):
    return float(np.mean([m.juntas[j][0] for j in m.areas[k]["nos"]]))


def test_remover_uma_area_da_chapa_gravar_e_abrir(tmp_path):
    m, c, novas = _modelo_duas_regioes()
    fica = _x_medio(m, max(novas, key=lambda k: _x_medio(m, k)))
    remover_area(m, min(novas, key=lambda k: _x_medio(m, k)))
    assert len(m.areas) == 1 and len(c["regioes"]) == 1
    assert len(CH.reconstruir(m)[c["nome"]]) == 1                        # reconstruir não recria
    x = _x_medio(m, next(iter(m.areas)))
    assert abs(x - 3500.0) < 1.0 and abs(fica - 3500.0) < 1.0
    arq = tmp_path / "c.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    assert len(m2.areas) == 1 and abs(_x_medio(m2, next(iter(m2.areas))) - 3500.0) < 1.0


def test_remover_todas_as_areas_deixa_a_chapa_sem_regiao(tmp_path):
    m, c, novas = _modelo_duas_regioes()
    for k in novas:
        remover_area(m, k)
    assert m.areas == {} and c["regioes"] == [] and CH.lista(m.esboco)
    arq = tmp_path / "c.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    assert m2.areas == {} and CH.lista(m2.esboco)[0]["regioes"] == []


def test_reconstruir_e_remover_chapa_nao_mexem_na_selecao():
    m, c, novas = _modelo_duas_regioes()
    assert c.get("regioes") is None
    CH.reconstruir(m)                                   # o próprio reconstruir troca as áreas (chapa=False)
    assert c.get("regioes") is None and len(m.areas) == 2
    CH.remover(m, c["nome"])
    assert m.areas == {} and CH.lista(m.esboco) == []
