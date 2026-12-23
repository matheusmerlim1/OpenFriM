"""Guarda-corpo "só como peso" (nucleo/guarda_corpo.py, gc_analise = "peso"): como o usuário faz no SAP2000 para
plataformas — o guarda-corpo não entra como estrutura, só o peso dele. Nenhuma barra é criada: o peso dos perfis que
seriam gerados (γ do material × área × comprimento de cada poste, corrimão, travessa e rodapé) dividido pelo
comprimento da linha do piso (w, N/mm = kN/m, gravidade) vira carga distribuída nas barras que estão sob a linha,
no padrão de peso próprio (DEAD ou o 1º com peso próprio).

Trecho da linha SEM barra embaixo (22/dez — antes ficava sem carga): o peso dele (w × comprimento) vai como carga
concentrada nos apoios mais próximos AO LONGO da linha — a ponta do trecho coberto por barra (nó, se a ponta da
barra cair ali; senão carga pontual na barra) ou um nó que está na linha: metade para cada lado se há apoio dos dois
lados (vão simples), tudo no único lado se for balanço. Assim a carga total = peso do guarda-corpo, sempre. Sem
barra e sem nó na linha (ou numa das polilinhas): erro, a feature continua como estava.

A feature guarda o que pôs (gc_padrao, gc_w = w, gc_cargas = "b:barra;n:nó:N;p:barra:dist:N;…") para tirar ao
refazer, apagar ou passar para "como estrutura" (gancho antes_de_remover do trelica3d)."""
from __future__ import annotations

import numpy as np

from nucleo import guarda_corpo as GC

GAMA_ACO = 7.69729e-5                          # N/mm³ (o mesmo do aço da biblioteca)


def _gama(m, s: dict) -> float:
    return float(m.materiais.get(s.get("Material"), {}).get("gama", 0.0) or 0.0) or GAMA_ACO


def peso_total(m, t: dict, segs: list) -> float:
    """Peso (N) dos perfis do guarda-corpo, sem criar nada no modelo (seções do modelo/catálogo/paramétricas)."""
    from nucleo.trelica_perfis import secao_dict
    mat = t.get("material") or None
    cache: dict = {}
    W = 0.0
    for a, b, papel in segs:
        nome = str(t.get(f"p_{papel}", GC.PADRAO.get(f"p_{papel}", "")))
        if nome not in cache:
            s = secao_dict(m, nome, mat)
            cache[nome] = _gama(m, s) * float(s.get("Area", 0.0) or 0.0)
        W += cache[nome] * float(np.linalg.norm(np.asarray(b, float) - np.asarray(a, float)))
    return W


def padrao_peso(m) -> str:
    """Padrão do peso próprio: DEAD, senão o 1º com peso próprio; nenhum: cria DEAD."""
    if "DEAD" in m.padroes:
        return "DEAD"
    p = next((n for n, x in m.padroes.items() if x.peso_proprio), None)
    if p is None:
        from nucleo.sap.modelo_sap import Padrao
        m.padroes["DEAD"] = Padrao("DEAD", 1.0)
        p = "DEAD"
    return p


def _alvo(m, f: int, d: float) -> tuple:
    """Ponto da barra f a d mm do nó I: o nó, se cair na ponta; senão a barra (carga pontual)."""
    b = m.barras[f]
    L = float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))
    return ("n", b["i"]) if d <= GC.TOL else ("n", b["j"]) if d >= L - GC.TOL else ("p", f, round(float(d), 3))


def _cadeia(m, pts: list, fechada: bool, fs: list, I, J, nos: list, X) -> tuple[list, list, float]:
    """Uma polilinha: trechos com barra [(barra, a, b)] (mm do nó I), apoios ao longo dela [(S0, S1, alvo em S0,
    alvo em S1)] (S = mm desde o início da polilinha; nó na linha = apoio de comprimento zero) e o comprimento."""
    dist, sup, off = [], [], 0.0
    for p, q in GC.trechos([np.asarray(x, float) for x in pts], fechada):
        L = float(np.linalg.norm(q - p))
        if L < GC.TOL:
            continue
        u = (q - p) / L
        if fs:
            si, sj = (I - p) @ u, (J - p) @ u
            di = np.linalg.norm(np.cross(I - p, u), axis=1)
            dj = np.linalg.norm(np.cross(J - p, u), axis=1)
            for k in np.nonzero((di <= GC.TOL) & (dj <= GC.TOL))[0]:
                lo, hi = max(min(si[k], sj[k]), 0.0), min(max(si[k], sj[k]), L)
                if hi - lo <= GC.TOL:
                    continue
                f = fs[int(k)]
                da, db = abs(lo - si[k]), abs(hi - si[k])                  # distâncias a partir do nó I
                dist.append((f, min(da, db), max(da, db)))
                sup.append((off + lo, off + hi, _alvo(m, f, da), _alvo(m, f, db)))
        if nos:
            s = (X - p) @ u
            d = np.linalg.norm((X - p) - np.outer(s, u), axis=1)
            for k in np.nonzero((s >= -GC.TOL) & (s <= L + GC.TOL) & (d <= GC.TOL))[0]:
                S = off + min(max(float(s[k]), 0.0), L)
                sup.append((S, S, ("n", nos[int(k)]), ("n", nos[int(k)])))
        off += L
    return dist, sup, off


def _vaos_sem_barra(sup: list, Lc: float, fechada: bool) -> list[tuple[float, list]]:
    """Trechos da polilinha sem apoio: [(comprimento, [alvos dos lados que têm apoio])]."""
    junt: list = []
    for S0, S1, a0, a1 in sorted(sup, key=lambda x: (x[0], x[1])):
        if junt and S0 <= junt[-1][1] + 1e-6:
            if S1 > junt[-1][1]:
                junt[-1][1], junt[-1][3] = S1, a1
        else:
            junt.append([S0, S1, a0, a1])
    vaos = [(b[0] - a[1], [a[3], b[2]]) for a, b in zip(junt, junt[1:])]
    if fechada:
        vaos.append((junt[0][0] + Lc - junt[-1][1], [junt[-1][3], junt[0][2]]))
    else:
        vaos += [(junt[0][0], [junt[0][2]]), (Lc - junt[-1][1], [junt[-1][3]])]
    return [(g, al) for g, al in vaos if g > 1e-6]


def distribuir(m, linhas: list, w: float, fora=(), sem_nos=()) -> tuple[list, dict, float]:
    """Onde vai o peso w (N/mm) da linha: distribuída nos trechos com barra [(barra, a, b)], concentradas
    {alvo: N} (alvo = ("n", nó) ou ("p", barra, dist)) e o comprimento sem barra (mm). ValueError se uma polilinha
    não tem barra nem nó. Ligações (abraçadeiras, links curtos), as barras de `fora` e os nós de `sem_nos` não
    contam."""
    from nucleo.ligar_tubos import eh_ligacao
    fora = set(fora)
    fs = [f for f in m.barras if f not in fora and not eh_ligacao(m, f)]
    I = np.array([m.juntas[m.barras[f]["i"]] for f in fs], float).reshape(-1, 3)
    J = np.array([m.juntas[m.barras[f]["j"]] for f in fs], float).reshape(-1, 3)
    sem_nos = set(sem_nos)
    nos = [j for j in m.juntas if j not in sem_nos]
    X = np.array([m.juntas[j] for j in nos], float).reshape(-1, 3)
    dist, conc, sem = [], {}, 0.0
    for pts, fechada in linhas:
        d, sup, Lc = _cadeia(m, pts, fechada, fs, I, J, nos, X)
        if Lc <= 0:
            continue
        if not sup:
            raise ValueError("só como peso: não há barra nem nó sob a linha para receber o peso do guarda-corpo"
                             + (f" (polilinha de {Lc / 1000:.2f} m)".replace(".", ",") if len(linhas) > 1 else ""))
        dist += d
        for g, alvos in _vaos_sem_barra(sup, Lc, fechada):
            sem += g
            for a in alvos:
                conc[a] = conc.get(a, 0.0) + w * g / len(alvos)
    return dist, conc, sem


def trechos_sob_linha(m, linhas: list, fora=()) -> list[tuple[int, float, float]]:
    """(barra, a, b) — trechos das barras do modelo que ficam sobre a linha (colinear, a ≤ 1 mm), em mm a partir do
    nó I da barra."""
    try:
        return distribuir(m, linhas, 0.0, fora)[0]
    except ValueError:
        return []


def aplicar(m, t: dict, segs: list, linhas: list, remover) -> list[int]:
    """Gera "só como peso": calcula e confere tudo (erro antes de mexer), tira as barras/cargas anteriores
    (remover = trelica3d.remover_barras — emenda a viga que os postes partiam) e põe a carga. Devolve []."""
    from nucleo.edicao.links_cargas import carga_distribuida, carga_nodal
    from nucleo.linha_tempo import carga
    from nucleo.sap.constantes import DIRECOES
    from nucleo.sap.modelo_sap import CargaPonto
    W = peso_total(m, t, segs)
    Ll = GC.comprimento(linhas)
    if Ll <= 0:
        raise ValueError("linha do guarda-corpo sem comprimento")
    w = W / Ll
    meus = set(t.get("barras", []))                              # erro antes de mexer (sem as barras dele e os nós
    so_meus = {b[q] for f, b in m.barras.items() if f in meus for q in ("i", "j")} - \
        {b[q] for f, b in m.barras.items() if f not in meus for q in ("i", "j")} - \
        {lk[q] for lk in m.links.values() for q in ("i", "j")} - {n for a in m.areas.values() for n in a["nos"]}
    distribuir(m, linhas, w, fora=meus, sem_nos=so_meus)        # que saem com elas)
    t.pop("_aviso", None)
    remover(m, t)
    aviso = t.pop("_aviso", "")                                  # da emenda da viga (guarda_corpo.emendar_partidos)
    dist, conc, sem = distribuir(m, linhas, w)                   # de novo: a viga pode ter sido emendada
    p = padrao_peso(m)
    ids = []
    for f, a, b in dist:
        carga_distribuida(m, p, f, "Gravity", w, a=a, b=b)
        ids.append(f"b:{f}")
    for alvo, P in conc.items():
        if alvo[0] == "n":
            carga_nodal(m, p, alvo[1], (0.0, 0.0, -P, 0.0, 0.0, 0.0))
            ids.append(f"n:{alvo[1]}:{P:.9g}")
        else:
            m.padroes[p].pontos.append(CargaPonto(alvo[1], np.asarray(DIRECOES["Gravity"], float).copy(), alvo[2], P))
            carga(m, p)
            ids.append(f"p:{alvo[1]}:{alvo[2]:.3f}:{P:.9g}")
    if sem > GC.TOL:
        Pc = sum(conc.values())
        aviso = "; ".join(x for x in (aviso, (
            f"{sem / 1000:.2f} m da linha sem barra embaixo — o peso desse trecho ({Pc / 1000:.3f} kN) foi como "
            f"carga concentrada em {len(conc)} ponto(s) nos apoios mais próximos ao longo da linha"
        ).replace(".", ",")) if x)
    if aviso:
        t["_aviso"] = aviso
    t.update(gc_w=float(w), gc_padrao=p, gc_cargas=";".join(dict.fromkeys(ids)), gc_peso=float(W),
             gc_conc=float(sum(conc.values())))
    t["barras"] = []
    return []


def _igual(x: float, y: float, rel: float = 1e-9) -> bool:
    return abs(float(x) - float(y)) <= rel * max(1.0, abs(float(y)))


def tirar(m, t: dict) -> int:
    """Tira as cargas que a feature pôs no modo "só peso" (gancho antes de remover/refazer). Devolve quantas.
    gc_cargas: "b:barra" (distribuída w = gc_w), "n:nó:N" (nodal; "n:nó" dos arquivos de antes = gc_w) e
    "p:barra:dist:N" (pontual na barra) — cada concentrada tira uma carga igual só."""
    ids = [x.split(":") for x in str(t.get("gc_cargas", "") or "").split(";") if ":" in x]
    pad = m.padroes.get(str(t.get("gc_padrao", "") or ""))
    w = float(t.get("gc_w", 0.0) or 0.0)
    n = 0
    if ids and pad is not None and w:
        bs = {int(x[1]) for x in ids if x[0] == "b"}
        antes = len(pad.barras) + len(pad.nos) + len(pad.pontos)
        pad.barras = [c for c in pad.barras if not (c.barra in bs and float(np.asarray(c.direcao)[2]) < 0 and
                                                    all(_igual(q, w) and _igual(r, w) for _, _, q, r in c.trechos))]
        for x in ids:
            if x[0] == "n":
                j, P = int(x[1]), float(x[2]) if len(x) > 2 else w
                k = next((k for k, (jj, F) in enumerate(pad.nos) if jj == j and _igual(-float(F[2]), P, 1e-6)), None)
            elif x[0] == "p":
                f, d, P = int(x[1]), float(x[2]), float(x[3])
                k = next((k for k, c in enumerate(pad.pontos) if c.barra == f and abs(c.dist - d) <= 1e-3 and
                          float(np.asarray(c.direcao)[2]) < 0 and _igual(c.P, P, 1e-6)), None)
            else:
                continue
            if k is not None:
                (pad.nos if x[0] == "n" else pad.pontos).pop(k)
        n = antes - len(pad.barras) - len(pad.nos) - len(pad.pontos)
    t.update(gc_w=0.0, gc_padrao="", gc_cargas="", gc_conc=0.0)
    return n
