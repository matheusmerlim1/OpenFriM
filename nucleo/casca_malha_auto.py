"""Malha automática das cascas que CABE NA MEMÓRIA (decisão do usuário, 28/dez): em modelos grandes no modo CASCAS
o tamanho do elemento AUTOMÁTICO (1/4 da maior dimensão da seção, nucleo/casca_perfil.tamanho_auto) gerava malhas
que não cabiam (galpão de 1 913 barras: 3,1 M cascas, ~19 M GDL → MemoryError na LU).

Antes de converter, estima a memória da análise pela malha (nós das cascas → GDL → memória medida por GDL) e a
compara com o teto do programa (RAM livre, ou o que resta no Job Object do processo — nucleo/paralelo). Se não
cabe com folga, aumenta o tamanho automático de forma UNIFORME (fator sobre o tamanho de todas as barras
automáticas), respeitando o mínimo de elementos ao longo da barra (4; se nem assim couber, 2) e pelo menos 1 na
largura de cada parede (o tubo continua com N_TUBO lados). Nada muda:
- nas barras com malha configurada à mão (Configurar cascas: malha da barra ou tamanho geral "CascaTamPerfil");
- nos modelos que já cabem (fator 1: os mesmos tamanhos, resultados iguais bit a bit).
Se nem a malha mais grossa couber, a análise para com aviso claro (nunca MemoryError).

ajuste(m) → dict {"fator", "n_min", "cascas", "cascas_pedido", "gdl", "mb", "orcamento", "cabe", "ajustada"}."""
from __future__ import annotations

import math
import sys

# memória FÍSICA da 1ª ordem em cascas: pico do conjunto de trabalho (MB) medido em galpões em cascas de 51 mil a
# 782 mil GDL (28/dez; montagem + K + LU do SuperLU com ~190 termos por GDL + modelo convertido): 381, 768, 1 337,
# 2 259 e 2 912 MB → 300 MB + 3,6 kB por GDL (−10 % a +27 %; teste em testes/test_casca_malha_auto)
MB_POR_GDL = 0.0036
MB_BASE = 300.0
# o SuperLU RESERVA (commit) além do que toca: no Job Object com teto (limitador de 1/3 da RAM) a memória
# reservada chega a ~1,35× a física (galpão (2,2): 3,9 GB × 2,9 GB) → usa até 65 % do teto
FOLGA = 0.65
FATORES = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0, 16.0, 24.0, 32.0, 48.0, 64.0, 128.0, 256.0)
N_MIN = (4, 2)                                # elementos ao longo da barra: 4; se nem assim couber, 2


def orcamento_mb() -> float:
    """Teto do programa: a RAM livre, ou o que resta no Job Object do processo se for menor."""
    from . import paralelo as P
    ram = P.ram_livre_mb() or float("inf")
    job = P.job_livre_mb()
    return min(ram, job) if job is not None else ram


def mb_estimado(gdl: int) -> float:
    return MB_BASE + MB_POR_GDL * gdl


def uso_processo_mb() -> float:
    """Conjunto de trabalho atual deste processo (MB); 0 se não der para saber (vale a estimativa inteira)."""
    try:
        if sys.platform == "win32":
            import ctypes
            import ctypes.wintypes as w

            class _PMC(ctypes.Structure):
                _fields_ = [("cb", w.DWORD), ("PageFaultCount", w.DWORD)] + [(f"x{i}", ctypes.c_size_t)
                                                                             for i in range(8)]
            c = _PMC()
            c.cb = ctypes.sizeof(_PMC)
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(c), c.cb):
                return c.x1 / 2 ** 20                     # WorkingSetSize
            return 0.0
        with open("/proc/self/status", encoding="ascii") as fh:
            for linha in fh:
                if linha.startswith("VmRSS:"):
                    return int(linha.split()[1]) / 1024
    except Exception:  # noqa: BLE001 — sem a medida, a estimativa inteira (como antes)
        pass
    return 0.0


def mb_a_mais(mb: float, uso: float) -> float:
    """erros-48: o que a análise ainda vai PEDIR além do que o processo já ocupa. mb (MB_BASE + MB_POR_GDL·GDL) é o
    pico do processo inteiro (Python, numpy, scipy e o modelo já carregados estão nos 300 MB da base), mas o
    orçamento (RAM livre / resto do Job Object) já desconta o que o processo usa — comparar mb com ele contava a
    base duas vezes: com o processo ocupando ~1,8 GB num teto de 2,2 GB, uma coluna de 20 cascas (~2 MB a mais)
    era recusada ("~0,3 GB estimados, 0,4 GB livres")."""
    return mb - min(max(uso, 0.0), MB_BASE)


def tamanho(t0: float, L: float, fator: float, n_min: int) -> float:
    """Tamanho automático ajustado: t0·fator, sem passar de L/n_min (nunca abaixo de t0: fator 1 = t0 exato)."""
    if fator <= 1.0:
        return t0
    return min(t0 * fator, max(t0, L / n_min))


def _barras(m) -> list:
    """[(seção, L, automática, nº de juntas no meio)] das barras que viram cascas."""
    import numpy as np

    from . import casca_conversao as CV
    from .sap.geometria import nos_no_meio
    aj = CV.ajustes(m)
    geral = CV.tam_geral(m)
    meio = nos_no_meio(m) if m.barras else {}
    out = []
    for f, b in m.barras.items():
        a = aj.get(str(f)) or {}
        if a.get("barra"):
            continue
        s = m.secoes.get(b.get("secao")) or {}
        L = float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))
        manual = float(a.get("malha") or 0.0) or geral
        out.append((s, L, manual, len(meio.get(f, ()))))
    return out


def contar(m, fator: float = 1.0, n_min: int = 4, barras=None) -> tuple[int, int]:
    """(cascas, nós livres) da malha das barras com o fator, sem montar a malha (os nós das seções presas por corpo
    rígido — pontas e juntas do meio do vão — saem na eliminação e não contam GDL)."""
    from .casca_perfil import secao, tamanho_auto
    guard: dict = {}
    nc = nn = 0
    for s, L, manual, n_meio in (barras if barras is not None else _barras(m)):
        t0 = manual or tamanho_auto(s)
        tam = t0 if manual else tamanho(t0, L, fator, n_min)
        ch = (id(s), tam)
        if ch not in guard:
            g = secao(s, tam)
            guard[ch] = None if g is None else (len(g["pts"]), sum(len(ids) - 1 for _, ids, _ in g["linhas"]))
        v = guard[ch]
        if v is None:
            continue
        n = max(2, math.ceil(L / tam - 1e-9))
        n += n % 2 + n_meio
        nc += n * v[1]
        nn += (n - 1 - n_meio) * v[0]            # as seções das pontas e das juntas do meio vão ao corpo rígido
    return nc, nn


def ajuste(m, orcamento: float | None = None) -> dict:
    """Fator do tamanho automático que cabe no orçamento (MB; None = orcamento_mb())."""
    barras = _barras(m)
    nos_base = len(m.juntas) + sum(len((a or {}).get("nos", ())) for a in m.areas.values())
    orc = orcamento_mb() if orcamento is None else float(orcamento)
    uso = uso_processo_mb()
    pedido = info = None
    for n_min in N_MIN:
        anterior = None
        for fator in FATORES:
            if n_min != N_MIN[0] and fator == 1.0:
                continue
            nc, nn = contar(m, fator, n_min, barras)
            if pedido is None:
                pedido = nc
            gdl = 6 * (nn + nos_base)
            mb = mb_estimado(gdl)
            info = {"fator": fator, "n_min": n_min, "cascas": nc, "cascas_pedido": pedido, "gdl": gdl, "mb": mb,
                    "orcamento": orc, "cabe": mb_a_mais(mb, uso) <= FOLGA * orc, "ajustada": fator > 1.0}
            if info["cabe"]:
                return info
            if fator > 1.0 and nc == anterior:          # nada mais engrossa (todas no mínimo)
                break
            anterior = nc
    return info


def textos(info: dict) -> list[str]:
    """Avisos da malha ajustada / que não cabe (traduzíveis: modelos em nucleo/idioma/*_casca_auto.json)."""
    if info is None:
        return []
    if not info.get("cabe", True):
        return [f"Cascas: a malha não cabe na memória nem no tamanho máximo automático ({info['cascas']} cascas, "
                f"~{info['mb'] / 1024:.1f} GB estimados, {info['orcamento'] / 1024:.1f} GB livres) — use a análise em "
                "barras, configure malhas maiores em Configurar cascas ou analise uma parte do modelo"]
    if not info.get("ajustada"):
        return []
    return [f"Cascas: malha automática ajustada para caber na memória — elemento {info['fator']:g}× o automático "
            f"(mín. {info['n_min']} ao longo da barra), {info['cascas']} cascas (pedido: {info['cascas_pedido']}), "
            f"~{info['mb'] / 1024:.1f} GB estimados de {info['orcamento'] / 1024:.1f} GB livres"]
