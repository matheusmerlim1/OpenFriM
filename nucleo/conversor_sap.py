"""Modelo do SAP2000 (.$2k) → modelo do MASTAN2 (um por combinação).

O MASTAN2 tem UM carregamento por modelo, só carga uniforme por barra (eixos locais) e não tem ponto de inserção.
Por isso, para cada combinação do SAP2000:
- cada barra é subdividida (trechos ≤ `trecho_max` e nos pontos de mudança de carga); cada trecho recebe a carga
  média do trecho (resultante exata) nos eixos locais;
- cargas de área 'Uniform to Frame — Two way' viram cargas triangulares/trapezoidais nas barras das bordas (linhas a 45°);
  borda sem barra: parcela vai para os nós de canto ('canto') ou é redistribuída às bordas com barra ('redistribui');
- ponto de inserção (cardinal point ≠ centroide) → barra rígida do nó até o centroide da seção;
- rótulas (M2/M3) → ligação rotulada na ponta do trecho;
- peso próprio (SelfWtMult) = γ·A ao longo de −Z;
- Direct Analysis (AISC 360) opcional: E' = 0,8 E e ν' tal que G não muda (SAP reduz só EA e EI; τb = 1).
Coordenadas: MASTAN2 usa Y vertical → (Xm, Ym, Zm) = (Xs, Zs, −Ys).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .leitor_s2k import ler_tabelas
from .modelo import Barra, Ligacao, Material, Modelo, No, Secao

SAP_PARA_MASTAN = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])
GRAVIDADE = np.array([0.0, 0.0, -1.0])
SINAL_ABAS_U = 1.0   # abas do U para +3 (dorso em −3): conferido contra as reações do SAP2000 (WK-00269)
DIRECOES = {"Gravity": GRAVIDADE, "X": np.array([1.0, 0, 0]), "Y": np.array([0, 1.0, 0]), "Z": np.array([0, 0, 1.0])}


def _sim(v) -> bool:
    return str(v).strip().lower() == "yes"


@dataclass
class CargaBarra:
    barra: int
    direcao: np.ndarray            # unitário, eixos globais SAP
    trechos: list                  # [(a, b, qa, qb)] distâncias absolutas a partir do nó I (força/comprimento)


@dataclass
class Padrao:
    nome: str
    peso_proprio: float = 0.0
    nos: list = field(default_factory=list)        # [(junta, np.array(6))]
    barras: list = field(default_factory=list)     # [CargaBarra]


@dataclass
class ModeloSAP:
    juntas: dict
    restricoes: dict
    barras: dict
    secoes: dict
    materiais: dict
    padroes: dict
    combos: dict
    grupos: dict
    preferencias_aco: dict
    arquivo: str = ""
    verificacao: dict = field(default_factory=dict)   # norma escolhida na interface (tabela própria no .$2k)
    esboco: dict = field(default_factory=lambda: {"planos": [], "linhas": []})   # nucleo/esboco.py

    def local2(self, f: int) -> np.ndarray:
        """Eixo local 2 do SAP2000 (sem ângulo de eixos locais): vertical → +X; demais → projeção de +Z."""
        b = self.barras[f]
        x1 = (self.juntas[b["j"]] - self.juntas[b["i"]])
        x1 = x1 / np.linalg.norm(x1)
        if abs(x1[2]) > 1 - 1e-6:
            return np.array([1.0, 0, 0])
        z = np.array([0, 0, 1.0])
        p = z - (z @ x1) * x1
        return p / np.linalg.norm(p)


def ler_sap(caminho: str | Path, distribuicao_borda_livre: str = "canto") -> ModeloSAP:
    T = ler_tabelas(caminho)
    juntas = {int(r["Joint"]): np.array([r["XorR"], r["Y"], r["Z"]], float) for r in T["JOINT COORDINATES"]}
    restr = {int(r["Joint"]): tuple(_sim(r[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3"))
             for r in T.get("JOINT RESTRAINT ASSIGNMENTS", [])}
    secoes = {r["SectionName"]: r for r in T["FRAME SECTION PROPERTIES 01 - GENERAL"]}
    mats = {}
    for r in T["MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"]:
        mats[r["Material"]] = dict(E=r["E1"], nu=r.get("U12", 0.3), gama=r.get("UnitWeight", 0.0))
    for r in T.get("MATERIAL PROPERTIES 03A - STEEL DATA", []):
        mats[r["Material"]].update(Fy=r["Fy"], Fu=r["Fu"])
    barras = {}
    for r in T["CONNECTIVITY - FRAME"]:
        barras[int(r["Frame"])] = dict(i=int(r["JointI"]), j=int(r["JointJ"]), rel_i=(), rel_j=(), cardinal=10)
    for r in T["FRAME SECTION ASSIGNMENTS"]:
        barras[int(r["Frame"])]["secao"] = r["AnalSect"]
    for r in T.get("FRAME RELEASE ASSIGNMENTS 1 - GENERAL", []):
        b = barras[int(r["Frame"])]
        b["rel_i"] = tuple(k for k in ("PI", "V2I", "V3I", "TI", "M2I", "M3I") if _sim(r[k]))
        b["rel_j"] = tuple(k for k in ("PJ", "V2J", "V3J", "TJ", "M2J", "M3J") if _sim(r[k]))
    for r in T.get("FRAME INSERTION POINT ASSIGNMENTS", []):
        barras[int(r["Frame"])]["cardinal"] = int(float(str(r["CardinalPt"]).split()[0]))   # "8 (Top Center)" ou 8
        if not _sim(r.get("Transform", "Yes")):
            raise NotImplementedError("ponto de inserção sem 'Transform' não suportado")
    if T.get("FRAME LOCAL AXES ASSIGNMENTS 1 - TYPICAL"):
        raise NotImplementedError("ângulo de eixos locais ainda não suportado")
    grupos = {}
    for r in T.get("GROUPS 2 - ASSIGNMENTS", []):
        if r["ObjectType"] == "Frame":
            grupos.setdefault(r["GroupName"], []).append(int(r["ObjectLabel"]))

    padroes = {r["LoadPat"]: Padrao(r["LoadPat"], r.get("SelfWtMult", 0.0)) for r in T["LOAD PATTERN DEFINITIONS"]}
    for r in T.get("JOINT LOADS - FORCE", []):
        if r.get("CoordSys", "GLOBAL") != "GLOBAL":
            raise NotImplementedError("carga nodal em sistema local")
        padroes[r["LoadPat"]].nos.append((int(r["Joint"]), np.array([r[k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")], float)))
    for r in T.get("FRAME LOADS - DISTRIBUTED", []):
        if r["Type"] != "Force" or r.get("CoordSys", "GLOBAL") != "GLOBAL":
            raise NotImplementedError(f"carga distribuída {r['Type']}/{r.get('CoordSys')}")
        padroes[r["LoadPat"]].barras.append(CargaBarra(int(r["Frame"]), DIRECOES[r["Dir"]],
                                                       [(r["AbsDistA"], r["AbsDistB"], r["FOverLA"], r["FOverLB"])]))
    m = ModeloSAP(juntas, restr, barras, secoes, mats, padroes, {}, grupos,
                  (T.get("PREFERENCES - STEEL DESIGN - AISC 360-16") or [{}])[0], str(caminho))
    m.verificacao = dict((T.get("OPENSEES INTERFACE - VERIFICACAO") or [{}])[0])
    from .esboco import ler_s2k as _ler_esboco
    m.esboco = _ler_esboco(T)
    _cargas_de_area(m, T, distribuicao_borda_livre)

    combos = {}
    for r in T.get("COMBINATION DEFINITIONS", []):
        c = combos.setdefault(r["ComboName"], {"tipo": None, "aco": None, "casos": []})
        if "ComboType" in r:
            c["tipo"], c["aco"] = r["ComboType"], r.get("SteelDesign")
        c["casos"].append((r["CaseName"], float(r["ScaleFactor"])))
    m.combos = combos
    return m


def _barras_na_borda(m: ModeloSAP, pa: np.ndarray, pb: np.ndarray):
    """Barras colineares com a borda pa→pb: [(frame, s_ini, s_fim, sentido)] em coordenada s ao longo da borda."""
    L = np.linalg.norm(pb - pa)
    u = (pb - pa) / L
    res = []
    for f, b in m.barras.items():
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        for p in (xi, xj):
            if np.linalg.norm(np.cross(p - pa, u)) > 1e-3 * max(L, 1):
                break
        else:
            si, sj = (xi - pa) @ u, (xj - pa) @ u
            if max(si, sj) > 1e-6 and min(si, sj) < L - 1e-6:
                res.append((f, si, sj))
    return res, L


def _cargas_de_area(m: ModeloSAP, T: dict, modo: str):
    areas = {int(r["Area"]): [int(r[f"Joint{k}"]) for k in range(1, 5) if f"Joint{k}" in r] for r in T.get("CONNECTIVITY - AREA", [])}
    for r in T.get("AREA LOADS - UNIFORM TO FRAME", []):
        if r.get("DistType") != "Two way":
            raise NotImplementedError("carga de área One way")
        cantos = [m.juntas[j] for j in areas[int(r["Area"])]]
        if len(cantos) != 4:
            raise NotImplementedError("área não quadrilátera")
        lados = [np.linalg.norm(cantos[(k + 1) % 4] - cantos[k]) for k in range(4)]
        if abs(lados[0] - lados[2]) > 1e-3 * lados[0] or abs(lados[1] - lados[3]) > 1e-3 * lados[1]:
            raise NotImplementedError("área não retangular")
        h = min(lados) / 2                         # linhas de ruptura a 45°
        w = r["UnifLoad"]
        dirg = DIRECOES[r["Dir"]]
        pad = m.padroes[r["LoadPat"]]
        bordas = []
        for k in range(4):
            pa, pb = cantos[k], cantos[(k + 1) % 4]
            fr, L = _barras_na_borda(m, pa, pb)
            parcela = w * h * (L - h)               # integral de w·min(s, L−s, h)
            bordas.append((pa, pb, fr, L, parcela))
        com_barra = sum(b[4] for b in bordas if b[2])
        sem_barra = sum(b[4] for b in bordas if not b[2])
        for pa, pb, fr, L, parcela in bordas:
            if not fr:
                if modo == "canto":                 # metade para cada canto da borda
                    for p in (pa, pb):
                        j = next(j for j, x in m.juntas.items() if np.linalg.norm(x - p) < 1e-3)
                        pad.nos.append((j, np.r_[dirg * parcela / 2, 0, 0, 0]))
                continue
            fator = 1 + sem_barra / com_barra if modo == "redistribui" else 1.0
            # q(s) = w·min(s, L−s, h)·fator: pontos de quebra 0, h, L−h, L
            pts = sorted({0.0, min(h, L / 2), max(L - h, L / 2), L})
            q = lambda s: w * fator * min(s, L - s, h)
            for f, si, sj in fr:
                lo, hi = sorted((si, sj))
                corte = [lo] + [p for p in pts if lo < p < hi] + [hi]
                Lb = abs(sj - si)
                trechos = []
                for a, b in zip(corte[:-1], corte[1:]):
                    # posição ao longo da barra a partir do nó I
                    da, db = abs(a - si), abs(b - si)
                    trechos.append((min(da, db), max(da, db), q(a) if da <= db else q(b), q(b) if da <= db else q(a)))
                pad.barras.append(CargaBarra(f, dirg, trechos))


# ---------------------------------------------------------------- montagem do modelo do MASTAN2

def montar_mastan(m: ModeloSAP, combo: str, trecho_max: float = 500.0, dam: bool = False,
                  rigido_fator: float = 30.0, transladar: bool = True) -> tuple[Modelo, dict]:
    """Modelo do MASTAN2 (coordenadas MASTAN2) para uma combinação. Retorna (modelo, mapa) — mapa liga juntas/barras do
    SAP aos nós/elementos do MASTAN2."""
    casos = m.combos[combo]["casos"] if combo in m.combos else [(combo, 1.0)]
    mod = Modelo(titulo=f"{Path(m.arquivo).stem} — {combo}", unidades="N, mm")
    mapa = {"juntas": {}, "barras": {}, "ligacoes_rigidas": []}

    # materiais
    nomes_mat = list(m.materiais)
    for k, nm in enumerate(nomes_mat, start=1):
        d = m.materiais[nm]
        E, nu = d["E"], d["nu"]
        if dam:
            G = E / (2 * (1 + nu))
            E = 0.8 * E
            nu = E / (2 * G) - 1
        mod.materiais.append(Material(k, nm + (" (DAM)" if dam else ""), E, nu, d.get("Fy", 0.0), d.get("gama", 0.0)))
    mat_id = {nm: k for k, nm in enumerate(nomes_mat, start=1)}

    # seções
    sec_id = {}
    for nm, s in m.secoes.items():
        A, I33, I22, J = s["Area"], s["I33"], s["I22"], s["TorsConst"]
        d, bf, tf = s.get("t3", 0.0), s.get("t2", 0.0), s.get("tf", 0.0)
        cw = I22 * (d - tf) ** 2 / 4 if s.get("Shape") == "I/Wide Flange" else 0.0
        mod.secoes.append(Secao(len(mod.secoes) + 1, nm, A, I33, I22, J, cw, s.get("Z33", 0.0), s.get("Z22", 0.0),
                                s.get("AS2") or np.inf, s.get("AS3") or np.inf))
        sec_id[nm] = len(mod.secoes)
    maior = max(mod.secoes, key=lambda s: s.Izz)
    mod.secoes.append(Secao(len(mod.secoes) + 1, "RIGIDO", maior.A * rigido_fator, maior.Izz * rigido_fator,
                            maior.Izz * rigido_fator, maior.Izz * rigido_fator, 0.0,
                            maior.Zzz * rigido_fator, maior.Zzz * rigido_fator))   # Z grande: nunca plastifica
    sec_rigida = len(mod.secoes)

    def novo_no(p_sap: np.ndarray) -> int:
        x, y, z = SAP_PARA_MASTAN @ p_sap
        mod.nos.append(No(len(mod.nos) + 1, float(x), float(y), float(z)))
        return len(mod.nos)

    for j, p in m.juntas.items():
        mapa["juntas"][j] = novo_no(p)
        r = m.restricoes.get(j)
        if r:   # GDL SAP (U1 U2 U3 R1 R2 R3) → MASTAN (X, Y=Zs, Z=−Ys)
            mod.nos[-1].restricao = (r[0], r[2], r[1], r[3], r[5], r[4])

    # cargas por barra e nodais, já multiplicadas pelos fatores da combinação
    cargas_barra: dict[int, list] = {}
    nodais: dict[int, np.ndarray] = {}
    peso = 0.0
    for caso, fc in casos:
        p = m.padroes[caso]
        peso += fc * p.peso_proprio
        for j, F in p.nos:
            nodais[j] = nodais.get(j, np.zeros(6)) + fc * F
        for cb in p.barras:
            cargas_barra.setdefault(cb.barra, []).append((fc * cb.direcao, cb.trechos))
    for f, b in m.barras.items():
        if peso:
            s, mt = m.secoes[b["secao"]], m.materiais[m.secoes[b["secao"]]["Material"]]
            L = np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]])
            cargas_barra.setdefault(f, []).append((peso * GRAVIDADE, [(0.0, L, mt["gama"] * s["Area"], mt["gama"] * s["Area"])]))
    for j, F in nodais.items():
        n = mod.no(mapa["juntas"][j])
        Fx, Fy, Fz, Mx, My, Mz = F
        n.carga = (Fx, Fz, -Fy, Mx, Mz, -My)

    # barras
    for f, b in m.barras.items():
        s = m.secoes[b["secao"]]
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = float(np.linalg.norm(xj - xi))
        e1 = (xj - xi) / L
        e2 = m.local2(f)
        desloc = _offset_cardinal(b["cardinal"], s, e2, np.cross(e1, e2))
        ni_j, nj_j = mapa["juntas"][b["i"]], mapa["juntas"][b["j"]]
        if np.linalg.norm(desloc) > 0:
            ni, nj = novo_no(xi + desloc), novo_no(xj + desloc)
            for a, c in ((ni_j, ni), (nj_j, nj)):
                mod.barras.append(Barra(len(mod.barras) + 1, a, c, sec_rigida, mat_id[s["Material"]]))
                mapa["ligacoes_rigidas"].append(len(mod.barras))
        else:
            ni, nj = ni_j, nj_j
        # pontos de corte: grade regular + quebras de carga
        cortes = {0.0, L}
        nseg = max(1, math.ceil(L / trecho_max))
        cortes |= {L * k / nseg for k in range(1, nseg)}
        for _, tr in cargas_barra.get(f, []):
            for a, c, _, _ in tr:
                cortes |= {a, c}
        cortes = sorted(c for c in cortes if -1e-9 <= c <= L + 1e-9)
        cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] > 1e-6]
        nos_b = [ni] + [novo_no(xi + desloc + e1 * c) for c in cortes[1:-1]] + [nj]
        # eixos locais do MASTAN2 para β
        xm = SAP_PARA_MASTAN @ e1
        from .solver import eixos_locais
        R0 = eixos_locais(np.zeros(3), xm, 0.0)
        y_alvo = SAP_PARA_MASTAN @ e2
        beta = math.atan2(y_alvo @ R0[2], y_alvo @ R0[1])
        ids = []
        for k in range(len(cortes) - 1):
            a, c = cortes[k], cortes[k + 1]
            q = np.zeros(3)
            for dvec, tr in cargas_barra.get(f, []):
                q += dvec * _media_trapezios(tr, a, c)
            R = eixos_locais(np.zeros(3), xm, beta)
            wloc = R @ (SAP_PARA_MASTAN @ q)
            lig_i = _ligacao(b["rel_i"]) if k == 0 else Ligacao()
            lig_j = _ligacao(b["rel_j"]) if k == len(cortes) - 2 else Ligacao()
            mod.barras.append(Barra(len(mod.barras) + 1, nos_b[k], nos_b[k + 1], sec_id[b["secao"]],
                                    mat_id[s["Material"]], beta=beta, lig_i=lig_i, lig_j=lig_j,
                                    carga_unif=tuple(float(v) for v in wloc)))
            ids.append(len(mod.barras))
        mapa["barras"][f] = {"elementos": ids, "estacoes": cortes}
    # Translada para perto da origem (canto mínimo → 0): o MASTAN2 enquadra a vista isométrica incluindo a origem
    # global (onde desenha o triedro) — com coordenadas de planta (X 18 m, EL 36 m) o modelo saía minúsculo nos
    # prints (03/dez). Não muda a análise; coordenada MASTAN2 + mapa["origem"] = coordenada original.
    o = np.zeros(3)
    if transladar and mod.nos:
        o = np.min([[n.x, n.y, n.z] for n in mod.nos], axis=0)
        for n in mod.nos:
            n.x, n.y, n.z = n.x - o[0], n.y - o[1], n.z - o[2]
    mapa["origem"] = o.tolist()
    return mod, mapa


def _ligacao(rel: tuple) -> Ligacao:
    outros = set(rel) - {"M2I", "M3I", "M2J", "M3J"}
    if outros:
        raise NotImplementedError(f"liberação {outros} não suportada pelo MASTAN2")
    m2 = any(r.startswith("M2") for r in rel)
    m3 = any(r.startswith("M3") for r in rel)
    return Ligacao(kz=0.0 if m3 else np.inf, ky=0.0 if m2 else np.inf)


def _offset_cardinal(cp: int, s: dict, e2: np.ndarray, e3: np.ndarray) -> np.ndarray:
    """Vetor do nó até o centroide (pontos cardinais do SAP2000; seções duplamente simétricas)."""
    if cp in (10, 11, 5):
        return np.zeros(3)
    d, b = s.get("t3", 0.0), s.get("t2", 0.0)
    v = {1: (-1, -1), 2: (0, -1), 3: (1, -1), 4: (-1, 0), 6: (1, 0), 7: (-1, 1), 8: (0, 1), 9: (1, 1)}[cp]
    # cardinal 8 = topo: o nó está d/2 acima do centroide → centroide = nó − (d/2)·e2
    off = -(v[1] * d / 2) * e2 - (v[0] * b / 2) * (-e3)
    if s.get("Shape") == "Channel":
        # pontos cardinais usam a caixa envolvente; o centroide do U fica a x̄ do dorso da alma
        tf, tw = s["tf"], s["tw"]
        a_f, a_w = b * tf, (d - 2 * tf) * tw
        xb = (2 * a_f * b / 2 + a_w * tw / 2) / (2 * a_f + a_w)
        off += SINAL_ABAS_U * (b / 2 - xb) * e3
    return off


def _media_trapezios(trechos, a: float, c: float) -> float:
    """Valor médio em [a, c] da soma de trechos lineares (a, b, qa, qb)."""
    tot = 0.0
    for t0, t1, q0, q1 in trechos:
        lo, hi = max(a, t0), min(c, t1)
        if hi <= lo:
            continue
        qq = lambda s: q0 + (q1 - q0) * (s - t0) / (t1 - t0) if t1 > t0 else q0
        tot += (qq(lo) + qq(hi)) / 2 * (hi - lo)
    return tot / (c - a)
