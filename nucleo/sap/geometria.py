"""Funções geométricas: nós no meio, ângulo principal, offsets cardinais, trapézios."""
from __future__ import annotations
import json
import math
from functools import lru_cache
from pathlib import Path
import numpy as np
from nucleo.modelo import Ligacao
from nucleo.sap.modelo_sap import ModeloSAP
from nucleo.sap.constantes import SINAL_ABAS_U


# liberação do SAP2000 (sem a ponta I/J) → GDL local da ponta na malha: x' = eixo 1, y' = eixo 2, z' = eixo 3
GDL_SOLTO = {"P": 0, "V2": 1, "V3": 2, "T": 3}
_MEIO: dict = {}                 # último resultado de nos_no_meio (montar_mastan roda uma vez por combinação)


def nos_no_meio(m: ModeloSAP, tol: float = 1.0) -> dict[int, list[tuple[float, int]]]:
    """Nós que caem no meio de cada barra (a menos de tol mm do eixo) → [(distância ao nó I, nó)]. O SAP2000 divide a
    barra internamente nesses nós (Frame Auto Mesh "AtJoints", padrão nos modelos da equipe) e ela fica ligada a
    eles."""
    if not m.juntas:
        return {}
    ids = np.array(list(m.juntas))
    P = np.array([m.juntas[j] for j in ids])
    chave = (id(m), tol, P.tobytes(), ids.tobytes(),
             tuple((f, b["i"], b["j"], b.get("malha_nos", True)) for f, b in m.barras.items()))
    ultimo = _MEIO.get("ultimo")             # (chave, resultado) numa leitura só (análises em threads)
    if ultimo is not None and ultimo[0] == chave:   # o mesmo modelo em outra combinação: a busca é nós × barras
        return dict(ultimo[1])
    out = {}
    from nucleo.esboco_modelo.grade import GradePontos
    from nucleo.sap.nos_meio_lote import barras_suspeitas, comprimentos
    J, bs = m.juntas, list(m.barras.values())
    A, B = [J[b["i"]] for b in bs], [J[b["j"]] for b in bs]
    L_todas = comprimentos(A, B).tolist()      # = float(np.linalg.norm(xj − xi)) barra a barra
    h = max(float(np.median(L_todas)) / 2 if L_todas else 0.0, 10.0 * tol, 1e-9)
    r = tol * 1.001 + 1e-9
    suspeita = barras_suspeitas(P, A, B, h, tol, r).tolist()     # filtro em lote (superconjunto, 23/dez)
    if any(suspeita):
        grade = GradePontos(P, h)              # candidatos por célula (17/dez): antes, cada barra × todos os nós
    for (f, b), L, s in zip(m.barras.items(), L_todas, suspeita):
        if not s or not b.get("malha_nos", True):
            continue
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        if L <= 2 * tol:
            continue
        k = grade.perto(xi, xj, r)
        if not len(k):
            continue
        u = (xj - xi) / L
        Pk = P[k]
        sv = (Pk - xi) @ u
        dist = np.linalg.norm((Pk - xi) - np.outer(sv, u), axis=1)
        sel = (dist <= tol) & (sv > tol) & (sv < L - tol)
        if sel.any():
            out[f] = sorted((float(x), int(j)) for x, j in zip(sv[sel], ids[k][sel]) if j not in (b["i"], b["j"]))
    _MEIO["ultimo"] = (chave, out)
    return dict(out)


def _ligacao(rel: tuple, molas: dict | None = None) -> Ligacao:
    """Liberações de uma ponta (nomes do SAP2000) → Ligacao. molas = rigidez parcial (Partial Fixity, N·mm/rad; N/mm
    em P/V2/V3) das liberações: liberação com mola = ligação semirrígida (k finito); sem mola = rótula (k = 0)."""
    if not rel:                               # sem liberação (quase todas): rígida nos dois eixos, sem as contas
        return Ligacao()
    molas = molas or {}
    ptv = [r for r in rel if r[:-1] in GDL_SOLTO]                                   # P/V2/V3/T (erros-21)
    k_ptv = {GDL_SOLTO[r[:-1]]: float(molas.get(r, 0.0) or 0.0) for r in ptv}
    soltos = tuple(sorted(g for g, kk in k_ptv.items() if kk == 0))
    mol = tuple(sorted((g, kk) for g, kk in k_ptv.items() if 0 < kk < np.inf))      # rigidez parcial (erros-22)

    def k(eixo: str) -> float:
        r = next((r for r in rel if r.startswith(eixo)), None)
        return np.inf if r is None else float(molas.get(r, 0.0) or 0.0)
    return Ligacao(kz=k("M3"), ky=k("M2"), soltos=soltos, molas_ptv=mol)


def angulo_principal(s: dict) -> float:
    """Ângulo (rad) dos eixos principais em relação aos eixos 2-3 da seção (I23 = ∫x2·x3 dA ≠ 0: cantoneira)."""
    I23 = float(s.get("I23", 0.0) or 0.0)
    if abs(I23) < 1e-9 * max(s.get("I33", 0.0), s.get("I22", 0.0), 1e-30):
        return 0.0
    return 0.5 * math.atan2(2 * I23, s["I33"] - s["I22"])


def deslocamentos_no(m: ModeloSAP, f) -> tuple[np.ndarray, np.ndarray]:
    """Joint offsets da barra (vetores globais, extremidades I e J); zero se não houver."""
    o = m.barras[f].get("jt_off")
    if not o:
        return np.zeros(3), np.zeros(3)
    if o["sis"] == "Local":
        E = np.array(m.eixos(f))                   # linhas = eixos 1, 2, 3
        return np.asarray(o["i"]) @ E, np.asarray(o["j"]) @ E
    return np.asarray(o["i"], float), np.asarray(o["j"], float)


def _offset_cardinal(cp: int, s: dict, e2: np.ndarray, e3: np.ndarray) -> np.ndarray:
    """Vetor do nó até o centroide (pontos cardinais do SAP2000; seções duplamente simétricas)."""
    if cp in (10, 11):
        return np.zeros(3)
    d, b = s.get("t3", 0.0), s.get("t2", 0.0)
    v = {1: (-1, -1), 2: (0, -1), 3: (1, -1), 4: (-1, 0), 5: (0, 0), 6: (1, 0), 7: (-1, 1), 8: (0, 1), 9: (1, 1)}[cp]
    # cardinal 8 = topo: o nó está d/2 acima do centroide → centroide = nó − (d/2)·e2
    off = -(v[1] * d / 2) * e2 - (v[0] * b / 2) * (-e3)
    if ("CGOffset2" in s or "CGOffset3" in s) and s.get("Shape") != "Channel":
        # o SAP2000 dá a posição do centroide em relação ao centro da caixa envolvente (cantoneira, tê…);
        # L76X76X6.4: CGOffset2 = −16,9, CGOffset3 = +16,9 → talão no canto (−2, +3), coerente com I23 > 0
        return off + float(s.get("CGOffset2", 0.0) or 0.0) * e2 + float(s.get("CGOffset3", 0.0) or 0.0) * e3
    if s.get("Shape") == "Channel":
        # U (Channel): sempre pelas dimensões. O .$2k salvo pelo SAP2000 traz CGOffset3 = +(b/2 − x̄), que somado
        # em +3 punha o centroide do lado das abas (24/dez: galpão com U no ponto cardinal 9, λ 7,707 × 8,132 do
        # SAP2000 no mesmo arquivo; pelas dimensões 8,131)
        # pontos cardinais usam a caixa envolvente; o centroide do U fica a x̄ do dorso da alma
        tf, tw = s["tf"], s["tw"]
        a_f, a_w = b * tf, (d - 2 * tf) * tw
        xb = (2 * a_f * b / 2 + a_w * tw / 2) / (2 * a_f + a_w)
        off += SINAL_ABAS_U * (b / 2 - xb) * e3
    return off


def centro_cisalhamento_u(s: dict) -> float:
    """Distância (mm) do centroide ao centro de cisalhamento do U (Channel), para o lado do dorso; 0 nas demais formas.
    Medida no SAP2000 26 (balanço com força na alma, 20/dez): o giro sai F·e·L/GJ com e = x̄ − tw/2 + 3·b'²·tf /
    (6·b'·tf + h'·tw), b' = t2 − tw/2, h' = t3 − tf (x̄ do dorso, seção de retângulos) — 76×38×3,2 → 22,803 mm,
    102×38×3,2 → 20,358, 152×50×6×4 → 29,834, as três com 4 casas. U da biblioteca AISC16M (FromFile): o e que o
    SAP2000 26 usa, medido perfil a perfil (nucleo/dados/centro_cisalhamento_aisc16m.json; a fórmula dá −2,0 a +0,34 %
    dele, C150X12.2 29,893 × 29,596 — erros-18)."""
    if s.get("Shape") != "Channel" or not s.get("tf") or not s.get("tw"):
        return 0.0
    e = _e_biblioteca(s)
    if e is not None:
        return e
    d, b, tf, tw = float(s["t3"]), float(s["t2"]), float(s["tf"]), float(s["tw"])
    a_f, a_w = b * tf, (d - 2 * tf) * tw
    xb = (a_f * b + a_w * tw / 2) / (2 * a_f + a_w)
    b1, h1 = b - tw / 2, d - tf
    return xb - tw / 2 + 3 * b1 ** 2 * tf / (6 * b1 * tf + h1 * tw)


@lru_cache(maxsize=1)
def _tabela_e_biblioteca() -> dict:
    caminho = Path(__file__).resolve().parents[1] / "dados" / "centro_cisalhamento_aisc16m.json"
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))["e"]
    except (OSError, ValueError, KeyError):
        return {}


def _e_biblioteca(s: dict) -> float | None:
    """e medido no SAP2000 do U da biblioteca AISC16M (a seção vai para o SAP2000 como FromFile); None nos demais."""
    from nucleo.edicao.exportar_sap import secao_para_sap
    try:
        sp = secao_para_sap(str(s.get("SectionName", "")), s)
    except (KeyError, TypeError, ValueError):
        return None
    if str(sp.get("FromFile", "")).lower() not in ("yes", "true"):
        return None
    return _tabela_e_biblioteca().get(str(sp.get("SectInFile") or s.get("SectionName", "")))


def acoplamento_u(s: dict, zsc: float, as2: float, J: float) -> tuple[float, float]:
    """(zsc, acop) do U como o SAP2000 26 os aplica: J e AS2 da análise = os da seção no SAP2000 (calculados pelas
    dimensões; FromFile: os da biblioteca) × JMod e A2Mod (perfil de catálogo fora da biblioteca: modificadores
    gravados no .$2k). Balanço C150X12.2 (JMod 1,23 e 2, A2Mod 2): giro sob V2 = o do centro de cisalhamento a
    e·√(JMod/A2Mod) e deslocamento sob V2 = o de e/√A2Mod — distância e/√A2Mod e flexibilidade cruzada × √JMod
    (solver_lote.acoplamento_sap); com JMod = A2Mod = 1, o de antes."""
    if not zsc:
        return zsc, 1.0
    from nucleo.edicao.exportar_sap import secao_para_sap
    try:                                            # como a seção vai para o SAP2000 (perfil AISC → biblioteca)
        ff = secao_para_sap(str(s.get("SectionName", "")), s).get("FromFile", "")
        biblioteca = str(ff).lower() in ("yes", "true")
    except (KeyError, TypeError, ValueError):
        biblioteca = False
    if biblioteca:
        p = {"TorsConst": s.get("TorsConst"), "AS2": s.get("AS2")}
    else:
        from nucleo.sap.props_sap import props_sap
        p = props_sap(s) or {}
    if not p.get("TorsConst") or not p.get("AS2"):
        return zsc, 1.0
    ma, mj = (r if abs(r - 1) > 1e-6 else 1.0 for r in (as2 / float(p["AS2"]), J / float(p["TorsConst"])))
    return zsc / math.sqrt(ma), math.sqrt(mj)       # 1e-6: o arredondamento do .$2k (10 algarismos) não conta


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
