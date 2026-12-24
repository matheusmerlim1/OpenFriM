"""Ligação do chumbador ao concreto e a geometria do grupo (21/dez, pedido "escolher a quantidade de chumbadores,
se vai ser soldado numa chapa ou vai ser feito uma base de concreto"). Unidades: mm.

Ligação (campo "ligacao"):
- "placa" — placa de base com os chumbadores (o de antes; arquivos antigos): arranjo linhas × colunas com
  espaçamentos sx, sy, centrado no apoio; uma borda livre do lado +X a ca,min ("borda") do chumbador mais próximo, ou
  longe de bordas; espessura do concreto ha digitada.
- "ressalto" — base (ressalto) de concreto sobre o piso, sem chapa: a barra que chega no apoio (em geral um tubo) é
  SOLDADA direto nos chumbadores, que ficam concretados no ressalto. n chumbadores (QTDS) numa circunferência em
  volta da barra, de raio = meia seção da barra + d/2 (chumbador encostado na parede do tubo; "raio" digitado
  substitui), o 1º a π/n do eixo +X (4 → nas diagonais: 45°, 135°…) ou no ângulo "ang0" (graus, a partir de +X,
  anti-horário; 24/dez: 0 → 4 chumbadores a 0°, 90°, 180°, 270°). Ressalto bx × by (planta, centrado no apoio)
  e altura hp sobre uma laje de espessura "laje": espessura do concreto ha = hp + laje. A distância à borda de cada
  chumbador sai da geometria (às 4 faces do ressalto) — não é digitada.
- "laje" (24/dez, pedido "vai direto no chão com vergalhão no chão") — sem chapa e sem ressalto: a barra apoia direto
  na laje/piso e é SOLDADA nos chumbadores pré-concretados na laje, na mesma circunferência do ressalto. Espessura do
  concreto ha = "laje"; uma borda livre do lado +X a ca,min ("borda") do chumbador mais próximo, ou longe de bordas
  (laje contínua). Verificações e solda barra–membro iguais às do ressalto.
soldado(ch): ressalto ou laje (chumbadores em circunferência soldados na barra).

Meia seção da barra (r_membro, posto por nucleo/chumbadores.resultados a partir do modelo): tubo (Pipe) = t3/2;
demais = max(t2, t3)/2. Sem barra conhecida (janela antes da análise): R_MEMBRO_PADRAO.

Barra fora do centro do ressalto (24/dez, pedido "ressalto único 400 × 400 para o pilar treliçado, 1 vergalhão
por montante, na quina"): ex, ey = posição do eixo da barra em relação ao centro do ressalto (0 = centrado). As
bordas de cada face, as áreas projetadas, a ruptura da borda ao corte nas duas direções, a ruptura lateral e o
cobrimento mínimo usam essa posição.

bordas(ch, P): distância das extremidades do conjunto P de chumbadores a cada face ("-x", "+x", "-y", "+y"; None =
longe). São elas que limitam as áreas projetadas dos cones (ANc, Ac,N) e das rupturas da borda ao corte (AVc)."""
from __future__ import annotations

import math

import numpy as np

LIGACOES = {"placa": "Placa de base (chumbadores na chapa)",
            "ressalto": "Ressalto / base de concreto (barra soldada nos chumbadores, sem chapa)",
            "laje": "Direto na laje (barra soldada nos chumbadores, sem chapa nem ressalto)"}
QTDS = (2, 3, 4, 6, 8)                     # quantidades do ressalto (circunferência)
R_MEMBRO_PADRAO = 50.0                     # meia seção (mm) quando a barra do apoio não é conhecida
COBRIMENTO = 50.0                          # cobrimento sob a cabeça do chumbador pré-concretado (aviso; automático)
FACES = ("-x", "+x", "-y", "+y")
NOTA = ("Ressalto de concreto: a barra do apoio é soldada nos chumbadores, dispostos em circunferência em volta "
        "dela e concretados no ressalto; grupo rígido (tração pela força axial e pelos momentos, distribuição linear, "
        "lado comprimido desprezado; corte = resultante horizontal ÷ nº de chumbadores + parcela da torção). As 4 "
        "faces do ressalto limitam as áreas projetadas dos cones de tração e da ruptura da borda ao corte (cada "
        "face com todo o corte); espessura do concreto = altura do ressalto + laje.")
NOTA_LAJE = ("Direto na laje: a barra do apoio apoia na laje e é soldada nos chumbadores, dispostos em circunferência "
             "em volta dela e pré-concretados na laje; grupo rígido (tração pela força axial e pelos momentos, "
             "distribuição linear, lado comprimido desprezado; corte = resultante horizontal ÷ nº de chumbadores + "
             "parcela da torção); espessura do concreto = espessura da laje; borda livre só se informada.")


def ressalto(ch: dict) -> bool:
    return ch.get("ligacao", "placa") == "ressalto"


def laje(ch: dict) -> bool:
    return ch.get("ligacao", "placa") == "laje"


def soldado(ch: dict) -> bool:
    """Ressalto ou laje: chumbadores em circunferência, soldados na barra do apoio (sem chapa)."""
    return ch.get("ligacao", "placa") in ("ressalto", "laje")


def n(ch: dict) -> int:
    """Quantidade de chumbadores do grupo."""
    return int(ch["n"]) if soldado(ch) else int(ch["linhas"]) * int(ch["colunas"])


def raio(ch: dict) -> float:
    """Raio (mm) da circunferência dos centros dos chumbadores do ressalto."""
    if ch.get("raio"):
        return float(ch["raio"])
    from nucleo import chumbadores_dados as D
    from nucleo import chumbadores_catalogo as K
    p = ch.get("produto")
    d = float(K.item(p, ch["d"])["d_mm"]) if p and p != "todos" else D.diametro(ch["d"])[0]
    return float(ch.get("r_membro") or R_MEMBRO_PADRAO) + d / 2.0


def angulo0(ch: dict) -> float:
    """Ângulo (rad) do 1º chumbador da circunferência a partir de +X: "ang0" em graus ou π/n (None, o padrão)."""
    a = ch.get("ang0")
    return math.radians(float(a)) if a is not None else math.pi / max(int(ch.get("n") or 1), 1)


def posicoes(ch: dict) -> np.ndarray:
    """(n, 2) coordenadas (mm) dos chumbadores em relação ao centro do apoio: placa = colunas em X, linhas em Y;
    ressalto/laje = circunferência de raio raio(ch), 1º chumbador a π/n do eixo +X; "pontos" = posições dadas
    (grupo de apoios num ressalto comum, nucleo/chumbadores_grupo)."""
    if ch.get("pontos") is not None:
        return np.asarray(ch["pontos"], float).reshape(-1, 2)
    if soldado(ch):
        k = int(ch["n"])
        if k == 1:
            return np.zeros((1, 2))
        r = raio(ch)
        a = angulo0(ch) + 2.0 * math.pi * np.arange(k) / k
        P = np.column_stack([r * np.cos(a), r * np.sin(a)])
        P[np.abs(P) < 1e-9] = 0.0
        return P
    nx, ny = int(ch["colunas"]), int(ch["linhas"])
    xs = (np.arange(nx) - (nx - 1) / 2) * float(ch["sx"])
    ys = (np.arange(ny) - (ny - 1) / 2) * float(ch["sy"])
    return np.array([(x, y) for y in ys for x in xs], float)


def excentricidade(ch: dict) -> np.ndarray:
    """(ex, ey) mm: posição do eixo da barra em relação ao centro do ressalto (zeros fora do ressalto)."""
    if not ressalto(ch):
        return np.zeros(2)
    return np.array([float(ch.get("ex") or 0.0), float(ch.get("ey") or 0.0)])


def bordas(ch: dict, P: np.ndarray | None = None) -> dict:
    """{face: distância (mm) do chumbador de P mais perto dela | None = longe} (P = todos se None)."""
    tudo = posicoes(ch)
    P = tudo if P is None else P
    if ressalto(ch):
        P = np.asarray(P, float) + excentricidade(ch)
        bx, by = float(ch["bx"]) / 2.0, float(ch["by"]) / 2.0
        return {"-x": bx + float(P[:, 0].min()), "+x": bx - float(P[:, 0].max()),
                "-y": by + float(P[:, 1].min()), "+y": by - float(P[:, 1].max())}
    b = ch.get("borda")
    out = dict.fromkeys(FACES)
    if b is not None:
        out["+x"] = float(b) + float(tudo[:, 0].max() - P[:, 0].max())
    return out


def c_min(ch: dict, P: np.ndarray | None = None) -> float | None:
    """Menor distância à borda (mm) dos chumbadores P (todos se None); None = longe de bordas."""
    cs = [c for c in bordas(ch, P).values() if c is not None]
    return min(cs) if cs else None


def bordas_ponto(ch: dict, p) -> tuple[float | None, float | None]:
    """(ca1, ca2) de UM chumbador: a menor distância à borda e a distância à face perpendicular mais próxima."""
    c = bordas(ch, np.asarray([p], float))
    cs = sorted(((v, f) for f, v in c.items() if v is not None))
    if not cs:
        return None, None
    ca1, f1 = cs[0]
    perp = [v for v, f in cs if f[1] != f1[1]]
    return ca1, (min(perp) if perp else None)


def espacamentos(ch: dict) -> list[tuple[str, float]]:
    """[(nome, s mm)] dos espaçamentos entre chumbadores vizinhos (para os mínimos de espaçamento)."""
    if ch.get("pontos") is not None:
        P = posicoes(ch)
        d = [float(np.hypot(*(P[i] - P[k]))) for i in range(len(P)) for k in range(i + 1, len(P))]
        return [("entre chumbadores", min(d))] if d else []
    if soldado(ch):
        k = int(ch["n"])
        return [("entre chumbadores", 2.0 * raio(ch) * math.sin(math.pi / k))] if k > 1 else []
    return [(k, float(ch[k])) for k, nn in (("sx", "colunas"), ("sy", "linhas")) if int(ch[nn]) > 1]


def s_max(P: np.ndarray) -> float:
    """Maior vão entre coordenadas vizinhas (X ou Y) dos chumbadores P — o "s" do limite de hef/ca1 em peça estreita
    (ACI 17.6.2.1.2 e 17.7.2.1.2; EN 1992-4 7.2.1.4(9))."""
    vaos = [float(g) for k in (0, 1) for g in np.diff(np.unique(np.round(P[:, k], 6)))]
    return max(vaos, default=0.0)


def linhas_corte(ch: dict, P: np.ndarray) -> list[dict]:
    """Ruptura da borda ao corte no ressalto: para cada face, a fila mais perto e a mais longe (cada uma com todo o
    corte): {"face", "ca1", "c2": (de um lado, do outro), "ao_longo": coordenadas ao longo da face, "n"}.
    Laje: só a borda livre +X, se informada (c2 = infinito dos dois lados: laje contínua ao longo da borda)."""
    if laje(ch):
        return _linhas_corte_laje(ch, P)
    P = np.asarray(P, float) + excentricidade(ch)
    out = []
    for face in FACES:
        k = 0 if face[1] == "x" else 1
        sinal = 1.0 if face[0] == "+" else -1.0
        meia = (float(ch["bx"]) if k == 0 else float(ch["by"])) / 2.0
        dist = meia - sinal * P[:, k]
        for alvo in sorted({round(float(dist.min()), 6), round(float(dist.max()), 6)}):
            fila = P[np.isclose(dist, alvo, atol=1e-6)]
            ao = fila[:, 1 - k]
            meia2 = (float(ch["by"]) if k == 0 else float(ch["bx"])) / 2.0
            c2 = (meia2 + float(ao.min()), meia2 - float(ao.max()))
            out.append({"face": face, "ca1": float(alvo), "c2": c2, "ao_longo": ao - excentricidade(ch)[1 - k],
                        "n": len(fila)})
    return [x for x in out if x["ca1"] > 0]


def _linhas_corte_laje(ch: dict, P: np.ndarray) -> list[dict]:
    """Filas perto e longe da borda livre +X da laje (nenhuma se a borda não foi informada)."""
    b = ch.get("borda")
    if b is None:
        return []
    dist = float(b) + float(posicoes(ch)[:, 0].max()) - P[:, 0]
    out = []
    for alvo in sorted({round(float(dist.min()), 6), round(float(dist.max()), 6)}):
        fila = P[np.isclose(dist, alvo, atol=1e-6)]
        out.append({"face": "+x", "ca1": float(alvo), "c2": (math.inf, math.inf), "ao_longo": fila[:, 1],
                    "n": len(fila)})
    return [x for x in out if x["ca1"] > 0]


def meia_secao(m, j: int) -> float | None:
    """Meia seção (mm) da barra que chega no apoio j: tubo = t3/2; demais = max(t2, t3)/2 (a maior das barras)."""
    out = None
    for b in getattr(m, "barras", {}).values():
        if j not in (b.get("i"), b.get("j")):
            continue
        s = (getattr(m, "secoes", {}).get(b.get("secao")) or {})
        t3, t2 = float(s.get("t3") or 0.0), float(s.get("t2") or 0.0)
        r = t3 / 2.0 if s.get("Shape") == "Pipe" else max(t2, t3) / 2.0
        if r > 0 and (out is None or r > out):
            out = r
    return out


def texto(ch: dict) -> str:
    """Complemento do texto do chumbador: '' na placa; ' em ressalto 300 × 300 × 300 mm (R 59 mm), soldados na
    barra' no ressalto; ' na laje de 150 mm (R 59 mm), soldados na barra' direto na laje."""
    if not soldado(ch):
        return ""
    r = f"R {raio(ch):.0f} mm" if ch.get("raio") or ch.get("r_membro") else "encostados na barra"
    if int(ch.get("n") or 0) == 1:
        r = "no eixo da barra"
    if laje(ch):
        return f" na laje de {float(ch['laje']):.0f} mm ({r}), soldados na barra"
    ex, ey = excentricidade(ch)
    if ex or ey:
        r += f", barra a ({ex:.0f}; {ey:.0f}) mm do centro"
    return (f" em ressalto {float(ch['bx']):.0f} × {float(ch['by']):.0f} × {float(ch['hp']):.0f} mm "
            f"({r}), soldados na barra")


def normalizar(c: dict) -> None:
    """Confere e completa os campos da ligação (no lugar); ressalto: ha = hp + laje e sem borda digitada;
    laje: ha = laje (borda digitada ou longe)."""
    if c.get("ligacao") not in LIGACOES:
        raise ValueError(f"ligação desconhecida: {c.get('ligacao')} (use {', '.join(LIGACOES)})")
    c["n"] = int(c["n"])
    c["n_auto"] = bool(c.get("n_auto"))
    for k in ("bx", "by", "hp", "laje"):
        c[k] = float(c[k])
    for k in ("ex", "ey"):
        c[k] = float(c.get(k) or 0.0)
    a = c.get("ang0")
    c["ang0"] = None if a in (None, "", "-") or float(a) < 0 else float(a) % 360.0
    c["grupo"] = str(c.get("grupo") or "").strip()
    for k in ("raio", "r_membro"):
        c[k] = float(c[k]) if c.get(k) not in (None, "") and float(c[k]) > 0 else None
    if not soldado(c):
        return
    if c["n"] not in QTDS and not 1 <= c["n"] <= 12:
        raise ValueError("quantidade de chumbadores do ressalto: de 1 a 12")
    c["graute"] = False
    if laje(c):
        if c["laje"] <= 0:
            raise ValueError("espessura da laje tem de ser maior que zero")
        c["ha"] = c["laje"]
        return
    if c["bx"] <= 0 or c["by"] <= 0 or c["hp"] <= 0:
        raise ValueError("dimensões do ressalto (B, L, H) têm de ser maiores que zero")
    c["ha"] = c["hp"] + max(c["laje"], 0.0)
    c["borda"] = None
    c["graute"] = False


def avisos(ch: dict) -> list[str]:
    """Avisos próprios do ressalto e da laje: chumbador fora do ressalto (ou além da borda) e cabeça sem
    cobrimento."""
    if not soldado(ch):
        return []
    out = []
    cm = c_min(ch)
    if laje(ch):
        if cm is not None and cm <= 0:
            out.append(f"chumbador além da borda da laje (raio {raio(ch):.0f} mm)")
        if ch["tipo"] == "pre" and float(ch["hef"]) > float(ch["ha"]) - COBRIMENTO + 1e-6:
            out.append(f"hef = {ch['hef']:.0f} mm sem cobrimento de {COBRIMENTO:.0f} mm na laje de "
                       f"{ch['ha']:.0f} mm")
        return out
    if cm is not None and cm <= 0:
        out.append(f"chumbador fora do ressalto (raio {raio(ch):.0f} mm em {ch['bx']:.0f} × {ch['by']:.0f} mm)")
    if ch["tipo"] == "pre" and float(ch["hef"]) > float(ch["ha"]) - COBRIMENTO + 1e-6:
        out.append(f"hef = {ch['hef']:.0f} mm sem cobrimento de {COBRIMENTO:.0f} mm na espessura "
                   f"{ch['ha']:.0f} mm (ressalto + laje)")
    return out
