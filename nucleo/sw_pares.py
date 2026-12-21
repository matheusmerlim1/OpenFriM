"""Pares de cantoneiras do SOLIDWORKS que formam um só perfil (pedido de 19/dez: treliça com montantes e diagonais
de 2 cantoneiras L 1 1/2" × 1/8" soldadas pelas pontas formando um U).

No SOLIDWORKS o par são DOIS membros estruturais na MESMA linha do esboço (cada um com o seu perfil L, um deles
espelhado/girado); na leitura sem o SOLIDWORKS (nucleo.sldprt) são dois corpos com o eixo no centroide de cada
cantoneira (linhas paralelas, lado a lado). Antes a 2ª barra na mesma linha era descartada sem aviso
(edicao.nos_barras.importar_linhas não repete barra entre os mesmos nós e o aviso de leitor_sw.aplicar só saía se
as seções fossem diferentes) → o modelo ficava com meia alma e o perfil errado.

Agora (parear, antes de montar as barras): duas cantoneiras iguais, paralelas, com as mesmas pontas e encostadas
cujos cortes juntos encaixam (as mesmas contas de leitor_sw.encaixar) em
- "2LU d x b x t": pontas encostadas (abas b colineares formando a alma 2b) → uma barra com a seção paramétrica de
  nucleo.trelica_perfis (U, Shape "Channel", contorno das 2 cantoneiras);
- "2L d x b x t + g": costas com costas, afastadas g (medido) → uma barra de dupla cantoneira;
- qualquer outra coisa na MESMA linha (tamanhos diferentes, sem encostar, sem corte): as duas barras ficam (a 2ª
  entre os mesmos nós) e um aviso diz o porquê.
A linha da barra nova fica no meio das duas linhas (mesma linha no SOLIDWORKS; centroide do par na leitura sem
SOLIDWORKS); a orientação, o ponto de inserção e o deslocamento do nó saem do encaixe em leitor_sw.aplicar."""
from __future__ import annotations

import math

import numpy as np

GAP_MAX = 25.0               # mm: costas mais afastadas que isto não são dupla cantoneira (chapa de ligação típica)
TOL_DIM = 0.2                # mm: abas e espessura iguais


def _dims(mb: dict, cache: dict):
    """(abas (vertical, horizontal), t) da cantoneira do membro, ou None se não é cantoneira de espessura única."""
    from . import perfis_sw as P
    k = id(mb)
    if k not in cache:
        cache[k] = None
        try:
            ent = P.perfil(mb["segs"], "x") if mb.get("segs") else None
        except (ValueError, KeyError, IndexError, ZeroDivisionError):
            ent = None
        if ent and ent["forma"] == "L":
            tf, tw = ent["secao"]["tf"], ent["secao"]["tw"]
            if abs(tf - tw) <= TOL_DIM:
                cache[k] = (round(float(ent["d"]), 3), round(float(ent["bf"]), 3), round(float(tf + tw) / 2, 3))
    return cache[k]


def _mesmas(d1, d2) -> bool:
    return (abs(d1[2] - d2[2]) <= TOL_DIM and
            all(abs(x - y) <= TOL_DIM for x, y in zip(sorted(d1[:2]), sorted(d2[:2]))))


def _alinhar(b1: dict, b2: dict, tol: float):
    """(a, b do meio, coincidentes?) se as linhas são paralelas, com as mesmas pontas e lado a lado; senão None."""
    a1, c1 = np.asarray(b1["a"], float), np.asarray(b1["b"], float)
    a2, c2 = np.asarray(b2["a"], float), np.asarray(b2["b"], float)
    L = float(np.linalg.norm(c1 - a1))
    if L <= tol or float(np.linalg.norm(c2 - a2)) <= tol:
        return None
    u = (c1 - a1) / L
    if float((c2 - a2) @ u) < 0:
        a2, c2 = c2, a2
    da, dc = a2 - a1, c2 - c1
    if abs(float(da @ u)) > max(2 * tol, 1.0) or abs(float(dc @ u)) > max(2 * tol, 1.0):
        return None
    pa, pc = da - (da @ u) * u, dc - (dc @ u) * u
    if float(np.linalg.norm(pa - pc)) > max(tol, 0.5):
        return None
    return (a1 + a2) / 2, (c1 + c2) / 2, float(np.linalg.norm(pa)) <= tol, float(np.linalg.norm(pa))


def _cortes(br: dict) -> list:
    return [c for c in [br.get("corte")] + list(br.get("cortes") or []) if c is not None and len(c)]


def candidatos(dims, g: float) -> list[str]:
    """Nomes paramétricos possíveis para o par, conforme o afastamento g entre os cortes."""
    from .trelica_perfis import canonico
    v, h, t = dims
    pares = [(v, h)] + ([(h, v)] if abs(v - h) > TOL_DIM else [])
    out = []
    if g <= 1.5:
        out += [canonico(f"2LU {d}x{b}x{t}") for d, b in pares]
    gg = 0.0 if g <= 1.0 else round(g, 1)
    out += [canonico(f"2L {d}x{b}x{t}" + (f"+{gg:g}" if gg else "")) for d, b in pares]
    return out


def erro_duplo(contorno, S: np.ndarray, r: dict) -> float:
    """Distância média nos dois sentidos (mm) entre o contorno encaixado (r de leitor_sw.encaixar) e o corte: o
    contorno inteiro sobre o corte E o corte inteiro coberto pelo contorno (não basta uma cantoneira encaixar)."""
    from .leitor_sw import _distancia_media, _girar, _reamostrar
    tam = max(float(np.ptp(np.vstack(contorno), axis=0).max()), 1.0)
    pc = _reamostrar([np.asarray(a, float) for a in contorno], tam / 80)
    G = _girar(pc - np.asarray(r["linha"], float), math.radians(r["ang"]))
    S = np.asarray(S, float)
    if len(S) > 600:
        S = S[:: int(math.ceil(len(S) / 600))]
    return _distancia_media(G, S)


def classificar(dims, S1: np.ndarray, S2: np.ndarray) -> tuple[str | None, float]:
    """(nome paramétrico do par, erro em mm) ou (None, menor erro) se os cortes não formam 2LU nem 2L."""
    from .leitor_sw import encaixar
    from .trelica_perfis import secao_parametrica
    from scipy.spatial import cKDTree
    g = float(cKDTree(S2).query(S1)[0].min())
    if g > GAP_MAX:
        return None, math.inf
    S = np.vstack([S1, S2])
    melhor, emin = None, math.inf
    for nome in candidatos(dims, g):
        try:
            cont = secao_parametrica(nome, "A36")["Contorno"]
        except ValueError:
            continue
        tam = max(float(np.ptp(np.vstack(cont), axis=0).max()), 1.0)
        e = erro_duplo(cont, S, encaixar([np.asarray(a, float) for a in cont], S))
        if e < emin:
            emin = e
            if e <= max(0.03 * tam, 0.8):
                melhor = nome
    return melhor, emin


def parear(dados: dict, tol: float = 1.0) -> tuple[dict, list[dict], list[str]]:
    """(dados sem as barras que viraram par, membros compostos {"parametrico": nome, "recursos": [...],
    "barras": [...]}, avisos). Barras na mesma linha que não formam par ganham "manter": True (leitor_sw.aplicar
    põe as duas)."""
    from scipy.spatial import cKDTree
    from .leitor_sw import corte_2d
    membros = [dict(mb, barras=[dict(br) for br in (mb.get("barras") or [])]) for mb in dados.get("membros", [])]
    cache: dict = {}
    itens = [(i, k, _dims(mb, cache)) for i, mb in enumerate(membros) for k in range(len(mb["barras"]))]
    itens = [it for it in itens if it[2] is not None]
    if len(itens) < 2:
        return dados, [], []
    meio = np.array([(np.asarray(membros[i]["barras"][k]["a"], float) + np.asarray(membros[i]["barras"][k]["b"],
                      float)) / 2 for i, k, _ in itens])
    raio = 2.5 * max(max(d[:2]) for *_, d in itens) + GAP_MAX + 2 * tol
    pares = []
    for p, q in sorted(cKDTree(meio).query_pairs(raio)):
        (i1, k1, d1), (i2, k2, d2) = itens[p], itens[q]
        if not _mesmas(d1, d2) and np.linalg.norm(meio[p] - meio[q]) > tol:
            continue
        al = _alinhar(membros[i1]["barras"][k1], membros[i2]["barras"][k2], tol)
        if al is not None:
            pares.append((al[3], p, q, al))
    compostos, avisos, usados = [], [], set()
    for _, p, q, (a, b, coincide, _d) in sorted(pares, key=lambda x: (x[0], x[1], x[2])):
        if p in usados or q in usados:
            continue
        (i1, k1, d1), (i2, k2, d2) = itens[p], itens[q]
        m1, m2 = membros[i1], membros[i2]
        br1, br2 = m1["barras"][k1], m2["barras"][k2]
        c1, c2 = _cortes(br1), _cortes(br2)
        nome, motivo = None, ""
        if not _mesmas(d1, d2):
            motivo = f"cantoneiras diferentes ({d1[0]:g}×{d1[1]:g}×{d1[2]:g} e {d2[0]:g}×{d2[1]:g}×{d2[2]:g})"
        elif not (c1 and c2):
            motivo = "sem o corte do sólido para saber como estão encostadas"
        else:
            S1, S2 = corte_2d({"a": a, "b": b, "corte": c1[0]}), corte_2d({"a": a, "b": b, "corte": c2[0]})
            nome, e = classificar(d1, S1, S2)
            if nome is None:
                motivo = ("não encostam" if e == math.inf else
                          f"não formam U (pontas) nem 2L (costas) — erro do encaixe {e:.1f} mm")
        r1, r2 = m1.get("recurso", "?"), m2.get("recurso", "?")
        if nome is None:
            if coincide:
                br2["manter"] = True
                avisos.append(f"{r1} e {r2}: duas cantoneiras na mesma linha {np.round(a).tolist()}→"
                              f"{np.round(b).tolist()} — {motivo}; ficaram as duas barras")
            continue
        usados.update((p, q))
        n = len(c1) if len(c1) == len(c2) else 1
        compostos.append({"recurso": r1, "recursos": list(dict.fromkeys([r1, r2])), "perfil": nome,
                          "parametrico": nome, "material": m1.get("material", ""), "segs": [],
                          "barras": [{"a": a.tolist(), "b": b.tolist(), "corte": list(c1[0]) + list(c2[0]),
                                      "cortes": [list(x) + list(y) for x, y in zip(c1[1:n], c2[1:n])]}]})
        br1["par"] = br2["par"] = True
    if not compostos and not avisos:
        return dados, [], []
    for mb in membros:
        mb["barras"] = [br for br in mb["barras"] if not br.pop("par", False)]
    juntos: dict = {}                                    # mesmo perfil composto e mesmos membros: um só grupo
    for c in compostos:
        g = juntos.setdefault((c["parametrico"], tuple(c["recursos"]), c["material"]), c)
        if g is not c:
            g["barras"] += c["barras"]
    if compostos:
        avisos.append(f"{len(compostos)} par(es) de cantoneiras na mesma linha viraram perfil composto: "
                      + ", ".join(sorted({c['parametrico'] for c in compostos})))
    vazios = {id(mb) for mb in membros if not mb["barras"]}
    return ({**dados, "membros": [mb for mb in membros if id(mb) not in vazios]}, list(juntos.values()), avisos)


def secao_composta(m, membro: dict, material: str, mat_props, cache: dict) -> tuple[str, dict, None]:
    """(nome da seção, entrada {"forma", "contorno", "A"}, None) do perfil paramétrico do par, já no modelo."""
    from .edicao.secoes import garantir_material
    from .trelica_perfis import secao_parametrica
    nome = membro["parametrico"]
    if (nome, material) in cache:
        return cache[(nome, material)]
    garantir_material(m, material, mat_props)
    s = secao_parametrica(nome, material)
    sec, k = nome, 2
    while sec in m.secoes and (m.secoes[sec].get("Material") != material or
                               abs(m.secoes[sec].get("Area", 0) - s["Area"]) > 1e-3 * s["Area"]):
        sec, k = f"{nome}_{k}", k + 1
    if sec not in m.secoes:
        s["SectionName"] = sec
        m.secoes[sec] = s
    ent = {"forma": "C" if nome.startswith("2LU") else "2L", "contorno": m.secoes[sec]["Contorno"],
           "A": m.secoes[sec]["Area"]}
    cache[(nome, material)] = (sec, ent, None)
    return cache[(nome, material)]


def linha_repetida(m, mb: dict, br: dict, a, b, sec: str, tol: float) -> tuple[list[int], list[str]]:
    """A linha a–b já tinha barra(s) de outro membro (importar_linhas não repete). br["manter"] (par de cantoneiras
    que não formou perfil): uma barra igual entre os mesmos nós de cada pedaço; senão fica a primeira. Sempre com
    aviso — nenhuma barra some calada (19/dez: com a mesma seção o aviso não saía)."""
    from .edicao.filtro_geo import na_reta
    from .edicao.nos_barras import adicionar_barra
    ja = [f for f, bb in m.barras.items() if na_reta(m.juntas[bb["i"]], a, b, tol) and
          na_reta(m.juntas[bb["j"]], a, b, tol)]
    txt = f"{mb.get('recurso', '?')} ({sec}): linha {np.round(a).tolist()}→{np.round(b).tolist()}"
    secs = ", ".join(sorted({m.barras[f]["secao"] for f in ja})) or "?"
    if br.get("manter") and ja:
        return [adicionar_barra(m, m.barras[f]["i"], m.barras[f]["j"], sec) for f in ja], []
    return [], [f"{txt} já é de outro membro ({secs}) — dois perfis sobrepostos no SOLIDWORKS; ficou o primeiro"]
