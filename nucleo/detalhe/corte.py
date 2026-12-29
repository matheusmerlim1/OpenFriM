"""Vista em corte simples, como o "Vista de seção" do SOLIDWORKS: uma linha de corte A–A desenhada numa vista
ortogonal (2 cliques) gera a vista "CORTE A-A" olhando na direção das setas, só com o que está além do plano de corte
(barras que cruzam o plano são cortadas nele; a seção no plano sai hachurada — nucleo/detalhe/hachura).

Chamada (estado "chamadas", tipo "corte"): {"id", "folha", "tipo": "corte", "vista" (mãe), "a", "b" (pontas da
linha em mm do modelo nas coordenadas da mãe), "numero" (letra), "pos" (não usado)}. As setas apontam para a
esquerda de a → b (desenhar de b para a inverte). Só linha que dá uma vista padrão (horizontal/vertical na mãe
ortogonal); a vista tem id "s:<id>", escala da mãe e as edições de qualquer vista (pos, escala, título)."""
from __future__ import annotations

import numpy as np

from nucleo import idioma as I
from nucleo.detalhe import hachura as H, projecao as P

PREFIXO = "s:"
SETA = 6.0                  # mm do papel: comprimento das setas da linha de corte
MAX_RED = 4.0               # sem lugar livre: reduz até 4× a escala da mãe
PONTA = 5.0                 # mm do traço grosso nas pontas
OLHAR = {"frontal": (0, 1.0, 0), "posterior": (0, -1.0, 0), "lateral": (1.0, 0, 0), "lateral_dir": (-1.0, 0, 0),
         "superior": (0, 0, -1.0), "inferior": (0, 0, 1.0)}          # direção para onde quem vê olha


def direcoes(mae: str, a, b):
    """(tipo da vista do corte, vetor para onde se olha, direção da linha) — None se não dá uma vista padrão."""
    if mae == "iso" or mae not in P.NOMES:
        return None
    d = np.asarray(b, float) - np.asarray(a, float)
    n = float(np.hypot(*d))
    if n < 1e-9:
        return None
    r, u = P.base(mae)
    linha = (r * d[0] + u * d[1]) / n
    olhar = (r * -d[1] + u * d[0]) / n                     # à esquerda de a → b
    tipo = next((t for t, v in OLHAR.items() if float(np.dot(v, olhar)) > 0.999), None)
    return (tipo, olhar, linha) if tipo else None


def recortar(g: P.Geo3D, p0, olhar) -> P.Geo3D:
    """Só o que está além do plano (p - p0)·olhar ≥ 0; barra que cruza é cortada no plano."""
    p0, o = np.asarray(p0, float), np.asarray(olhar, float)
    fs, xi, xj, an, tp, fu = [], [], [], [], [], []
    furos = g.furos if len(g.furos) == len(g.barras) else [[]] * len(g.barras)
    for k, f in enumerate(g.barras):
        a, b = g.xi[k], g.xj[k]
        sa, sb = float((a - p0) @ o), float((b - p0) @ o)
        if sa < 0 and sb < 0:
            continue
        anel, fk = g.aneis[k], furos[k]
        if sa < 0:
            novo = a + (b - a) * (sa / (sa - sb))
            anel = None if anel is None else anel + (novo - a)
            fk = [q + (novo - a) for q in fk]
            a = novo
        elif sb < 0:
            b = a + (b - a) * (sa / (sa - sb))
        fs.append(f)
        xi.append(a)
        xj.append(b)
        an.append(anel)
        tp.append(g.tampas[k] if k < len(g.tampas) else (True, True))
        fu.append(fk)
    return P.Geo3D(fs, np.array(xi, float).reshape(-1, 3), np.array(xj, float).reshape(-1, 3), an, tp, fu)


def ligados(fo, est) -> list[dict]:
    from nucleo.detalhe import chamadas as CH
    vs = {v.id: v for v in fo.vistas}
    return [c for c in CH.da_folha(est, fo.id, fo.numero) if c.get("tipo") == "corte" and c.get("vista") in vs
            and direcoes(vs[c["vista"]].nome, c.get("a") or (0, 0), c.get("b") or (0, 0))]


def vistas(fo, est, g3d) -> None:
    """Acrescenta à folha as vistas em corte das linhas de corte (com as edições de vista delas)."""
    from nucleo.detalhe import ampliado as AM
    from nucleo.detalhe.folha import Vista
    ed = est["vistas"]
    vs = {v.id: v for v in fo.vistas}
    for c in ligados(fo, est):
        vid = AM.id_vista(c)
        e = ed.get(vid) or {}
        if e.get("apagada"):
            continue
        mae = vs[c["vista"]]
        tipo, olhar, _ = direcoes(mae.nome, c["a"], c["b"])
        r, u = P.base(mae.nome)
        p0 = r * float(c["a"][0]) + u * float(c["a"][1])
        g = recortar(g3d, p0, olhar)
        geo = P.projetar(g, tipo)
        geo.fonte = g                                    # linhas ocultas com as barras cortadas no plano
        geo.secoes = H.secoes(g3d, p0, olhar, tipo)      # seções no plano: hachura
        n = float(e.get("escala") or mae.escala)
        x0, y0, x1, y1 = geo.caixa
        letra = str(c.get("numero") or "?")
        tit = str(e.get("titulo") or "").strip() or f"{I.t('CORTE')} {letra}-{letra}"
        v = Vista(tipo, tit, geo, n, (0.0, 0.0), (x0 + x1) / 2, (y0 + y1) / 2, id=vid)
        if isinstance(e.get("pos"), (list, tuple)) and len(e["pos"]) == 2:
            v.centro = (float(e["pos"][0]), float(e["pos"][1]))
        else:
            _colocar(fo, v, mae, not e.get("escala"))
        fo.vistas.append(v)


def _colocar(fo, v, mae, auto: bool):
    """Lugar livre mais perto da mãe na escala dela; não havendo (escala automática), a escala padrão seguinte, até
    MAX_RED× a da mãe; senão, na menor delas, o lugar de menor sobreposição (o usuário arrasta)."""
    from nucleo.detalhe import ampliado as AM, formatos as F
    n0 = v.escala
    for n in [n0] + ([x for x in F.ESCALAS if n0 < x <= MAX_RED * n0] if auto else []):
        v.escala = float(n)
        hw, hh = v.meia
        p = AM.lugar(fo, max(hw, hh), mae.centro)
        if p is not None:
            v.centro = p
            return
    v.centro = AM.lugar(fo, max(v.meia), mae.centro, aceitar=True) or (mae.centro[0] + mae.meia[0] + v.meia[0] + 20.0,
                                                                     mae.centro[1])


def prims(fo, c: dict) -> list | None:
    """Linha de corte na vista-mãe: fina no meio, traço grosso nas pontas, setas para onde se olha e a letra."""
    from nucleo.detalhe import ampliado as AM
    from nucleo.detalhe.primitivas import FINA, GROSSA, _seta
    mae = next((v for v in fo.vistas if v.id == c.get("vista")), None)
    if mae is None or not direcoes(mae.nome, c.get("a") or (0, 0), c.get("b") or (0, 0)):
        return None
    a = np.array(AM.no_papel(mae, *c["a"]))
    b = np.array(AM.no_papel(mae, *c["b"]))
    t = (b - a) / float(np.hypot(*(b - a)))
    nl = np.array([-t[1], t[0]])                           # setas à esquerda de a → b
    letra = str(c.get("numero") or "?")
    out = [("l", *a, *b, FINA), ("l", *a, *(a + t * PONTA), GROSSA), ("l", *(b - t * PONTA), *b, GROSSA)]
    for p in (a, b):
        q = p + nl * SETA
        out += [("l", *p, *q, FINA), _seta(*q, *nl), ("t", *(q + nl * 3.0), 3.5, letra, "cm", 0.0)]
    return out
