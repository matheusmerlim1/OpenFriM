"""Excluir com dependências (pedido de 22/dez, como o "Confirm Delete" do SOLIDWORKS) — núcleo: grafo de referências,
dependentes transitivos, os 3 modos (com os dependentes / quebrar / deixar com erro) por tipo de item, erros(m) com a
mensagem "onde" e desfazer (cópia do modelo antes = estado igual)."""
import copy

import numpy as np

from nucleo import acessorios as ACC, cantos as K, chapas as CH, dependencias as D, esboco as S
from nucleo import modelador as MD
from nucleo.esboco_modelo import esbocos as ES
from nucleo.esboco_modelo.membros import membro_estrutural
from nucleo.esboco_modelo.planos import plano_base
from nucleo.sap.modelo_sap import CargaBarra, Padrao

PL = "Plano XY (Z = 3000)"


def _modelo(m=None):
    """Plano XY a 3 m; Esboço1 nele com um retângulo 2000 × 1000 de W200X26.6 (4 barras); canto no nó (0, 0, 3000);
    tampa na 1ª barra; Chapa1 do esboço; padrão LIVE com carga na 1ª barra; C1 = DEAD + LIVE; C2 = 1,0·C1."""
    m = MD.novo_modelo() if m is None else m
    e = S.esboco_do_modelo(m)
    e["planos"].append(plano_base("XY", 3000.0))
    nome = ES.novo(e, PL)
    P = [(0, 0, 3000), (2000, 0, 3000), (2000, 1000, 3000), (0, 1000, 3000)]
    for k in range(4):
        S.adicionar_linha(m, np.array(P[k], float), np.array(P[(k + 1) % 4], float), PL)
    ES.marcar(e, nome, PL)
    membro_estrutural(m, list(range(4)), "W200X26.6", material="A36")
    fs = sorted(m.barras)
    no0 = next(j for j, p in m.juntas.items() if np.allclose(p, P[0]))
    K.definir(m, e, no0, "topo2")
    ACC.tampa(m, e, fs[0], "i", 8.0)
    CH.nova(e, nome, 10.0, "A36")
    CH.reconstruir(m)
    m.padroes["LIVE"] = Padrao("LIVE")
    m.padroes["LIVE"].barras.append(CargaBarra(fs[0], np.array([0, 0, -1.0]), [(0.0, 100.0, 1.0, 1.0)]))
    m.combos["C1"] = {"tipo": "Linear Add", "casos": [("DEAD", 1.0), ("LIVE", 1.0)]}
    m.combos["C2"] = {"tipo": "Linear Add", "casos": [("C1", 1.0)]}
    return m, e, nome, fs, no0


def _itens(deps):
    return {d["item"] for d in deps}


def test_grafo_plano_esboco_e_transitivos():
    m, e, nome, fs, no0 = _modelo()
    deps = D.dependentes(m, ("plano", PL))
    its = _itens(deps)
    assert ("esboco", nome) in its and ("chapa", "Chapa1") in its             # direto e transitivo
    assert ("canto", no0) in its and ("acessorio", "Tampa1") in its          # via as barras das linhas
    assert any(i[0] == "barras" and set(i[1]) == set(fs) for i in its)
    nivel = {d["item"]: d["nivel"] for d in deps}
    assert nivel[("esboco", nome)] == 1 and nivel[("chapa", "Chapa1")] == 2 and nivel[("canto", no0)] == 3
    carga = next(d for d in deps if d["item"][0] == "dist")
    assert carga["absorvido"]                                                 # sai junto com a barra
    assert D.mostra_dialogo(deps) and not D.mostra_dialogo([carga])
    assert D.rotulo(m, ("esboco", nome)) == f"{nome} (Esboço)"
    assert D.dependentes(m, ("padrao", "LIVE"))[0]["item"] == ("combo", "C1")
    assert ("combo", "C2") in _itens(D.dependentes(m, ("padrao", "LIVE")))  # combinação de combinação
    assert D.dependentes(m, ("canto", no0)) == [] and D.erros(m) == []


def test_modo_dependentes_apaga_tudo():
    m, e, nome, fs, no0 = _modelo()
    D.excluir(m, ("esboco", nome), "dependentes")
    assert not m.barras and not CH.lista(e) and not K.lista(e) and not ACC.lista(e)
    assert nome not in ES.nomes(e) and D.erros(m) == []
    assert not m.padroes["LIVE"].barras                                        # absorvida


def test_modo_erro_mostra_onde_e_quebrar_corrige():
    m, e, nome, fs, no0 = _modelo()
    D.excluir(m, ("plano", PL), "erro")
    msgs = {x["item"]: x["msg"] for x in D.erros(m)}
    assert msgs[("esboco", nome)] == f"{nome}: o plano {PL} foi excluído"
    assert PL not in {p.nome for p in S.planos_do_modelo(m)} and len(m.barras) == 4   # nada mais saiu
    assert D.reparar(m, ("esboco", nome)) and D.erros(m) == []
    s = next(x for x in e["esbocos"] if x["nome"] == nome)
    assert s["plano"] == f"Plano fixo ({nome})"                                # plano fixo no mesmo lugar
    p = next(q for q in S.planos_do_modelo(m) if q.nome == s["plano"])
    assert abs(p.origem[2] - 3000) < 1e-6 and abs(abs(p.normal[2]) - 1) < 1e-9
    assert all(ln["plano"] == s["plano"] for ln in e["linhas"] if ln.get("esboco") == nome)


def test_modo_quebrar_plano_e_esboco():
    m, e, nome, fs, no0 = _modelo()
    D.excluir(m, ("plano", PL), "quebrar")
    assert D.erros(m) == [] and len(m.barras) == 4 and CH.lista(e)
    m, e, nome, fs, no0 = _modelo()
    D.excluir(m, ("esboco", nome), "quebrar")
    assert D.erros(m) == [] and len(m.barras) == 4                             # barras soltas
    assert not CH.lista(e) and any(not a.get("chapa") for a in m.areas.values())   # áreas soltas


def test_esboco_excluido_sem_quebrar_deixa_membro_e_chapa_com_erro():
    m, e, nome, fs, no0 = _modelo()
    D.excluir(m, ("esboco", nome), "erro")
    msgs = [x["msg"] for x in D.erros(m)]
    assert f"Chapa1: o esboço {nome} foi excluído" in msgs
    assert any(x.startswith("Membro W200X26.6") and f"a linha do {nome} foi excluída" in x for x in msgs)
    membro = next(x["item"] for x in D.erros(m) if x["item"][0] == "membro")
    assert D.reparar(m, membro) and D.reparar(m, ("chapa", "Chapa1")) and D.erros(m) == []


def test_membro_canto_acessorio_por_modo():
    m, e, nome, fs, no0 = _modelo()
    D.excluir(m, ("barras", (fs[0],)), "erro")
    msgs = [x["msg"] for x in D.erros(m)]
    assert f"Tratamento de canto Nó {no0}: a barra {fs[0]} não existe mais" in msgs
    assert f"Tampa1: a barra {fs[0]} não existe mais" in msgs
    assert not m.padroes["LIVE"].barras                                        # carga na barra saiu junto
    m, e, nome, fs, no0 = _modelo()
    D.excluir(m, ("barras", (fs[0],)), "quebrar")
    assert D.erros(m) == [] and not ACC.lista(e)
    assert not K.lista(e)                                                      # sobrou 1 barra no nó: canto sai


def test_padrao_e_combinacoes():
    m, *_ = _modelo()
    D.excluir(m, ("padrao", "LIVE"), "erro")
    assert D.erros(m) == [{"item": ("combo", "C1"), "msg": "Combinação C1: o caso LIVE foi(ram) excluído(s)"}]
    assert D.reparar(m, ("combo", "C1")) and m.combos["C1"]["casos"] == [("DEAD", 1.0)]
    m, *_ = _modelo()
    D.excluir(m, ("padrao", "LIVE"), "quebrar")
    assert m.combos["C1"]["casos"] == [("DEAD", 1.0)] and "C2" in m.combos
    m, *_ = _modelo()
    D.excluir(m, ("padrao", "LIVE"), "dependentes")
    assert not m.combos


def test_material_secao_e_troca_de_referencia():
    m, e, nome, fs, no0 = _modelo()
    m.materiais["A572"] = dict(m.materiais["A36"])
    assert ("secao", "W200X26.6") in _itens(D.dependentes(m, ("material", "A36"))) or \
        any(i[0] == "secao" for i in _itens(D.dependentes(m, ("material", "A36"))))
    D.excluir(m, ("material", "A36"), "quebrar")
    assert D.erros(m) == [] and all(s["Material"] == "A572" for s in m.secoes.values())
    m, e, nome, fs, no0 = _modelo()
    D.excluir(m, ("esboco", nome), "erro")
    e2 = ES.novo(e, "Plano XY (Z = 0)")
    assert e2 in D.opcoes_troca(m, ("chapa", "Chapa1"))
    D.trocar_referencia(m, ("chapa", "Chapa1"), e2)
    assert not any(x["item"] == ("chapa", "Chapa1") and "esboço" in x["msg"] for x in D.erros(m))


def test_treliça_sem_linhas_e_aresta():
    m, e, nome, fs, no0 = _modelo()
    ids = [ln["id"] for ln in e["linhas"] if ln.get("esboco") == nome]
    e.setdefault("trelicas", []).append({"nome": "Treliça-1", "tipo": "linha", "linhas": ids[:1], "barras": []})
    e["linhas"][1]["ref_perfil"] = {"barra": fs[2], "k": 0, "n": 2}
    assert ("trelica", "Treliça-1") in _itens(D.dependentes(m, ("esboco", nome)))
    D.excluir(m, ("linha", nome, ids[0]), "erro")
    assert any(x["item"] == ("trelica", "Treliça-1") and f"L{ids[0]}" in x["msg"] for x in D.erros(m))
    D.reparar(m, ("trelica", "Treliça-1"))
    assert not e["trelicas"]                                                   # sem linha: feature sai
    D.excluir(m, ("barras", (fs[2],)), "erro")
    assert any(x["item"][0] == "aresta" for x in D.erros(m))
    D.excluir(m, ("barras", (fs[2],)), "quebrar")


def test_desfazer_volta_igual():
    """A janela guarda uma cópia antes (marco); voltar a cópia = desfazer o conjunto inteiro."""
    m, e, nome, fs, no0 = _modelo()
    antes = copy.deepcopy(m)
    D.excluir(m, ("plano", PL), "dependentes")
    assert not m.barras
    m = antes
    assert len(m.barras) == 4 and PL in {p.nome for p in S.planos_do_modelo(m)} and D.erros(m) == []


def test_modo_invalido():
    m, *_ = _modelo()
    try:
        D.excluir(m, ("padrao", "LIVE"), "xyz")
    except ValueError:
        return
    raise AssertionError("modo inválido não foi recusado")


def test_modelo_com_erro_salva_abre_e_analisa(tmp_path):
    """Modelo com erro de referência grava, reabre (o erro continua lá) e roda a análise com o que é válido."""
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.edicao.validacao import validar
    from nucleo.projeto import Projeto
    m, e, nome, fs, no0 = _modelo()
    MD.definir_apoio(m, no0, MD.APOIOS["Engaste"])
    for j in m.juntas:
        if j != no0:
            MD.definir_apoio(m, j, MD.APOIOS["Rótula (fixo)"])
    D.excluir(m, ("plano", PL), "erro")
    D.excluir(m, ("barras", (fs[0],)), "erro")
    antes = {x["msg"] for x in D.erros(m)}
    assert any("o plano" in x for x in antes) and any("Tratamento de canto" in x for x in antes)
    arq = tmp_path / "erro.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    depois = {x["msg"] for x in D.erros(m2)}
    assert any(f"{nome}: o plano {PL} foi excluído" == x for x in depois)
    assert validar(m2) == []
    p = Projeto.novo(tmp_path / "p")
    p.sap = m2
    rod = p.rodar("DEAD", "1a", "interno")
    assert rod is not None
