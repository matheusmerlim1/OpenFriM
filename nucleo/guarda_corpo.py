"""Guarda-corpo sobre linha (pedido de 22/dez: "adiciona um icone para modelar guarda corpo. seleciona uma linha que
pode ser criada ou criar a linha. e ele gera o guarda corpo . com isso pode ajustar tamanho altura, comprimento
maximo, pertfil").

A linha do esboço (uma ou várias, encadeadas pelas pontas: polilinha aberta ou fechada) é o PISO do guarda-corpo. Em
cada trecho reto os POSTES (papel "poste") ficam espaçados por igual, com vão ≤ `gc_vao`, sempre nas pontas e nos
cantos; o CORRIMÃO (papel "corrimao") fica no topo (`gc_h`), as TRAVESSAS (papel "travessao") nas alturas de
`gc_trav` (vazio = meia altura; "0" = sem) e o RODAPÉ (papel "rodape", `gc_rodape` = altura da peça, eixo na metade;
0 = sem). Corrimão, travessas e rodapé vão de poste a poste (rotulados nos postes se a feature for "rotuladas"); o
poste é contínuo (partido onde as travessas chegam). `gc_afast` desloca tudo em planta (+ à esquerda de quem anda do
início para o fim da linha, − à direita; nos cantos, em esquadria). Para cima = +Z global.

Linha inclinada (escada, rampa — 22/dez): os postes continuam na VERTICAL e o corrimão, as travessas e o rodapé
ficam PARALELOS à linha, a gc_h etc. medidos na vertical acima dela (corrimão inclinado de escada); o vão entre
postes é medido AO LONGO da linha (é o vão do corrimão). Linha vertical (|direção·Z| > COS_VERTICAL) não tem
guarda-corpo: erro pedindo a linha do piso na horizontal ou ao longo da escada.

É um tipo de feature do pau de carga (nucleo.trelica3d, tipo "guardacorpo"): perfil por papel (p_poste, p_corrimao,
p_travessao, p_rodape — catálogo ou paramétrico, nucleo.trelica_perfis), edição tubo a tubo, cargas que sobrevivem a
refazer, .$2k (tabela da treliça). O pé do poste que cai sobre uma barra existente parte a barra e fica ligado nela
(nucleo.edicao.nos_barras.importar_linhas); senão fica livre (apoio opcional: "apoio"). Os nós que ele criou
partindo outras barras ficam em gc_partidos ("x:y:z;…"); quando os postes saem (só peso, apagar, refazer) a barra
volta a ser uma só (nucleo.edicao.emendar_barras — se nada mais usa o nó; senão o motivo vai no aviso).

"Só como peso" (gc_analise = "peso"; prática do usuário no SAP2000 para plataformas — o guarda-corpo não é
estrutura): nenhuma barra é criada; o peso próprio dos perfis (γ·A·L) vira carga distribuída por metro de linha nas
barras que estão sob a linha, no padrão de peso próprio; o trecho sem barra embaixo vai como carga concentrada
nas pontas apoiadas mais próximas — nucleo.guarda_corpo_peso."""
from __future__ import annotations

import math

import numpy as np

TIPO = "guardacorpo"
NOMES = {TIPO: "Guarda-corpo"}
PAPEIS = ("poste", "corrimao", "travessao", "rodape")
CONTINUOS = {TIPO: {"poste"}}
ANALISE = {"barras": "Como estrutura (barras)", "peso": "Só como peso (carga distribuída na linha)"}
PADRAO = dict(gc_h=1100.0, gc_vao=2000.0, gc_trav="", gc_rodape=0.0, gc_afast=0.0, gc_analise="barras",
              p_poste="Pipe40STD", p_corrimao="Pipe40STD", p_travessao="Pipe25STD", p_rodape="CHATA 150x6",
              gc_w=0.0, gc_padrao="", gc_cargas="", gc_partidos="")
TXT = ("gc_trav", "gc_analise", "p_poste", "p_corrimao", "p_travessao", "p_rodape", "gc_padrao", "gc_cargas",
       "gc_partidos")
NUM = ("gc_h", "gc_vao", "gc_rodape", "gc_afast", "gc_w")
TOL = 1.0                                   # mm: pontas que se tocam
COS_VERTICAL = 0.999                        # |direção·Z| acima disto (≈ 87,4°): linha vertical, sem guarda-corpo
VERTICAL = ("a linha do guarda-corpo está na vertical — desenhe a linha do piso na horizontal (plataforma) ou ao "
            "longo da escada/rampa (inclinada): os postes ficam na vertical e o corrimão paralelo à linha")
_Z = np.array([0.0, 0.0, 1.0])


def _f(t: dict, k: str) -> float:
    v = float(t.get(k, PADRAO[k]) or 0.0)
    if not math.isfinite(v):                # nan/inf (arquivo editado à mão) passavam por "H <= 0"
        raise ValueError(f"guarda-corpo: o valor de {k} não é um número ({v})")
    return v


def alturas_travessas(t: dict) -> list[float]:
    """Alturas das travessas (mm acima do piso): vazio = uma na meia altura; "0" = sem; lista separada por ; ."""
    h = _f(t, "gc_h")
    txt = str(t.get("gc_trav", "") or "").strip()
    if not txt:
        return [h / 2]
    out = []
    for x in txt.replace(";", " ").split():
        try:
            v = float(x.replace(",", "."))
        except ValueError:
            raise ValueError(f"altura de travessa '{x}' não é número (use ; entre as alturas, em mm)") from None
        if v < 0 or v >= h - TOL:
            if v == 0:
                continue
            raise ValueError(f"travessa a {v:g} mm: tem de ficar entre o piso e o corrimão ({h:g} mm)")
        if v > 0:
            out.append(v)
    return sorted(set(out))


# ---- linha (polilinha) --------------------------------------------------------------------------------------------
def _igual(p, q) -> bool:
    return float(np.linalg.norm(np.asarray(p, float) - np.asarray(q, float))) <= TOL


def cadeias(segs: list) -> list[tuple[list, bool]]:
    """Pedaços de linha [(a, b)] → polilinhas [(pontos, fechada)] encadeadas pelas pontas (na ordem em que aparecem;
    a ponta solta de uma cadeia aberta é o início)."""
    resto = [(np.asarray(a, float), np.asarray(b, float)) for a, b in segs if not _igual(a, b)]
    out = []
    while resto:
        def grau(p):
            return sum(_igual(p, a) + _igual(p, b) for a, b in resto)
        k = next((i for i, (a, b) in enumerate(resto) if grau(a) == 1), None)
        if k is None:                                         # começa pela ponta b solta (linha "ao contrário")
            k2 = next((i for i, (a, b) in enumerate(resto) if grau(b) == 1), None)
            if k2 is not None:
                a, b = resto.pop(k2)
                resto.insert(0, (b, a))
            k = 0
        a, b = resto.pop(k)
        pts = [a, b]
        achou = True
        while achou:
            achou = False
            for i, (p, q) in enumerate(resto):
                for x, y in ((p, q), (q, p)):
                    if _igual(x, pts[-1]):
                        pts.append(y)
                        resto.pop(i)
                        achou = True
                        break
                if achou:
                    break
        fechada = len(pts) > 3 and _igual(pts[0], pts[-1])
        out.append((pts[:-1] if fechada else pts, fechada))
    return out


def cadeias_do_esboco(ls: list, ks: list) -> list[tuple[list, bool]]:
    """Linhas do esboço (índices ks em ls) → polilinhas."""
    return cadeias([(ls[k]["a"], ls[k]["b"]) for k in ks])


def _normal(p, q) -> np.ndarray:
    """Horizontal, à esquerda de quem vai de p para q."""
    d = np.asarray(q, float) - np.asarray(p, float)
    n = np.cross(_Z, d)
    L = float(np.linalg.norm(n))
    if L < 1e-9:
        raise ValueError(VERTICAL)
    return n / L


def afastar(pts: list, fechada: bool, e: float) -> list:
    """Polilinha deslocada e mm em planta (+ esquerda), cantos em esquadria (meia-esquadria do eixo)."""
    if abs(e) < 1e-9:
        return [np.asarray(p, float) for p in pts]
    P = [np.asarray(p, float) for p in pts]
    n = len(P)
    legs = list(range(n if fechada else n - 1))
    N = [_normal(P[i], P[(i + 1) % n]) for i in legs]
    out = []
    for i in range(n):
        ant = N[i - 1] if (fechada or i > 0) else None
        dep = N[i] if (fechada or i < n - 1) else None
        if ant is None or dep is None:
            out.append(P[i] + e * (ant if dep is None else dep))
            continue
        c = 1.0 + float(ant @ dep)
        out.append(P[i] + e * ((ant + dep) / c if c > 1e-6 else dep))
    return out


def trechos(pts: list, fechada: bool) -> list[tuple[np.ndarray, np.ndarray]]:
    n = len(pts)
    return [(pts[i], pts[(i + 1) % n]) for i in range(n if fechada else n - 1)]


def postes_no_trecho(a, b, vao: float) -> list[np.ndarray]:
    """Postes do trecho a→b (as duas pontas incluídas), espaçados por igual com vão ≤ vao."""
    L = float(np.linalg.norm(np.asarray(b, float) - np.asarray(a, float)))
    n = max(1, math.ceil(L / max(vao, 1.0) - 1e-9))
    return [a + (b - a) * (i / n) for i in range(n + 1)]


def inclinacao(a, b) -> float:
    """Ângulo (graus) do trecho a→b com a horizontal."""
    d = np.asarray(b, float) - np.asarray(a, float)
    L = float(np.linalg.norm(d))
    return math.degrees(math.asin(min(1.0, abs(float(d[2])) / L))) if L > 0 else 0.0


def inclinacao_max(linhas: list[tuple[list, bool]]) -> float:
    return max((inclinacao(a, b) for pts, f in linhas for a, b in trechos([np.asarray(p, float) for p in pts], f)),
               default=0.0)


def _conferir_vertical(linhas: list[tuple[list, bool]]):
    for pts, f in linhas:
        for a, b in trechos([np.asarray(p, float) for p in pts], f):
            L = float(np.linalg.norm(b - a))
            if L > TOL and abs(float(b[2] - a[2])) / L > COS_VERTICAL:
                raise ValueError(VERTICAL)


def geometria(t: dict, linhas: list[tuple[list, bool]]) -> dict:
    """{"postes": [pé], "vaos": [(a, b)] entre postes, "alturas": {papel: [h]}} das polilinhas, já afastadas."""
    H, vao = _f(t, "gc_h"), _f(t, "gc_vao")
    if H <= 0:
        raise ValueError("a altura do guarda-corpo tem de ser maior que zero")
    if vao <= 0:
        raise ValueError("o comprimento máximo entre postes tem de ser maior que zero")
    rod = _f(t, "gc_rodape")
    if rod >= H:
        raise ValueError(f"o rodapé ({rod:g} mm) tem de ser mais baixo que o corrimão ({H:g} mm)")
    _conferir_vertical(linhas)
    postes, vaos = [], []
    for pts, fechada in linhas:
        if len(pts) < 2:
            continue
        Q = afastar(pts, fechada, _f(t, "gc_afast"))
        for a, b in trechos(Q, fechada):
            ps = postes_no_trecho(a, b, vao)
            vaos += list(zip(ps[:-1], ps[1:]))
            postes += [p for p in ps if not any(_igual(p, q) for q in postes)]
    if not postes:
        raise ValueError("escolha (ou crie) a linha do guarda-corpo")
    alt = {"corrimao": [H], "travessao": alturas_travessas(t), "rodape": [rod / 2] if rod > 0 else []}
    return {"postes": postes, "vaos": vaos, "alturas": alt}


def segmentos_linhas(t: dict, linhas: list[tuple[list, bool]]) -> list:
    """Segmentos (a, b, papel): postes do piso ao corrimão e, em cada vão entre postes, corrimão, travessas e
    rodapé."""
    g = geometria(t, linhas)
    H = _f(t, "gc_h")
    segs = [(p.copy(), p + H * _Z, "poste") for p in g["postes"]]
    for papel in ("corrimao", "travessao", "rodape"):
        for h in g["alturas"][papel]:
            segs += [(a + h * _Z, b + h * _Z, papel) for a, b in g["vaos"]]
    return segs


def segmentos(t: dict, ls: list, ks: list) -> list:
    """Segmentos da feature a partir das linhas atuais do esboço (nucleo.andaime_formas.segmentos)."""
    return segmentos_linhas(t, cadeias_do_esboco(ls, ks))


def resumo(segs: list) -> dict:
    """{papel: quantidade de tubos} dos segmentos (a, b, papel) — texto da prévia e testes; o mesmo do andaime
    envolvendo objeto, da plataforma e da mão francesa."""
    out: dict = {}
    for _, _, p in segs:
        out[p] = out.get(p, 0) + 1
    return out


def comprimento(linhas: list[tuple[list, bool]]) -> float:
    """Comprimento da linha do piso (mm), sem o afastamento."""
    return sum(float(np.linalg.norm(b - a)) for pts, f in linhas for a, b in trechos([np.asarray(p, float)
                                                                                         for p in pts], f))


# ---- ganchos do trelica3d -------------------------------------------------------------------------------------------
def so_peso(t: dict) -> bool:
    return t.get("tipo") == TIPO and str(t.get("gc_analise", "barras")) == "peso"


def _chave(c) -> str:
    return ":".join(f"{float(x):.1f}" for x in c)


def registrar_partidos(m, t: dict):
    """Depois de gerar: os nós NOVOS da feature (não estavam no modelo antes — t["_nos0"], posto por
    trelica3d.gerar) que outras barras também usam = onde o guarda-corpo partiu uma barra existente."""
    nos0 = t.pop("_nos0", None)
    if nos0 is None:
        return
    meus = set(t.get("barras", []))
    nos = {m.barras[f][q] for f in meus if f in m.barras for q in ("i", "j")} - nos0
    outros = {b[q] for f, b in m.barras.items() if f not in meus for q in ("i", "j")}
    t["gc_partidos"] = ";".join(_chave(m.juntas[j]) for j in sorted(nos & outros))


def antes_de_remover(m, t: dict):
    """Gancho antes de tirar as barras: a carga do "só peso" sai; guarda os nós onde ele partiu outra barra."""
    from nucleo.guarda_corpo_peso import tirar
    tirar(m, t)
    chaves = {x for x in str(t.get("gc_partidos", "") or "").split(";") if x}
    if chaves:
        nos = {m.barras[f][q] for f in t.get("barras", []) if f in m.barras for q in ("i", "j")}
        t["_emendar"] = [j for j in sorted(nos) if _chave(m.juntas[j]) in chaves]


def emendar_partidos(m, t: dict):
    """Gancho depois de tirar as barras: emenda de volta as barras que ele partiu (nucleo.edicao.emendar_barras);
    as que não dá (o nó é usado por outra coisa, carga diferente…) ficam partidas e o motivo vai em t["_aviso"]."""
    from nucleo.edicao.emendar_barras import emendar
    ruins = [r for r in (emendar(m, j) for j in t.pop("_emendar", []) if j in m.juntas) if r]
    t["gc_partidos"] = ""
    if ruins:
        t["_aviso"] = (f"{len(ruins)} barra(s) partida(s) pelos postes não voltaram a ser uma só: "
                       + "; ".join(dict.fromkeys(ruins)))


def apoios(m, t: dict) -> list[int]:
    """Depois de gerar (como estrutura): guarda onde partiu barras; apoio no pé dos postes, se pedido. Devolve as
    barras da feature."""
    registrar_partidos(m, t)
    if t.get("apoio", "nenhum") == "nenhum" or not t.get("barras"):
        return t["barras"]
    from nucleo.edicao.filtro_geo import nos_perto_de
    from nucleo.modelador import APOIOS, definir_apoio
    rest = APOIOS["Engaste" if t["apoio"] == "engaste" else "Rótula (fixo)"]
    pes = [a for a, _, p in _segs_modelo(m, t) if p == "poste"]
    for j in nos_perto_de(m.juntas, pes, TOL):
        definir_apoio(m, j, rest)
    return t["barras"]


def _segs_modelo(m, t: dict) -> list:
    from nucleo.trelica3d import segmentos as segs_t3
    return segs_t3(m, t)


def linhas_da_feature(m, t: dict) -> list[tuple[list, bool]]:
    """Polilinhas do piso da feature (linhas atuais do esboço)."""
    from nucleo.esboco import esboco_do_modelo
    ls = esboco_do_modelo(m)["linhas"]
    por_id = {ln["id"]: k for k, ln in enumerate(ls)}
    return cadeias_do_esboco(ls, [por_id[i] for i in t.get("linhas", []) if i in por_id])
