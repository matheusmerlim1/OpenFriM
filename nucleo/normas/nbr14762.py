"""Verificação pela ABNT NBR 14762:2010 (perfis formados a frio) e a opção "NBR 8800 + NBR 14762 (mais desfavorável)"
— 20/dez. Unidades N e mm; esforços na convenção do SAP2000.

Perfis tratados como formados a frio: U (Channel, inclui a 2LU), cantoneira (Angle) e o perfil composto (General com
as partes). As contas são as de nucleo.normas.composto com formado a frio (9.7 compressão com γ = 1,20, χ e
flexo-torção; 9.2.2 largura efetiva; 9.8 flexão W·fy e FLT com γ = 1,10; 9.9 interação linear): para U e cantoneira
as paredes, o centro de cisalhamento e o coeficiente de Wagner saem das dimensões da seção.
Tubos e perfis laminados/soldados (I, caixão, tubo) continuam pela NBR 8800 (aviso no resultado).
"""
from __future__ import annotations

from dataclasses import replace

from . import composto as C
from . import composto_elastico as CE
from . import nbr8800

FRIO = ("Channel", "Angle")
AVISO_8800 = "forma não formada a frio (tubo, I, caixão…): verificada pela NBR 8800"


def _dados_aberto(sec) -> dict | None:
    """CompostoDados equivalente de U / cantoneira (formado a frio, seção aberta)."""
    s = {"Shape": sec.forma, "t3": sec.d, "t2": sec.bf, "tf": sec.tf, "tw": sec.tw}
    if sec.forma == "Channel":                    # simetria no eixo 3 (x): centro de cisalhamento atrás da alma
        x0, y0 = -sec.xo, 0.0
    elif sec.forma == "Angle":                    # centro de cisalhamento no encontro das linhas médias das abas
        A = sec.A or 1.0
        bf, d, tf, tw = sec.bf, sec.d, sec.tf, sec.tw
        xb = (bf * tf * bf / 2 + (d - tf) * tw * tw / 2) / A      # centroide a partir do talão, ao longo de cada aba
        yb = (bf * tf * tf / 2 + (d - tf) * tw * (tf + (d - tf) / 2)) / A
        x0, y0 = xb - tw / 2, -(yb - tf / 2)                       # talão em (+x, −y) (convenção do programa)
    else:
        return None
    return {"paredes": CE.paredes([s]), "formado_frio": True, "fechada": False, "celulas": 0, "x0": x0, "y0": y0,
            "wagner3": 0.0, "wagner2": 0.0}


def _cantoneira_8800(sec):
    """Cantoneira simples para a NBR 8800 pelas contas do perfil composto (laminado); Z que não veio na seção
    (0 — a do SAP2000 traz Z33 = Z22 = 0) sai das duas abas de canto vivo."""
    from ..edicao.secoes import _ret_props
    s = replace(sec, composto={**_dados_aberto(sec), "formado_frio": False})
    if sec.Zx > 0 and sec.Zy > 0:
        return s
    *_, z33, z22 = _ret_props([(0.0, sec.tf, 0.0, sec.bf), (sec.tf, sec.d, 0.0, sec.tw)])
    return replace(s, Zx=sec.Zx if sec.Zx > 0 else z33, Zy=sec.Zy if sec.Zy > 0 else z22)


def _com_composto(sec, cd: dict):
    """replace(sec, composto=cd) sem o __init__ (a Secao não tem __post_init__) — a verificação chama isto a cada
    barra × combinação (tempo r62)."""
    s = object.__new__(type(sec))
    s.__dict__.update(sec.__dict__)
    s.composto = cd
    return s


def secao_frio(sec):
    """Secao com os dados de formado a frio (None se a forma não é formada a frio)."""
    if sec.composto is not None:
        return _com_composto(sec, {**sec.composto, "formado_frio": True})
    cd = _dados_aberto(sec)
    return None if cd is None else _com_composto(sec, cd)


def verificar_barra(sec, E: float, nu: float, Fy: float, L: float, estacoes: dict, metodo: str = "", **opc):
    """NBR 14762 (U, cantoneira, composto); demais formas pela NBR 8800 com aviso."""
    sf = secao_frio(sec)
    if sf is None:
        r = nbr8800.verificar_barra(sec, E, nu, Fy, L, estacoes, metodo, **opc)
        r.detalhes = {**(r.detalhes or {}), "avisos": [*(r.detalhes or {}).get("avisos", []), AVISO_8800]}
        return r
    return C.verificar_barra(sf, E, nu, Fy, L, estacoes, metodo, nbr8800.GAMA_A1.get(metodo, 1.10))


def verificar_ambas(sec, E: float, nu: float, Fy: float, L: float, estacoes: dict, metodo: str = "", **opc):
    """Pelas duas normas; vale a mais desfavorável, com as duas razões em detalhes["razoes_normas"]."""
    s88 = sec if sec.composto is None else _com_composto(sec, {**sec.composto, "formado_frio": False})
    if sec.composto is None and sec.forma == "Angle":    # 24/dez: nbr8800 não tem cantoneira (dava razão ∞) —
        s88 = _cantoneira_8800(sec)                      # paredes pelo Anexo F, como o perfil composto
    r88 = nbr8800.verificar_barra(s88, E, nu, Fy, L, estacoes, metodo, **opc)
    sf = secao_frio(sec)
    if sf is None:
        r88.detalhes = {**(r88.detalhes or {}), "razoes_normas": {C.N8800: r88.razao}}
        return r88
    r14 = C.verificar_barra(sf, E, nu, Fy, L, estacoes, metodo, nbr8800.GAMA_A1.get(metodo, 1.10))  # = verificar_barra
    rz = {C.N8800: r88.razao, C.N14762: r14.razao}
    r = r14 if r14.razao > r88.razao else r88
    r.detalhes = {**(r.detalhes or {}), "razoes_normas": rz,
                  "norma_governante": C.N14762 if r is r14 else C.N8800}
    return r


def preparar_lote(sec, E: float, nu: float, Fy: float, L: float, metodo: str = "", **opc):
    """Lote (nucleo.normas.lote) das formas que não são formadas a frio (tubo, I laminado…): vão só pela NBR 8800 —
    a mesma razão em verificar_barra e verificar_ambas —, então o lote da NBR 8800 escolhe a combinação que governa;
    o Resultado sai da norma inteira chamada só com ela. Formado a frio (U, cantoneira, composto): None, o laço
    barra a barra de antes (tempo r62)."""
    if secao_frio(sec) is not None:
        return None
    return nbr8800.preparar_lote(sec, E, nu, Fy, L, metodo, **opc)
