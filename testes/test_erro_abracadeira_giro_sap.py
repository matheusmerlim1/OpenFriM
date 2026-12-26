"""Erros-10 (25/dez): a abraçadeira que gira (hipótese padrão, nucleo.abracadeira_giro) agora vai para o SAP2000.

Antes o .$2k para o SAP2000 levava a barra da abraçadeira rígida e só avisava (erros-8): no SAP2000 o andaime saía
rígido (usuários simulados: reações até 43 % e torção dos tubos ≠ 0 contra o programa). nucleo.abracadeira_sap
escreve no arquivo limpo o mesmo que abracadeira_giro.aplicar faz na malha: abraçadeira partida no meio, eixo 2 de
cada trecho no seu tubo com M2 liberado na ponta do tubo, torção ~0 (JMod = EPS) e o estabilizador (todos os
modificadores EPS); rótulas de ponta de tubo nos nós dela saem. Andaime × SAP2000 (sap_andaime_giro.json): reações,
deslocamentos e λ iguais (test_usuario_sap::test_andaime_padrao_igual_ao_sap, antes xfail)."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import abracadeira_giro as AG
from nucleo import abracadeira_sap as AS

AQUI = Path(__file__).with_name("usuarios")


def _andaime(tmp_path):
    from nucleo.projeto import Projeto
    return Projeto.abrir(str(AQUI / "modelos" / "andaime.$2k"), tmp_path).sap


def test_arquivo_para_o_sap2000_leva_o_giro(tmp_path):
    m = _andaime(tmp_path)
    g = AG.preparar(m)
    n0 = len(m.barras)
    x = AS.para_sap(m)
    assert len(m.barras) == n0 and AS.GRUPO not in m.grupos            # o modelo do programa não muda
    assert len(x.barras) == n0 + 2 * len(g["giram"])                   # metade nova + estabilizador
    novas = x.grupos[AS.GRUPO]
    assert len(novas) == 3 * len(g["giram"])
    for k in range(0, len(novas), 3):
        a, c, e = (x.barras[f] for f in novas[k:k + 3])
        assert a["j"] == c["i"] and (e["i"], e["j"]) == (a["i"], c["j"])
        assert a["rel_i"] == ("M2I",) and a["rel_j"] == () and c["rel_i"] == () and c["rel_j"] == ("M2J",)
        assert a["mod"]["JMod"] == c["mod"]["JMod"] == AG.EPS and set(e["mod"].values()) == {AG.EPS}
    from nucleo.perfil_3d import eixos_barra
    for f in g["giram"]:                                               # eixo 2 de cada trecho no seu tubo
        u1, u2 = AG._direcoes(g, f)
        k = novas.index(f)
        for h, u in ((novas[k], u1), (novas[k + 1], u2)):
            b = x.barras[h]
            e1, e2, _ = eixos_barra(x.juntas[b["i"]], x.juntas[b["j"]], b["ang"])
            p = np.asarray(u, float) - np.dot(u, e1) * e1                 # tubo projetado no plano da seção
            assert abs(float(np.dot(e2, p / np.linalg.norm(p)))) == pytest.approx(1.0, abs=1e-9)
    tubos = [b for f, b in x.barras.items()
             if f not in g["barras"] and f not in novas and b["secao"].startswith("TUBO")]
    assert not any(r[:2] in ("M2", "M3") for b in tubos for q in ("i", "j") if b[q] in g["nos"]
                   for r in b[f"rel_{q}"])


def test_arquivo_reaberto_no_programa_nao_gira_duas_vezes(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    m = _andaime(tmp_path / "a")
    escrever_s2k(m, tmp_path / "sap.$2k", limpo=True)
    escrever_s2k(m, tmp_path / "proprio.$2k")
    lido = Projeto.abrir(str(tmp_path / "sap.$2k"), tmp_path / "b").sap
    assert lido.abracadeiras_rigidas and AG.preparar(lido) is None
    proprio = Projeto.abrir(str(tmp_path / "proprio.$2k"), tmp_path / "c").sap
    assert len(proprio.barras) == len(m.barras) and AG.giram(proprio)


def test_rigidas_e_sem_abracadeira_nao_mudam(tmp_path):
    from testes.bateria_sap_erros8 import portico_tubo
    m = portico_tubo()
    assert AS.para_sap(m) is m and AG.aviso_sap(m) is None
    a = _andaime(tmp_path)
    a.abracadeiras_rigidas = True
    assert AS.para_sap(a) is a and AG.aviso_sap(a) is None


def test_nota_da_exportacao(tmp_path):
    av = AG.aviso_sap(_andaime(tmp_path))
    assert av and int(av.split(": ")[1].split()[0]) > 0 and "partida" in av and "RÍGIDA" not in av


@pytest.mark.parametrize("lingua, palavra", [("en", "couplers"), ("es", "Abrazaderas")])
def test_nota_traduzida(tmp_path, lingua, palavra):
    from nucleo import idioma
    av = AG.aviso_sap(_andaime(tmp_path))
    try:
        idioma.definir(lingua)
        tr = idioma.t(av)
    finally:
        idioma.definir("pt")
    assert palavra in tr and "giram" not in tr
