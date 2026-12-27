"""Esbeltez local das mesas e da alma de I e U na AISC 360 como o SAP2000 26 dimensiona (erros-12): U fora da
biblioteca AISC16M = perfil SOLDADO (Tab. B4.1a caso 2 e B4.1b caso 11, com kc) e mesas esbeltas na compressão
(E7.1, largura efetiva). Funções usadas por nucleo.normas.aisc360_16 e pelo passo a passo (nucleo.passo.aisc)."""
from __future__ import annotations

import math


def _laminado(s: dict) -> bool:
    """U da biblioteca AISC16M do SAP2000 (FromFile): laminado. Os demais (catálogo fora da biblioteca, paramétrico,
    Meus perfis…) o SAP2000 26 dimensiona como SOLDADOS na mesa não compacta (erros-12, medido)."""
    from nucleo.edicao.exportar_sap import da_biblioteca
    try:
        return da_biblioteca(str(s.get("Perfil") or s.get("SectionName") or ""), s)
    except (KeyError, OSError, ValueError):
        return True


def perfil_s(s: dict) -> bool:
    """Perfil S (mesas inclinadas) da biblioteca AISC16M: o SAP2000 26 tira o Cw do r_ts da F2 das mesas retangulares
    (tf·bf³·h0²/24), não da tabela (erros-21; no W/HP ele usa o tabelado)."""
    from nucleo.edicao.secoes import catalogo
    nome = str(s.get("SectInFile") or s.get("Perfil") or s.get("SectionName") or "")
    try:
        return catalogo().get(nome, {}).get("familia") == "S (AISC)" and _laminado(s)
    except (OSError, ValueError):
        return False


def lr_mesa(sec, E, Fy) -> float:
    """λr da mesa não compacta na flexão em torno do eixo forte (Tab. B4.1b): laminado 1,0·√(E/Fy) (caso 10);
    U SOLDADO 0,95·√(kc·E/FL), FL = 0,7·Fy, kc = 4/√(h/tw) entre 0,35 e 0,76 (caso 11) — como o SAP2000: o U fora
    da biblioteca (Ue 300: 23,1 × 28,3) dava razões 10–15 % abaixo das dele (erros-12)."""
    if not sec.soldado:
        return 1.0 * math.sqrt(E / Fy)
    h = sec.d - 2 * sec.tf
    kc = min(max(4 / math.sqrt(h / sec.tw), 0.35), 0.76)
    return 0.95 * math.sqrt(kc * E / (0.7 * Fy))


def c2_e7(c1: float) -> float:
    """c2 = (1 − √(1 − 4·c1))/(2·c1), a expressão de onde saem os c2 da Tab. E7.1 — o SAP2000 26 usa a conta, não os
    valores arredondados: 1,3079 (c1 = 0,18; tabela 1,31) e 1,4854 (c1 = 0,22; tabela 1,49). Com os da tabela o λ
    efetivo ficava 1,00159 (alma) e 1,00308 (mesa) menor e o Pc do I/U soldado até 0,21 % acima do SAP2000
    (erros-18, medido em testes/erro_i_soldado_sap.json)."""
    return (1 - math.sqrt(1 - 4 * c1)) / (2 * c1)


C2_ALMA, C2_MESA = c2_e7(0.18), c2_e7(0.22)


def _largura_efetiva(b, lam, lr, c1, c2, Fy, Fcr):
    """E7-2/E7-3: largura efetiva de um elemento esbelto (b se λ ≤ λr·√(Fy/Fcr))."""
    if lam <= lr * math.sqrt(Fy / Fcr):
        return b
    Fel = (c2 * lr / lam) ** 2 * Fy
    return b * (1 - c1 * math.sqrt(Fel / Fcr)) * math.sqrt(Fel / Fcr)


def _area_efetiva_alma(sec, E, Fy, Fcr):
    """E7.1: largura efetiva da alma esbelta (elemento enrijecido), c1 = 0,18, c2 = c2_e7(c1) ≈ 1,31; no U também as
    mesas esbeltas (elemento não enrijecido, b = bf, Tab. E7.1 c: c1 = 0,22, c2 ≈ 1,49) com o λr da Tab. B4.1a — laminado
    0,56·√(E/Fy) (caso 1), U SOLDADO 0,64·√(kc·E/Fy) (caso 2): como o SAP2000 26 (erros-12: sem as mesas, a
    compressão do U fora da biblioteca saía até 50 % acima da dele)."""
    if sec.forma not in ("I/Wide Flange", "Channel", "Double Channel"):
        return sec.A
    h = sec.d - 2 * sec.tf
    lr = 1.49 * math.sqrt(E / Fy)
    dupla = sec.forma == "Double Channel"            # 2 almas e 4 mesas de largura bf (a de uma U; erros-33)
    A = sec.A - (2 if dupla else 1) * (h - _largura_efetiva(h, h / sec.tw, lr, 0.18, C2_ALMA, Fy, Fcr)) * sec.tw
    if sec.tf:
        if sec.soldado:
            kc = min(max(4 / math.sqrt(h / sec.tw), 0.35), 0.76)
            lrf = 0.64 * math.sqrt(kc * E / Fy)
        else:
            lrf = 0.56 * math.sqrt(E / Fy)
        b = sec.bf if sec.forma != "I/Wide Flange" else sec.bf / 2      # I: 4 meias mesas (erros-14)
        n = 2 if sec.forma == "Channel" else 4
        A -= n * (b - _largura_efetiva(b, b / sec.tf, lrf, 0.22, C2_MESA, Fy, Fcr)) * sec.tf
    return A
