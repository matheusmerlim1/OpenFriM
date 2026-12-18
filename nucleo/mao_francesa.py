"""Mão francesa de tubos (pedido de 17/dez: "altera a quantidade de tubo, a repetição, os tubos de reforço se for
preciso, distância entre eles"): braço em balanço de andaime que sai de uma torre/coluna — uma VIGA horizontal (feixe
de N tubos empilhados a um passo, 50 mm por padrão), uma INCLINADA (feixe de tubos) da torre até a região da ponta
da viga, por baixo (escora) ou por cima (tirante), PENDURAIS verticais ligando a inclinada à viga e TRANSVERSAIS no
ponto de carga, que atravessam todas as mãos francesas repetidas ao longo da torre (quantidade e distância entre
elas), numa face ou nas duas (espelhadas do outro lado da torre).

É um tipo de feature do pau de carga/andaime (nucleo.trelica3d, tipo "mao"): a feature guarda os parâmetros, gera as
barras e vale tudo o que vale no andaime — tubos afastados com abraçadeira (como na obra), edição tubo a tubo
(Ajustar/Remover/Incluir tubo), cargas que sobrevivem a refazer, .$2k. Reforço = mais tubos no feixe (viga,
inclinada, pendural, transversal), mais pendurais ou mais transversais.

Feixe: UMA barra com a seção de N tubos no centro do feixe (nucleo.feixe_conjunto: ação conjunta com Steiner e
verificação das abraçadeiras paralelas; sem ação conjunta, área e inércias somadas) — a mesma regra do andaime.

O braço vem de uma linha do esboço (início = na torre, fim = ponta; vale a projeção horizontal) ou da origem e do
ângulo em planta digitados. Segmentos (a, b, papel) no eixo, todos no plano vertical da mão francesa (a = ponta da
torre na viga e na inclinada); com tubos afastados cada papel é deslocado (deslocamentos): viga no lugar, pendural
de um lado da viga, inclinada do outro, transversal apoiada em cima do feixe da viga."""
from __future__ import annotations

import math

import numpy as np

from nucleo import mao_francesa_extra as MX
from nucleo import mao_francesa_pos as MP

TIPO = "mao"
NOMES = {TIPO: "Mão francesa"}
CONTINUOS = {TIPO: {"viga", "transversal", "transv_inf", "coluna", "poste", "corrimao"}}   # demais: rotulados
PAPEIS = ("viga", "pendural", "transversal", "transv_inf", "coluna", "poste", "corrimao", "planta_inf")
# + "diagonal" (a inclinada) e "planta" (diagonal em planta): já são papéis do andaime
INCLINADA = {"baixo": "Escora por baixo (comprimida)", "cima": "Tirante por cima (tracionado)"}
MODOS_INC = {"altura": "Altura na torre", "angulo": "Ângulo com a horizontal"}
FACES = {"uma": "Uma face", "duas": "Duas faces (espelhada do outro lado da torre)"}
REPETIR = {"esq": "Para a esquerda (olhando para a ponta)", "dir": "Para a direita (olhando para a ponta)",
           "centro": "Centradas na linha/origem"}
LIGACOES = {"misto": "Viga engastada e inclinada rotulada na torre", "engaste": "Tudo engastado na torre",
            "rotula": "Tudo rotulado (precisa de travamento lateral)",
            "torre": "Ligar às barras existentes (torre/colunas) com abraçadeira", "nenhum": "Sem apoio (ligar depois)"}
LIGA = {("viga", "pendural"), ("viga", "diagonal"), ("viga", "transversal"), ("pendural", "diagonal"),
        ("viga", "transv_inf"), ("viga", "poste"), ("coluna", "viga"), ("coluna", "diagonal"), ("coluna", "corrimao"),
        ("poste", "corrimao"), ("transversal", "planta"), ("transv_inf", "planta_inf"), ("viga", "corrimao")}
PRIORIDADE = ("coluna", "viga", "pendural", "poste", "diagonal", "transversal", "transv_inf", "corrimao", "planta",
              "planta_inf")                                # o 1º do par é o tubo 1 (o que passa)
PADRAO = dict(mf_comp=1500.0, mf_dir=0.0, mf_ox=0.0, mf_oy=0.0, mf_oz=0.0, mf_inclinada="baixo", mf_modo="altura",
              mf_altura=1500.0, mf_angulo=45.0, mf_ponto=0.0, mf_n_viga=3, mf_n_inc=3, mf_passo=50.0, mf_pendurais=1,
              mf_pend_pos="", mf_n_pend=1, mf_transv=1, mf_n_transv=1, mf_transv_recuo=100.0, mf_transv_passo=500.0,
              mf_balanco=300.0, mf_qtd=2, mf_dist=1500.0, mf_repetir="esq", mf_faces="uma", mf_largura=1200.0,
              mf_ligacao="misto", mf_alcance=300.0, mf_sobra=100.0, **MX.PADRAO_X)
TXT = ("mf_inclinada", "mf_modo", "mf_pend_pos", "mf_repetir", "mf_faces", "mf_ligacao") + MX.TXT_X
NUM = tuple(k for k in PADRAO if k not in TXT)
_Z = np.array([0.0, 0.0, 1.0])


def _p(t: dict, k: str):
    return t.get(k, PADRAO[k])


def _n(t: dict, k: str) -> int:
    return int(round(float(_p(t, k))))


def braco(t: dict, linha: dict | None = None) -> tuple[np.ndarray, np.ndarray, float]:
    """(raiz na torre, direção horizontal do braço, comprimento): da linha do esboço (projeção horizontal; a cota é
    a do início) ou da origem, do ângulo em planta (graus a partir de X) e do comprimento digitados."""
    if linha is not None:
        a, b = np.asarray(linha["a"], float), np.asarray(linha["b"], float)
        h = (b - a) * np.array([1.0, 1.0, 0.0])
        L = float(np.linalg.norm(h))
        if L < 1.0:
            raise ValueError("a linha do braço é vertical ou tem comprimento zero — desenhe-a na horizontal")
        return a, h / L, L
    g = math.radians(float(_p(t, "mf_dir")))
    L = float(_p(t, "mf_comp"))
    if L <= 0:
        raise ValueError("o comprimento do braço tem de ser maior que zero")
    return np.array([_p(t, "mf_ox"), _p(t, "mf_oy"), _p(t, "mf_oz")], float), \
        np.array([math.cos(g), math.sin(g), 0.0]), L


def geometria(t: dict, linha: dict | None = None) -> dict:
    """Medidas da mão francesa (mm, graus) — valida os parâmetros: comprimento L, início x0 e inclinadas (H na torre,
    encontro xe, ângulo — nucleo.mao_francesa_extra), posições dos pendurais, das transversais e dos cabos,
    deslocamentos das repetições ao longo da torre. xe/H/ang = os da 1ª inclinada (texto do painel); pend_x = só os
    pendurais (mm da torre, na ordem dada — mf_pend_pos aceita ponto X, Y, Z: nucleo.mao_francesa_pos)."""
    R0, d, L = braco(t, linha)
    x0 = float(_p(t, "mf_inc_ini"))
    if not 0 <= x0 < L:
        raise ValueError(f"o início da inclinada ({x0:g} mm) tem de ficar no braço (até {L:.0f} mm)")
    incs = MX.inclinadas(t, L, x0, float(_p(t, "mf_ponto")), _p(t, "mf_modo"), float(_p(t, "mf_altura")),
                         float(_p(t, "mf_angulo")))
    xe = max((x for _, x, _ in incs), default=L)
    pos = MP.posicoes(_p(t, "mf_pend_pos"), R0, d)             # mm da torre ou ponto (x, y, z) projetado no eixo
    if not pos:
        n = _n(t, "mf_pendurais")
        if n < 0:
            raise ValueError("o número de pendurais não pode ser negativo")
        pos = [x0 + (xe - x0) * k / (n + 1) for k in range(1, n + 1)]
    if any(x >= L - 1.0 for x in pos):
        raise ValueError(f"pendural fora do braço (até {L:.0f} mm da torre)")
    cab = MX.cabos_pos(t, L, R0, d)
    pend_x = list(pos)
    pos = sorted(set(pos) | {x for x in cab if all(abs(x - p) > 1.0 for p in pos)})
    nt, rec, pt = _n(t, "mf_transv"), float(_p(t, "mf_transv_recuo")), float(_p(t, "mf_transv_passo"))
    trans = MX.transversais(t, L)
    if trans is None:
        trans = [L - rec - k * pt for k in range(max(nt, 0))]
        if rec < 0 or (nt > 1 and pt <= 0) or any(x <= 1.0 for x in trans):
            raise ValueError("as transversais não cabem no braço (recuo da ponta e distância entre elas)")
    q, dist = _n(t, "mf_qtd"), float(_p(t, "mf_dist"))
    if q < 1 or (q > 1 and dist <= 0):
        raise ValueError("a repetição precisa de pelo menos 1 mão francesa e distância maior que zero")
    rep = _p(t, "mf_repetir")
    offs = [(i - (q - 1) / 2) * dist if rep == "centro" else (-i if rep == "dir" else i) * dist for i in range(q)]
    for k in ("mf_n_viga", "mf_n_inc", "mf_n_pend", "mf_n_transv", "mf_n_col"):
        if _n(t, k) < 1:
            raise ValueError("cada feixe tem pelo menos 1 tubo")
    passo, D = float(_p(t, "mf_passo")), float(t.get("diametro", 48.3))
    if max(_n(t, "mf_n_viga"), _n(t, "mf_n_inc"), _n(t, "mf_n_transv")) > 1 and passo < D - 1e-6:
        raise ValueError(f"passo do feixe ({passo:g} mm) menor que o Ø do tubo ({D:g} mm): os tubos se atravessam")
    duas = _p(t, "mf_faces") == "duas"
    if duas and float(_p(t, "mf_largura")) <= 0:
        raise ValueError("duas faces: a largura da torre tem de ser maior que zero")
    MX.guarda(t)                                                # valida o guarda-corpo
    H, ang = (incs[0][0], incs[0][2]) if incs else (0.0, 0.0)
    faces = [(R0, d)] + ([(R0 - d * float(_p(t, "mf_largura")), -d)] if duas else [])
    return dict(R0=R0, d=d, L=L, x0=x0, xe=xe, H=H, ang=ang, incs=incs, pend=pos, pend_x=pend_x, trans=trans,
                cabos=cab, offs=offs, duas=duas, faces=faces, sinal=1.0 if _p(t, "mf_inclinada") == "cima" else -1.0)


def segmentos(t: dict, linha: dict | None = None) -> list:
    """Segmentos (a, b, papel) no eixo (nucleo.trelica3d.segmentos chama aqui). Tubos afastados: pendural com as
    pontas `mf_sobra` além dos feixes e transversal inteira; no eixo: pendural de eixo a eixo e transversal partida
    em cada viga (os nós ficam em comum). Pendural sem inclinada em cima: montante curto no feixe da viga."""
    g = geometria(t, linha)
    afast = bool(t.get("afastados", False))
    d, L, sg, x0 = g["d"], g["L"], g["sinal"], g["x0"]
    s = np.cross(_Z, d)                                    # ao longo da torre (esquerda de quem olha a ponta)
    passo, D, sobra = float(_p(t, "mf_passo")), float(t.get("diametro", 48.3)), float(_p(t, "mf_sobra"))
    hv = (_n(t, "mf_n_viga") - 1) * passo / 2 + D / 2 + sobra
    meia_i = (_n(t, "mf_n_inc") - 1) * passo / 2 + D / 2
    bal = float(_p(t, "mf_balanco"))
    lados = {"cima": ["transversal"], "baixo": ["transv_inf"], "ambos": ["transversal", "transv_inf"]}[
        _p(t, "mf_transv_lado")]
    if not afast:
        lados = lados[:1]
    segs = []
    for R0, df in g["faces"]:
        for o in g["offs"]:
            R = R0 + s * o
            segs.append((R, R + df * L, "viga"))
            for H, xe, _ in g["incs"]:
                segs.append((R + df * x0 + _Z * sg * H, R + df * xe, "diagonal"))
            for x in g["pend"]:
                pb, topo = R + df * x, MX.topo_pendural(g["incs"], x0, x)
                if topo is None:
                    segs.append((pb + _Z * hv, pb - _Z * hv, "pendural"))
                    continue
                pi = pb + _Z * sg * topo[0]
                hi = meia_i / math.cos(math.radians(topo[1])) + sobra
                segs.append((pi + _Z * sg * hi, pb - _Z * sg * hv, "pendural") if afast else (pi, pb, "pendural"))
        os_ = sorted(g["offs"])
        for x in g["trans"]:
            base = R0 + df * x
            pts = [base + s * (os_[0] - bal)] + ([] if afast else [base + s * o for o in os_]) + \
                [base + s * (os_[-1] + bal)]
            for p in lados:                                     # a de baixo já sai no lugar (chave própria)
                dz = _Z * -(hv - sobra + D / 2) if p == "transv_inf" and afast else 0.0
                segs += [(a + dz, b + dz, p) for a, b in zip(pts[:-1], pts[1:]) if np.linalg.norm(b - a) > 1.0]
        segs += MX.planta(t, g, R0, df, s, afast, hv - sobra + 1.5 * D) + MX.extras(t, g, R0, df, s, afast, hv, D)
    return segs


def resumo(segs: list) -> dict:
    """{papel: quantidade de tubos} — texto da prévia e testes."""
    out: dict = {}
    for _, _, p in segs:
        out[p] = out.get(p, 0) + 1
    return out


def n_tubos(t: dict, papel: str) -> int:
    """Tubos do feixe de cada papel (viga, inclinada = "diagonal", pendural, transversal)."""
    k = {"viga": "mf_n_viga", "diagonal": "mf_n_inc", "pendural": "mf_n_pend", "transversal": "mf_n_transv",
         "transv_inf": "mf_n_transv", "coluna": "mf_n_col"}.get(papel)
    return _n(t, k) if k else 1


def secao(m, t: dict, papel: str, material: str | None = None) -> str:
    """Seção do feixe do papel: N tubos empilhados a mf_passo no plano vertical (eixo local 2) com ação conjunta
    (nucleo.feixe_conjunto), ou somados se o modelo pede sem ação conjunta; pendural: tubos somados."""
    from nucleo import andaime as A
    from nucleo import feixe_conjunto as FC
    n, D, tw = n_tubos(t, papel), float(t["diametro"]), float(t["parede"])
    if n > 1 and papel not in ("pendural", "coluna") and FC.ativo(m):
        A.dados_tubo(D, tw)                                    # valida o tubo
        return FC.secao(m, D, tw, [(k * float(_p(t, "mf_passo")), 0.0) for k in range(n)], material)
    return A.secao_tubo(m, D, tw, n, material)


def deslocador(t: dict):
    """Função de deslocamentos dos tubos afastados com a assinatura de nucleo.andaime_exc.deslocamentos (tubos,
    Ø de referência, Ø do tubo) → {chave: vetor}: viga no lugar; pendural ao lado da viga; inclinada do outro lado;
    transversal em cima do feixe da viga, coluna e postes do lado do pendural (a transversal de baixo e as diagonais
    em planta já saem no lugar de segmentos). O lado é o mesmo em todas as repetições e nas duas faces."""
    meia = (_n(t, "mf_n_viga") - 1) * float(_p(t, "mf_passo")) / 2

    def desl(tubos: dict, d_ref: float, diametro) -> dict:
        u = next((np.asarray(b, float) - np.asarray(a, float) for a, b, p in tubos.values() if p == "viga"),
                 np.array([1.0, 0, 0]))
        s = np.cross(_Z, u / np.linalg.norm(u))
        out = {}
        for k, (_, _, p) in tubos.items():
            e = (d_ref + float(diametro(k))) / 2
            out[k] = {"pendural": e * s, "diagonal": -e * s, "transversal": (meia + e) * _Z,
                      "coluna": e * s, "poste": e * s}.get(p, np.zeros(3))
        return out
    return desl


def ligar(m, t: dict, tubos: list, barras) -> tuple[list[int], list[int]]:
    """Abraçadeiras entre os tubos afastados nos pares da mão francesa (viga–pendural, viga–inclinada,
    viga–transversal, pendural–inclinada), pelo mecanismo do andaime (nucleo.andaime_exc.ligar)."""
    from nucleo import andaime_exc as AE
    D = max([float(t["diametro"])] + [float(aj[1]) for aj in t.get("ajustes", {}).values()])
    meia = (_n(t, "mf_n_viga") - 1) * float(_p(t, "mf_passo")) / 2
    return AE.ligar(m, tubos, barras, liga=LIGA, prioridade=PRIORIDADE, d_max=1.25 * max(2 * D, meia + D))


def _no_em(m, p, fs, tol: float = 1.0):
    return next((n for n in {m.barras[f][q] for f in fs if f in m.barras for q in ("i", "j")}
                 if np.linalg.norm(m.juntas[n] - p) <= tol), None)


def _barra_perto(m, p, fora: set, alcance: float):
    """(barra, ponto mais perto nela, distância) da barra do modelo (fora da feature) mais perto de p até `alcance`.
    Filtro numpy largo (todas as barras de uma vez) e a mesma conta de antes, na ordem do dicionário, só nas
    candidatas (18/dez: 0,08 s por raiz no andaime de 6 900 barras)."""
    melhor = None
    fs = [f for f in m.barras if f not in fora]
    if not fs:
        return None
    P = np.array([[m.juntas[m.barras[f][q]] for q in ("i", "j")] for f in fs], float)
    D = P[:, 1] - P[:, 0]
    Lv = np.sqrt(np.einsum("ij,ij->i", D, D))
    U = np.divide(D, Lv[:, None], out=np.zeros_like(D), where=Lv[:, None] > 0)
    s = np.clip(np.einsum("ij,ij->i", np.asarray(p, float) - P[:, 0], U), 0.0, Lv)
    W = np.asarray(p, float) - (P[:, 0] + U * s[:, None])
    cand = np.flatnonzero(np.einsum("ij,ij->i", W, W) <= (alcance + 0.01) ** 2)
    for k in cand:
        f = fs[k]
        b = m.barras[f]
        a, c = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
        L = float(np.linalg.norm(c - a))
        if L < 1e-9:
            continue
        u = (c - a) / L
        q = a + u * min(max(float((p - a) @ u), 0.0), L)
        dist = float(np.linalg.norm(p - q))
        if dist <= alcance and (melhor is None or dist < melhor[2]):
            melhor = (f, q, dist)
    return melhor


def _no_na_barra(m, f: int, q) -> int:
    """Nó no ponto q da barra f: a ponta, se estiver nela; senão parte a barra ali (o pedaço novo fica na feature
    dona da barra, se houver)."""
    from nucleo.esboco import esboco_do_modelo
    from nucleo.modelador import adicionar_no, partir_barra
    for k in ("i", "j"):
        if np.linalg.norm(m.juntas[m.barras[f][k]] - q) <= 1.0:
            return m.barras[f][k]
    n = adicionar_no(m, *q, tol=1.0)
    nova = partir_barra(m, f, n)
    for x in esboco_do_modelo(m).get("trelicas", []):
        if f in x.get("barras", []):
            x["barras"].append(nova)
    return n


def _rotulado(m, n: int) -> bool:
    """O tubo que chega no nó já tem rótula nessa ponta: o nó é engastado (a rótula do tubo faz o pino; nó rotulado
    com tubo rotulado gira solto — matriz singular)."""
    return any(b[f"rel_{q}"] for b in m.barras.values() for q in ("i", "j") if b[q] == n)


def apoios(m, t: dict, guardado: dict) -> list[int]:
    """Ligação na torre das raízes da viga e da inclinada (chamada por nucleo.trelica3d.gerar antes de pôr de volta
    as cargas): apoio conforme mf_ligacao, ou abraçadeira até a barra existente mais perto (torre/coluna) — sem
    barra ao alcance, viga engastada e inclinada rotulada (aviso em t["_aviso"]). Os apoios antigos das raízes não
    voltam (a feature refaz). Devolve as barras da feature."""
    from nucleo import trelica3d as T3
    from nucleo.ligar_tubos import _secao
    from nucleo.linha_tempo import apoio as apoio_tempo
    from nucleo.modelador import adicionar_barra, definir_apoio
    tubos = T3.tubos(m, t)
    raizes = [(np.asarray(a, float), p) for a, b, p, _ in tubos if p in ("viga", "diagonal")]
    if any(p == "coluna" for *_, p, _ in tubos):                 # mão francesa no próprio montante: o pé é a raiz
        raizes = [(min((np.asarray(a, float), np.asarray(b, float)), key=lambda q: q[2]), "coluna")
                  for a, b, p, _ in tubos if p == "coluna"]
    guardado["apoios"] = [(c, r) for c, r in guardado.get("apoios", [])
                          if not any(np.linalg.norm(c - a) <= 1.0 for a, _ in raizes)]
    modo, t["_aviso"] = _p(t, "mf_ligacao"), ""
    fora = set(t["barras"])
    sem = []
    for a, p in raizes:
        n = _no_em(m, a, t["barras"])
        if n is None:
            continue
        if modo == "torre":
            perto = _barra_perto(m, a, fora, float(_p(t, "mf_alcance")))
            if perto is not None:
                f, q, _ = perto
                nc = _no_na_barra(m, f, q)
                if nc != n:
                    sec = next(m.barras[g]["secao"] for g in t["barras"] if g in m.barras and n in
                               (m.barras[g]["i"], m.barras[g]["j"]))
                    nova = adicionar_barra(m, n, nc, _secao(m, sec))
                    t["barras"].append(nova)
                    fora.add(nova)
                continue
            sem.append(p)
        if modo == "nenhum":
            continue
        eng = modo == "engaste" or (modo in ("misto", "torre") and p in ("viga", "coluna")) or \
            (p != "coluna" and _rotulado(m, n))                # coluna: só ela segura o balanço (pé engastado)
        definir_apoio(m, n, (True,) * 6 if eng else (True, True, True, False, False, False))
        if t.get("t"):
            apoio_tempo(m, n, t["t"])
    if sem:
        t["_aviso"] = (f"{len(sem)} raiz(es) sem barra da torre a até {float(_p(t, 'mf_alcance')):g} mm — ficaram "
                       "apoiadas (viga engastada, inclinada rotulada)")
    t["barras"] += MX.cabos(m, t, geometria(t, _linha(m, t)), tubos)
    for f in t["barras"]:
        if t.get("t") and f in m.barras:
            m.barras[f]["t"] = t["t"]
    return t["barras"]


def _linha(m, t: dict):
    """Linha do esboço do braço (ou None: origem digitada)."""
    from nucleo.esboco import esboco_do_modelo
    ls = {ln["id"]: ln for ln in esboco_do_modelo(m)["linhas"]}
    return next((ls[i] for i in t.get("linhas", []) if i in ls), None)
