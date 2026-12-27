"""Rodada 55 de tempo — MalhaLeve.pode_lote guarda no molde o SL.pode da geometria (superposicao.elegivel e a 1ª
ordem da malha leve; as combinações da mesma malha têm o MESMO Modelo do molde): o laço por todas as pontas de barra (solver_molas_ponta.tem) rodava 1× por combinação
— andaime de 12 260 barras, 18 ms × 20 combinações no F5 (~0,36 s). Mesma resposta; mola de ponta continua fora do
lote."""
from nucleo import modelador as M
from nucleo import solver_lote as SL
from nucleo.sap import malha_leve as ML
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def _proj(tmp_path, m, nome="a"):
    d = tmp_path / nome
    d.mkdir()
    return Projeto.abrir(str(M.escrever_s2k(m, d / "m.$2k")), d / "t")


def test_pode_uma_vez_por_molde_e_mesmos_resultados(tmp_path, monkeypatch):
    p = _proj(tmp_path, MG.andaime_grande(3, 2, 2, 6))
    chamadas = []
    orig = SL.pode
    monkeypatch.setattr(SL, "pode", lambda mod: (chamadas.append(id(mod)), orig(mod))[1])
    rods = p.rodar_varias(p.combos, "1a", "interno")
    assert len(p.combos) == 6 and len(chamadas) == len(set(chamadas))           # um por molde
    monkeypatch.setattr(SL, "pode", orig)
    q = _proj(tmp_path, MG.andaime_grande(3, 2, 2, 6), "b")
    monkeypatch.setattr(ML.MalhaLeve, "pode_lote", lambda self: SL.pode(self.molde["modelo"]))   # a de antes
    ref = q.rodar_varias(q.combos, "1a", "interno")
    for a, b in zip(rods, ref):
        assert a.final.desloc.tobytes() == b.final.desloc.tobytes()
        assert a.final.reacoes.tobytes() == b.final.reacoes.tobytes()


def test_guardado_segue_o_modelo_do_molde(monkeypatch):
    n = []
    monkeypatch.setattr(SL, "pode", lambda mod: (n.append(1), mod == "ok")[1])
    lv = ML.MalhaLeve.__new__(ML.MalhaLeve)
    lv.molde = {"modelo": "ok"}
    assert lv.pode_lote() and lv.pode_lote() and len(n) == 1
    lv.molde["modelo"] = "outro"                                  # outro Modelo no molde: pergunta de novo
    assert not lv.pode_lote() and len(n) == 2
