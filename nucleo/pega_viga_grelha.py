"""Grelha trava-viga do Pega viga (pedido de 17/dez: braço de andaime preso na mesa de baixo de uma viga de aço —
fileiras de tubos embaixo e em cima da mesa, partidas na alma, montantes dos dois lados da alma e feixes por papel).
Opções a mais de nucleo/pega_viga.py, todas com padrão neutro (o Pega viga de antes sai igual):

- feixes por papel (como os n_* do Andaime e da Mão francesa): pv_n_fora (fileira de fora, encostada na mesa),
  pv_n_dentro (fileira de dentro, partida na alma), pv_n_long (cada longarina) e pv_n_mont (cada montante). O feixe
  é UMA linha com a seção de N tubos (nucleo.andaime.secao_tubo); os tubos do feixe ficam empilhados para longe da
  mesa — o eixo do feixe fica a N × Ø/2 da chapa;
- pv_proj_dentro: ponta da fileira de dentro além da mesa (0 = a mesma da fileira de fora, pv_proj);
- pv_long_pos: longarinas por fora da fileira de fora ("fora", o de sempre) ou na fileira de dentro, do lado oposto
  à mesa ("dentro");
- montantes (pv_mont_lado): tubo vertical ao lado da ponta da mesa, de um ou dos dois lados da alma, em cada
  estação, encostado na transversal (afastado pv_mont_dx ao longo da viga; 0 = 1 Ø), atravessando as duas fileiras —
  pv_mont_ext além da fileira de fora, pv_mont_L de comprimento; pv_mont_y = distância da alma (0 = encostado na
  ponta da mesa). Liga nas transversais e longarinas com abraçadeira ortogonal (LIGA)."""
from __future__ import annotations

MONT_LADOS = {"nenhum": "Sem montantes", "ambos": "Dos dois lados da alma", "mais": "Só do lado +3",
              "menos": "Só do lado −3"}
LONG_POS = {"fora": "Por fora da fileira de fora", "dentro": "Na fileira de dentro (lado oposto à mesa)"}
PADRAO = dict(pv_n_fora=1, pv_n_dentro=1, pv_n_long=1, pv_n_mont=1, pv_proj_dentro=0.0, pv_long_pos="fora",
              pv_mont_lado="nenhum", pv_mont_L=500.0, pv_mont_ext=100.0, pv_mont_y=0.0, pv_mont_dx=0.0)
TXT = ("pv_long_pos", "pv_mont_lado")
# pares de papéis com abraçadeira (o 1º é o que passa): os do andaime + montante–travessa
LIGA = {("montante", "longarina"), ("longarina", "travessa"), ("montante", "travessa")}
_FEIXE = {"montante": "pv_n_mont", "longarina": "pv_n_long"}


def _v(t: dict, k: str):
    return t.get(k, PADRAO[k])


def inteiro(t: dict, k: str) -> int:
    """Nº de tubos do feixe k (pv_n_*), validado (pelo menos 1)."""
    n = int(round(float(_v(t, k) or 0)))
    if n < 1:
        raise ValueError("cada feixe tem pelo menos 1 tubo")
    return n


def cotas(t: dict, sc: dict, D: float, folga: float, sg: float) -> tuple[float, float, float]:
    """(z de fora, z de dentro, z das longarinas) — eixos dos feixes empilhados para longe da mesa; sg = −1 embaixo
    da viga, +1 em cima."""
    nf, nd, nl = (inteiro(t, k) for k in ("pv_n_fora", "pv_n_dentro", "pv_n_long"))
    z_ext = sc["zmin"] if sg < 0 else sc["zmax"]
    z_o = z_ext + sg * (folga + nf * D / 2)
    z_i = z_ext - sg * (sc["tf"] + folga + nd * D / 2)
    if _v(t, "pv_long_pos") == "dentro":
        z_l = z_i - sg * (nd + nl) * D / 2
    else:
        z_l = z_ext + sg * (folga + nf * D + nl * D / 2)
    return z_o, z_i, z_l


def proj_dentro(t: dict, proj: float) -> float:
    """Ponta da fileira de dentro além da mesa (0 = a de fora)."""
    p = float(_v(t, "pv_proj_dentro"))
    if p < 0:
        raise ValueError("a ponta da fileira de dentro não pode ser negativa")
    return p or proj


def montantes(t: dict, sc: dict, xs: list, z_o: float, D: float, folga: float, sg: float) -> list:
    """Segmentos locais ((x, y, z), (x, y, z), "montante", "montante") dos montantes de cada estação."""
    lados = {"nenhum": (), "ambos": (-1.0, 1.0), "mais": (1.0,), "menos": (-1.0,)}[str(_v(t, "pv_mont_lado"))]
    if not lados:
        return []
    L, ext, dy = (float(_v(t, k)) for k in ("pv_mont_L", "pv_mont_ext", "pv_mont_y"))
    if L <= 0:
        raise ValueError("o montante tem de ter comprimento maior que zero")
    inteiro(t, "pv_n_mont")
    dx = float(_v(t, "pv_mont_dx")) or D
    yc = sc["yw"] if sc["yw"] is not None else sc["cy"]
    za = z_o + sg * ext                                       # ponta de fora (além da fileira de fora)
    zb = za - sg * L
    out = []
    for x in xs:
        for lado in lados:
            borda = sc["ymax"] if lado > 0 else sc["ymin"]
            y = yc + lado * dy if dy > 0 else borda + lado * (D / 2 + folga)
            out.append(((x + dx, y, za), (x + dx, y, zb), "montante", "montante"))
    return out


def d_max(t: dict) -> float | None:
    """Distância máxima entre eixos que leva abraçadeira (nucleo.andaime_exc.ligar): com feixes, a longarina fica a
    (N da fileira + N da longarina) × Ø/2 da transversal em que se apoia — 1,25 × isso; o montante fica ao lado
    (1 Ø). Sem feixe, None (o padrão do andaime). Não chega na fileira do outro lado da mesa."""
    nl = inteiro(t, "pv_n_long")
    nt = inteiro(t, "pv_n_dentro" if _v(t, "pv_long_pos") == "dentro" else "pv_n_fora")
    n = max((nt + nl) / 2, 1.0)
    return 1.25 * n * float(t.get("diametro", 48.3)) if n > 1 else None


def n_feixe(t: dict, papel: str, k: str) -> int:
    """Nº de tubos juntos do tubo k (chave do eixo) do Pega viga: transversal pela fileira (de fora/de dentro),
    longarina e montante pelo feixe do papel; tubo incluído à mão: 1 (o ajuste do tubo vale antes)."""
    if papel in _FEIXE:
        return inteiro(t, _FEIXE[papel])
    if papel != "travessa":
        return 1
    from nucleo.andaime import chave
    from nucleo.pega_viga import geometria, mundo
    g = geometria(t)
    a, x1, e3, e2, _ = g["quadro"]
    for p, q, pp, fil in g["segs"]:
        if pp == "travessa" and chave(mundo(p, x1, e3, e2, a), mundo(q, x1, e3, e2, a)) == k:
            return inteiro(t, "pv_n_fora" if fil == "fora" else "pv_n_dentro")
    return 1
