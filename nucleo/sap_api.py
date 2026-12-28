"""Ponte com o SAP2000 instalado (OAPI, pythonnet): abre .sdb/.$2k numa instância PRÓPRIA e oculta do SAP2000 —
nunca conecta na instância do usuário nem a fecha.

- ler_sdb(arquivo)            → tabelas {nome: [registros]} no mesmo formato do leitor de .$2k (unidades N, mm, C)
- gravar_sdb(s2k, sdb)        → abre o .$2k gravado pelo programa no SAP2000 e salva como .sdb
- conferir(arquivo)           → contagens que o SAP2000 enxerga (nós, barras, seções, padrões, cargas, combinações)
"""
from __future__ import annotations

import os
from pathlib import Path

PASTAS = [r"C:\Program Files\Computers and Structures\SAP2000 26",
          r"C:\Program Files\Computers and Structures\SAP2000 25",
          r"C:\Program Files\Computers and Structures\SAP2000 24",
          r"C:\Program Files\Computers and Structures\SAP2000 23"]

# tabelas que o leitor usa (nomes iguais aos do arquivo de texto)
TABELAS = ["PROGRAM CONTROL", "JOINT COORDINATES", "JOINT RESTRAINT ASSIGNMENTS", "JOINT LOCAL AXES ASSIGNMENTS 1 - TYPICAL",
           "JOINT SPRING ASSIGNMENTS 1 - UNCOUPLED", "JOINT CONSTRAINT ASSIGNMENTS",
           "MATERIAL PROPERTIES 01 - GENERAL", "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES",
           "MATERIAL PROPERTIES 03A - STEEL DATA", "FRAME SECTION PROPERTIES 01 - GENERAL", "CONNECTIVITY - FRAME",
           "FRAME SECTION ASSIGNMENTS", "FRAME RELEASE ASSIGNMENTS 1 - GENERAL", "FRAME INSERTION POINT ASSIGNMENTS",
           "FRAME LOCAL AXES ASSIGNMENTS 1 - TYPICAL", "FRAME LOCAL AXES ASSIGNMENTS 2 - ADVANCED",
           "FRAME OFFSET ALONG LENGTH ASSIGNMENTS", "FRAME SPRING ASSIGNMENTS", "FRAME SECTION PROPERTIES 04 - AUTO SELECT",
           "FRAME PROPERTY MODIFIERS", "CONNECTIVITY - LINK", "LINK PROPERTY ASSIGNMENTS",
           "LINK PROPERTY DEFINITIONS 01 - GENERAL", "LINK PROPERTY DEFINITIONS 02 - LINEAR",
           "LINK PROPERTY DEFINITIONS 05 - GAP", "LINK PROPERTY DEFINITIONS 06 - HOOK",
           "LINK LOCAL AXES ASSIGNMENTS 1 - TYPICAL",
           "GROUPS 1 - DEFINITIONS", "GROUPS 2 - ASSIGNMENTS", "LOAD PATTERN DEFINITIONS", "LOAD CASE DEFINITIONS",
           "CASE - STATIC 1 - LOAD ASSIGNMENTS", "JOINT LOADS - FORCE", "FRAME LOADS - DISTRIBUTED",
           "FRAME LOADS - POINT", "CONNECTIVITY - AREA", "AREA LOADS - UNIFORM TO FRAME", "AREA LOADS - UNIFORM",
           "AREA LOCAL AXES ASSIGNMENTS 1 - TYPICAL", "COMBINATION DEFINITIONS",
           "PREFERENCES - STEEL DESIGN - AISC 360-16", "OVERWRITES - STEEL DESIGN - AISC 360-16",
           "OVERWRITES - STEEL DESIGN - AISC 360-22",
           "OVERWRITES - STEEL DESIGN - AISC-ASD89", "OVERWRITES - STEEL DESIGN - API RP2A-WSD2014", "FRAME AUTO MESH ASSIGNMENTS",
           "FRAME RELEASE ASSIGNMENTS 2 - PARTIAL FIXITY", "JOINT ADDED MASS ASSIGNMENTS", "MASS SOURCE",
           "AREA SECTION PROPERTIES", "AREA SECTION ASSIGNMENTS", "JOINT LOADS - GROUND DISPLACEMENT",
           "FRAME LOADS - STRAIN", "FRAME TENSION AND COMPRESSION LIMITS", "FRAME LOADS - TEMPERATURE",
           "AREA AUTO MESH ASSIGNMENTS", "AREA LOADS - TEMPERATURE", "AREA STIFFNESS MODIFIERS",
           "FRAME SECTION PROPERTIES 05 - NONPRISMATIC", "AREA LOADS - SURFACE PRESSURE", "JOINT PATTERN DEFINITIONS",
           "JOINT PATTERN ASSIGNMENTS", "CASE - STATIC 4 - NONLINEAR PARAMETERS"]


def pasta_sap() -> str | None:
    for p in PASTAS:
        if os.path.exists(os.path.join(p, "SAP2000v1.dll")):
            return p
    return None


def disponivel() -> bool:
    """SAP2000 instalado (OPENSEES_SEM_SAP=1 desliga — testes que não devem abrir o SAP2000)."""
    return os.environ.get("OPENSEES_SEM_SAP") != "1" and pasta_sap() is not None


class SAP:
    """Instância NOVA e própria do SAP2000 (use com `with`)."""

    def __init__(self, visivel: bool = False):
        self.visivel = visivel
        self.obj = None
        self.m = None

    def __enter__(self):
        import clr
        d = pasta_sap()
        if d is None:
            raise RuntimeError("SAP2000 não encontrado (precisa do SAP2000 23–26 instalado)")
        clr.AddReference(os.path.join(d, "SAP2000v1.dll"))
        import SAP2000v1 as S
        self.S = S
        h = S.cHelper(S.Helper())
        self.obj = h.CreateObject(os.path.join(d, "SAP2000.exe"))
        self.obj.ApplicationStart(S.eUnits.N_mm_C, self.visivel, "")
        self.m = self.obj.SapModel
        return self

    def __exit__(self, *exc):
        if self.obj is not None:
            try:
                self.obj.ApplicationExit(False)
            except Exception:
                pass
            self.obj = None

    def abrir(self, arquivo: str | Path):
        r = self.m.File.OpenFile(str(Path(arquivo).resolve()))
        if r != 0:
            raise RuntimeError(f"o SAP2000 não abriu {arquivo} (retorno {r})")
        self.m.SetPresentUnits(self.S.eUnits.N_mm_C)
        self._mapa = None

    def salvar(self, arquivo: str | Path):
        r = self.m.File.Save(str(Path(arquivo).resolve()))
        if r != 0:
            raise RuntimeError(f"o SAP2000 não salvou {arquivo} (retorno {r})")

    def _chaves(self) -> dict:
        """Nome em maiúsculas (como no .$2k) → chave da API ("Joint Coordinates"); seleciona todos os padrões, casos e
        combinações para exibição (sem isso as tabelas de carga voltam vazias)."""
        if getattr(self, "_mapa", None) is None:
            from System import Array, String
            dt = self.m.DatabaseTables
            r = dt.GetAvailableTables(0, Array[String]([]), Array[String]([]), Array[int]([]))
            self._mapa = {k.upper(): k for k in r[2]}
            for obj, sel in ((self.m.LoadPatterns, dt.SetLoadPatternsSelectedForDisplay),
                             (self.m.LoadCases, dt.SetLoadCasesSelectedForDisplay),
                             (self.m.RespCombo, dt.SetLoadCombinationsSelectedForDisplay)):
                g = obj.GetNameList(0, Array[String]([]))
                if g[0] == 0 and g[1]:
                    sel(Array[String](list(g[2])))
        return self._mapa

    def tabela(self, nome: str) -> list[dict]:
        from System import Array, String
        chave = self._chaves().get(nome.upper())
        if chave is None:
            return []
        dt = self.m.DatabaseTables
        r = dt.GetTableForDisplayArray(chave, Array[String]([]), "All", 0, Array[String]([]), 0, Array[String]([]))
        if r[0] != 0:
            return []
        campos, n, dados = list(r[3]), r[4], list(r[5])
        nc = len(campos)
        out = []
        for k in range(n):
            reg = {}
            for c, v in zip(campos, dados[k * nc:(k + 1) * nc]):
                if v is None or v == "":
                    continue
                try:
                    reg[c] = float(v.replace(",", "."))
                except ValueError:
                    reg[c] = v
            out.append(reg)
        return out

    def tabelas(self) -> dict[str, list[dict]]:
        T = {nome: self.tabela(nome) for nome in TABELAS}
        T["PROGRAM CONTROL"] = [{"CurrUnits": "N, mm, C"}]       # SetPresentUnits já pôs tudo em N, mm
        try:                                                     # erros-29: as sobrescritas são do código corrente
            T["PROGRAM CONTROL"][0]["SteelCode"] = str(self.m.DesignSteel.GetCode("")[1])
        except Exception:
            pass
        return {k: v for k, v in T.items() if v}

    def contagens(self) -> dict:
        m = self.m
        n = {}
        n["nos"] = m.PointObj.Count()
        n["barras"] = m.FrameObj.Count()
        n["secoes"] = m.PropFrame.Count()
        n["padroes"] = m.LoadPatterns.Count()
        n["combinacoes"] = m.RespCombo.Count()
        for chave, nome in (("cargas_nodais", "JOINT LOADS - FORCE"), ("cargas_distribuidas", "FRAME LOADS - DISTRIBUTED"),
                            ("cargas_pontuais", "FRAME LOADS - POINT"), ("apoios", "JOINT RESTRAINT ASSIGNMENTS")):
            n[chave] = len(self.tabela(nome))
        return n


def cargas_aplicadas(s: "SAP", padroes: list[str]) -> dict[str, list[dict]]:
    """Cargas que o SAP2000 GERA na análise (vento API 4F/ASCE, onda, sismo estático…) e que não estão em tabela:
    numa cópia (o modelo é alterado!) todos os nós são engastados e cada padrão roda num caso próprio. Com tudo
    engastado, a carga de cada elemento de barra sai do diagrama de esforços (q = −dV/dx, exato para carga linear
    por elemento) e a carga nos nós é o resto do equilíbrio (−reação + forças dos elementos no nó). Conferido no
    SAP2000 26 (modelo real: vento W0DEC/W45DEC e DEAD com peso de chapas).
    Devolve as tabelas sintéticas "@CARGAS GERADAS - BARRAS" e "@CARGAS GERADAS - NOS" (N, mm)."""
    import collections
    import numpy as np
    from System import Array, Boolean, Double, String
    m, S = s.m, s.S
    m.SetModelIsLocked(False)
    m.PointObj.SetRestraint("ALL", Array[Boolean]([True] * 6), S.eItemType.Group)
    casos = {}
    for p in padroes:
        c = "@gerada_" + p
        m.LoadCases.StaticLinear.SetCase(c)
        m.LoadCases.StaticLinear.SetLoads(c, 1, Array[String](["Load"]), Array[String]([p]), Array[Double]([1.0]))
        casos[c] = p
    m.Analyze.SetRunCaseFlag("", False, True)
    for c in casos:
        m.Analyze.SetRunCaseFlag(c, True, False)
    if m.Analyze.RunAnalysis() != 0:
        raise RuntimeError("o SAP2000 não rodou o modelo engastado")
    s._mapa = None
    s._chaves()
    dt = m.DatabaseTables
    dt.SetLoadCombinationsSelectedForDisplay(Array[String]([]))
    dt.SetLoadCasesSelectedForDisplay(Array[String](list(casos)))
    R, F, J = s.tabela("JOINT REACTIONS"), s.tabela("ELEMENT FORCES - FRAMES"), s.tabela("ELEMENT JOINT FORCES - FRAMES")
    barras, nos = [], []
    grupos = collections.defaultdict(list)
    for r in F:
        if r.get("OutputCase") in casos:
            grupos[(r["OutputCase"], r["Frame"], r.get("FrameElem", ""))].append(r)
    for (c, f, _), rs in grupos.items():
        rs.sort(key=lambda r: r["Station"])
        x = np.array([r["Station"] for r in rs], float)
        if len(x) < 2 or x[-1] - x[0] < 1e-9:
            continue
        for comp in ("P", "V2", "V3"):
            V = np.array([r.get(comp, 0.0) for r in rs], float)
            g = min(2, len(x) - 1)
            cf = np.polyfit(x - x[0], V, g)                   # V(x) → q(x) = −V'(x)
            dv = np.polyder(cf)
            q0, q1 = -np.polyval(dv, 0.0), -np.polyval(dv, x[-1] - x[0])
            if max(abs(q0), abs(q1)) > 1e-9:
                barras.append({"LoadPat": casos[c], "Frame": f, "Comp": comp, "X0": x[0], "X1": x[-1], "Q0": q0, "Q1": q1})
    soma = collections.defaultdict(lambda: np.zeros(6))
    for r in R:
        if r.get("OutputCase") in casos:
            soma[(r["OutputCase"], r["Joint"])] -= [r[k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
    for r in J:
        if r.get("OutputCase") in casos:
            soma[(r["OutputCase"], r["Joint"])] += [r[k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
    for (c, j), v in soma.items():
        if np.abs(v[:3]).max() > 1e-3 or np.abs(v[3:]).max() > 1e-1:      # N e N·mm: resto numérico fora
            nos.append({"LoadPat": casos[c], "Joint": j, **dict(zip(("F1", "F2", "F3", "M1", "M2", "M3"), v.tolist()))})
    return {"@CARGAS GERADAS - BARRAS": barras, "@CARGAS GERADAS - NOS": nos}


def padroes_automaticos(T: dict) -> list[str]:
    return [r["LoadPat"] for r in T.get("LOAD PATTERN DEFINITIONS", [])
            if str(r.get("AutoLoad", "None") or "None") not in ("None", "")]


def ler_com_cargas_geradas(arquivo: str | Path) -> dict[str, list[dict]]:
    """Tabelas de um .$2k/.s2k/.sdb pelo SAP2000 + as cargas automáticas geradas por ele (cópia temporária)."""
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / ("modelo" + Path(arquivo).suffix)
        shutil.copy2(arquivo, copia)
        with SAP() as s:
            s.abrir(copia)
            T = s.tabelas()
            auto = padroes_automaticos(T)
            if auto:
                T.update(cargas_aplicadas(s, auto))
            return T


def ler_sdb(arquivo: str | Path) -> dict[str, list[dict]]:
    """Tabelas do .sdb. O SAP2000 abre uma CÓPIA numa pasta temporária (ao abrir, ele grava .LOG/.OUT/… ao lado do
    arquivo e pode convertê-lo de versão — o original do usuário não é tocado)."""
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / Path(arquivo).name
        shutil.copy2(arquivo, copia)
        with SAP() as s:
            s.abrir(copia)
            T = s.tabelas()
            auto = padroes_automaticos(T)
            if auto:
                T.update(cargas_aplicadas(s, auto))
            return T


def gravar_sdb(s2k: str | Path, sdb: str | Path) -> Path:
    with SAP() as s:
        s.abrir(s2k)
        s.salvar(sdb)
    return Path(sdb)


def conferir(arquivo: str | Path) -> dict:
    with SAP() as s:
        s.abrir(arquivo)
        return s.contagens()
