"""Leitura de UM membro estrutural (WeldMemberFeat) do SOLIDWORKS: esboço do perfil, linhas dos grupos e cortes do
sólido. Saiu de nucleo/sw_com.py (rodada 25 de tempo), que reexporta os mesmos nomes (_membro, segmentos_perfil,
linhas_do_segmento, _esboco_para_modelo, _ponto, PASSO_ARCO).

Chamadas COM diretas (nucleo.sw_invoca): recurso, definição, grupo, segmento, esboço e ponto ficam crus — sem o
embrulho dinâmico do pywin32, que pedia a informação de tipo de cada objeto (a maior parte do tempo da leitura). O
esboço 3D comum a todos os segmentos é lido uma vez (mesmo objeto COM). Objeto falso dos testes (sem Invoke) é lido
como atributo. Os valores lidos são os mesmos do caminho antigo."""
from __future__ import annotations

import math

import numpy as np

from . import sw_invoca as I
from .sw_corte import caixas, corte_corpos
from .sw_malha import triangulos

PASSO_ARCO = 10.0                    # graus: arco do esboço vira trechos retos de até 10° (como membro_arcos)


# ---------------------------------------------------------------- esboço do perfil

def segmentos_perfil(sk) -> list:
    """Linhas e arcos do esboço do perfil em mm (coordenadas do esboço), numa chamada cada (GetLines2/GetArcs2).
    Estilo ≠ contínuo = linha de centro/construção → ignorada."""
    out = []
    L = I.chamar(sk, "esboco", "GetLines2", 1) or ()
    for i in range(0, len(L), 12):
        v = L[i:i + 12]
        if v[2] != 0:
            continue
        out.append(["L"] + [round(x * 1000, 4) for x in (v[6], v[7], v[9], v[10])])
    A = I.chamar(sk, "esboco", "GetArcs2") or ()
    for i in range(0, len(A), 16):
        v = A[i:i + 16]
        if v[2] != 0:
            continue
        s, e, c = (v[6], v[7]), (v[9], v[10]), (v[12], v[13])
        if abs(s[0] - e[0]) < 1e-9 and abs(s[1] - e[1]) < 1e-9:
            r = math.hypot(s[0] - c[0], s[1] - c[1])
            out.append(["C", round(c[0] * 1000, 4), round(c[1] * 1000, 4), round(r * 1000, 4)])
        else:
            out.append(["A"] + [round(x * 1000, 4) for x in (*s, *e, *c)] + [int(v[15])])
    return out


# ---------------------------------------------------------------- linhas dos grupos

def _esboco_para_modelo(sk):
    """Função ponto do esboço (m) → modelo (mm). Esboço 3D: identidade."""
    try:
        if I.chamar(sk, "esboco", "Is3D"):
            return lambda p: np.asarray(p, float) * 1000
        a = np.array(I.chamar(I.chamar(sk, "esboco", "ModelToSketchTransform"), "transformada", "ArrayData"), float)
    except Exception:  # noqa: BLE001
        return lambda p: np.asarray(p, float) * 1000
    R, t, s = a[:9].reshape(3, 3), a[9:12], a[12] or 1.0
    Ri = np.linalg.inv(R)
    return lambda p: ((np.asarray(p, float) - t) @ Ri / s) * 1000


def _ponto(p):
    return (I.chamar(p, "ponto", "X"), I.chamar(p, "ponto", "Y"), I.chamar(p, "ponto", "Z"))


def _para_do_esboco(sk, esbocos: list | None):
    """_esboco_para_modelo com o esboço já visto (mesmo objeto COM) reaproveitado: esbocos = [(esboço, função)]."""
    if esbocos is not None:
        for e, fn in esbocos:
            if e == sk:
                return fn
    fn = _esboco_para_modelo(sk)
    if esbocos is not None:
        esbocos.append((sk, fn))
    return fn


def linhas_do_segmento(seg, esbocos: list | None = None) -> list[tuple[np.ndarray, np.ndarray]]:
    """Segmento do grupo → [(a, b)] em mm no modelo (arco: trechos retos de até PASSO_ARCO). esbocos: cache dos
    esboços já lidos (_para_do_esboco). O tipo é pedido sem DISPID guardado (linha e arco são objetos de interfaces
    diferentes); o resto, com o DISPID da interface do tipo."""
    tipo = I.chamar_sem_cache(seg, "GetType")
    ch = f"segmento{tipo}"
    para = _para_do_esboco(I.chamar(seg, ch, "GetSketch"), esbocos)
    if tipo == 0:                                                       # linha
        return [(para(_ponto(I.chamar(seg, ch, "GetStartPoint2"))),
                 para(_ponto(I.chamar(seg, ch, "GetEndPoint2"))))]
    if tipo == 1:                                                       # arco
        c = para(_ponto(I.chamar(seg, ch, "GetCenterPoint2")))
        a = para(_ponto(I.chamar(seg, ch, "GetStartPoint2")))
        b = para(_ponto(I.chamar(seg, ch, "GetEndPoint2")))
        u, v = a - c, b - c
        r = float(np.linalg.norm(u))
        normal = np.cross(u, v)
        if np.linalg.norm(normal) < 1e-9 * r * r:                     # semicírculo: normal pelo sentido do arco
            normal = np.array(I.chamar(seg, ch, "GetNormalVector") or (0, 0, 1), float)
        normal /= np.linalg.norm(normal)
        try:
            sentido = int(I.chamar(seg, ch, "Direction"))              # 1 anti-horário em torno da normal do esboço
        except Exception:  # noqa: BLE001
            sentido = 1
        ang = math.atan2(float(np.cross(u, v) @ normal), float(u @ v))
        if sentido < 0:
            ang = ang - 2 * math.pi if ang > 0 else ang
        elif ang < 0:
            ang += 2 * math.pi
        k = max(1, int(math.ceil(abs(math.degrees(ang)) / PASSO_ARCO)))
        w = np.cross(normal, u)
        pts = [c + u * math.cos(ang * i / k) + w * math.sin(ang * i / k) for i in range(k + 1)]
        return list(zip(pts[:-1], pts[1:]))
    return []


# ---------------------------------------------------------------- membro

def _membro(f, mat_peca, P) -> dict:
    from .sw_com import _material
    d = I.chamar(f, "recurso", "GetDefinition")
    segs = []
    sub = I.chamar(f, "recurso", "GetFirstSubFeature")
    while sub is not None:
        if I.chamar(sub, "recurso", "GetTypeName2") == "ProfileFeature":
            segs = segmentos_perfil(I.chamar(sub, "recurso", "GetSpecificFeature2"))
            break
        sub = I.chamar(sub, "recurso", "GetNextSubFeature")
    tam = 0.0
    if segs:
        try:
            pts = np.vstack(P.aneis_de_segmentos(segs))
            tam = float(np.linalg.norm(np.ptp(pts, axis=0)))
        except ValueError:
            tam = 0.0
    corpos: set = set()
    primeiro: list = []
    tri = triangulos(f, corpos, primeiro)
    mat = ""
    if primeiro:
        try:
            mat = _material(primeiro[0])
        except Exception:  # noqa: BLE001
            mat = ""
    barras, esbocos = [], []
    cx = caixas(tri)
    for g in I.chamar(d, "membro", "Groups") or ():
        for s in I.chamar(g, "grupo", "Segments") or ():
            for a, b in linhas_do_segmento(s, esbocos):
                if np.linalg.norm(b - a) < 1e-6:
                    continue
                br = {"a": np.round(a, 4).tolist(), "b": np.round(b, 4).tolist()}
                if tam:
                    # 3 cortes: o do meio pode cair justo na face de outro membro que cruza ali
                    br["corte"] = np.round(corte_corpos(tri, a, b, 1.05 * tam, cx=cx), 3).tolist()
                    br["cortes"] = [np.round(corte_corpos(tri, a, b, 1.05 * tam, t, cx), 3).tolist()
                                    for t in (0.3, 0.7)]
                barras.append(br)
    return {"recurso": I.chamar(f, "recurso", "Name"),
            "perfil": str(I.chamar(d, "membro", "ConfigurationName") or ""),
            "biblioteca": str(I.chamar(d, "membro", "WeldmentProfilePath") or ""), "material": mat or "",
            "segs": segs, "barras": barras, "_corpos": sorted(corpos)}
