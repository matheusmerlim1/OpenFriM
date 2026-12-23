"""Leitura e guarda dos resultados do OpenSees (saiu de nucleo/opensees.py, que passava de 400 linhas — rodada 9 de
organização): passos gravados (_tem_passo/_ler: binário de nucleo.opensees_saida ou texto), modos de flambagem
(_flambagem: K0 e KT do printA), carga limite pelo critério dos 20 % (fator_limite) e .npz de uma rodada
(salvar/carregar). nucleo.opensees reexporta todos os nomes."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .modelo import Modelo, Resultados
from . import opensees_cisalhamento as CC, opensees_saida as OS


def _tem_passo(arq: Path) -> bool:
    """A saída (binária da 1ª/2ª ordem ou texto) tem ao menos um passo gravado."""
    if OS.tem(arq):
        return True
    if not Path(arq).exists():
        return False
    with open(arq, encoding="utf-8", errors="replace") as fh:
        return fh.read(4096).lstrip().startswith("PASSO")


def _ler(arq: Path, mod: Modelo, tipo: str) -> list[Resultados]:
    if OS.tem(arq):
        return OS.ler(arq, mod, tipo)
    # lido linha a linha: a inelástica grava ~0,5 GB de texto (C7 do caso de validação); read_text() estourava o
    # teto de RAM de 1/6 (MemoryError, 08/dez)
    idx_no = {n.id: k for k, n in enumerate(mod.nos)}
    acop = CC.acoplados(mod, tipo)
    idx_el = {b.id: k for k, b in enumerate(mod.barras)} | {CC.BASE + b.id: len(mod.barras) + x
                                                            for x, (b, _, _) in enumerate(acop)}
    res, atual = [], None
    fh = open(arq, encoding="utf-8", errors="replace")
    for linha in fh:
        p = linha.split()
        if not p:
            continue
        if p[0] == "PASSO":
            atual = Resultados(tipo=tipo, fator_carga=float(p[1]), desloc=np.zeros((len(mod.nos), 6)),
                               reacoes=np.zeros((len(mod.nos), 6)), esforcos=np.zeros((len(idx_el), 12)))
            res.append(atual)
        elif p[0] == "N":
            v = [float(x) for x in p[2:]]
            atual.desloc[idx_no[int(p[1])]] = v[:6]
            atual.reacoes[idx_no[int(p[1])]] = v[6:12]
        elif p[0] == "E":
            atual.esforcos[idx_el[int(p[1])]] = [float(x) for x in p[2:14]]
        elif p[0] == "P" and len(p) >= 7:
            # forceBeamColumn plasticDeformation = [εp, θz_i, θz_j, θy_i, θy_j, (θx)] → rótula onde |θp| > 1e-4 rad
            v = [abs(float(x)) for x in p[2:]]
            if atual.escoou is None:
                atual.escoou = np.zeros((len(mod.barras), 2), bool)
            atual.escoou[idx_el[int(p[1])]] = [max(v[1], v[3]) > 1e-4, max(v[2], v[4]) > 1e-4]
    fh.close()
    for r in res:
        OS.transferir_vinculos(r.reacoes, mod)
        r.reacoes[[not any(n.restricao) for n in mod.nos]] = 0.0
        r.esforcos = CC.juntar(r.esforcos, mod, acop)
    return res


def _flambagem(arq: Path, mod: Modelo, nmodos: int = 5) -> list[tuple[float, np.ndarray]]:
    import scipy.linalg as sl
    K0 = KT = None
    dofs = {}
    for linha in arq.read_text().splitlines():
        p = linha.split()
        if p[0] in ("K0", "KT"):
            v = np.array([float(x) for x in p[1:]])
            n = int(round(math.sqrt(len(v))))
            if p[0] == "K0":
                K0 = v.reshape(n, n)
            else:
                KT = v.reshape(n, n)
        elif p[0] == "D":
            dofs[int(p[1])] = [int(x) for x in p[2:]]
    Kg = KT - K0
    K0 = (K0 + K0.T) / 2
    Kg = (Kg + Kg.T) / 2
    mu, phi = sl.eigh(-Kg, K0)                  # −Kg φ = μ K0 φ → λ = 1/μ (μ > 0)
    ordem = [k for k in np.argsort(-mu) if mu[k] > 1e-12][:nmodos]
    idx_no = {n.id: k for k, n in enumerate(mod.nos)}
    modos = []
    for k in ordem:
        d = np.zeros((len(mod.nos), 6))
        for nid, eqs in dofs.items():
            for g, e in enumerate(eqs):
                if e >= 0:
                    d[idx_no[nid], g] = phi[e, k]
        d /= np.abs(d[:, :3]).max() or 1.0
        modos.append((1.0 / mu[k], d))
    return modos


def fator_limite(fatores, desloc_max, perda: float = 0.20) -> float:
    """Carga limite pelo mesmo critério nos dois programas: primeiro fator em que a rigidez tangente da curva
    fator × deslocamento máximo cai abaixo de `perda` (20 %) da rigidez inicial (1º joelho da curva). 5 % e 10 %
    ficavam em cima da inclinação pós-escoamento (C4/S2 do caso de validação: um programa marcava o joelho e o outro
    não → +86 %/+144 %); com 20 % os 11 pares OpenSees × MASTAN2 ficam entre +1 % e +13 % (08/dez). Sem queda →
    último fator atingido."""
    f, d = np.asarray(fatores, float), np.asarray(desloc_max, float)
    if len(f) < 3:
        return float(f[-1])
    k0 = f[1] / d[1] if d[1] else np.inf
    for i in range(1, len(f) - 1):
        j = min(i + 5, len(f) - 1)                       # tangente média em 5 passos (evita ruído de 1 passo) E
        # tangente do 1º passo da janela (senão a janela que atravessa o joelho marca o limite cedo demais)
        if (d[j] > d[i] and (f[j] - f[i]) / (d[j] - d[i]) < perda * k0
                and d[i + 1] > d[i] and (f[i + 1] - f[i]) / (d[i + 1] - d[i]) < perda * k0):
            return float(f[i])
    return float(f[-1])


def salvar(res: list[Resultados], arq: Path):
    """Resultados de uma rodada → .npz (passos empilhados; modos de flambagem se houver)."""
    d = {"fatores": np.array([r.fator_carga for r in res]), "tipo": np.array(res[-1].tipo),
         "desloc": np.stack([r.desloc for r in res]), "reacoes": np.stack([r.reacoes for r in res]),
         "esforcos": np.stack([r.esforcos for r in res])}
    if res[-1].escoou is not None:
        d["escoou"] = np.stack([r.escoou if r.escoou is not None else np.zeros_like(res[-1].escoou) for r in res])
    if getattr(res[-1], "modos", None):
        d["lambdas"] = np.array([lam for lam, _ in res[-1].modos])
        d["modos"] = np.stack([phi for _, phi in res[-1].modos])
    np.savez_compressed(arq, **d)


def carregar(arq: Path) -> list[Resultados]:
    # cada z["x"] DESCOMPRIME o arquivo inteiro: ler uma vez só (por passo eram 1000+ cópias → 19 GB, 08/dez)
    with np.load(arq) as z:
        a = {k: z[k] for k in z.files}
    res = []
    esc = a.get("escoou")
    for k in range(len(a["fatores"])):
        res.append(Resultados(tipo=str(a["tipo"]), fator_carga=float(a["fatores"][k]), desloc=a["desloc"][k],
                              reacoes=a["reacoes"][k], esforcos=a["esforcos"][k],
                              escoou=esc[k] if esc is not None else None))
    if "lambdas" in a:
        res[-1].modos = list(zip(a["lambdas"].tolist(), a["modos"]))
    return res
