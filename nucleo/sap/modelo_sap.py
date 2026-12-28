"""Modelo do SAP2000 em memória (ModeloSAP, padrões, cargas) e expansão de combinações."""
from __future__ import annotations
import math
import re
from dataclasses import dataclass, field
import numpy as np
from nucleo.sap.constantes import ACEL, COMPRIMENTO, DIRECOES, FORCA, G_SAP, cruz, eixo2_padrao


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
    curvaturas: list = field(default_factory=list)   # [(barra, a2, a3)] α·gradiente nos eixos 2/3 do SAP2000 (1/mm)
    areas: list = field(default_factory=list)      # [areas.CargaArea] carga uniforme em área (N/mm²)
    temp_areas: list = field(default_factory=list)  # [(área, α·ΔT)] temperatura uniforme na área (erros-35)
    cor: str = ""                                  # cor das setas/da árvore escolhida pelo usuário ('' = paleta)
    grupos: list = field(default_factory=list)     # grupos do painel de cargas (nucleo/carga_grupos.py)
    momentos: list = field(default_factory=list)   # [CargaPonto] momento concentrado na barra (P = N·mm; erros-37)
    momentos_dist: list = field(default_factory=list)   # [MomentoDist] momento distribuído (sap/momento_distribuido)


GDL = ("U1", "U2", "U3", "R1", "R2", "R3")


LINK_NULO = 1e-3


LINK_FATOR = 1000.0             # link com comprimento = barra rigido_fator × LINK_FATOR mais rígida que a maior          # mm: link mais curto que isso = comprimento nulo (dois nós no mesmo lugar)


def gira_180(m, f) -> bool:
    """A barra é um U: eixos 2 e 3 do SAP2000 = −2 e −3 daqui (convenção do OpenFriM, 19/dez)."""
    return (m.secoes.get(m.barras[f].get("secao"), {}) or {}).get("Shape") == "Channel"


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
    titulos_vista: dict = field(default_factory=dict)  # títulos da vista editados (nucleo/titulos_vista.py)
    ocultos_vista: set = field(default_factory=set)   # itens ocultos na vista — olho da árvore (nucleo/visibilidade)
    esboco: dict = field(default_factory=lambda: {"planos": [], "linhas": []})   # nucleo/esboco.py
    origem: dict | None = None                    # documento de onde o modelo saiu (nucleo/origem.py)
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
    atrito: dict = field(default_factory=dict)        # junta → μ: apoio deslizante com atrito (nucleo/atrito.py)
    grupos_fixacao: list = field(default_factory=list)   # grupos do painel Fixação (nucleo/carga_grupos.py)
    chumbadores: dict = field(default_factory=dict)   # junta → chumbador em concreto (nucleo/chumbadores.py)
    sapatas: dict = field(default_factory=dict)       # junta → sapata isolada (nucleo/sapatas.py)
    molas_no: dict = field(default_factory=dict)      # junta → [k U1..R3] N/mm, N·mm/rad globais (nucleo/molas_no.py)
    fadiga: dict = field(default_factory=dict)        # blocos do espectro e categorias (nucleo/fadiga.py)
    tempo: dict = field(default_factory=dict)         # carimbos de criação (nucleo/linha_tempo.py)
    sobrescritas_aco: dict = field(default_factory=dict)   # OVERWRITES - STEEL DESIGN (nucleo/normas/sobrescritas)
    constraints: dict = field(default_factory=dict)   # Body/Diaphragm de terceiros (nucleo/sap/constraints_sap)
    codigo_aco_sap: str = ""    # SteelCode do PROGRAM CONTROL lido (o SAP2000 só lê as sobrescritas desse código)

    def eixos(self, f: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Eixos locais 1, 2, 3 da barra (SAP2000): 2 padrão girado de b["ang"] graus em torno de 1."""
        b = self.barras[f]
        x1 = self.juntas[b["j"]] - self.juntas[b["i"]]
        x1 = x1 / np.linalg.norm(x1)
        e2 = eixo2_padrao(x1)
        e3 = cruz(x1, e2)
        a = math.radians(b.get("ang", 0.0) or 0.0)
        if a:
            e2, e3 = math.cos(a) * e2 + math.sin(a) * e3, -math.sin(a) * e2 + math.cos(a) * e3
        return x1, e2, e3

    def eixos_sap(self, f: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Eixos 1, 2, 3 como o SAP2000 os vê: no U (Channel) o ângulo do SAP2000 é o daqui + 180°
        (nucleo/sap/convencao_insercao), então 2 e 3 trocam de sentido — cargas em eixo local e esforços V2, V3,
        M2, M3 vão/vêm nesses eixos."""
        x1, e2, e3 = self.eixos(f)
        if gira_180(self, f):
            return x1, -e2, -e3
        return x1, e2, e3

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
            e2 = eixo2_padrao(x1)
        e3 = cruz(x1, e2)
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
            ini = cs.get("inicial") if cs.get("tipo") == "NonStatic" else None   # erros-39: continua do inicial
            return _somar(list(cs["cargas"]) + (expandir(m, ini, 1.0, _pilha + (nome,), _memo) if ini else []))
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


def _unidades(T: dict) -> tuple[float, float, str]:
    u = str(((T.get("PROGRAM CONTROL") or [{}])[0]).get("CurrUnits", "N, mm, C"))
    partes = [p.strip().upper() for p in u.split(",")]
    fF = FORCA.get(partes[0], None) if partes else None
    fL = COMPRIMENTO.get(partes[1], None) if len(partes) > 1 else None
    if fF is None or fL is None:
        raise ValueError(f"unidades do arquivo não reconhecidas: '{u}'")
    return fF, fL, u


def _nome_inteiro(n, s: str) -> str:
    """Nome lido como float inteiro sai sem ".0" ("0.0" → "0"); -0.0, notação científica e |n| ≥ 1e15 ficam como
    lidos (str(int(1e300)) seria um texto de 300 dígitos e -0.0 viraria o mesmo nome de 0.0)."""
    if type(n) is float and n.is_integer() and abs(n) < 1e15 and "e" not in s and not s.startswith("-0"):
        return str(int(n))
    return s


class _Rotulos:
    """Nome do SAP2000 (número ou texto) → nº interno; nomes de texto ganham números livres acima dos numéricos.
    Rodada 8 de tempo (23/dez): o nome lido como float (quase todos) é testado sem a expressão regular e lembrado
    pelo próprio valor — 200 mil chamadas na leitura do andaime grande (nós das cargas nodais); o mesmo número."""

    def __init__(self, nomes):
        self.mapa, self.nomes, self._float = {}, {}, {}
        numericos = {}
        textos = [str(n).strip() for n in nomes]
        for n, s in zip(nomes, textos):
            if type(n) is float:                     # str(float): "12.0", "1e+16", "1.5", "-3.0", "nan"…
                if s.endswith(".0") and s[:-2].isdigit() and int(s[:-2]) > 0:   # = a expressão com int(·) > 0
                    numericos[s] = int(s[:-2])
            elif re.fullmatch(r"-?\d+(\.0+)?", s) and int(float(s)) > 0:
                numericos[s] = int(float(s))
        prox = max(numericos.values(), default=0) + 1
        for n, s in zip(nomes, textos):
            if s in self.mapa:
                continue
            if s in numericos:
                self.mapa[s] = numericos[s]
            else:
                self.mapa[s] = prox
                # junta "0" (lida como 0.0) aparecia como "0.0" nas tabelas e no .$2k exportado (23/dez)
                self.nomes[prox] = _nome_inteiro(n, s)
                prox += 1

    def __call__(self, n) -> int:
        rapido = type(n) is float and n != 0           # ±0,0 são a mesma chave de dict mas textos diferentes
        if rapido:
            r = self._float.get(n)
            if r is not None:
                return r
        s = str(n).strip()
        if s not in self.mapa:
            raise KeyError(s)
        if rapido:
            self._float[n] = self.mapa[s]
        return self.mapa[s]
