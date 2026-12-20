"""Perfis da biblioteca de perfis de soldagem do SOLIDWORKS (weldment profiles) no catálogo do OpenFriM.

Os dados são do SOLIDWORKS: ferramentas/importar_perfis_sw.py lê os .sldlfp instalados e grava o catálogo só nesta
máquina (pasta LOCAL, fora do repositório). Sem o arquivo, o programa segue só com o catálogo próprio.

Cada tamanho vem como o esboço do perfil (linhas e arcos, em mm). As propriedades saem EXATAS do contorno (com os
raios de concordância): área, inércias, produto de inércia, módulos elástico e plástico; as espessuras (tf, tw) são
medidas no contorno; J e Cw por fórmulas de parede fina; tubo redondo pelo Ø e parede (círculo exato, como o SAP2000).
Programa (perfil_3d): x = local 3, y = local 2; U com dorso em −3; cantoneira com talão em (−2, +3); tê: mesa em cima."""
from __future__ import annotations

import math
import os
import re
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

PASSO_ARCO = math.radians(3)           # discretização dos arcos (concordâncias): erro ~0,1 % da área do raio
TOL = 0.02                             # mm — pontas que se encontram


def pasta_local() -> Path:
    if os.environ.get("OPENFRIM_PERFIS_SW"):
        return Path(os.environ["OPENFRIM_PERFIS_SW"])
    # pasta do usuário, não %APPDATA%: o Python da Microsoft Store desvia o que grava em AppData para uma cópia
    # privada (o .exe e os outros programas não veem)
    return Path.home() / ".openfrim"


ARQ_BRUTO = pasta_local() / "perfis_solidworks_bruto.json"
ARQ_CATALOGO = pasta_local() / "perfis_solidworks.json"


# ---------------------------------------------------------------- contorno

def _arco(sx, sy, ex, ey, cx, cy, sentido) -> list:
    r = math.hypot(sx - cx, sy - cy)
    a0, a1 = math.atan2(sy - cy, sx - cx), math.atan2(ey - cy, ex - cx)
    if sentido >= 0:                                   # anti-horário
        while a1 <= a0:
            a1 += 2 * math.pi
    else:
        while a1 >= a0:
            a1 -= 2 * math.pi
    n = max(2, int(math.ceil(abs(a1 - a0) / PASSO_ARCO)))
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / n), cy + r * math.sin(a0 + (a1 - a0) * k / n))
            for k in range(n + 1)]


def _circulo(cx, cy, r, n=48) -> np.ndarray:
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]


def area_assinada(a: np.ndarray) -> float:
    x, y = a[:, 0], a[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def dentro(p, anel: np.ndarray) -> bool:
    x, y = p
    xs, ys = anel[:, 0], anel[:, 1]
    xs2, ys2 = np.roll(xs, -1), np.roll(ys, -1)
    cruza = (ys > y) != (ys2 > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xi = xs + (y - ys) * (xs2 - xs) / (ys2 - ys)
    return bool(np.sum(cruza & (x < xi)) % 2)


def aneis_de_segmentos(segs: list) -> list[np.ndarray]:
    """Segmentos do esboço → anéis fechados; o 1º é o externo (anti-horário), os furos ficam horários.
    Erro (ValueError) se o contorno não fechar."""
    aneis, abertos = [], []
    for s in segs:
        if s[0] == "C":
            aneis.append(_circulo(*s[1:4]))
        elif s[0] == "L":
            abertos.append([(s[1], s[2]), (s[3], s[4])])
        elif s[0] == "A":
            abertos.append(_arco(*s[1:8]))
        else:
            raise ValueError(f"segmento desconhecido {s[:2]}")
    perto = lambda p, q: abs(p[0] - q[0]) <= TOL and abs(p[1] - q[1]) <= TOL  # noqa: E731
    abertos = [c for c in abertos if not (len(c) == 2 and perto(c[0], c[1]))]   # linhas de comprimento nulo
    while abertos:
        cad = abertos.pop(0)
        while not perto(cad[0], cad[-1]) or len(cad) < 3:
            for i, c in enumerate(abertos):
                if perto(c[0], cad[-1]):
                    cad += c[1:]
                elif perto(c[-1], cad[-1]):
                    cad += c[::-1][1:]
                else:
                    continue
                abertos.pop(i)
                break
            else:
                raise ValueError("contorno aberto")
        aneis.append(np.array(cad[:-1], float))
    if not aneis:
        raise ValueError("esboço vazio")
    aneis.sort(key=lambda a: -abs(area_assinada(a)))
    ext = aneis[0]
    out = [ext if area_assinada(ext) > 0 else ext[::-1]]
    for a in aneis[1:]:
        if not dentro(a.mean(axis=0) if len(a) > 40 else a[0], out[0]):
            raise ValueError("mais de um contorno externo")
        out.append(a if area_assinada(a) < 0 else a[::-1])
    return out


# ---------------------------------------------------------------- propriedades

def _integrais(aneis) -> tuple:
    """A, ∫x, ∫y, ∫x², ∫y², ∫xy (anéis orientados: externo +, furos −)."""
    A = Sx = Sy = Ixx = Iyy = Ixy = 0.0
    for a in aneis:
        x0, y0 = a[:, 0], a[:, 1]
        x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
        c = x0 * y1 - x1 * y0
        A += c.sum() / 2
        Sx += ((x0 + x1) * c).sum() / 6
        Sy += ((y0 + y1) * c).sum() / 6
        Iyy += ((x0 ** 2 + x0 * x1 + x1 ** 2) * c).sum() / 12
        Ixx += ((y0 ** 2 + y0 * y1 + y1 ** 2) * c).sum() / 12
        Ixy += ((x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * c).sum() / 24
    return A, Sx, Sy, Iyy, Ixx, Ixy


def _cortar(anel: np.ndarray, eixo: int, c: float) -> np.ndarray:
    """Parte do anel com coordenada[eixo] ≥ c (Sutherland–Hodgman com um semiplano)."""
    out = []
    n = len(anel)
    for i in range(n):
        p, q = anel[i], anel[(i + 1) % n]
        dp, dq = p[eixo] - c, q[eixo] - c
        if dp >= 0:
            out.append(p)
        if (dp >= 0) != (dq >= 0):
            out.append(p + (q - p) * (dp / (dp - dq)))
    return np.array(out) if len(out) >= 3 else np.zeros((0, 2))


def _metade(aneis, eixo: int, c: float) -> tuple[float, float]:
    """Área e momento estático (em relação a c) da parte com coordenada ≥ c."""
    A = M = 0.0
    for a in aneis:
        p = _cortar(a, eixo, c)
        if len(p):
            ai, sx, sy, *_ = _integrais([p])
            A += ai
            M += (sx if eixo == 0 else sy) - c * ai
    return A, M


def modulo_plastico(aneis, eixo: int) -> float:
    """Z em relação à linha neutra plástica perpendicular a 'eixo' (0 → linha vertical → Z22; 1 → Z33)."""
    tot = _integrais(aneis)[0]
    lo = min(a[:, eixo].min() for a in aneis)
    hi = max(a[:, eixo].max() for a in aneis)
    for _ in range(60):
        c = (lo + hi) / 2
        if _metade(aneis, eixo, c)[0] > tot / 2:
            lo = c
        else:
            hi = c
    c = (lo + hi) / 2
    _, M_sup = _metade(aneis, eixo, c)
    A, sx, sy, *_ = _integrais(aneis)
    M_tot = (sx if eixo == 0 else sy) - c * A                 # momento estático total em relação à LNP
    return 2 * M_sup - M_tot                                  # = Q acima − Q abaixo (este é negativo)


def corda(aneis, eixo: int, c: float) -> float:
    """Comprimento de material na linha coordenada[eixo] = c (soma dos trechos dentro da seção)."""
    outro = 1 - eixo
    xs = []
    for a in aneis:
        p, q = a, np.roll(a, -1, axis=0)
        cruza = (p[:, eixo] > c) != (q[:, eixo] > c)
        t = (c - p[cruza, eixo]) / (q[cruza, eixo] - p[cruza, eixo])
        xs += list(p[cruza, outro] + t * (q[cruza, outro] - p[cruza, outro]))
    xs.sort()
    return float(sum(xs[i + 1] - xs[i] for i in range(0, len(xs) - 1, 2)))


def propriedades(aneis) -> dict:
    A, Sx, Sy, Iyy0, Ixx0, Ixy0 = _integrais(aneis)
    cx, cy = Sx / A, Sy / A
    tudo = np.vstack(aneis)
    xmin, ymin = tudo.min(axis=0)
    xmax, ymax = tudo.max(axis=0)
    return dict(A=A, cx=cx, cy=cy, I33=Ixx0 - A * cy * cy, I22=Iyy0 - A * cx * cx, I23=Ixy0 - A * cx * cy,
                xmin=xmin, xmax=xmax, ymin=ymin, ymax=ymax, Z33=modulo_plastico(aneis, 1),
                Z22=modulo_plastico(aneis, 0),
                perimetro=sum(float(np.linalg.norm(np.roll(a, -1, axis=0) - a, axis=1).sum()) for a in aneis))


# ---------------------------------------------------------------- forma e orientação

def _transformar(aneis, f) -> list[np.ndarray]:
    out = [f(a) for a in aneis]
    return [a if (area_assinada(a) > 0) == (i == 0) else a[::-1] for i, a in enumerate(out)]


def _eh_circulo(a: np.ndarray) -> bool:
    c = a.mean(axis=0)
    r = np.linalg.norm(a - c, axis=1)
    return len(a) >= 24 and r.max() - r.min() < 1e-3 * max(r.max(), 1)


def classificar(aneis) -> tuple[str, list[np.ndarray]]:
    """Forma do programa + anéis na orientação do programa. Formas: I, C, Pipe, Box, L, T, O (barra redonda),
    R (barra retangular), G (geral: Z, sextavado, perfis compostos…)."""
    p = propriedades(aneis)
    b, d = p["xmax"] - p["xmin"], p["ymax"] - p["ymin"]
    centro = np.array([(p["xmax"] + p["xmin"]) / 2, (p["ymax"] + p["ymin"]) / 2])
    aneis = [a - centro for a in aneis]
    ex, ey = (p["cx"] - centro[0]) / b, (p["cy"] - centro[1]) / d
    sim_x, sim_y = abs(ex) < 0.02, abs(ey) < 0.02             # centroide no meio da largura / da altura (os esboços
    #                                                           do SW nem sempre são simétricos: I padrão Al ±1,2 %)
    i23 = abs(p["I23"]) / math.sqrt(max(p["I33"] * p["I22"], 1e-30))
    cheio = p["A"] / (b * d)
    if len(aneis) == 2 and all(_eh_circulo(a) for a in aneis):
        return "Pipe", aneis
    if len(aneis) == 1 and _eh_circulo(aneis[0]):
        return "O", aneis
    if len(aneis) == 2 and sim_x and sim_y:
        return "Box", aneis
    if len(aneis) != 1:
        return "G", aneis
    if cheio > 0.97:
        return "R", aneis
    if sim_x and sim_y and i23 < 1e-3:
        if corda(aneis, 1, 0.0) > corda(aneis, 0, 0.0):          # alma deitada: gira 90°
            aneis = _transformar(aneis, lambda a: np.c_[-a[:, 1], a[:, 0]])
        return ("I" if corda(aneis, 1, 0.0) < 0.5 * corda(aneis, 0, 0.0) else "G"), aneis
    if sim_y and not sim_x and i23 < 1e-3:                       # U: dorso em −x
        if corda(aneis, 1, 0.0) > 0.5 * b:                       # na verdade um tê deitado: gira e reclassifica
            return classificar(_transformar(aneis, lambda a: np.c_[-a[:, 1], a[:, 0]]))
        if ex > 0:
            aneis = _transformar(aneis, lambda a: np.c_[-a[:, 0], a[:, 1]])
        return "C", aneis
    if sim_x and not sim_y and i23 < 1e-3:                       # tê: mesa em cima
        if corda(aneis, 0, 0.0) < 0.5 * d:                       # U deitado (alma embaixo/em cima, biblioteca da
            return classificar(_transformar(aneis, lambda a: np.c_[-a[:, 1], a[:, 0]]))   # empresa): gira
        if ey < 0:
            aneis = _transformar(aneis, lambda a: np.c_[a[:, 0], -a[:, 1]])
        return "T", aneis
    if not sim_x and not sim_y and cheio < 0.6:                  # cantoneira: talão em (+x, −y)
        if ex < 0:
            aneis = _transformar(aneis, lambda a: np.c_[-a[:, 0], a[:, 1]])
        if ey > 0:
            aneis = _transformar(aneis, lambda a: np.c_[a[:, 0], -a[:, 1]])
        a = aneis[0]
        h = (a[:, 1].max() - a[:, 1].min()) / 2
        w = (a[:, 0].max() - a[:, 0].min()) / 2
        if corda(aneis, 0, w - 1e-3 * w) > 1.5 * h and corda(aneis, 1, -h + 1e-3 * h) > 1.5 * w:
            return "L", aneis
    return "G", aneis


# ---------------------------------------------------------------- perfil do catálogo

def _j_aberto(placas) -> float:
    """Σ b·t³/3·(1 − 0,63 t/b) — a mesma fórmula de placas do modelador (SAP2000)."""
    return sum(b * t ** 3 / 3 * (1 - 0.63 * t / b) for b, t in placas if b > 0 and t > 0)


def perfil(segs: list, familia: str) -> dict:
    """Entrada do catálogo a partir do esboço. I, U e tubo usam as chaves do catálogo próprio (vão para a
    verificação de norma); as demais formas levam a seção do SAP2000 pronta em "secao"."""
    forma, aneis = classificar(aneis_de_segmentos(segs))
    return entrada(forma, aneis, familia)


def entrada(forma: str, aneis, familia: str, esp: dict | None = None) -> dict:
    """Entrada do catálogo para anéis já na orientação do programa. esp = espessuras conhecidas (tf, tw, t) — o
    perfil editado à mão as dá; sem elas, são medidas no contorno."""
    esp = esp or {}
    p = propriedades(aneis)
    A, I33, I22 = p["A"], p["I33"], p["I22"]
    d, b = p["ymax"] - p["ymin"], p["xmax"] - p["xmin"]
    cx, cy = p["cx"], p["cy"]
    ent: dict = {"familia": familia, "A": A, "d": d, "bf": b}
    if forma == "I":
        tw = esp.get("tw") or corda(aneis, 1, 0.0)
        tf = esp.get("tf") or corda(aneis, 0, (tw / 2 + b / 2) / 2) / 2   # meio da aba (mesa inclinada → média)
        par = dict(forma="I", tw=tw, tf=tf, Ix=I33, Iy=I22, Sx=2 * I33 / d, Sy=2 * I22 / b, Zx=p["Z33"], Zy=p["Z22"],
                   J=_j_aberto([(b, tf), (b, tf), (d - 2 * tf, tw)]), Cw=tf * b ** 3 * (d - tf) ** 2 / 24)
        ent.update(par)
    elif forma == "C":
        tw = esp.get("tw") or corda(aneis, 1, 0.0)
        tf = esp.get("tf") or corda(aneis, 0, p["xmin"] + tw + (b - tw) / 2) / 2
        bp, hp = b - tw / 2, d - tf
        ent.update(forma="C", tw=tw, tf=tf, Ix=I33, Iy=I22, Sx=2 * I33 / d, Sy=I22 / (p["xmax"] - cx),
                   Zx=p["Z33"], Zy=p["Z22"], x=cx - p["xmin"],
                   J=_j_aberto([(b, tf), (b, tf), (d - 2 * tf, tw)]),
                   Cw=tf * bp ** 3 * hp ** 2 / 12 * (3 * bp * tf + 2 * hp * tw) / (6 * bp * tf + hp * tw))
    elif forma == "Pipe":
        from nucleo.edicao.secoes import tubo_exato             # círculo exato (o polígono erra 0,3–0,6 %; o SAP2000
        r = sorted(float(np.linalg.norm(a - a.mean(axis=0), axis=1).mean()) for a in aneis)   # recalcula pelo Ø/parede)
        D, t = 2 * r[1], esp.get("t") or (r[1] - r[0])
        ent.update(forma="Pipe", D=D, t=t, **{k: v for k, v in tubo_exato(D, t).items() if k != "AS"})
    else:
        s = {"t3": d, "t2": b, "Area": A, "I33": I33, "I22": I22, "S33Top": I33 / (p["ymax"] - cy),
             "S33Bot": I33 / (cy - p["ymin"]), "S22Left": I22 / (cx - p["xmin"]), "S22Right": I22 / (p["xmax"] - cx),
             "Z33": p["Z33"], "Z22": p["Z22"], "Cw": 0.0}
        if forma == "Box":
            hole = aneis[1]
            tf = esp.get("tf") or (d - (hole[:, 1].max() - hole[:, 1].min())) / 2
            tw = esp.get("tw") or (b - (hole[:, 0].max() - hole[:, 0].min())) / 2
            am = (b - tw) * (d - tf)
            s.update(Shape="Box/Tube", tf=tf, tw=tw, TorsConst=4 * am ** 2 / (2 * (b - tw) / tf + 2 * (d - tf) / tw),
                     AS2=2 * d * tw, AS3=2 * b * tf)
        elif forma == "L":
            tf = esp.get("tf") or corda(aneis, 0, p["xmin"] + 0.4 * b)  # aba horizontal (embaixo)
            tw = esp.get("tw") or corda(aneis, 1, p["ymin"] + 0.6 * d)  # aba vertical (à direita)
            s.update(Shape="Angle", tf=tf, tw=tw, I23=p["I23"], TorsConst=_j_aberto([(b, tf), (d - tf, tw)]),
                     AS2=d * tw, AS3=b * tf)
        elif forma == "T":
            tf = esp.get("tf") or corda(aneis, 0, p["xmax"] - 0.25 * (b / 2))
            tw = esp.get("tw") or corda(aneis, 1, p["ymin"] + 0.5 * (d - tf))
            s.update(Shape="Tee", tf=tf, tw=tw, TorsConst=_j_aberto([(b, tf), (d - tf, tw)]), AS2=d * tw,
                     AS3=5 / 6 * b * tf)
        elif forma == "O":
            s.update(Shape="Circle", TorsConst=2 * I33, AS2=0.9 * A, AS3=0.9 * A)
        elif forma == "R":
            a_, b_ = max(d, b), min(d, b)
            s.update(Shape="Rectangular", TorsConst=a_ * b_ ** 3 * (1 / 3 - 0.21 * b_ / a_ * (1 - (b_ / a_) ** 4 / 12)),
                     AS2=5 / 6 * A, AS3=5 / 6 * A)
        else:
            if A / (b * d) > 0.6:                                      # maciço (sextavado…): Saint-Venant
                J = A ** 4 / (4 * math.pi ** 2 * (I33 + I22))
            else:                                                      # parede fina: t ≈ 2A / perímetro
                t = 2 * A / p["perimetro"]
                J = A * t ** 2 / 3
            s.update(Shape="General", TorsConst=J, AS2=5 / 6 * A, AS3=5 / 6 * A, I23=p["I23"])
        if forma in ("L", "T", "C", "G"):                              # centroide fora do centro da caixa
            s.update(CGOffset2=cy, CGOffset3=cx)
        ent.update(forma=forma, secao=s)
    ent["contorno"] = [np.round(a, 2).tolist() for a in aneis]
    return {k: (round(float(v), 6) if isinstance(v, (float, np.floating)) else v) for k, v in ent.items()}


def nome_perfil(config: str) -> str:
    return re.sub(r"\s+", "_", config.strip())


def catalogo_de_brutos(bruto: dict, existentes=()) -> tuple[dict, list[str]]:
    """{"<pasta>/<arquivo>.sldlfp": {config: segmentos}} → ({nome: perfil}, avisos). Nome repetido (entre pastas
    ou com o catálogo próprio) ganha o sufixo _<PASTA>."""
    cat, avisos = {}, []
    usados = set(existentes)
    for chave in sorted(bruto):
        pasta, arq = chave.rsplit("/", 1) if "/" in chave else ("", chave)
        familia = f"{Path(arq).stem} (SOLIDWORKS {pasta})".replace(" )", ")")
        for config, segs in bruto[chave].items():
            try:
                ent = perfil(segs, familia)
            except (ValueError, ZeroDivisionError, IndexError) as ex:
                avisos.append(f"{chave} {config}: {ex}")
                continue
            ent["origem"] = f"SOLIDWORKS: {chave} [{config}]"
            nome = nome_perfil(config)
            if nome in usados:
                nome = f"{nome}_{pasta.replace(' ', '').replace('/', '_').upper()}"
            if nome in usados:
                avisos.append(f"{chave} {config}: nome repetido")
                continue
            usados.add(nome)
            cat[nome] = ent
    return cat, avisos


_TRAVA = threading.Lock()


@lru_cache(maxsize=1)
def _ler() -> dict:
    from nucleo.sem_gc import sem_gc            # coletor de lixo parado na leitura: 0,9 → 0,45 s (18/dez)
    try:
        from nucleo.perfis_sw_indice import ler_e_indexar    # entrada a entrada (a janela responde) + índice
        with sem_gc():
            return ler_e_indexar(ARQ_CATALOGO)
    except (OSError, ValueError):
        return {}


def carregar() -> dict:
    """Catálogo local dos perfis do SOLIDWORKS (vazio se não foi importado nesta máquina). Lido uma vez só, mesmo
    com a leitura em 2º plano (secoes.precarregar) em andamento: quem chega depois espera a mesma leitura."""
    with _TRAVA:
        return _ler()


carregar.cache_clear, carregar.cache_info = _ler.cache_clear, _ler.cache_info
