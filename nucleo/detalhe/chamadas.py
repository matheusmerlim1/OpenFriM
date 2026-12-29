"""Chamadas na folha do detalhamento (estado "chamadas"): [{"id", "folha", "tipo", "ponta", "pos", "texto", "numero",
"cor", "raio"}] — ponta e pos no papel (mm, absolutos); a de detalhe ligada a uma vista (vista, centro, raio_mod)
tem o círculo preso à vista-mãe e a vista ampliada "DETALHE X" (nucleo/detalhe/ampliado).

    detalhe — chamada de detalhe como no SOLIDWORKS: círculo fino em volta do que se detalha (centro na ponta, raio
              "raio") e, ligado a ele, o símbolo com o número do detalhe (círculo com o nº)
    nota    — nota com chamada (leader): seta na ponta, linha até o texto, com um trecho horizontal antes dele;
              cor "#c62828" = vermelha (observações de revisão), None = preta
    solda   — símbolo de solda de filete (nucleo/detalhe/anotacoes): seta na junta, linha de referência, triângulo
              e a dimensão ("texto"); "contorno" = solda em todo o contorno
Arrastar move o símbolo/texto (a ponta fica); duplo clique edita o texto ou o número; Delete apaga."""
from __future__ import annotations

import math

TIPOS = ("detalhe", "nota", "corte", "solda")
R_SIMBOLO = 5.0
H_NUM = 3.5
H_TXT = 3.0
RAIO = 8.0
OMBRO = 4.0


def novo_id(est: dict) -> int:
    return 1 + max([int(c.get("id", 0)) for c in est.get("chamadas") or []] + [0])


def proximo_numero(est: dict) -> int:
    ns = [int(c.get("numero") or 0) for c in est.get("chamadas") or [] if c.get("tipo") == "detalhe"
          and str(c.get("numero") or "").isdigit()]
    return 1 + max(ns + [0])


def proxima_letra(est: dict, tipo: str = "detalhe") -> str:
    """Letra do próximo detalhe (ou corte), como no SOLIDWORKS (A, B, … Z, AA, AB…): a primeira ainda livre."""
    usadas = {str(c.get("numero") or "").upper() for c in est.get("chamadas") or [] if c.get("tipo") == tipo}
    k = 0
    while True:
        n, t = k, ""
        while True:
            t = chr(ord("A") + n % 26) + t
            n = n // 26 - 1
            if n < 0:
                break
        if t not in usadas:
            return t
        k += 1


def ligar(c: dict, v) -> None:
    """Liga a chamada de detalhe à vista v (a do clique): centro e raio da região em mm do modelo."""
    from nucleo.detalhe import ampliado as AM, corte as CT, folhas as FL
    if v is None or FL.base(v.id).startswith((AM.PREFIXO, CT.PREFIXO)):
        return
    c["vista"] = v.id
    c["centro"] = list(AM.do_papel(v, *c["ponta"]))
    c["raio_mod"] = float(c.get("raio") or RAIO) * v.escala


def _ate(px, py, x, y, r):
    """Ponto a r da (x, y) na direção da (px, py) — a linha para na borda do círculo."""
    d = math.hypot(px - x, py - y) or 1.0
    return x + (px - x) * r / d, y + (py - y) * r / d


def prims(c: dict) -> list:
    from nucleo.detalhe.primitivas import FINA, MEDIA, _seta
    if c.get("tipo") == "corte":                       # linha de corte: as primitivas vêm de nucleo/detalhe/corte
        return list(c.get("_prims") or [])
    if c.get("tipo") == "solda":                       # símbolo de solda: nucleo/detalhe/anotacoes
        from nucleo.detalhe.anotacoes import prims_solda
        return prims_solda(c)
    px, py = (float(v) for v in c.get("ponta") or (0.0, 0.0))
    x, y = (float(v) for v in c.get("pos") or (px + 15.0, py + 10.0))
    if c.get("tipo") == "detalhe":
        ra = float(c.get("raio") or RAIO)
        out = [("c", px, py, ra, FINA)]
        if math.hypot(x - px, y - py) > ra + R_SIMBOLO:
            a = _ate(x, y, px, py, ra)
            b = _ate(px, py, x, y, R_SIMBOLO)
            out.append(("l", a[0], a[1], b[0], b[1], FINA))
        return out + [("c", x, y, R_SIMBOLO, MEDIA), ("t", x, y, H_NUM, str(c.get("numero") or "?"), "cm", 0.0)]
    s = 1.0 if x >= px else -1.0
    out = [("l", px, py, x, y, FINA), ("l", x, y, x + s * OMBRO, y, FINA), _seta(px, py, px - x, py - y)]
    linhas = str(c.get("texto") or "").split("\n")
    for k, t in enumerate(linhas):
        out.append(("t", x + s * (OMBRO + 1.0), y + 1.0 - k * H_TXT * 1.5, H_TXT, t, "eb" if s > 0 else "db", 0.0))
    return out


def da_folha(est: dict, fid: str, numero: int) -> list[dict]:
    return [c for c in est.get("chamadas") or [] if isinstance(c, dict) and c.get("tipo") in TIPOS
            and str(c.get("folha")) in (str(fid), str(numero))]


def grupos(fo, est: dict) -> list:
    """Chamada de detalhe ligada a uma vista (nucleo/detalhe/ampliado): o círculo segue a vista-mãe."""
    from nucleo.detalhe import ampliado as AM
    from nucleo.detalhe.primitivas import Grupo
    out = []
    from nucleo.detalhe import corte as CT
    for c in da_folha(est, fo.id, fo.numero):
        cr = AM.circulo(fo, c) if c.get("tipo") == "detalhe" else None
        d = dict(c) if cr is None else dict(c, ponta=list(cr[0]), raio=cr[1])
        if c.get("tipo") == "corte":
            d["_prims"] = CT.prims(fo, c)
            if not d["_prims"]:
                continue
        out.append(Grupo("chamada:" + str(c.get("id")), "TEXTO", (0.0, 0.0), prims(d), "chamada", dados=d,
                         cor=c.get("cor") or None))
    return out
