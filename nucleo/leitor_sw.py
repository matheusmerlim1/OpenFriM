"""Peça soldada do SOLIDWORKS (membros estruturais) → barras, seções e materiais do OpenFriM.

A leitura pelo COM fica em nucleo.sw_com (só com o SOLIDWORKS instalado); aqui é tudo puro, a partir de um dicionário:

    {"arquivo": "...SLDPRT", "material": "material da peça" (ou ""),
     "corpos": [...] (chapas e demais corpos — nucleo.sw_corpos.classificar),
     "membros": [{"recurso": "Membro estrutural1", "perfil": "W250X32.7" (configuração do perfil),
                  "biblioteca": "...\\w section.sldlfp", "material": "" (do item da lista de corte),
                  "segs": [["L", x1, y1, x2, y2], ["A", sx, sy, ex, ey, cx, cy, sentido], ["C", cx, cy, r]]  (esboço
                          do perfil, mm, como nucleo.perfis_sw),
                  "barras": [{"a": [x, y, z], "b": [x, y, z],                 (linha do esboço, mm)
                              "corte": [[x, y, z], ...]}]}]}                  (contorno do sólido no meio da linha)

Propriedades: calculadas pelo contorno do esboço do perfil (exatas, também para perfis de biblioteca da empresa).
Orientação e ponto de inserção de cada barra: o contorno do perfil é encaixado no corte do sólido (ângulo de
rotação, espelhamento e posição da linha em relação ao perfil) → "ang", "cardinal" e, se a linha não passa por um
ponto cardinal, "jt_off" (deslocamento do nó), como o SAP2000."""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np

from . import perfis_sw as P

TOL_CARDINAL = 1.0           # mm: linha a menos disto de um ponto cardinal = esse ponto (sem deslocamento)


# ---------------------------------------------------------------- geometria do encaixe

def _reamostrar(aneis, passo: float) -> np.ndarray:
    """Pontos igualmente espaçados no contorno (anéis fechados)."""
    out = []
    for a in aneis:
        a = np.asarray(a, float)
        b = np.vstack([a, a[:1]])
        for p, q in zip(b[:-1], b[1:]):
            n = max(1, int(math.ceil(np.linalg.norm(q - p) / passo)))
            out.append(p + (q - p) * (np.arange(n)[:, None] / n))
    return np.vstack(out)


def _distancia_media(A: np.ndarray, B: np.ndarray) -> float:
    """Média (nos dois sentidos) da distância de cada ponto ao mais próximo do outro conjunto."""
    d = np.sqrt(((A[:, None, :] - B[None, :, :]) ** 2).sum(-1))
    return float(d.min(axis=1).mean() + d.min(axis=0).mean()) / 2


def _girar(pts: np.ndarray, teta: float) -> np.ndarray:
    """Ponto (x = local 3, y = local 2) do perfil girado de teta (ang do SAP2000) → coordenadas (3, 2) da barra
    sem rotação: e2θ = cos e2 + sen e3, e3θ = −sen e2 + cos e3."""
    c, s = math.cos(teta), math.sin(teta)
    x, y = pts[:, 0], pts[:, 1]
    return np.c_[x * c + y * s, -x * s + y * c]


def _encaixar(contorno, corte2d: np.ndarray, girar: bool = True) -> dict:
    """Melhor rotação (graus) que leva o contorno do perfil (anéis no sistema do programa) ao corte do sólido (pontos
    em coordenadas (3, 2) da barra sem rotação, origem na linha). Devolve {"ang", "erro" (mm, média),
    "linha" (posição da linha no sistema do perfil)}."""
    tam = max(float(np.ptp(np.vstack(contorno), axis=0).max()), 1.0)
    pc = _reamostrar(contorno, tam / 60)
    if len(pc) > 400:
        pc = pc[:: int(math.ceil(len(pc) / 400))]
    S = np.asarray(corte2d, float)
    if len(S) > 400:
        S = S[:: int(math.ceil(len(S) / 400))]
    r = _encaixe_na_linha(contorno, pc, S, tam, girar)
    if r is not None:
        return r
    cc, cs = pc.mean(axis=0), S.mean(axis=0)

    def erro(teta):
        return _distancia_media(_girar(pc - cc, teta) + cs, S)

    passos = np.radians(np.arange(0, 360, 3.0)) if girar else np.zeros(1)
    e = [erro(t) for t in passos]
    t0 = passos[int(np.argmin(e))]
    for h in ((np.radians(1.0), np.radians(0.2), np.radians(0.05)) if girar else ()):
        cand = [t0 + k * h for k in range(-3, 4)]
        ec = [erro(t) for t in cand]
        t0 = cand[int(np.argmin(ec))]
    # deslocamento fino: média do corte menos média do contorno girado (pontos igualmente espaçados nos dois)
    teta = t0
    G = _girar(pc - cc, teta)
    d = np.sqrt(((S[:, None, :] - (G[None, :, :] + cs)) ** 2).sum(-1))
    ajuste = (S - (G[d.argmin(axis=1)] + cs)).mean(axis=0)
    centro = cs + ajuste                                    # onde fica cc (média do contorno) na barra
    # linha (origem da barra) no sistema do perfil: inverso de p → girar(p − cc, θ) + centro
    v = -centro
    c, s = math.cos(teta), math.sin(teta)
    linha = np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c]) + cc
    ang = round(math.degrees(teta) % 360.0, 2)
    for alvo in (0.0, 90.0, 180.0, 270.0, 360.0):          # ruído da malha: 89,97° → 90°
        if abs(ang - alvo) < 0.15:
            ang = alvo % 360.0
    return {"ang": ang, "erro": erro(teta), "linha": linha}


encaixar = _encaixar


def pontos_cardinais(contorno) -> dict:
    """{cardinal: posição no sistema do perfil} — 10 = centroide; 1–9 na caixa envolvente (como perfil_3d)."""
    from .perfil_3d import CAIXA, centroide_secao
    rs = [np.asarray(a, float) for a in contorno]
    allp = np.vstack(rs)
    lo, hi = allp.min(axis=0), allp.max(axis=0)
    centro, meia = (lo + hi) / 2, (hi - lo) / 2
    pontos = {10: centroide_secao(rs)}
    for k, (f3, f2) in CAIXA.items():
        # deslocamento_caixa: centro da caixa − nó = (f3·w, −f2·h) → nó = centro − (f3·w, −f2·h)
        pontos[k] = centro - np.array([f3 * meia[0], -f2 * meia[1]])
    return pontos


def _vertices(contorno, graus: float = 30.0) -> list[np.ndarray]:
    """Cantos dos anéis (mudança de direção > graus; amostras de arco não entram)."""
    out = []
    for r in contorno:
        r = np.asarray(r, float)
        a, b = r - np.roll(r, 1, axis=0), np.roll(r, -1, axis=0) - r
        na, nb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
        ok = (na > 1e-9) & (nb > 1e-9)
        c = np.full(len(r), 1.0)
        c[ok] = (a[ok] * b[ok]).sum(1) / (na[ok] * nb[ok])
        out += [r[i] for i in np.where(c < math.cos(math.radians(graus)))[0]]
    return out


def _encaixe_na_linha(contorno, pc, S, tam, girar) -> dict | None:
    """Encaixe com a linha num ponto cardinal (o caso comum): o contorno inteiro tem de cair sobre o corte (só nesse
    sentido — perfil vizinho encostado no mesmo corpo sólido sobra no corte e não atrapalha). None = não encaixou."""
    from scipy.spatial import cKDTree
    arv = cKDTree(S)
    pontos = pontos_cardinais(contorno)

    def erro(pk, teta):
        return float(arv.query(_girar(pc - pk, teta))[0].mean())

    grade = np.radians(np.arange(0, 360, 3.0)) if girar else np.zeros(1)
    limite = max(0.003 * tam, 0.6)                      # a malha do SOLIDWORKS erra ~0,3 mm

    def buscar(ancoras):
        melhor = None
        for pk in ancoras:
            e = np.array([erro(pk, t) for t in grade])
            i = int(np.argmin(e))
            if melhor is None or e[i] < melhor[0] - 1e-6:
                melhor = (float(e[i]), pk, float(grade[i]))
        e0, pk, t0 = melhor
        for h in ((np.radians(1.0), np.radians(0.2), np.radians(0.05)) if girar else ()):
            cand = [t0 + j * h for j in range(-3, 4)]
            ec = [erro(pk, t) for t in cand]
            t0, e0 = cand[int(np.argmin(ec))], min(ec)
        return e0, pk, t0

    # 1º os pontos cardinais (o comum); depois os vértices do perfil ("Localizar perfil" do SOLIDWORKS: a linha
    # passa num vértice do esboço) → ponto cardinal mais perto + deslocamento do nó
    e0, pk, t0 = buscar([pontos[10]] + [pontos[c] for c in pontos if c != 10])
    vert = _vertices(contorno) if e0 > limite else []
    if vert:
        e1, pk1, t1 = buscar(vert)
        if e1 < e0:
            e0, pk, t0 = e1, pk1, t1
    if e0 > limite:
        return None
    ang = round(math.degrees(t0) % 360.0, 2)
    for alvo in (0.0, 90.0, 180.0, 270.0, 360.0):
        if abs(ang - alvo) < 0.15:
            ang = alvo % 360.0
    return {"ang": ang, "erro": e0, "linha": np.array(pk, float)}


def insercao(contorno, linha, s: dict) -> tuple[int, np.ndarray]:
    """Ponto cardinal mais próximo da linha e o resto (x = 3, y = 2 no sistema do perfil) = nó − ponto cardinal."""
    pontos = pontos_cardinais(contorno)
    linha = np.asarray(linha, float)
    k = min(pontos, key=lambda c: np.linalg.norm(pontos[c] - linha))
    if np.linalg.norm(pontos[10] - linha) - np.linalg.norm(pontos[k] - linha) < 0.05:
        k = 10                                              # empate (tubo, perfil duplamente simétrico): centroide
    return k, linha - pontos[k]


def _base_barra(a, b):
    from .perfil_3d import eixos_barra
    return eixos_barra(a, b, 0.0)


def corte_2d(barra: dict) -> np.ndarray:
    """Pontos do corte do sólido em coordenadas (3, 2) da barra sem rotação, origem no meio da linha."""
    a, b = np.asarray(barra["a"], float), np.asarray(barra["b"], float)
    _, e2, e3 = _base_barra(a, b)
    q = np.asarray(barra["corte"], float) - (a + b) / 2
    return np.c_[q @ e3, q @ e2]


# ---------------------------------------------------------------- nomes

def nome_secao(perfil: str, biblioteca: str = "") -> str:
    """Nome curto da seção no modelo (SAP2000: até ~40 caracteres, sem aspas): a configuração do perfil."""
    s = re.sub(r"\s*@-?[\d.]+,-?[\d.]+$", "", perfil or Path(biblioteca).stem)   # perfil deslocado (sw_gravar)
    s = re.sub(r"\s+", " ", s.replace('"', "").replace("'", "")).strip()
    return s[:40] or "PERFIL"


def material_do_sw(nome: str, mats_modelo: dict) -> tuple[str, dict | None, str]:
    """Material do SOLIDWORKS → (nome no modelo, props ou None se já existe/é padrão, aviso)."""
    from .materiais import bibliotecas, nome_modelo
    from .modelador import MATERIAIS_PADRAO
    nome = (nome or "").strip()
    if not nome:
        return "A36", None, "sem material na peça do SOLIDWORKS → A36"
    for mats in bibliotecas().values():
        for mt in mats:
            if mt.nome.lower() == nome.lower() or mt.nome_modelo == nome_modelo(nome):
                if mt.estrutural:
                    return mt.nome_modelo, (None if mt.nome_modelo in mats_modelo else mt.props()), ""
                return "A36", None, f"material '{nome}' sem E/Fy/Fu na biblioteca → A36"
    nm = nome_modelo(nome)
    if nm in mats_modelo or nm in MATERIAIS_PADRAO:
        return nm, None, ""
    return "A36", None, f"material '{nome}' não está nas bibliotecas desta máquina → A36"


# ---------------------------------------------------------------- dados → modelo

def _secao(m, membro: dict, material: str, mat_props, familia: str, cache: dict) -> tuple[str, dict, dict | None]:
    """(nome da seção normal, entrada, entrada espelhada | None) do perfil do membro, já no modelo."""
    from .modelador import garantir_material, secao_de_entrada
    chave = (tuple(map(tuple, membro["segs"])) if membro.get("segs") else membro.get("perfil"), material)
    if chave in cache:
        return cache[chave]
    garantir_material(m, material, mat_props)
    ent = P.perfil(membro["segs"], familia)
    esp = None
    if ent["forma"] in ("L", "G"):                     # sem eixo de simetria: o espelho não se obtém girando
        aneis = [np.asarray(a, float) for a in ent["contorno"]]
        aneis_e = P._transformar(aneis, lambda a: np.c_[-a[:, 0], a[:, 1]])
        esp = P.entrada("G", aneis_e, familia)
    base = nome_secao(membro.get("perfil", ""), membro.get("biblioteca", ""))
    nome = base
    k = 2
    while nome in m.secoes and (m.secoes[nome].get("Material") != material or
                                 abs(m.secoes[nome].get("Area", 0) - ent["A"]) > 1e-3 * ent["A"]):
        nome, k = f"{base}_{k}", k + 1
    if nome not in m.secoes:
        m.secoes[nome] = secao_de_entrada(ent, nome, material)
        m.secoes[nome]["Perfil"] = base
        m.secoes[nome]["Contorno"] = ent["contorno"]
    cache[chave] = (nome, ent, esp)
    return cache[chave]


def _secao_espelhada(m, nome: str, esp: dict, material: str) -> str:
    from .modelador import secao_de_entrada
    ne = f"{nome}-ESP"
    if ne not in m.secoes:
        m.secoes[ne] = secao_de_entrada(esp, ne, material)
        m.secoes[ne]["Perfil"] = m.secoes[nome].get("Perfil", nome)
        m.secoes[ne]["Contorno"] = esp["contorno"]
    return ne


def aplicar(m, dados: dict, tol: float = 1.0, progresso=None) -> dict:
    """Põe no modelo os membros lidos do SOLIDWORKS (linhas de esboço com perfil + barras alinhadas). Devolve
    {"barras": [...], "secoes": [...], "materiais": [...], "avisos": [...]}. progresso(k, n, etapa): por barra."""
    from .esboco import esboco_do_modelo, nova_linha
    from .modelador import importar_linhas
    from .edicao.filtro_geo import linhas_perto, na_reta as _na_linha
    from .sw_sem_perfil import so_esboco as _so_esboco, tubo_pelo_nome
    avisos, cache, novas_tot, secoes, mats, por_rec = [], {}, [], [], [], {}
    memo: dict = {}                    # mesmo perfil e mesmo corte (tubos iguais): o encaixe é o mesmo (16/dez)
    feitas, total = 0, sum(len(mb.get("barras") or []) for mb in dados.get("membros", []))

    def encaixar(contorno, S, girar=True):
        k = (id(contorno), S.shape, S.tobytes(), girar)
        if k not in memo:
            memo[k] = _encaixar(contorno, S, girar)
        return {**memo[k], "linha": np.array(memo[k]["linha"], float)}
    for mb in dados.get("membros", []):
        if not mb.get("segs") and tubo_pelo_nome(mb.get("perfil", "")):
            mb = {**mb, "segs": tubo_pelo_nome(mb["perfil"])}      # tubo sem esboço legível: Ø × parede do nome
        if not mb.get("barras"):
            avisos.append(f"{mb.get('recurso', '?')}: sem linhas — ignorado")
            continue
        if not mb.get("segs"):
            avisos.append(f"{mb.get('recurso', '?')}: sem esboço do perfil — " + _so_esboco(m, mb, tol))
            continue
        mat, props, av = material_do_sw(mb.get("material") or dados.get("material", ""), m.materiais)
        if av and av not in avisos:
            avisos.append(av)
        familia = Path(mb.get("biblioteca", "")).stem or "SOLIDWORKS"
        try:
            nome, ent, esp = _secao(m, mb, mat, props, familia, cache)
        except ValueError as ex:
            avisos.append(f"{mb.get('recurso', '?')} ({mb.get('perfil', '')}): perfil não lido ({ex}) — "
                          + _so_esboco(m, mb, tol))
            continue
        secoes.append(nome)
        mats.append(mat)
        for br in mb["barras"]:
            feitas += 1
            if progresso and (feitas == 1 or feitas % 20 == 0):
                progresso(feitas, total, f"Montando o modelo: barra {feitas}/{total}")
            a, b = np.asarray(br["a"], float), np.asarray(br["b"], float)
            if np.linalg.norm(b - a) <= tol:
                continue
            ang, card, off, sec = 0.0, 10, None, nome
            cortes = [c for c in [br.get("corte")] + list(br.get("cortes") or []) if c is not None and len(c)]
            if cortes:
                r, espelho = None, False
                for c in cortes:                           # o melhor dos cortes (o do meio pode cair na face de
                    S = corte_2d({**br, "corte": c})       # outro membro que cruza ali)
                    rc = encaixar(ent["contorno"], S, girar=ent["forma"] not in ("Pipe", "O"))   # redondo: 0°
                    ec = False
                    if esp is not None:
                        r2 = encaixar(esp["contorno"], S)
                        if r2["erro"] < 0.7 * rc["erro"]:
                            rc, ec = r2, True
                    if r is None or rc["erro"] < r["erro"]:
                        r, espelho = rc, ec
                    if r["erro"] < 0.01 * max(float(np.ptp(np.vstack(ent["contorno"]), axis=0).max()), 1.0):
                        break
                if espelho:
                    sec = _secao_espelhada(m, nome, esp, mat)
                tam = float(np.ptp(np.vstack(ent["contorno"]), axis=0).max())
                if r["erro"] > 0.05 * tam:
                    avisos.append(f"{mb.get('recurso', '?')}: o perfil não encaixou bem no sólido "
                                  f"(erro médio {r['erro']:.1f} mm) — confira o ângulo da barra")
                ang = r["ang"]
                card, resto = insercao(m.secoes[sec].get("Contorno", ent["contorno"]), r["linha"], m.secoes[sec])
                if np.linalg.norm(resto) > TOL_CARDINAL:
                    # nó − ponto cardinal (x = 3, y = 2) → deslocamento do eixo = ponto cardinal − nó
                    off = [0.0, round(-float(resto[1]), 3), round(-float(resto[0]), 3)]
            antes = set(m.barras)
            fs = importar_linhas(m, [(a, b)], sec, tol=tol)
            if not fs and not set(m.barras) - antes:        # a linha já tinha barra (outro membro no mesmo esboço)
                ja = sorted({bb["secao"] for f, bb in m.barras.items() if _na_linha(m.juntas[bb["i"]], a, b, tol)
                             and _na_linha(m.juntas[bb["j"]], a, b, tol)} - {sec})
                if ja:
                    avisos.append(f"{mb.get('recurso', '?')} ({sec}): linha {np.round(a).tolist()}→{np.round(b).tolist()} "
                                  f"já é de outro membro ({', '.join(ja)}) — dois perfis sobrepostos no SOLIDWORKS; "
                                  "ficou o primeiro")
            for f in fs:
                bb = m.barras[f]
                bb["cardinal"], bb["ang"] = card, ang
                if off:
                    bb["jt_off"] = {"sis": "Local", "i": list(off), "j": list(off)}
            novas_tot += fs
            por_rec.setdefault(mb.get("recurso", ""), []).append((a, b))
            # linha do esboço com o perfil (como o membro estrutural feito aqui); a mesma linha não repete
            e = esboco_do_modelo(m)
            if not any(min(np.linalg.norm(ln["a"] - a) + np.linalg.norm(ln["b"] - b),
                           np.linalg.norm(ln["a"] - b) + np.linalg.norm(ln["b"] - a)) <= 2 * tol
                       for ln in linhas_perto(e["linhas"], a, b, tol)):
                nova_linha(e, a, b, "SOLIDWORKS", sec)
    from .trelica_combinar import reagrupar
    trelicas, av = reagrupar(m, por_rec)                       # membros "Treliça-1 · banzo · …" → feature Treliça
    avisos += av
    from .sw_corpos import aplicar_corpos
    rc = aplicar_corpos(m, dados.get("corpos") or [], tol)     # chapas → Chapa; outros corpos → peso
    avisos += [a for a in rc["avisos"] if a not in avisos]
    return {"barras": novas_tot, "secoes": sorted(set(secoes)), "materiais": sorted(set(mats)), "avisos": avisos,
            "chapas": rc["chapas"], "pesos": rc["pesos"], "trelicas": trelicas}


def modelo_de_sw(dados: dict, tol: float = 1.0, progresso=None):
    """Modelo novo só com os membros do SOLIDWORKS."""
    from .modelador import novo_modelo
    m = novo_modelo()
    r = aplicar(m, dados, tol, progresso)
    m.avisos = list(m.avisos) + r["avisos"]
    return m, r


def erro_barra(m, f: int, corte3d) -> float:
    """Conferência: distância média (mm) dos pontos do sólido do SOLIDWORKS ao contorno da barra f desenhado pela
    convenção do programa (eixos, ponto cardinal, deslocamento do nó) no meio dela."""
    from .perfil_3d import solido
    rs, eixo = solido(m, f)
    C = np.asarray(corte3d, float)
    if not len(C):
        return float("nan")
    pts = []
    for r in rs:
        r2 = np.vstack([r, r[:1]])
        for p, q in zip(r2[:-1], r2[1:]):
            n = max(1, int(math.ceil(np.linalg.norm(q - p) / 1.0)))
            pts.append(p + (q - p) * (np.arange(n)[:, None] / n))
    R = np.vstack(pts)
    u = eixo / np.linalg.norm(eixo)
    R = R + (((C - R[0]) @ u).mean() - ((R - R[0]) @ u).mean()) * u      # no plano do corte (barra partida)
    if len(C) > 600:
        C = C[:: int(math.ceil(len(C) / 600))]
    d = np.sqrt(((C[:, None, :] - R[None, :, :]) ** 2).sum(-1))
    return float(d.min(axis=1).mean())
