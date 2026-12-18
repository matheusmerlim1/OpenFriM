"""Giro dos perfis da Treliça trecho a trecho (pedido de 18/dez: "o perfil do montante da ponta está desalinhado
com o de baixo e não consigo clicar nele para girar").

- trechos colineares de uma mesma linha (o banzo que desce até o pino da ponta fechada, acima e abaixo do pino; o
  banzo partido nos nós) saem com a MESMA forma no espaço, para 2/3/4 banzos, U e cantoneira, linha horizontal,
  inclinada e vertical, com recuo e depois de Combinar em treliça;
- a cantoneira de montante/diagonal não espelha quando a barra é desenhada no sentido oposto;
- clicar no sólido do perfil (longe do eixo: excentricidade) seleciona a barra."""
import itertools

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import perfil_3d as P3
from nucleo import trelica3d as T3
from nucleo import trelica_orientar as TO
from testes.test_chapas import app, j  # noqa: F401

L1 = 'L 1.1/2"x1/8"'
U3 = 'U 3"x1.1/2"x1/8"'


def _forma(m, f):
    """Contorno do perfil no espaço, relativo ao nó i (a mesma forma em dois trechos colineares = alinhados)."""
    b, J = m.barras[f], m.juntas
    xi, xj = np.asarray(J[b["i"]], float), np.asarray(J[b["j"]], float)
    rs = P3.aneis_3d(xi, xj, m.secoes[b["secao"]], b.get("cardinal", 10) or 10, b.get("ang", 0.0) or 0.0)
    return np.vstack(rs) - xi


def desalinhados(m, fs) -> list:
    """Pares de barras colineares com nó comum e mesma seção cujo perfil não coincide."""
    J, out = m.juntas, []
    for f, g in itertools.combinations([f for f in fs if f in m.barras], 2):
        bf, bg = m.barras[f], m.barras[g]
        if not ({bf["i"], bf["j"]} & {bg["i"], bg["j"]}) or bf["secao"] != bg["secao"]:
            continue
        uf, ug = (np.subtract(J[b["j"]], J[b["i"]]) for b in (bf, bg))
        if abs(uf @ ug) < 0.9999 * np.linalg.norm(uf) * np.linalg.norm(ug):
            continue
        p, q = _forma(m, f), _forma(m, g)
        if np.linalg.norm(p[:, None] - q[None], axis=2).min(axis=1).max() > 0.5:
            out.append((f, g))
    return out


def _trelica(linha, combinar=False, **par):
    m = M.novo_modelo()
    ln = S.nova_linha(S.esboco_do_modelo(m), *linha)
    t = T3.nova(m, "linha", [ln["id"]], **par)
    if combinar:
        from nucleo import trelica_combinar as C
        fs = list(t["barras"])
        T3.lista(S.esboco_do_modelo(m)).remove(t)
        r = C.reconhecer(m, fs)
        t = C.combinar(m, fs, dict(r["par"]), r["a"], r["b"])
    return m, t


LINHAS = {"horizontal": ((0, 0, 0), (3000, 0, 0)), "inclinada": ((0, 0, 0), (2000, 1000, 800)),
          "vertical": ((0, 0, 0), (0, 0, 3000))}


@pytest.mark.parametrize("n", [2, 3, 4])
@pytest.mark.parametrize("linha", list(LINHAS))
@pytest.mark.parametrize("perfis", ["U/L", "L/L"])
def test_trechos_colineares_alinhados(n, linha, perfis):
    pb = U3 if perfis == "U/L" else L1
    for pontas, rec, comb in (("ambas", 0.0, False), ("ambas", -200.0, False), ("nenhuma", 200.0, False),
                              ("ambas", 0.0, n < 4)):        # 4 banzos + Combinar: os pinos viram "planta" (aviso)
        m, t = _trelica(LINHAS[linha], comb, painel=500.0, h0=300.0, b0=300.0, tubos=n, padrao="warren_m",
                        pontas=pontas, recuo0=rec, recuo1=rec, p_banzo=pb, p_montante=L1, p_diagonal=L1,
                        p_planta=L1, planta="passo" if n == 4 else "nenhum")
        assert not desalinhados(m, t["barras"]), (pontas, rec, comb)


def test_cantoneira_nao_espelha_com_o_sentido_da_barra():
    """Mesma barra de montante nos dois sentidos (i→j e j→i): o mesmo contorno no espaço."""
    a, b = np.array([0.0, 0, -150]), np.array([0.0, 0, 150])
    seg = [(np.array([0.0, 0, -150]), np.array([3000.0, 0, -150]), "banzo"),
           (np.array([0.0, 0, 150]), np.array([3000.0, 0, 150]), "banzo")]
    from nucleo.trelica_perfis import secao_dict
    s = secao_dict(None, "L 38.1x38.1x3.175", "A36")
    formas = []
    for xi, xj in ((a, b), (b, a)):
        itens = [(k, p, q, papel) for k, (p, q, papel) in enumerate(seg)] + [("m", xi, xj, "montante")]
        ang, card, _ = TO.calcular({}, itens, {"m": "Angle", 0: "Channel", 1: "Channel"})["m"]
        formas.append(np.vstack(P3.aneis_3d(xi, xj, s, card, ang)) - xi)   # seção (prisma), relativa ao nó i
    p, q = formas
    assert np.linalg.norm(p[:, None] - q[None], axis=2).min(axis=1).max() < 0.5


def test_clicar_no_solido_seleciona_a_barra(j, monkeypatch):  # noqa: F811
    from interface.perfil_ui import malha_modelo
    m = j.proj.sap
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (3000, 0, 0))
    t = T3.nova(m, "linha", [ln["id"]], painel=500.0, h0=300.0, tubos=2, padrao="warren_m", pontas="nenhuma",
                p_banzo=U3, p_montante=L1, p_diagonal=L1, e_banzo=120.0)
    ml = malha_modelo(m, t["barras"])
    assert "barra" in ml.cell_data and set(np.unique(ml.cell_data["barra"])) <= set(t["barras"])
    j.vista.ren_win.SetSize(1000, 700)
    j.ck_perfis.setChecked(True)
    j.desenhar()
    j.vista.reset_camera()
    j.vista.render()
    ren = j.vista.renderer

    def tela(p):
        ren.SetWorldPoint(*p, 1.0)
        ren.WorldToDisplay()
        return np.array(ren.GetDisplayPoint()[:2])

    f = next(f for f in t["barras"] if m.barras[f]["secao"].startswith("U") and m.barras[f].get("jt_off"))
    b = m.barras[f]
    meio = (np.asarray(m.juntas[b["i"]], float) + np.asarray(m.juntas[b["j"]], float)) / 2
    no_solido = meio + np.asarray(b["jt_off"]["i"], float)         # o perfil está deslocado 120 mm do eixo
    x, y = tela(no_solido)
    assert np.linalg.norm(tela(meio) - (x, y)) > 12                 # longe do eixo: antes não pegava
    assert j.entidade_na_tela(int(round(x)), int(round(y)), "barras") == f
    assert j.barra_na_tela(int(round(x)), int(round(y))) == f
    monkeypatch.setattr(j, "barra_na_tela", lambda *a: None)        # só pela distância ao eixo (como antes)
    assert j.entidade_na_tela(int(round(x)), int(round(y)), "barras") != f
