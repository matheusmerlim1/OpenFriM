"""Sólidos dos perfis para os resultados (Deformada, esforços, tensões, Razão com "Resultados: perfis") — rodada 4 de
tempo do Analisar (22/dez): os trechos de perfil de cada elemento (anéis 3D + paredes + tampas, em Python) não
dependem do resultado, só da malha e das seções. Eram refeitos a cada desenho (prédio de 438 barras: ~5 s por vista);
agora são montados uma vez por malha e guardados (pontos indeformados, faces, t ao longo do elemento) e cada desenho só
leva os pontos pela deformada e põe o valor de cada elemento — com as mesmas contas, na mesma ordem: o sólido sai
igual ao de antes (pontos, faces e valores)."""
from __future__ import annotations

import numpy as np
import pyvista as pv


def _assinatura(m, mapa) -> tuple:
    """O que muda os sólidos sem trocar a malha: seção, ponto cardinal, giro e offsets de cada barra e as seções."""
    bs = tuple((f, b.get("secao"), b.get("cardinal"), b.get("ang"), repr(b.get("jt_off"))) for f, b in m.barras.items())
    usadas = {b.get("secao") for b in m.barras.values()}
    return bs, repr(sorted((k, repr(v)) for k, v in m.secoes.items() if k in usadas))


def _montar(m, g, mapa) -> dict | None:
    """Trechos indeformados de todas as barras (a conta de GraficoMixin.solidos_deformados, sem o resultado)."""
    from interface.perfil_ui import malha_perfis
    from nucleo import perfil_3d as P3
    from nucleo.conversor_sap import deslocamentos_no
    itens, info_e, locais = [], [], {}
    for f, info in mapa["barras"].items():
        if f not in m.barras:
            continue
        b = m.barras[f]
        sec = m.secoes.get(b.get("secao"), {})
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        oi = oj = np.zeros(3)
        if b.get("jt_off"):
            oi, oj = deslocamentos_no(m, f)
        L = float(np.linalg.norm(xj - xi))
        if L <= 0:
            continue
        cortes = np.asarray(info["estacoes"], float)
        for k, e in enumerate(info["elementos"]):
            a, c = cortes[k] / L, cortes[k + 1] / L
            pa = xi + (xj - xi) * a + oi + (oj - oi) * a
            pc = xi + (xj - xi) * c + oi + (oj - oi) * c
            card = int(b.get("cardinal", 10) or 10)
            try:
                ch = (b.get("secao"), card)                    # anéis e inserção: uma vez por seção e cardinal
                if ch not in locais:
                    locais[ch] = P3.aneis_locais(sec, card)
                an = P3.aneis_3d(pa, pc, sec, card, float(b.get("ang", 0.0) or 0.0), locais[ch])
            except (KeyError, ZeroDivisionError, ValueError, FloatingPointError):
                continue
            n = 2 * sum(len(r) for r in an)
            if n:
                itens.append((an, pc - pa))
                info_e.append((pa, pc, e, n))
    if not itens:
        return None
    sol = malha_perfis(itens, [e - 1 for _, _, e, _ in info_e])   # todos os trechos numa malha só (os mesmos
    P = np.asarray(sol.points, float)                              # pontos e triângulos, na mesma ordem)
    T, NI, NJ, EP = [], [], [], []
    o = 0
    for pa, pc, e, n in info_e:
        v = P[o:o + n]
        u = (pc - pa) / max(float(np.linalg.norm(pc - pa)), 1e-12)
        T.append(np.clip(((v - pa) @ u) / max(float(np.linalg.norm(pc - pa)), 1e-12), 0.0, 1.0)[:, None])
        ni, nj = g["elementos"][e - 1]
        NI.append(np.full(n, ni))
        NJ.append(np.full(n, nj))
        EP.append(np.full(n, e - 1))
        o += n
    return {"V": P, "F": np.asarray(sol.faces).copy(), "t": np.vstack(T), "ni": np.concatenate(NI),
            "nj": np.concatenate(NJ), "elem_p": np.concatenate(EP),
            "elem_c": np.asarray(sol.cell_data["barra"]).copy(), "partes": len(itens)}


def base(j, combo) -> dict | None:
    """Trechos indeformados guardados na janela por malha (o mesmo objeto mapa do Projeto) e assinatura."""
    m = j.proj.sap
    mapa = j.proj.mapa(combo)
    ass = _assinatura(m, mapa)
    c = getattr(j, "_solidos_base", None)
    if c is not None and c[0] is mapa and c[1] == ass:
        return c[2]
    b = _montar(m, j.proj.geometria(combo), mapa)
    j._solidos_base = (mapa, ass, b)              # o mapa fica preso aqui: a identidade não é reaproveitada
    return b


def deformados(b: dict, D: np.ndarray, escalares) -> pv.DataSet:
    """Sólido pela deformada D (por nó da malha) com "resultado" por ponto e "elem" por célula — os trechos juntos e
    os pontos iguais fundidos (PolyData.merge, como antes)."""
    t = b["t"]
    pts = b["V"] + D[b["ni"]] * (1 - t) + D[b["nj"]] * t
    sol = pv.PolyData(pts, faces=b["F"])
    if escalares is not None:
        val = np.asarray([float(x) for x in escalares], float)[b["elem_p"]]
    else:
        val = np.zeros(len(pts))
    sol.point_data["resultado"] = val
    sol.cell_data["elem"] = b["elem_c"]
    if b["partes"] == 1:
        return sol
    return sol.merge([])          # os trechos já estão juntos: só funde os pontos (vtkAppendFilter), como antes
