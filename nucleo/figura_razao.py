"""Figura de resultados da verificação (como nas memórias de cálculo): planta/elevação com cada barra colorida pela
faixa do índice de utilização U (0–0,5 / 0,5–0,7 / 0,7–0,9 / 0,9–1,0 / > 1,0), o valor escrito na barra, apoios como
triângulos, pilares verticais (que na planta viram ponto) como círculos, barra de cores em faixas à direita e a
legenda embaixo. Uma ou mais vistas lado a lado (planta geral + detalhe da região mais solicitada).
Fonte Arial (como nas memórias) só nesta figura: rcParams do processo intactos (_fonte, 25/dez)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

LIMITES = [0.5, 0.7, 0.9, 1.0]
CORES = ["#00e5ff", "#22b14c", "#ffee00", "#ff8c00", "#e00000"]      # ciano, verde, amarelo, laranja, vermelho
COR_APOIO = "#c0392b"
EIXOS = {"XY": (0, 1), "XZ": (0, 2), "YZ": (1, 2)}
NOME_PLANO = {"XY": "Planta", "XZ": "Elevação XZ", "YZ": "Elevação YZ"}


def br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def cor_faixa(u: float) -> str:
    for lim, c in zip(LIMITES, CORES):
        if u <= lim:
            return c
    return CORES[-1]


def plano_automatico(m, barras=None) -> str:
    """Modelo espacial → planta (XY), como nas memórias. Modelo plano (pórtico numa elevação) → o plano dele."""
    fs = list(m.barras) if barras is None else list(barras)
    js = {m.barras[f][k] for f in fs for k in ("i", "j")}
    if not js:
        return "XY"
    P = np.array([m.juntas[j] for j in js])
    ext = np.ptp(P, axis=0)
    tam = max(float(ext.max()), 1e-9)
    for plano, normal in (("XZ", 1), ("YZ", 0), ("XY", 2)):
        if ext[normal] < 0.05 * tam:
            return plano
    return "XY"


def texto_combos(combos) -> str:
    combos = list(combos)
    if not combos:
        return "das combinações"
    if len(combos) == 1:
        return f"da combinação {combos[0]}"
    return f"das combinações {combos[0]} a {combos[-1]}" if len(combos) > 3 else \
        "das combinações " + ", ".join(combos[:-1]) + f" e {combos[-1]}"


def regiao_mais_solicitada(m, razoes: dict, fracao: float = 0.18, minimo: int = 40) -> list | None:
    """Barras perto da barra de maior U (raio = fração do tamanho do modelo). None se o modelo é pequeno."""
    if len(m.barras) < minimo or not razoes:
        return None
    f0 = max(razoes, key=razoes.get)
    P = np.array(list(m.juntas.values()))
    raio = fracao * float(np.linalg.norm(P.max(axis=0) - P.min(axis=0)))
    c0 = (m.juntas[m.barras[f0]["i"]] + m.juntas[m.barras[f0]["j"]]) / 2
    perto = [f for f, b in m.barras.items()
             if np.linalg.norm((m.juntas[b["i"]] + m.juntas[b["j"]]) / 2 - c0) <= raio]
    return perto if 3 <= len(perto) < len(m.barras) else None


def _rotulos_sem_sobrepor(itens, dist):
    """itens = [(xy, u, texto)] → os que ficam (maior U primeiro; descarta os que caem em cima de outro)."""
    ficam = []
    for xy, u, t in sorted(itens, key=lambda x: -x[1]):
        if all(np.linalg.norm(np.asarray(xy) - np.asarray(o[0])) >= dist for o in ficam):
            ficam.append((xy, u, t))
    return ficam


# opções da figura (editor da figura de utilização): o que o usuário mexeu fica aqui e a figura é refeita igual
OPCOES = {"fs": 9, "lw": 5.5, "largura_cm": None, "altura_cm": 14.2, "dpi": 200, "casas": 2, "u_min": 0.0,
          "rotulos": True, "sem_sobrepor": True, "titulo": "", "barra_cores": True,
          "posicoes": {}, "textos": {}, "limites": {}, "ocultos": []}


def opcoes_completas(op: dict | None) -> dict:
    """Padrões + o que veio (cópia; dicionários e listas internos também copiados)."""
    o = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v) for k, v in OPCOES.items()}
    for k, v in (op or {}).items():
        o[k] = dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v
    return o


def chave_rotulo(k: int, f) -> str:
    """Chave de um valor na figura: vista k, barra f ('v0:b12') ou pilar ('v0:p1500_0')."""
    return f"v{k}:p{f[0]:g}_{f[1]:g}" if isinstance(f, tuple) else f"v{k}:b{f}"


def _desenhar_vista(ax, m, razoes, barras, plano, titulo, fs, k: int = 0, op: dict | None = None):
    """Uma vista. Cada texto leva gid = chave (o editor arrasta/edita por ela); valor movido ganha linha de chamada."""
    op = opcoes_completas(op if op is not None else {"fs": fs})
    pos, txt, oc = op["posicoes"], op["textos"], set(op["ocultos"])
    a, c = EIXOS[plano]
    fs_ = list(m.barras) if barras is None else [f for f in barras if f in m.barras]
    P2 = {j: np.array([q[a], q[c]]) for j, q in m.juntas.items()}
    usadas = {m.barras[f][kk] for f in fs_ for kk in ("i", "j")}
    pts = np.array([P2[j] for j in usadas]) if usadas else np.zeros((1, 2))
    tam = float(max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1]), 1.0))
    curta = 0.01 * tam
    rot, pilares = [], {}
    for f in sorted(fs_, key=lambda f: razoes.get(f, 0.0)):                # as mais solicitadas por cima
        b = m.barras[f]
        p, q = P2[b["i"]], P2[b["j"]]
        u = float(razoes.get(f, 0.0))
        if np.linalg.norm(q - p) <= curta:                                  # pilar: vira ponto na vista
            kp = (round(p[0], 1), round(p[1], 1))
            pilares[kp] = max(pilares.get(kp, 0.0), u)
            continue
        ax.plot([p[0], q[0]], [p[1], q[1]], color=cor_faixa(u), lw=op["lw"], solid_capstyle="butt", zorder=2)
        rot.append(((p + q) / 2, u, br(u, op["casas"]), chave_rotulo(k, f)))
    if pilares:
        C = np.array(list(pilares))
        ax.scatter(C[:, 0], C[:, 1], s=150, color=[cor_faixa(u) for u in pilares.values()], edgecolors="black",
                   linewidths=1.2, zorder=4)
    for (x, y), u in pilares.items():
        rot.append((np.array([x, y]) - np.array([0, 0.045 * tam]), u, f"pilar {br(u, op['casas'])}",
                    chave_rotulo(k, (x, y))))
    apoios = [j for j in usadas if any(m.restricoes.get(j, ()) or ())]
    if apoios:
        A = np.array([P2[j] for j in apoios])
        ax.scatter(A[:, 0], A[:, 1] - 0.012 * tam, marker="^", s=110, color=COR_APOIO, zorder=5)
    if op["rotulos"]:
        rot = [r for r in rot if r[1] >= op["u_min"] - 1e-12 and r[3] not in oc]
        movidos = [r for r in rot if r[3] in pos]
        soltos = [r for r in rot if r[3] not in pos]
        if op["sem_sobrepor"]:
            ficam = _rotulos_sem_sobrepor([(r[0], r[1], i) for i, r in enumerate(soltos)], 0.035 * tam)
            soltos = [soltos[i] for _, _, i in ficam]
        caixa = dict(boxstyle="square,pad=0.12", fc="white", ec="none", alpha=0.9)
        for xy, u, t, ch in soltos + movidos:
            t = txt.get(ch, t)
            if ch in pos:
                tx = ax.annotate(t, xy=tuple(xy), xytext=tuple(pos[ch]), textcoords="data", fontsize=op["fs"],
                                 ha="center", va="center", zorder=6, bbox=caixa,
                                 arrowprops=dict(arrowstyle="-", lw=0.7, color="#555555", shrinkA=0, shrinkB=2))
            else:
                tx = ax.text(xy[0], xy[1], t, fontsize=op["fs"], ha="center", va="center", zorder=6, bbox=caixa)
            tx.set_gid(ch)
            tx._ancora = tuple(float(v) for v in xy)                      # o editor redesenha a chamada a partir daqui
    ch = f"v{k}:titulo"
    tt = ax.text(*pos.get(ch, (0.5, 1.02)), txt.get(ch, titulo), transform=ax.transAxes, ha="center", va="bottom",
                 fontsize=op["fs"] + 3, fontweight="bold")
    tt.set_gid(ch)
    ax.set_aspect("equal")
    ax.margins(0.08)
    lim = op["limites"].get(f"v{k}")
    if lim:
        ax.set_xlim(lim[0], lim[1])
        ax.set_ylim(lim[2], lim[3])
    ax.axis("off")
    return len(fs_)


def vistas_padrao(m, razoes: dict, plano: str) -> list[dict]:
    """Vista geral e, em modelo grande, o detalhe da região de maior U."""
    vistas = [{"titulo": f"{NOME_PLANO[plano]} geral", "barras": None}]
    det = regiao_mais_solicitada(m, razoes)
    if det is not None:
        vistas.append({"titulo": "Detalhe – região de maior utilização", "barras": det})
    return vistas


def montar_figura(m, razoes: dict, vistas: list[dict] | None = None, plano: str = "auto", norma: str = "AISC 360-16",
                  metodo: str = "ASD", combos=(), opcoes: dict | None = None):
    """matplotlib Figure (sem pyplot: serve ao PNG e à tela do editor). Textos com gid: 'titulo', 'nota',
    'v<k>:titulo', valores 'v<k>:b<barra>'/'v<k>:p<x>_<y>'; eixos com gid 'v<k>'."""
    with _fonte():
        return _montar(m, razoes, vistas, plano, norma, metodo, combos, opcoes)


def _fonte():
    """Arial (como nas memórias do Word), se instalada, só dentro do bloco. Antes: rcParams["font.family"] global —
    toda figura do matplotlib feita depois (escala de cores do Word/SMath, gráficos) mudava de fonte e o PNG da
    escala guardado pelo conteúdo (nucleo/legenda_cache) saía diferente do feito na hora (25/dez)."""
    import matplotlib
    from matplotlib import font_manager
    arial = any(f.name == "Arial" for f in font_manager.fontManager.ttflist)
    return matplotlib.rc_context({"font.family": "Arial"} if arial else {})


def _classe_figura():
    from matplotlib.figure import Figure

    class _FiguraArial(Figure):
        """Desenha (PNG, tela do editor) com a mesma fonte da montagem: marcas da barra de cores nascem no draw."""

        def draw(self, renderer):
            with _fonte():
                return super().draw(renderer)
    return _FiguraArial


def _montar(m, razoes: dict, vistas, plano: str, norma: str, metodo: str, combos, opcoes):
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import BoundaryNorm, ListedColormap

    Figure = _classe_figura()
    op = opcoes_completas(opcoes)
    if plano == "auto":
        plano = plano_automatico(m)
    vistas = vistas_padrao(m, razoes, plano) if vistas is None else vistas
    n = max(len(vistas), 1)
    larg_cm = op["largura_cm"] or (6.2 * n + 1.4) * 2.54
    fig = Figure(figsize=(larg_cm / 2.54, op["altura_cm"] / 2.54))
    fs, pos, txt = op["fs"], op["posicoes"], op["textos"]
    topo = 0.84 if op["titulo"] else 0.9
    cb = op["barra_cores"]
    gs = fig.add_gridspec(1, n + (1 if cb else 0), width_ratios=[1.0] * n + ([0.045] if cb else []), wspace=0.12,
                          left=0.02, right=0.93 if cb else 0.98, top=topo, bottom=0.12)
    for k, v in enumerate(vistas):
        ax = fig.add_subplot(gs[0, k])
        ax.set_gid(f"v{k}")
        _desenhar_vista(ax, m, razoes, v.get("barras"), v.get("plano", plano), v["titulo"], fs, k, op)
    if cb:
        umax = max([1.2] + [float(x) for x in razoes.values()])
        cmap = ListedColormap(CORES)
        sm = ScalarMappable(norm=BoundaryNorm([0.0] + LIMITES + [umax], cmap.N), cmap=cmap)
        cax = fig.add_subplot(gs[0, n])
        cbar = fig.colorbar(sm, cax=cax, ticks=[0.0] + LIMITES)
        cbar.ax.set_yticklabels(["0"] + [br(x, 1) for x in LIMITES])
        cbar.set_label(txt.get("barra", f"U ({norma}, {metodo})"), fontsize=fs + 1)
    if op["titulo"]:
        t = fig.text(*pos.get("titulo", (0.5, 0.97)), op["titulo"], ha="center", va="top", fontsize=fs + 5,
                     fontweight="bold")
        t.set_gid("titulo")
    nota = txt.get("nota", f"Valor = índice de utilização máximo da barra na envoltória {texto_combos(combos)}. "
                           "Triângulos = apoios; círculo = pilar vertical.")
    t = fig.text(*pos.get("nota", (0.01, 0.025)), nota, fontsize=fs, color="#333333")
    t.set_gid("nota")
    return fig


def figura_utilizacao(m, razoes: dict, arquivo, vistas: list[dict] | None = None, plano: str = "auto",
                      norma: str = "AISC 360-16", metodo: str = "ASD", combos=(), dpi: int | None = None,
                      opcoes: dict | None = None) -> Path:
    """Grava a figura (PNG; .svg/.pdf pela extensão). razoes = {barra: U}. vistas = [{'titulo', 'barras' (None =
    todas), 'plano' opcional}]; padrão: vista geral e, em modelo grande, o detalhe da região de maior U."""
    fig = montar_figura(m, razoes, vistas, plano, norma, metodo, combos, opcoes)
    arquivo = Path(arquivo)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    from nucleo.idioma.documentos import traduzir_figura
    traduzir_figura(fig)                               # outro idioma: títulos e legendas
    fig.savefig(arquivo, dpi=dpi or opcoes_completas(opcoes)["dpi"], facecolor="white")
    return arquivo


def barras_na_caixa(m, plano: str, u0: float, u1: float, v0: float, v1: float) -> list:
    """Barras com as duas pontas dentro do retângulo (coordenadas do plano da figura: XY → x, y; XZ → x, z…)."""
    a, c = EIXOS[plano]
    lo_u, hi_u, lo_v, hi_v = min(u0, u1), max(u0, u1), min(v0, v1), max(v0, v1)

    def dentro(q):
        return lo_u - 1e-6 <= q[a] <= hi_u + 1e-6 and lo_v - 1e-6 <= q[c] <= hi_v + 1e-6
    return [f for f, b in m.barras.items() if dentro(m.juntas[b["i"]]) and dentro(m.juntas[b["j"]])]


def barras_do_grupo(m, grupo: str) -> list:
    return [f for f in m.grupos.get(grupo, []) if f in m.barras]


def vista_detalhe(m, razoes: dict, fonte: dict) -> dict | None:
    """Detalhe escolhido pelo usuário → {'titulo', 'barras'}. fonte = {'tipo': 'grupo'|'caixa'|'barras'|'maior_u',
    'titulo', ...}. None se não sobrar barra."""
    t = fonte["tipo"]
    if t == "grupo":
        fs = barras_do_grupo(m, fonte["grupo"])
    elif t == "caixa":
        fs = barras_na_caixa(m, fonte.get("plano", "XY"), *fonte["caixa"])
    elif t == "barras":
        fs = [f for f in fonte["barras"] if f in m.barras]
    elif t == "maior_u":
        fs = regiao_mais_solicitada(m, razoes, fonte.get("fracao", 0.18), minimo=1) or []
    else:
        raise ValueError(f"detalhe desconhecido: {t}")
    return {"titulo": fonte.get("titulo") or "Detalhe", "barras": fs} if fs else None
