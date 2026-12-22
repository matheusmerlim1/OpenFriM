"""Verificação de uma sapata nas combinações (sem Qt) e o dimensionamento automático.

Entrada: a sapata normalizada (nucleo/sapatas_dados) com a0, b0 já resolvidos e cargas = [(combo, R, majorada)] —
R = reação do apoio (F1 F2 F3 em kN, M1 M2 M3 em kN·m; a força que a sapata recebe é −R) e majorada = a combinação
já é de cálculo (ELU). Solo, tombamento e escorregamento usam a carga de serviço (a de cálculo ÷ 1,4); flexão,
punção e ancoragem a de cálculo (a de serviço × 1,4). A reação está no nó (topo da sapata ou do pedestal): os
momentos na base somam a força horizontal × a altura até a base. ex = My/N e ey = −Mx/N (base, eixos globais).
Razões ≤ 1 atendem: solo σmax/σadm; base comprimida (2/3)/fração; tombamento e escorregamento 1,5/FS; flexão
As,nec/As,ef em cada direção (e na malha superior quando há levantamento); punção τSd/τRd (C e, flexível, C');
ancoragem lb,nec/l disponível (barras da sapata e arranques)."""
from __future__ import annotations

import math

from nucleo import sapatas_calc as C
from nucleo import sapatas_dados as D

CHAVES = ("solo", "area", "tomb", "escorr", "flex_a", "flex_b", "sup", "puncao_c", "puncao_c1", "anc", "arranque")
NOMES = {"solo": "Tensão no solo σmax/σadm", "area": "Base comprimida (≥ 2/3)", "tomb": "Tombamento (FS ≥ 1,5)",
         "escorr": "Escorregamento (FS ≥ 1,5)", "flex_a": "Flexão — barras em A", "flex_b": "Flexão — barras em B",
         "sup": "Malha superior (levantamento)", "puncao_c": "Punção — contorno C", "puncao_c1": "Punção — contorno C'",
         "anc": "Ancoragem das barras", "arranque": "Ancoragem dos arranques"}
ITENS = {"solo": "NBR 6122", "area": "NBR 6122", "tomb": "prática usual", "escorr": "prática usual",
         "flex_a": "NBR 6118 22.6 / CEB-70", "flex_b": "NBR 6118 22.6 / CEB-70", "sup": "NBR 6118 22.6",
         "puncao_c": "NBR 6118 19.5.3.1", "puncao_c1": "NBR 6118 19.5.3.2", "anc": "NBR 6118 9.4.2",
         "arranque": "NBR 6118 9.4.2"}


def _d(s: dict) -> tuple[float, float]:
    """Alturas úteis (mm): barras em A embaixo, em B por cima delas."""
    da = s["h"] - s["c_inf"] - s["phi_a"] / 2
    return da, da - s["phi_a"] / 2 - s["phi_b"] / 2


def _lev(s: dict) -> float:
    return (s["h"] + (s["hp"] if s["ped"] else 0.0)) / 1e3


def _base(s: dict, R) -> tuple[float, float, float, float]:
    """(N, Mx, My na base em kN e kN·m; H horizontal kN) da ação −R aplicada no nó."""
    F1, F2, F3, M1, M2 = R[:5]
    L = _lev(s)
    return F3, -M1 + L * F2, -M2 - L * F1, math.hypot(F1, F2)


def um_caso(s: dict, a0: float, b0: float, R, majorada: bool) -> dict:
    """Todas as verificações de uma combinação (dimensões em mm)."""
    A, B = s["A"] / 1e3, s["B"] / 1e3
    serv = [x / (D.GAMA_F if majorada else 1.0) for x in R]
    fat = 1.0 if majorada else D.GAMA_F
    Gs, Gt = C.pesos(s, a0, b0)
    N, Mx, My, H = _base(s, serv)
    Nt = N + Gs + Gt
    pr = C.pressoes(Nt, My / Nt if Nt > 0 else 0.0, -Mx / Nt if Nt > 0 else 0.0, A, B)
    rz = {"solo": pr["smax"] / s["sigma"], "area": (D.AREA_COMPRIMIDA / pr["frac"]) if pr["frac"] > 0 else math.inf}
    fs_t = min(Nt * A / 2 / abs(My) if abs(My) > 1e-9 else math.inf, Nt * B / 2 / abs(Mx) if abs(Mx) > 1e-9
               else math.inf) if Nt > 0 else 0.0
    fs_e = s["mu"] * Nt / H if H > 1e-9 else math.inf
    rz["tomb"] = D.FS_TOMB / fs_t if fs_t > 0 else math.inf
    rz["escorr"] = D.FS_ESCORR / fs_e if fs_e > 0 else math.inf
    Nd, Mxd, Myd, _ = _base(s, [fat * x for x in serv])
    da, db = _d(s)
    prd = C.pressoes(Nd, Myd / Nd if Nd > 0 else 0.0, -Mxd / Nd if Nd > 0 else 0.0, A, B)
    out = {"N": N, "Nt": Nt, "Gs": Gs, "Gt": Gt, "Mx": Mx, "My": My, "H": H, "pr": pr, "fs_t": fs_t, "fs_e": fs_e,
           "Nd": Nd, "prd": prd, "d": (da, db), "fator": fat}
    asr, aef = {}, {}
    for k, larg, dd, xs, eixo in (("a", B, da, 0.35 * a0 / 1e3, "x"), ("b", A, db, 0.35 * b0 / 1e3, "y")):
        Md = C.momento_balanco(prd["plano"], A, B, xs, eixo) if prd["caso"] not in ("tracao", "tomba") else 0.0
        if prd["caso"] == "tomba":
            Md = math.inf
        asmin = C.rho_min(s["fck"]) * larg * 1e3 * s["h"]
        asr[k] = max(C.as_flexao(Md * 1e6, larg * 1e3, dd, s["fck"]), asmin) if math.isfinite(Md) else math.inf
        aef[k] = D.n_barras(s, k) * D.area_barra(s["phi_" + k])
        out["Md_" + k], out["asmin_" + k] = Md, asmin
        rz["flex_" + k] = asr[k] / aef[k]
    out["as_nec"], out["as_ef"] = asr, aef
    rz["sup"] = _superior(s, a0, out, prd, pr)
    rho = math.sqrt(aef["a"] / (B * 1e3 * da) * aef["b"] / (A * 1e3 * db))
    pc = C.puncao(max(Nd, 0.0) * 1e3, max(abs(Mxd), abs(Myd)) * 1e6, max(Nd, 0.0) / (A * B) / 1e3,
                  _pilar(s, a0, "a"), _pilar(s, b0, "b"), (da + db) / 2, s["fck"], rho, C.rigida(s, a0, b0))
    out["puncao"] = pc
    rz["puncao_c"], rz["puncao_c1"] = pc["r_c"], pc["r_c1"]
    rz["anc"], rz["arranque"] = _ancoragem(s, a0, b0, out)
    out["razoes"] = rz
    return out


def _pilar(s, v, k):
    return (s["ap"] if k == "a" else s["bp"]) if s["ped"] else v


def _superior(s, a0, out, prd, pr) -> float | None:
    """Malha superior: com levantamento (base parcialmente comprimida ou tração) o peso da sapata e do aterro
    sobre a parte sem contato flete a sapata ao contrário."""
    if pr["frac"] >= 1.0 - 1e-6 and not (prd["caso"] == "tracao" and out["Nd"] < -1e-9):
        return None                                     # N = 0 (combinação sem carga no pilar) não é tração
    q = D.GAMA_F * (D.GAMA_C * s["h"] / 1e3 + s["gs"] * s["hs"] / 1e3)           # kPa
    c = s["A"] / 2e3 - 0.35 * a0 / 1e3
    Msup = q * s["B"] / 1e3 * c ** 2 / 2                                              # kN·m
    asn = C.as_flexao(Msup * 1e6, s["B"], s["h"] - s["c_inf"] - s["phi_sup"], s["fck"])
    out["Msup"], out["as_sup"] = Msup, asn
    if not s["sup"]:
        return math.inf if asn > 0 else None
    n = max(2, int(math.floor((s["B"] - 2 * s["c_lat"]) / s["s_sup"])) + 1)
    return asn / (n * D.area_barra(s["phi_sup"]))


def _ancoragem(s, a0, b0, out) -> tuple[float, float | None]:
    r = 0.0
    for k, lado, p in (("a", s["A"], a0), ("b", s["B"], b0)):
        disp = lado / 2 - 0.35 * p - s["c_lat"]
        asn = out["as_nec"][k] if math.isfinite(out["as_nec"][k]) else out["as_ef"][k]
        lnec = C.lb_nec(s["phi_" + k], s["fck"], asn, out["as_ef"][k], s["gancho"])
        out["lb_" + k], out["disp_" + k] = lnec, disp
        r = max(r, lnec / disp if disp > 0 else math.inf)
    arr = None
    if s["n_arr"] > 0 and s["phi_arr"] > 0:
        disp = s["h"] - s["c_inf"] - s["phi_a"] - s["phi_b"]
        lnec = C.lb_nec(s["phi_arr"], s["fck"], 1.0, 1.0, True)
        out["lb_arr"], out["disp_arr"] = lnec, disp
        arr = lnec / disp if disp > 0 else math.inf
    return r, arr


def avisos(s: dict, a0: float, b0: float) -> list[str]:
    """Espaçamento das barras (livre mínimo, NBR 6118 18.3.2.2; máximo usual 200 mm) e forma."""
    out = []
    for k in ("a", "b"):
        e = D.espacamento(s, k)
        if e - s["phi_" + k] < C.espaco_min(s["phi_" + k]):
            out.append(f"barras em {k.upper()}: espaço livre {e - s['phi_' + k]:.0f} mm < "
                       f"{C.espaco_min(s['phi_' + k]):.0f} mm (NBR 6118 18.3.2.2)")
        if e > 200.0 + 1e-6:
            out.append(f"barras em {k.upper()}: espaçamento {e:.0f} mm > 200 mm (usual)")
    if s["A"] < a0 or s["B"] < b0:
        out.append("sapata menor que o pilar")
    return out


def verificar(s: dict, a0: float, b0: float, cargas: list) -> dict:
    """Envoltória: a combinação que governa (maior razão), as razões máximas de cada verificação e o caso de cada
    uma."""
    casos = [(c, um_caso(s, a0, b0, R, maj)) for c, R, maj in cargas]
    env, onde = {}, {}
    for c, r in casos:
        for k, v in r["razoes"].items():
            if v is not None and (k not in env or v > env[k]):
                env[k], onde[k] = v, c
    gov = max(env, key=env.get) if env else None
    combo = onde.get(gov, "–")
    det = next((r for c, r in casos if c == combo), None)
    return {"razoes": env, "combos": onde, "governa": gov, "razao": env.get(gov, 0.0), "combo": combo,
            "caso": det, "casos": casos}


def _solo_ok(r: dict) -> bool:
    return all(r["razoes"].get(k) is None or r["razoes"][k] <= 1.0 for k in ("solo", "area", "tomb"))


def dimensionar(s: dict, a0: float, b0: float, cargas: list) -> dict:
    """A × B (balanços iguais) pela σadm e pela base comprimida, h rígida (≥ balanço/3, ≥ 250 mm), em passos de
    50 mm; depois a armadura (se auto_arm)."""
    s = dict(s)
    if s["auto_dim"] and cargas:
        nmax = max(max(R[2] / (D.GAMA_F if m else 1.0) for _, R, m in cargas), 1.0)
        area = 1.1 * nmax / s["sigma"]
        bal = max((math.sqrt((a0 - b0) ** 2 / 4e6 + area) - (a0 + b0) / 4e3) * 1e3, D.PASSO)
        for _ in range(400):
            s["A"], s["B"] = _sobe(a0 + 2 * bal), _sobe(b0 + 2 * bal)
            h = _sobe(max((s["A"] - a0) / 3, (s["B"] - b0) / 3, 250.0))
            s["h0"] = max(_sobe(h / 3), 200.0) if s["h0"] < s["h"] else h
            s["h"] = h
            if all(_solo_ok(um_caso(s, a0, b0, R, m)) for _, R, m in cargas):
                break
            bal += D.PASSO / 2
    if s["auto_arm"] and cargas:
        s = armar(s, a0, b0, cargas)
    return s


def _sobe(v: float) -> float:
    return math.ceil(v / D.PASSO - 1e-9) * D.PASSO


def armar(s: dict, a0: float, b0: float, cargas: list) -> dict:
    """Em cada direção, a bitola e o espaçamento de menor área por metro que passam (flexão, ancoragem e espaço)."""
    s = dict(s)
    for k in ("a", "b"):
        opcoes = sorted(((D.area_barra(p) / e, p, e) for p in D.BITOLAS for e in D.ESPACAMENTOS))
        for _, p, e in opcoes:
            t = {**s, "phi_" + k: p, "s_" + k: e, "n_" + k: 0}
            if e - p < C.espaco_min(p):
                continue
            rs = [um_caso(t, a0, b0, R, m) for _, R, m in cargas]
            if all(r["razoes"]["flex_" + k] <= 1.0 and r["lb_" + k] <= r["disp_" + k] for r in rs):
                s = t
                break
    return s
