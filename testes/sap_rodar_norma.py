"""Roda um .$2k no SAP2000 26 para as comparações OpenFriM × SAP (genérico, sem dados de projeto).

Regras (o SAP2000 é a referência; ele não pode aparecer na tela do usuário):
- o .$2k é VALIDADO antes (validar): leitura sem avisos, modelo sem erros, tabelas só das conhecidas e releitura
  com as mesmas contagens — um log de importação com erro é uma janela modal do SAP2000;
- instância PRÓPRIA e OCULTA (nucleo.sap_api.SAP), UMA norma por instância, um arquivo por vez; o PID vai para
  <saida>.pid.json e só ela é fechada; o processo filho tem 300 s (estourou: mata só os PIDs dele);
- malha automática de 500 mm, o .sdb numa subpasta da cópia temporária (o original não é tocado);
- AISC 360-16/22: SetPreference(3, 2.0) = ASD ou (3, 1.0) = LRFD.

    python -P -m testes.sap_rodar_norma <modelo.$2k> <saida.json> "AISC 360-16" [ASD|LRFD] [C1] [flamb]
    [flamb] (código "nenhum" = só a análise; 6º argumento não vazio = também a flambagem). Saída: {tabela:
    [registros]} (N, mm) com forças, deslocamentos, reações, LOG (avisos do log da análise),
    e todas as tabelas STEEL DESIGN da norma."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LIMITE_S = 300
MALHA_MM = 500.0


def _pids() -> set:
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq SAP2000.exe", "/FO", "CSV", "/NH"], capture_output=True,
                       text=True)
    return {int(x.split('","')[1]) for x in r.stdout.splitlines() if x.startswith('"SAP2000')}


def validar(s2k) -> dict:
    """Erros que impedem mandar o .$2k ao SAP2000 (lista vazia em "erros" = pode). Lê, valida o modelo, confere as
    tabelas contra as que o exportador do programa grava (as que o SAP2000 conhece) e relê."""
    from nucleo.edicao.validacao import validar as validar_modelo
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.sap.leitura import ler_sap
    erros = []
    T = ler_tabelas(s2k)
    m = ler_sap(s2k)
    erros += [f"aviso de leitura: {a}" for a in getattr(m, "avisos", [])]
    erros += [f"modelo: {e}" for e in validar_modelo(m)]
    from nucleo.liberacoes_instaveis import barras as instaveis      # o SAP2000 recusa ao ler (janela modal)
    erros += [f"liberação instável na barra {f}: {', '.join(c)}" for f, c in instaveis(m).items()]
    conhecidas = _tabelas_conhecidas()
    erros += [f"tabela desconhecida: {k}" for k in T if k not in conhecidas]
    erros += [f"linha com texto fora de Campo=valor: {ln.strip()[:80]}" for ln in _linhas_tortas(s2k)]
    T2 = ler_tabelas(s2k)
    if {k: len(v) for k, v in T.items()} != {k: len(v) for k, v in T2.items()}:
        erros.append("releitura com contagens diferentes")
    return {"erros": erros, "nos": len(m.juntas), "barras": len(m.barras)}


def _linhas_tortas(s2k) -> list[str]:
    """Registros com pedaço que não é Campo=valor (ex.: Dir=Gravity Projected sem aspas — o leitor do programa
    descarta o pedaço calado e o SAP2000 lê outra coisa)."""
    import re
    par = re.compile(r'(\w+)=("([^"]*)"|\S+)')
    out = []
    for ln in Path(s2k).read_text(encoding="utf-8", errors="replace").splitlines():
        t = ln.strip()
        if not t or t.startswith(("TABLE:", "File ", "END TABLE DATA")):
            continue
        if par.sub("", t).strip() not in ("", "_"):
            out.append(ln)
    return out


def _tabelas_conhecidas() -> set:
    """As tabelas que o leitor do SAP2000 (nucleo.sap_api) usa e as de cabeçalho do exportador do programa."""
    from nucleo import sap_api
    return set(sap_api.TABELAS) | {"PROGRAM CONTROL", "COORDINATE SYSTEMS", "GRID LINES", "END TABLE DATA",
                                   "MATERIAL PROPERTIES 04 - DESIGN PROPERTIES", "LOAD PATTERN DEFINITIONS"}


def _avisos_log(pasta) -> list[str]:
    """Linhas de aviso do log da análise (.LOG ao lado do .sdb): instabilidade, mal condicionamento, perda de
    dígitos (erros-22)."""
    out = []
    for arq in Path(pasta).glob("*.LOG"):
        for ln in arq.read_text(encoding="latin-1", errors="replace").splitlines():
            if any(p in ln.upper() for p in ("WARNING", "INSTAB", "UNSTABLE", "ILL-COND", "DIGITS", "ERROR")):
                out.append(ln.strip())
    return out


def _filho(s2k, saida, codigo, metodo, combo, flamb=""):
    from nucleo.sap_api import SAP
    saida = Path(saida)
    pasta = Path(tempfile.mkdtemp(prefix="of_sap_"))
    copia = pasta / Path(s2k).name
    shutil.copy2(s2k, copia)                                # o SAP2000 regrava o que abre: nunca o original
    antes, meus, T = _pids(), [], {}
    try:
        with SAP(visivel=False) as s:
            meus = sorted(_pids() - antes)
            saida.with_suffix(".pid.json").write_text(json.dumps({"pids": meus, "inicio": time.time()}))
            s.abrir(copia)
            from System import Array, String
            m = s.m
            m.SetModelIsLocked(False)
            for b in list(m.FrameObj.GetNameList(0, Array[String]([]))[2]):
                m.FrameObj.SetAutoMesh(b, True, True, False, 0, MALHA_MM)
            if flamb:                                       # flambagem com as cargas da combinação
                from System import Double
                r = m.RespCombo.GetCaseList(combo, 0, Array[s.S.eCNameType]([]), Array[String]([]),
                                            Array[Double]([]))
                nomes, fat = list(r[3]), list(r[4])
                m.LoadCases.Buckling.SetCase("OF_FLAMB")
                m.LoadCases.Buckling.SetLoads("OF_FLAMB", len(nomes), Array[String](["Load"] * len(nomes)),
                                              Array[String](nomes), Array[Double](fat))
            (pasta / "sdb").mkdir()
            s.salvar(pasta / "sdb" / "m.sdb")
            m.Analyze.RunAnalysis()
            T["LOG"] = _avisos_log(pasta / "sdb")
            s._mapa = None
            for k, nome in (("FORCAS", "ELEMENT FORCES - FRAMES"), ("DESLOC", "JOINT DISPLACEMENTS"),
                            ("REACOES", "JOINT REACTIONS")):
                T[k] = [x for x in s.tabela(nome) if x.get("OutputCase") == combo]
            if flamb:
                T["FLAMB"] = [x for x in s.tabela("BUCKLING FACTORS") if x.get("OutputCase") == "OF_FLAMB"]
            for nome in ("FRAME LOADS - DISTRIBUTED", "FRAME LOADS - POINT"):   # como o SAP2000 leu as cargas
                T[nome] = s.tabela(nome)
            if codigo != "nenhum":
                m.DesignSteel.SetCode(codigo)
                if codigo.startswith("AISC 360"):
                    getattr(m.DesignSteel, "AISC360_" + codigo[-2:]).SetPreference(3, 1.0 if metodo == "LRFD"
                                                                                   else 2.0)
                m.DesignSteel.SetComboStrength(combo, True)
                m.DesignSteel.StartDesign()
                s._mapa = None
                for k in s._chaves():
                    if k.startswith("STEEL DESIGN"):
                        T[k] = s.tabela(k)
    finally:
        for p in _pids() & set(meus):                       # só a instância aberta aqui
            subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True)
        saida.with_suffix(".pid.json").unlink(missing_ok=True)
        shutil.rmtree(pasta, ignore_errors=True)
    saida.write_text(json.dumps(T, ensure_ascii=False, indent=0), encoding="utf-8")


def rodar(s2k, saida, codigo="AISC 360-16", metodo="ASD", combo="C1", flamb: str = "") -> dict:
    """Valida e roda num processo filho com limite de 300 s; devolve as tabelas gravadas em `saida`. flamb não vazio:
    também o caso de flambagem com as cargas da combinação (FLAMB = fatores)."""
    v = validar(s2k)
    if v["erros"]:
        raise ValueError("o .$2k não pode ir ao SAP2000: " + "; ".join(v["erros"][:8]))
    saida = Path(saida)
    cmd = [sys.executable, "-P", "-m", "testes.sap_rodar_norma", "--filho", str(s2k), str(saida), codigo, metodo,
           combo, flamb]
    try:
        raiz = str(Path(__file__).resolve().parents[1])
        subprocess.run(cmd, timeout=LIMITE_S, check=True, cwd=raiz, env=dict(os.environ, PYTHONPATH=raiz))
    except subprocess.TimeoutExpired:
        pj = saida.with_suffix(".pid.json")
        if pj.exists():
            for p in json.loads(pj.read_text())["pids"]:
                subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True)
            pj.unlink(missing_ok=True)
        raise
    return json.loads(saida.read_text(encoding="utf-8"))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--filho":
        _filho(*a[1:])
    else:
        print(json.dumps({k: len(v) for k, v in rodar(*a).items()}))
