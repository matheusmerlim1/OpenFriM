"""Análise em CASCAS (27/dez): cada BARRA vira automaticamente cascas pelas superfícies médias do perfil
(nucleo/casca_perfil), como o "converter membro estrutural em casca" do SOLIDWORKS. O modelo da análise é uma CÓPIA
do modelo (o do usuário não muda) com:

- malha própria por barra: estações ao longo da barra (lado ≤ tamanho do elemento do perfil) × pontos das paredes
  da seção; cada quadrilátero vira uma área de casca (seção de área pela espessura e material da parede). As paredes
  que se encontram (alma–mesa, cantos do tubo) dividem os nós da linha de encontro;
- ligação nas juntas (regra): a seção da ponta da barra fica presa à junta por um CORPO RÍGIDO (Body constraint do
  SAP2000; "chapa de topo rígida") — apoios, molas, cargas nodais e as outras barras que chegam na junta agem por
  ela. O empenamento da seção fica impedido nas pontas (como numa chapa de topo); rótula na ponta da barra não é
  representada (aviso);
- cargas na barra (distribuídas e concentradas, direção global): forças nos nós da FACE onde a carga chega — os
  pontos da seção mais afastados no sentido contrário ao da carga (gravidade → mesa de cima; no tubo, a geratriz de
  cima), repartidas por igual entre eles; ao longo da barra pelas funções lineares de cada estação (forças
  equivalentes, a resultante e o momento são os da carga). Carga axial: todos os pontos da seção;
- peso próprio: o das cascas (γ·t de cada parede, nucleo/sap/areas_sap); temperatura/deformação imposta na barra
  convertida não entra (aviso).
Barra sem paredes conhecidas (seção maciça, cabo…) ou marcada "manter como barra" continua barra, ligada à junta.

Ajustes (Configurar cascas) em m.verificacao["CascaPerfis"]: {"<barra>": {"malha", "barra" (manter como barra)},
"<barra>:<parede>": {"t", "mat", "form", "ref", "razao", "excluir"}} e "CascaTamPerfil" (0 = automático)."""
from __future__ import annotations

import copy
import math

import numpy as np

from . import areas as AR
from . import casca_config as CC
from .casca_perfil import secao, tamanho_auto

K_PERFIS, K_TAM = "CascaPerfis", "CascaTamPerfil"


def ajustes(m) -> dict:
    import json
    x = CC._v(m).get(K_PERFIS) or {}
    if isinstance(x, str):
        try:
            x = json.loads(x)
        except ValueError:
            x = {}
    return x if isinstance(x, dict) else {}


def definir(m, chave: str, **campos) -> None:
    """Ajuste da barra ("12") ou da parede ("12:alma"): campos None/"" apagam; sem campo nenhum a entrada sai."""
    todos = ajustes(m)
    d = dict(todos.get(chave) or {})
    for c, x in campos.items():
        if c not in ("malha", "barra", "t", "mat", "form", "ref", "razao", "excluir"):
            raise ValueError(f"campo {c!r} inválido")
        if c == "mat" and x not in (None, "") and x not in m.materiais:
            raise ValueError(f"material {x!r} não existe")
        if c in ("malha", "t") and x not in (None, "") and not float(x) > 0:
            raise ValueError(f"{c} tem de ser maior que zero")
        if x is None or x == "" or x is False:
            d.pop(c, None)
        else:
            d[c] = float(x) if c in ("malha", "t", "razao") else x
    if d:
        todos[chave] = d
    else:
        todos.pop(chave, None)
    if todos:
        CC._v(m)[K_PERFIS] = todos
    else:
        CC._v(m).pop(K_PERFIS, None)


def regerar(m) -> None:
    """Volta ao automático: apaga todos os ajustes das cascas dos perfis."""
    CC._v(m).pop(K_PERFIS, None)


def tamanho(m, f: int) -> float:
    aj = ajustes(m).get(str(f)) or {}
    s = m.secoes.get(m.barras[f].get("secao")) or {}
    try:
        geral = float(CC._v(m).get(K_TAM) or 0.0)
    except (TypeError, ValueError):
        geral = 0.0
    return float(aj.get("malha") or 0.0) or geral or tamanho_auto(s)


def paredes_da_barra(m, f: int) -> list[dict]:
    """[{"chave", "nome", "t", "mat", "form", "ref", "excluir"}] das paredes da barra (efetivas), [] se fica barra."""
    b = m.barras[f]
    s = m.secoes.get(b.get("secao")) or {}
    aj = ajustes(m)
    if (aj.get(str(f)) or {}).get("barra"):
        return []
    g = secao(s, tamanho(m, f))
    if g is None:
        return []
    out = []
    for nome, _, t in g["linhas"]:
        a = aj.get(f"{f}:{nome}") or {}
        out.append({"chave": f"{f}:{nome}", "nome": nome, "t": float(a.get("t") or t),
                    "mat": a.get("mat") or s.get("Material", ""), "form": a.get("form", ""), "ref": a.get("ref", ""),
                    "excluir": bool(a.get("excluir"))})
    return out


def _face(pts3: np.ndarray, d: np.ndarray, e1: np.ndarray) -> np.ndarray:
    """Índices dos pontos da seção na face onde chega a carga de direção d."""
    dn = d - (d @ e1) * e1
    if np.linalg.norm(dn) < 1e-9 * max(np.linalg.norm(d), 1e-12):
        return np.arange(len(pts3))
    h = -(pts3 @ dn)
    return np.flatnonzero(h >= h.max() - 1e-6 * max(np.ptp(h), 1.0))


def _forcas_estacoes(x: np.ndarray, trechos, L: float) -> np.ndarray:
    """Forças equivalentes nas estações x (funções lineares) da carga distribuída [(a, b, qa, qb)]."""
    F = np.zeros(len(x))
    for a, b, qa, qb in trechos:
        a, b = max(0.0, float(a)), min(L, float(b))
        if b <= a:
            continue
        s = np.linspace(a, b, 2 * max(8, int(64 * (b - a) / max(L, 1e-9))) + 1)
        q = qa + (qb - qa) * (s - a) / (b - a)
        for k in range(len(x)):
            lo, hi = x[max(k - 1, 0)], x[min(k + 1, len(x) - 1)]
            phi = np.interp(s, [lo, x[k], hi], [0.0 if k else 1.0, 1.0, 0.0 if k < len(x) - 1 else 1.0])
            F[k] += np.trapezoid(q * phi, s) if hasattr(np, "trapezoid") else np.trapz(q * phi, s)
    return F


def converter(m):
    """Cópia do modelo com as barras convertidas em cascas (ver o cabeçalho). Na cópia: casca_mapa = {barra:
    {"x": estações, "juntas": (n_est, n_pts) juntas da malha, "pts": pontos da seção}} e avisos_casca."""
    mc = copy.deepcopy(m)
    mc.casca_mapa, mc.avisos_casca, mc.casca_convertido = {}, [], True
    CC.definir_modelo(mc, "cascas")                  # a cópia é sempre a análise em cascas (ajustes de casca_config)
    prox = [max([0, *mc.juntas]) + 1, max([0, *mc.areas]) + 1]
    aj = ajustes(m)
    areas_cfg = dict(CC._todas(mc))
    if "CORPO_CASCA" not in mc.secoes_area:
        mc.secoes_area["CORPO_CASCA"] = AR.secao_area_padrao("corpo")
    rotulas = []
    for f in sorted(m.barras):
        b = m.barras[f]
        s = m.secoes.get(b.get("secao")) or {}
        if (aj.get(str(f)) or {}).get("barra"):
            continue
        g = secao(s, tamanho(m, f))
        if g is None:
            continue
        L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
        e1, e2, e3 = m.eixos(f)
        n = max(2, math.ceil(L / tamanho(m, f) - 1e-9))
        n += n % 2                                      # nº par: sempre há estação no meio do vão
        x = np.linspace(0.0, L, n + 1)
        P3 = np.outer(g["pts"][:, 0], e2) + np.outer(g["pts"][:, 1], e3)          # (n_pts, 3) a partir do eixo
        J = np.zeros((n + 1, len(P3)), int)
        for k in range(n + 1):
            for i, p in enumerate(P3):
                J[k, i] = prox[0]
                mc.juntas[prox[0]] = m.juntas[b["i"]] + x[k] * e1 + p
                prox[0] += 1
        for nome, ids, t in g["linhas"]:
            a = aj.get(f"{f}:{nome}") or {}
            if a.get("excluir"):
                continue
            t = float(a.get("t") or t)
            mat = a.get("mat") or s.get("Material", "")
            sec = f"CASCA_{t:g}_{mat}"
            if sec not in mc.secoes_area:
                mc.secoes_area[sec] = AR.secao_area_padrao("casca", mat, t)
            for k in range(n):
                for i, j in zip(ids, ids[1:]):
                    mc.areas[prox[1]] = {"nos": [int(J[k, i]), int(J[k + 1, i]), int(J[k + 1, j]), int(J[k, j])],
                                         "secao": sec, "perfil": f"{f}:{nome}"}
                    extra = {c: a[c] for c in ("form", "ref", "razao") if a.get(c) not in (None, "")}
                    if extra:
                        areas_cfg[f"area:{prox[1]}"] = extra
                    prox[1] += 1
        for k, jt in ((0, b["i"]), (n, b["j"])):                                   # corpo rígido na ponta
            mc.areas[prox[1]] = {"nos": [int(jt), *map(int, J[k])], "secao": "CORPO_CASCA"}
            prox[1] += 1
        if b.get("rel_i") or b.get("rel_j"):
            rotulas.append(f)
        _cargas(mc, f, x, J, P3, e1, L)
        mc.casca_mapa[f] = {"x": x, "juntas": J, "pts": g["pts"]}
        del mc.barras[f]
    if areas_cfg:
        CC._v(mc)[CC.K_AREAS] = areas_cfg
    if rotulas:
        mc.avisos_casca.append(f"Cascas: rótula/liberação na ponta das barras {', '.join(map(str, rotulas[:8]))} não é "
                               "representada (a seção da ponta fica presa à junta por corpo rígido)")
    return mc


def _cargas(mc, f, x, J, P3, e1, L) -> None:
    """Cargas da barra f → forças nos nós da malha (regra no cabeçalho); tira as da barra."""
    for nome, p in mc.padroes.items():
        novas = []
        for cb in [c for c in p.barras if c.barra == f]:
            d = np.asarray(cb.direcao, float)
            face = _face(P3, d, e1)
            F = _forcas_estacoes(x, cb.trechos, L)
            for k, Fk in enumerate(F):
                for i in face:
                    novas.append((int(J[k, i]), np.r_[d * Fk / len(face), np.zeros(3)]))
        for cp in [c for c in p.pontos if c.barra == f]:
            d = np.asarray(cp.direcao, float)
            face = _face(P3, d, e1)
            k = int(np.clip(np.searchsorted(x, cp.dist) - 1, 0, len(x) - 2))
            r = (cp.dist - x[k]) / max(x[k + 1] - x[k], 1e-12)
            for kk, w in ((k, 1 - r), (k + 1, r)):
                for i in face:
                    novas.append((int(J[kk, i]), np.r_[d * cp.P * w / len(face), np.zeros(3)]))
        if any(c[0] == f for c in list(p.deformacoes) + list(getattr(p, "curvaturas", []))):
            mc.avisos_casca.append(f"Cascas: padrão {nome}: deformação/temperatura na barra {f} não entra nas cascas")
        p.barras = [c for c in p.barras if c.barra != f]
        p.pontos = [c for c in p.pontos if c.barra != f]
        p.deformacoes = [c for c in p.deformacoes if c[0] != f]
        if hasattr(p, "curvaturas"):
            p.curvaturas = [c for c in p.curvaturas if c[0] != f]
        p.nos = list(p.nos) + novas


def modelo_analise(proj):
    """O modelo que a análise do projeto usa: o próprio proj.sap em BARRAS; em CASCAS a cópia convertida (guardada
    até a próxima edição — Projeto._entrada a descarta junto com as malhas)."""
    m = proj.sap
    if not CC.em_cascas(m):
        return m
    mc = proj.__dict__.get("_sap_casca")
    if mc is None:
        mc = proj.__dict__["_sap_casca"] = converter(m)
    return mc


def malha_analise(proj, combo: str, reaproveitada):
    """Malha de cálculo da combinação sobre o modelo de análise (modelo_analise); em CASCAS os avisos da conversão
    entram nos avisos da malha. `reaproveitada` = nucleo.sap.mastan_cargas.malha."""
    sap = modelo_analise(proj)
    r = reaproveitada(sap, combo, proj._moldes, leve=True, cache=proj._cargas)
    if sap is not proj.sap and getattr(sap, "avisos_casca", None):
        r[1].setdefault("avisos", []).extend(sap.avisos_casca)
    return r
