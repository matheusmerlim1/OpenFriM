"""Barra instável na interação H1-1 da AISC ASD 1989 / API RP 2A-WSD (fa ≥ F'e) — erros-15, como o SAP2000 26.

O SAP2000 não dá razão a essa barra: marca-a com "fa > Fe (ASD H1); Design can not proceed" (medido na treliça de U
paramétrico, barras 3 e 18, AISC-ASD89 e API RP2A-WSD2014). O programa guarda RAZAO (> 1: a barra sai como NÃO
atende, vermelha e no topo das listas) só para ordenar e colorir; onde a razão é escrita para o usuário vai o ROTULO
(texto()), e o resultado da barra leva "erro" = MSG (marcar()). Antes a razão aparecia como o número 9,99, como se
tivesse sido calculada."""
from __future__ import annotations

RAZAO = 9.99            # convenção interna (> 1 = não atende); nunca mostrada como número
ROTULO = "fa ≥ F'e"
MSG = ("fa ≥ F'e (H1-1): a amplificação 1/(1 − fa/F'e) não existe — barra instável, a verificação não prossegue "
       "(SAP2000: \"fa > Fe (ASD H1); Design can not proceed\"). Aumente o perfil ou trave a barra.")
STATUS_SAP = "fa > Fe  (ASD H1); Design can not proceed"     # ErrMsg do SAP2000 (com os 2 espaços dele)


def eh(r) -> bool:
    """r = resultado da barra (dict) ou a razão: True se é a barra instável da H1-1."""
    v = r.get("razao", 0.0) if isinstance(r, dict) else r
    try:
        return float(v) >= RAZAO - 1e-9
    except (TypeError, ValueError):
        return False


def marcar(out: dict) -> None:
    """Põe "erro" = MSG nas barras instáveis do resultado da verificação (barra → dict)."""
    for r in out.values():
        if isinstance(r, dict) and eh(r) and str(r.get("eq", "")) in ("H1-1", "6.20"):
            r["erro"] = MSG


def texto(r, casas: int = 2, fmt=None) -> str:
    """A razão como o usuário a lê: ROTULO na barra instável, senão o número (fmt(valor, casas) ou f"{:.{casas}f}")."""
    if (isinstance(r, dict) and r.get("erro") == MSG) or (not isinstance(r, dict) and eh(r)):
        return ROTULO
    v = float(r.get("razao", 0.0) if isinstance(r, dict) else r)
    return fmt(v, casas) if fmt else f"{v:.{casas}f}"


def resumo(res: dict) -> str:
    """Linha do registro depois da verificação ("" se nenhuma barra é instável)."""
    fs = [str(f) for f, r in res.items() if isinstance(r, dict) and r.get("erro") == MSG]
    if not fs:
        return ""
    lista = ", ".join(fs[:12]) + (" …" if len(fs) > 12 else "")
    return (f"Atenção: {len(fs)} barra(s) instável(is) na H1-1 (fa ≥ F'e: {lista}) — sem razão, a verificação não "
            "prossegue, como no SAP2000 (\"Design can not proceed\"). Aumente o perfil ou trave a barra.")
