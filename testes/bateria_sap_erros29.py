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


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else ["controle_360"]
    out = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        cod = CONTROLE[n]
        f, campo, it = UMA_360 if cod.startswith("AISC 360") else UMA_ASD
        out[n] = sap_gravada(cod, cod, {f: {campo: 0.7}}, [(f, it)])
        saida.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
