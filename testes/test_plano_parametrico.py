"""Pedido (23/dez): "se eu colocar o plano como referência num ponto e modificar o ponto o plano tem que ir junto".
Plano por referências guarda as referências e é refeito quando elas mudam (arrasto, coordenada digitada, cota,
cadeia de planos); o esboço no plano vai junto; referência apagada → erro vermelho; ida e volta no .$2k; arquivo
antigo (plano sem referências) fica parado."""
import copy

import numpy as np
import pytest

from nucleo import dependencias as D
from nucleo import esboco as S
from nucleo import esboco_prop as PR
from nucleo import esboco_rel as R
from nucleo.esboco_modelo import plano_ref as PF
from nucleo.esboco_modelo import regenerar as RG
from nucleo.projeto import Projeto

XY = "Plano XY (Z = 0)"


def _modelo(tmp_path):
    """Coluna do esboço 3D de (0,0,0) a (0,0,2000); Plano 1 paralelo ao XY pela ponta de cima; Plano 2 afastado
    500 do Plano 1; no Plano 1 um quadrado de 1000 (Esboço2), sem tocar a coluna."""
    p = Projeto.novo(tmp_path)
    m = p.sap
    e = S.esboco_do_modelo(m)
    S.adicionar_linha(m, (0, 0, 0), (0, 0, 2000), S.ESBOCO_3D)
    ref_top = {"tipo": "ponto", "ref": "L1.b", "p": (0, 0, 2000)}
    p1, msg = PF.resolver(m, [{"ref": {"tipo": "plano", "nome": XY}, "rel": "paralelo"}, {"ref": ref_top}])
    assert msg == "Totalmente definido" and p1[0].distancia((0, 0, 2000)) == pytest.approx(0)
    e["planos"].extend(p1)
    p2, _ = PF.resolver(m, [{"ref": {"tipo": "plano", "nome": p1[0].nome}, "rel": "distancia", "valor": 500}])
    e["planos"].extend(p2)
    from nucleo.esboco_modelo import esbocos as ES
    nome = ES.novo(e, p1[0].nome)
    pl = p1[0]
    Q = ((200, 200), (1200, 200), (1200, 1200), (200, 1200))                   # quadrado fora da coluna
    for a, b in zip(Q, Q[1:] + Q[:1]):
        k = S.adicionar_linha(m, pl.para_3d(a), pl.para_3d(b), pl.nome)
        e["linhas"][k]["esboco"] = nome
    return p, m, e


def _z(e, nome):
    return next(p for p in e["planos"] if p.nome == nome).origem[2]


def test_mover_o_ponto_leva_o_plano_o_esboco_e_a_cadeia(tmp_path):
    p, m, e = _modelo(tmp_path)
    assert e["planos"][0].refs and e["planos"][1].refs
    R.arrastar(m, np.array([0.0, 0, 2000]), np.array([0.0, 0, 2600]))          # arrasto
    assert _z(e, "Plano 1") == pytest.approx(2600) and _z(e, "Plano 2") == pytest.approx(3100)
    quad = [ln for ln in e["linhas"] if ln["plano"] == "Plano 1"]
    assert all(ln["a"][2] == pytest.approx(2600) and ln["b"][2] == pytest.approx(2600) for ln in quad)
    assert max(np.linalg.norm(ln["b"] - ln["a"]) for ln in quad) == pytest.approx(1000)
    PR.mover_ponto(m, None, "L1.b", (0, 0, 1800))                              # coordenada digitada
    assert _z(e, "Plano 1") == pytest.approx(1800) and _z(e, "Plano 2") == pytest.approx(2300)
    R.adicionar_cota(m, "comprimento", ["L1"], 2200, ancoras={(0.0, 0.0, 0.0): 1e8})   # cota
    assert _z(e, "Plano 1") == pytest.approx(2200, abs=1e-3)


def test_desfazer_volta_o_plano_junto(tmp_path):
    p, m, e = _modelo(tmp_path)
    antes = copy.deepcopy(m.esboco)
    R.arrastar(m, np.array([0.0, 0, 2000]), np.array([0.0, 0, 2500]))
    depois = copy.deepcopy(m.esboco)
    m.esboco.clear()
    m.esboco.update(copy.deepcopy(antes))                                       # Ctrl+Z (o histórico é a cópia)
    assert _z(m.esboco, "Plano 1") == pytest.approx(2000)
    assert m.esboco["planos"][0].refs                                           # as referências voltam juntas
    m.esboco.clear()
    m.esboco.update(depois)                                                     # Ctrl+Y
    assert _z(m.esboco, "Plano 1") == pytest.approx(2500)


def test_referencia_apagada_da_erro_e_o_plano_fica(tmp_path):
    p, m, e = _modelo(tmp_path)
    deps = [d["item"] for d in D.dependentes(m, ("linha", S.ESBOCO_3D, 1))]
    assert ("plano", "Plano 1") in deps
    e["linhas"] = [ln for ln in e["linhas"] if ln["id"] != 1]
    erros = {x["item"]: x["msg"] for x in D.erros(m)}
    assert ("plano", "Plano 1") in erros and "não existe mais" in erros[("plano", "Plano 1")]
    assert _z(e, "Plano 1") == pytest.approx(2000)
    assert RG.regenerar(m) == 0 and _z(e, "Plano 1") == pytest.approx(2000)
    assert D.reparar(m, ("plano", "Plano 1")) and e["planos"][0].refs is None   # quebrar: fica fixo
    assert ("plano", "Plano 1") not in {x["item"] for x in D.erros(m)}


def test_ida_e_volta_no_s2k_e_arquivo_antigo(tmp_path):
    p, m, e = _modelo(tmp_path)
    p.salvar(tmp_path / "m.$2k")
    m2 = Projeto.abrir(tmp_path / "m.$2k").sap
    e2 = S.esboco_do_modelo(m2)
    assert RG._limpo(e2["planos"][0].refs) == RG._limpo(e["planos"][0].refs) and e2["planos"][1].idx == 0
    R.arrastar(m2, np.array([0.0, 0, 2000]), np.array([0.0, 0, 2400]))
    assert _z(e2, "Plano 1") == pytest.approx(2400) and _z(e2, "Plano 2") == pytest.approx(2900)
    texto = (tmp_path / "m.$2k").read_text(encoding="utf-8", errors="replace")    # arquivo antigo: sem Refs
    import re
    (tmp_path / "v.$2k").write_text(re.sub(r" Refs=\S+", "", texto), encoding="utf-8")
    m3 = Projeto.abrir(tmp_path / "v.$2k").sap
    e3 = S.esboco_do_modelo(m3)
    assert all(q.refs is None for q in e3["planos"])
    R.arrastar(m3, np.array([0.0, 0, 2000]), np.array([0.0, 0, 2400]))
    assert _z(e3, "Plano 1") == pytest.approx(2000)                              # fica parado


def test_plano_pelo_no_do_modelo_segue_o_no(tmp_path):
    """Nó do modelo como referência: o nó andou (tabela de nós → janela._modelo_mudou chama regenerar)."""
    p = Projeto.novo(tmp_path)
    m = p.sap
    m.juntas[7] = np.array([0.0, 0, 1500])
    ps, _ = PF.resolver(m, [{"ref": {"tipo": "no", "id": 7}},
                            {"ref": {"tipo": "plano", "nome": XY}, "rel": "paralelo"}])
    S.esboco_do_modelo(m)["planos"].extend(ps)
    m.juntas[7] = np.array([0.0, 0, 1800])
    assert RG.regenerar(m) == 1 and _z(S.esboco_do_modelo(m), "Plano 1") == pytest.approx(1800)
