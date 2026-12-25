"""Usuários simulados — resultados do projeto que o usuário simulado fez × SAP2000 (o SAP é a referência).

1. exportar(u, pasta)  → o modelo do projeto pelo exportador do próprio programa (.$2k, "limpo" para o SAP2000);
2. resultados_of(s2k)  → reações, deslocamentos, forças nas pontas das barras (todas as combinações), λ da flambagem
   da 1ª combinação e razões AISC 360-16 ASD, no formato de testes/bateria_sap_util.py;
3. rodar_sap(s2k)      → o mesmo no SAP2000 26: instância PRÓPRIA e OCULTA (nucleo.sap_api.SAP), PID gravado em
   <saida>.pid.json, análise, caso de flambagem com as cargas da 1ª combinação, dimensionamento AISC 360-16 ASD
   (SetPreference(3, 2.0)), leitura das tabelas e fechamento SÓ da instância aberta aqui;
4. comparar(of, sap)   → maior diferença relativa por grandeza (bateria_sap_util.diferencas).

    python -P -m testes.usuarios.sap_comparar sap <modelo.$2k> <saida.json>     (um SAP por vez)
Os valores do SAP ficam em testes/usuarios/sap_<projeto>.json para os testes compararem sem o SAP."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

NORMA, METODO = "AISC 360-16", "ASD"


def exportar(u, pasta) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    return escrever_s2k(u.j.proj.sap, pasta / f"{u.projeto}.$2k", limpo=True)


def resultados_of(s2k, pasta, motor: str = "interno") -> dict:
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(s2k), Path(pasta) / "of")
    combos = list(pj.sap.combos) or list(pj.sap.padroes)
    nj, nb = pj.sap.nome_junta, pj.sap.nome_barra
    out = {"combos": combos, "reacoes": {}, "desloc": {}, "pontas": {}}
    for c in combos:
        r = pj.rodar(c, "1a", motor)
        mp, res = pj.mapa(c), r.final
        for x in tabela_reacoes(pj.sap, mp, res, c):
            out["reacoes"][f"{c}|{nj(x['Joint'])}"] = [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
        for x in tabela_deslocamentos(pj.sap, mp, res, c):
            out["desloc"][f"{c}|{nj(x['Joint'])}"] = [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
        for x in tabela_esforcos(pj.sap, mp, res, c):
            v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
            e = out["pontas"].setdefault(f"{c}|{nb(x['Frame'])}", [v, v])
            e[1] = v
    try:
        out["lambda"] = [float(x) for x, _ in pj.rodar(combos[0], "flamb", motor).modos][:3]
    except Exception as e:                                  # registra e segue: a comparação mostra a falta
        out["lambda_erro"] = f"{type(e).__name__}: {e}"
    res = pj.verificar_aisc("1a", motor=motor, norma=NORMA, metodo=METODO, combos=combos)
    out["razoes"] = {nb(f): float(r["razao"]) for f, r in res.items() if r.get("razao") is not None}
    return out


def _pids_sap() -> set:
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq SAP2000.exe", "/FO", "CSV", "/NH"], capture_output=True,
                       text=True)
    return {int(x.split('","')[1]) for x in r.stdout.splitlines() if x.startswith('"SAP2000')}


def rodar_sap(s2k, saida) -> dict:
    """Roda no SAP2000 (instância própria e oculta) e grava o JSON no formato de resultados_of."""
    from nucleo.sap_api import SAP
    saida = Path(saida)
    antes = _pids_sap()
    with SAP(visivel=False) as s:
        meus = sorted(_pids_sap() - antes)
        saida.with_suffix(".pid.json").write_text(json.dumps({"pids": meus, "inicio": time.time()}))
        s.abrir(s2k)
        m = s.m
        from System import Array, Double, String
        g = m.RespCombo.GetNameList(0, Array[String]([]))
        combos = list(g[2]) if g[1] else []
        if combos:                                          # flambagem com as cargas da 1ª combinação
            r = m.RespCombo.GetCaseList(combos[0], 0, Array[s.S.eCNameType]([]), Array[String]([]),
                                        Array[Double]([]))
            nomes, fat = list(r[3]), list(r[4])
            m.LoadCases.Buckling.SetCase("USIM_FLAMB")
            m.LoadCases.Buckling.SetLoads("USIM_FLAMB", len(nomes), Array[String](["Load"] * len(nomes)),
                                          Array[String](nomes), Array[Double](fat))
        m.Analyze.RunAnalysis()
        s._mapa = None
        T = {k: s.tabela(k) for k in ("JOINT REACTIONS", "JOINT DISPLACEMENTS", "ELEMENT FORCES - FRAMES",
                                      "BUCKLING FACTORS")}
        m.DesignSteel.SetCode("AISC 360-16")
        m.DesignSteel.AISC360_16.SetPreference(3, 2.0)        # ASD
        for c in combos:
            m.DesignSteel.SetComboStrength(c, True)
        m.DesignSteel.StartDesign()
        s._mapa = None
        T["STEEL"] = s.tabela("STEEL DESIGN 1 - SUMMARY DATA - AISC 360-16")
    vivos = _pids_sap() & set(meus)
    for p in vivos:                                           # só a instância aberta aqui, nunca a do usuário
        subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True)
    out = converter(T, combos)
    saida.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def _nome(v) -> str:
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def converter(T: dict, combos: list) -> dict:
    out = {"combos": combos, "reacoes": {}, "desloc": {}, "pontas": {}, "razoes": {}}
    for x in T.get("JOINT REACTIONS", []):
        if x.get("OutputCase") in combos:                    # kN, kN·m como o OpenFriM (sap_api lê em N, mm)
            out["reacoes"][f"{x['OutputCase']}|{_nome(x['Joint'])}"] = [
                x.get(k, 0.0) / 1000 for k in ("F1", "F2", "F3")] + [x.get(k, 0.0) / 1e6 for k in ("M1", "M2", "M3")]
    for x in T.get("JOINT DISPLACEMENTS", []):
        if x.get("OutputCase") in combos:
            out["desloc"][f"{x['OutputCase']}|{_nome(x['Joint'])}"] = [x.get(k, 0.0) for k in
                                                                 ("U1", "U2", "U3", "R1", "R2", "R3")]
    for x in T.get("ELEMENT FORCES - FRAMES", []):
        if x.get("OutputCase") not in combos:
            continue
        v = [x.get(k, 0.0) / 1000 for k in ("P", "V2", "V3")] + [x.get(k, 0.0) / 1e6 for k in ("T", "M2", "M3")]
        e = out["pontas"].setdefault(f"{x['OutputCase']}|{_nome(x['Frame'])}", [v, v])
        e[1] = v
    lam = [x.get("ScaleFactor") for x in T.get("BUCKLING FACTORS", []) if x.get("OutputCase") == "USIM_FLAMB"]
    if lam:
        out["lambda"] = [float(v) for v in lam[:3]]
    for x in T.get("STEEL", []):
        if x.get("Ratio") is not None:
            out["razoes"][_nome(x["Frame"])] = float(x["Ratio"])
    return out


def comparar(of: dict, sap: dict) -> dict:
    from testes.bateria_sap_util import diferencas
    return {k: [round(v[0], 4), v[1]] for k, v in diferencas(of, sap).items()}


def projeto(s2k, nome: str, pasta) -> dict:
    """OpenFriM × SAP2000 de um projeto: SAP num processo à parte (pythonnet isolado), valores do SAP gravados em
    testes/usuarios/sap_<nome>.json, comparação em <pasta>/sap_<nome>_comparacao.json."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    ref = Path(__file__).with_name(f"sap_{nome}.json")
    subprocess.run([sys.executable, "-P", "-m", "testes.usuarios.sap_comparar", "sap", str(s2k), str(ref)],
                   check=True, timeout=900)
    sap = json.loads(ref.read_text(encoding="utf-8"))
    of = resultados_of(s2k, pasta / f"of_{nome}")
    d = {"diferencas": comparar(of, sap), "n": {k: [len(of.get(k, {})), len(sap.get(k, {}))]
                                                for k in ("reacoes", "desloc", "pontas", "razoes")},
         "lambda": [of.get("lambda"), sap.get("lambda")], "lambda_erro": of.get("lambda_erro")}
    (pasta / f"sap_{nome}_comparacao.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    (pasta / f"of_{nome}.json").write_text(json.dumps(of, ensure_ascii=False), encoding="utf-8")
    return d


def main(argv):
    if argv[0] == "sap":
        rodar_sap(argv[1], argv[2])
    elif argv[0] == "projeto":                                 # projeto <modelo.$2k> <nome> <pasta>
        print(json.dumps(projeto(argv[1], argv[2], argv[3]), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    main(sys.argv[1:])
