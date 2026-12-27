"""Bateria OpenFriM × SAP2000 (erros-30), valores em erros30_sap.json:

- nu20|<caso>|<código>: modelo da bateria erros-11 com ν = 0,2 nos materiais (E igual) — se a razão do SAP2000 não
  muda com o ν, ele usa o G fixo da AISC (11 200 ksi) na torção daquela forma/norma; se muda, o G do material;
- cap2|<código>: capacidades sobrescritas pela OAPI (erros-29 cap_*) nos casos que faltavam: Mn3 numa viga
  tracionada (H1.2) e Ft (ASD 89/API) nas vigas tracionadas do pórtico r24;
- capv|<código>: Mn3 sobrescrito nas vigas biapoiadas do erros-28 (H1.3: força nula, sem M22);
- esb|<modelo|modelo_2l>|<ν>: balanços curtos de L e 2L de abas esbeltas (test_erro_cantoneira_esbelta_sap) com
  outro ν — o Pc da E4 muda com o ν no SAP2000?

    python -P -m testes.bateria_sap_erros30 <saida.json> [nome,…]    (roda no SAP2000, uma instância por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

# itens da SetOverwrite sondados no erros-29: 360-16/22 37–40 = Pnc/Pnt/Mn3/Mn2; ASD 89/API 25–28 = Fa/Ft/Fb3/Fb2
CAP2_360 = [(7, 39, 40e6), (5, 39, 45e6)]
CAP2_ASD = [(7, 26, 100.0), (5, 26, 120.0)]
CAPV_360 = [(1, 39, 30e6), (2, 39, 20e6)]


def _tabelas(m, codigo: str, ops: dict | None = None) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(m, t / "s.$2k", limpo=True)
        oapi = ""
        if ops:
            (t / "o.json").write_text(json.dumps(ops))
            oapi = str(t / "o.json")
        return rodar(s2k, t / "out.json", codigo, "ASD", "C1", "", "", oapi)


def resumo(T: dict) -> dict:
    """{"razoes": {barra: razão}, "pmm": {barra: linha da PMM DETAILS (números e equação)}}."""
    out: dict = {"razoes": {}, "pmm": {}, "log": T.get("LOG", [])}
    for k, regs in T.items():
        if not k.startswith("STEEL DESIGN"):
            continue
        for x in regs:
            if "SUMMARY" in k and x.get("Ratio") is not None:
                out["razoes"][str(x["Frame"])] = float(x["Ratio"])
            elif "PMM DETAILS" in k:
                out["pmm"][str(x["Frame"])] = {c: v for c, v in x.items() if isinstance(v, (int, float))
                                               or c in ("Equation", "Status")}
    return out


def caso_nu(caso: str, codigo: str, nu: float = 0.2) -> dict:
    from testes.bateria_sap_erros11 import CASOS
    m = CASOS[caso]()
    for mat in m.materiais.values():
        mat["nu"] = nu
    return resumo(_tabelas(m, codigo))


def caso_cap(nome: str, codigo: str) -> dict:
    from testes.bateria_sap_erros28 import modelo
    m = modelo("vigas" if nome == "capv" else "portico")
    ow = CAPV_360 if nome == "capv" else (CAP2_360 if codigo.startswith("AISC 360") else CAP2_ASD)
    r = resumo(_tabelas(m, codigo, {"overwrite_aco": [[m.nome_barra(f), it, v] for f, it, v in ow]}))
    r["ow"] = [[f, it, v] for f, it, v in ow]
    return r


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    out = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in sys.argv[2].split(","):
        if n in out:
            continue
        partes = n.split("|")
        if partes[0] == "esb":
            from testes import test_erro_cantoneira_esbelta_sap as TE
            m = getattr(TE, partes[1])()
            for mat in m.materiais.values():
                mat["nu"] = float(partes[2])
            out[n] = resumo(_tabelas(m, "AISC 360-16"))
        else:
            out[n] = caso_nu(partes[1], partes[2]) if partes[0] == "nu20" else caso_cap(partes[0], partes[1])
        saida.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
