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
           "FRAME OFFSET ALONG LENGTH ASSIGNMENTS", "FRAME PROPERTY MODIFIERS", "CONNECTIVITY - LINK",
           "GROUPS 1 - DEFINITIONS", "GROUPS 2 - ASSIGNMENTS", "LOAD PATTERN DEFINITIONS", "LOAD CASE DEFINITIONS",
           "CASE - STATIC 1 - LOAD ASSIGNMENTS", "JOINT LOADS - FORCE", "FRAME LOADS - DISTRIBUTED",
           "FRAME LOADS - POINT", "CONNECTIVITY - AREA", "AREA LOADS - UNIFORM TO FRAME", "AREA LOADS - UNIFORM",
           "AREA LOCAL AXES ASSIGNMENTS 1 - TYPICAL", "COMBINATION DEFINITIONS",
           "PREFERENCES - STEEL DESIGN - AISC 360-16", "FRAME AUTO MESH ASSIGNMENTS",
           "FRAME RELEASE ASSIGNMENTS 2 - PARTIAL FIXITY", "JOINT ADDED MASS ASSIGNMENTS", "MASS SOURCE",
           "AREA SECTION PROPERTIES", "AREA SECTION ASSIGNMENTS"]


def pasta_sap() -> str | None:
    for p in PASTAS:
        if os.path.exists(os.path.join(p, "SAP2000v1.dll")):
            return p
    return None


def disponivel() -> bool:
    return pasta_sap() is not None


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
            return s.tabelas()


def gravar_sdb(s2k: str | Path, sdb: str | Path) -> Path:
    with SAP() as s:
        s.abrir(s2k)
        s.salvar(sdb)
    return Path(sdb)


def conferir(arquivo: str | Path) -> dict:
    with SAP() as s:
        s.abrir(arquivo)
        return s.contagens()
