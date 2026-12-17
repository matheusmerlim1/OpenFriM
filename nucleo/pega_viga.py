"""Pega viga (pedido de 17/dez: "modelaria um sistema de tubos para fixar em um perfil metálico. esse perfil metálico
já estaria modelado antes"): grade de tubos de andaime presa por grampos de viga (beam clamp) num perfil I/H/W/U que
já está no modelo — para pendurar ou ancorar andaime numa viga de aço.

Em cada estação ao longo do trecho escolhido da viga, uma TRANSVERSAL (papel "travessa" do andaime) passa por fora da
mesa (embaixo da mesa de baixo, pendurado, ou em cima da mesa de cima), sobrando `pv_proj` além da ponta da mesa de
cada lado. No modo "alma" há também a fileira de DENTRO, entre as mesas, partida na alma (um pedaço de cada lado,
a `pv_folga_alma` da alma): a mesa fica presa entre as duas fileiras, como na obra. LONGARINAS (papel "longarina")
correm ao longo da viga por fora das transversais, presas nelas por abraçadeira ortogonal (RA) — o mecanismo do
andaime (nucleo.andaime_exc.ligar, pares longarina–travessa). Cada estação ganha um par de GRAMPOS DE VIGA, um em cada
ponta da mesa: link (rígido ou rotulado) do nó do tubo ao nó no eixo da viga, que é partida ali; ao refazer/apagar a
feature os links saem e a viga volta a ser uma barra só (_emendar).

A geometria segue as medidas reais do perfil (d, bf, tf, tw da seção, ponto de inserção e giro da barra — os eixos
de nucleo.perfil_3d): os tubos ficam encostados na mesa (+ `pv_folga`), nunca atravessam a alma; nucleo.pega_viga_conf
confere cada tubo da feature (incluídos à mão também) contra mesas e alma e diz quando falta espaço para o grampo.
Coordenadas locais: x ao longo da viga (do nó i), y no eixo local 3 (largura da mesa), z no eixo local 2 (altura)."""
from __future__ import annotations

import numpy as np

from nucleo import pega_viga_grelha as PG

TIPO = "pegaviga"
NOMES = {TIPO: "Pega viga"}
CONTINUOS = {TIPO: set()}                  # tudo de tubo e abraçadeira: as rótulas vão para as abraçadeiras
LADOS = {"baixo": "Embaixo (pendurado)", "cima": "Em cima da viga"}
MODOS = {"alma": "Partidas na alma (2 fileiras)", "passa": "Inteiras, por fora da mesa"}
LONG_LADOS = {"ambos": "Dos dois lados", "mais": "Só do lado +3", "menos": "Só do lado −3"}
LIGACOES = {"rigido": "Rígido (link travado)", "rotulado": "Rotulado (flexão livre)"}
PROPS = {"rigido": ("GRAMPO_VIGA", [True] * 6), "rotulado": ("GRAMPO_VIGA_ROT", [True, True, True, True, None, None])}
FORMAS = {"I/Wide Flange": "I", "Channel": "U"}
PADRAO = dict(pv_ax=0.0, pv_ay=0.0, pv_az=0.0, pv_bx=6000.0, pv_by=0.0, pv_bz=0.0, pv_secao="", pv_forma="I",
              pv_d=310.0, pv_bf=165.0, pv_tf=9.65, pv_tw=5.84, pv_ang=0.0, pv_card=10.0, pv_ini=0.0, pv_fim=0.0,
              pv_lado="baixo", pv_modo="alma", pv_n=3, pv_esp=1000.0, pv_proj=300.0, pv_folga=0.0,
              pv_folga_alma=10.0, pv_long_n=1, pv_long_lado="ambos", pv_long_y=0.0, pv_long_esp=150.0,
              pv_long_sobra=150.0, pv_grampo=80.0, pv_ligacao="rigido", **PG.PADRAO)
TXT = ("pv_secao", "pv_forma", "pv_lado", "pv_modo", "pv_long_lado", "pv_ligacao") + PG.TXT
NUM = tuple(k for k in PADRAO if k not in TXT)
TOL = 1.0                                  # mm
TOL_COLISAO = 0.5                          # mm: encostado não é colisão
LIGA = PG.LIGA                             # pares com abraçadeira (nucleo.andaime_formas.ligar)
n_feixe = PG.n_feixe                       # feixe de cada tubo (nucleo.andaime.n_feixe)


def _p(t: dict, k: str):
    return t.get(k, PADRAO[k])


def _f(t: dict, k: str) -> float:
    return float(_p(t, k))


def _n(t: dict, k: str) -> int:
    return int(round(_f(t, k)))


# ---- viga ---------------------------------------------------------------------------------------------------------
def viga_inteira(m, f: int) -> tuple[np.ndarray, np.ndarray]:
    """Pontas (no sentido da barra f) da viga a que f pertence: as barras alinhadas com ela, encadeadas pelos nós, de
    mesma seção, inserção e giro — a viga partida (nos grampos de outro pega viga, num apoio…) conta inteira."""
    b0 = m.barras[f]
    a, c = (np.asarray(m.juntas[b0[q]], float) for q in ("i", "j"))
    u = (c - a) / np.linalg.norm(c - a)
    igual = [g for g, b in m.barras.items() if all(b.get(k) == b0.get(k) for k in ("secao", "cardinal", "ang"))
             and all(np.linalg.norm(np.cross(np.asarray(m.juntas[b[q]], float) - a, u)) <= TOL for q in ("i", "j"))]
    nos, feitas, novo = {b0["i"], b0["j"]}, {f}, True
    while novo:
        novo = False
        for g in igual:
            if g not in feitas and (m.barras[g]["i"] in nos or m.barras[g]["j"] in nos):
                feitas.add(g)
                nos |= {m.barras[g]["i"], m.barras[g]["j"]}
                novo = True
    s = [float((np.asarray(m.juntas[n], float) - a) @ u) for n in nos]
    return a + min(s) * u, a + max(s) * u


def dados_da_barra(m, f: int) -> dict:
    """Parâmetros pv_* da viga da barra f do modelo (eixo da viga inteira, seção, ponto de inserção e giro). Erro se
    não é perfil."""
    b = m.barras[f]
    s = m.secoes.get(b["secao"], {})
    forma = FORMAS.get(str(s.get("Shape", "")), "caixa")
    if str(s.get("Shape", "")) in ("Pipe", "Circle") or float(s.get("t3", 0) or 0) <= 0:
        raise ValueError(f"a barra {f} ({b['secao']}) não é um perfil (I, H, W, U…) — escolha a viga de aço")
    a, c = viga_inteira(m, f)
    d, bf = float(s["t3"]), float(s.get("t2", 0) or 0) or float(s["t3"])
    return dict(pv_ax=a[0], pv_ay=a[1], pv_az=a[2], pv_bx=c[0], pv_by=c[1], pv_bz=c[2], pv_secao=str(b["secao"]),
                pv_forma=forma, pv_d=d, pv_bf=bf, pv_tf=float(s.get("tf", 0) or 0) or 0.08 * max(d, bf),
                pv_tw=float(s.get("tw", 0) or 0) or 0.06 * max(d, bf), pv_ang=float(b.get("ang", 0.0) or 0.0),
                pv_card=float(b.get("cardinal", 10) or 10))


def barras_da_viga(m, t: dict, fora=()) -> list[int]:
    """Barras do modelo sobre o eixo guardado da viga (a viga pode estar partida nos grampos), fora da feature."""
    a, b = eixo(t)[:2]
    L = float(np.linalg.norm(b - a))
    u = (b - a) / L
    fora, out = set(fora), []
    from nucleo.ligar_tubos import eh_ligacao
    from nucleo.edicao.filtro_geo import nos_no_eixo
    perto = nos_no_eixo(m.juntas, a, u, L, TOL)     # filtro largo (numpy); o teste exato de antes decide
    for f, x in m.barras.items():
        if x["i"] not in perto or x["j"] not in perto or f in fora or eh_ligacao(m, f):
            continue
        ps = [np.asarray(m.juntas[x[q]], float) - a for q in ("i", "j")]
        if all(np.linalg.norm(np.cross(p, u)) <= TOL and -TOL <= float(p @ u) <= L + TOL for p in ps):
            out.append(f)
    return out


def atualizar_da_viga(m, t: dict) -> None:
    """Seção, giro e inserção relidos da viga do modelo (se ela ainda está no eixo guardado)."""
    fs = barras_da_viga(m, t, t.get("barras", []))
    if fs:
        d = dados_da_barra(m, fs[0])
        t.update({k: v for k, v in d.items() if k in ("pv_secao", "pv_forma", "pv_d", "pv_bf", "pv_tf", "pv_tw",
                                                      "pv_ang", "pv_card")})


def eixo(t: dict) -> tuple:
    """(a, b, x1, e2, e3, L): pontas da linha de nós da viga e os eixos locais dela (nucleo.perfil_3d)."""
    from nucleo.perfil_3d import eixos_barra
    a = np.array([_f(t, "pv_ax"), _f(t, "pv_ay"), _f(t, "pv_az")])
    b = np.array([_f(t, "pv_bx"), _f(t, "pv_by"), _f(t, "pv_bz")])
    L = float(np.linalg.norm(b - a))
    if L < TOL:
        raise ValueError("a viga do pega viga tem comprimento zero")
    x1, e2, e3 = eixos_barra(a, b, _f(t, "pv_ang"))
    return a, b, x1, e2, e3, L


def secao(t: dict) -> dict:
    """Medidas da seção no plano (y, z): caixa, mesas e alma; y = eixo local 3, z = eixo local 2, origem no nó."""
    from nucleo.perfil_3d import deslocamento_caixa
    forma = str(_p(t, "pv_forma"))
    d, bf, tf, tw = (_f(t, k) for k in ("pv_d", "pv_bf", "pv_tf", "pv_tw"))
    shape = {"I": "I/Wide Flange", "U": "Channel"}.get(forma, "Rectangular")
    cy, cz = deslocamento_caixa(_n(t, "pv_card"), {"Shape": shape, "t3": d, "t2": bf, "tf": tf, "tw": tw})
    yw = cy if forma == "I" else cy - bf / 2 + tw / 2 if forma == "U" else None
    return dict(cy=float(cy), cz=float(cz), d=d, bf=bf, tf=tf, tw=tw, forma=forma, yw=yw,
                ymin=float(cy) - bf / 2, ymax=float(cy) + bf / 2, zmin=float(cz) - d / 2, zmax=float(cz) + d / 2)


def partes(sc: dict) -> list[tuple]:
    """(nome, y0, y1, z0, z1) das partes do perfil: mesa de baixo, mesa de cima e alma (I e U); outros: a caixa."""
    if sc["yw"] is None:
        return [("perfil", sc["ymin"], sc["ymax"], sc["zmin"], sc["zmax"])]
    y0, y1, z0, z1, tf, tw = sc["ymin"], sc["ymax"], sc["zmin"], sc["zmax"], sc["tf"], sc["tw"]
    return [("mesa de baixo", y0, y1, z0, z0 + tf), ("mesa de cima", y0, y1, z1 - tf, z1),
            ("alma", sc["yw"] - tw / 2, sc["yw"] + tw / 2, z0 + tf, z1 - tf)]


# ---- geometria ----------------------------------------------------------------------------------------------------
def estacoes(t: dict, L: float) -> list[float]:
    """x das transversais: pv_n a pv_esp, centradas no trecho [pv_ini, pv_fim] (pv_fim 0 = até o fim da viga);
    pv_n = 0: quantas couberem no trecho a pv_esp."""
    ini, fim = _f(t, "pv_ini"), _f(t, "pv_fim") or L
    n, esp = _n(t, "pv_n"), _f(t, "pv_esp")
    if not 0 <= ini < fim <= L + TOL:
        raise ValueError(f"trecho {ini:g} a {fim:g} mm fora da viga (0 a {L:.0f} mm)")
    if n == 0 and esp > 0:
        n = int((fim - ini + TOL) // esp) + 1
    if n < 1 or (n > 1 and esp <= 0):
        raise ValueError("precisa de pelo menos 1 transversal e espaçamento maior que zero")
    if (n - 1) * esp > fim - ini + TOL:
        raise ValueError(f"{n} transversais a {esp:g} mm ({(n - 1) * esp:g} mm) não cabem no trecho de "
                         f"{fim - ini:g} mm")
    meio = (ini + fim) / 2
    return [meio + (k - (n - 1) / 2) * esp for k in range(n)]


def geometria(t: dict) -> dict:
    """Tubos e grampos em coordenadas locais (x, y, z): {"segs": [(p, q, papel, fileira)], "grampos": [(ponto no
    tubo, ponto no eixo da viga, lado, fileira)], "sc": seção, "xs", "zs": cotas das fileiras, "pontas": (y−, y+)}."""
    a, b, x1, e2, e3, L = eixo(t)
    sc = secao(t)
    D, proj, folga, fa = float(t.get("diametro", 48.3)), _f(t, "pv_proj"), _f(t, "pv_folga"), _f(t, "pv_folga_alma")
    alma = _p(t, "pv_modo") == "alma"
    if alma and sc["yw"] is None:
        raise ValueError("partir na alma só em perfil I/H/W ou U — use \"Inteiras, só por fora da mesa\"")
    if folga < 0 or proj < 0:
        raise ValueError("folga e ponta além da mesa não podem ser negativas")
    sg = -1.0 if _p(t, "pv_lado") == "baixo" else 1.0
    z_o, z_i, z_l = PG.cotas(t, sc, D, folga, sg)              # fora (na mesa), dentro (entre as mesas), longarinas
    pd = PG.proj_dentro(t, proj)
    y0, y1 = sc["ymin"] - proj, sc["ymax"] + proj
    y0d, y1d = sc["ymin"] - pd, sc["ymax"] + pd
    xs = estacoes(t, L)
    segs, grampos = [], []
    pedacos = []
    if alma:
        e, d_ = sc["yw"] - sc["tw"] / 2 - fa, sc["yw"] + sc["tw"] / 2 + fa
        pedacos = [(y0d, e, -1.0)] if e - sc["ymin"] >= D else []
        pedacos += [(d_, y1d, 1.0)] if sc["ymax"] - d_ >= D else []
    g = _f(t, "pv_grampo")
    for x in xs:
        segs.append(((x, y0, z_o), (x, y1, z_o), "travessa", "fora"))
        segs += [((x, p, z_i), (x, q, z_i), "travessa", "dentro") for p, q, _ in pedacos]
        for lado in (-1.0, 1.0):
            yg = (sc["ymax"] + g / 2) if lado > 0 else (sc["ymin"] - g / 2)
            grampos.append(((x, yg, z_o), (x, 0.0, 0.0), lado, "fora"))
            if any(s == lado and min(p, q) <= yg <= max(p, q) for p, q, s in pedacos):
                grampos.append(((x, yg, z_i), (x, 0.0, 0.0), lado, "dentro"))
    yc = sc["yw"] if sc["yw"] is not None else sc["cy"]
    lados = {"ambos": (-1.0, 1.0), "mais": (1.0,), "menos": (-1.0,)}[str(_p(t, "pv_long_lado"))]
    sobra = _f(t, "pv_long_sobra")
    dentro = _p(t, "pv_long_pos") == "dentro"
    for lado in lados:
        borda = (sc["ymax"] - yc if lado > 0 else yc - sc["ymin"]) + (pd if dentro else proj) - D
        y_1 = _f(t, "pv_long_y") or borda
        for k in range(_n(t, "pv_long_n")):
            y = yc + lado * (y_1 - k * _f(t, "pv_long_esp"))
            segs.append(((xs[0] - sobra, y, z_l), (xs[-1] + sobra, y, z_l), "longarina",
                         "longarina dentro" if dentro else "longarina"))
    segs += PG.montantes(t, sc, xs, z_o, D, folga, sg)
    return {"segs": segs, "grampos": grampos, "sc": sc, "xs": xs, "zs": (z_o, z_i, z_l), "pontas": (y0, y1),
            "pontas_dentro": (y0d, y1d), "D": D, "quadro": (a, x1, e3, e2, L)}


def mundo(q: tuple, x1, e3, e2, a) -> np.ndarray:
    """Ponto local (x, y, z) no espaço."""
    return a + q[0] * x1 + q[1] * e3 + q[2] * e2


def local(p, quadro) -> np.ndarray:
    a, x1, e3, e2, _ = quadro
    d = np.asarray(p, float) - a
    return np.array([d @ x1, d @ e3, d @ e2])


def segmentos(t: dict, m=None) -> list:
    """Segmentos (a, b, papel) da feature no espaço (nucleo.trelica3d.segmentos chama aqui por andaime_formas);
    com o modelo, relê antes a seção/giro da viga."""
    if m is not None:
        atualizar_da_viga(m, t)
    g = geometria(t)
    a, x1, e3, e2, _ = g["quadro"]
    return [(mundo(p, x1, e3, e2, a), mundo(q, x1, e3, e2, a), papel) for p, q, papel, _ in g["segs"]]


def deslocamentos(tubos: dict, d_ref: float, diametro) -> dict:
    """Os tubos já são desenhados no lugar real (encostados na mesa e uns nos outros): deslocamento zero — mas não
    vazio, para nucleo.trelica3d.gerar pôr as abraçadeiras (nucleo.andaime_exc.ligar)."""
    return {k: np.zeros(3) for k in tubos}


def resumo(t: dict) -> dict:
    """{"travessa": n, "longarina": n, "grampos": pares de grampo de viga} (+ "montante": n, se houver) — para o
    texto do painel e os testes."""
    g = geometria(t)
    out = {"travessa": 0, "longarina": 0}
    for _, _, papel, _ in g["segs"]:
        out[papel] = out.get(papel, 0) + 1
    out["grampos"] = len({(x[0][0], x[2]) for x in g["grampos"]})
    return out


# ---- grampos de viga no modelo ------------------------------------------------------------------------------------
def _meus_links(m, nos: set) -> list[int]:
    nomes = {n for n, _ in PROPS.values()}
    return [k for k, lk in m.links.items() if lk.get("prop") in nomes and (lk["i"] in nos or lk["j"] in nos)]


def _emendar(m, n: int) -> None:
    """Junta de volta as duas barras da viga partidas no nó n (só se nada mais usa o nó e as duas são iguais)."""
    from nucleo.modelador import remover_barra, remover_no
    fs = [f for f, b in m.barras.items() if n in (b["i"], b["j"])]
    if len(fs) != 2 or n in m.restricoes or any(n in (lk["i"], lk["j"]) for lk in m.links.values()) or \
            any(n in a["nos"] for a in m.areas.values()):
        return
    f1 = next((f for f in fs if m.barras[f]["j"] == n), None)
    f2 = next((f for f in fs if m.barras[f]["i"] == n), None)
    if f1 is None or f2 is None or f1 == f2:
        return
    b1, b2 = m.barras[f1], m.barras[f2]
    if any(b1.get(k) != b2.get(k) for k in ("secao", "cardinal", "ang")) or b1["rel_j"] or b2["rel_i"]:
        return
    if any(j == n for p in m.padroes.values() for j, _ in p.nos) or \
            any(c.barra in (f1, f2) for p in m.padroes.values() for c in list(p.barras) + list(p.pontos)):
        return
    pa, pn, pb = (np.asarray(m.juntas[x], float) for x in (b1["i"], n, b2["j"]))
    u = (pb - pa) / np.linalg.norm(pb - pa)
    if np.linalg.norm(np.cross(pn - pa, u)) > TOL:
        return
    b1["j"], b1["rel_j"] = b2["j"], b2["rel_j"]
    remover_barra(m, f2)
    remover_no(m, n)


def remover_grampos(m, t: dict) -> None:
    """Tira os grampos de viga da feature (links dos nós dela) e emenda a viga onde foi partida para eles."""
    from nucleo.modelador import remover_link
    nos = {m.barras[f][q] for f in t.get("barras", []) if f in m.barras for q in ("i", "j")}
    viga = set()
    for k in _meus_links(m, nos):
        lk = m.links[k]
        viga.add(lk["j"] if lk["i"] in nos else lk["i"])
        remover_link(m, k)
    for n in viga - nos:
        if n in m.juntas:
            _emendar(m, n)


def grampos(m, t: dict) -> list[int]:
    """Põe os grampos de viga (chamada por nucleo.trelica3d.gerar depois de gerar os tubos e as abraçadeiras): em
    cada ponto, nó no tubo (partido ali) e nó no eixo da viga (partida ali), ligados por link GRAMPO_VIGA. Guarda em
    t["_aviso"] os avisos da conferência física. Devolve as barras da feature."""
    from nucleo.andaime_exc import barras_por_tubo
    from nucleo.ligar_tubos import _no_no_tubo
    from nucleo.modelador import adicionar_link, definir_prop_link
    g = geometria(t)
    a, x1, e3, e2, L = g["quadro"]
    lig = str(_p(t, "pv_ligacao")) if _p(t, "pv_ligacao") in PROPS else "rigido"
    for nome, gdl in (PROPS["rigido"], PROPS[lig]):
        if nome not in m.props_link:
            definir_prop_link(m, nome, gdl)
    prop = PROPS[lig][0]
    from nucleo import trelica3d as T3
    tubos = [(np.asarray(p, float), np.asarray(q, float), papel) for p, q, papel, _ in T3.tubos(m, t)]
    vivas = barras_por_tubo(m, tubos, t["barras"])
    viga = barras_da_viga(m, t, t["barras"])
    soltos = 0
    for q_tubo, q_viga, _, fila in g["grampos"]:
        pt, pv_ = mundo(q_tubo, x1, e3, e2, a), mundo(q_viga, x1, e3, e2, a)
        k = next((i for i, (p, q, _) in enumerate(tubos) if vivas[i] and _no_trecho(p, q, pt)), None)
        if k is None:                                          # tubo removido à mão / sem espaço para o grampo
            continue
        p, q, _ = tubos[k]
        u = (q - p) / np.linalg.norm(q - p)
        n_t = _no_no_tubo(m, vivas[k], p, u, float((pt - p) @ u), TOL)
        if not viga or not any(_sobre(m, f, pv_) for f in viga):
            soltos += 1
            continue
        n_v = _no_no_tubo(m, viga, a, x1, float((pv_ - a) @ x1), TOL)
        adicionar_link(m, n_t, n_v, PROPS["rigido"][0] if fila == "dentro" else prop)   # o pedaço de dentro só
        # se prende no grampo: rotulado, giraria solto (matriz singular)
    t["barras"] = list(dict.fromkeys(t["barras"] + [f for fs in vivas for f in fs]))
    from nucleo.pega_viga_conf import avisos
    av = avisos(t, [(p, q, papel) for p, q, papel in tubos])
    if soltos:
        av.insert(0, f"{soltos} grampo(s) sem a viga no ponto — não ligados")
    t["_aviso"] = "; ".join(av)
    return t["barras"]


def _sobre(m, f: int, p) -> bool:
    return _no_trecho(*(np.asarray(m.juntas[m.barras[f][q]], float) for q in ("i", "j")), p)


def _no_trecho(a, b, p) -> bool:
    """O ponto p está no segmento a–b (tolerância TOL)?"""
    L = float(np.linalg.norm(b - a))
    u = (b - a) / L
    s = float((p - a) @ u)
    return -TOL <= s <= L + TOL and float(np.linalg.norm(p - a - s * u)) <= TOL
