"""Bateria OpenFriM × SAP2000 (erros-23): modelos pequenos e genéricos (N, mm).

- pd_plano(): pórtico plano engastado, carga gravitacional grande nos pilares + lateral (P-Delta, 2ª ordem);
- pd_espacial(): pórtico espacial de 4 pilares (dois girados), lateral nas duas direções + gravitacional;
- envoltoria(): padrões G, Q e W com combinações de fatores negativos e uma envoltória (Envelope) delas.
O SAP2000 roda a 2ª ordem num caso estático não linear P-Delta criado pela OAPI (testes/sap_rodar_norma, pdelta);
valores em erros23_sap.json. de_runner() converte a saída do runner no formato de testes/bateria_sap_util."""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _combo, _dist, _sec

TOPO_Y = (False, True, False, False, False, False)          # topo travado só fora do plano (Y)


def pd_plano(g: float = 300000.0, h: float = 10000.0):
    """Pórtico 6 m × 4 m: pilares W200X35.9 engastados, viga W200X26.6 com 10 N/mm; g (N) em cada topo de pilar,
    h (N) lateral em X no topo esquerdo; topo travado em Y (sem flambagem fora do plano)."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 6000, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, 4000), NB.adicionar_no(m, 6000, 0, 4000)
    NB.adicionar_barra(m, a, c, "P")
    NB.adicionar_barra(m, b, d, "P")
    v = NB.adicionar_barra(m, c, d, "V")
    m.restricoes[a] = m.restricoes[b] = FIXO
    m.restricoes[c] = m.restricoes[d] = TOPO_Y
    p = Padrao("P", 0.0)
    p.barras.append(_dist(v, 10.0, L=6000.0))
    p.nos.append((c, np.array([h, 0, -g, 0, 0, 0])))
    p.nos.append((d, np.array([0, 0, -g, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def pd_espacial(g: float = 250000.0):
    """4 pilares W200X35.9 (3,5 m; dois girados 90°) em planta 4 m × 5 m, vigas W200X26.6 no topo com 8 N/mm;
    g em cada topo, laterais de 8 kN em X e 5 kN em Y num canto e momento torsor nodal pequeno."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    planta = [(0, 0), (4000, 0), (4000, 5000), (0, 5000)]
    topo = []
    for k, (x, y) in enumerate(planta):
        a, t = NB.adicionar_no(m, x, y, 0), NB.adicionar_no(m, x, y, 3500)
        f = NB.adicionar_barra(m, a, t, "P")
        if k % 2:
            m.barras[f]["ang"] = 90.0
        m.restricoes[a] = FIXO
        topo.append(t)
    p = Padrao("P", 0.0)
    for k in range(4):
        v = NB.adicionar_barra(m, topo[k], topo[(k + 1) % 4], "V")
        p.barras.append(_dist(v, 8.0, L=4000.0 if k % 2 == 0 else 5000.0))
    for k, t in enumerate(topo):
        p.nos.append((t, np.array([8000.0 if k == 0 else 0.0, 5000.0 if k == 0 else 0.0, -g, 0, 0,
                                   2.0e6 if k == 2 else 0.0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def envoltoria():
    """pd_plano com três padrões (G gravidade, Q sobrecarga na viga, W lateral) e combinações com fatores negativos
    (C1 = G + Q + W; C2 = G − W; C3 = 0,6·G − 1,0·W; C4 = −1,0·Q) e ENV = envoltória de C1..C4, a única marcada
    para o aço; C5 = 3·Q fora da envoltória e sem dimensionamento (não pode governar a razão)."""
    m = pd_plano(120000.0, 0.0)
    m.padroes.pop("P")
    c, d = (n for n in m.juntas if m.juntas[n][2] > 1.0)
    g, q, w = Padrao("G", 0.0), Padrao("Q", 0.0), Padrao("W", 0.0)
    g.nos += [(c, np.array([0, 0, -120000.0, 0, 0, 0])), (d, np.array([0, 0, -120000.0, 0, 0, 0]))]
    q.barras.append(_dist(3, 12.0, L=6000.0))
    w.nos.append((c, np.array([15000.0, 0, 0, 0, 0, 0])))
    w.barras.append(_dist(1, 2.0, L=4000.0, dirv=np.array([1.0, 0, 0])))
    m.padroes.update({"G": g, "Q": q, "W": w})
    m.combos.clear()
    for nome, casos in (("C1", [("G", 1.0), ("Q", 1.0), ("W", 1.0)]), ("C2", [("G", 1.0), ("W", -1.0)]),
                        ("C3", [("G", 0.6), ("W", -1.0)]), ("C4", [("Q", -1.0)])):
        m.combos[nome] = {"tipo": "Linear Add", "aco": None, "casos": casos}
    m.combos["C5"] = {"tipo": "Linear Add", "aco": None, "casos": [("Q", 3.0)]}
    m.combos["ENV"] = {"tipo": "Envelope", "aco": "Strength", "casos": [(c, 1.0) for c in ("C1", "C2", "C3", "C4")]}
    return m


def de_runner(T: dict, combo: str | None = None) -> dict:
    """Saída do testes/sap_rodar_norma → {"reacoes", "desloc", "pontas", "razoes", "log"} (kN, kN·m, mm, rad)."""
    def nome(v):
        return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)
    combo = combo or T.get("COMBO", "C1")
    out = {"reacoes": {}, "desloc": {}, "pontas": {}, "razoes": {}, "log": T.get("LOG", [])}
    for x in T.get("REACOES", []):
        if x.get("OutputCase") == combo:
            out["reacoes"][nome(x["Joint"])] = ([x.get(k, 0.0) / 1e3 for k in ("F1", "F2", "F3")]
                                                + [x.get(k, 0.0) / 1e6 for k in ("M1", "M2", "M3")])
    for x in T.get("DESLOC", []):
        if x.get("OutputCase") == combo:
            out["desloc"][nome(x["Joint"])] = [x.get(k, 0.0) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
    for x in T.get("FORCAS", []):
        if x.get("OutputCase") == combo:
            v = [x.get(k, 0.0) / 1e3 for k in ("P", "V2", "V3")] + [x.get(k, 0.0) / 1e6 for k in ("T", "M2", "M3")]
            e = out["pontas"].setdefault(nome(x["Frame"]), [v, v])
            e[1] = v
    for k, regs in T.items():
        if k.startswith("STEEL DESIGN") and "SUMMARY" in k:
            for x in regs:
                if x.get("Ratio") is not None:
                    out["razoes"][nome(x["Frame"])] = float(x["Ratio"])
    return out


MY_H13 = (0.0, 0.002, 0.005, 0.01, 0.02, 0.035, 0.049, 0.07)    # Mry/Mcy alvo (Mcy ASD do W200X26.6 ≈ 11,26 kN·m)


def h13_limiar(mys=MY_H13, qs=(2.0,)):
    """Vigas W200X26.6 biapoiadas de 6 m (garfo) com 5 kN de compressão, q N/mm (2) no plano da alma e carga
    lateral pequena que dá Mry/Mcy ≈ my no meio — onde o SAP2000 troca a H1.3 pela H1.1."""
    m = _base(0.0)
    _sec(m, "V", "W200X26.6")
    p = Padrao("P", 0.0)
    for k, (q, my) in enumerate((q, my) for q in qs for my in mys):
        a, b = NB.adicionar_no(m, 0, 1000.0 * k, 0), NB.adicionar_no(m, 6000, 1000.0 * k, 0)
        f = NB.adicionar_barra(m, a, b, "V")
        m.restricoes[a] = (True, True, True, True, False, False)
        m.restricoes[b] = (False, True, True, True, False, False)
        p.barras.append(_dist(f, q, L=6000.0))
        if my:
            p.barras.append(_dist(f, 8 * my * 11.257e6 / 6000.0 ** 2, L=6000.0, dirv=np.array([0, 1.0, 0])))
        p.nos.append((b, np.array([-5000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m
