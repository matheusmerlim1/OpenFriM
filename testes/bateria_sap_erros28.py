"""Bateria OpenFriM × SAP2000 (erros-28): sobrescritas do dimensionamento de aço (OVERWRITES - STEEL DESIGN) criadas
pela OAPI (DesignSteel.<código>.SetOverwrite, testes/sap_oapi_extra.overwrites) no pórtico espacial da bateria r24
(bateria_sap_modelos.portico_espacial); valores em erros28_sap.json.

    python -P -m testes.bateria_sap_erros28 <saida.json> [nome,…]    (roda no SAP2000, uma instância por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

# (barra, item da SetOverwrite da AISC 360-16/22, valor): pilares 1 e 3 (engastados), vigas 5 e 6
OW_360 = [(1, 18, 0.7), (1, 19, 0.6), (1, 23, 1.4), (1, 24, 1.2),       # XLMajor, XLMinor, K2Major, K2Minor
          (3, 21, 1.5), (3, 22, 1.3), (3, 28, 1.6), (3, 26, 0.6),       # K1Major, K1Minor, Cb, CmMajor
          (5, 20, 0.5), (5, 25, 1.3), (6, 28, 2.0), (6, 27, 0.7)]       # XLLTB, KLTB, Cb, CmMinor
# AISC-ASD89 e API RP2A-WSD2014 (sondado: 17/18 = XLMajor/XLMinor, 19/20 = XKMajor/XKMinor, 21/22 = Cm, 23 = Cb)
OW_ASD = [(1, 17, 0.7), (1, 18, 0.6), (1, 19, 1.4), (1, 20, 1.2), (2, 21, 0.4), (2, 22, 0.5),
          (3, 21, 0.6), (3, 23, 1.6), (5, 18, 0.5), (6, 23, 2.0), (6, 22, 0.7), (4, 19, 0.8)]

XLLTB = (0.5, 0.4, 0.3, 0.7)          # vigas()/OW_VIGAS: Cb do trecho destravado (XLLTB < 1)
OW_VIGAS = [(k + 1, 20, v) for k, v in enumerate(XLLTB)]


def vigas():
    """Quatro vigas W200X26.6 biapoiadas de 6 m lado a lado (uma barra cada; q = 5 N/mm, a 4ª com momento de 20 kN·m
    na ponta J): o Cb e o Mn com XLLTB < 1 (o SAP2000 divide a barra em trechos)."""
    import numpy as np
    from nucleo.edicao import nos_barras as NB
    from nucleo.edicao.secoes import secao_catalogo
    from testes.bateria_sap_modelos import Padrao, _base, _combo, _dist
    m = _base(0.0)
    m.secoes["V"] = dict(secao_catalogo("W200X26.6", "A36"), SectionName="V")   # nome ≠ perfil: o SAP2000 usa
                                                                                  # as propriedades do .$2k
    p = Padrao("P", 0.0)
    for k in range(len(XLLTB)):
        a, b = NB.adicionar_no(m, 0, 2000.0 * k, 0), NB.adicionar_no(m, 6000, 2000.0 * k, 0)
        v = NB.adicionar_barra(m, a, b, "V")
        m.restricoes[a] = (True, True, True, True, False, False)
        m.restricoes[b] = (False, True, True, False, False, False)
        p.barras.append(_dist(v, 5.0, L=6000.0))
        if k == 3:
            p.nos.append((b, np.array([0, 0, 0, 0, 20e6, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def modelo(nome: str = "portico"):
    if nome == "vigas":
        return vigas()
    from testes.bateria_sap_modelos import portico_espacial
    return portico_espacial()


def oapi(ow=OW_360, nome: str = "portico") -> dict:
    m = modelo(nome)
    return {"overwrite_aco": [[m.nome_barra(f), it, v] for f, it, v in ow]}


def sap(codigo: str = "AISC 360-16", ow=OW_360, nome: str = "portico") -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(modelo(nome), t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(oapi(ow, nome)))
        T = rodar(s2k, t / "out.json", codigo, "ASD", "C1", "", "", str(t / "o.json") if ow else "")
    return {k: v for k, v in T.items() if k.startswith(("STEEL DESIGN", "OVERWRITES"))}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else ["360-16", "360-16_sem"]
    out = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        cod = {"360-16": "AISC 360-16", "360-22": "AISC 360-22", "asd89": "AISC-ASD89",
               "api": "API RP2A-WSD2014"}[n.split("_")[0]]
        if n.endswith("_vigas"):
            out[n] = sap(cod, OW_VIGAS, "vigas")
        else:
            out[n] = sap(cod, [] if n.endswith("_sem") else OW_360 if n.startswith("360") else OW_ASD)
        saida.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
