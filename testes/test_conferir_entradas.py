"""Conferir entradas — núcleo (nucleo/conferir_entradas.py, pedido de 17/dez): os erros do andaime real vieram das
entradas (carga, apoio, ligação). Cada conferência aponta os nós/barras envolvidos."""
import numpy as np

from nucleo import conferir_entradas as CE
from nucleo import modelador as M


def _portico():
    """Pórtico plano em XZ, pés engastados: estável, sem nada a apontar."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    fs = [M.adicionar_barra(m, n[k], n[k + 1], "T48") for k in range(3)]
    for j in (n[0], n[3]):
        M.definir_apoio(m, j, M.APOIOS["Engaste"])
    m.padroes["SC"] = M.Padrao("SC")
    M.carga_distribuida(m, "SC", fs[1], "Gravity", 2.0)
    M.definir_combinacao(m, "C1", [("SC", 1.4)])
    return m, n, fs


def _tipos(itens, nivel=None):
    return [x["texto"] for x in itens if nivel is None or x["nivel"] == nivel]


def test_modelo_correto_nada_a_apontar():
    m, _, _ = _portico()
    itens = CE.conferir(m)
    assert itens == [], _tipos(itens)
    assert CE.resumo(itens) == "nada a apontar"


def test_mecanismo_por_direcao():
    m, n, fs = _portico()
    M.definir_apoio(m, n[0], (False, False, True, False, False, False))     # só roletes em Z
    M.definir_apoio(m, n[3], (False, False, True, False, False, False))
    livres = CE.gdl_livres(m, n)
    assert "translação X" in livres and "translação Y" in livres and "giro em torno de Z" in livres
    assert "translação Z" not in livres
    it = next(x for x in CE.conferir(m) if x["tipo"] == "apoio")
    assert it["nivel"] == "erro" and "mecanismo" in it["texto"] and set(it["barras"]) == set(fs)
    # rótulas nos dois pés: o pórtico plano gira em torno do eixo que passa por elas (X)
    for j in (n[0], n[3]):
        M.definir_apoio(m, j, M.APOIOS["Rótula (fixo)"])
    assert CE.gdl_livres(m, n) == ["giro em torno de X"]


def test_parte_solta_no_solto_e_apoio_sem_barra():
    m, n, fs = _portico()
    a, b = M.adicionar_no(m, 0, 2000, 0), M.adicionar_no(m, 0, 2000, 1000)
    fsolta = M.adicionar_barra(m, a, b, "T48")
    s = M.adicionar_no(m, 9000, 0, 0)                                      # nó sem barra
    t = M.adicionar_no(m, 9000, 500, 0)
    M.definir_apoio(m, t, M.APOIOS["Engaste"])                             # apoio em nó sem barra
    M.carga_nodal(m, "SC", s, (0, 0, -1000.0, 0, 0, 0))                    # carga no ar
    itens = CE.conferir(m)
    solta = next(x for x in itens if "Barra solta" in x["texto"])
    assert solta["barras"] == [fsolta] and solta["nivel"] == "erro"
    assert any(x["nos"] == [t] and "Apoio em nó sem barra" in x["texto"] for x in itens)
    assert any(x["nos"] == [s] and "solto" in x["texto"] for x in itens)
    assert any(x["nos"] == [s] and "fica no ar" in x["texto"] and x["nivel"] == "erro" for x in itens)
    assert not any(x["texto"].startswith("apoio no nó") for x in itens)   # o do validar() não sai repetido


def test_liberacoes_instaveis():
    m, n, fs = _portico()
    M.definir_rotulas(m, fs[1], ("TI",), ("TJ",))
    it = next(x for x in CE.conferir(m) if x["tipo"] == "ligacao")
    assert it["barras"] == [fs[1]] and "torção" in it["texto"] and it["nivel"] == "erro"
    # nó com todas as barras rotuladas (momentos e torção) e sem rotação presa: giro livre
    m, n, fs = _portico()
    M.definir_rotulas(m, fs[0], (), ("M2J", "M3J", "TJ"))
    M.definir_rotulas(m, fs[1], ("M2I", "M3I", "TI"), ())
    it = next(x for x in CE.conferir(m) if x["tipo"] == "ligacao")
    assert it["nos"] == [n[1]] and it["nivel"] == "aviso"
    # só os momentos rotulados: a torção das duas barras (não paralelas) ainda segura 2 eixos — o 3º fica livre
    m, n, fs = _portico()
    M.definir_rotulas(m, fs[0], (), ("M2J", "M3J"))
    M.definir_rotulas(m, fs[1], ("M2I", "M3I"), ())
    assert any(x["nos"] == [n[1]] for x in CE.conferir(m) if x["tipo"] == "ligacao")


def test_cargas_suspeitas_e_fora_da_barra():
    m, n, fs = _portico()
    p = m.padroes["SC"]
    p.barras.append(M.CargaBarra(fs[0], np.array([0, 0, -1.0]), [(0.0, 5000.0, 1.0, 1.0)]))   # passa do fim
    p.barras.append(M.CargaBarra(fs[2], np.array([0, 0, -1.0]), [(0.0, 3000.0, 0.0, 0.0)]))   # zero
    p.pontos.append(M.CargaPonto(fs[1], np.array([0, 0, -1.0]), 6000.0, 1000.0))              # fora
    p.pontos.append(M.CargaPonto(fs[1], np.array([0, 0, -1.0]), 100.0, 2e7))                  # 20 000 kN
    M.carga_nodal(m, "SC", n[1], (0, 0, -0.1, 0, 0, 0))                                       # 0,1 N
    M.carga_distribuida(m, "SC", fs[1], "Gravity", 900.0)                                     # 900 kN/m
    t = _tipos(CE.conferir(m))
    assert any("de 0 a 5000 mm fora" in x for x in t)
    assert any("distribuída ZERO na barra" in x for x in t)
    assert any("6000 mm do nó I, fora" in x for x in t)
    assert any("20000 kN concentrada" in x for x in t)
    assert any("quase zero" in x and f"nó {n[1]}" in x for x in t)
    assert any("900 kN/m" in x for x in t)


def test_casos_e_combinacoes():
    m, n, fs = _portico()
    m.padroes["VAZIO"] = M.Padrao("VAZIO")
    m.combos["C2"] = {"casos": [], "tipo": "Linear Add"}
    m.combos["C3"] = {"casos": [("SC", 0.0)], "tipo": "Linear Add"}
    m.combos["C4"] = {"casos": [("VAZIO", 1.0)], "tipo": "Linear Add"}
    itens = CE.conferir(m)
    t = _tipos(itens)
    assert "Padrão de carga VAZIO sem nenhuma carga" in t
    assert "Combinação C2 vazia (nenhum caso)" in _tipos(itens, "erro")
    assert any("C3: todos os fatores são zero" in x for x in t)
    assert any("C4: só tem padrões sem carga" in x for x in t)


def test_unidades_suspeitas():
    m, n, fs = _portico()
    for j in m.juntas:
        m.juntas[j] = m.juntas[j] / 1000.0                                  # coordenadas em m
    m.materiais["A36"]["E"] = 200.0                                         # GPa digitado em MPa
    t = _tipos(CE.conferir(m))
    assert any("metros" in x for x in t) and any("E = 200 MPa" in x for x in t)


def test_erros_primeiro():
    m, n, fs = _portico()
    m.padroes["VAZIO"] = M.Padrao("VAZIO")                                  # aviso
    m.combos["C2"] = {"casos": [], "tipo": "Linear Add"}                    # erro
    niveis = [x["nivel"] for x in CE.conferir(m)]
    assert niveis == sorted(niveis, key=lambda v: v != "erro") and niveis[0] == "erro"
    assert CE.resumo(CE.conferir(m)) == "1 erro(s), 1 aviso(s)"
