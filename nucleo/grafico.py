"""Opções do gráfico de resultados (como o "Opções do gráfico" do SOLIDWORKS Simulation): unidade de cada grandeza,
casas decimais, formato, faixa da legenda (automática ou de/até), cores contínuas ou em faixas, tamanho da legenda e
escala da deformada.

Unidades internas da vista: deslocamento em mm, força em kN, momento em kN·m, tensão em MPa.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields

import numpy as np

# fator: valor interno × fator = valor na unidade
UNIDADES = {
    "desloc": {"mm": 1.0, "cm": 0.1, "m": 1e-3, "in": 1 / 25.4},
    "forca": {"N": 1e3, "kN": 1.0, "kgf": 1e3 / 9.80665, "tf": 1 / 9.80665, "lbf": 1e3 / 4.4482216152605,
              "kip": 1 / 4.4482216152605},
    "momento": {"N·mm": 1e6, "N·m": 1e3, "kN·m": 1.0, "kgf·m": 1e3 / 9.80665, "tf·m": 1 / 9.80665,
                "kip·ft": 1 / (4.4482216152605 * 0.3048), "kip·in": 1 / (4.4482216152605 * 0.0254)},
    "tensao": {"MPa": 1.0, "kPa": 1e3, "kN/m²": 1e3, "kgf/cm²": 100 / 9.80665, "ksi": 1 / 6.894757293168,
               "psi": 1e3 / 6.894757293168},
}
NOME_GRANDEZA = {"desloc": "Deslocamento", "forca": "Força (P, V2, V3)", "momento": "Momento (T, M2, M3)",
                 "tensao": "Tensão"}
LEGENDA = {"Pequena": (0.06, 0.35), "Média": (0.08, 0.5), "Grande": (0.1, 0.7)}   # (largura, altura) da tela


@dataclass
class OpcoesGrafico:
    un_desloc: str = "mm"
    un_forca: str = "kN"
    un_momento: str = "kN·m"
    un_tensao: str = "MPa"
    decimais: int = 2
    cientifico: bool = False
    auto: bool = True                 # faixa da legenda pelo mínimo e máximo do resultado
    vmin: float = 0.0                 # faixa definida (na unidade escolhida)
    vmax: float = 1.0
    n_cores: int = 0                  # 0 = contínuo; n = n faixas de cor
    legenda: str = "Média"
    escala_auto: bool = False         # deformada: maior deslocamento ≈ 5 % do tamanho do modelo
    escala: float = 50.0

    def unidade(self, grandeza: str) -> str:
        return {"desloc": self.un_desloc, "forca": self.un_forca, "momento": self.un_momento,
                "tensao": self.un_tensao}[grandeza]

    def converter(self, valores, grandeza: str):
        return np.asarray(valores, float) * UNIDADES[grandeza][self.unidade(grandeza)]

    def fmt_printf(self) -> str:
        return f"%.{int(self.decimais)}{'e' if self.cientifico else 'f'}"

    def texto(self, v: float) -> str:
        s = (self.fmt_printf() % float(v)).replace(".", ",")
        return "0" if s.strip("-0,e+") == "" and not self.cientifico else s

    def faixa(self, valores) -> tuple[float, float]:
        if not self.auto:
            return float(self.vmin), float(self.vmax)
        v = np.asarray(valores, float)
        return (float(v.min()), float(v.max())) if v.size else (0.0, 1.0)

    def tamanho_legenda(self) -> tuple[float, float]:
        return LEGENDA.get(self.legenda, LEGENDA["Média"])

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

    # ---- gravação nas configurações ----
    def para_texto(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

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
