"""Temporários da análise fora da pasta do usuário — regressão de 18/dez: analisar criava "<projeto> - opensees" ao lado
do arquivo do projeto (scripts .tcl, saídas e logs do OpenSees/Code_Aster)."""
import pytest

from nucleo import opensees_lote
from nucleo.projeto import Projeto, opensees_disponivel
from testes.test_projeto import S2K


C2 = ("   ComboName=C2   ComboType=\"Linear Add\"   AutoDesign=No   CaseType=\"Linear Static\"   CaseName=DEAD   "
      "ScaleFactor=1.4   SteelDesign=Strength\n")


def _conteudo(pasta):
    return sorted(p.relative_to(pasta) for p in pasta.rglob("*"))


@pytest.mark.parametrize("motor", ["interno", "opensees"])
def test_analisar_nao_cria_nada_na_pasta_do_projeto(tmp_path, motor):
    if motor == "opensees" and not opensees_disponivel():
        pytest.skip("OpenSees.exe não instalado")
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K, encoding="utf-8")
    proj = Projeto.abrir(arq)                      # pasta de trabalho padrão (a da interface)
    antes = _conteudo(tmp_path)
    for an in ("1a", "2a", "flamb"):
        assert proj.rodar("C1", an, motor).passos
    proj.rodar_varias(proj.combos, "1a", motor)
    assert _conteudo(tmp_path) == antes
    calc = proj.pasta_calculo
    assert tmp_path not in calc.parents and calc.exists()
    assert not list(calc.rglob("*.out")) and not list(calc.rglob("*.tcl"))   # cada rodada apaga o que leu
    proj.limpar_trabalho()
    assert not calc.exists()


@pytest.mark.skipif(not opensees_disponivel(), reason="OpenSees.exe não instalado")
def test_lote_usa_a_pasta_de_calculo(monkeypatch, tmp_path):
    """OpenSees em lote (várias combinações num processo) também grava na pasta de cálculo."""
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K.replace("END TABLE DATA", C2 + "\nEND TABLE DATA"), encoding="utf-8")
    proj = Projeto.abrir(arq)
    antes, pastas, real = _conteudo(tmp_path), [], opensees_lote.rodar_grupo
    monkeypatch.setattr(opensees_lote, "rodar_grupo", lambda g, n, pasta, s: pastas.append(pasta) or real(g, n, pasta, s))
    rods = proj.rodar_varias(["C1", "C2"], "1a", "opensees")
    assert all(not isinstance(r, Exception) for r in rods)
    assert pastas and all(p == proj.pasta_calculo for p in pastas)
    assert _conteudo(tmp_path) == antes
