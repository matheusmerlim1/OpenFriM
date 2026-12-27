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
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

NORMA, METODO = "AISC 360-16", "ASD"
# o programa divide as barras em trechos ≤ 500 mm; sem malha o SAP superestima λ (12/π² = +21,6 %)
MALHA_MM = float(os.environ.get("USIM_MALHA_MM", "500"))


def exportar(u, pasta) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    return escrever_s2k(u.j.proj.sap, pasta / f"{u.projeto}.$2k", limpo=True)


def resultados_of(s2k, pasta, motor: str = "interno", abr_rigidas: bool = False, so=None) -> dict:
    """abr_rigidas=True: abraçadeiras rígidas (o que o .$2k exportado representa); o padrão do programa é a abraçadeira
    que gira e escorrega (nucleo.abracadeira_giro), que o .$2k não leva — ver o relatório. so = só essas combinações
    (testes rápidos)."""
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(s2k), Path(pasta) / "of")
    pj.sap.abracadeiras_rigidas = abr_rigidas
    combos = [c for c in (list(pj.sap.combos) or list(pj.sap.padroes)) if so is None or c in so]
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


def tem_combos_projeto(s2k) -> bool:
    """O .$2k marca combinações de projeto de resistência próprias (SteelDesign=Strength em COMBINATION DEFINITIONS;
    só Deflection não conta)? Sem elas o SAP2000 26
    GERA as combinações padrão DSTL1… (ASCE 7) ao escolher a norma e as dimensiona junto (erros-32) — a razão do SAP
    sai de uma combinação que o programa não tem. Com elas o SAP2000 não gera nada e o comportamento fica o de antes."""
    txt = Path(s2k).read_text(encoding="utf-8", errors="replace")
    i = txt.find('TABLE:  "COMBINATION DEFINITIONS"')
    if i < 0:
        return False
    j = txt.find("TABLE:", i + 6)
    return re.search(r'SteelDesign="?Strength', txt[i:j if j > 0 else None]) is not None


def rodar_sap(s2k, saida) -> dict:
    """Roda no SAP2000 (instância própria e oculta) e grava o JSON no formato de resultados_of."""
    from nucleo.sap_api import SAP
    saida = Path(saida)
    antes = _pids_sap()
    with SAP(visivel=False) as s:
        meus = sorted(_pids_sap() - antes)
        saida.with_suffix(".pid.json").write_text(json.dumps({"pids": meus, "inicio": time.time()}))
        from testes.usuarios.temporarias import nova
        copia = nova("usim_sap_") / Path(s2k).name
        shutil.copy2(s2k, copia)                              # o SAP regrava o .$2k que abre: nunca o original
        s.abrir(copia)
        from System import Array, Double, String
        m = s.m
        m.SetModelIsLocked(False)
        for b in list(m.FrameObj.GetNameList(0, Array[String]([]))[2]) if MALHA_MM > 0 else []:
            m.FrameObj.SetAutoMesh(b, True, True, False, 0, MALHA_MM)    # a malha do programa: trechos ≤ 500 mm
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
        if not tem_combos_projeto(s2k):                      # erros-33: sem DSTL geradas pelo SAP2000 (ASCE 7)
            from testes.sap_rodar_norma import so_combos_do_arquivo
            so_combos_do_arquivo(s, T)
        m.DesignSteel.StartDesign()
        s._mapa = None
        T["STEEL"] = s.tabela("STEEL DESIGN 1 - SUMMARY DATA - AISC 360-16")
    vivos = _pids_sap() & set(meus)
    for p in vivos:                                           # só a instância aberta aqui, nunca a do usuário
        subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True)
    saida.with_suffix(".pid.json").unlink(missing_ok=True)   # fechada: o PID não serve mais
    shutil.rmtree(copia.parent, ignore_errors=True)           # a cópia que o SAP2000 regravou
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
        out["lambda_todos"] = [float(v) for v in lam]          # o SAP lista também os negativos (carga invertida)
        out["lambda"] = [v for v in out["lambda_todos"] if v > 0][:3]
    for x in T.get("STEEL", []):
        if x.get("Ratio") is not None:
            out["razoes"][_nome(x["Frame"])] = float(x["Ratio"])
    return out


def _tem_abracadeira(s2k) -> bool:
    return "ABRACADEIRA" in Path(s2k).read_text(encoding="utf-8", errors="replace").upper()


def comparar(of: dict, sap: dict) -> dict:
    from testes.bateria_sap_util import diferencas
    return {k: [round(v[0], 4), v[1]] for k, v in diferencas(of, sap).items()}


def _sap(s2k, ref: Path, malha_mm: float, pasta: Path) -> dict:
    """Roda o SAP2000 num processo à parte (pythonnet isolado; um por vez). O JSON completo fica em <pasta>; em
    testes/usuarios (ref) vai o resumo que os testes usam: reações, razões e λ (deslocamentos/esforços ficam fora,
    são megabytes)."""
    amb = dict(os.environ, USIM_MALHA_MM=str(malha_mm))
    completo = pasta / ref.name
    subprocess.run([sys.executable, "-P", "-m", "testes.usuarios.sap_comparar", "sap", str(s2k), str(completo)],
                   check=True, timeout=900, env=amb)
    time.sleep(5)                                            # a instância fechada some antes da próxima abrir
    d = json.loads(completo.read_text(encoding="utf-8"))
    resumo = {k: d[k] for k in ("combos", "reacoes", "razoes", "lambda", "lambda_todos") if k in d}
    resumo["reacoes"] = {k: [round(x, 6) for x in v] for k, v in resumo["reacoes"].items()}
    resumo["malha_mm"] = malha_mm
    ref.write_text(json.dumps(resumo, ensure_ascii=False, indent=0), encoding="utf-8")
    return d


def projeto(s2k, nome: str, pasta) -> dict:
    """OpenFriM × SAP2000 de um projeto. Duas rodadas do SAP: com a malha do programa (trechos ≤ 500 mm; vale para λ)
    → testes/usuarios/sap_<nome>.json; e o .$2k como o usuário o abriria no SAP (1 elemento por barra) →
    sap_<nome>_sem_malha.json. Comparação em <pasta>/sap_<nome>_comparacao.json."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    sap = _sap(s2k, Path(__file__).with_name(f"sap_{nome}.json"), MALHA_MM, pasta)
    sap0 = _sap(s2k, Path(__file__).with_name(f"sap_{nome}_sem_malha.json"), 0, pasta)
    of = resultados_of(s2k, pasta / f"of_{nome}")
    d = {"diferencas": comparar(of, sap), "sem_malha": comparar(of, sap0),
         "n": {k: [len(of.get(k, {})), len(sap.get(k, {}))] for k in ("reacoes", "desloc", "pontas", "razoes")},
         "lambda": [of.get("lambda"), sap.get("lambda"), sap0.get("lambda")], "lambda_erro": of.get("lambda_erro")}
    if _tem_abracadeira(s2k):    # o mesmo modelo com a abraçadeira rígida do .$2k
        ofr = resultados_of(s2k, pasta / f"of_{nome}_rig", abr_rigidas=True)
        d["abracadeiras_rigidas"] = {"diferencas": comparar(ofr, sap), "sem_malha": comparar(ofr, sap0),
                                     "lambda": ofr.get("lambda")}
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
