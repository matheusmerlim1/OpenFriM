"""Conferir entradas mais rápido (rodada 7 de tempo, 18/dez): as cargas nodais (100 mil no modelo grande) têm |F| e
|M| calculados em lote e só as que podem dar aviso passam pelo laço; as barras de cada seção numa passada só. Os itens
têm de ser IGUAIS aos de antes (mesmo texto, mesma ordem) — o laço antigo está copiado abaixo como referência."""
import time

import numpy as np

from nucleo import conferir_entradas as CE
from nucleo import modelador as M


def _cargas_antigo(m, soltos: set) -> list[dict]:
    """nucleo.conferir_entradas._cargas antes de 18/dez (cada carga nodal no laço), como referência."""
    out = []
    for nome, p in m.padroes.items():
        for j, F in p.nos:
            F = np.asarray(F, float)
            Fk, Mk = np.linalg.norm(F[:3]) / 1e3, np.linalg.norm(F[3:]) / 1e6
            if j not in m.juntas:
                continue                                   # validar() já acusa
            if j in soltos:
                out.append(CE._item("erro", "carga", f"Padrão {nome}: carga no nó {j}, que não tem barra (fica no ar)",
                                 [j]))
            if Fk == 0 and Mk == 0:
                out.append(CE._item("aviso", "carga", f"Padrão {nome}: carga ZERO no nó {j}", [j]))
            elif max(Fk, Mk) > CE.LIMITE["no"]:
                out.append(CE._item("aviso", "unidade", f"Padrão {nome}: carga de {max(Fk, Mk):.0f} kN no nó {j} — "
                                 "valor muito alto: N digitado como kN?", [j]))
            elif 0 < max(Fk, Mk) < CE.MINIMO_KN:
                out.append(CE._item("aviso", "unidade", f"Padrão {nome}: carga de {max(Fk, Mk) * 1e3:.3g} N no nó {j} — "
                                 "quase zero: kN digitado como N?", [j]))
        for c in p.barras:
            if c.barra not in m.barras:
                continue
            b = m.barras[c.barra]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            for a, bb, qa, qb in c.trechos:
                q = max(abs(qa), abs(qb))
                if a < -1 or bb > L + 1 or bb <= a:
                    out.append(CE._item("erro", "carga", f"Padrão {nome}: carga distribuída de {a:.0f} a {bb:.0f} mm fora "
                                     f"da barra {c.barra} (L = {L:.0f} mm)", [b["i"], b["j"]], [c.barra]))
                if q == 0:
                    out.append(CE._item("aviso", "carga", f"Padrão {nome}: carga distribuída ZERO na barra {c.barra}",
                                     barras=[c.barra]))
                elif q > CE.LIMITE["dist"]:
                    out.append(CE._item("aviso", "unidade", f"Padrão {nome}: {q:.0f} kN/m na barra {c.barra} — valor muito "
                                     "alto: N/m digitado como kN/m?", barras=[c.barra]))
                elif q < CE.MINIMO_KN:
                    out.append(CE._item("aviso", "unidade", f"Padrão {nome}: {q * 1e3:.3g} N/m na barra {c.barra} — "
                                     "quase zero: unidade trocada?", barras=[c.barra]))
        for c in p.pontos:
            if c.barra not in m.barras:
                continue
            b = m.barras[c.barra]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            P = abs(c.P) / 1e3
            if not -1 <= c.dist <= L + 1:
                out.append(CE._item("erro", "carga", f"Padrão {nome}: carga concentrada a {c.dist:.0f} mm do nó I, fora da "
                                 f"barra {c.barra} (L = {L:.0f} mm)", [b["i"], b["j"]], [c.barra]))
            if P == 0:
                out.append(CE._item("aviso", "carga", f"Padrão {nome}: carga concentrada ZERO na barra {c.barra}",
                                 barras=[c.barra]))
            elif P > CE.LIMITE["ponto"]:
                out.append(CE._item("aviso", "unidade", f"Padrão {nome}: {P:.0f} kN concentrada na barra {c.barra} — "
                                 "valor muito alto: N digitado como kN?", barras=[c.barra]))
    return out


def _modelo_cargas():
    m = M.novo_modelo()
    m.secoes["S"] = M.secao_catalogo("W150X29.8", "A36")
    n = [M.adicionar_no(m, 1000.0 * k, 0, 0) for k in range(80)]
    for a, b in zip(n[:-1], n[1:-1]):
        M.adicionar_barra(m, a, b, "S")
    M.definir_apoio(m, n[0], M.APOIOS["Engaste"])
    m.padroes["P"] = M.Padrao("P", 0.0)
    rng = np.random.default_rng(3)
    especiais = {3: (0, 0, 0, 0, 0, 0), 5: (5e9, 0, 0, 0, 0, 0), 7: (0.2, 0, 0, 0, 0, 0), 9: (0, 0, 0, 0, 0, 3e12),
                 11: (float("nan"), 1.0, 0, 0, 0, 0), 13: (2000.0, 0, 0, float("nan"), 0, 0), 15: (0, -0.0, 0, 0, 0, 0)}
    for k in range(78):
        F = especiais.get(k, tuple(rng.normal(size=6) * 1e4))
        m.padroes["P"].nos.append((n[k], np.array(F, float) if k % 2 else list(F)))
    m.padroes["P"].nos.append((n[-1], np.full(6, 100.0)))         # nó sem barra (solto)
    m.padroes["P"].nos.append((99999, np.full(6, 100.0)))         # nó que não existe
    m.padroes["Q"] = M.Padrao("Q", 0.0)
    m.padroes["Q"].nos = [(n[1], np.zeros(6)), (n[2], np.full(6, 5.0))]   # poucas: o laço de sempre
    return m


def test_cargas_nodais_iguais_ao_laco_antigo():
    m = _modelo_cargas()
    comps = CE.componentes(m)
    soltos = set(m.juntas) - {j for g in comps for j in g}
    novo, ref = CE._cargas(m, soltos), _cargas_antigo(m, soltos)
    assert novo == ref and len(ref) >= 6
    assert any("ZERO" in x["texto"] for x in ref) and any("muito alto" in x["texto"] for x in ref)
    assert any("quase zero" in x["texto"] for x in ref) and any("fica no ar" in x["texto"] for x in ref)


def test_cargas_nodais_rapidas_em_lote():
    m = _modelo_cargas()
    F = np.arange(6.0) + 1.0
    m.padroes["G"] = M.Padrao("G", 0.0)
    m.padroes["G"].nos = [(j, F) for j in list(m.juntas)[:70]] * 1500        # 105 mil cargas
    t0 = time.perf_counter()
    novo = CE._cargas(m, set())
    t1 = time.perf_counter()
    assert novo == _cargas_antigo(m, set())
    assert t1 - t0 < 3.0
