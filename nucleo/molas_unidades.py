"""Molas de extremidade de barra (Partial Fixity do SAP2000) nas unidades da tela.

O modelo guarda a rigidez em N·mm/rad (giros T, M2, M3) e N/mm (translações P, V2, V3) — b["mola"], ver
nucleo.edicao.links_cargas.definir_rotulas. A interface mostra e recebe o valor no sistema de unidades escolhido na
caixa "Unidades" (nucleo.grafico.OpcoesGrafico): giro em <momento>/rad (ex. kN·m/rad), translação em
<força>/<comprimento> (ex. kN/m)."""
from __future__ import annotations

from nucleo.grafico import UNIDADES

GLS = ("P", "V2", "V3", "T", "M2", "M3")          # graus de liberdade da ponta, na ordem do SAP2000
GIROS = ("T", "M2", "M3")


def gl(liberacao: str) -> str:
    """"M3I" → "M3"; "PJ" → "P"."""
    return liberacao[:-1]


def e_giro(liberacao: str) -> bool:
    return gl(liberacao) in GIROS


def _un(opc, grandeza: str, padrao: str) -> str:
    return opc.unidade(grandeza) if opc is not None else padrao


def unidade(liberacao: str, opc=None) -> str:
    """Unidade da rigidez na tela: "kN·m/rad" (giro) ou "kN/m" (translação); opc None = kN, kN·m, m."""
    if e_giro(liberacao):
        return _un(opc, "momento", "kN·m") + "/rad"
    uc = _un(opc, "comprimento", "m")
    return f"{_un(opc, 'forca', 'kN')}/{uc}"


def fator(liberacao: str, opc=None) -> float:
    """Multiplica o valor interno (N·mm/rad ou N/mm) para dar o valor na unidade da tela."""
    if e_giro(liberacao):                              # N·mm → kN·m (interno da vista) → escolhida
        return 1e-6 * UNIDADES["momento"][_un(opc, "momento", "kN·m")]
    # N/mm → kN/mm → força escolhida por mm → por comprimento escolhido (valor por mm / mm por unidade)
    return 1e-3 * UNIDADES["forca"][_un(opc, "forca", "kN")] / UNIDADES["comprimento"][_un(opc, "comprimento", "m")]


def para_tela(k: float, liberacao: str, opc=None) -> float:
    """Rigidez interna (N·mm/rad, N/mm) → unidade da tela."""
    return float(k) * fator(liberacao, opc)


def da_tela(v: float, liberacao: str, opc=None) -> float:
    """Valor digitado na unidade da tela → interno (N·mm/rad, N/mm). Negativo é erro; 0 = livre (sem mola)."""
    v = float(v)
    if v < 0:
        raise ValueError(f"a rigidez da mola em {liberacao} não pode ser negativa")
    return v / fator(liberacao, opc)


def texto_barra(b: dict, opc=None, fmt=None) -> str:
    """Resumo das liberações da barra para a tabela: "M3I k=25 kN·m/rad; M2J livre" ("—" sem liberação)."""
    fmt = fmt or (lambda x: f"{x:.4g}")
    molas = b.get("mola") or {}
    partes = []
    for r in tuple(b.get("rel_i") or ()) + tuple(b.get("rel_j") or ()):
        k = float(molas.get(r, 0.0) or 0.0)
        partes.append(f"{r} k={fmt(para_tela(k, r, opc))} {unidade(r, opc)}" if k > 0 else f"{r} livre")
    return "; ".join(partes) or "—"
