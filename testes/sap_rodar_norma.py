"""Roda um .$2k no SAP2000 26 para as comparações OpenFriM × SAP (genérico, sem dados de projeto).

Regras (o SAP2000 é a referência; ele não pode aparecer na tela do usuário):
- o .$2k é VALIDADO antes (validar): leitura sem avisos, modelo sem erros, tabelas só das conhecidas e releitura
  com as mesmas contagens — um log de importação com erro é uma janela modal do SAP2000;
- instância PRÓPRIA e OCULTA (nucleo.sap_api.SAP), UMA norma por instância, um arquivo por vez; o PID vai para
  <saida>.pid.json e só ela é fechada; o processo filho tem 300 s (estourou: mata só os PIDs dele);
- malha automática de 500 mm, o .sdb numa subpasta da cópia temporária (o original não é tocado);
- AISC 360-16/22: SetPreference(3, 2.0) = ASD ou (3, 1.0) = LRFD.

    python -P -m testes.sap_rodar_norma <modelo.$2k> <saida.json> "AISC 360-16" [ASD|LRFD] [C1] [flamb] [pdelta]
    [flamb] (código "nenhum" = só a análise; 6º argumento não vazio = também a flambagem). [pdelta] não vazio
    (erros-23): caso estático NÃO LINEAR P-Delta com as cargas da combinação, criado pela OAPI no modelo aberto
    (nada no .$2k: sem log de importação) e a combinação OF_PD_C = 1 × esse caso, que vira a combinação das
    tabelas e do dimensionamento (T["COMBO"]). A abertura tem ABERTURA_S: passou, a instância é morta na hora.
    [C1] pode ser "ENV+C1+C2" (erros-23): a 1ª é marcada para o aço (as outras ficam como no .$2k) e as tabelas
    trazem todas (com StepType Max/Min nas envoltórias).
    Saída: {tabela:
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
ABERTURA_S = 40                                             # abrir um modelo pequeno leva poucos segundos
TOL_PD = 1e-8                                               # convergência do caso P-Delta (deslocamento relativo)
MALHA_MM = 500.0
# tabelas conhecidas que o SAP2000 ainda NÃO abriu gravadas pelo programa: recusadas pelo validar() até um teste
# controlado (abertura vigiada, valores relidos pela OAPI); liberar=(prefixo,) só nesse teste. Erros-29: as OVERWRITES -
# STEEL DESIGN (360-16/22, ASD 89, API) passaram no teste (bateria_sap_erros29, abertura limpa) e saíram da lista
NAO_TESTADAS: tuple = ()


def _pids() -> set:
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq SAP2000.exe", "/FO", "CSV", "/NH"], capture_output=True,
                       text=True)
    return {int(x.split('","')[1]) for x in r.stdout.splitlines() if x.startswith('"SAP2000')}


def validar(s2k, liberar: tuple = ()) -> dict:
    """Erros que impedem mandar o .$2k ao SAP2000 (lista vazia em "erros" = pode). Lê, valida o modelo, confere as
    tabelas contra as que o exportador do programa grava (as que o SAP2000 conhece) e relê. Tabela de NAO_TESTADAS é
    recusada, salvo se o prefixo dela vier em liberar (teste controlado)."""
    from nucleo.edicao.validacao import validar as validar_modelo
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.sap.leitura import ler_sap
    erros = []
    T = ler_tabelas(s2k)
    m = ler_sap(s2k)
    erros += [f"aviso de leitura: {a}" for a in getattr(m, "avisos", [])
              if "ficam só para gravar" not in a            # envoltória: limite do programa, o SAP2000 a lê
              and not a.startswith("sobrescritas do dimensionamento")    # erros-29: o SAP2000 as lê (NAO_TESTADAS)
              and not a.startswith("carga de área")       # erros-32: aproximação do programa, não do arquivo
              and "SEM verificação de norma" not in a    # erros-33: limite do programa (o SAP2000 verifica)
              and "entram como soma dos padrões" not in a    # erros-39: o SAP2000 lê o NonStatic (InitialCond)
              and "cargas de aceleração" not in a]           # erros-41: limite do programa (o SAP2000 lê as massas)
    erros += [f"modelo: {e}" for e in validar_modelo(m)]
    from nucleo.liberacoes_instaveis import barras as instaveis      # o SAP2000 recusa ao ler (janela modal)
    erros += [f"liberação instável na barra {f}: {', '.join(c)}" for f, c in instaveis(m).items()]
    conhecidas = _tabelas_conhecidas()
    erros += [f"tabela desconhecida: {k}" for k in T if k not in conhecidas]
    erros += [f"tabela ainda não testada no SAP2000: {k}" for k in T
              if k.startswith(NAO_TESTADAS) and not k.startswith(tuple(liberar) or ("\0",))]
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


def so_combos_do_arquivo(s, T: dict) -> None:
    """erros-32: o SAP2000 26 GERA combinações de projeto padrão (DSTL1…, ASCE 7) ao escolher a norma num modelo sem
    elas — o "1,07 do Reduce Live" do erros-31 era a DSTL5 = (1 + 0,14·SDS)·D + 0,7·E (SDS 0,5 padrão) governando a
    barra; no LRFD a DSTL1 = 1,4·D. Desliga a geração (SetComboAutoGenerate(False) já as apaga) e desmarca alguma
    DSTL que sobre: só as combinações do .$2k (as marcadas pelo runner) entram no dimensionamento."""
    from System import Array, String
    ds = s.m.DesignSteel
    ds.SetComboAutoGenerate(False)
    nomes = list(ds.GetComboStrength(0, Array[String]([]))[2])
    T["DSTL"] = [n for n in nomes if n.upper().startswith("DSTL")]      # [] no SAP2000 26
    for n in T["DSTL"]:
        ds.SetComboStrength(n, False)


def _caso_pdelta(s, combo: str) -> str:
    """Caso estático não linear P-Delta "OF_PD" com as cargas da combinação; combinação "OF_PD_C" = 1 × ele."""
    from System import Array, Double, String
    m = s.m
    r = m.RespCombo.GetCaseList(combo, 0, Array[s.S.eCNameType]([]), Array[String]([]), Array[Double]([]))
    nomes, fat = list(r[3]), list(r[4])
    nl = m.LoadCases.StaticNonlinear
    nl.SetCase("OF_PD")
    nl.SetLoads("OF_PD", len(nomes), Array[String](["Load"] * len(nomes)), Array[String](nomes), Array[Double](fat))
    nl.SetGeometricNonlinearity("OF_PD", 1)                 # 1 = P-Delta
    nl.SetSolControlParameters("OF_PD", 200, 50, 10, 100, TOL_PD, False, 0.01, 20, 0.1, 1.618)
    m.RespCombo.Add("OF_PD_C", 0)
    m.RespCombo.SetCaseList("OF_PD_C", s.S.eCNameType.LoadCase, "OF_PD", 1.0)
    return "OF_PD_C"


def _filho(s2k, saida, codigo, metodo, combo, flamb="", pdelta="", oapi=""):
    from nucleo.sap_api import SAP
    combo, *outras = combo.split("+")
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
            saida.with_suffix(".aberto").write_text("1")
            from System import Array, String
            m = s.m
            m.SetModelIsLocked(False)
            from nucleo.leitor_s2k import ler_tabelas            # erros-42: AtFrames do arquivo (cruzamentos)
            from nucleo.sap.modelo_sap import _sim
            cruz = {str(r.get("Frame")).removesuffix(".0") for r in ler_tabelas(copia).get(
                "FRAME AUTO MESH ASSIGNMENTS", []) if _sim(r.get("AtFrames", "No"))}
            for b in list(m.FrameObj.GetNameList(0, Array[String]([]))[2]):
                m.FrameObj.SetAutoMesh(b, True, True, str(b) in cruz, 0, MALHA_MM)
            if oapi:                                        # erros-25: eixos de nó, cargas locais, links (OAPI)
                from testes.sap_oapi_extra import aplicar
                aplicar(s, oapi, T)
            if flamb:                                       # flambagem com as cargas da combinação
                from System import Double
                r = m.RespCombo.GetCaseList(combo, 0, Array[s.S.eCNameType]([]), Array[String]([]),
                                            Array[Double]([]))
                nomes, fat = list(r[3]), list(r[4])
                m.LoadCases.Buckling.SetCase("OF_FLAMB")
                m.LoadCases.Buckling.SetLoads("OF_FLAMB", len(nomes), Array[String](["Load"] * len(nomes)),
                                              Array[String](nomes), Array[Double](fat))
            if pdelta:
                T["ORIGEM"], combo = combo, _caso_pdelta(s, combo)
            T["COMBO"], casos = combo, {combo, *outras}
            (pasta / "sdb").mkdir()
            s.salvar(pasta / "sdb" / "m.sdb")
            m.Analyze.RunAnalysis()
            T["LOG"] = _avisos_log(pasta / "sdb")
            s._mapa = None
            for k, nome in (("FORCAS", "ELEMENT FORCES - FRAMES"), ("DESLOC", "JOINT DISPLACEMENTS"),
                            ("REACOES", "JOINT REACTIONS")):
                T[k] = [x for x in s.tabela(nome) if x.get("OutputCase") in casos]
            if oapi:                                        # casca-2: tabelas de resultado pedidas (tensões de área)
                from testes.sap_oapi_extra import tabelas_resultado
                tabelas_resultado(s, oapi, T, casos)
            if flamb:
                T["FLAMB"] = [x for x in s.tabela("BUCKLING FACTORS") if x.get("OutputCase") == "OF_FLAMB"]
                if flamb == "modos":                        # erros-26: deslocamentos dos modos (nós do .$2k)
                    T["FLAMB_MODOS"] = [x for x in s.tabela("JOINT DISPLACEMENTS") if x.get("OutputCase") == "OF_FLAMB"
                                        and not str(x.get("Joint", "")).startswith("~")]
            for nome in ("FRAME LOADS - DISTRIBUTED", "FRAME LOADS - POINT"):   # como o SAP2000 leu as cargas
                T[nome] = s.tabela(nome)
            if codigo != "nenhum":
                m.DesignSteel.SetCode(codigo)
                if codigo.startswith("AISC 360"):
                    getattr(m.DesignSteel, "AISC360_" + codigo[-2:]).SetPreference(3, 1.0 if metodo == "LRFD"
                                                                                   else 2.0)
                if oapi:                                    # erros-28: sobrescritas do aço (depois do código)
                    from testes.sap_oapi_extra import overwrites
                    overwrites(s, oapi, codigo, T)
                if pdelta:                                  # só a 2ª ordem (a C1 sai marcada no .$2k)
                    m.DesignSteel.SetComboStrength(T["ORIGEM"], False)
                m.DesignSteel.SetComboStrength(combo, True)
                so_combos_do_arquivo(s, T)
                m.DesignSteel.StartDesign()
                s._mapa = None
                for k in s._chaves():
                    if k.startswith("STEEL DESIGN"):
                        T[k] = s.tabela(k)
    finally:
        for p in _pids() & set(meus):                       # só a instância aberta aqui
            subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True)
        saida.with_suffix(".pid.json").unlink(missing_ok=True)
        saida.with_suffix(".aberto").unlink(missing_ok=True)
        shutil.rmtree(pasta, ignore_errors=True)
    saida.write_text(json.dumps(T, ensure_ascii=False, indent=0), encoding="utf-8")


def _inicio(saida: Path) -> float:
    """Hora em que a instância própria subiu (do .pid.json); sem ele ainda (ou no meio da gravação), agora."""
    try:
        return float(json.loads(saida.with_suffix(".pid.json").read_text())["inicio"])
    except (OSError, ValueError, KeyError):
        return time.time()


def _matar(saida: Path):
    pj = saida.with_suffix(".pid.json")
    if pj.exists():
        for p in json.loads(pj.read_text())["pids"]:
            subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True)
        pj.unlink(missing_ok=True)


def rodar(s2k, saida, codigo="AISC 360-16", metodo="ASD", combo="C1", flamb: str = "", pdelta: str = "",
          oapi: str = "", liberar: tuple = (), abertura_s: float = ABERTURA_S) -> dict:
    """Valida e roda num processo filho com limite de 300 s; devolve as tabelas gravadas em `saida`. flamb não vazio:
    também o caso de flambagem com as cargas da combinação (FLAMB = fatores); pdelta não vazio: caso P-Delta;
    oapi = caminho de um json de operações feitas pela OAPI no modelo aberto (testes/sap_oapi_extra, erros-25);
    liberar = prefixos de NAO_TESTADAS aceitos (teste controlado, erros-29) e abertura_s = vigia da abertura."""
    v = validar(s2k, liberar)
    if oapi:                       # nós coincidentes que a OAPI liga por link (erros-25): o SAP2000 os aceita
        from testes.sap_oapi_extra import apoio_pela_oapi, coincidentes_ligados
        v["erros"] = [e for e in v["erros"] if not coincidentes_ligados(e, oapi) and not apoio_pela_oapi(e, oapi)]
    if v["erros"]:
        raise ValueError("o .$2k não pode ir ao SAP2000: " + "; ".join(v["erros"][:8]))
    saida = Path(saida)
    cmd = [sys.executable, "-P", "-m", "testes.sap_rodar_norma", "--filho", str(s2k), str(saida), codigo, metodo,
           combo, flamb, pdelta, str(oapi)]
    raiz = str(Path(__file__).resolve().parents[1])
    from testes.sap_janela import vigiar                  # erros-41: janelas do SAP2000 → área de trabalho 3 (aqui,
    vigia = vigiar(_pids())                               # não no filho: a OAPI prende o GIL na abertura)
    proc = subprocess.Popen(cmd, cwd=raiz, env=dict(os.environ, PYTHONPATH=raiz))
    t0 = time.time()
    try:
        _esperar(proc, saida, t0, abertura_s, cmd)
    finally:
        vigia.set()
    return json.loads(saida.read_text(encoding="utf-8"))


def _esperar(proc, saida: Path, t0: float, abertura_s: float, cmd) -> None:
    while proc.poll() is None:                              # vigia: abertura (janela modal?) e limite total
        time.sleep(0.5)
        travou = not saida.with_suffix(".aberto").exists() and time.time() - _inicio(saida) > abertura_s
        if travou or time.time() - t0 > LIMITE_S:
            _matar(saida)
            proc.kill()
            proc.wait()
            raise TimeoutError("SAP2000: " + ("a abertura não terminou em %d s" % abertura_s if travou else
                                              "limite de %d s" % LIMITE_S) + " — a instância própria foi fechada")
    if proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, cmd)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--filho":
        _filho(*a[1:])
    else:
        print(json.dumps({k: len(v) for k, v in rodar(*a).items()}))
