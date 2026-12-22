"""Guarda-corpo "só como peso" (nucleo/guarda_corpo.py, gc_analise = "peso"): como o usuário faz no SAP2000 para
plataformas — o guarda-corpo não entra como estrutura, só o peso dele. Nenhuma barra é criada: o peso dos perfis que
seriam gerados (γ do material × área × comprimento de cada poste, corrimão, travessa e rodapé) dividido pelo
comprimento da linha do piso vira carga distribuída uniforme (N/mm = kN/m, gravidade) nas barras que estão sob a
linha, no padrão de peso próprio (DEAD ou o 1º com peso próprio). Sem barra sob a linha, o peso vai dividido igual
para os nós que estão nela; sem nó também, é erro (a feature continua como estava).

A feature guarda o que pôs (gc_padrao, gc_w = valor aplicado, gc_cargas = "b:barra;…" ou "n:nó;…") para tirar
ao refazer, apagar ou passar para "como estrutura" (gancho antes_de_remover do trelica3d)."""
from __future__ import annotations

import numpy as np

from nucleo import guarda_corpo as GC

GAMA_ACO = 7.849e-5                          # N/mm³ (o mesmo do aço da biblioteca)


def _gama(m, s: dict) -> float:
    return float(m.materiais.get(s.get("Material"), {}).get("gama", 0.0) or 0.0) or GAMA_ACO


def peso_total(m, t: dict, segs: list) -> float:
    """Peso (N) dos perfis do guarda-corpo, sem criar nada no modelo (seções do modelo/catálogo/paramétricas)."""
    from nucleo.trelica_perfis import secao_dict
    mat = t.get("material") or None
    cache: dict = {}
    W = 0.0
    for a, b, papel in segs:
        nome = str(t.get(f"p_{papel}", GC.PADRAO.get(f"p_{papel}", "")))
        if nome not in cache:
            s = secao_dict(m, nome, mat)
            cache[nome] = _gama(m, s) * float(s.get("Area", 0.0) or 0.0)
        W += cache[nome] * float(np.linalg.norm(np.asarray(b, float) - np.asarray(a, float)))
    return W


def padrao_peso(m) -> str:
    """Padrão do peso próprio: DEAD, senão o 1º com peso próprio; nenhum: cria DEAD."""
    if "DEAD" in m.padroes:
        return "DEAD"
    p = next((n for n, x in m.padroes.items() if x.peso_proprio), None)
    if p is None:
        from nucleo.sap.modelo_sap import Padrao
        m.padroes["DEAD"] = Padrao("DEAD", 1.0)
        p = "DEAD"
    return p


def trechos_sob_linha(m, linhas: list, fora=()) -> list[tuple[int, float, float]]:
    """(barra, a, b) — trecho de cada barra do modelo que fica sobre a linha (colinear, a ≤ 1 mm), em mm a partir do
    nó I da barra; ligações (abraçadeiras, links curtos) e as barras de `fora` não contam."""
    from nucleo.ligar_tubos import eh_ligacao
    fora = set(fora)
    fs = [f for f in m.barras if f not in fora and not eh_ligacao(m, f)]
    if not fs:
        return []
    I = np.array([m.juntas[m.barras[f]["i"]] for f in fs], float)
    J = np.array([m.juntas[m.barras[f]["j"]] for f in fs], float)
    out: dict = {}
    for pts, fechada in linhas:
        for p, q in GC.trechos([np.asarray(x, float) for x in pts], fechada):
            L = float(np.linalg.norm(q - p))
            if L < GC.TOL:
                continue
            u = (q - p) / L
            si, sj = (I - p) @ u, (J - p) @ u
            di = np.linalg.norm(np.cross(I - p, u), axis=1)
            dj = np.linalg.norm(np.cross(J - p, u), axis=1)
            for k in np.nonzero((di <= GC.TOL) & (dj <= GC.TOL))[0]:
                lo, hi = max(min(si[k], sj[k]), 0.0), min(max(si[k], sj[k]), L)
                if hi - lo <= GC.TOL:
                    continue
                Lb = abs(sj[k] - si[k])
                a, b = sorted((abs(lo - si[k]), abs(hi - si[k])))   # distâncias a partir do nó I
                f = fs[int(k)]
                a0, b0 = out.get(f, (a, b))
                out[f] = (min(a, a0), min(max(b, b0), Lb))
    return [(f, a, b) for f, (a, b) in out.items()]


def nos_na_linha(m, linhas: list) -> list[int]:
    out = []
    for pts, fechada in linhas:
        for p, q in GC.trechos([np.asarray(x, float) for x in pts], fechada):
            L = float(np.linalg.norm(q - p))
            u = (q - p) / max(L, 1e-9)
            for j, c in m.juntas.items():
                d = np.asarray(c, float) - p
                s = float(d @ u)
                if -GC.TOL <= s <= L + GC.TOL and float(np.linalg.norm(d - s * u)) <= GC.TOL and j not in out:
                    out.append(j)
    return out


def aplicar(m, t: dict, segs: list, linhas: list, remover) -> list[int]:
    """Gera "só como peso": calcula e confere tudo (erro antes de mexer), tira as barras/cargas anteriores
    (remover = trelica3d.remover_barras) e põe a carga. Devolve [] (nenhuma barra)."""
    from nucleo.edicao.links_cargas import carga_distribuida, carga_nodal
    W = peso_total(m, t, segs)
    Ll = GC.comprimento(linhas)
    if Ll <= 0:
        raise ValueError("linha do guarda-corpo sem comprimento")
    tr = trechos_sob_linha(m, linhas, fora=t.get("barras", []))
    nos = [] if tr else nos_na_linha(m, linhas)
    if not tr and not nos:
        raise ValueError("só como peso: não há barra nem nó sob a linha para receber o peso do guarda-corpo")
    remover(m, t)
    p = padrao_peso(m)
    if tr:
        w = W / Ll
        for f, a, b in tr:
            carga_distribuida(m, p, f, "Gravity", w, a=a, b=b)
        coberto = sum(b - a for _, a, b in tr)
        if coberto < Ll - 10.0:
            t["_aviso"] = (f"{(Ll - coberto) / 1000:.2f} m da linha sem barra embaixo — o peso desse trecho não "
                           "entrou").replace(".", ",")
        ids = [f"b:{f}" for f, _, _ in tr]
    else:
        w = W / len(nos)
        for j in nos:
            carga_nodal(m, p, j, (0.0, 0.0, -w, 0.0, 0.0, 0.0))
        ids = [f"n:{j}" for j in nos]
    t.update(gc_w=float(w), gc_padrao=p, gc_cargas=";".join(ids), gc_peso=float(W))
    t["barras"] = []
    return []


def _igual(x: float, y: float) -> bool:
    return abs(float(x) - float(y)) <= 1e-9 * max(1.0, abs(float(y)))


def tirar(m, t: dict) -> int:
    """Tira as cargas que a feature pôs no modo "só peso" (gancho antes de remover/refazer). Devolve quantas."""
    ids = [x for x in str(t.get("gc_cargas", "") or "").split(";") if ":" in x]
    pad = m.padroes.get(str(t.get("gc_padrao", "") or ""))
    w = float(t.get("gc_w", 0.0) or 0.0)
    n = 0
    if ids and pad is not None and w:
        bs = {int(x[2:]) for x in ids if x.startswith("b:")}
        ns = {int(x[2:]) for x in ids if x.startswith("n:")}
        antes = len(pad.barras) + len(pad.nos)
        pad.barras = [c for c in pad.barras if not (c.barra in bs and float(np.asarray(c.direcao)[2]) < 0 and
                                                    all(_igual(q, w) and _igual(r, w) for _, _, q, r in c.trechos))]
        pad.nos = [(j, F) for j, F in pad.nos if not (j in ns and _igual(-float(F[2]), w))]
        n = antes - len(pad.barras) - len(pad.nos)
    t.update(gc_w=0.0, gc_padrao="", gc_cargas="")
    return n
