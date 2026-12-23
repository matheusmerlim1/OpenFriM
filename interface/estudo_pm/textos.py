"""Textos da árvore do estudo: apoios, links, cargas (com a força aplicada) e resultantes."""
from __future__ import annotations
import numpy as np
from PySide6.QtWidgets import QDoubleSpinBox
from nucleo import modelador as M
from nucleo.conversor_sap import CargaBarra
from interface.estudo_pm.constantes import CORES_PADRAO, GDL


def fmt(v, c=2) -> str:
    return f"{v:.{c}f}".rstrip("0").rstrip(".").replace(".", ",") if abs(v) >= 10 ** -c / 2 else "0"


def cor_padrao(m, p) -> str:
    """Cor do padrão: a escolhida pelo usuário (Padrao.cor, 23/dez) ou a da paleta pela ordem do padrão."""
    pad = m.padroes.get(p) if p is not None else None
    if pad is not None and getattr(pad, "cor", ""):
        return str(pad.cor)
    return CORES_PADRAO[list(m.padroes).index(p) % len(CORES_PADRAO)] if p in m.padroes else "#d81b60"


def nome_apoio(r, mu: float | None = None) -> str:
    """Nome da fixação; mu = apoio deslizante com atrito."""
    if mu is not None:
        rot = " ".join(g for g, x in zip(GDL[3:], tuple(r)[3:]) if x)
        return f"Deslizante com atrito μ = {mu:g}".replace(".", ",") + (f" (rotações presas: {rot})" if rot else "")
    r = tuple(bool(x) for x in r)
    for k, v in M.APOIOS.items():
        if v == r:
            return k
    return "Restrito: " + " ".join(g for g, x in zip(GDL, r) if x)


def texto_link(m, k) -> str:
    """Rígido — nós 29–30 (163 mm)."""
    lk = m.links[k]
    gdl = m.props_link.get(lk["prop"], {}).get("gdl", [True] * 6)
    L = float(np.linalg.norm(m.juntas[lk["j"]] - m.juntas[lk["i"]])) if lk["i"] in m.juntas and lk["j"] in m.juntas else 0
    tipo = M.tipo_link(gdl)
    tipo = f"{tipo} ({lk['prop']})" if tipo == "Personalizado" else tipo
    if lk.get("cinta"):                                  # link-cinta (nucleo/cintas): só tração
        tipo = f"Cinta só tração, {lk['cinta']['fixacao']}"
    gap = " gap" if m.props_link.get(lk["prop"], {}).get("tipo") == "Gap" else ""
    return f"{tipo}{gap} — nós {m.nome_junta(lk['i'])}–{m.nome_junta(lk['j'])} " +         (f"({L:.0f} mm)" if L >= 0.5 else "(mesmo lugar)")


def dica_link(m, k) -> str:
    """Dica do link na árvore (cinta: o que ela faz e a fixação)."""
    lk = m.links[k]
    if not lk.get("cinta"):
        return "Duplo clique: editar o link (tipo, nós). Botão direito: excluir."
    from nucleo.cintas_tabela import FIXACOES
    nm, M_ = FIXACOES[lk["cinta"]["fixacao"]]
    return (f"Cinta (só tração): {nm.lower()}, M = {fmt(M_, 1)}, EA = {fmt(lk['cinta']['EA'] / 1e3, 0)} kN. Comprimida "
            "fica frouxa. Força e cinta recomendada: tabela Cintas (Ctrl+T) depois de rodar.\nDuplo clique: editar. "
            "Botão direito: excluir.")


def texto_nodal(j, F) -> str:
    f = ", ".join(f"{e} = {fmt(v / 1e3)}" for e, v in zip(("Fx", "Fy", "Fz"), F[:3]) if abs(v) > 1e-9)
    mo = ", ".join(f"{e} = {fmt(v / 1e6)}" for e, v in zip(("Mx", "My", "Mz"), F[3:]) if abs(v) > 1e-9)
    return f"Nó {j}: " + "; ".join(x for x in (f and f + " kN", mo and mo + " kN·m") if x)


def texto_dist(m, c: CargaBarra) -> str:
    a, b, qa, qb = c.trechos[0]
    q = fmt(qa) if abs(qa - qb) < 1e-9 else f"{fmt(qa)} a {fmt(qb)}"
    bb = m.barras.get(c.barra)
    L = float(np.linalg.norm(m.juntas[bb["j"]] - m.juntas[bb["i"]])) if bb else 0.0
    trecho = "" if a < 0.5 and abs(b - L) < 0.5 else f", de {a:.0f} a {b:.0f} mm"
    extra = f" (+{len(c.trechos) - 1} trecho(s))" if len(c.trechos) > 1 else ""
    F = sum((b_ - a_) * (qa_ + qb_) / 2 for a_, b_, qa_, qb_ in c.trechos) / 1e3     # kN/m × mm → N → kN
    return (f"Barra {m.nome_barra(c.barra)}: {q} kN/m, {nome_direcao(c.direcao)}{trecho}{extra} "
            f"→ força {fmt(F)} kN")


def texto_area(m, c) -> str:
    """Carga de área: q, direção e a força aplicada (q × área)."""
    from nucleo.areas import area_poligono
    A = area_poligono(np.array([m.juntas[j] for j in m.areas[c.area]["nos"]])) if c.area in m.areas else 0.0
    return (f"Área {c.area}: {fmt(c.q * 1e3)} kN/m² × {fmt(A / 1e6)} m², {nome_direcao(c.direcao)} "
            f"→ força {fmt(c.q * A / 1e3)} kN")


def texto_resultante(F) -> str:
    """ΣFx, ΣFy, ΣFz (kN) — só os componentes não nulos."""
    t = [f"Σ{e} = {fmt(v)}" for e, v in zip(("Fx", "Fy", "Fz"), F) if abs(v) > 1e-6]
    return ("; ".join(t) + " kN") if t else "resultante nula"


def nome_direcao(v) -> str:
    """Nome da direção global (X, Y, Z, Gravity) ou o vetor, para cargas que vieram em eixo local do SAP2000."""
    try:
        return M.direcao_nome(v)
    except ValueError:
        return "(" + ", ".join(f"{x:.2f}" for x in v) + ")"


def texto_ponto(m, c) -> str:
    return f"Barra {m.nome_barra(c.barra)}: {fmt(c.P / 1e3)} kN a {c.dist:.0f} mm do nó I, {nome_direcao(c.direcao)}"


# ---------------------------------------------------------------------------------------------------------------
def _spin(unid="", lo=-1e9, hi=1e9, dec=4):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSuffix(f" {unid}" if unid else "")
    s.setGroupSeparatorShown(False)
    s.setMinimumWidth(90)            # a faixa ±1e9 com 4 casas alargava o painel e o ✓ sumia à direita (15/dez)
    return s
