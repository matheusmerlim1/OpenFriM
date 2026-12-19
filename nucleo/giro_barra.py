"""Girar o perfil barra por barra (pedido de 19/dez) — Assign › Frame › Local Axes do SAP2000 e o "Ângulo de rotação"
do membro no SOLIDWORKS, numa ou em várias barras escolhidas, inclusive nas que uma feature gerou.

O ângulo de cada barra continua em b["ang"] (graus, eixo local 2 girado em torno do eixo 1, como o SAP2000): a vista
3D (nucleo.perfil_3d), o .$2k (FRAME LOCAL AXES ASSIGNMENTS), o SOLIDWORKS (nucleo.sw_gravar) e a análise (solver
interno e OpenSees, via nucleo.sap.mastan → beta) já o usam. O que este módulo acrescenta é o giro ficar guardado
como EXCEÇÃO da barra, para não se perder quando a origem dela refaz as barras:

- barra de Treliça/Torre/Andaime/Mão francesa/Plataforma/Pega viga/Contraventamento (nucleo.trelica3d): na feature,
  t["giros"] = {chave do tubo: [giro extra (graus), ponto de inserção ou 0]}. A chave é a posição das pontas do tubo
  (nucleo.andaime.chave, a mesma da edição tubo a tubo), então o giro vale para o tubo inteiro (todos os pedaços) e
  é somado à orientação automática + giro por função do painel ao refazer (reaplicar, chamado por trelica3d.gerar).
  Se a feature for editada de modo que o tubo deixe de existir naquela posição (outro painel, outra altura, nº de
  tubos diferente), a exceção fica guardada mas não se aplica (orfaos) — volta a valer se o tubo voltar; tubo
  removido (Remover tubo) perde a exceção. No .$2k: coluna "Giros" da tabela das treliças.
- barra solta ou de Membro estrutural: b["giro"] = giro extra sobre o ângulo do membro; Editar o membro aplica o
  ângulo do painel + o giro de cada barra (esboco_modelo.membros.alinhar_barras) e a árvore agrupa pelo ângulo do
  membro (base). No .$2k: tabela "OPENSEES INTERFACE - GIROS".

Espelhar: o .$2k grava Mirror2/Mirror3 = No; para cantoneira de abas iguais e U, espelhar equivale a girar (90°/180°).
"""
from __future__ import annotations

import numpy as np

TABELA = "OPENSEES INTERFACE - GIROS"
TOL = 1.0                                                   # mm: ponta da barra sobre o tubo


def _norm(a: float) -> float:
    a = round(float(a) % 360.0, 6)
    return 0.0 if a >= 360.0 - 1e-6 else a


def angulo(m, f: int) -> float:
    """Ângulo atual do perfil da barra (graus)."""
    return float(m.barras[f].get("ang", 0.0) or 0.0)


def base(m, f: int) -> float:
    """Ângulo da barra sem o giro próprio (= o do Membro estrutural)."""
    b = m.barras[f]
    return _norm(float(b.get("ang", 0.0) or 0.0) - float(b.get("giro", 0.0) or 0.0))


def _sobre(m, fs, a, b) -> list[int]:
    """Barras de fs com as duas pontas sobre o segmento a–b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    if L < 1e-9:
        return []
    u = (b - a) / L
    out = []
    for f in fs:
        if f not in m.barras:
            continue
        ok = True
        for q in ("i", "j"):
            p = np.asarray(m.juntas[m.barras[f][q]], float) - a
            s = float(p @ u)
            if not (-TOL <= s <= L + TOL and float(np.linalg.norm(p - s * u)) <= TOL):
                ok = False
                break
        if ok:
            out.append(f)
    return out


def _tubo_de(m, tubos: list, f: int) -> tuple | None:
    """(chave, a, b) do tubo da feature que contém a barra f."""
    for a, b, _, k in tubos:
        if _sobre(m, [f], a, b):
            return k, a, b
    return None


def girar(m, fs, ang: float | None = None, delta: float = 0.0, cardinal: int | None = None) -> dict:
    """Gira o perfil das barras fs: ang = ângulo final (graus) ou, se None, soma delta ao de cada barra; cardinal =
    ponto de inserção (1–11 do SAP2000; None = não muda). Barra de feature: o giro vai para o tubo inteiro e fica
    guardado na feature. Devolve {"barras": [todas as mudadas], "features": [nomes]}."""
    from nucleo.edicao.constantes import INSERCAO
    from nucleo import trelica3d as T3
    if cardinal is not None and int(cardinal) not in INSERCAO.values():
        raise ValueError(f"ponto de inserção inválido: {cardinal}")
    mudadas, feats, feitos, tubos_de = [], [], set(), {}
    for f in dict.fromkeys(fs):
        if f not in m.barras:
            continue
        b = m.barras[f]
        cur = angulo(m, f)
        novo = _norm(float(ang) if ang is not None else cur + float(delta))
        d = novo - cur
        t = T3.da_barra(m, f)
        tubo = None
        if t is not None:
            if t["nome"] not in tubos_de:
                tubos_de[t["nome"]] = T3.tubos(m, t)
            tubo = _tubo_de(m, tubos_de[t["nome"]], f)
        if tubo is None:                                    # barra solta / Membro estrutural
            b["ang"] = novo
            g = _norm(float(b.get("giro", 0.0) or 0.0) + d)
            if g:
                b["giro"] = g
            else:
                b.pop("giro", None)
            if cardinal is not None:
                b["cardinal"] = int(cardinal)
            mudadas.append(f)
            continue
        k, a, bb = tubo
        if (t["nome"], k) in feitos:                       # outro pedaço do mesmo tubo: já girado
            continue
        feitos.add((t["nome"], k))
        gs = t.setdefault("giros", {})
        g0, c0 = gs.get(k, [0.0, 0])
        gs[k] = [_norm(g0 + d), int(cardinal) if cardinal is not None else int(c0 or 0)]
        if not gs[k][0] and not gs[k][1]:
            gs.pop(k)
        for f2 in _sobre(m, t["barras"], a, bb):
            b2 = m.barras[f2]
            b2["ang"] = _norm(angulo(m, f2) + d)
            if cardinal is not None:
                b2["cardinal"] = int(cardinal)
            mudadas.append(f2)
        if t["nome"] not in feats:
            feats.append(t["nome"])
    return {"barras": list(dict.fromkeys(mudadas)), "features": feats}


def reaplicar(m, t: dict, fs, reais: dict) -> list[int]:
    """Depois de refazer a feature (trelica3d.gerar, já com a orientação automática): soma o giro guardado de cada
    tubo às barras dele. reais = {chave: (a, b)} dos tubos como estão no modelo. Devolve as barras giradas."""
    out = []
    for k, (g, card) in (t.get("giros") or {}).items():
        if k not in reais:
            continue
        for f in _sobre(m, fs, *reais[k]):
            b = m.barras[f]
            b["ang"] = _norm(angulo(m, f) + float(g))
            if card:
                b["cardinal"] = int(card)
            out.append(f)
    return out


def orfaos(m, t: dict) -> list[str]:
    """Tubos com giro guardado que a feature, como está, não tem mais (a exceção espera o tubo voltar)."""
    if not t.get("giros"):
        return []
    from nucleo.trelica3d import tubos
    tem = {k for *_, k in tubos(m, t)}
    return [k for k in t["giros"] if k not in tem]


def novo_angulo(m, f: int, ang: float | None = None, delta: float = 0.0) -> float:
    """Ângulo que a barra terá: ang (final) ou o atual + delta."""
    return _norm(float(ang) if ang is not None else angulo(m, f) + float(delta))


def previa(m, fs, ang: float | None = None, delta: float = 0.0, cardinal: int | None = None) -> list:
    """[(anéis 3D na ponta i, vetor do eixo)] das barras como vão ficar — prévia do painel, sem mexer no modelo."""
    from nucleo.perfil_3d import aneis_3d
    out = []
    for f in fs:
        if f not in m.barras:
            continue
        b = m.barras[f]
        s = m.secoes.get(b.get("secao"), {})
        xi, xj = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
        if b.get("jt_off"):
            from nucleo.conversor_sap import deslocamentos_no
            oi, oj = deslocamentos_no(m, f)
            xi, xj = xi + oi, xj + oj
        card = int(cardinal if cardinal is not None else b.get("cardinal", 10) or 10)
        try:
            out.append((aneis_3d(xi, xj, s, card, novo_angulo(m, f, ang, delta)), xj - xi))
        except (KeyError, ValueError, ZeroDivisionError, FloatingPointError):
            continue
    return out


def resumo(m, fs) -> str:
    """Texto curto: ângulos atuais das barras e quantas são de feature."""
    from nucleo.trelica3d import da_barra
    fs = [f for f in fs if f in m.barras]
    if not fs:
        return "Nenhuma barra escolhida."
    angs = sorted({round(angulo(m, f), 3) for f in fs})
    nf = sum(1 for f in fs if da_barra(m, f) is not None)
    txt = f"{len(fs)} barra(s); hoje: " + ", ".join(f"{a:g}°" for a in angs[:6]) + ("…" if len(angs) > 6 else "")
    return txt + (f"; {nf} de feature (o giro vale para o tubo inteiro e fica ao refazer)" if nf else "")


# ---- .$2k ----------------------------------------------------------------------------------------------------------
def texto_feature(t: dict) -> str:
    """Coluna "Giros" da tabela das treliças: chave:giro:inserção;…"""
    return ";".join(f"{k}:{g:g}:{int(c or 0)}" for k, (g, c) in (t.get("giros") or {}).items()) or "-"


def ler_feature(v) -> dict:
    out = {}
    for x in str(v or "-").split(";"):
        p = x.split(":")
        if len(p) == 3:
            try:
                out[p[0]] = [float(p[1]), int(float(p[2]))]
            except ValueError:
                continue
    return out


def linhas_s2k(m, nome_barra) -> list[dict]:
    return [{"Frame": nome_barra(f), "Giro": float(b["giro"])} for f, b in sorted(m.barras.items()) if b.get("giro")]


def ler_s2k(m, linhas: list[dict] | None, barra) -> None:
    """Giro próprio das barras soltas / de Membro estrutural (depois de lidas as barras)."""
    for r in linhas or []:
        try:
            f, g = barra(str(r["Frame"])), float(str(r["Giro"]).replace(",", "."))
        except (KeyError, ValueError):
            continue
        if f in m.barras and _norm(g):
            m.barras[f]["giro"] = _norm(g)
