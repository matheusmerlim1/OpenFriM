"""B1/B2 sobrescritos no dimensionamento AISC 360 do SAP2000 (OVERWRITES B1Major/B1Minor/B2Major/B2Minor) — erros-31.

Antes eram só aviso: o programa verificava com os esforços da análise (B1 = B2 = 1, análise direta) e as razões
saíam diferentes das do SAP2000. O SAP2000 26 separa os esforços da combinação pelo DesignType dos padrões (medido
em testes/bateria_sap_erros31, VARIANTES_B, barras isoladas com um padrão de cada tipo):

- nt (sem translação): Dead, Super Dead, Live, Reduce Live, Roof Live, Snow; lt: todos os outros (Wind, Quake, Wave,
  Temperature, Notional, Pattern Live, Braking, Other…);
- Mr = B1·Mnt + B2·Mlt em cada eixo (B1Major/B2Major no M3, B1Minor/B2Minor no M2) — eq. A-8-1;
- Pr = Pnt + B2·Plt com B2 = o maior de B2Major e B2Minor (eq. A-8-2; B2Major 1,2 + B2Minor 1,5 → P × 1,5);
- o B1 só entra com compressão (Pr < 0): viga com Pr = 0 ou tracionada fica com B1 = 1 (o SAP2000 mostra 1,0).

A parcela nt sai da 1ª ordem de cada padrão nt (superposição, como a sobrecarga alternada: sobrecarga_alternada.
unitarios). Só na análise de 1ª ordem e em combinações lineares (combinação que não expande em padrões — envoltória,
caso não linear — fica com os esforços da análise e aviso no resultado)."""
from __future__ import annotations

import copy

import numpy as np

NT = ("dead", "super dead", "superdead", "live", "reduce live", "roof live", "snow")
CAMPOS = ("B1Major", "B1Minor", "B2Major", "B2Minor")
AVISO = ("B1/B2 sobrescritos no SAP2000: aplicados só na 1ª ordem com combinações lineares — nesta verificação a "
         "razão é a dos esforços da análise (B1 = B2 = 1)")


def de_barras(sap, norma: str) -> dict:
    """{barra: (B1Major, B1Minor, B2Major, B2Minor)} das barras com algum deles sobrescrito (1,0 = não sobrescrito)."""
    from .sobrescritas import da_barra
    if not str(norma).startswith("AISC 360") or not getattr(sap, "sobrescritas_aco", None):
        return {}
    out = {}
    for f in sap.barras:
        ow = da_barra(sap, norma, f)
        if any(k in ow for k in CAMPOS):
            out[f] = tuple(float(ow.get(k) or 1.0) for k in CAMPOS)
    return out


def parcela_nt(sap, combo: str) -> list | None:
    """[(padrão nt, fator)] da combinação; None se ela não expande em padrões (não linear / envoltória)."""
    from ..sap.modelo_sap import expandir
    try:
        pares = expandir(sap, combo)
    except ValueError:
        return None
    from ..edicao.links_cargas import tipo_padrao
    return [(p, f) for p, f in pares if f and p in sap.padroes and tipo_padrao(sap.padroes[p]).lower() in NT]


def _soma(cd, f, nt: list, unit: dict) -> tuple:
    """(Pnt, M2nt, M3nt) nas estações da barra f da combinação cd (N, N·mm)."""
    k, j = int(cd.ini[cd.pos[f]]), int(cd.fim[cd.pos[f]])
    x = np.asarray(cd.xs[k:j], float)
    out = [np.zeros(j - k) for _ in range(3)]
    for p, fp in nt:
        u = unit[p]
        s = u.pos.get(f)
        if s is None:
            continue
        ku, ju = int(u.ini[s]), int(u.fim[s])
        xu = np.asarray(u.xs[ku:ju], float)
        mesmas = len(xu) == len(x) and np.allclose(xu, x, rtol=1e-5, atol=1e-8)
        for o, col in zip(out, (u.P, u.M2, u.M3)):
            v = col[ku:ju]
            o += fp * (v if mesmas else np.interp(x, xu, v))
    return tuple(out)


def aplicar(proj, dados: list, norma: str, motor: str, analise: str) -> tuple[list, set]:
    """(dados com P, M2 e M3 das barras com B1/B2 sobrescritos trocados pelos de A-8-1/A-8-2, barras com aviso)."""
    bs = de_barras(proj.sap, norma)
    if not bs:
        return dados, set()
    com = set().union(*(cd.pos for cd in dados)) if dados else set()
    alvo = set(bs) & com
    if analise != "1a":
        return dados, alvo
    nts = {cd.nome: parcela_nt(proj.sap, cd.nome) for cd in dados}
    padroes = sorted({p for v in nts.values() if v for p, _ in v})
    unit = {}
    if padroes:
        from .sobrecarga_alternada import unitarios
        unit = unitarios(proj, padroes, motor, next(c for c, v in nts.items() if v))
    out, aviso = [], set()
    for cd in dados:
        fs = [f for f in cd.pos if f in bs]
        if not fs:
            out.append(cd)
            continue
        if nts[cd.nome] is None:
            aviso.update(fs)
            out.append(cd)
            continue
        novo = copy.copy(cd)
        novo.P, novo.M2, novo.M3, novo._mh, novo._ext = cd.P.copy(), cd.M2.copy(), cd.M3.copy(), None, None
        for f in fs:
            b1M, b1m, b2M, b2m = bs[f]
            k, j = int(cd.ini[cd.pos[f]]), int(cd.fim[cd.pos[f]])
            Pnt, M2nt, M3nt = _soma(cd, f, nts[cd.nome], unit)
            P = Pnt + max(b2M, b2m) * (cd.P[k:j] - Pnt)
            comp = P < 0
            novo.P[k:j] = P
            novo.M3[k:j] = np.where(comp, b1M, 1.0) * M3nt + b2M * (cd.M3[k:j] - M3nt)
            novo.M2[k:j] = np.where(comp, b1m, 1.0) * M2nt + b2m * (cd.M2[k:j] - M2nt)
        out.append(novo)
    return out, aviso


def avisar(res: dict, sem_b12: set) -> None:
    """Aviso nas barras com B1/B2 sobrescritos que não puderam ser aplicados (2ª ordem / combinação não linear)."""
    for f in sem_b12 & set(res):
        res[f]["aviso"] = "; ".join(x for x in (res[f].get("aviso"), AVISO) if x)
