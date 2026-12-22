"""Resultados das lingas (nucleo/lingas.py): tração máxima de cada linga nas rodadas, linga frouxa e utilização
contra a WLL. No modelo de içamento a utilização usa os fatores já gravados pelo içamento (SKL; a força da
combinação ICAM_ESTATICO, como a verificação da manilha de icamento_rigging, 16.5.2.5); fora dele, T máx / WLL."""
from __future__ import annotations

from nucleo import lingas as LG

G = 9.80665
TOL_FROUXA = 1e-6           # kN: força menor que isto = linga frouxa


def forcas(proj, rodadas: list) -> list[dict]:
    """[{linga, dados, T (N, máx. tração), combo, frouxa: [combos]}] nas rodadas estáticas dadas."""
    m = proj.sap
    fs = LG.lingas(m)
    if not fs:
        return []
    out = {f: {"linga": f, "dados": LG.normalizar(m.barras[f]["linga"]), "T": 0.0, "combo": "", "frouxa": []}
           for f in fs}
    for rod in rodadas:
        if rod.analise == "flamb" or rod.final.esforcos is None:
            continue
        P: dict = {}
        for r in proj.esforcos(rod):
            if r["Frame"] in out:
                P.setdefault(r["Frame"], []).append(float(r["P"]))
        for f, x in out.items():
            ps = P.get(f) or [0.0]
            t = max(ps)
            if max(abs(p) for p in ps) < TOL_FROUXA:
                x["frouxa"].append(rod.combo)
            if t * 1e3 > x["T"]:
                x["T"], x["combo"] = t * 1e3, rod.combo
    return list(out.values())


def _fator_icamento(m) -> tuple[float, str] | None:
    """(SKL, combinação estática) do modelo de içamento; None fora dele."""
    from nucleo import icamento as IC
    if IC.config(m) is None:
        return None
    try:
        skl = float((m.verificacao or {}).get("IcSKL", 1.0) or 1.0)
    except (TypeError, ValueError):
        skl = 1.0
    return skl, IC.COMBOS["estatico"]


def utilizacao(m, x: dict) -> float | None:
    """UF contra a WLL (None sem WLL)."""
    wll = x["dados"]["wll"] * G * 1e3
    if wll <= 0:
        return None
    ic = _fator_icamento(m)
    if ic is None:
        return x["T"] / wll
    T = x.get("T_estatico", x["T"])
    return T * ic[0] / wll


def tabela(proj, rodadas: list) -> tuple:
    """Tabela "Slings - Forces" (formato das tabelas do SAP2000 do programa)."""
    m = proj.sap
    ic = _fator_icamento(m)
    lin = []
    est = {x["linga"]: x["T"] for x in forcas(proj, [r for r in rodadas if r.combo == ic[1]])} if ic else {}
    for x in forcas(proj, rodadas):
        if ic is not None:
            x["T_estatico"] = est.get(x["linga"], x["T"])
        d = x["dados"]
        uf = utilizacao(m, x)
        sit = ("FROUXA em " + ", ".join(x["frouxa"][:4]) + ("…" if len(x["frouxa"]) > 4 else "")) if x["frouxa"] \
            else "tracionada"
        lin.append([m.nome_barra(x["linga"]), LG.TIPOS[d["tipo"]]["nome"], d["d"], d["wll"] or "–",
                    d["mbl"] or "–", LG.ea(d) / 1e3, x["combo"] or "–", x["T"] / 1e3,
                    uf if uf is not None else "–", sit])
    cols = ["Sling", "Type", "D / width (mm)", "WLL (t)", "MBL (kN)", "EA (kN)", "OutputCase", "T max (kN)",
            "T/WLL" if ic is None else "SKL·T static/WLL", "Status"]
    return ("Slings - Forces (tension only)", cols, lin)


def linhas_log(proj, rodadas: list) -> list[str]:
    """Uma linha por linga para o log: tração máxima, frouxa, utilização."""
    if not LG.lingas(proj.sap):
        return []
    out = []
    for row in tabela(proj, rodadas)[2]:
        nome, tipo, dim, wll, _mbl, _ea, combo, T, uf, sit = row
        u = f", UF {uf:.2f}".replace(".", ",") if isinstance(uf, float) else ""
        out.append(f"Linga {nome} ({tipo} {dim:g} mm): T máx = {T:.3g} kN ({combo}){u} — {sit}")
    return out
