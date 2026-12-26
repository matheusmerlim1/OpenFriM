"""Apoio elástico das sapatas com molas (joint springs do SAP2000) na malha de análise.

montar_mastan chama aplicar(): no nó de cada sapata com molas os GDL que viram mola (U3 sempre; R1, R2 se estavam
presos — nucleo/sapatas_s2k._gdl_molas) ficam livres e entram em mod.molas = [(nó, GDL da malha, k)]. Malha: X = U1,
Y = U3, Z = −U2 (GDL 1 = U3, 3 = R1, 5 = R2). O solver interno soma k na diagonal da rigidez (solver._vinculos,
solver_montagem._montar_esparsa, solver_lote.Estrutura._esparsa); o OpenSees liga o nó a um nó auxiliar fixo por um
zeroLength (linhas_opensees); PyNite e Code_Aster passam para o solver interno (opensees_cisalhamento.motor_para).
A reação da mola (−k·d) é posta na tabela de reações (saida_sap.tabela_reacoes, reacao()) — igual em todo motor."""
from __future__ import annotations

SAP_PARA_MALHA = {2: 1, 3: 3, 4: 5}       # U3, R1, R2 → GDL da malha
BASE = 20_000_000                         # numeração dos nós/elementos/materiais auxiliares no OpenSees


def aplicar(m, mod, mapa: dict) -> None:
    from nucleo.sapatas import molas, sapatas
    from nucleo.sapatas_s2k import _gdl_molas
    mod.molas = []
    mapa["molas"] = {}
    for j in sapatas(m):
        k = molas(m, j)
        if k is None or j not in mapa["juntas"]:
            continue
        n = mapa["juntas"][j]
        no = mod.nos[n - 1]
        r = list(no.restricao)
        for g_sap, kk in zip((2, 3, 4), k):
            if not _gdl_molas(m, j)[g_sap]:
                continue
            g = SAP_PARA_MALHA[g_sap]
            r[g] = False
            mod.molas.append((n, g, float(kk)))
            mapa["molas"].setdefault(n, []).append((g, float(kk)))
        no.restricao = tuple(r)


def somar_denso(mod, K) -> None:
    for n, g, k in getattr(mod, "molas", None) or []:
        i = 6 * (n - 1) + g
        K[i, i] += k


def triplas(mod) -> tuple[list, list, list]:
    """(linhas, colunas, valores) das molas para somar numa matriz esparsa."""
    ms = getattr(mod, "molas", None) or []
    ids = [6 * (n - 1) + g for n, g, _ in ms]
    return ids, ids, [k for _, _, k in ms]


def chave(mod) -> str:
    return repr(getattr(mod, "molas", None) or [])


def reacao(mapa: dict, n: int, R, d):
    """Reação no nó n (malha) com a força das molas: R[g] = −k·(d[g] − δ[g]), δ = recalque imposto pela mola
    (erros-16, molas_no.recalque_pela_mola; 0 sem recalque)."""
    ms = (mapa or {}).get("molas", {}).get(n)
    if not ms:
        return R
    R = R.copy()
    dl = (mapa.get("recalque_molas") or {}).get(n)
    for g, k in ms:
        R[g] = -k * d[g] if not dl or g not in dl else -k * (d[g] - dl[g])
    return R


def linhas_opensees(mod, num) -> list[str]:
    """Nó auxiliar fixo no mesmo ponto + zeroLength com as molas (eixos globais da malha)."""
    out = []
    por: dict = {}
    for n, g, k in getattr(mod, "molas", None) or []:
        por.setdefault(n, []).append((g, k))
    for i, (n, gk) in enumerate(sorted(por.items()), start=1):
        no = mod.nos[n - 1]
        aux, el = BASE + i, BASE + i
        out += [f"node {aux} {num(no.x)} {num(no.y)} {num(no.z)}", f"fix {aux} 1 1 1 1 1 1"]
        mats = []
        for t, (g, k) in enumerate(gk):
            mats.append(BASE + 10 * i + t)
            out.append(f"uniaxialMaterial Elastic {mats[-1]} {num(k)}")
        out.append(f"element zeroLength {el} {aux} {n} -mat {' '.join(map(str, mats))} "
                   f"-dir {' '.join(str(g + 1) for g, _ in gk)}")
    return out
