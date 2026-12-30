"""Folhas do detalhamento como as abas de folha do SOLIDWORKS e as vistas que o usuário insere nelas.

Folhas (estado "folhas", na ordem das abas): [{"id", "tipo", "nome", "formato", "escala"}]
    tipo     — "conjunto" (isométrica + lista de corte + balões), "vistas" (frontal, superior e lateral cotadas),
               "geral" (prancha geral: pórtico, isométrica, superior, lateral, eixos e quantidades — nucleo/detalhe/
               geral), "unica" (ortogonais + isométrica + listas numa folha só — nucleo/detalhe/unica) ou
               "branca" (só o que o usuário insere); estado sem folhas = as automáticas: f1 conjunto, f2 vistas,
               f3 geral (PADRAO) ou, quando tudo cabe numa folha, f1 única + f3 geral (PADRAO_UNICA)
    nome     — o da aba ("" = "Folha n")
    formato  — "A0" … "A4", sufixo R = retrato ("A3R"); None = o padrão do detalhamento
    escala   — escala da folha (1:n): a das vistas sem escala própria; None = automática
A lista de corte que não cabe na folha de conjunto continua em folhas "lista" logo depois dela (automáticas).

Vistas do usuário (estado "vistas_usuario"): [{"id", "tipo", "folha", "pos", "pai"}] — tipo de projecao.NOMES;
pai = vista de onde foi projetada (Vista projetada do SOLIDWORKS: fica alinhada com ela). As edições de qualquer
vista (automática ou do usuário) ficam em estado["vistas"][id]: pos, escala, titulo, ocultas (barras escondidas),
apagada (automática apagada), alinhada (False = solta do pai)."""
from __future__ import annotations

import numpy as np

from nucleo.detalhe import formatos as F, projecao as P

TIPOS_FOLHA = ("conjunto", "vistas", "geral", "branca", "unica")
PADRAO = ({"id": "f1", "tipo": "conjunto"}, {"id": "f2", "tipo": "vistas"}, {"id": "f3", "tipo": "geral"})
PADRAO_UNICA = ({"id": "f1", "tipo": "unica"}, {"id": "f3", "tipo": "geral"})
# nome da folha no carimbo quando o usuário não deu nome (a aba continua "Folha n")
NOME_TIPO = {"conjunto": "Conjunto", "vistas": "Vistas ortogonais", "geral": "Prancha geral", "lista": "Lista de corte",
             "unica": "Conjunto e vistas", "detalhes": "Detalhes",
             "ligacoes": "Detalhes de ligação", "trelicas": "Detalhes de treliça"}
PAIS_AUTO = {"superior": "frontal", "lateral": "frontal"}      # alinhadas com a frontal na folha 2
# Vista projetada (1º diedro): (tipo do pai, lado onde se clica) → tipo da vista nova
PROJETADA = {("frontal", "d"): "lateral", ("frontal", "e"): "lateral_dir", ("frontal", "b"): "superior",
             ("frontal", "c"): "inferior", ("lateral", "d"): "posterior", ("lateral", "e"): "frontal",
             ("lateral_dir", "d"): "frontal", ("lateral_dir", "e"): "posterior", ("posterior", "d"): "lateral_dir",
             ("posterior", "e"): "lateral", ("superior", "c"): "frontal", ("inferior", "b"): "frontal"}


def registros(est: dict, padrao=None) -> list[dict]:
    """Folhas do estado; sem folhas, as automáticas (padrao = a lista que a geração escolheu, Desenho.padrao)."""
    fs = [f for f in est.get("folhas") or [] if isinstance(f, dict) and f.get("id")
          and f.get("tipo") in TIPOS_FOLHA]
    return fs or [dict(f) for f in (padrao or PADRAO)]


def prefixos(regs: list[dict]) -> dict:
    """{id da folha: prefixo dos ids das suas vistas automáticas}. A folha padrão do tipo (f1 conjunto, f2 vistas,
    f3 geral; sem ela, a 1ª do tipo) fica sem prefixo; as outras do mesmo tipo (ex.: Nova folha › Prancha geral com
    a f3 já aberta) usam "<id>/" — sem isso as duas tinham as mesmas vistas ("g:iso"…) e mover, mudar a escala,
    editar cotas ou apagar a vista de uma mexia na outra (erros-44)."""
    pad = {f["tipo"]: f["id"] for f in PADRAO + PADRAO_UNICA}
    tem = {str(r.get("id")) for r in regs}
    livre = {t for t, i in pad.items() if i not in tem}
    out = {}
    for r in regs:
        fid, t = str(r.get("id")), r.get("tipo")
        if t not in pad or fid == pad[t]:
            out[fid] = ""
        elif t in livre:
            livre.discard(t)
            out[fid] = ""
        else:
            out[fid] = f"{fid}/"
    return out


def base(vid) -> str:
    """Id da vista automática sem o prefixo da folha ("f4/g:iso" → "g:iso")."""
    return str(vid).rsplit("/", 1)[-1]


def fixar(est: dict, padrao=None) -> list[dict]:
    """Antes de mexer nas folhas: grava a lista padrão no estado (se ainda não estava) e a devolve."""
    rs = registros(est, padrao)
    if rs != est.get("folhas"):
        est["folhas"] = rs
    return est["folhas"]                    # o mesmo objeto a cada chamada (quem guardou a lista continua valendo)


def novo_id(est: dict, prefixo: str = "f") -> str:
    usados = {str(f.get("id")) for f in est.get("folhas") or []} | {str(v.get("id")) for v in
                                                                     est.get("vistas_usuario") or []}
    usados |= {f["id"] for f in PADRAO}
    k = 1
    while f"{prefixo}{k}" in usados:
        k += 1
    return f"{prefixo}{k}"


def formato(est: dict, r: dict) -> str:
    f = r.get("formato") or est.get("formato") or F.PADRAO
    return f if f in F.FORMATOS else F.PADRAO


def nome(r: dict, numero: int) -> str:
    from nucleo import idioma as I
    return str(r.get("nome") or "").strip() or f"{I.t('Folha')} {numero}"


def titulo(r: dict, tipo: str) -> str:
    """Nome da folha no carimbo: o dado pelo usuário ou o do tipo."""
    from nucleo import idioma as I
    return str(r.get("nome") or "").strip() or (I.t(NOME_TIPO[tipo]) if tipo in NOME_TIPO else "")


def lado(dx: float, dy: float) -> str:
    """Lado do clique em relação ao pai: d(ireita), e(squerda), c(ima), b(aixo)."""
    return ("d" if dx > 0 else "e") if abs(dx) >= abs(dy) else ("c" if dy > 0 else "b")


def projetada(tipo_pai: str, dx: float, dy: float) -> str | None:
    return PROJETADA.get((tipo_pai, lado(dx, dy)))


def filtrar(geo: P.VistaGeo, ocultas) -> P.VistaGeo:
    """A vista sem as barras ocultas (Ocultar barras na vista)."""
    oc = set(ocultas or ())
    if not oc:
        return geo
    keep = np.array([f not in oc for f in geo.barras], bool)
    if keep.all():
        return geo
    dono = np.asarray(geo.dono, int)
    kc = keep[dono] if len(dono) else np.zeros(0, bool)
    fs = [f for f, k in zip(geo.barras, keep) if k]
    return P.VistaGeo(geo.nome, geo.eixos[keep], geo.contorno[kc], fs, {f: geo.meio[f] for f in fs}, geo.caixa,
                      dono=np.cumsum(keep)[dono[kc]] - 1 if len(dono) else dono)


def alinhar(vistas: list, ed: dict) -> None:
    """Vista com pai na mesma folha (e não solta): mesma escala do pai (sem escala própria) e o eixo comum preso —
    em baixo/em cima o x, ao lado o y (como a vista projetada do SOLIDWORKS: arrastar o pai leva a filha)."""
    por_id = {v.id: v for v in vistas}
    for v in vistas:
        pai = por_id.get(v.pai or "")
        e = ed.get(v.id) or {}
        if pai is None or e.get("alinhada") is False or pai.nome == "iso" or v.nome == "iso":
            continue
        if not e.get("escala"):
            v.escala = pai.escala
        rv, uv = P.base(v.nome)
        rp, up = P.base(pai.nome)
        if float(rv @ rp) > 0.999:
            v.cx, v.trava = pai.cx, "x"
            v.centro = (pai.centro[0], v.centro[1])
        elif float(uv @ up) > 0.999:
            v.cy, v.trava = pai.cy, "y"
            v.centro = (v.centro[0], pai.centro[1])
