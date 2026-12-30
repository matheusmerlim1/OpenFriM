"""Casca-4 (2): a K das cascas guardada (solver_casca_cache.cascas_esparsa) tinha chave sem dkq (Shell-Thin/
Plate-Thin) nem modificadores (mod, modf): na mesma sessão, trocar a seção da laje de Shell-Thick para Shell-Thin
(ou mudar só os modificadores) e rodar de novo dava o resultado da anterior (achado na bateria_sap_casca4: as
placas thin/thick saíam iguais até o último dígito). Agora a chave tem todos os campos que mudam a k."""
import numpy as np
import pytest

from nucleo import solver_casca_cache as SC


def _placa(tmp, nome, sap_tipo="", mod=None):
    from nucleo import modelador as MD
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos
    m = MD.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    MD.definir_secao_area(m, "CH", "casca", "A36", 10.0)
    if sap_tipo:
        m.secoes_area["CH"]["sap_tipo"] = sap_tipo
    n, a = 12, 1000.0                                   # > GDL_ESPARSO: montagem esparsa (a K guardada)
    ids = {(i, j): MD.adicionar_no(m, a * i / n, a * j / n, 0.0) for i in range(n + 1) for j in range(n + 1)}
    for i in range(n):
        for j in range(n):
            k = MD.adicionar_area(m, [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "CH")
            MD.carga_area(m, "DEAD", k, "+X", 0.01)
            MD.carga_area(m, "DEAD", k, "Gravidade (−Z)", 0.01)
            if mod:
                m.areas[k]["mod"] = list(mod)
    for (i, j), k in ids.items():
        if i == 0:
            MD.definir_apoio(m, k, (True,) * 6)
    pj = Projeto.abrir(escrever_s2k(m, tmp / f"{nome}.$2k"), tmp / f"t_{nome}")
    r = pj.rodar("DEAD", "1a", "interno")
    return np.array([[float(x[c]) for c in ("U1", "U2", "U3")]
                     for x in tabela_deslocamentos(pj.sap, pj.mapa("DEAD"), r.final, "DEAD")])


UM = (1.0,) * 10


@pytest.mark.parametrize("a, b", [(("", None), ("Shell-Thin", None)),
                                  (("", None), ("", (0.5, 1, 1) + UM[3:])),
                                  (("Shell-Thin", None), ("Shell-Thin", UM[:3] + (0.4, 1, 1) + UM[6:]))])
def test_k_guardada_muda_com_tipo_e_modificadores(tmp_path, a, b):
    SC.limpar()
    sozinho = _placa(tmp_path, "b0", *b)                 # b sem nada guardado antes
    SC.limpar()
    antes = _placa(tmp_path, "a", *a)
    depois = _placa(tmp_path, "b", *b)                   # mesma malha, outra formulação/modificador
    dif = np.abs(depois - antes).max(axis=0) / np.abs(antes).max(axis=0)     # por direção (U1 é pequeno)
    assert dif.max() > 1e-3
    np.testing.assert_allclose(depois, sozinho, rtol=1e-9, atol=1e-12)
