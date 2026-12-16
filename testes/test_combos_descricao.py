"""Descrição das combinações (ex.: as da EN 12811-1) sobrevive a gravar e abrir o .$2k (perdia-se, 16/dez): tabela
própria OPENSEES INTERFACE - COMBINACOES; arquivo antigo sem ela abre igual; gravação limpa (SAP2000) sem ela."""
from nucleo import combos_descricao as CD
from nucleo import modelador as M
from nucleo.projeto import Projeto


def test_descricao_volta_ao_abrir(tmp_path):
    p = Projeto.novo(tmp_path / "t")
    M.definir_combinacao(p.sap, "ENU01", [("DEAD", 1.5)])
    M.definir_combinacao(p.sap, "C2", [("DEAD", 1.0)])
    p.sap.combos["ENU01"]["descricao"] = 'EN 12811-1 cálculo — serviço "a", +U'
    arq = p.salvar(tmp_path / "d.$2k")
    m2 = Projeto.abrir(arq, tmp_path / "t2").sap
    assert m2.combos["ENU01"]["descricao"] == "EN 12811-1 cálculo — serviço 'a', +U"
    assert "descricao" not in m2.combos["C2"] and m2.combos["ENU01"]["casos"] == [("DEAD", 1.5)]


def test_arquivo_antigo_e_gravacao_limpa(tmp_path):
    p = Projeto.novo(tmp_path / "t")
    M.definir_combinacao(p.sap, "ENU01", [("DEAD", 1.5)])
    p.sap.combos["ENU01"]["descricao"] = "x"
    arq = p.salvar(tmp_path / "d.$2k")
    txt = arq.read_text(encoding="utf-8")
    assert CD.TABELA in txt
    antigo = tmp_path / "antigo.$2k"                     # sem a tabela (arquivo de antes): abre, sem descrição
    partes = txt.split("TABLE:  ")
    antigo.write_text("TABLE:  ".join(x for x in partes if not x.startswith(f'"{CD.TABELA}"')), encoding="utf-8")
    m = Projeto.abrir(antigo, tmp_path / "t3").sap
    assert "ENU01" in m.combos and "descricao" not in m.combos["ENU01"]
    limpo = M.escrever_s2k(p.sap, tmp_path / "limpo.$2k", limpo=True)
    assert CD.TABELA not in limpo.read_text(encoding="utf-8")
    CD.ler_s2k(m, [{"Combo": "ENU01", "Descricao": 12.0}, {"Combo": "NAO", "Descricao": "y"}])
    assert m.combos["ENU01"]["descricao"] == "12" and "NAO" not in m.combos
