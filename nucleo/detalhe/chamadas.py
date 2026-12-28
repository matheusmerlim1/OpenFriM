"""Chamadas na folha do detalhamento (estado "chamadas"): [{"id", "folha", "tipo", "ponta", "pos", "texto", "numero",
"cor", "raio"}] — ponta e pos no papel (mm, absolutos).

    detalhe — chamada de detalhe como no SOLIDWORKS: círculo fino em volta do que se detalha (centro na ponta, raio
              "raio") e, ligado a ele, o símbolo com o número do detalhe (círculo com o nº)
    nota    — nota com chamada (leader): seta na ponta, linha até o texto, com um trecho horizontal antes dele;
              cor "#c62828" = vermelha (observações de revisão), None = preta
Arrastar move o símbolo/texto (a ponta fica); duplo clique edita o texto ou o número; Delete apaga."""
from __future__ import annotations

import math

TIPOS = ("detalhe", "nota")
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


def _ate(px, py, x, y, r):
    """Ponto a r da (x, y) na direção da (px, py) — a linha para na borda do círculo."""
    d = math.hypot(px - x, py - y) or 1.0
    return x + (px - x) * r / d, y + (py - y) * r / d


def prims(c: dict) -> list:
    from nucleo.detalhe.primitivas import FINA, MEDIA, _seta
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
    from nucleo.detalhe.primitivas import Grupo
    return [Grupo("chamada:" + str(c.get("id")), "TEXTO", (0.0, 0.0), prims(c), "chamada", dados=dict(c),
                  cor=c.get("cor") or None) for c in da_folha(est, fo.id, fo.numero)]
