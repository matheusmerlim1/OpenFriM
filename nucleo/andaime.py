"""Andaime tubo-braçadeira: o retângulo em planta vira uma grade de vãos (vão máximo no comprimento e na largura) que
sobe em níveis — montantes em cada nó da grade, longarinas (no comprimento) e travessas (na largura) em cada nível,
diagonais nas faces externas e, se pedido, em planta. Tubo padrão Ø48,3 × 3,2 mm; o tamanho do tubo é ajustável e
uma linha pode ter 1, 2 ou 3 tubos juntos (feixe: uma barra com área e inércias somadas).

Segmentos (a, b, papel) com papel em "montante", "longarina", "travessa", "diagonal" ou "planta"."""
from __future__ import annotations

import math

import numpy as np

TUBO_D, TUBO_T = 48.3, 3.2
PAPEIS = ("montante", "longarina", "travessa", "diagonal", "planta")
DIAGONAIS = {"zigue": "Zigue-zague (uma por vão, alternando)", "x": "X (duas por vão)", "nenhum": "Sem diagonais"}
FACES = {"todas": "Todas as faces externas", "longas": "Só as faces compridas (fachada)",
         "pontas": "Só as cabeceiras (faces curtas)", "grade": "Todas as linhas (faces e linhas internas)",
         "linhas_longas": "Faces compridas e linhas internas paralelas a elas",
         "linhas_pontas": "Cabeceiras e linhas internas paralelas a elas (ex.: deck)"}
# parâmetros a mais do Retângulo (17/dez): pontas sobrando além do montante, montantes acima do último nível e feixes
# (nº de tubos juntos) das longarinas/travessas — do topo e dos demais níveis (0 no topo = igual aos demais)
PADRAO_X = dict(ponta=0.0, mont_topo=0.0, n_long=1, n_trav=1, n_long_topo=0, n_trav_topo=0, trav_topo="cima")
TXT_X = ("trav_topo",)
NUM_X = tuple(k for k in PADRAO_X if k not in TXT_X)
TRAV_TOPO = {"cima": "Por cima da longarina (como nos outros níveis)",
             "baixo": "Por baixo da longarina (deck: a longarina do topo apoia nas travessas)"}
PLANTA = {"nenhum": "Sem diagonal em planta", "extremos": "Na base e no topo", "todos": "Em todos os níveis"}
MODOS_VAO = {"iguais": "Vãos iguais (simétrico, até o vão máximo)",
             "propria": "Distância própria (repete; a sobra fica no último vão)",
             "lista": "Cada vão (lista de distâncias)"}
_SOMAR = ("Area", "I33", "I22", "TorsConst", "AS2", "AS3", "S33", "S22", "Z33", "Z22")


def nome_tubo(D: float, t: float, n: int = 1) -> str:
    return f"TUBO {D:g}x{t:g}" + (f" x{int(n)}" if int(n) > 1 else "")


def dados_tubo(D: float, t: float, n: int = 1, mat: str = "A36") -> dict:
    """Seção (dict do modelo) de n tubos Ø D × t juntos, sem pôr no modelo (prévia)."""
    from nucleo.modelador import secao_parametrica
    if D <= 0 or t <= 0 or 2 * t > D:
        raise ValueError(f"tubo Ø{D:g} × {t:g} mm inválido (parede de 0 até metade do diâmetro)")
    n = max(1, int(n))
    s = secao_parametrica(nome_tubo(D, t, n), "Pipe", mat, D, tw=t)
    if n > 1:
        for k in _SOMAR:
            if k in s:
                s[k] = float(s[k]) * n
        s["Tubos"] = n
    return s


def secao_tubo(m, D: float = TUBO_D, t: float = TUBO_T, n: int = 1, material: str | None = None) -> str:
    """Seção do tubo Ø D × t (mm); n > 1 = feixe de n tubos juntos (área e inércias somadas, sem ação conjunta —
    cada tubo flete sozinho). Cria no modelo se preciso e devolve o nome."""
    from nucleo.modelador import garantir_material, material_padrao
    s = dados_tubo(D, t, n, material or material_padrao(m))       # valida antes de mexer
    garantir_material(m, s["Material"])
    nome = s["SectionName"] + (f"-{material}" if material else "")
    if nome not in m.secoes:
        s["SectionName"] = nome
        m.secoes[nome] = s
    return nome


def chave(a, b) -> str:
    """Identidade de um tubo pela posição das pontas (mm inteiros, ordem fixa) — sobrevive a refazer a estrutura."""
    pa, pb = (tuple(int(round(float(v))) for v in p) for p in (a, b))
    p, q = sorted((pa, pb))
    return "_".join(map(str, p)) + "/" + "_".join(map(str, q))


def pontas_da_chave(k: str) -> tuple[np.ndarray, np.ndarray]:
    a, b = k.split("/")
    return tuple(np.array([float(x) for x in s.split("_")]) for s in (a, b))


def _normal(c0) -> np.ndarray:
    ctr = c0.mean(axis=0)
    nrm = np.zeros(3)
    for i in range(len(c0)):
        nrm += np.cross(c0[i] - ctr, c0[(i + 1) % len(c0)] - ctr)
    if np.linalg.norm(nrm) < 1e-9:
        raise ValueError("os cantos do andaime estão alinhados")
    nrm /= np.linalg.norm(nrm)
    return -nrm if (nrm[2] < -1e-9 or (abs(nrm[2]) <= 1e-9 and nrm[0] + nrm[1] < 0)) else nrm


def lista_vaos(txt) -> list[float]:
    """"2000; 2500 3000" → [2000, 2500, 3000] (mm; separa por ; ou espaço, vírgula = decimal)."""
    out = []
    for x in str(txt or "").replace(";", " ").split():
        try:
            v = float(x.replace(",", "."))
        except ValueError:
            raise ValueError(f"vão '{x}' não é número (use ; entre as distâncias, em mm)") from None
        if v <= 0:
            raise ValueError(f"vão {v:g} mm inválido")
        out.append(v)
    return out


def posicoes(L: float, modo: str = "iguais", vao: float = 2500.0, vaos="") -> list[float]:
    """Pilares ao longo de um lado de comprimento L: 0 … L. iguais = vãos iguais de no máximo `vao`; propria = a
    distância `vao` repetida (a sobra vira o último vão); lista = os vãos dados, a partir do 1º canto (o que faltar
    para fechar o lado vira mais um vão)."""
    if modo == "lista":
        ds = lista_vaos(vaos)
        if not ds:
            raise ValueError("escreva a distância de cada vão (ex.: 2000; 2500; 3000)")
    elif modo == "propria":
        if vao <= 0:
            raise ValueError("distância entre pilares inválida")
        ds = [vao] * int((L + 1.0) // vao)
    else:
        n = max(1, math.ceil(L / vao - 1e-9))
        return [L * i / n for i in range(n + 1)]
    xs = [0.0]
    for d in ds:
        xs.append(xs[-1] + d)
    if xs[-1] > L + 1.0:
        raise ValueError(f"a soma dos vãos ({xs[-1]:g} mm) passa do lado ({L:g} mm)")
    if L - xs[-1] > 1.0:
        xs.append(L)
    xs[-1] = L
    return xs


def grade(cantos, altura: float, nivel: float = 2000.0, vao_c: float = 2500.0, vao_l: float = 1200.0,
          diagonais: str = "zigue", faces: str = "todas", planta: str = "nenhum", base: bool = True,
          modo_c: str = "iguais", modo_l: str = "iguais", vaos_c="", vaos_l="", ponta: float = 0.0,
          mont_topo: float = 0.0) -> list:
    """Andaime sobre o retângulo `cantos` (4 cantos na ordem do contorno). Pilares no lado comprido e no curto
    conforme modo_c / modo_l (posicoes: iguais até vao_c / vao_l, distância própria ou cada vão); a altura em
    níveis de no máximo `nivel`. base: longarinas e travessas também no pé (rodapé de travamento). ponta: longarinas
    e travessas sobram isso além do montante da ponta (como na obra); mont_topo: montantes sobem isso acima do último
    nível (guarda-corpo, ligação com a estrutura de cima). faces: externas, ou também as linhas internas (grade)."""
    if ponta < 0 or mont_topo < 0:
        raise ValueError("pontas e prolongamento dos montantes não podem ser negativos")
    c0 = np.asarray(cantos, float)
    if len(c0) != 4:
        raise ValueError("o andaime precisa de um RETÂNGULO (contorno fechado de 4 lados)")
    O, U, V = c0[0], c0[1] - c0[0], c0[3] - c0[0]
    if np.linalg.norm(V) > np.linalg.norm(U):                  # U = lado comprido (longarinas)
        U, V = V, U
    N = _normal(c0) * altura
    Lu, Lv = float(np.linalg.norm(U)), float(np.linalg.norm(V))
    xu = posicoes(Lu, modo_c, vao_c, vaos_c)
    xv = posicoes(Lv, modo_l, vao_l, vaos_l)
    nl, nw = len(xu) - 1, len(xv) - 1
    nk = max(1, math.ceil(altura / nivel - 1e-9))

    def G(i, j, k):
        return O + U * xu[i] / Lu + V * xv[j] / Lv + N * k / nk
    segs = [(G(i, j, k), G(i, j, k + 1), "montante") for i in range(nl + 1) for j in range(nw + 1) for k in range(nk)]
    if mont_topo > 0:
        nn = N / np.linalg.norm(N) * mont_topo
        segs += [(G(i, j, nk), G(i, j, nk) + nn, "montante") for i in range(nl + 1) for j in range(nw + 1)]
    ks = range(0 if base else 1, nk + 1)
    pu, pv = U / Lu * ponta, V / Lv * ponta
    segs += [(G(i, j, k) - (pu if i == 0 else 0), G(i + 1, j, k) + (pu if i == nl - 1 else 0), "longarina")
             for k in ks for j in range(nw + 1) for i in range(nl)]
    segs += [(G(i, j, k) - (pv if j == 0 else 0), G(i, j + 1, k) + (pv if j == nw - 1 else 0), "travessa")
             for k in ks for i in range(nl + 1) for j in range(nw)]
    if diagonais != "nenhum":
        paineis = []                                            # (canto de baixo 1, canto de baixo 2) de cada vão
        if faces in ("todas", "longas", "grade", "linhas_longas"):
            js = range(nw + 1) if faces in ("grade", "linhas_longas") else (0, nw)
            paineis += [((i, j), (i + 1, j)) for j in js for i in range(nl)]
        if faces in ("todas", "pontas", "grade", "linhas_pontas"):
            is_ = range(nl + 1) if faces in ("grade", "linhas_pontas") else (0, nl)
            paineis += [((i, j), (i, j + 1)) for i in is_ for j in range(nw)]
        for n_p, ((i1, j1), (i2, j2)) in enumerate(paineis):
            for k in range(nk):
                if diagonais == "x":
                    segs += [(G(i1, j1, k), G(i2, j2, k + 1), "diagonal"), (G(i2, j2, k), G(i1, j1, k + 1), "diagonal")]
                elif (n_p + k) % 2 == 0:
                    segs.append((G(i1, j1, k), G(i2, j2, k + 1), "diagonal"))
                else:
                    segs.append((G(i2, j2, k), G(i1, j1, k + 1), "diagonal"))
    if planta != "nenhum":
        for k in (range(nk + 1) if planta == "todos" else (0, nk)):
            for i in range(nl):                                 # uma diagonal por vão, alternando
                for j in range(nw):
                    segs.append((G(i, j, k), G(i + 1, j + 1, k), "planta") if (i + j) % 2 == 0 else
                                (G(i, j + 1, k), G(i + 1, j, k), "planta"))
    return segs


def da_feature(cantos, t: dict) -> list:
    """Segmentos do Andaime (Retângulo) com os parâmetros da feature t (nucleo.trelica3d); guarda em t["_topo"] a
    normal e a cota do último nível (feixes do topo: n_feixe)."""
    c0 = np.asarray(cantos, float)
    nrm = _normal(c0) if len(c0) == 4 else np.array([0.0, 0, 1])
    t["_topo"] = (nrm.tolist(), float(c0[0] @ nrm) + float(t["altura"]))
    return grade(cantos, t["altura"], t["nivel"], t["vao_c"], t["vao_l"], t["diagonais"], t["faces"], t["planta"],
                 bool(t["base"]), t.get("modo_c", "iguais"), t.get("modo_l", "iguais"), t.get("vaos_c", ""),
                 t.get("vaos_l", ""), float(t.get("ponta", 0.0)), float(t.get("mont_topo", 0.0)))


def _no_topo(t: dict, k: str) -> bool:
    """O tubo k (chave) está no último nível do Andaime (t["_topo"], guardado por da_feature)?"""
    topo = t.get("_topo")
    if not topo:
        return False
    a, b = pontas_da_chave(k)
    return float((a + b) / 2 @ np.asarray(topo[0], float)) >= topo[1] - 1.0


def deslocador(t: dict):
    """Deslocamentos dos tubos afastados do Andaime (nucleo.andaime_exc.deslocamentos); com trav_topo = "baixo", as
    travessas do último nível ficam por baixo da longarina (descem 2 × o afastamento)."""
    from nucleo import andaime_exc as AE
    if t.get("tipo") != "andaime" or t.get("trav_topo", "cima") != "baixo":
        return AE.deslocamentos

    def desl(tubos: dict, d_ref: float, diametro) -> dict:
        out = AE.deslocamentos(tubos, d_ref, diametro)
        n = AE._para_cima(list(tubos.values()))
        for k, (_, _, p) in tubos.items():
            if p == "travessa" and _no_topo(t, k):
                out[k] = out[k] - (d_ref + float(diametro(k))) * n
        return out
    return desl


def n_feixe(t: dict, papel: str, k: str) -> int:
    """Nº de tubos juntos do tubo k (chave) pelo feixe do papel no Andaime (Retângulo): longarina/travessa do topo
    (n_long_topo/n_trav_topo; 0 = igual aos demais níveis) ou dos demais níveis (n_long/n_trav); Pega viga: os
    feixes dele (nucleo.pega_viga_grelha.n_feixe); outros: 1."""
    if t.get("tipo") == "pegaviga":
        from nucleo.pega_viga import n_feixe as feixe_pv
        return feixe_pv(t, papel, k)
    if t.get("tipo") != "andaime" or papel not in ("longarina", "travessa"):
        return 1
    s = "long" if papel == "longarina" else "trav"
    n = int(round(float(t.get(f"n_{s}", 1) or 1)))
    if _no_topo(t, k) and int(round(float(t.get(f"n_{s}_topo", 0) or 0))) > 0:
        n = int(round(float(t[f"n_{s}_topo"])))
    if n < 1:
        raise ValueError("cada feixe tem pelo menos 1 tubo")
    return n


HORIZONTAIS = {"todas": "Em cada painel", "pontas": "Só nas pontas", "nenhuma": "Nenhuma"}


def contraventamento(a0, a1, b0, b1, painel: float = 2000.0, diagonais: str = "x", horizontais: str = "todas",
                     linhas: bool = False) -> list:
    """Contraventamento entre duas linhas (ex.: dois pilares): cada linha dividida no mesmo nº de painéis (de no
    máximo `painel`), horizontais ("travessa") entre os pontos correspondentes e diagonais em X, zigue-zague ou
    nenhuma. linhas=True: as duas linhas também viram tubo ("montante", contínuo). A 2ª linha é virada se preciso
    para as pontas se corresponderem."""
    a0, a1, b0, b1 = (np.asarray(p, float) for p in (a0, a1, b0, b1))
    if np.linalg.norm(b0 - a0) + np.linalg.norm(b1 - a1) > np.linalg.norm(b1 - a0) + np.linalg.norm(b0 - a1):
        b0, b1 = b1, b0
    if min(np.linalg.norm(b0 - a0), np.linalg.norm(b1 - a1)) < 1.0:
        raise ValueError("as duas linhas se tocam — escolha duas linhas afastadas (ex.: dois pilares)")
    n = max(1, math.ceil(max(np.linalg.norm(a1 - a0), np.linalg.norm(b1 - b0)) / painel - 1e-9))
    A_ = [a0 + (a1 - a0) * k / n for k in range(n + 1)]
    B_ = [b0 + (b1 - b0) * k / n for k in range(n + 1)]
    segs = [(A_[k], A_[k + 1], "montante") for k in range(n)] + [(B_[k], B_[k + 1], "montante") for k in range(n)] \
        if linhas else []
    ks = {"todas": range(n + 1), "pontas": (0, n), "nenhuma": ()}[horizontais]
    segs += [(A_[k], B_[k], "travessa") for k in ks]
    for k in range(n):
        if diagonais == "x":
            segs += [(A_[k], B_[k + 1], "diagonal"), (B_[k], A_[k + 1], "diagonal")]
        elif diagonais == "zigue":
            segs.append((A_[k], B_[k + 1], "diagonal") if k % 2 == 0 else (B_[k], A_[k + 1], "diagonal"))
    return segs


def pes(segs) -> list[np.ndarray]:
    """Pé de cada montante (início que não é fim de outro montante)."""
    ini = [np.asarray(a) for a, _, p in segs if p == "montante"]
    fim = [np.asarray(b) for _, b, p in segs if p == "montante"]
    if not ini or not fim:
        return ini
    from nucleo.edicao.filtro_geo import perto, pontos      # filtro largo; o teste exato de antes decide (18/dez:
    F = pontos(fim)                                          # montantes × montantes em Python, 1 s no andaime grande)
    return [a for a in ini if not any(np.linalg.norm(a - fim[q]) <= 1.0 for q in perto(F, a, 1.0))]


def contorno_barras(m, f: int, tol: float = 1.0) -> list[np.ndarray] | None:
    """Contorno externo (cantos em anti-horário na planta) das barras HORIZONTAIS ligadas à barra f no mesmo nível:
    o topo de um andaime ou torre vira a base de outro (pedido de 15/dez). None se a barra não é horizontal ou o
    conjunto não forma área."""
    b = m.barras[f]
    z = float(m.juntas[b["i"]][2])
    if abs(float(m.juntas[b["j"]][2]) - z) > tol:
        return None
    viz: dict = {}
    for g, x in m.barras.items():
        if abs(m.juntas[x["i"]][2] - z) <= tol and abs(m.juntas[x["j"]][2] - z) <= tol:
            viz.setdefault(x["i"], set()).add(x["j"])
            viz.setdefault(x["j"], set()).add(x["i"])
    vistos, fila = {b["i"]}, [b["i"]]
    while fila:
        for n in viz.get(fila.pop(), ()):
            if n not in vistos:
                vistos.add(n)
                fila.append(n)
    pts = sorted({(round(float(m.juntas[n][0]), 3), round(float(m.juntas[n][1]), 3)) for n in vistos})
    if len(pts) < 3:
        return None

    def giro(o, a, c):
        return (a[0] - o[0]) * (c[1] - o[1]) - (a[1] - o[1]) * (c[0] - o[0])
    baixo, cima = [], []                                 # casco convexo (cadeia monótona), sem pontos alinhados
    for p in pts:
        while len(baixo) >= 2 and giro(baixo[-2], baixo[-1], p) <= tol:
            baixo.pop()
        baixo.append(p)
    for p in reversed(pts):
        while len(cima) >= 2 and giro(cima[-2], cima[-1], p) <= tol:
            cima.pop()
        cima.append(p)
    casco = baixo[:-1] + cima[:-1]
    return [np.array([x, y, z]) for x, y in casco] if len(casco) >= 3 else None
