"""Sólidos dos perfis para os resultados (Deformada, esforços, tensões, Razão com "Resultados: perfis") — rodada 4 de
tempo do Analisar (22/dez): os trechos de perfil de cada elemento (anéis 3D + paredes + tampas, em Python) não
dependem do resultado, só da malha e das seções. Eram refeitos a cada desenho (prédio de 438 barras: ~5 s por vista);
agora são montados uma vez por malha e guardados (pontos indeformados, faces, t ao longo do elemento) e cada desenho só
leva os pontos pela deformada e põe o valor de cada elemento — com as mesmas contas, na mesma ordem: o sólido sai
igual ao de antes (pontos, faces e valores).

Rodada 20 de tempo (23/dez): combinações com malhas de mesmo conteúdo (o mapa de cada uma é outro objeto) usam os
mesmos trechos (base por conteúdo), e as normais do sólido (compute_normals) saem da geometria guardada — nas figuras
da memória os resultados ficam na geometria indeformada: o mesmo sólido em todas as combinações e vistas, só o valor
de cada ponto muda (copiado do ponto de origem, como o vtkPolyDataNormals faz)."""
from __future__ import annotations

import hashlib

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


def _conteudo(m, mapa, g) -> str:
    """O que _montar lê do modelo, do mapa e da geometria: barras na ordem, coordenadas das pontas, estações,
    elementos e os nós de cada elemento (seção, cardinal, giro e offsets estão na _assinatura)."""
    h = hashlib.blake2b(digest_size=16)
    for f, info in mapa["barras"].items():
        b = m.barras.get(f)
        pontas = None if b is None else (np.asarray(m.juntas[b["i"]], float).tolist(),
                                         np.asarray(m.juntas[b["j"]], float).tolist())
        h.update(repr((f, pontas, [float(x) for x in info["estacoes"]], [int(e) for e in info["elementos"]])).encode())
    for a in (np.asarray(g["elementos"], np.int64), np.asarray(g["pontos"], float)):
        a = np.ascontiguousarray(a)
        h.update(repr(a.shape).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def base(j, combo) -> dict | None:
    """Trechos indeformados guardados na janela por malha (o mesmo objeto mapa do Projeto) e assinatura; outra
    malha de mesmo conteúdo (outra combinação com os mesmos cortes) reaproveita os trechos (rodada 20)."""
    m = j.proj.sap
    mapa = j.proj.mapa(combo)
    ass = _assinatura(m, mapa)
    c = getattr(j, "_solidos_base", None)
    if c is not None and c[0] is mapa and c[1] == ass:
        return c[2]
    g = j.proj.geometria(combo)
    chave = (_conteudo(m, mapa, g), ass)
    por = getattr(j, "_solidos_conteudo", None)
    if por is None or por[0] != chave:
        por = (chave, _montar(m, g, mapa))
        j._solidos_conteudo = por                 # a última malha montada (uma só, como antes)
    j._solidos_base = (mapa, ass, por[1])         # o mapa fica preso aqui: a identidade não é reaproveitada
    return por[1]


NORMAIS = dict(split_vertices=True, feature_angle=30.0, auto_orient_normals=False, consistent_normals=False)


def _chave_geo(sol) -> str:
    """Pontos, faces e os demais dados do sólido (menos o "resultado", que só é copiado ponto a ponto)."""
    h = hashlib.blake2b(digest_size=16)
    arrs = [("p", sol.points), ("f", sol.faces)]
    arrs += [("pd" + k, sol.point_data[k]) for k in sol.point_data.keys() if k != "resultado"]
    arrs += [("cd" + k, sol.cell_data[k]) for k in sol.cell_data.keys()]
    for nome, a in arrs:
        a = np.ascontiguousarray(np.asarray(a))
        h.update(repr((nome, a.dtype.str, a.shape)).encode())
        h.update(a.tobytes())
    h.update(repr(list(sol.point_data.keys())).encode())
    return h.hexdigest()


def com_normais(j, sol: pv.PolyData) -> pv.PolyData:
    """sol.compute_normals(**NORMAIS) — o mesmo sólido (pontos, faces, normais e dados) — com a geometria guardada
    na janela: o vtkPolyDataNormals só copia o dado de cada ponto (no vértice partido, o do ponto de origem), então
    a conta é feita uma vez com o nº de cada ponto no lugar do "resultado" e cada desenho só copia os valores."""
    if "resultado" not in sol.point_data.keys():
        return sol.compute_normals(**NORMAIS)
    o = getattr(j, "_solido_origem", None)
    if o is not None and o[0] is sol:             # saiu de deformados(b, D): a geometria é a de (b, D)
        chave, ref = ("base", o[2]), o[1]
    else:
        chave, ref = ("geo", _chave_geo(sol)), None
    c = _achar(j, "_solidos_normais", lambda c: c[0] == chave and c[1] is ref)
    if c is None:
        tmp = sol.copy(deep=False)
        tmp.point_data["resultado"] = np.arange(sol.n_points, dtype=float)
        nm = tmp.compute_normals(**NORMAIS)
        c = (chave, ref, nm, np.asarray(nm.point_data["resultado"]).astype(np.int64))
        _guardar(j, "_solidos_normais", c)        # as últimas geometrias (as figuras de uma vista vêm seguidas)
    out = c[2].copy(deep=False)
    out.point_data["resultado"] = np.asarray(sol.point_data["resultado"])[c[3]]
    return out


def com_origem(j, b: dict, D: np.ndarray, escalares) -> pv.DataSet:
    """deformados(b, D, escalares), anotado na janela com (sólido, b, hash de D) para o com_normais não ter de
    ler os pontos do sólido para saber a geometria."""
    d = np.ascontiguousarray(np.asarray(D, float))
    h = hashlib.blake2b(repr(d.shape).encode() + d.tobytes(), digest_size=16).hexdigest()
    c = _achar(j, "_solidos_fundidos", lambda c: c[0] is b and c[1] == h)   # r26: a mesma (malha, deformada) — nas
    if c is None:                                          # figuras da memória a indeformada de todas as combinações
        geo = deformados(b, D, None, _indices=True)        # e vistas: os pontos fundidos uma vez; cada desenho só
        c = (b, h, geo, np.asarray(geo.point_data["resultado"]).astype(np.int64))      # copia os valores
        _guardar(j, "_solidos_fundidos", c)
    sol = c[2].copy(deep=False)
    sol.point_data["resultado"] = _valores(b, escalares)[c[3]]
    j._solido_origem = (sol, b, h)
    return sol


GUARDADOS = 2               # r66: deformada (Deformada, esforços, tensões) e indeformada (Razão): trocar entre elas
                            # refazia a fusão e as normais (~0,14 s no galpão de 2 122 barras); ~35 MB por geometria


def _achar(j, nome: str, igual):
    """O guardado em j.<nome> (lista, o usado por último no fim) que satisfaz igual(item); None se não há."""
    for c in getattr(j, nome, None) or ():
        if igual(c):
            _guardar(j, nome, c)                   # usado agora: vai para o fim (sai o menos usado)
            return c
    return None


def _guardar(j, nome: str, c) -> None:
    lista = [x for x in (getattr(j, nome, None) or ()) if x is not c][-(GUARDADOS - 1):] + [c]
    setattr(j, nome, lista)


def _valores(b: dict, escalares) -> np.ndarray:
    """Valor de cada ponto do sólido (antes de fundir): o do elemento dele; sem escalares, zero."""
    if escalares is not None:
        return np.asarray([float(x) for x in escalares], float)[b["elem_p"]]
    return np.zeros(len(b["V"]))


def deformados(b: dict, D: np.ndarray, escalares, _indices: bool = False) -> pv.DataSet:
    """Sólido pela deformada D (por nó da malha) com "resultado" por ponto e "elem" por célula — os trechos juntos e
    os pontos iguais fundidos (PolyData.merge, como antes). _indices: "resultado" = nº do ponto antes de fundir
    (com_origem: de onde cada ponto fundido copia o valor)."""
    t = b["t"]
    pts = b["V"] + D[b["ni"]] * (1 - t) + D[b["nj"]] * t
    res = np.arange(len(pts), dtype=float) if _indices else _valores(b, escalares)
    if b["partes"] > 1:           # os trechos já estão juntos: só funde os pontos, como o merge do vtk (r62)
        from interface.janela.solidos_fundir import fundir
        return fundir(pts, b["F"], res, b["elem_c"])
    sol = pv.PolyData(pts, faces=b["F"])
    sol.point_data["resultado"] = res
    sol.cell_data["elem"] = b["elem_c"]
    return sol
