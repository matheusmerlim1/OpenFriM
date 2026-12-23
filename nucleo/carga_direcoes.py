"""Modos de direção das cargas do painel de cargas (pedido de 23/dez: "a carga tem que dar a opção de ser alinhada ao
plano ou alinhada a coordenada, igual estava numa versão anterior, que aí eu poderia colocar cargas em várias dimensões
em um único"):

- "eixo"  — alinhada a uma coordenada: ±X/±Y/±Z global (ou Gravidade) e, nas barras, ±1/±2/±3 do eixo local;
- "comp"  — componentes numa carga só: Fx Fy Fz Mx My Mz no nó; qx qy qz (distribuída) ou Px Py Pz (concentrada) na
  barra, no sistema global ou no local da barra (1, 2, 3);
- "plano" — alinhada a um plano do modelo: normal a ele, ou dentro dele a um ângulo θ do eixo u para o v.

Tudo vira as estruturas que o programa já usa (carga nodal [6], CargaBarra e CargaPonto com direção global
unitária): cada componente é uma carga própria numa direção global ou no eixo local (que o .$2k grava como
componentes X, Y, Z — a mesma carga para o SAP2000). ``entradas`` devolve o que seria gravado (prévia, grupos e
aplicação usam a mesma conta)."""
from __future__ import annotations

import numpy as np

from nucleo.sap.constantes import DIRECOES as DIR_SAP

MODOS = {"eixo": "Alinhada a uma coordenada", "comp": "Componentes (várias direções numa carga)",
         "plano": "Alinhada a um plano"}
LOCAIS = {"1": "+1 local (eixo da barra)", "-1": "−1 local (eixo da barra)", "2": "+2 local", "-2": "−2 local",
          "3": "+3 local", "-3": "−3 local"}
SISTEMAS = {"global": "Global (X, Y, Z)", "local": "Local da barra (1, 2, 3)"}
SENTIDOS = {"normal": "Normal ao plano", "angulo": "No plano, a um ângulo"}
COMP_BARRA = ("fx", "fy", "fz")                  # qx qy qz (kN/m) ou Px Py Pz (kN) — mesmas chaves do nó


def modo(par: dict) -> str:
    """Modo da carga: "comp" (direção "comp" antiga ou modo escolhido), "plano" ou "eixo"."""
    if par.get("direcao") == "comp" or par.get("modo") == "comp":
        return "comp"
    return "plano" if par.get("modo") == "plano" else "eixo"


def eh_local(d: str) -> bool:
    return str(d).lstrip("-") in ("1", "2", "3")


def planos(m) -> dict:
    """{nome do plano: (u, v, normal)} — os 3 da origem e os planos criados no modelo."""
    try:
        from nucleo.esboco_modelo.linhas import planos_do_modelo
        pls = planos_do_modelo(m)
    except Exception:  # noqa: BLE001 — modelo sem esboço: só os da origem
        from nucleo.esboco_modelo.planos import plano_base
        pls = [plano_base(b) for b in ("XY", "XZ", "YZ")]
    out = {}
    for p in pls:
        n = np.cross(p.u, p.v) * (-1.0 if getattr(p, "inv", False) else 1.0)
        out[p.nome] = (np.asarray(p.u, float), np.asarray(p.v, float), n / (np.linalg.norm(n) or 1.0))
    return out


def vetor_plano(m, par: dict) -> np.ndarray:
    """Direção unitária da carga alinhada a um plano: a normal, ou cos θ·u + sin θ·v (θ em graus)."""
    pls = planos(m)
    nome = par.get("plano") or next(iter(pls))
    if nome not in pls:
        raise ValueError(f"plano {nome} não existe mais no modelo")
    u, v, n = pls[nome]
    if par.get("sentido", "normal") == "normal":
        return n.copy()
    a = np.radians(float(par.get("ang", 0.0) or 0.0))
    d = np.cos(a) * u + np.sin(a) * v
    return d / (np.linalg.norm(d) or 1.0)


def _num(par: dict, k: str) -> float:
    return float(par.get(k, 0.0) or 0.0)


def direcoes_barra(m, f: int, par: dict) -> list[tuple[np.ndarray, float]]:
    """[(direção global unitária, fator)] da carga na barra f: a carga gravada é fator × o valor das contas de
    trecho (com valor = 1 no modo componentes). Global como antes: "-X" = direção X com fator −1 (como o SAP2000)."""
    from nucleo.carga_clique import vetor
    md = modo(par)
    if md == "plano":
        return [(vetor_plano(m, par), 1.0)]
    if md == "comp":
        loc = par.get("sistema") == "local"
        eixos = m.eixos_sap(f) if loc else (DIR_SAP["X"], DIR_SAP["Y"], DIR_SAP["Z"])
        return [(np.asarray(e, float).copy(), _num(par, k)) for e, k in zip(eixos, COMP_BARRA) if _num(par, k)]
    d = str(par.get("direcao", "Gravity"))
    if eh_local(d):
        e = m.eixos_sap(f)["123".index(d.lstrip("-"))]
        return [(np.asarray(e, float).copy(), -1.0 if d.startswith("-") else 1.0)]
    if d == "Gravity":
        return [(DIR_SAP["Gravity"].copy(), 1.0)]
    return [(vetor(d), 1.0)]


def _dist_eixo(d: str) -> tuple[np.ndarray, float]:
    """Distribuída global como sempre foi gravada: "-X" → (X, −1); "Gravity" → (−Z, +1)."""
    if d == "Gravity":
        return DIR_SAP["Gravity"].copy(), 1.0
    return DIR_SAP[d.lstrip("-")].copy(), (-1.0 if d.startswith("-") else 1.0)


def par_base(par: dict) -> dict:
    """Parâmetros das contas de trecho/ponto: no modo componentes o valor é 1 (o fator é o componente)."""
    if modo(par) == "comp":
        return {**par, "valor": 1.0, "valor_fim": 1.0, "variavel": False}
    return par


def entradas(m, tipo: str, sel, par: dict) -> list[tuple]:
    """O que seria gravado: [("nodal", nó, F[6] N/N·mm) | ("dist", barra, direção, (a, b, qa, qb) N/mm) |
    ("pontual", barra, direção, x mm, P N)]. ValueError se não der (fora da barra, plano que sumiu…)."""
    from nucleo import carga_clique as CC
    if tipo in ("no", "momento"):
        nos = [j for j in sel if j in m.juntas]
        if modo(par) == "plano" and not par.get("norma"):
            F = np.zeros(6)
            v = _num(par, "valor") / (len(nos) if par.get("reparte") == "total" and len(nos) > 1 else 1)
            if tipo == "no":
                F[:3] = vetor_plano(m, par) * v * 1e3
            else:
                F[3:] = vetor_plano(m, par) * v * 1e6
        else:
            F = CC.forca_no(tipo, nos, par)
        return [("nodal", j, F.copy()) for j in nos]
    sel = [f for f in sel if f in m.barras]
    c = CC.carga_norma(par) if tipo == "dist" else None
    out = []
    if c is not None:                            # carga da norma: direção global, como nucleo/cargas_norma.aplicar
        from nucleo import cargas_norma as CN
        vec, s = _dist_eixo(par.get("direcao", "Gravity") if not eh_local(par.get("direcao", "")) else "Gravity")
        for f in sel:
            q, pts, _ = CN.calcular(c, CC.comprimento(m, f), par.get("cn_par") or {})
            if q:
                out.append(("dist", f, vec.copy(), (0.0, CC.comprimento(m, f), s * q, s * q)))
            out += [("pontual", f, s * vec, float(x), P * 1e3) for P, x in pts]
        return out
    base = par_base(par)
    md = modo(par)
    if tipo == "dist":
        tr = CC.trechos(m, sel, base)
        for f in sel:
            a, b, qa, qb = tr[f]
            if md == "eixo" and not eh_local(par.get("direcao", "Gravity")):
                vec, s = _dist_eixo(par.get("direcao", "Gravity"))
                out.append(("dist", f, vec, (a, b, s * qa, s * qb)))
                continue
            out += [("dist", f, vec, (a, b, k * qa, k * qb)) for vec, k in direcoes_barra(m, f, par)]
        return out
    ps = CC.pontos(m, sel, base)
    for f in sel:
        x, P = ps[f]
        if md == "eixo" and not eh_local(par.get("direcao", "Gravity")):
            out.append(("pontual", f, CC.vetor(par.get("direcao", "Gravity")), x, P * 1e3))
            continue
        out += [("pontual", f, vec, x, k * P * 1e3) for vec, k in direcoes_barra(m, f, par)]
    return out


def texto_vetor(v) -> str:
    """"(0; −1; 0)" — direção que o modo plano/local dá, para o painel mostrar."""
    return "(" + "; ".join(f"{x:.3g}".replace("-", "−").replace(".", ",") for x in np.round(v, 3) + 0.0) + ")"
