"""Bateria OpenFriM × SAP2000 (erros-29): (a) teste controlado da tabela OVERWRITES - STEEL DESIGN gravada PELO
PROGRAMA no .$2k (o validar do runner a recusa por padrão — NAO_TESTADAS); valores em erros29_sap.json.

    python -P -m testes.bateria_sap_erros29 <saida.json> [nome,…]    (roda no SAP2000, uma instância por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ABERTURA_CONTROLADA_S = 15            # abrir o pórtico pequeno leva ~1 s; passou disso, a instância é morta
# (barra, campo da tabela, item da SetOverwrite da AISC 360-16 / ASD 89) — uma sobrescrita só no teste controlado
UMA_360 = (1, "XLMajor", 18)
UMA_ASD = (1, "XLMajor", 17)
# erros-29 (1): itens sondados no SAP2000 26 (sonda_360/sonda_asd89): 360-16/22: 29–32 = B1Major/B1Minor/B2Major/B2Minor,
# 35 = Fy, 36 = Ry, 37–42 = Pnc/Pnt/Mn3/Mn2/Vn2/Vn3, 43 = DCLimit; ASD 89/API: 24 = Fy, 25–30 = Fa/Ft/Fb3/Fb2/Fv2/Fv3
OW1_360 = [(1, 35, 300.0), (5, 35, 300.0), (6, 43, 0.5), (3, 29, 1.3), (3, 30, 1.2), (7, 31, 1.4), (8, 32, 1.5)]
OW1_ASD = [(1, 24, 300.0), (5, 24, 300.0), (6, 24, 200.0)]
OW_CAP_360 = [(2, 37, 400e3), (4, 39, 50e6), (6, 40, 8e6), (7, 38, 600e3)]
OW_CAP_ASD = [(2, 25, 100.0), (4, 27, 120.0), (6, 28, 150.0)]
# erros-29 (2): Cb com XLMinor < 1 (ASD 89 / API): só XLMinor no pilar 1 e na viga 8, só XLMajor no pilar 3
OW_XL_ASD = [(1, 18, 0.6), (8, 18, 0.8), (3, 17, 0.7)]
# erros-29 (3): Pc com a torção (E4) governando — XL curtos e KLTB 0,6/1,0/1,5/2,0 nos quatro pilares (mesma seção)
OW_E4 = [(f, it, 0.3) for f in (1, 2, 3, 4) for it in (18, 19)] + [(1, 25, 0.6), (2, 25, 1.0), (3, 25, 1.5),
                                                                  (4, 25, 2.0)]
E_E4 = 210000.0                       # e4_360_e210: G constante (AISC) ou proporcional ao E?
CONTROLE = {"controle_360": "AISC 360-16", "controle_360_22": "AISC 360-22", "controle_asd89": "AISC-ASD89",
            "controle_api": "API RP2A-WSD2014"}


def modelo_com(cod: str, campos: dict):
    """Pórtico espacial da bateria r24 com m.sobrescritas_aco = {cod: {barra: campos}}."""
    from testes.bateria_sap_modelos import portico_espacial
    m = portico_espacial()
    m.sobrescritas_aco = {cod: {f: dict(v) for f, v in campos.items()}}
    return m


def sap_gravada(codigo: str, cod: str, campos: dict, ler: list) -> dict:
    """.$2k gravado pelo programa (com a tabela) → SAP2000 (vigia de abertura curta); ler = [(barra, item)] relidos
    pela OAPI (GetOverwrite)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m = modelo_com(cod, campos)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(m, t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps({"ler_overwrite": [[m.nome_barra(f), it] for f, it in ler]}))
        T = rodar(s2k, t / "out.json", codigo, "ASD", "C1", "", "", str(t / "o.json"),
                  liberar=("OVERWRITES - STEEL DESIGN - ",), abertura_s=ABERTURA_CONTROLADA_S)
        T["S2K"] = [ln for ln in Path(s2k).read_text(encoding="utf-8").splitlines() if "XL" in ln or "OVERW" in ln]
    return {k: v for k, v in T.items() if k.startswith(("STEEL DESIGN", "OVERWRITES", "GET_", "S2K", "LOG"))}


def sap_oapi(codigo: str, ops: dict, nome: str = "portico", E: float | None = None) -> dict:
    """Pórtico (ou vigas do erros-28) sem tabela no .$2k e operações da OAPI (sap_oapi_extra: overwrite_aco,
    sondar_overwrite) no modelo aberto."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros28 import modelo
    from testes.sap_rodar_norma import rodar
    m = modelo(nome)
    for mat in m.materiais.values():                   # erros-29 (3): G da E4 com outro E
        mat["E"] = E or mat["E"]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(m, t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(ops))
        T = rodar(s2k, t / "out.json", codigo, "ASD", "C1", "", "", str(t / "o.json"))
    return {k: v for k, v in T.items() if k.startswith(("STEEL DESIGN", "OVERWRITES", "SONDA", "LOG", "PROPS"))}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else ["controle_360"]
    out = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        if n.startswith("sonda_"):                          # item da SetOverwrite → campo (valor 0,5 + item/1000)
            cod = CONTROLE["controle_" + n[6:]]
            out[n] = sap_oapi(cod, {"sondar_overwrite": ["1", 1, 50]})
            saida.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
            continue
        if n.startswith(("ow1_", "cap_", "xl_", "e4_")):                 # sobrescritas pela OAPI no pórtico (sem tabela no .$2k)
            cod = CONTROLE["controle_" + n.split("_")[1]]
            ow = {"ow1": OW1_360 if cod.startswith("AISC 360") else OW1_ASD, "xl": OW_XL_ASD, "e4": OW_E4,
                  "cap": OW_CAP_360 if cod.startswith("AISC 360") else OW_CAP_ASD}[n.split("_")[0]]
            out[n] = sap_oapi(cod, {"overwrite_aco": [[str(f), it, v] for f, it, v in ow], "props_secao": ["P", "V"]},
                              E=E_E4 if n.endswith("_e210") else None)
            saida.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
            continue
        cod = CONTROLE[n]
        f, campo, it = UMA_360 if cod.startswith("AISC 360") else UMA_ASD
        out[n] = sap_gravada(cod, cod, {f: {campo: 0.7}}, [(f, it)])
        saida.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
