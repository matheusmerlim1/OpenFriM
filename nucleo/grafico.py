"""Opções do gráfico de resultados (como o "Opções do gráfico" do SOLIDWORKS Simulation): unidade de cada grandeza,
casas decimais, formato, faixa da legenda (automática ou de/até), cores contínuas ou em faixas, tamanho da legenda e
escala da deformada.

Unidades internas da vista: deslocamento em mm, força em kN, momento em kN·m, tensão em MPa.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields

import numpy as np

# fator: valor interno × fator = valor na unidade
UNIDADES = {
    "desloc": {"mm": 1.0, "cm": 0.1, "m": 1e-3, "in": 1 / 25.4},
    "forca": {"N": 1e3, "kN": 1.0, "kgf": 1e3 / 9.80665, "tf": 1 / 9.80665, "lbf": 1e3 / 4.4482216152605,
              "kip": 1 / 4.4482216152605},
    "momento": {"N·mm": 1e6, "N·m": 1e3, "kN·m": 1.0, "kN·cm": 100.0, "kgf·cm": 1e5 / 9.80665,
                "kgf·m": 1e3 / 9.80665, "tf·m": 1 / 9.80665,
                "kip·ft": 1 / (4.4482216152605 * 0.3048), "kip·in": 1 / (4.4482216152605 * 0.0254)},
    "tensao": {"MPa": 1.0, "kPa": 1e3, "kN/m²": 1e3, "kN/cm²": 0.1, "kgf/cm²": 100 / 9.80665, "tf/m²": 1e3 / 9.80665,
               "ksi": 1 / 6.894757293168, "psi": 1e3 / 6.894757293168},
    "comprimento": {"mm": 1.0, "cm": 0.1, "m": 1e-3, "in": 1 / 25.4, "ft": 1 / 304.8},
}
NOME_GRANDEZA = {"desloc": "Deslocamento", "forca": "Força (P, V2, V3)", "momento": "Momento (T, M2, M3)",
                 "tensao": "Tensão", "comprimento": "Comprimento (L, estações, coordenadas)"}
# sistemas prontos (caixa de unidades no canto inferior direito, como o SAP2000); o 1º é o padrão do programa
SISTEMAS = {
    "kN, kN·m, mm, MPa": dict(forca="kN", momento="kN·m", desloc="mm", comprimento="mm", tensao="MPa"),
    "N, mm, MPa": dict(forca="N", momento="N·mm", desloc="mm", comprimento="mm", tensao="MPa"),
    "kN, m": dict(forca="kN", momento="kN·m", desloc="m", comprimento="m", tensao="kN/m²"),
    "kN, cm": dict(forca="kN", momento="kN·cm", desloc="cm", comprimento="cm", tensao="kN/cm²"),
    "kgf, cm": dict(forca="kgf", momento="kgf·cm", desloc="cm", comprimento="cm", tensao="kgf/cm²"),
    "tf, m": dict(forca="tf", momento="tf·m", desloc="cm", comprimento="m", tensao="tf/m²"),
    "kip, in, ksi": dict(forca="kip", momento="kip·in", desloc="in", comprimento="in", tensao="ksi"),
    "kip, ft, ksi": dict(forca="kip", momento="kip·ft", desloc="in", comprimento="ft", tensao="ksi"),
}
LEGENDA = {"Pequena": (0.06, 0.35), "Média": (0.08, 0.5), "Grande": (0.1, 0.7)}   # (largura, altura) da tela
FONTES = ("Arial", "Courier", "Times")          # as do VTK (texto da vista 3D)
MODOS_FAIXA = {"auto": "Automática", "definida": "Definida (de / até)", "limite": "% do limite (fy, flecha…)",
               "fator": "Fator 0 a 1 (÷ limite, SAP)"}
# escala do fator (como a razão do SAP2000: 0; 0,5; 0,7; 0,9; 1,0 — acima de 1 em cor própria)
MARCAS_FATOR = (0.0, 0.5, 0.7, 0.9, 1.0)
COR_ACIMA_FATOR = "magenta"
# mapa de cores da escala (nome na tela → colormap do matplotlib/pyvista)
MAPAS = {"Arco-íris (SOLIDWORKS)": "jet", "Turbo": "turbo", "Viridis": "viridis", "Azul → vermelho": "coolwarm",
         "Calor (amarelo → vermelho)": "YlOrRd", "Plasma": "plasma", "Cinza": "gray_r"}
# deformada (como o SOLIDWORKS Simulation): escala 0 = sem deformação; 1 = escala real
ESCALAS_DEFORMADA = (("Sem deformação", 0.0), ("Escala real (1×)", 1.0), ("2×", 2.0), ("5×", 5.0), ("10×", 10.0),
                     ("20×", 20.0), ("50×", 50.0), ("100×", 100.0), ("200×", 200.0), ("500×", 500.0))
# o que "aplicar a todos" copia (a faixa definida de/até não: cada resultado tem a sua unidade)
CAMPOS_COPIAVEIS = ("modo", "pct", "fonte", "tam_fonte", "cor_texto", "cor_legenda", "mapa", "n_cores", "legenda",
                    "maxmin", "rotulos_fora", "espessura")


@dataclass
class EstiloResultado:
    """Propriedades do gráfico de UM resultado (Deformada, Tensão de von Mises, Esforço M3…): escala de cores e
    texto. modo "limite": a escala vai até pct % do limite da grandeza (fy, flecha admissível, esforço de
    escoamento da seção, razão 1,0)."""
    modo: str = "auto"
    vmin: float = 0.0
    vmax: float = 1.0
    pct: float = 80.0
    fonte: str = "Arial"
    tam_fonte: int = 0                # 0 = o tamanho do painel Exibição
    cor_texto: str = ""               # valores escritos no modelo; "" = a do tema
    cor_legenda: str = ""             # título e números da legenda; "" = a do tema
    mapa: str = "jet"                 # cores da escala (MAPAS)
    n_cores: int = 0
    legenda: str = "Média"
    maxmin: bool = False              # setas no máximo e no mínimo, com o valor (como no SOLIDWORKS Simulation)
    rotulos_fora: bool = False        # valores afastados da estrutura, com linha de chamada até o ponto
    espessura: int = 100              # barra de cores da legenda: % da espessura padrão (mais magra / mais gorda)

    def validar(self):
        if self.modo not in MODOS_FAIXA:
            raise ValueError(f"escala de cores {self.modo!r} inválida")
        if self.modo == "definida" and not self.vmax > self.vmin:
            raise ValueError("a faixa da legenda precisa de máximo > mínimo")
        if not 0 < float(self.pct) <= 1000:
            raise ValueError("porcentagem do limite: maior que 0 e até 1000 %")
        if self.fonte not in FONTES:
            raise ValueError(f"fonte {self.fonte!r}: use {', '.join(FONTES)}")
        if not 0 <= int(self.tam_fonte) <= 72:
            raise ValueError("tamanho do texto: 0 (automático) a 72")
        if self.mapa not in MAPAS.values():
            raise ValueError(f"mapa de cores {self.mapa!r} inválido")
        if self.n_cores and not 2 <= self.n_cores <= 64:
            raise ValueError("faixas de cor: 2 a 64 (ou 0 = contínuo)")
        if not ESPESSURA_MIN <= int(self.espessura) <= ESPESSURA_MAX:
            raise ValueError(f"espessura da barra de cores: {ESPESSURA_MIN} a {ESPESSURA_MAX} %")

    def razao_barra(self) -> float:
        """Fração da largura da legenda ocupada pela barra (VTK BarRatio); 100 % = 0,25 (o padrão de antes)."""
        return min(0.25 * int(self.espessura) / 100.0, 0.85)


ESPESSURA_MIN, ESPESSURA_MAX = 25, 300


@dataclass
class OpcoesGrafico:
    un_desloc: str = "mm"
    un_forca: str = "kN"
    un_momento: str = "kN·m"
    un_tensao: str = "MPa"
    un_comprimento: str = "mm"
    decimais: int = 2
    cientifico: bool = False
    auto: bool = True                 # faixa da legenda pelo mínimo e máximo do resultado
    vmin: float = 0.0                 # faixa definida (na unidade escolhida)
    vmax: float = 1.0
    n_cores: int = 0                  # 0 = contínuo; n = n faixas de cor
    legenda: str = "Média"
    escala_auto: bool = False         # deformada: maior deslocamento ≈ 5 % do tamanho do modelo
    escala: float = 50.0
    estilos: dict = field(default_factory=dict)      # vista → EstiloResultado (dict na gravação)
    flecha_div: float = 250.0         # flecha admissível = L / flecha_div (escala "pelo limite" da deformada)
    flecha_L: float = 0.0             # vão de referência (mm); 0 = barra mais longa do modelo
    espessura: int = 100              # barra de cores da legenda (% do padrão) dos resultados sem estilo próprio

    def estilo(self, vista: str) -> EstiloResultado:
        """Estilo do resultado; sem estilo próprio, o das opções gerais (faixa e cores do diálogo)."""
        e = self.estilos.get(vista)
        if isinstance(e, EstiloResultado):
            return e
        if isinstance(e, dict):
            ok = {f.name for f in fields(EstiloResultado)}
            return EstiloResultado(**{k: v for k, v in e.items() if k in ok})
        return EstiloResultado(modo="auto" if self.auto else "definida", vmin=self.vmin, vmax=self.vmax,
                               n_cores=self.n_cores, legenda=self.legenda, espessura=int(self.espessura))

    def com_estilo(self, vista: str, est: EstiloResultado) -> "OpcoesGrafico":
        from dataclasses import replace as _r
        est.validar()
        d = dict(self.estilos)
        d[vista] = est
        return _r(self, estilos=d)

    def aplicar_a_todos(self, vista: str, vistas) -> "OpcoesGrafico":
        """Copia escala (modo e %), texto e cores do resultado vista para todos os outros (não a faixa de/até)."""
        from dataclasses import replace as _r
        base = self.estilo(vista)
        d = dict(self.estilos)
        d[vista] = base
        for v in vistas:
            if v == vista:
                continue
            e = _r(self.estilo(v), **{k: getattr(base, k) for k in CAMPOS_COPIAVEIS if k != "modo"})
            if base.modo != "definida":                  # de/até é de cada resultado (unidades diferentes)
                e.modo = base.modo
            d[v] = e
        return _r(self, estilos=d)

    def faixa_resultado(self, vista: str, valores, limite: float | None) -> tuple[float, float]:
        """Faixa da legenda do resultado: auto, definida ou pct % do limite (com valores negativos, ±)."""
        e = self.estilo(vista)
        v = np.asarray(valores, float)
        if e.modo == "definida":
            return float(e.vmin), float(e.vmax)
        if e.modo == "fator":
            return 0.0, 1.0
        if e.modo == "limite" and limite and limite > 0:
            hi = float(e.pct) / 100.0 * float(limite)
            return (-hi if v.size and v.min() < 0 else 0.0), hi
        return (float(v.min()), float(v.max())) if v.size else (0.0, 1.0)

    def unidade(self, grandeza: str) -> str:
        return {"desloc": self.un_desloc, "forca": self.un_forca, "momento": self.un_momento,
                "tensao": self.un_tensao, "comprimento": self.un_comprimento}[grandeza]

    def sistema(self) -> str:
        """Nome do sistema pronto com estas unidades ("" = personalizado)."""
        return next((k for k, d in SISTEMAS.items() if all(self.unidade(g) == u for g, u in d.items())), "")

    def com_sistema(self, nome: str) -> "OpcoesGrafico":
        from dataclasses import replace as _r
        return _r(self, **{f"un_{g}": u for g, u in SISTEMAS[nome].items()})

    def converter(self, valores, grandeza: str):
        return np.asarray(valores, float) * UNIDADES[grandeza][self.unidade(grandeza)]

    def fmt_printf(self) -> str:
        return f"%.{int(self.decimais)}{'e' if self.cientifico else 'f'}"

    def texto(self, v: float) -> str:
        from nucleo.idioma import decimal                 # vírgula (pt/es) ou ponto (en)
        s = (self.fmt_printf() % float(v)).replace(".", decimal())
        return "0" if s.strip("-0,.e+") == "" and not self.cientifico else s

    def faixa(self, valores) -> tuple[float, float]:
        if not self.auto:
            return float(self.vmin), float(self.vmax)
        v = np.asarray(valores, float)
        return (float(v.min()), float(v.max())) if v.size else (0.0, 1.0)

    def fator_deformada(self, d_max: float, tam: float) -> float:
        if self.escala_auto:
            return 0.05 * tam / d_max if d_max > 1e-12 else 1.0
        return float(self.escala)

    def validar(self):
        for g in UNIDADES:
            if self.unidade(g) not in UNIDADES[g]:
                raise ValueError(f"unidade {self.unidade(g)!r} inválida para {NOME_GRANDEZA[g]}")
        if not 0 <= int(self.decimais) <= 8:
            raise ValueError("casas decimais: 0 a 8")
        if not self.auto and not self.vmax > self.vmin:
            raise ValueError("a faixa da legenda precisa de máximo > mínimo")
        if self.n_cores and not 2 <= self.n_cores <= 64:
            raise ValueError("faixas de cor: 2 a 64 (ou 0 = contínuo)")
        if not self.flecha_div > 0 or self.flecha_L < 0:
            raise ValueError("flecha admissível: L / n com n > 0")
        for v in self.estilos:
            self.estilo(v).validar()

    # ---- gravação nas configurações ----
    def para_texto(self) -> str:
        d = asdict(self)
        d["estilos"] = {k: asdict(self.estilo(k)) for k in self.estilos}
        return json.dumps(d, ensure_ascii=False)

    @classmethod
    def de_texto(cls, txt) -> "OpcoesGrafico":
        try:
            d = json.loads(txt) if txt else {}
        except (TypeError, ValueError):
            d = {}
        ok = {f.name for f in fields(cls)}
        o = cls(**{k: v for k, v in d.items() if k in ok})
        try:
            o.validar()
        except (ValueError, TypeError):
            return cls()
        return o


def grandeza_do_componente(comp: str) -> str:
    return "momento" if comp in ("T", "M2", "M3") else "forca"


# ---- limites para a escala "pelo limite" (unidades internas: N, mm, MPa) ----------------------------------------------
def capacidade_secao(s: dict, fy: float, comp: str) -> float:
    """Esforço de escoamento da seção (N ou N·mm): P = fy·A; V = 0,6·fy·Av; T = 0,6·fy·J/t; M = fy·Z (sem Z, S)."""
    from nucleo.projeto_rodadas import _props_tensao
    A, S33, S22, av2, av3, J, t = _props_tensao(s)
    z33 = float(s.get("Z33", 0.0) or 0.0) or S33
    z22 = float(s.get("Z22", 0.0) or 0.0) or S22
    return {"P": fy * A, "V2": 0.6 * fy * av2, "V3": 0.6 * fy * av3, "T": 0.6 * fy * J / t if t else 0.0,
            "M2": fy * z22, "M3": fy * z33}[comp]


def fy_barra(m, f) -> float:
    b = m.barras.get(int(f))
    if b is None:
        return 0.0
    s = m.secoes.get(b["secao"], {})
    return float(m.materiais.get(s.get("Material"), {}).get("Fy", 0.0) or 0.0)


def flecha_admissivel(m, div: float, L: float = 0.0, comp_max=None) -> tuple[float, float]:
    """(δ adm em mm, L usado): L / div; L = 0 → a barra mais longa (comp_max() = ela já guardada, tempo-57)."""
    if not L:
        L = comp_max() if comp_max is not None else max(comprimentos(m).tolist(), default=0.0)
    return (L / div if div else 0.0), L


def comprimentos(m) -> np.ndarray:
    """Comprimento de cada barra (na ordem de m.barras), em lote: √(d·d) com o produto escalar na ordem do numpy
    (((0 + d₀²) + d₁²) + d₂², = np.linalg.norm de cada uma; rodada 6 de tempo: 2× por desenho de resultado)."""
    if not m.barras:
        return np.zeros(0)
    from nucleo.sap.nos_meio_lote import comprimentos as entre       # a mesma conta (uma só no programa)
    J = m.juntas
    bs = list(m.barras.values())
    return entre([J[b["i"]] for b in bs], [J[b["j"]] for b in bs])


def limite_resultado(m, vista: str, valores, barra_elem, opc: "OpcoesGrafico",
                     comp_max=None) -> tuple[float | None, str]:
    """Limite (na unidade da vista) e texto explicando de onde vem. Tensão e esforço: o da barra com o maior valor
    (fy dela, esforço de escoamento do perfil dela); deformada: flecha admissível; razão: 1,0."""
    v = np.abs(np.asarray(valores, float))
    k = int(np.argmax(v)) if v.size else -1
    f = int(barra_elem[k]) if k >= 0 and k < len(barra_elem) else None
    if vista == "Razão (norma)":
        return 1.0, "razão = 1,0"
    if vista.startswith("Tensão"):
        fy = fy_barra(m, f) if f is not None else 0.0
        if not fy:
            return None, "sem fy no material"
        lim = float(opc.converter(fy, "tensao"))
        return lim, f"fy = {opc.texto(lim)} {opc.unidade('tensao')} (barra {f})"
    if vista.startswith("Esforço"):
        comp = vista.split()[-1]
        if f is None or int(f) not in m.barras:
            return None, "sem barra"
        fy = fy_barra(m, f)
        cap = capacidade_secao(m.secoes[m.barras[int(f)]["secao"]], fy, comp)
        gr = grandeza_do_componente(comp)
        cap = cap / (1e3 if gr == "forca" else 1e6)              # N → kN, N·mm → kN·m (unidades internas da vista)
        lim = float(opc.converter(cap, gr))
        nome = {"P": "fy·A", "V2": "0,6·fy·Av2", "V3": "0,6·fy·Av3", "T": "0,6·fy·J/t", "M2": "fy·Z22", "M3": "fy·Z33"}
        return (lim or None), f"{comp} de escoamento = {nome[comp]} = {opc.texto(lim)} {opc.unidade(gr)} " \
                              f"({m.barras[int(f)]['secao']}, barra {f})"
    if vista == "Deformada":
        d, L = flecha_admissivel(m, opc.flecha_div, opc.flecha_L, comp_max)
        lim = float(opc.converter(d, "desloc"))
        return (lim or None), f"δ adm = L/{opc.flecha_div:g} = {opc.texto(lim)} {opc.unidade('desloc')} (L = {L:.0f} mm)"
    return None, "sem limite para este resultado"


def limites_por_elemento(m, vista: str, barra_elem, opc: "OpcoesGrafico") -> np.ndarray:
    """Limite de CADA elemento (na unidade da vista) para o fator 0 a 1 do SAP: tensão → fy da barra; esforço →
    esforço de escoamento do perfil da barra; deformada → flecha admissível. Sem limite: nan."""
    barras = np.asarray(barra_elem, int)
    out = np.full(len(barras), np.nan)
    cache: dict[int, float] = {}
    for k, f in enumerate(barras):
        f = int(f)
        if f not in cache:
            lim = 0.0
            if vista.startswith("Tensão"):
                lim = float(opc.converter(fy_barra(m, f), "tensao"))
            elif vista.startswith("Esforço") and f in m.barras:
                comp = vista.split()[-1]
                gr = grandeza_do_componente(comp)
                cap = capacidade_secao(m.secoes[m.barras[f]["secao"]], fy_barra(m, f), comp)
                lim = float(opc.converter(cap / (1e3 if gr == "forca" else 1e6), gr))
            elif vista == "Deformada":
                lim = float(opc.converter(flecha_admissivel(m, opc.flecha_div, opc.flecha_L)[0], "desloc"))
            elif vista == "Razão (norma)":
                lim = 1.0
            cache[f] = lim if lim > 0 else np.nan
        out[k] = cache[f]
    return out


def fatores(valores, limites) -> np.ndarray:
    """|valor| ÷ limite elemento a elemento; sem limite → 0."""
    v = np.abs(np.asarray(valores, float))
    lim = np.asarray(limites, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        f = v / lim
    return np.where(np.isfinite(f), f, 0.0)
