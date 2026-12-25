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
ponto cardinal, "jt_off" (deslocamento do nó), como o SAP2000. Duas cantoneiras na mesma linha (pontas ou costas
encostadas) viram uma barra 2LU/2L (nucleo.sw_pares); nenhuma barra sobreposta some sem aviso."""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np

from . import leitor_sw_encaixe as _LE
from . import perfis_sw as P

TOL_CARDINAL = 1.0           # mm: linha a menos disto de um ponto cardinal = esse ponto (sem deslocamento)


# geometria do encaixe: em nucleo/leitor_sw_encaixe (rodada 21); os mesmos nomes aqui (LS._encaixar, LS.corte_2d…)
(_reamostrar, _distancia_media, _girar, _encaixar, encaixar, pontos_cardinais, _vertices, _encaixe_na_linha,
 insercao, _base_barra, corte_2d) = (
    _LE._reamostrar, _LE._distancia_media, _LE._girar, _LE._encaixar, _LE.encaixar, _LE.pontos_cardinais,
    _LE._vertices, _LE._encaixe_na_linha, _LE.insercao, _LE._base_barra, _LE.corte_2d)


# ---------------------------------------------------------------- nomes

def nome_secao(perfil: str, biblioteca: str = "") -> str:
    """Nome curto da seção no modelo (SAP2000: até ~40 caracteres, sem aspas): a configuração do perfil."""
    s = re.sub(r"\s*@-?[\d.]+,-?[\d.]+$", "", perfil or Path(biblioteca).stem)   # perfil deslocado (sw_gravar)
    s = re.sub(r"\s+desl\s+-?[\dp]+_-?[\dp]+$", "", s)                     # idem, nome de arquivo (19/dez)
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
    from .sap.props_sap import u_pelas_dimensoes          # U fora da biblioteca: pelas dimensões (erros-10)
    sec = u_pelas_dimensoes(dict(secao_de_entrada(ent, base, material), Perfil=base), base)
    nome = base
    k = 2
    while nome in m.secoes and (m.secoes[nome].get("Material") != material or
                                 abs(m.secoes[nome].get("Area", 0) - sec["Area"]) > 1e-3 * sec["Area"]):
        nome, k = f"{base}_{k}", k + 1
    if nome not in m.secoes:
        m.secoes[nome] = dict(sec, SectionName=nome)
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
    from .edicao.filtro_geo import linhas_perto
    from .sw_sem_perfil import so_esboco as _so_esboco, tubo_pelo_nome
    from .sw_pares import linha_repetida, parear, secao_composta
    avisos, cache, novas_tot, secoes, mats, por_rec = [], {}, [], [], [], {}
    memo: dict = {}                    # mesmo perfil e mesmo corte (tubos iguais): o encaixe é o mesmo (16/dez)
    dados, compostos, av0 = parear(dados, tol)       # 2 cantoneiras na mesma linha → 2LU / 2L (nucleo.sw_pares)
    avisos += av0
    membros = list(dados.get("membros", [])) + compostos
    feitas, total = 0, sum(len(mb.get("barras") or []) for mb in membros)

    def encaixar(contorno, S, girar=True):
        k = (id(contorno), S.shape, S.tobytes(), girar)
        if k not in memo:
            memo[k] = _encaixar(contorno, S, girar)
        return {**memo[k], "linha": np.array(memo[k]["linha"], float)}
    for mb in membros:
        if not mb.get("segs") and not mb.get("parametrico") and tubo_pelo_nome(mb.get("perfil", "")):
            mb = {**mb, "segs": tubo_pelo_nome(mb["perfil"])}      # tubo sem esboço legível: Ø × parede do nome
        if not mb.get("barras"):
            avisos.append(f"{mb.get('recurso', '?')}: sem linhas — ignorado")
            continue
        if not mb.get("segs") and not mb.get("parametrico"):
            avisos.append(f"{mb.get('recurso', '?')}: sem esboço do perfil — " + _so_esboco(m, mb, tol))
            continue
        mat, props, av = material_do_sw(mb.get("material") or dados.get("material", ""), m.materiais)
        if av and av not in avisos:
            avisos.append(av)
        familia = Path(mb.get("biblioteca", "")).stem or "SOLIDWORKS"
        try:
            nome, ent, esp = (secao_composta(m, mb, mat, props, cache) if mb.get("parametrico") else
                              _secao(m, mb, mat, props, familia, cache))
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
                fs, av = linha_repetida(m, mb, br, a, b, sec, tol)
                avisos += av
            for f in fs:
                bb = m.barras[f]
                bb["cardinal"], bb["ang"] = card, ang
                if off:
                    bb["jt_off"] = {"sis": "Local", "i": list(off), "j": list(off)}
            novas_tot += fs
            for rec in mb.get("recursos") or [mb.get("recurso", "")]:
                por_rec.setdefault(rec, []).append((a, b))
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
