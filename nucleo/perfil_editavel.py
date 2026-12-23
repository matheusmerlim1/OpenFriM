"""Perfil editado à mão (como editar o esboço do perfil no SOLIDWORKS): forma + dimensões (com raio de concordância)
→ contorno → TODAS as propriedades recalculadas pelo contorno (nucleo.perfis_sw): área, inércias, módulos elástico e
plástico, J, Cw.

A seção gravada leva as propriedades exatas e a chave "Editado" ({"forma", dimensões}) — só do programa (vista 3D e
nova edição); na exportação para o SAP2000 ela sai (modelador.secao_para_sap) e as propriedades seguem por
modificadores, como os demais perfis de catálogo.
"""
from __future__ import annotations

import math

import numpy as np

from . import perfis_sw as PS

# forma → (Shape do SAP2000, nome na tela, dimensões editáveis)
FORMAS = {
    "I": ("I/Wide Flange", "I / W / H", ("d", "bf", "tf", "tw", "r")),
    "C": ("Channel", "U (perfil C)", ("d", "bf", "tf", "tw", "r")),
    "T": ("Tee", "Tê", ("d", "bf", "tf", "tw", "r")),
    "L": ("Angle", "Cantoneira", ("d", "bf", "tf", "tw", "r")),
    "Box": ("Box/Tube", "Tubo retangular (caixão)", ("d", "bf", "tf", "tw", "r")),
    "Pipe": ("Pipe", "Tubo redondo", ("d", "tw")),
    "O": ("Circle", "Barra redonda", ("d",)),
    "R": ("Rectangular", "Barra retangular / chapa", ("d", "bf")),
}
ROTULOS = {"d": "Altura d", "bf": "Largura b", "tf": "Espessura da mesa tf", "tw": "Espessura da alma tw",
           "r": "Raio de concordância r"}
ROTULOS_FORMA = {("Pipe", "d"): "Diâmetro externo D", ("Pipe", "tw"): "Parede t", ("O", "d"): "Diâmetro D",
                 ("Box", "r"): "Raio externo dos cantos r", ("L", "tf"): "Espessura da aba horizontal tf",
                 ("L", "tw"): "Espessura da aba vertical tw", ("R", "bf"): "Largura b"}
FORMA_DO_SHAPE = {v[0]: k for k, v in FORMAS.items()}
FILETES = {"I": 4, "C": 2, "T": 2, "L": 1}               # nº de concordâncias alma-mesa (estimativa do raio)


def rotulo(forma: str, k: str) -> str:
    return ROTULOS_FORMA.get((forma, k), ROTULOS[k])


# ---------------------------------------------------------------- contorno

def _cantos(pts, raios) -> list:
    """Polígono com cantos arredondados → segmentos do esboço (linhas + arcos tangentes, formato de perfis_sw)."""
    n = len(pts)
    pts = [np.asarray(p, float) for p in pts]
    ini, fim, arcos = [], [], []
    for i in range(n):
        P, A, B, r = pts[i], pts[i - 1], pts[(i + 1) % n], raios[i]
        if r <= 0:
            ini.append(P), fim.append(P), arcos.append(None)
            continue
        u1, u2 = (A - P) / np.linalg.norm(A - P), (B - P) / np.linalg.norm(B - P)
        th = math.acos(max(-1.0, min(1.0, float(u1 @ u2)))) / 2
        dist = r / math.tan(th)
        T1, T2 = P + u1 * dist, P + u2 * dist
        bis = (u1 + u2) / np.linalg.norm(u1 + u2)
        C = P + bis * r / math.sin(th)
        a, b = T1 - C, T2 - C
        ini.append(T1), fim.append(T2), arcos.append(["A", *T1, *T2, *C, 1 if a[0] * b[1] - a[1] * b[0] > 0 else -1])
    segs = []
    for i in range(n):
        if arcos[i]:
            segs.append(arcos[i])
        q = ini[(i + 1) % n]
        if np.linalg.norm(q - fim[i]) > 1e-9:
            segs.append(["L", *fim[i], *q])
    return [[s[0]] + [float(x) for x in s[1:-1]] + [s[-1] if s[0] == "A" else float(s[-1])] for s in segs]


def validar(forma: str, v: dict):
    d, b, tf, tw, r = (float(v.get(k, 0) or 0) for k in ("d", "bf", "tf", "tw", "r"))
    if d <= 0:
        raise ValueError("altura/diâmetro tem de ser > 0")
    if forma == "Pipe":
        if not 0 < tw < d / 2:
            raise ValueError("parede: 0 < t < D/2")
        return
    if forma == "O":
        return
    if b <= 0:
        raise ValueError("largura tem de ser > 0")
    if forma == "R":
        return
    if tf <= 0 or tw <= 0:
        raise ValueError("espessuras tf e tw têm de ser > 0")
    if r < 0:
        raise ValueError("raio negativo")
    lim = {"I": (2 * tf < d and tw < b), "C": (2 * tf < d and tw < b), "T": (tf < d and tw < b),
           "L": (tf < d and tw < b), "Box": (2 * tf < d and 2 * tw < b)}[forma]
    if not lim:
        raise ValueError("espessuras grandes demais para a altura/largura")
    folga = {"I": min((b - tw) / 2, d / 2 - tf), "C": min(b - tw, d / 2 - tf), "T": min((b - tw) / 2, d - tf),
             "L": min(b - tw, d - tf), "Box": min(b, d) / 2}[forma]
    if r >= folga:
        raise ValueError(f"raio grande demais (máx. {folga:.1f} mm)")


def segmentos(forma: str, v: dict) -> list:
    """Esboço do perfil, centrado na caixa envolvente, na convenção do programa (perfil_3d)."""
    validar(forma, v)
    d, b, tf, tw, r = (float(v.get(k, 0) or 0) for k in ("d", "bf", "tf", "tw", "r"))
    h, w = d / 2, b / 2
    if forma == "Pipe":
        return [["C", 0.0, 0.0, h], ["C", 0.0, 0.0, h - tw]]
    if forma == "O":
        return [["C", 0.0, 0.0, h]]
    if forma == "R":
        return _cantos([(-w, -h), (w, -h), (w, h), (-w, h)], [0] * 4)
    if forma == "I":
        pts = [(-w, -h), (w, -h), (w, -h + tf), (tw / 2, -h + tf), (tw / 2, h - tf), (w, h - tf), (w, h), (-w, h),
               (-w, h - tf), (-tw / 2, h - tf), (-tw / 2, -h + tf), (-w, -h + tf)]
        return _cantos(pts, [0, 0, 0, r, r, 0, 0, 0, 0, r, r, 0])
    if forma == "C":                                      # dorso em −x, abas para +x
        pts = [(-w, -h), (w, -h), (w, -h + tf), (-w + tw, -h + tf), (-w + tw, h - tf), (w, h - tf), (w, h), (-w, h)]
        return _cantos(pts, [0, 0, 0, r, r, 0, 0, 0])
    if forma == "T":                                      # mesa em cima
        pts = [(-tw / 2, -h), (tw / 2, -h), (tw / 2, h - tf), (w, h - tf), (w, h), (-w, h), (-w, h - tf),
               (-tw / 2, h - tf)]
        return _cantos(pts, [0, 0, r, 0, 0, 0, 0, r])
    if forma == "L":                                      # talão em (+x, −y)
        pts = [(w, -h), (w, h), (w - tw, h), (w - tw, -h + tf), (-w, -h + tf), (-w, -h)]
        return _cantos(pts, [0, 0, 0, r, 0, 0])
    if forma == "Box":
        ri = max(r - min(tf, tw), 0.0)
        ext = _cantos([(-w, -h), (w, -h), (w, h), (-w, h)], [r] * 4)
        furo = _cantos([(-w + tw, -h + tf), (w - tw, -h + tf), (w - tw, h - tf), (-w + tw, h - tf)], [ri] * 4)
        return ext + furo
    raise ValueError(f"forma '{forma}' não editável")


def aneis(forma: str, v: dict) -> list[np.ndarray]:
    return PS.aneis_de_segmentos(segmentos(forma, v))


def entrada(forma: str, v: dict) -> dict:
    """Propriedades no formato do catálogo (as mesmas contas dos perfis do SOLIDWORKS)."""
    esp = {"tf": v.get("tf"), "tw": v.get("tw")} if forma != "Pipe" else {"t": v.get("tw")}
    e = PS.entrada(forma, aneis(forma, v), "Editado", {k: x for k, x in esp.items() if x})
    e.pop("contorno", None)
    if forma in ("Pipe", "O"):                         # redondos: fórmulas exatas (o polígono de 48 lados erra 0,3 %)
        D = float(v["d"])
        di = D - 2 * float(v["tw"]) if forma == "Pipe" else 0.0
        A, I = math.pi / 4 * (D ** 2 - di ** 2), math.pi / 64 * (D ** 4 - di ** 4)
        Z = (D ** 3 - di ** 3) / 6
        if forma == "Pipe":
            e.update(A=A, I=I, S=2 * I / D, Z=Z, J=2 * I, D=D, t=float(v["tw"]))
        else:
            e["A"] = A
            e["secao"].update(Area=A, I33=I, I22=I, S33Top=2 * I / D, S33Bot=2 * I / D, S22Left=2 * I / D,
                              S22Right=2 * I / D, Z33=Z, Z22=Z, TorsConst=2 * I, AS2=0.9 * A, AS3=0.9 * A)
    return e


def secao(nome: str, material: str, forma: str, v: dict) -> dict:
    """Seção do modelo (campos do SAP2000) com as propriedades recalculadas e a geometria em "Editado"."""
    from .modelador import secao_de_entrada
    s = secao_de_entrada(entrada(forma, v), nome, material)
    s["SectionName"], s["Material"] = nome, material
    s["Editado"] = {"forma": forma, **{k: float(v[k]) for k in FORMAS[forma][2] if k in v}}
    return s


# ---------------------------------------------------------------- de uma seção existente

def dimensoes_de(s: dict, cat: dict | None = None) -> tuple[str, dict]:
    """Forma e dimensões iniciais da edição a partir de uma seção (ou do catálogo). Sem raio conhecido, estima-o
    pela diferença entre a área tabelada (com concordâncias) e a das placas."""
    if s.get("Editado"):
        e = dict(s["Editado"])
        return e.pop("forma"), e
    forma = FORMA_DO_SHAPE.get(str(s.get("Shape", "")), "I")
    v = {"d": float(s.get("t3", 0) or 0), "bf": float(s.get("t2", 0) or 0), "tf": float(s.get("tf", 0) or 0),
         "tw": float(s.get("tw", 0) or 0), "r": 0.0}
    if forma == "Pipe":
        return forma, {"d": v["d"], "tw": v["tw"]}
    if forma == "O":
        return forma, {"d": v["d"]}
    if forma == "R":
        return forma, {"d": v["d"], "bf": v["bf"]}
    A = float((cat or {}).get("A") or s.get("Area") or 0)
    if forma in FILETES and A:
        try:
            A0 = PS.propriedades(aneis(forma, v))["A"]
            r = math.sqrt(max(A - A0, 0.0) / (FILETES[forma] * (1 - math.pi / 4)))
            v["r"] = round(r, 1)
            validar(forma, v)
        except ValueError:
            v["r"] = 0.0
    return forma, v


# ---------------------------------------------------------------- tabela de comparação

PROPS = [("Area", "A", "cm²", 1e-2), ("massa", "Massa", "kg/m", 1.0), ("I33", "I₃₃ (forte)", "cm⁴", 1e-4),
         ("I22", "I₂₂ (fraco)", "cm⁴", 1e-4), ("S33", "S₃₃", "cm³", 1e-3), ("S22", "S₂₂", "cm³", 1e-3),
         ("Z33", "Z₃₃", "cm³", 1e-3), ("Z22", "Z₂₂", "cm³", 1e-3), ("r33", "r₃₃", "mm", 1.0),
         ("r22", "r₂₂", "mm", 1.0), ("TorsConst", "J (torção)", "cm⁴", 1e-4), ("Cw", "Cw (empenamento)", "cm⁶", 1e-6)]


def resumo(s: dict, gama: float = 7.69729e-5) -> dict:
    """Propriedades para a tabela (unidades do programa: mm; massa em kg/m com γ em N/mm³)."""
    A = float(s.get("Area", 0) or 0)
    I33, I22 = float(s.get("I33", 0) or 0), float(s.get("I22", 0) or 0)
    S33 = float(s.get("S33Top") or s.get("S33") or 0)
    s22 = [float(x) for x in (s.get("S22Left"), s.get("S22Right"), s.get("S22")) if x]
    S22 = min(s22) if s22 else 0.0
    if s.get("S33Bot"):
        S33 = min(S33, float(s["S33Bot"]))
    return {"Area": A, "massa": A * gama * 1e3 / 9.80665 if A else 0.0, "I33": I33, "I22": I22, "S33": S33,
            "S22": S22, "Z33": float(s.get("Z33", 0) or 0), "Z22": float(s.get("Z22", 0) or 0),
            "r33": math.sqrt(I33 / A) if A else 0.0, "r22": math.sqrt(I22 / A) if A else 0.0,
            "TorsConst": float(s.get("TorsConst", 0) or 0), "Cw": float(s.get("Cw", 0) or 0)}
