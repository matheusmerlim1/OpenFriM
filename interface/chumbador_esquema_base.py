"""Base do desenho do chumbador (rodada 52 de organização: tirada de interface/chumbador_esquema, 370 linhas):
medida padrão de texto, número em mm (_n), diâmetro escolhido, a vista mundo → pixels (_Vista) e o acumulador de
primitivas com textos, cotas e quebras (_Esquema). Mesmo texto de antes; os nomes continuam importáveis de
interface.chumbador_esquema (sapata_esquema usa _Esquema, _Vista e _n)."""
from __future__ import annotations

from nucleo import chumbadores_dados as D


def _medir_padrao(t: str) -> tuple[float, float]:
    return 7.0 * len(t), 14.0


def _n(x: float) -> str:
    """Número em mm sem casas desnecessárias, vírgula decimal."""
    return (f"{x:.0f}" if abs(x - round(x)) < 0.05 else f"{x:.1f}").replace(".", ",")


def diametro(v: dict) -> tuple[float, str]:
    """(d mm, texto) do diâmetro escolhido: produto de catálogo ou diâmetro comercial/vergalhão."""
    p, d = v.get("produto"), v.get("d") or D.PADRAO["d"]
    try:
        if p and p != D.TODOS:
            from nucleo import chumbadores_catalogo as K
            return float(K.item(p, d)["d_mm"]), K.texto_tamanho(p, d)
        return float(D.diametro(d)[0]), D.texto_diametro(d)
    except (ValueError, KeyError, TypeError):
        return 16.0, str(d)


class _Vista:
    """Mapeia mundo (mm) → pixels numa caixa, escala única (proporcional), conteúdo centrado."""

    def __init__(self, caixa, x0, x1, y0, y1, y_para_baixo: bool):
        cx, cy, cw, ch = caixa
        ww, wh = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
        self.k = max(min(cw / ww, ch / wh), 1e-9)
        self.ox = cx + (cw - ww * self.k) / 2 - x0 * self.k
        self.y0, self.y1, self.baixo = y0, y1, y_para_baixo
        self.oy = cy + (ch - wh * self.k) / 2

    def x(self, x: float) -> float:
        return self.ox + x * self.k

    def y(self, y: float) -> float:
        return self.oy + ((y - self.y0) if self.baixo else (self.y1 - y)) * self.k


class _Esquema:
    def __init__(self, W, H, medir):
        self.W, self.H, self.medir = W, H, medir or _medir_padrao
        self.prims: list[dict] = []
        self.th = self.medir("Ag")[1]

    def add(self, t, **kw):
        self.prims.append({"t": t, **kw})

    def _rect_texto(self, texto, x, y, caixa, ancora):
        """Retângulo do texto com o ponto (x, y) na âncora ('c' centro, 'cb' centro-baixo, 'ct' centro-topo,
        'e' à esquerda do ponto, 'd' à direita), preso dentro da caixa."""
        w, h = self.medir(texto)
        rx = {"e": x - w, "d": x}.get(ancora, x - w / 2)
        ry = {"cb": y - h, "ct": y}.get(ancora, y - h / 2)
        bx, by, bw, bh = caixa
        rx = min(max(rx, bx), bx + bw - w)
        ry = min(max(ry, by), by + bh - h)
        return (rx, ry, w, h)

    def texto(self, nome, texto, x, y, caixa, ancora="d"):
        self.add("texto", nome=nome, texto=texto, rect=self._rect_texto(texto, x, y, caixa, ancora))

    def cota(self, nome, p1, p2, texto, caixa, lado, ref=None, escala=True):
        """Cota entre p1 e p2 (horizontal ou vertical); texto do lado 'acima', 'abaixo', 'esq' ou 'dir'."""
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        ancora, dx, dy = {"acima": ("cb", 0, -2), "abaixo": ("ct", 0, 2), "esq": ("e", -4, 0),
                          "dir": ("d", 4, 0)}[lado]
        self.add("cota", nome=nome, p=[p1, p2], ref=ref or [], texto=texto, escala=escala,
                 rect=self._rect_texto(texto, mx + dx, my + dy, caixa, ancora))

    def quebra_h(self, x0, x1, y):
        """Linha de quebra (zigue-zague) horizontal."""
        n, pts = 8, []
        for i in range(n + 1):
            pts.append((x0 + (x1 - x0) * i / n, y + (3 if i % 2 else -3) * (0 < i < n)))
        self.add("poli", e="quebra", p=pts)

    def quebra_v(self, x, y0, y1):
        n, pts = 6, []
        for i in range(n + 1):
            pts.append((x + (3 if i % 2 else -3) * (0 < i < n), y0 + (y1 - y0) * i / n))
        self.add("poli", e="quebra", p=pts)
