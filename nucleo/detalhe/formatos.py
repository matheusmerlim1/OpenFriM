"""Formatos de folha (A0 a A4, paisagem ou retrato — sufixo "R": "A4R"), margens, zonas, carimbo e escalas padrão do
detalhamento.

Margens como a NBR 10068: 20 mm à esquerda (encadernação), 10 mm (A1/A2) ou 7 mm (A3/A4) nas demais. Zonas de
referência (números em cima e embaixo, letras nas laterais) de ~50 mm. O carimbo fica no canto inferior direito da
moldura; cada campo é uma célula com rótulo pequeno e o texto editável (chave em CAMPOS)."""
from __future__ import annotations

from dataclasses import dataclass

BASE = {"A0": (1189.0, 841.0), "A1": (841.0, 594.0), "A2": (594.0, 420.0), "A3": (420.0, 297.0),
        "A4": (297.0, 210.0)}
FORMATOS = {**BASE, **{k + "R": (h, w) for k, (w, h) in BASE.items()}}      # "A3R" = A3 retrato
PADRAO = "A3"
ESCALAS = (1, 2, 5, 10, 20, 25, 50, 75, 100, 125, 200, 250, 500, 1000)   # 1:n que o usuário pode escolher
AUTO = (10, 20, 25, 50, 75, 100, 125, 200, 250, 500, 1000)            # escolha automática (acima de 1:200: reserva)
LARG_CARIMBO = 190.0
ALT_CARIMBO = 42.0
LARG_RESP = 60.0           # coluna da direita do carimbo: responsável técnico (assinatura, nome, registro)
# campos do carimbo: chave → rótulo (o texto é o que o usuário escreve; folha/escala/peso saem da geração)
CAMPOS = {"projeto": "Projeto", "titulo": "Título", "desenho": "Desenho nº", "rev": "Rev.", "escala": "Escala",
          "folha": "Folha", "material": "Material", "peso": "Peso total",
          "desenhado": "Desenhado", "desenhado_data": "Data", "verificado": "Verificado",
          "verificado_data": "Data", "aprovado": "Aprovado", "aprovado_data": "Data",
          "responsavel": "Responsável técnico", "numero": "Folha nº"}
AUTOMATICOS = ("escala", "folha", "peso", "numero")          # preenchidos pela geração (o usuário pode sobrescrever)


@dataclass(frozen=True)
class Ret:
    """Retângulo no papel (x, y = canto inferior esquerdo)."""
    x: float
    y: float
    w: float
    h: float

    @property
    def x2(self) -> float:
        return self.x + self.w

    @property
    def y2(self) -> float:
        return self.y + self.h

    def cruza(self, o: "Ret", folga: float = 0.0) -> bool:
        return not (self.x2 + folga <= o.x or o.x2 + folga <= self.x or self.y2 + folga <= o.y
                    or o.y2 + folga <= self.y)

    def contem(self, o: "Ret", tol: float = 1e-6) -> bool:
        return (o.x >= self.x - tol and o.y >= self.y - tol and o.x2 <= self.x2 + tol and o.y2 <= self.y2 + tol)


def tamanho(formato: str) -> tuple[float, float]:
    return FORMATOS.get(formato, FORMATOS[PADRAO])


def nome(formato: str, retrato: bool) -> str:
    """("A3", True) → "A3R"."""
    b = str(formato or PADRAO).rstrip("R")
    b = b if b in BASE else PADRAO
    return b + ("R" if retrato else "")


def retrato(formato: str) -> bool:
    return str(formato).endswith("R") and formato in FORMATOS


def margens(formato: str) -> tuple[float, float]:
    """(esquerda, demais) em mm."""
    return 20.0, (10.0 if str(formato).rstrip("R") in ("A0", "A1", "A2") else 7.0)


def _do_modelo(modelo, chave):
    """Retângulo do modelo de folha (nucleo/detalhe/modelos_folha) — None no formato padrão."""
    if isinstance(modelo, dict) and not modelo.get("padrao") and modelo.get(chave):
        return Ret(*[float(v) for v in modelo[chave][:4]])
    return None


def moldura(formato: str, modelo=None) -> Ret:
    r = _do_modelo(modelo, "moldura")
    if r is not None:
        return r
    W, H = tamanho(formato)
    e, m = margens(formato)
    return Ret(e, m, W - e - m, H - 2 * m)


def zonas(formato: str) -> tuple[int, int]:
    """(colunas, linhas) das zonas de referência: ~50 mm cada, número par."""
    r = moldura(formato)
    return max(2, 2 * round(r.w / 100)), max(2, 2 * round(r.h / 100))


def carimbo(formato: str, modelo=None) -> Ret:
    """Canto inferior direito; no A4 retrato (moldura de 183 mm) encolhe para caber. Modelo de folha: o dele."""
    c = _do_modelo(modelo, "carimbo")
    if c is not None:
        return c
    r = moldura(formato)
    w = min(LARG_CARIMBO, r.w)
    return Ret(r.x2 - w, r.y, w, ALT_CARIMBO)


def celulas_carimbo(formato: str, modelo=None) -> list[tuple[str, Ret]]:
    """[(chave do campo, retângulo)] — à esquerda 5 linhas: projeto | título (com o nº da folha grande e o nome dela
    à direita das 2) | desenho, rev., escala, folha | material, peso | desenhado, verificado, aprovado (nome + data);
    à direita, a altura toda: responsável técnico."""
    if _do_modelo(modelo, "carimbo") is not None:
        return [(k, Ret(*[float(v) for v in r[:4]])) for k, r in (modelo.get("campos") or {}).items() if k in CAMPOS]
    c = carimbo(formato)
    s = c.w / LARG_CARIMBO                              # < 1 só no A4 retrato
    x, y, w = c.x, c.y, c.w - LARG_RESP * s
    h = c.h / 5
    wn = 35 * s                                         # nº da folha grande + nome da folha
    out = [("projeto", Ret(x, y + 4 * h, w - wn, h)), ("titulo", Ret(x, y + 3 * h, w - wn, h)),
           ("numero", Ret(x + w - wn, y + 3 * h, wn, 2 * h))]
    for k, (a, b) in zip(("desenho", "rev", "escala", "folha"), ((0, 50), (50, 65), (65, 95), (95, 130))):
        out.append((k, Ret(x + a * s, y + 2 * h, (b - a) * s, h)))
    out += [("material", Ret(x, y + h, 85 * s, h)), ("peso", Ret(x + 85 * s, y + h, w - 85 * s, h))]
    p, d = w / 3, 16 * s
    for k, a in zip(("desenhado", "verificado", "aprovado"), (0, p, 2 * p)):
        out += [(k, Ret(x + a, y, p - d, h)), (k + "_data", Ret(x + a + p - d, y, d, h))]
    out.append(("responsavel", Ret(x + w, y, c.w - w, c.h)))
    return out


def escala_texto(n: float | str) -> str:
    if isinstance(n, str):                             # "INDICADA": vistas da folha em escalas diferentes
        from nucleo import idioma as I
        return I.t(n)
    n = float(n)
    return f"1:{int(n)}" if n >= 1 and abs(n - round(n)) < 1e-9 else f"{1 / n:g}:1" if n < 1 else f"1:{n:g}"


def ler_escala(txt) -> float | None:
    """"1:50" → 50; "2:1" → 0,5; número → ele; inválido → None."""
    if isinstance(txt, (int, float)):
        return float(txt) if txt > 0 else None
    s = str(txt or "").replace(" ", "").replace(",", ".")
    try:
        if ":" in s:
            a, b = (float(v) for v in s.split(":", 1))
            return b / a if a > 0 and b > 0 else None
        v = float(s)
        return v if v > 0 else None
    except ValueError:
        return None


def escala_que_cabe(larg_mod: float, alt_mod: float, larg_pap: float, alt_pap: float) -> float:
    """Menor 1:n da lista padrão em que (larg_mod × alt_mod)/n cabe em larg_pap × alt_pap (mm)."""
    for n in AUTO:
        if larg_mod / n <= larg_pap and alt_mod / n <= alt_pap:
            return float(n)
    return float(max(AUTO[-1], larg_mod / max(larg_pap, 1.0), alt_mod / max(alt_pap, 1.0)))
