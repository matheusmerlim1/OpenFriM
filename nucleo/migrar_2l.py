"""Dupla cantoneira (Shape "Double Angle") de arquivo gravado antes de 25/dez: as abas horizontais ficavam EMBAIXO
(face −2, CGOffset2 < 0) e o SAP2000 sempre as desenha EM CIMA (+2) — o mesmo .$2k dava, no SAP2000, a F9 com as
abas trocadas (razão até 35 % acima da do programa). Agora o programa segue o SAP2000 (trelica_perfis.
_dupla_cantoneira) e o arquivo antigo é virado na leitura SEM mudar a peça no espaço: a seção é espelhada em 2
(contorno, CGOffset2, S33Top ↔ S33Bot; J e Cw como o SAP2000) e cada barra dela gira 180° em torno do eixo 1 (ângulo
+ 180°, ponto de inserção espelhado, joint offset local com 2 e 3 trocados de sinal); os grupos dos membros do
esboço com a seção ganham os mesmos 180° (editar o membro refaz as barras iguais)."""
from __future__ import annotations

import numpy as np

ESPELHO = {1: 9, 2: 8, 3: 7, 4: 6, 6: 4, 7: 3, 8: 2, 9: 1}      # ponto cardinal girado 180° em torno do eixo 1


def antiga(s: dict) -> bool:
    """Seção 2L na convenção antiga (abas horizontais em −2)."""
    try:
        return s.get("Shape") == "Double Angle" and float(s.get("CGOffset2") or 0.0) < 0
    except (TypeError, ValueError):
        return False


def virar_secao(s: dict) -> None:
    """Espelha a seção em 2 (no lugar)."""
    from nucleo.sap.props_sap import _cantoneira
    s["CGOffset2"] = -float(s["CGOffset2"])
    s["S33Top"], s["S33Bot"] = s.get("S33Bot"), s.get("S33Top")
    if s.get("Contorno"):
        s["Contorno"] = [(np.round(np.asarray(a, float).reshape(-1, 2) * [1, -1], 3) + 0.0)[::-1].tolist()
                         for a in s["Contorno"]]
    try:
        d, t = float(s["t3"]), float(s.get("tf") or s["tw"])
        b = (float(s["t2"]) - float(s.get("dis", 0) or 0)) / 2
        s["TorsConst"] = 2 * _cantoneira(d, b, t, t)["TorsConst"]
        s["Cw"] = 2 * t ** 3 / 36 * ((b - t / 2) ** 3 + (d - t / 2) ** 3)
    except (KeyError, TypeError, ValueError):
        pass


def virar_barra(b: dict) -> None:
    """Gira a barra 180° em torno do eixo 1 (a peça fica no mesmo lugar com a seção espelhada)."""
    b["ang"] = (float(b.get("ang", 0.0) or 0.0) + 180.0) % 360.0
    b["cardinal"] = ESPELHO.get(int(b.get("cardinal", 10) or 10), int(b.get("cardinal", 10) or 10))
    o = b.get("jt_off")
    if o and o.get("sis") == "Local":
        for k in ("i", "j"):
            v = list(o[k])
            o[k] = [v[0], -v[1], -v[2]]


def migrar(m) -> list[str]:
    """Vira as 2L antigas do modelo; devolve os nomes das seções viradas."""
    viradas = [n for n, s in m.secoes.items() if antiga(s)]
    if not viradas:
        return []
    for n in viradas:
        virar_secao(m.secoes[n])
    for b in m.barras.values():
        if b.get("secao") in viradas:
            virar_barra(b)
    for reg in (getattr(m, "esboco", None) or {}).get("membros", []) or []:
        if reg.get("secao") in viradas:
            for g in reg.get("grupos", []) or []:
                if "ang" in g:
                    g["ang"] = (float(g.get("ang") or 0.0) + 180.0) % 360.0
                if isinstance(g.get("cardinal"), int):
                    g["cardinal"] = ESPELHO.get(g["cardinal"], g["cardinal"])
    return viradas
