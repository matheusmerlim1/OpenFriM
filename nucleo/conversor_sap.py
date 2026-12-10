"""Modelo do SAP2000 (.$2k / .s2k / .sdb) → modelo do MASTAN2 (um por combinação).

Leitura (ler_sap / modelo_de_tabelas): unidades do arquivo (N, kN, kgf, tonf, lb, kip × mm, cm, m, in, ft) → N, mm;
nós e barras com nome de texto ("N1", "CP-1") viram números internos e o nome original volta na gravação; ângulo de
eixos locais; cargas nodais, distribuídas (globais, projetadas e locais) e pontuais nas barras; casos de carga com
vários padrões e combinações de combinações (expandir); cargas de área para barras One way e Two way (conferidas no
SAP2000 26 em 08/dez: One way vai inteira às bordas perpendiculares ao eixo local 1 da área; Two way = linhas a 45°).
O que o programa não representa (molas, links, constraints, trechos rígidos…) entra na lista m.avisos.

O MASTAN2 tem UM carregamento por modelo, só carga uniforme por barra (eixos locais) e não tem ponto de inserção.
Por isso, para cada combinação do SAP2000:
- cada barra é subdividida (trechos ≤ `trecho_max` e nos pontos de mudança de carga); cada trecho recebe a carga
  média do trecho (resultante exata) nos eixos locais; carga pontual vira força no nó do corte;
- ponto de inserção (cardinal point ≠ centroide) → barra rígida do nó até o centroide da seção;
- rótulas (M2/M3) → ligação rotulada na ponta do trecho;
- peso próprio (SelfWtMult) = γ·A ao longo de −Z;
- modificadores de propriedade (da seção e da barra) multiplicam A, I, J;
- Direct Analysis (AISC 360) opcional: E' = 0,8 E e ν' tal que G não muda (SAP reduz só EA e EI; τb = 1).
Coordenadas: MASTAN2 usa Y vertical → (Xm, Ym, Zm) = (Xs, Zs, −Ys).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .leitor_s2k import ler_tabelas
from . import areas as AR
from .modelo import Barra, Ligacao, Material, Modelo, No, Secao

SAP_PARA_MASTAN = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])
GRAVIDADE = np.array([0.0, 0.0, -1.0])
SINAL_ABAS_U = 1.0   # abas do U para +3 (dorso em −3): conferido contra as reações do SAP2000 (caso de validação)
DIRECOES = {"Gravity": GRAVIDADE, "X": np.array([1.0, 0, 0]), "Y": np.array([0, 1.0, 0]), "Z": np.array([0, 0, 1.0])}
FORCA = {"N": 1.0, "KN": 1e3, "KGF": 9.80665, "TONF": 9806.65, "LB": 4.4482216152605, "KIP": 4448.2216152605}
COMPRIMENTO = {"MM": 1.0, "CM": 10.0, "M": 1000.0, "IN": 25.4, "FT": 304.8, "MICRON": 1e-3}
MODS = ("AMod", "A2Mod", "A3Mod", "JMod", "I2Mod", "I3Mod", "MMod", "WMod")
G_SAP = 9806.65                     # mm/s² (o SAP2000 converte carga em massa com esta g)
ACEL = "@acel:"                     # caso de aceleração: ("@acel:UX", aceleração em mm/s²)


def _geometria(txt: str):
    import ast
    import json
    try:
        return json.loads(txt)
    except ValueError:
        try:
            return ast.literal_eval(txt)
        except (ValueError, SyntaxError):
            return None


def _sim(v) -> bool:
    return str(v).strip().lower() == "yes"


@dataclass
class CargaBarra:
    barra: int
    direcao: np.ndarray            # unitário, eixos globais SAP
    trechos: list                  # [(a, b, qa, qb)] distâncias absolutas a partir do nó I (força/comprimento)


@dataclass
class CargaPonto:
    barra: int
    direcao: np.ndarray            # unitário, eixos globais SAP
    dist: float                    # mm a partir do nó I
    P: float                       # N


@dataclass
class Padrao:
    nome: str
    peso_proprio: float = 0.0
    nos: list = field(default_factory=list)        # [(junta, np.array(6))]
    barras: list = field(default_factory=list)     # [CargaBarra]
    pontos: list = field(default_factory=list)     # [CargaPonto]
    gerado: bool = False                           # cargas geradas pelo SAP2000 (vento/sismo automáticos)
    tipo: str = ""                                 # DesignType do SAP2000 (Dead, Live, Wind, Wave…); '' = não informado
    recalques: list = field(default_factory=list)  # [(junta, np.array(6))] deslocamento imposto no apoio (mm, rad)
    deformacoes: list = field(default_factory=list)  # [(barra, ε axial)] deformação imposta (Strain11)
    areas: list = field(default_factory=list)      # [areas.CargaArea] carga uniforme em área (N/mm²)


GDL = ("U1", "U2", "U3", "R1", "R2", "R3")
LINK_NULO = 1e-3
LINK_FATOR = 1000.0             # link com comprimento = barra rigido_fator × LINK_FATOR mais rígida que a maior          # mm: link mais curto que isso = comprimento nulo (dois nós no mesmo lugar)


@dataclass
class ModeloSAP:
    juntas: dict
    restricoes: dict
    barras: dict
    secoes: dict
    materiais: dict
    padroes: dict
    combos: dict
    grupos: dict
    preferencias_aco: dict
    arquivo: str = ""
    verificacao: dict = field(default_factory=dict)   # norma escolhida na interface (tabela própria no .$2k)
    cores: dict = field(default_factory=dict)         # cor das linhas por perfil/material (nucleo/cores_modelo.py)
    esboco: dict = field(default_factory=lambda: {"planos": [], "linhas": []})   # nucleo/esboco.py
    casos: dict = field(default_factory=dict)         # caso de carga → {"tipo", "cargas": [(padrão, fator)]}
    rotulos: dict = field(default_factory=lambda: {"juntas": {}, "barras": {}})   # nº interno → nome no SAP2000
    avisos: list = field(default_factory=list)        # o que veio do SAP2000 e o programa não representa
    unidades_origem: str = "N, mm, C"
    massa: dict = field(default_factory=lambda: {"elementos": True, "cargas": []})   # MASS SOURCE do SAP2000
    # links do SAP2000 (ligam dois nós sem barra): nº → {"i", "j", "prop", "ang"}; propriedade → {"tipo": Linear|Gap,
    # "gdl": [U1 U2 U3 R1 R2 R3] com True = fixo (rígido), número = rigidez (N/mm, N·mm/rad), None = livre}
    links: dict = field(default_factory=dict)
    props_link: dict = field(default_factory=dict)
    # áreas (nucleo/areas.py): nº → {"nos": [juntas], "secao": nome}; seções de área: nome → {"tipo", "Material",
    # "espessura", "distribuicao"}; tamanho máximo do elemento de casca na malha automática (mm)
    areas: dict = field(default_factory=dict)
    secoes_area: dict = field(default_factory=dict)
    malha_area: float = 500.0

    def eixos(self, f: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Eixos locais 1, 2, 3 da barra (SAP2000): 2 padrão girado de b["ang"] graus em torno de 1."""
        b = self.barras[f]
        x1 = self.juntas[b["j"]] - self.juntas[b["i"]]
        x1 = x1 / np.linalg.norm(x1)
        if abs(x1[2]) > 1 - 1e-6:
            e2 = np.array([1.0, 0, 0])
        else:
            z = np.array([0, 0, 1.0])
            e2 = z - (z @ x1) * x1
            e2 /= np.linalg.norm(e2)
        e3 = np.cross(x1, e2)
        a = math.radians(b.get("ang", 0.0) or 0.0)
        if a:
            e2, e3 = math.cos(a) * e2 + math.sin(a) * e3, -math.sin(a) * e2 + math.cos(a) * e3
        return x1, e2, e3

    def local2(self, f: int) -> np.ndarray:
        """Eixo local 2 do SAP2000: vertical → +X; demais → projeção de +Z; girado pelo ângulo de eixos locais."""
        return self.eixos(f)[1]

    def nome_junta(self, j) -> str:
        return str(self.rotulos.get("juntas", {}).get(j, j))

    def nome_barra(self, f) -> str:
        return str(self.rotulos.get("barras", {}).get(f, f))

    def nome_link(self, k) -> str:
        return str(self.rotulos.get("links", {}).get(k, k))

    def eixos_link(self, k: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Eixos locais 1, 2, 3 do link (SAP2000): com comprimento, como barra (1 = I→J); comprimento nulo: 1 = +Z,
        2 = +X, 3 = +Y; girados de "ang" graus em torno de 1."""
        lk = self.links[k]
        d = self.juntas[lk["j"]] - self.juntas[lk["i"]]
        L = float(np.linalg.norm(d))
        if L < LINK_NULO:
            x1, e2 = np.array([0, 0, 1.0]), np.array([1.0, 0, 0])
        else:
            x1 = d / L
            if abs(x1[2]) > 1 - 1e-6:
                e2 = np.array([1.0, 0, 0])
            else:
                z = np.array([0, 0, 1.0])
                e2 = z - (z @ x1) * x1
                e2 /= np.linalg.norm(e2)
        e3 = np.cross(x1, e2)
        a = math.radians(lk.get("ang", 0.0) or 0.0)
        if a:
            e2, e3 = math.cos(a) * e2 + math.sin(a) * e3, -math.sin(a) * e2 + math.cos(a) * e3
        return x1, e2, e3


def expandir(m: ModeloSAP, nome: str, fator: float = 1.0, _pilha=(), _memo=None) -> list[tuple[str, float]]:
    """Combinação / caso de carga / padrão → [(padrão, fator)] (soma linear). ValueError se não for linear.
    _memo (nome → expansão unitária) evita refazer combinações de combinações (P68: 7,5 milhões de chamadas)."""
    if _memo is None:
        _memo = {}
    if nome not in _memo:
        _memo[nome] = _expandir1(m, nome, _pilha, _memo)
    r = _memo[nome]
    if isinstance(r, ValueError):
        raise r
    return [(p, fator * f) for p, f in r]


def _expandir1(m, nome, _pilha, _memo):
    if nome in _pilha:
        raise ValueError(f"combinação circular: {' → '.join(_pilha + (nome,))}")
    try:
        if nome in m.combos:
            c = m.combos[nome]
            if (c.get("tipo") or "Linear Add") != "Linear Add":
                raise ValueError(f"combinação {nome} é '{c['tipo']}' (só 'Linear Add' é analisada)")
            out = []
            for caso, f in c["casos"]:
                out += expandir(m, caso, f, _pilha + (nome,), _memo)
            return _somar(out)
        if nome in m.casos and (m.casos[nome].get("cargas") or nome not in m.padroes):
            cs = m.casos[nome]
            if not cs.get("cargas"):
                raise ValueError(f"caso {nome} ({cs.get('tipo')}) não é estático")
            return _somar(list(cs["cargas"]))
        if nome in m.padroes or nome.startswith(ACEL):
            return [(nome, 1.0)]
        raise ValueError(f"caso '{nome}' não existe")
    except ValueError as e:
        if "circular" in str(e):
            raise                                 # depende do caminho: não memoriza
        return e


def padrao(m: ModeloSAP, nome: str) -> Padrao:
    """Padrão de carga pelo nome; "@acel:UX" = carga de aceleração UNITÁRIA (1 mm/s²) na direção: força = −massa · a
    (conferido no SAP2000 26: Accel UX +1 g → reação F1 = +m·g), massa pela MASS SOURCE (elementos: massa
    específica × A; cargas: componente vertical dos padrões ÷ g × multiplicador)."""
    if not nome.startswith(ACEL):
        return m.padroes[nome]
    e = {"UX": DIRECOES["X"], "UY": DIRECOES["Y"], "UZ": DIRECOES["Z"]}[nome[len(ACEL):]]
    p = Padrao(nome)
    menos_e = -e
    if m.massa.get("elementos"):
        for f, b in m.barras.items():
            s = m.secoes[b["secao"]]
            mt = m.materiais[s["Material"]]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            mm = float(s.get("MMod", 1.0) or 1.0) * b.get("mod", {}).get("MMod", 1.0)
            q = mt.get("massa", mt.get("gama", 0.0) / G_SAP) * s["Area"] * mm
            if q:
                p.barras.append(CargaBarra(f, menos_e, [(0.0, L, q, q)]))
    for nm, mult in m.massa.get("cargas", []):
        if nm not in m.padroes:
            continue
        P = m.padroes[nm]
        k = mult / G_SAP
        for j, F in P.nos:
            if F[2]:
                p.nos.append((j, np.r_[menos_e * (-F[2] * k), 0, 0, 0]))
        for c in P.barras:
            if c.direcao[2]:
                p.barras.append(CargaBarra(c.barra, menos_e, [(a, b, -c.direcao[2] * qa * k, -c.direcao[2] * qb * k)
                                                              for a, b, qa, qb in c.trechos]))
        for c in P.pontos:
            if c.direcao[2]:
                p.pontos.append(CargaPonto(c.barra, menos_e, c.dist, -c.direcao[2] * c.P * k))
        if P.peso_proprio:
            for f, b in m.barras.items():
                s = m.secoes[b["secao"]]
                L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
                q = P.peso_proprio * m.materiais[s["Material"]]["gama"] * s["Area"] * k
                if q:
                    p.barras.append(CargaBarra(f, menos_e, [(0.0, L, q, q)]))
    return p


def _somar(lst):
    d = {}
    for p, f in lst:
        d[p] = d.get(p, 0.0) + f
    return list(d.items())


def combos_analisaveis(m: ModeloSAP) -> list[str]:
    ok, memo = [], {}
    for c in m.combos:
        try:
            expandir(m, c, _memo=memo)
            ok.append(c)
        except ValueError:
            pass
    return ok


# ---------------------------------------------------------------- leitura

def _unidades(T: dict) -> tuple[float, float, str]:
    u = str(((T.get("PROGRAM CONTROL") or [{}])[0]).get("CurrUnits", "N, mm, C"))
    partes = [p.strip().upper() for p in u.split(",")]
    fF = FORCA.get(partes[0], None) if partes else None
    fL = COMPRIMENTO.get(partes[1], None) if len(partes) > 1 else None
    if fF is None or fL is None:
        raise ValueError(f"unidades do arquivo não reconhecidas: '{u}'")
    return fF, fL, u


class _Rotulos:
    """Nome do SAP2000 (número ou texto) → nº interno; nomes de texto ganham números livres acima dos numéricos."""

    def __init__(self, nomes):
        self.mapa, self.nomes = {}, {}
        numericos = {}
        for n in nomes:
            s = str(n).strip()
            if re.fullmatch(r"-?\d+(\.0+)?", s) and int(float(s)) > 0:
                numericos[s] = int(float(s))
        prox = max(numericos.values(), default=0) + 1
        for n in nomes:
            s = str(n).strip()
            if s in self.mapa:
                continue
            if s in numericos:
                self.mapa[s] = numericos[s]
            else:
                self.mapa[s] = prox
                self.nomes[prox] = s
                prox += 1

    def __call__(self, n) -> int:
        s = str(n).strip()
        if s not in self.mapa:
            raise KeyError(s)
        return self.mapa[s]


def ler_sap(caminho: str | Path, distribuicao_borda_livre: str = "canto", gerar_automaticas: bool = True) -> ModeloSAP:
    """.$2k / .s2k (texto) ou .sdb (pelo SAP2000 instalado, numa instância própria e oculta)."""
    if str(caminho).lower().endswith(".sdb"):
        from .sap_api import ler_sdb
        T = ler_sdb(caminho)
    else:
        T = ler_tabelas(caminho)
        if gerar_automaticas and _tem_automaticas(T):
            # vento/sismo automáticos só existem dentro do SAP2000: se ele estiver instalado, lê por ele (cópia)
            from . import sap_api
            if sap_api.disponivel():
                try:
                    T = sap_api.ler_com_cargas_geradas(caminho)
                except Exception as e:   # noqa: BLE001 — o SAP2000 às vezes não abre um .$2k; fica a leitura do texto
                    T["@AVISO"] = [{"texto": f"o SAP2000 não gerou as cargas automáticas ({type(e).__name__})"}]
    return modelo_de_tabelas(T, caminho, distribuicao_borda_livre)


def _tem_automaticas(T: dict) -> bool:
    return any(str(r.get("AutoLoad", "None") or "None") not in ("None", "") for r in T.get("LOAD PATTERN DEFINITIONS", []))


def modelo_de_tabelas(T: dict, caminho: str | Path = "", distribuicao_borda_livre: str = "canto") -> ModeloSAP:
    fF, fL, unid = _unidades(T)
    tensao, avisos = fF / fL ** 2, []

    def aviso(txt):
        if txt not in avisos:
            avisos.append(txt)

    for r in T.get("@AVISO", []):
        aviso(r["texto"])
    # modelo vazio (projeto novo gravado sem nada) não tem essas tabelas
    T = {**{k: [] for k in ("JOINT COORDINATES", "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES",
                            "FRAME SECTION PROPERTIES 01 - GENERAL", "CONNECTIVITY - FRAME", "FRAME SECTION ASSIGNMENTS",
                            "LOAD PATTERN DEFINITIONS")}, **T}
    # nós
    rj = _Rotulos([r["Joint"] for r in T["JOINT COORDINATES"]])
    juntas = {}
    for r in T["JOINT COORDINATES"]:
        if "GlobalX" in r:
            p = (r["GlobalX"], r["GlobalY"], r["GlobalZ"])
        else:
            if str(r.get("CoordSys", "GLOBAL")).upper() != "GLOBAL" or str(r.get("CoordType", "Cartesian")) != "Cartesian":
                raise NotImplementedError(f"nó {r['Joint']}: coordenadas em {r.get('CoordSys')}/{r.get('CoordType')} "
                                          "sem GlobalX/Y/Z")
            p = (r["XorR"], r["Y"], r["Z"])
        juntas[rj(r["Joint"])] = np.array(p, float) * fL
    restr = {rj(r["Joint"]): tuple(_sim(r[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3"))
             for r in T.get("JOINT RESTRAINT ASSIGNMENTS", [])}
    restr = {j: r for j, r in restr.items() if any(r)}
    if T.get("JOINT LOCAL AXES ASSIGNMENTS 1 - TYPICAL"):
        aviso("eixos locais de nó ignorados: apoios e cargas nodais lidos nos eixos globais")
    if T.get("JOINT SPRING ASSIGNMENTS 1 - UNCOUPLED"):
        aviso(f"{len(T['JOINT SPRING ASSIGNMENTS 1 - UNCOUPLED'])} mola(s) de nó ignorada(s) — dar apoio equivalente")
    if T.get("JOINT CONSTRAINT ASSIGNMENTS") and not T.get("OPENSEES INTERFACE - SECOES DE AREA"):
        aviso(f"{len(T['JOINT CONSTRAINT ASSIGNMENTS'])} nó(s) com constraint (body/diaphragm) ignorado(s)")
    links, props_link, rotulos_link = _ler_links(T, rj, fF, fL, aviso)

    # materiais e seções
    mats = {}
    for r in T["MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"]:
        if "E1" not in r:
            continue
        mats[r["Material"]] = dict(E=r["E1"] * tensao, nu=r.get("U12", 0.3), gama=r.get("UnitWeight", 0.0) * fF / fL ** 3)
        if "UnitMass" in r:                                 # N·s²/mm⁴; só guarda se não for γ/g
            mu, g = float(r["UnitMass"]) * fF / fL ** 4, mats[r["Material"]]["gama"] / G_SAP
            if abs(mu - g) > 1e-6 * max(abs(g), 1e-30):
                mats[r["Material"]]["massa"] = mu
    for r in T.get("MATERIAL PROPERTIES 03A - STEEL DATA", []):
        if r["Material"] in mats:
            mats[r["Material"]].update(Fy=r["Fy"] * tensao, Fu=r["Fu"] * tensao)
    dim = {**{k: 1 for k in ("t3", "t2", "tf", "tw", "t2b", "tfb", "FilletRadius", "CGOffset3", "CGOffset2", "R33",
                             "R22", "EccV2", "EccV3", "PNAOffset3", "PNAOffset2", "dis")},
           **{k: 2 for k in ("Area", "AS2", "AS3")}, **{k: 4 for k in ("I33", "I22", "I23", "TorsConst")},
           **{k: 3 for k in ("S33Top", "S33Bot", "S22Left", "S22Right", "S33", "S22", "Z33", "Z22")}, "Cw": 6}
    secoes = {}
    for r in T["FRAME SECTION PROPERTIES 01 - GENERAL"]:
        s = dict(r)
        for k, e in dim.items():
            if isinstance(s.get(k), float):
                s[k] *= fL ** e
        secoes[r["SectionName"]] = s
    for r in T.get("OPENSEES INTERFACE - SECOES", []):     # propriedades exatas gravadas pelo programa
        s = dict(r)
        for k in ("Editado", "Contorno"):                   # geometria do perfil: JSON (antes: repr do Python)
            if isinstance(s.get(k), str):
                s[k] = _geometria(s[k])
                if s[k] is None:
                    s.pop(k)
        for k, e in dim.items():
            if isinstance(s.get(k), float):
                s[k] *= fL ** e
        secoes[r["SectionName"]] = s

    # barras — seção "None" no SAP2000 = objeto sem propriedade, fora da análise: sai do modelo (com cargas, rótulas…)
    nulas = {str(r["Frame"]) for r in T.get("FRAME SECTION ASSIGNMENTS", []) if str(r.get("AnalSect")) == "None"}
    if nulas:
        T = {k: [r for r in v if str(r.get("Frame", r.get("ObjectLabel") if r.get("ObjectType") == "Frame" else None))
                 not in nulas] for k, v in T.items()}
        aviso(f"{len(nulas)} barra(s) com seção None (o SAP2000 não as analisa) descartada(s): {', '.join(sorted(nulas)[:6])}")
    rf = _Rotulos([r["Frame"] for r in T["CONNECTIVITY - FRAME"]])
    barras = {}
    for r in T["CONNECTIVITY - FRAME"]:
        try:
            barras[rf(r["Frame"])] = dict(i=rj(r["JointI"]), j=rj(r["JointJ"]), rel_i=(), rel_j=(), cardinal=10)
        except KeyError as e:
            raise ValueError(f"barra {r['Frame']}: nó {e.args[0]} não existe em JOINT COORDINATES") from None
        if _sim(r.get("IsCurved", "No")):
            aviso("barras curvas lidas como retas")
    for r in T["FRAME SECTION ASSIGNMENTS"]:
        if r["AnalSect"] not in secoes:
            raise ValueError(f"barra {r['Frame']}: seção '{r['AnalSect']}' não existe em FRAME SECTION PROPERTIES")
        barras[rf(r["Frame"])]["secao"] = r["AnalSect"]
    for r in T.get("FRAME RELEASE ASSIGNMENTS 1 - GENERAL", []):
        b = barras[rf(r["Frame"])]
        b["rel_i"] = tuple(k for k in ("PI", "V2I", "V3I", "TI", "M2I", "M3I") if _sim(r.get(k)))
        b["rel_j"] = tuple(k for k in ("PJ", "V2J", "V3J", "TJ", "M2J", "M3J") if _sim(r.get(k)))
    if T.get("FRAME RELEASE ASSIGNMENTS 2 - PARTIAL FIXITY"):
        aviso("rigidez parcial de rótulas ignorada (rótula = liberada)")
    for r in T.get("FRAME INSERTION POINT ASSIGNMENTS", []):
        b = barras[rf(r["Frame"])]
        b["cardinal"] = int(float(str(r["CardinalPt"]).split()[0]))   # "8 (Top Center)" ou 8
        # deslocamentos de nó (joint offsets): o SAP2000 grava JtOffsetXI/YI/ZI…J; em CoordSys=Local X, Y, Z = 1, 2, 3
        oi = [float(r.get(f"JtOffset{k}I", 0) or 0) * fL for k in "XYZ"]
        oj = [float(r.get(f"JtOffset{k}J", 0) or 0) * fL for k in "XYZ"]
        if any(abs(v) > 1e-9 for v in oi + oj):
            b["jt_off"] = {"sis": "Local" if str(r.get("CoordSys", "GLOBAL")).lower() == "local" else "GLOBAL",
                           "i": oi, "j": oj}
        if not _sim(r.get("Transform", "Yes")):
            aviso("ponto de inserção sem 'Transform' lido como com 'Transform'")
    for r in T.get("FRAME LOCAL AXES ASSIGNMENTS 1 - TYPICAL", []):
        barras[rf(r["Frame"])]["ang"] = float(r.get("Angle", 0.0) or 0.0)
        if _sim(r.get("AdvanceAxes", "No")):
            aviso("eixos locais avançados de barra ignorados (só o ângulo foi lido)")
    if T.get("FRAME OFFSET ALONG LENGTH ASSIGNMENTS"):
        aviso("trechos rígidos de extremidade (end offsets) ignorados — a barra vai de nó a nó")
    for r in T.get("FRAME AUTO MESH ASSIGNMENTS", []):
        if not (_sim(r.get("AutoMesh", "Yes")) and _sim(r.get("AtJoints", "Yes"))):
            barras[rf(r["Frame"])]["malha_nos"] = False
    for r in T.get("FRAME PROPERTY MODIFIERS", []):
        mods = {k: float(r[k]) for k in MODS if k in r and abs(float(r[k]) - 1) > 1e-12}
        if mods:
            barras[rf(r["Frame"])]["mod"] = mods
    grupos = {}
    for r in T.get("GROUPS 2 - ASSIGNMENTS", []):
        if r["ObjectType"] == "Frame":
            grupos.setdefault(r["GroupName"], []).append(rf(r["ObjectLabel"]))

    m = ModeloSAP(juntas, restr, barras, secoes, mats, {}, {}, grupos,
                  (T.get("PREFERENCES - STEEL DESIGN - AISC 360-16") or [{}])[0], str(caminho))
    m.rotulos = {"juntas": rj.nomes, "barras": rf.nomes, "links": rotulos_link}
    m.links, m.props_link = links, props_link
    m.unidades_origem = unid
    m.avisos = avisos

    # padrões e cargas
    m.padroes = {r["LoadPat"]: Padrao(r["LoadPat"], r.get("SelfWtMult", 0.0), tipo=str(r.get("DesignType", "") or ""))
                 for r in T["LOAD PATTERN DEFINITIONS"]}
    auto = [r["LoadPat"] for r in T["LOAD PATTERN DEFINITIONS"] if str(r.get("AutoLoad", "None") or "None") not in ("None", "")]
    geradas = {r["LoadPat"] for r in T.get("@CARGAS GERADAS - BARRAS", []) + T.get("@CARGAS GERADAS - NOS", [])}
    auto = [p for p in auto if p not in geradas]
    if auto:
        aviso(f"{len(auto)} padrão(ões) com carga automática do SAP2000 (vento/sismo: "
              f"{', '.join(sorted({str(r.get('AutoLoad')) for r in T['LOAD PATTERN DEFINITIONS'] if r['LoadPat'] in auto}))}) "
              f"não são gerados pelo programa — ficam só com as cargas atribuídas à mão: {', '.join(auto[:6])}"
              f"{'…' if len(auto) > 6 else ''}")
    for r in T.get("JOINT LOADS - FORCE", []):
        if str(r.get("CoordSys", "GLOBAL")).upper() != "GLOBAL":
            aviso(f"carga nodal em sistema {r.get('CoordSys')} lida como global")
        F = np.array([float(r.get(k, 0.0)) for k in ("F1", "F2", "F3", "M1", "M2", "M3")])
        F[:3] *= fF
        F[3:] *= fF * fL
        m.padroes[r["LoadPat"]].nos.append((rj(r["Joint"]), F))
    for r in T.get("FRAME LOADS - DISTRIBUTED", []):
        f = rf(r["Frame"])
        d = _direcao(m, f, r, aviso)
        if d is None:
            continue
        L = float(np.linalg.norm(juntas[barras[f]["j"]] - juntas[barras[f]["i"]]))
        a, b = _distancias(r, L, fL, "AbsDistA", "RelDistA"), _distancias(r, L, fL, "AbsDistB", "RelDistB")
        vet, fator = d
        m.padroes[r["LoadPat"]].barras.append(
            CargaBarra(f, vet, [(a, b, r["FOverLA"] * fF / fL * fator, r["FOverLB"] * fF / fL * fator)]))
    for r in T.get("JOINT LOADS - GROUND DISPLACEMENT", []):
        if str(r.get("CoordSys", "GLOBAL")).upper() != "GLOBAL":
            aviso(f"recalque em sistema {r.get('CoordSys')} lido como global")
        j = rj(r["Joint"])
        U = np.array([float(r.get(k, 0.0) or 0.0) for k in ("U1", "U2", "U3", "R1", "R2", "R3")])
        U[:3] *= fL
        livres = [k for k in range(6) if abs(U[k]) > 0 and not restr.get(j, (False,) * 6)[k]]
        if livres:
            aviso("recalque em grau de liberdade sem apoio ignorado (no SAP2000 ele só age em apoio ou mola)")
            U[livres] = 0.0
        if np.any(U):
            m.padroes[r["LoadPat"]].recalques.append((j, U))
    for r in T.get("FRAME LOADS - STRAIN", []):
        comp = str(r.get("Component", "Strain11"))
        if comp != "Strain11" or str(r.get("JtPattern", "None")) not in ("None", ""):
            aviso(f"deformação imposta '{comp}'{' com joint pattern' if comp == 'Strain11' else ''} ignorada "
                  "(só a axial uniforme, Strain11, é lida)")
            continue
        m.padroes[r["LoadPat"]].deformacoes.append((rf(r["Frame"]), float(r.get("Strain", 0.0) or 0.0)))
    if T.get("FRAME TENSION AND COMPRESSION LIMITS"):
        aviso("limites de tração/compressão de barra só valem em caso não linear no SAP2000 — nos casos lineares "
              "o resultado é o mesmo; aqui as barras trabalham nos dois sentidos")
    for r in T.get("FRAME LOADS - POINT", []):
        f = rf(r["Frame"])
        d = _direcao(m, f, r, aviso)
        if d is None:
            continue
        L = float(np.linalg.norm(juntas[barras[f]["j"]] - juntas[barras[f]["i"]]))
        m.padroes[r["LoadPat"]].pontos.append(
            CargaPonto(f, d[0], _distancias(r, L, fL, "AbsDist", "RelDist"), r["Force"] * fF))
    if T.get("OPENSEES INTERFACE - SECOES DE AREA") is not None or T.get("OPENSEES INTERFACE - AREAS"):
        _areas_nativas(m, T, rj, fF, fL)                 # gravado por este programa: áreas como objetos
    else:
        _cargas_de_area(m, T, distribuicao_borda_livre, rj, fF / fL ** 2, aviso, fL)
    _cargas_geradas(m, T, rj, rf)

    # casos e combinações
    tipos = {r["Case"]: r.get("Type", "LinStatic") for r in T.get("LOAD CASE DEFINITIONS", [])}
    for c, t in tipos.items():
        m.casos[c] = {"tipo": t, "cargas": []}
    for r in T.get("CASE - STATIC 1 - LOAD ASSIGNMENTS", []):
        if r["Case"] not in m.casos:
            continue
        tipo = r.get("LoadType", "Load pattern")
        if tipo == "Load pattern":
            m.casos[r["Case"]]["cargas"].append((r["LoadName"], float(r.get("LoadSF", 1.0))))
        elif tipo == "Accel" and str(r.get("LoadName", "")).replace("Accel ", "") in ("UX", "UY", "UZ"):
            d = str(r["LoadName"]).replace("Accel ", "")
            m.casos[r["Case"]]["cargas"].append((ACEL + d, float(r.get("TransAccSF", r.get("LoadSF", 0.0))) * fL))
        else:
            aviso(f"carga '{r.get('LoadName')}' ({tipo}) do caso {r['Case']} ignorada")
    ms = T.get("MASS SOURCE", [])
    if ms:
        nome = next((r["MassSource"] for r in ms if _sim(r.get("IsDefault", "No"))), ms[0].get("MassSource"))
        regs = [r for r in ms if r.get("MassSource", nome) == nome]
        m.massa = {"elementos": _sim(regs[0].get("Elements", "Yes")),
                   "cargas": [(r["LoadPat"], float(r.get("Multiplier", 1.0))) for r in regs if r.get("LoadPat")]
                   if _sim(regs[0].get("Loads", "No")) else []}
        if _sim(regs[0].get("Masses", "No")) and T.get("JOINT ADDED MASS ASSIGNMENTS"):
            aviso("massas adicionais de nó ignoradas nas cargas de aceleração")
    if m.massa.get("elementos") and T.get("AREA SECTION ASSIGNMENTS") and any(
            ACEL in str(n) for d in m.casos.values() for n, _ in d["cargas"]):
        aviso("massa própria das áreas (chapas) não entra nas cargas de aceleração — só a das barras")
    nl = [c for c, d in m.casos.items() if d["tipo"] == "NonStatic" and d["cargas"]]
    if nl:
        aviso(f"{len(nl)} caso(s) não linear(es) do SAP2000 ({', '.join(nl[:5])}{'…' if len(nl) > 5 else ''}) "
              "entram como soma dos padrões; a análise (1ª ordem, P-Δ…) é a escolhida no programa")
    combos = {}
    for r in T.get("COMBINATION DEFINITIONS", []):
        c = combos.setdefault(r["ComboName"], {"tipo": None, "aco": None, "casos": []})
        if "ComboType" in r:
            c["tipo"], c["aco"] = r["ComboType"], r.get("SteelDesign")
        c["casos"].append((r["CaseName"], float(r["ScaleFactor"])))
    m.combos = combos
    fora = [c for c in combos if c not in combos_analisaveis(m)]
    if fora:
        aviso(f"{len(fora)} combinação(ões) não linear(es) ou com caso não estático ficam só para gravar "
              f"(não analisadas): {', '.join(fora[:8])}{'…' if len(fora) > 8 else ''}")

    _conferir_modelo(m, aviso)
    m.verificacao = dict((T.get("OPENSEES INTERFACE - VERIFICACAO") or [{}])[0])
    if T.get("OPENSEES INTERFACE - CORES"):
        from .cores_modelo import ler_s2k as _ler_cores
        m.cores = _ler_cores(T["OPENSEES INTERFACE - CORES"])
    from .esboco import ler_s2k as _ler_esboco
    m.esboco = _ler_esboco(T)
    return m


def _ler_links(T: dict, rj, fF: float, fL: float, aviso):
    """Links do SAP2000 (CONNECTIVITY - LINK + LINK PROPERTY …) → (links, props_link, rótulos). Tipos Linear e Gap;
    os demais (MultiLinear, Damper, Rubber…) entram pela rigidez efetiva (TransKE/RotKE) do 02 - LINEAR, com aviso."""
    con = T.get("CONNECTIVITY - LINK", [])
    if not con:
        return {}, {}, {}
    rl = _Rotulos([r["Link"] for r in con])
    geral = {str(r["Link"]): r for r in T.get("LINK PROPERTY DEFINITIONS 01 - GENERAL", [])}
    props = {}
    for nome, g in geral.items():
        tipo = str(g.get("LinkType", "Linear"))
        if tipo not in ("Linear", "Gap"):
            aviso(f"link {nome} ({tipo}): só a rigidez efetiva linear é considerada")
        props[nome] = {"tipo": "Gap" if tipo == "Gap" else "Linear", "gdl": [None] * 6}
    for tab in ("LINK PROPERTY DEFINITIONS 02 - LINEAR", "LINK PROPERTY DEFINITIONS 05 - GAP"):
        for r in T.get(tab, []):
            nome, dof = str(r["Link"]), str(r.get("DOF", ""))
            if dof not in GDL:
                continue
            pr = props.setdefault(nome, {"tipo": "Gap" if "GAP" in tab else "Linear", "gdl": [None] * 6})
            k = GDL.index(dof)
            if "GAP" in tab and pr["tipo"] == "Gap":
                kk = r.get("TransK", r.get("TransKE"))
                if kk is not None:
                    pr["gdl"][k] = float(kk) * fF / fL
                pr.setdefault("abertura", [0.0] * 6)[k] = float(r.get("TransOpen", 0.0) or 0.0) * fL
            elif _sim(r.get("Fixed", "No")):
                pr["gdl"][k] = True
            elif "GAP" not in tab or pr["gdl"][k] is None:
                kk = r.get("TransKE") if k < 3 else r.get("RotKE")
                pr["gdl"][k] = float(kk or 0.0) * (fF / fL if k < 3 else fF * fL) or None
    atrib = {str(r["Link"]): str(r.get("LinkProp", "")) for r in T.get("LINK PROPERTY ASSIGNMENTS", [])}
    ang = {str(r["Link"]): float(r.get("Angle", 0.0) or 0.0) for r in T.get("LINK LOCAL AXES ASSIGNMENTS 1 - TYPICAL", [])}
    links = {}
    for r in con:
        n = str(r["Link"]).strip()
        prop = atrib.get(n) or atrib.get(str(r["Link"]))
        if prop not in props:
            aviso(f"link {n}: propriedade '{prop}' não definida — tratado como rígido")
            prop = "RIGIDO"
            props.setdefault(prop, {"tipo": "Linear", "gdl": [True] * 6})
        links[rl(r["Link"])] = {"i": rj(r["JointI"]), "j": rj(r["JointJ"]), "prop": prop,
                                "ang": ang.get(n, ang.get(str(r["Link"]), 0.0))}
    return links, props, rl.nomes


def _distancias(r, L, fL, abs_, rel):
    if r.get("DistType", "RelDist") == "AbsDist" and abs_ in r or rel not in r:
        return float(r[abs_]) * fL
    return float(r[rel]) * L


def _direcao(m: ModeloSAP, f: int, r: dict, aviso):
    """(vetor global unitário, fator de comprimento) da carga de barra; None se o programa não representa."""
    if r.get("Type", "Force") != "Force":
        aviso(f"carga de barra do tipo '{r.get('Type')}' (momento) ignorada")
        return None
    cs, d = str(r.get("CoordSys", "GLOBAL")).upper(), str(r["Dir"])
    e1, e2, e3 = m.eixos(f)
    if cs == "LOCAL" or d in ("1", "2", "3", "1.0", "2.0", "3.0"):
        return {"1": e1, "2": e2, "3": e3}[d[0]], 1.0
    if cs != "GLOBAL":
        aviso(f"carga em sistema de coordenadas {cs} lida como global")
    nome = d.replace(" Projected", " Proj").replace("Gravity Proj", "Grav Proj")
    if nome in DIRECOES:
        return DIRECOES[nome], 1.0
    proj = {"Grav Proj": GRAVIDADE, "X Proj": DIRECOES["X"], "Y Proj": DIRECOES["Y"], "Z Proj": DIRECOES["Z"]}
    if nome in proj:          # carga por comprimento projetado → por comprimento real: × seno do ângulo com a direção
        v = proj[nome]
        return v, float(np.sqrt(max(0.0, 1 - (e1 @ v) ** 2)))
    aviso(f"direção de carga '{d}' não reconhecida — carga ignorada")
    return None



FORMAS_VERIFICADAS = ("I/Wide Flange", "Channel", "Pipe")


def _conferir_modelo(m: ModeloSAP, aviso, tol: float = 0.5):
    """Verificações de consistência na leitura (avisos; o que impede a análise vira erro em modelador.validar)."""
    sem = [f for f, b in m.barras.items() if "secao" not in b]
    if sem:
        aviso(f"{len(sem)} barra(s) sem seção atribuída: {', '.join(m.nome_barra(f) for f in sem[:6])}")
    nulas = [f for f, b in m.barras.items() if np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]) < 1e-6]
    if nulas:
        aviso(f"{len(nulas)} barra(s) de comprimento zero: {', '.join(m.nome_barra(f) for f in nulas[:6])}")
    # nós coincidentes (não são o mesmo nó: as barras de um não se ligam às do outro, como no SAP2000)
    if m.juntas:
        ids = list(m.juntas)
        P = np.array([m.juntas[j] for j in ids])
        chave = {}
        pares = []
        for j, q in zip(ids, np.round(P / tol).astype(np.int64)):
            k = tuple(q)
            if k in chave:
                pares.append((chave[k], j))
            else:
                chave[k] = j
        if pares:
            aviso(f"{len(pares)} par(es) de nós coincidentes (não ligados entre si): "
                  + ", ".join(f"{m.nome_junta(a)}={m.nome_junta(b)}" for a, b in pares[:6]))
    formas = {}
    for f, b in m.barras.items():
        sh = str(m.secoes.get(b.get("secao"), {}).get("Shape", ""))
        if sh and sh not in FORMAS_VERIFICADAS:
            formas[sh] = formas.get(sh, 0) + 1
    if formas:
        aviso("barras analisadas mas SEM verificação de norma (só I, U e tubo): "
              + ", ".join(f"{k} ({n})" for k, n in sorted(formas.items(), key=lambda x: -x[1])))
    for nome, p in m.padroes.items():
        for j, _ in p.recalques:
            if j not in m.restricoes:
                aviso(f"padrão {nome}: recalque em nó sem apoio")
                break


def _cargas_geradas(m: ModeloSAP, T: dict, rj, rf):
    """Padrões cujas cargas o SAP2000 gerou na análise (vento/sismo/onda automáticos) — tabelas sintéticas de
    sap_api.cargas_aplicadas, em N e mm: substituem TODAS as cargas do padrão (inclusive peso próprio, que já está
    no que o SAP2000 aplicou)."""
    rb, rn = T.get("@CARGAS GERADAS - BARRAS", []), T.get("@CARGAS GERADAS - NOS", [])
    for p in {r["LoadPat"] for r in rb + rn}:
        if p in m.padroes:
            m.padroes[p] = Padrao(p, 0.0, gerado=True, tipo=m.padroes[p].tipo)
    for r in rb:
        f = rf(r["Frame"])
        e = dict(zip(("P", "V2", "V3"), m.eixos(f)))[r["Comp"]]
        m.padroes[r["LoadPat"]].barras.append(CargaBarra(f, e, [(float(r["X0"]), float(r["X1"]), float(r["Q0"]), float(r["Q1"]))]))
    for r in rn:
        F = np.array([float(r.get(k, 0.0)) for k in ("F1", "F2", "F3", "M1", "M2", "M3")])
        m.padroes[r["LoadPat"]].nos.append((rj(r["Joint"]), F))

def _geometria_barras(m: ModeloSAP):
    """Nomes e extremidades (arrays nb×3) das barras — calculado uma vez por leitura para _barras_na_borda."""
    nomes = list(m.barras)
    XI = np.array([m.juntas[m.barras[f]["i"]] for f in nomes], float).reshape(-1, 3)
    XJ = np.array([m.juntas[m.barras[f]["j"]] for f in nomes], float).reshape(-1, 3)
    return nomes, XI, XJ


def _barras_na_borda(m: ModeloSAP, pa: np.ndarray, pb: np.ndarray, geo=None):
    """Barras colineares com a borda pa→pb: [(frame, s_ini, s_fim)] em coordenada s ao longo da borda.
    Vetorizado: com 16 mil nós e 1 mil barras a versão laço levava ~11 min por arquivo (P68, 08/dez)."""
    nomes, XI, XJ = geo[:3] if geo is not None else _geometria_barras(m)
    if geo is not None and len(geo) > 3:              # cache por borda (áreas vizinhas e vários padrões repetem bordas)
        ka, kb = tuple(np.round(pa, 3)), tuple(np.round(pb, 3))
        if (kb, ka) in geo[3]:
            res, L = geo[3][(kb, ka)]
            return [(f, L - si, L - sj) for f, si, sj in res], L
        if (ka, kb) not in geo[3]:
            geo[3][(ka, kb)] = _barras_na_borda(m, pa, pb, geo[:3])
        return geo[3][(ka, kb)]
    L = float(np.linalg.norm(pb - pa))
    u = (pb - pa) / L
    tol = 1e-3 * max(L, 1)
    di = np.linalg.norm(np.cross(XI - pa, u), axis=1)
    dj = np.linalg.norm(np.cross(XJ - pa, u), axis=1)
    si, sj = (XI - pa) @ u, (XJ - pa) @ u
    ok = (di <= tol) & (dj <= tol) & (np.maximum(si, sj) > 1e-6) & (np.minimum(si, sj) < L - 1e-6)
    return [(nomes[k], float(si[k]), float(sj[k])) for k in np.flatnonzero(ok)], L


def eixos_area(cantos: list, angulo: float = 0.0):
    """Eixos locais 1, 2, 3 de uma área do SAP2000: 3 normal (regra da mão direita na ordem dos nós); 2 com
    componente +Z (área horizontal: 2 = +Y); 1 = 2 × 3; girados de `angulo` graus em torno de 3."""
    P = np.array(cantos, float)
    n = np.zeros(3)
    for k in range(len(P)):
        n += np.cross(P[k], P[(k + 1) % len(P)])
    e3 = n / np.linalg.norm(n)
    if abs(e3[2]) > 1 - 1e-3:
        e2 = np.array([0, 1.0, 0])
    else:
        z = np.array([0, 0, 1.0])
        e2 = z - (z @ e3) * e3
        e2 /= np.linalg.norm(e2)
    e1 = np.cross(e2, e3)
    a = math.radians(angulo)
    if a:
        e1, e2 = math.cos(a) * e1 + math.sin(a) * e2, -math.sin(a) * e1 + math.cos(a) * e2
    return e1, e2, e3


def _aplicar_borda(m, pad, dirg, pa, pb, perfil, nos_canto, modo, aviso, geo=None):
    """perfil = [(s0, s1, q0, q1)] força/comprimento ao longo da borda pa→pb → cargas nas barras da borda; borda sem
    barra: resultante para os nós dos cantos (modo 'canto')."""
    fr, L = _barras_na_borda(m, pa, pb, geo)
    if not fr:
        tot = sum((q0 + q1) / 2 * (s1 - s0) for s0, s1, q0, q1 in perfil)
        mom = sum((s1 - s0) * (q0 * (2 * s0 + s1) + q1 * (s0 + 2 * s1)) / 6 for s0, s1, q0, q1 in perfil)
        if abs(tot) < 1e-12:
            return
        xb = mom / tot if L > 0 else 0.0
        for j, peso in ((nos_canto[0], 1 - xb / L), (nos_canto[1], xb / L)):
            pad.nos.append((j, np.r_[dirg * tot * peso, 0, 0, 0]))
        aviso("carga de área em borda sem barra foi para os nós dos cantos")
        return
    for f, si, sj in fr:
        lo, hi = sorted((si, sj))
        trechos = []
        for s0, s1, q0, q1 in perfil:
            a, b = max(lo, s0), min(hi, s1)
            if b <= a + 1e-9:
                continue
            q = lambda s: q0 + (q1 - q0) * (s - s0) / (s1 - s0) if s1 > s0 else q0   # noqa: E731
            da, db = abs(a - si), abs(b - si)
            trechos.append((min(da, db), max(da, db), q(a) if da <= db else q(b), q(b) if da <= db else q(a)))
        if trechos:
            pad.barras.append(CargaBarra(f, dirg, trechos))


def _um_sentido(cantos, e1, e2, w):
    """One way: faixas paralelas ao eixo 1; metade da carga de cada faixa vai para cada borda onde a faixa termina.
    Devolve {k_borda: [(s0, s1, q0, q1)]} — exato (linear por partes) para polígono convexo."""
    P = np.array(cantos, float)
    n = len(P)
    u, v = P @ e1, P @ e2
    cortes = sorted(set(np.round(v, 9)))
    perfis = {k: [] for k in range(n)}
    for t0, t1 in zip(cortes[:-1], cortes[1:]):
        if t1 - t0 < 1e-9:
            continue
        tm = (t0 + t1) / 2
        cruz = []
        for k in range(n):
            va, vb = v[k], v[(k + 1) % n]
            if min(va, vb) - 1e-12 <= tm <= max(va, vb) + 1e-12 and abs(vb - va) > 1e-12:
                cruz.append(k)
        if len(cruz) < 2:
            continue

        def ponto(k, t):
            va, vb = v[k], v[(k + 1) % n]
            r = (t - va) / (vb - va)
            return u[k] + r * (u[(k + 1) % n] - u[k]), r

        lado = sorted(cruz, key=lambda k: ponto(k, tm)[0])
        k_in, k_out = lado[0], lado[-1]
        for k in (k_in, k_out):
            Lk = float(np.linalg.norm(P[(k + 1) % n] - P[k]))
            dv_ds = abs(v[(k + 1) % n] - v[k]) / Lk
            vals = []
            for t in (t0, t1):
                larg = ponto(k_out, t)[0] - ponto(k_in, t)[0]
                vals.append((ponto(k, t)[1] * Lk, w * larg / 2 * dv_ds))
            (sa, qa), (sb, qb) = sorted(vals)
            perfis[k].append((sa, sb, qa, qb))
    return perfis


def _dois_sentidos_retangulo(cantos, w):
    lados = [np.linalg.norm(cantos[(k + 1) % 4] - cantos[k]) for k in range(4)]
    h = min(lados) / 2                         # linhas de ruptura a 45°
    perfis = {}
    for k in range(4):
        L = lados[k]
        pts = sorted({0.0, min(h, L / 2), max(L - h, L / 2), L})
        q = lambda s, L=L: w * min(s, L - s, h)     # noqa: E731
        perfis[k] = [(a, b, q(a), q(b)) for a, b in zip(pts[:-1], pts[1:]) if b > a]
    return perfis


def _retangulo(cantos) -> bool:
    if len(cantos) != 4:
        return False
    lados = [np.linalg.norm(cantos[(k + 1) % 4] - cantos[k]) for k in range(4)]
    d1, d2 = np.linalg.norm(cantos[2] - cantos[0]), np.linalg.norm(cantos[3] - cantos[1])
    return abs(lados[0] - lados[2]) < 1e-3 * lados[0] and abs(lados[1] - lados[3]) < 1e-3 * lados[1] and \
        abs(d1 - d2) < 1e-3 * d1


def _cargas_de_area(m: ModeloSAP, T: dict, modo: str, rj=None, f_area: float = 1.0, aviso=lambda t: None,
                    fL: float = 1.0):
    rj = rj or (lambda x: int(float(x)))
    areas = {}
    for r in T.get("CONNECTIVITY - AREA", []):
        n = int(r.get("NumJoints", 4))
        areas[str(r["Area"])] = [rj(r[f"Joint{k}"]) for k in range(1, n + 1) if f"Joint{k}" in r]
    ang = {str(r["Area"]): float(r.get("Angle", 0.0) or 0.0) for r in T.get("AREA LOCAL AXES ASSIGNMENTS 1 - TYPICAL", [])}
    regs = [(r, r.get("DistType", "Two way")) for r in T.get("AREA LOADS - UNIFORM TO FRAME", [])]
    if T.get("AREA LOADS - UNIFORM"):
        aviso("carga uniforme em área-casca (sem barra para receber) distribuída às barras das bordas em duas direções")
        regs += [(r, "Two way") for r in T["AREA LOADS - UNIFORM"]]
    # peso próprio das áreas com seção (Shell/Plate/Membrane): γ·t·WMod por padrão com SelfWtMult, em duas direções
    secs = {str(r["Section"]): r for r in T.get("AREA SECTION PROPERTIES", []) if str(r.get("Section", "")) != "None"}
    com_secao = [r for r in T.get("AREA SECTION ASSIGNMENTS", []) if str(r.get("Section")) in secs]
    if com_secao:
        aviso(f"{len(com_secao)} área(s) com seção de casca/membrana: entram só como peso (distribuído às barras das "
              f"bordas); a rigidez da chapa não entra na análise")
    for r in T.get("AREA SECTION ASSIGNMENTS", []):
        sec = secs.get(str(r.get("Section")))
        if not sec or str(r["Area"]) not in areas:
            continue
        mat = m.materiais.get(str(r.get("MatProp")) if str(r.get("MatProp", "Default")) != "Default" else str(sec.get("Material")))
        t = float(sec.get("Thickness", 0.0) or 0.0) * fL
        q = (mat or {}).get("gama", 0.0) * t * float(sec.get("WMod", 1.0) or 1.0)
        for pad in m.padroes.values():
            if pad.peso_proprio and q:
                regs.append(({"Area": r["Area"], "LoadPat": pad.nome, "Dir": "Gravity", "UnifLoad": q * pad.peso_proprio,
                              "_convertida": True}, "Two way"))
    geo = (*_geometria_barras(m), {}) if regs else None
    for r, tipo in regs:
        if r.get("Type", "Force") not in ("Force", None) or "UnifLoad" not in r:
            continue
        nos = areas.get(str(r["Area"]))
        if not nos:
            continue
        cantos = [m.juntas[j] for j in nos]
        w = float(r["UnifLoad"]) * (1.0 if r.get("_convertida") else f_area)
        nome = str(r.get("Dir", "Gravity"))
        e1, e2, e3 = eixos_area(cantos, ang.get(str(r["Area"]), 0.0))
        if nome in DIRECOES:
            dirg = DIRECOES[nome]
        elif nome in ("1", "2", "3"):
            dirg = {"1": e1, "2": e2, "3": e3}[nome]
        else:
            proj = {"Grav Proj": GRAVIDADE, "X Proj": DIRECOES["X"], "Y Proj": DIRECOES["Y"], "Z Proj": DIRECOES["Z"]}
            if nome not in proj:
                aviso(f"carga de área na direção '{nome}' ignorada")
                continue
            dirg = proj[nome]
            w *= abs(e3 @ dirg)                       # por área projetada → por área real
        pad = m.padroes[r["LoadPat"]]
        if tipo == "One way":
            perfis = _um_sentido(cantos, e1, e2, w)
        elif _retangulo(cantos):
            perfis = _dois_sentidos_retangulo(np.array(cantos), w)
        else:
            aviso("carga de área Two way em área não retangular aproximada por metade em cada direção local")
            p1, p2 = _um_sentido(cantos, e1, e2, w / 2), _um_sentido(cantos, e2, e1, w / 2)
            perfis = {k: p1[k] + p2[k] for k in p1}
        for k, perfil in perfis.items():
            if perfil:
                pa, pb = cantos[k], cantos[(k + 1) % len(cantos)]
                _aplicar_borda(m, pad, dirg, pa, pb, perfil, (nos[k], nos[(k + 1) % len(nos)]), modo, aviso, geo)


# ---------------------------------------------------------------- montagem do modelo do MASTAN2

def _areas_nativas(m: ModeloSAP, T: dict, rj, fF: float = 1.0, fL: float = 1.0) -> None:
    """Áreas gravadas por escrever_s2k: seções (tipo do programa), conectividade, seção de cada área e cargas."""
    for r in T.get("OPENSEES INTERFACE - SECOES DE AREA", []):
        mat = str(r.get("Material", "-"))
        m.secoes_area[str(r["Secao"])] = AR.secao_area_padrao(str(r["Tipo"]), "" if mat == "-" else mat,
                                                              float(r.get("Espessura", 0.0) or 0.0) * fL,
                                                              str(r.get("Distribuicao", "Two way")))
    secao = {}
    for r in T.get("OPENSEES INTERFACE - AREAS", []):
        if str(r["Area"]) == "_malha":
            m.malha_area = float(r["Secao"]) * fL
        else:
            secao[str(r["Area"])] = str(r["Secao"])
    ra = {}
    for r in T.get("CONNECTIVITY - AREA", []):
        n = int(float(r.get("NumJoints", 4)))
        nome = str(r["Area"])
        try:
            k = int(float(nome))
        except ValueError:
            k = max(m.areas, default=0) + 1
            m.rotulos.setdefault("areas", {})[k] = nome
        ra[nome] = k
        m.areas[k] = {"nos": [rj(r[f"Joint{i}"]) for i in range(1, n + 1)], "secao": secao.get(nome, "")}
    for tab in ("AREA LOADS - UNIFORM TO FRAME", "AREA LOADS - UNIFORM"):
        for r in T.get(tab, []):
            k = ra.get(str(r["Area"]))
            if k is None or r["LoadPat"] not in m.padroes:
                continue
            d = str(r.get("Dir", "Gravity"))
            v = GRAVIDADE if d == "Gravity" else DIRECOES.get(d)
            if v is None:
                continue
            m.padroes[r["LoadPat"]].areas.append(AR.CargaArea(k, np.array(v, float), float(r["UnifLoad"]) * fF / fL ** 2))


def _tipo_area(m: ModeloSAP, a: dict) -> str:
    return (m.secoes_area.get(a.get("secao")) or {}).get("tipo", "carga")


def _cargas_area_analise(m: ModeloSAP, casos, cargas_barra: dict, nodais: dict, peso_padrao) -> dict:
    """Cargas de área da combinação: áreas sem rigidez (carga, diafragma, corpo) → barras das bordas (uma ou duas
    direções, como o "Uniform to Frame" do SAP2000); áreas de casca → {área: vetor N/mm²} (vão aos nós da malha),
    com o peso próprio γ·t da casca nos padrões com peso próprio."""
    casca: dict = {}
    if not m.areas:
        return casca
    geo = None
    for caso, fc in casos:
        p = peso_padrao(caso)
        for ca in getattr(p, "areas", []):
            a = m.areas.get(ca.area)
            if a is None:
                continue
            tipo = _tipo_area(m, a)
            w = np.asarray(ca.direcao, float) * ca.q * fc
            if tipo in AR.COM_RIGIDEZ:
                casca[ca.area] = casca.get(ca.area, np.zeros(3)) + w
                continue
            if geo is None:
                geo = (*_geometria_barras(m), {})
            P = AR.cantos(m, ca.area)
            _, e1, e2, e3 = AR.plano(P)
            q = float(np.linalg.norm(w))
            if q < 1e-15:
                continue
            dirg = w / q
            if (m.secoes_area.get(a["secao"]) or {}).get("distribuicao", "Two way") == "One way":
                perfis = _um_sentido(list(P), e1, e2, q)
            elif _retangulo(list(P)):
                perfis = _dois_sentidos_retangulo(np.array(P), q)
            else:
                p1, p2 = _um_sentido(list(P), e1, e2, q / 2), _um_sentido(list(P), e2, e1, q / 2)
                perfis = {k: p1[k] + p2[k] for k in p1}
            tmp = Padrao("_area")
            nos = a["nos"]
            for k, perfil in perfis.items():
                if perfil:
                    _aplicar_borda(m, tmp, dirg, P[k], P[(k + 1) % len(P)], perfil, (nos[k], nos[(k + 1) % len(nos)]),
                                   "canto", lambda t: None, geo)
            for cb in tmp.barras:
                cargas_barra.setdefault(cb.barra, []).append((cb.direcao, cb.trechos))
            for j, F in tmp.nos:
                nodais[j] = nodais.get(j, np.zeros(6)) + F
        if p.peso_proprio:
            for k, a in m.areas.items():
                s = m.secoes_area.get(a["secao"]) or {}
                if s.get("tipo") in AR.COM_RIGIDEZ:
                    gama = m.materiais.get(s.get("Material"), {}).get("gama", 0.0)
                    w = GRAVIDADE * gama * float(s["espessura"]) * p.peso_proprio * fc
                    casca[k] = casca.get(k, np.zeros(3)) + w
    return casca


def _areas_na_malha(m: ModeloSAP, mod: Modelo, mapa: dict, novo_no, mat_id: dict, cargas_casca: dict,
                    tamanho: float) -> None:
    """Cascas → malha de elementos de 4 nós (mod.cascas); diafragma/corpo → equações (mod.restricoes_lin).
    Nós da malha que coincidem com nós já criados (cantos, cortes das barras) são reaproveitados."""
    mod.cascas, mod.restricoes_lin = [], []
    mapa["cascas"] = {}
    if not m.areas:
        return
    por_pos = {}
    for n in mod.nos:
        por_pos[tuple(np.round([n.x, n.y, n.z], 3))] = n.id

    def no_em(p_sap):
        pm = SAP_PARA_MASTAN @ p_sap
        k = tuple(np.round(pm, 3))
        if k not in por_pos:
            por_pos[k] = novo_no(p_sap)
        return por_pos[k]
    inativos = set(mapa.get("inativos", []))
    tam = float(getattr(m, "malha_area", 0) or tamanho)
    for k, a in sorted(m.areas.items()):
        s = m.secoes_area.get(a["secao"]) or {}
        tipo = s.get("tipo", "carga")
        P = AR.cantos(m, k)
        if tipo in AR.RESTRICAO:
            nos = [mapa["juntas"][j] for j in a["nos"] if j not in inativos]
            nos = list(dict.fromkeys(nos))
            if len(nos) >= 2:
                pts = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in nos])
                mod.restricoes_lin.append((nos, AR.equacoes(pts, tipo)))
            continue
        if tipo not in AR.COM_RIGIDEZ:
            continue
        mt = m.materiais[s["Material"]]
        pts, elem = AR.malha(P, tam)
        ids = []
        for p in pts:
            canto = next((i for i, c in enumerate(P) if np.linalg.norm(p - c) < 1e-6), None)
            ids.append(mapa["juntas"][a["nos"][canto]] if canto is not None else no_em(p))
        F = AR.nodais_uniforme(pts, elem, cargas_casca.get(k, np.zeros(3))) if k in cargas_casca else None
        if F is not None:
            for i, f3 in enumerate(F):
                n = mod.no(ids[i])
                fm = SAP_PARA_MASTAN @ f3
                n.carga = tuple(np.add(n.carga, [fm[0], fm[1], fm[2], 0.0, 0.0, 0.0]))
        lista = []
        for e in elem:
            mod.cascas.append({"nos": [ids[i] for i in e], "E": mt["E"], "nu": mt["nu"], "t": float(s["espessura"]),
                               "tipo": tipo, "area": k})
            lista.append(len(mod.cascas) - 1)
        mapa["cascas"][k] = lista


def montar_mastan(m: ModeloSAP, combo: str, trecho_max: float = 500.0, dam: bool = False,
                  rigido_fator: float = 30.0, transladar: bool = True) -> tuple[Modelo, dict]:
    """Modelo do MASTAN2 (coordenadas MASTAN2) para uma combinação. Retorna (modelo, mapa) — mapa liga juntas/barras do
    SAP aos nós/elementos do MASTAN2."""
    casos = expandir(m, combo)
    mod = Modelo(titulo=f"{Path(m.arquivo).stem} — {combo}", unidades="N, mm")
    mapa = {"juntas": {}, "barras": {}, "ligacoes_rigidas": []}

    # materiais
    nomes_mat = list(m.materiais)
    for k, nm in enumerate(nomes_mat, start=1):
        d = m.materiais[nm]
        E, nu = d["E"], d["nu"]
        if dam:
            G = E / (2 * (1 + nu))
            E = 0.8 * E
            nu = E / (2 * G) - 1
        mod.materiais.append(Material(k, nm + (" (DAM)" if dam else ""), E, nu, d.get("Fy", 0.0), d.get("gama", 0.0)))
    mat_id = {nm: k for k, nm in enumerate(nomes_mat, start=1)}

    # seções
    sec_id = {}

    def secao_de(nm: str, mb: dict | None = None) -> int:
        """Seção do MASTAN2 com os modificadores da seção × os da barra (uma por combinação diferente)."""
        s = m.secoes[nm]
        md = {k: float(s.get(k, 1.0) or 1.0) * (mb or {}).get(k, 1.0) for k in MODS}
        chave = (nm, tuple(round(md[k], 9) for k in MODS))
        if chave not in sec_id:
            A, I33, I22, J = s["Area"] * md["AMod"], s["I33"] * md["I3Mod"], s["I22"] * md["I2Mod"],                 s["TorsConst"] * md["JMod"]
            th = angulo_principal(s)
            if th:                                 # cantoneira etc.: flexão nos eixos principais (o SAP2000 usa I23)
                c, sn, I23 = math.cos(th), math.sin(th), float(s.get("I23", 0.0) or 0.0) * md["I3Mod"] ** 0.5 * md["I2Mod"] ** 0.5
                I33, I22 = (c * c * I33 + sn * sn * I22 + 2 * c * sn * I23, sn * sn * I33 + c * c * I22 - 2 * c * sn * I23)
            d, tf = s.get("t3", 0.0), s.get("tf", 0.0)
            cw = I22 * (d - tf) ** 2 / 4 if s.get("Shape") == "I/Wide Flange" else 0.0
            as2, as3 = s.get("AS2") or np.inf, s.get("AS3") or np.inf
            mod.secoes.append(Secao(len(mod.secoes) + 1, nm if chave[1] == (1.0,) * len(MODS) else f"{nm} (mod.)",
                                    A, I33, I22, J, cw, s.get("Z33", 0.0), s.get("Z22", 0.0),
                                    as2 * md["A2Mod"], as3 * md["A3Mod"]))
            sec_id[chave] = len(mod.secoes)
        return sec_id[chave]

    for nm in m.secoes:
        secao_de(nm)
    maior = max(mod.secoes, key=lambda s: s.Izz, default=Secao(0, "_", 1.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0))  # só cascas
    mod.secoes.append(Secao(len(mod.secoes) + 1, "RIGIDO", maior.A * rigido_fator, maior.Izz * rigido_fator,
                            maior.Izz * rigido_fator, maior.Izz * rigido_fator, 0.0,
                            maior.Zzz * rigido_fator, maior.Zzz * rigido_fator))   # Z grande: nunca plastifica
    sec_rigida = len(mod.secoes)
    # links com comprimento: bem mais rígidos que o trecho rígido de barra (o SAP2000 trata o link rígido como
    # vínculo perfeito; com 30× a maior barra a torção do link ainda girava 2 % — teste de simulação, 09/dez)
    f_link = rigido_fator * LINK_FATOR
    mod.secoes.append(Secao(len(mod.secoes) + 1, "RIGIDO_LINK", maior.A * f_link, maior.Izz * f_link,
                            maior.Izz * f_link, maior.Izz * f_link, 0.0, maior.Zzz * f_link, maior.Zzz * f_link))
    sec_link = len(mod.secoes)

    def novo_no(p_sap: np.ndarray) -> int:
        x, y, z = SAP_PARA_MASTAN @ p_sap
        mod.nos.append(No(len(mod.nos) + 1, float(x), float(y), float(z)))
        return len(mod.nos)

    internos = nos_no_meio(m)
    ligados = {b[k] for b in m.barras.values() for k in ("i", "j")} | {j for v in internos.values() for _, j in v}
    links_barra, links_vinc, unir, mapa["avisos"] = _links_para_analise(m)
    ligados |= {m.links[k][c] for k, _ in links_barra + links_vinc for c in ("i", "j")}
    ligados |= {j for par in unir for j in par}
    ligados |= {j for a in m.areas.values() if _tipo_area(m, a) in AR.COM_RIGIDEZ for j in a["nos"]}
    rep = {j: j for j in m.juntas}                   # link rígido de comprimento nulo: os dois nós viram um só

    def raiz(j):
        while rep[j] != j:
            rep[j] = rep[rep[j]]
            j = rep[j]
        return j
    for a, c in unir:
        ra, rc = raiz(a), raiz(c)
        if ra != rc:
            rep[max(ra, rc)] = min(ra, rc)
    grupo: dict[int, list] = {}
    for j in m.juntas:
        grupo.setdefault(raiz(j), []).append(j)
    criado = {}
    for j, p in m.juntas.items():
        r0 = raiz(j)
        if r0 in criado:
            mapa["juntas"][j] = criado[r0]
            continue
        criado[r0] = mapa["juntas"][j] = novo_no(p)
        rs = [m.restricoes[x] for x in grupo[r0] if m.restricoes.get(x)]
        if rs:  # GDL SAP (U1 U2 U3 R1 R2 R3) → MASTAN (X, Y=Zs, Z=−Ys)
            r = tuple(any(t[g] for t in rs) for g in range(6))
            mod.nos[-1].restricao = (r[0], r[2], r[1], r[3], r[5], r[4])
        if not any(x in ligados for x in grupo[r0]):   # nó sem barra (canto de área, ponto solto): inativo
            mod.nos[-1].restricao = (True,) * 6
    mapa["inativos"] = sorted(j for j in m.juntas if not any(x in ligados for x in grupo[raiz(j)]))
    for k, gdl in links_vinc:                        # link de comprimento nulo que não prende tudo: GDL iguais
        lk = m.links[k]
        mod.vinculos.append((mapa["juntas"][lk["i"]], mapa["juntas"][lk["j"]], gdl))

    # cargas por barra e nodais, já multiplicadas pelos fatores da combinação
    cargas_barra: dict[int, list] = {}
    pontuais: dict[int, list] = {}
    nodais: dict[int, np.ndarray] = {}
    recalques: dict[int, np.ndarray] = {}
    deformacoes: dict[int, float] = {}
    peso = 0.0
    for caso, fc in casos:
        p = padrao(m, caso)
        peso += fc * p.peso_proprio
        for j, F in p.nos:
            nodais[j] = nodais.get(j, np.zeros(6)) + fc * F
        for cb in p.barras:
            cargas_barra.setdefault(cb.barra, []).append((fc * cb.direcao, cb.trechos))
        for cp in getattr(p, "pontos", []):
            pontuais.setdefault(cp.barra, []).append((cp.dist, fc * cp.P * cp.direcao))
        for j, U in getattr(p, "recalques", []):
            recalques[j] = recalques.get(j, np.zeros(6)) + fc * U
        for f, e in getattr(p, "deformacoes", []):
            deformacoes[f] = deformacoes.get(f, 0.0) + fc * e
    cargas_casca = _cargas_area_analise(m, casos, cargas_barra, nodais, peso_padrao=lambda c: padrao(m, c))
    for f, b in m.barras.items():
        if peso:
            s, mt = m.secoes[b["secao"]], m.materiais[m.secoes[b["secao"]]["Material"]]
            L = np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]])
            wm = float(s.get("WMod", 1.0) or 1.0) * b.get("mod", {}).get("WMod", 1.0)
            q = mt["gama"] * s["Area"] * wm
            cargas_barra.setdefault(f, []).append((peso * GRAVIDADE, [(0.0, L, q, q)]))
    perdida = np.zeros(3)
    for j, F in nodais.items():
        if j not in ligados:      # carga em nó inativo: o SAP2000 também não a aplica
            perdida += F[:3]
            continue
        n = mod.no(mapa["juntas"][j])
        Fx, Fy, Fz, Mx, My, Mz = F
        n.carga = (Fx, Fz, -Fy, Mx, Mz, -My)
    for j, U in recalques.items():                 # deslocamento imposto no apoio (eixos MASTAN2)
        n = mod.no(mapa["juntas"][j])
        n.recalque = (U[0], U[2], -U[1], U[3], U[5], -U[4])
    mapa["recalques"] = len(recalques)

    # barras
    for f, b in m.barras.items():
        s = m.secoes[b["secao"]]
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = float(np.linalg.norm(xj - xi))
        e1 = (xj - xi) / L
        e2 = m.local2(f)
        card = _offset_cardinal(b["cardinal"], s, e2, np.cross(e1, e2))
        oi, oj = deslocamentos_no(m, f)
        di, dj = card + oi, card + oj
        tem_desloc = np.linalg.norm(di) > 0 or np.linalg.norm(dj) > 0
        ni_j, nj_j = mapa["juntas"][b["i"]], mapa["juntas"][b["j"]]
        if tem_desloc:
            ni, nj = novo_no(xi + di), novo_no(xj + dj)
            for a, c in ((ni_j, ni), (nj_j, nj)):
                mod.barras.append(Barra(len(mod.barras) + 1, a, c, sec_rigida, mat_id[s["Material"]]))
                mapa["ligacoes_rigidas"].append(len(mod.barras))
        else:
            ni, nj = ni_j, nj_j
        # pontos de corte: grade regular + quebras de carga
        cortes = {0.0, L}
        nseg = max(1, math.ceil(L / trecho_max))
        cortes |= {L * k / nseg for k in range(1, nseg)}
        for _, tr in cargas_barra.get(f, []):
            for a, c, _, _ in tr:
                cortes |= {a, c}
        for x, _ in pontuais.get(f, []):
            cortes.add(min(max(float(x), 0.0), L))
        meio = internos.get(f, [])
        for x, _ in meio:                          # malha automática nos nós intermediários (AtJoints)
            cortes = {c for c in cortes if abs(c - x) > 1e-3} | {x}
        cortes = sorted(c for c in cortes if -1e-9 <= c <= L + 1e-9)
        cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] > 1e-6]
        no_meio = {x: j for x, j in meio}
        nos_b = [ni]
        for c in cortes[1:-1]:
            j = no_meio.get(c)
            if j is not None and not tem_desloc:
                nos_b.append(mapa["juntas"][j])            # o nó do SAP2000 que está sobre a barra
                continue
            nos_b.append(novo_no(xi + di + (xj + dj - xi - di) * (c / L)))
            if j is not None:                              # com ponto de inserção: barra rígida até o eixo
                mod.barras.append(Barra(len(mod.barras) + 1, mapa["juntas"][j], nos_b[-1], sec_rigida,
                                        mat_id[s["Material"]]))
                mapa["ligacoes_rigidas"].append(len(mod.barras))
        nos_b.append(nj)
        # eixos locais do MASTAN2 para β
        xm = SAP_PARA_MASTAN @ e1
        from .solver import eixos_locais
        R0 = eixos_locais(np.zeros(3), xm, 0.0)
        y_alvo = SAP_PARA_MASTAN @ e2
        beta = math.atan2(y_alvo @ R0[2], y_alvo @ R0[1])
        theta = angulo_principal(s)
        beta += theta                              # y' do elemento = eixo principal (2 girado de θ em torno de 1)
        ids = []
        for k in range(len(cortes) - 1):
            a, c = cortes[k], cortes[k + 1]
            q = np.zeros(3)
            for dvec, tr in cargas_barra.get(f, []):
                q += dvec * _media_trapezios(tr, a, c)
            R = eixos_locais(np.zeros(3), xm, beta)
            wloc = R @ (SAP_PARA_MASTAN @ q)
            lig_i = _ligacao(b["rel_i"]) if k == 0 else Ligacao()
            lig_j = _ligacao(b["rel_j"]) if k == len(cortes) - 2 else Ligacao()
            mod.barras.append(Barra(len(mod.barras) + 1, nos_b[k], nos_b[k + 1], secao_de(b["secao"], b.get("mod")),
                                    mat_id[s["Material"]], beta=beta, lig_i=lig_i, lig_j=lig_j,
                                    carga_unif=tuple(float(v) for v in wloc),
                                    temperatura=(deformacoes.get(f, 0.0), 0.0, 0.0, 1.0) if deformacoes.get(f) else
                                    (0.0, 0.0, 0.0, 0.0)))
            ids.append(len(mod.barras))
        mapa["barras"][f] = {"elementos": ids, "estacoes": cortes, "theta": theta}
        for x, F in pontuais.get(f, []):           # força pontual → nó do corte (eixos MASTAN2)
            k = int(np.argmin([abs(c - x) for c in cortes]))
            n = mod.no(nos_b[k])
            Fm = SAP_PARA_MASTAN @ F
            n.carga = tuple(np.add(n.carga, [Fm[0], Fm[1], Fm[2], 0.0, 0.0, 0.0]))
    # links com comprimento: barra rígida entre os dois nós; rotação livre (R2/R3) = rótula na ponta J
    mapa["links"] = {}
    from .solver import eixos_locais
    for k, g in links_barra:
        lk = m.links[k]
        e1, e2, _ = m.eixos_link(k)
        xm = SAP_PARA_MASTAN @ e1
        R0 = eixos_locais(np.zeros(3), xm, 0.0)
        y_alvo = SAP_PARA_MASTAN @ e2
        beta = math.atan2(y_alvo @ R0[2], y_alvo @ R0[1])
        lig_j = Ligacao(kz=np.inf if g[5] else 0.0, ky=np.inf if g[4] else 0.0)
        mod.barras.append(Barra(len(mod.barras) + 1, mapa["juntas"][lk["i"]], mapa["juntas"][lk["j"]], sec_link, 1,
                                beta=beta, lig_j=lig_j))
        mapa["links"][k] = len(mod.barras)
    _areas_na_malha(m, mod, mapa, novo_no, mat_id, cargas_casca, trecho_max)
    # Translada para perto da origem (canto mínimo → 0): o MASTAN2 enquadra a vista isométrica incluindo a origem
    # global (onde desenha o triedro) — com coordenadas de planta (X 18 m, EL 36 m) o modelo saía minúsculo nos
    # prints (03/dez). Não muda a análise; coordenada MASTAN2 + mapa["origem"] = coordenada original.
    o = np.zeros(3)
    if transladar and mod.nos:
        o = np.min([[n.x, n.y, n.z] for n in mod.nos], axis=0)
        for n in mod.nos:
            n.x, n.y, n.z = n.x - o[0], n.y - o[1], n.z - o[2]
    mapa["origem"] = o.tolist()
    mapa["carga_perdida"] = perdida.tolist()
    return mod, mapa


# GDL do link de comprimento nulo (eixos locais padrão do SAP2000: 1 = +Z, 2 = +X, 3 = +Y) → GDL MASTAN2
# (X, Y = Z do SAP, Z = −Y do SAP; RX, RY = RZ do SAP, RZ = −RY do SAP)
_GDL_NULO_MASTAN = (1, 0, 2, 4, 3, 5)


def _links_para_analise(m: ModeloSAP):
    """Links → (com comprimento [(nº, 6 bool)], comprimento nulo parcial [(nº, 6 bool MASTAN2)], pares a unir,
    avisos). Ligado = fixo ou com rigidez (o solver não tem mola: rigidez finita vira rígida)."""
    barra, vinc, unir, avisos = [], [], [], []

    def aviso(t):
        if t not in avisos:
            avisos.append(t)
    for k, lk in sorted(m.links.items()):
        if lk["i"] not in m.juntas or lk["j"] not in m.juntas:
            continue
        pr = m.props_link.get(lk.get("prop")) or {"tipo": "Linear", "gdl": [True] * 6}
        nome = m.nome_link(k)
        if any(v is not None and v is not True for v in pr["gdl"]):
            aviso(f"link {nome} ({lk.get('prop')}): rigidez finita tratada como rígida (o solver não tem mola)")
        if pr.get("tipo") == "Gap":
            aviso(f"link {nome} ({lk.get('prop')}): gap tratado como fechado (link linear)")
        g = [v is not None for v in pr["gdl"]]
        if not any(g):
            aviso(f"link {nome}: nenhum grau de liberdade ligado — ignorado")
            continue
        L = float(np.linalg.norm(m.juntas[lk["j"]] - m.juntas[lk["i"]]))
        if L < LINK_NULO:
            if all(g):
                unir.append((lk["i"], lk["j"]))
                continue
            if lk.get("ang") and (len(set(g[:3])) > 1 or len(set(g[3:])) > 1):
                aviso(f"link {nome}: ângulo dos eixos locais ignorado no link de comprimento nulo")
            vm = [False] * 6
            for gs, gm in enumerate(_GDL_NULO_MASTAN):
                vm[gm] = g[gs]
            vinc.append((k, tuple(vm)))
        else:
            if not all(g[:4]):
                aviso(f"link {nome}: translação/torção livre num link com comprimento não é representada — "
                      "tratado como fixo (só R2/R3 livres viram rótula)")
            barra.append((k, g))
    return barra, vinc, unir, avisos


def nos_no_meio(m: ModeloSAP, tol: float = 1.0) -> dict[int, list[tuple[float, int]]]:
    """Nós que caem no meio de cada barra (a menos de tol mm do eixo) → [(distância ao nó I, nó)]. O SAP2000 divide a
    barra internamente nesses nós (Frame Auto Mesh "AtJoints", padrão nos modelos da equipe) e ela fica ligada a eles."""
    if not m.juntas:
        return {}
    ids = np.array(list(m.juntas))
    P = np.array([m.juntas[j] for j in ids])
    out = {}
    for f, b in m.barras.items():
        if not b.get("malha_nos", True):
            continue
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = float(np.linalg.norm(xj - xi))
        if L <= 2 * tol:
            continue
        u = (xj - xi) / L
        sv = (P - xi) @ u
        dist = np.linalg.norm((P - xi) - np.outer(sv, u), axis=1)
        sel = (dist <= tol) & (sv > tol) & (sv < L - tol)
        if sel.any():
            out[f] = sorted((float(x), int(j)) for x, j in zip(sv[sel], ids[sel]) if j not in (b["i"], b["j"]))
    return out


def _ligacao(rel: tuple) -> Ligacao:
    outros = set(rel) - {"M2I", "M3I", "M2J", "M3J"}
    if outros:
        raise NotImplementedError(f"liberação {outros} não suportada pelo MASTAN2")
    m2 = any(r.startswith("M2") for r in rel)
    m3 = any(r.startswith("M3") for r in rel)
    return Ligacao(kz=0.0 if m3 else np.inf, ky=0.0 if m2 else np.inf)


def angulo_principal(s: dict) -> float:
    """Ângulo (rad) dos eixos principais em relação aos eixos 2-3 da seção (I23 = ∫x2·x3 dA ≠ 0: cantoneira)."""
    I23 = float(s.get("I23", 0.0) or 0.0)
    if abs(I23) < 1e-9 * max(s.get("I33", 0.0), s.get("I22", 0.0), 1e-30):
        return 0.0
    return 0.5 * math.atan2(2 * I23, s["I33"] - s["I22"])


def deslocamentos_no(m: ModeloSAP, f) -> tuple[np.ndarray, np.ndarray]:
    """Joint offsets da barra (vetores globais, extremidades I e J); zero se não houver."""
    o = m.barras[f].get("jt_off")
    if not o:
        return np.zeros(3), np.zeros(3)
    if o["sis"] == "Local":
        E = np.array(m.eixos(f))                   # linhas = eixos 1, 2, 3
        return np.asarray(o["i"]) @ E, np.asarray(o["j"]) @ E
    return np.asarray(o["i"], float), np.asarray(o["j"], float)


def _offset_cardinal(cp: int, s: dict, e2: np.ndarray, e3: np.ndarray) -> np.ndarray:
    """Vetor do nó até o centroide (pontos cardinais do SAP2000; seções duplamente simétricas)."""
    if cp in (10, 11):
        return np.zeros(3)
    d, b = s.get("t3", 0.0), s.get("t2", 0.0)
    v = {1: (-1, -1), 2: (0, -1), 3: (1, -1), 4: (-1, 0), 5: (0, 0), 6: (1, 0), 7: (-1, 1), 8: (0, 1), 9: (1, 1)}[cp]
    # cardinal 8 = topo: o nó está d/2 acima do centroide → centroide = nó − (d/2)·e2
    off = -(v[1] * d / 2) * e2 - (v[0] * b / 2) * (-e3)
    if "CGOffset2" in s or "CGOffset3" in s:
        # o SAP2000 dá a posição do centroide em relação ao centro da caixa envolvente (cantoneira, tê, U…);
        # L76X76X6.4: CGOffset2 = −16,9, CGOffset3 = +16,9 → talão no canto (−2, +3), coerente com I23 > 0
        return off + float(s.get("CGOffset2", 0.0) or 0.0) * e2 + float(s.get("CGOffset3", 0.0) or 0.0) * e3
    if s.get("Shape") == "Channel":
        # pontos cardinais usam a caixa envolvente; o centroide do U fica a x̄ do dorso da alma
        tf, tw = s["tf"], s["tw"]
        a_f, a_w = b * tf, (d - 2 * tf) * tw
        xb = (2 * a_f * b / 2 + a_w * tw / 2) / (2 * a_f + a_w)
        off += SINAL_ABAS_U * (b / 2 - xb) * e3
    return off


def _media_trapezios(trechos, a: float, c: float) -> float:
    """Valor médio em [a, c] da soma de trechos lineares (a, b, qa, qb)."""
    tot = 0.0
    for t0, t1, q0, q1 in trechos:
        lo, hi = max(a, t0), min(c, t1)
        if hi <= lo:
            continue
        qq = lambda s: q0 + (q1 - q0) * (s - t0) / (t1 - t0) if t1 > t0 else q0
        tot += (qq(lo) + qq(hi)) / 2 * (hi - lo)
    return tot / (c - a)
