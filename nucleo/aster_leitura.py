"""Leitura dos resultados do Code_Aster (tabelas do IMPR_TABLE) para o Resultados do OpenFriM, e a numeração da
malha com rótulas (nó duplicado) que a escrita (motor_code_aster) e a leitura compartilham."""
from __future__ import annotations

import numpy as np

from .modelo import Modelo, Resultados
from . import solver_lote as SL

TIPO = {"1a": "1a-elastica", "2a": "2a-elastica", "flamb": "flambagem-elastica"}
DDL = ("DX", "DY", "DZ", "DRX", "DRY", "DRZ")
ESF = ("N", "VY", "VZ", "MT", "MFY", "MFZ")


def _ligacoes(mod: Modelo):
    """[(barra, ponta 'i'/'j', nó original, nó novo, kz liberado, ky liberado)] — nós novos numerados após os da malha."""
    novo = len(mod.nos)
    out = []
    for b in mod.barras:
        for ponta, lig, no in (("i", b.lig_i, b.ni), ("j", b.lig_j, b.nj)):
            rz, ry = lig.kz == 0, lig.ky == 0
            if rz or ry:
                novo += 1
                out.append((b, ponta, no, novo, rz, ry))
    return out




def nos_malha(mod: Modelo) -> dict[int, tuple[int, int]]:
    """{barra: (nó i, nó j) na malha do Code_Aster} — com rótula a ponta usa o nó duplicado."""
    troca = {(b.id, p): n for b, p, _, n, _, _ in _ligacoes(mod)}
    return {b.id: (troca.get((b.id, "i"), b.ni), troca.get((b.id, "j"), b.nj)) for b in mod.barras}




def ler_tabela(texto: str) -> list[dict]:
    """IMPR_TABLE FORMAT='TABLEAU': linhas '#' = título; 1ª linha útil = nomes das colunas; '-' = vazio."""
    linhas = [ln for ln in texto.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not linhas:
        return []
    cab = linhas[0].split()
    out = []
    for ln in linhas[1:]:
        v = ln.split()
        if len(v) != len(cab) or v == cab:
            continue
        out.append({k: _valor(x) for k, x in zip(cab, v)})
    return out


def _valor(x: str):
    if x == "-":
        return None
    try:
        return float(x.replace("D", "E"))
    except ValueError:
        return x


def _no(v) -> int:
    """'N12' (nome da malha) ou 12 (número, versões que não guardam nomes) → nº do nó."""
    return int(str(v).lstrip("Nn").split(".")[0])


def resultados(mod: Modelo, analise: str, txt: dict[str, str]) -> Resultados:
    n = len(mod.nos)
    d, R = np.zeros((n, 6)), np.zeros((n, 6))
    for lin in ler_tabela(txt["desl"]):
        i = _no(lin["NOEUD"])
        if i <= n:
            d[i - 1] = [lin.get(k) or 0.0 for k in DDL]
    origem = {novo: o for _, _, o, novo, _, _ in _ligacoes(mod)}
    for lin in ler_tabela(txt["reac"]):
        i = _no(lin["NOEUD"])
        i = origem.get(i, i)                   # apoio com barra rotulada: parte da reação fica no nó duplicado
        if i <= n and any(mod.nos[i - 1].restricao):  # só as direções presas: nas livres o REAC_NODA é resíduo
            R[i - 1] += [(lin.get(k) or 0.0) * r for k, r in zip(DDL, mod.nos[i - 1].restricao)]  # (−KG·d no P-Δ)
    esf = np.zeros((len(mod.barras), 12))
    idx = {b.id: e for e, b in enumerate(mod.barras)}
    pontas = nos_malha(mod)
    for lin in ler_tabela(txt["esf"]):
        e = idx.get(_no(str(lin["MAILLE"]).lstrip("Ee")))
        if e is None:
            continue
        ponta = 0 if _no(lin["NOEUD"]) == pontas[mod.barras[e].id][0] else 1
        sinal = -1.0 if ponta == 0 else 1.0
        esf[e, 6 * ponta:6 * ponta + 6] = [sinal * (lin.get(k) or 0.0) for k in ESF]
    if analise == "2a":
        _parcela_kg(mod, d, R, esf)
    r = Resultados(tipo=TIPO[analise], fator_carga=1.0, desloc=d, reacoes=R, esforcos=esf)
    if analise == "flamb":
        r.modos = _modos(mod, txt)
        if not r.modos:
            raise RuntimeError("Code_Aster: nenhum modo de flambagem com fator positivo")
        r.fator_carga = r.modos[0][0]
    return r


def _modos(mod: Modelo, txt: dict) -> list[tuple[float, np.ndarray]]:
    """CHAR_CRIT do Code_Aster (MODE_FLAMB) já é o fator de carga crítica: positivo = a carga como está aplicada
    (negativo = carga invertida; fica de fora). Conferido com o solver interno em 14/dez (11,57 × 11,63)."""
    crit = [lin["CHAR_CRIT"] for lin in ler_tabela(txt["crit"]) if isinstance(lin.get("CHAR_CRIT"), float)]
    formas: dict[int, np.ndarray] = {}
    n = len(mod.nos)
    for lin in ler_tabela(txt["modos"]):
        k = int(lin["NUME_ORDRE"])
        i = _no(lin["NOEUD"])
        if i <= n:
            formas.setdefault(k, np.zeros((n, 6)))[i - 1] = [lin.get(c) or 0.0 for c in DDL]
    modos = []
    for k, cc in enumerate(crit, 1):
        lam = cc
        if lam > 0 and k in formas:
            f = formas[k]
            modos.append((float(lam), f / (np.abs(f[:, :3]).max() or 1.0)))
    return sorted(modos, key=lambda m: m[0])


def _parcela_kg(mod: Modelo, d: np.ndarray, R: np.ndarray, esf: np.ndarray):
    """2ª ordem P-Δ: o Code_Aster resolve (KE + KG(N)) d = F, mas os esforços que ele calcula do d são só KE·d + carga;
    soma KG(N)·d nas pontas e nas reações, como o solver interno (esforço = (k + kg)·d + f; rótula = kg condensada)."""
    if not mod.barras:
        return
    est = SL.estrutura(mod)                      # lote: a montagem densa pedia K e KG cheias (dezenas de GiB)
    dd = d.reshape(-1)
    preso = np.array([r for no in mod.nos for r in no.restricao], bool).reshape(-1)
    from .flambagem_esparsa import normais       # N médio das pontas, o mesmo do P-Δ do interno (SAP2000)
    g = np.einsum("mij,mj->mi", est.kg(normais(esf), cortante=False), SL.para_local(est.R, dd[est.dofs]))
    esf += g
    Rf = R.reshape(-1)
    Rf += np.bincount(est.dofs.ravel(), SL.para_global(est.R, g).ravel(), minlength=len(Rf)) * preso
