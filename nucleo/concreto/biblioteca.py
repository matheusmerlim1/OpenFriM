"""Biblioteca de seções típicas de concreto (pedido de 23/dez: "igual da seleção de perfil, alguns tipos já definidos e
um botão para algo mais específico"): pilares retangulares e circulares e vigas retangulares que aparecem no painel
Membro estrutural em Norma "Concreto armado" › Tipo › Tamanho, como os perfis de aço do catálogo.

Nome do tamanho em cm, sem o material (P20X20, PD30, V15X40); a seção criada no modelo leva o concreto escolhido no
painel: P20X20-C25. A armadura de partida de cada tamanho NÃO é tabela fixa: sai de uma busca pelo arranjo de menor
área de aço que passa nas verificações de detalhamento do próprio programa (nucleo.concreto.detalhamento.avisos, com a
NBR 6118:2023 — barras e estribos mínimos, espaçamentos, ρ mínimo, Ø ≤ b/8…) para o fck do concreto. O único aviso
que fica é o que vem do tamanho e não da armadura: pilar com menor dimensão < 19 cm (NBR 6118 13.2.3, γn).
O botão Editar… do painel abre o diálogo Pilar/Viga de concreto sobre esse arranjo para personalizar."""
from __future__ import annotations

import copy
import functools
import re
from types import SimpleNamespace

from . import armadura as AR, materiais as MA, secoes as SC
from .detalhamento import avisos_ctx, contexto
from .normas import norma

NORMA = "Concreto armado"
PILAR_RET, PILAR_CIRC, VIGA_RET = "Pilar retangular", "Pilar circular", "Viga retangular"
PILARES = ((140, 300), (150, 300), (190, 190), (200, 200), (200, 300), (200, 400), (250, 250), (300, 300),
           (300, 400), (300, 500), (400, 400), (400, 600), (500, 500))
CIRCULARES = (300, 400, 500)
VIGAS = ((120, 300), (120, 400), (140, 300), (140, 400), (150, 400), (150, 500), (200, 400), (200, 500), (200, 600),
         (250, 600), (300, 600))
SO_DO_TAMANHO = ("13.2.3",)            # aviso que vem da dimensão da seção, não da armadura
CLASSES = (20, 25, 30, 35, 40, 45, 50)  # concretos oferecidos no painel (C20 a C50)
FCK_PADRAO = 25.0
NORMA_DET = "NBR 6118:2023"


def _cm(x: float) -> str:
    return f"{x / 10:g}"


def nome(elemento: str, forma: str, b: float, h: float) -> str:
    """P20X20 · PD30 · V15X40 (cm)."""
    pre = "P" if elemento == "pilar" else "V"
    return f"{pre}D{_cm(h)}" if forma == "Circle" else f"{pre}{_cm(b)}X{_cm(h)}"


def _itens() -> dict:
    """{nome: (elemento, forma, b, h, tipo)}."""
    out = {}
    for b, h in PILARES:
        out[nome("pilar", "Rectangular", b, h)] = ("pilar", "Rectangular", float(b), float(h), PILAR_RET)
    for d in CIRCULARES:
        out[nome("pilar", "Circle", d, d)] = ("pilar", "Circle", float(d), float(d), PILAR_CIRC)
    for b, h in VIGAS:
        out[nome("viga", "Rectangular", b, h)] = ("viga", "Rectangular", float(b), float(h), VIGA_RET)
    return out


ITENS = _itens()


def tipos() -> dict:
    """{tipo: [nomes]} para o seletor (Norma "Concreto armado")."""
    g: dict = {}
    for n, it in ITENS.items():
        g.setdefault(it[4], []).append(n)
    return g


def e_tamanho(nome_: str) -> bool:
    return nome_ in ITENS


def base_de(secao: str) -> str | None:
    """Tamanho da biblioteca de uma seção do modelo (P20X20-C25 → P20X20)."""
    b = re.sub(r"-[^-]+$", "", secao or "")
    return b if b in ITENS else None


def primeiro(elemento: str) -> str:
    return "P20X20" if elemento == "pilar" else "V15X40"


def _modelo_falso(fck: float):
    return SimpleNamespace(materiais={"C": MA.concreto(fck), "CA-50": MA.armadura("CA-50")}, verificacao={})


def _problemas(ctx: dict, nm) -> list:
    return [a for a in avisos_ctx(ctx, nm)
            if not (a.get("nivel") == "aviso" and a.get("item") in SO_DO_TAMANHO)]


def _candidatos(elemento: str, forma: str, b: float, h: float) -> list:
    """Arranjos longitudinais em ordem crescente de área de aço."""
    out = []
    ds = (10.0, 12.5, 16.0, 20.0, 25.0)
    if elemento == "pilar" and forma == "Circle":
        out = [{"n_b": 2, "n_h": 2, "d_canto": d, "d_face": d, "n_circ": n} for d in ds for n in range(6, 25)]
    elif elemento == "pilar":
        out = [{"n_b": nb, "n_h": nh, "d_canto": d, "d_face": d, "n_circ": 6}
               for d in ds for nb in range(2, 9) for nh in range(2, 9)]
    else:
        vs = (8.0, 10.0, 12.5, 16.0, 20.0)
        out = [[{"face": "sup", "barras": [[ns, dsup]]}, {"face": "inf", "barras": [[ni, di]]}]
               for dsup in vs for ns in (2, 3) for di in vs for ni in range(2, 7) if ns * dsup ** 2 <= ni * di ** 2]
    c = AR.padrao(elemento)

    def area_de(x):
        c["pilar" if elemento == "pilar" else "camadas"] = x
        return AR.area_aco(AR.barras(c, forma, b, h))
    return sorted(out, key=area_de)


S_BOM = 120.0                           # mm: estribo mais fino só se der para espaçar ao menos isso


def _estribo(c: dict, forma: str, b: float, h: float, m) -> bool:
    """Estribo de partida: para cada Ø (do menor) o maior s que passa (múltiplo de 10 mm até 300); fica o 1º Ø com
    s ≥ 12 cm (senão o de maior s). False = nenhum passa."""
    melhor = None
    nm = norma(NORMA_DET)
    for d in AR.BITOLAS_ESTRIBO:
        c["estribo"]["d"] = d
        # barras, As, d útil… não dependem do espaçamento: contexto 1× por Ø, só o s muda dentro dele (tempo r45)
        ctx = contexto(SC.montar("x", forma, b, h, "C", c), m)
        est = ctx["conc"]["estribo"]
        for s in range(300, 40, -10):
            c["estribo"]["s"] = est["s"] = float(s)
            if not _problemas(ctx, nm):
                if melhor is None or s > melhor[1]:
                    melhor = (d, s)
                break
        if melhor is not None and melhor[1] >= S_BOM:
            break
    if melhor is None:
        return False
    c["estribo"]["d"], c["estribo"]["s"] = melhor[0], float(melhor[1])
    return True


@functools.lru_cache(maxsize=None)
def _arranjo(nome_: str, fck: float) -> dict:
    """Primeiro arranjo (menor As) que passa no detalhamento, com o estribo de _estribo."""
    el, forma, b, h, _ = ITENS[nome_]
    m = _modelo_falso(fck)
    for cand in _candidatos(el, forma, b, h):
        c = AR.padrao(el)
        c["pilar" if el == "pilar" else "camadas"] = cand
        if _estribo(c, forma, b, h, m):
            return c
    raise ValueError(f"{nome_}: nenhum arranjo de armadura passa no detalhamento")


def arranjo(nome_: str, fck: float = FCK_PADRAO) -> dict:
    """Armadura de partida do tamanho (cópia; pode ser alterada)."""
    return copy.deepcopy(_arranjo(nome_, float(fck)))


def montar(nome_: str, material: str, fck: float = FCK_PADRAO) -> dict:
    """Seção (sem pôr no modelo) do tamanho no concreto dado — nome P20X20-<material>."""
    el, forma, b, h, _ = ITENS[nome_]
    return SC.montar(f"{nome_}-{material}", forma, b, h, material, arranjo(nome_, fck))


def garantir_material(m, material: str) -> str:
    """Concreto no modelo: o que já existe, ou a classe pelo nome (C25 → fck 25)."""
    if MA.e_concreto(m.materiais.get(material)):
        return material
    mm = re.fullmatch(r"C(\d+(?:\.\d+)?)", material or "")
    if not mm:
        raise ValueError(f"material '{material}' não é concreto")
    return MA.garantir_concreto(m, float(mm.group(1)), nome=material)


def criar(m, nome_: str, material: str) -> str:
    """Seção do tamanho no modelo (P20X20-C25); se já existe (talvez editada), fica a do modelo."""
    garantir_material(m, material)
    alvo = f"{nome_}-{material}"
    if SC.e_concreto(m.secoes.get(alvo)):
        return alvo
    el, forma, b, h, _ = ITENS[nome_]
    return SC.criar(m, alvo, forma, b, h, material, arranjo(nome_, MA.fck_de(m, material)))


def legenda(nome_: str, fck: float = FCK_PADRAO) -> str:
    """'Pilar 200 × 200 — 4Ø10 · Ø5 c/12' do tamanho."""
    return SC.resumo(montar(nome_, "C", fck))
