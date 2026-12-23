"""Cargas e fixações por clique (pedido de 17/dez; 18/dez: um painel só — o botão Cargas ▾ e a Fixação abrem este
painel, que substituiu o PropertyManager antigo de força nos nós, distribuída e fixação). O usuário escolhe o tipo
(força no nó, momento no nó, carga distribuída na barra, carga concentrada na barra a uma distância, apoio), o padrão,
a direção e o valor, e clica nos nós/barras da vista. Aqui fica a parte sem Qt: o que cada tipo pede, a prévia (setas
com o valor, antes de confirmar) e a gravação no modelo — pelas funções do modelador (carga_nodal,
carga_distribuida, definir_apoio, definir_atrito), para não duplicar regra.

Além do valor numa direção: componentes (Fx Fy Fz Mx My Mz de uma vez), "total repartido" entre os selecionados,
pressão × área (distribuída), trecho da barra, carga segundo a norma (nucleo/cargas_norma), apoio deslizante com
atrito e edição de uma carga/fixação que já existe (nucleo/carga_clique_editar).

Unidades na tela: kN, kN/m, kN·m, mm, m². No modelo: N, N/mm (= kN/m), N·mm."""
from __future__ import annotations

import copy

import numpy as np

from nucleo.edicao.constantes import APOIOS
from nucleo.sap.modelo_sap import GDL, CargaBarra, CargaPonto, Padrao

TIPOS = {"no": "Força no nó", "momento": "Momento no nó", "dist": "Distribuída na barra",
         "ponto": "Concentrada na barra", "apoio": "Apoio (fixação)", "sapata": "Sapata (fundação)"}
ALVO = {"no": "nos", "momento": "nos", "apoio": "nos", "dist": "barras", "ponto": "barras", "sapata": "nos"}
# direção na tela → (eixo global, sinal); "Gravity" = −Z, como o SAP2000
DIRECOES = {"Gravity": "Gravidade (−Z)", "-Z": "−Z global", "Z": "+Z global", "X": "+X global", "-X": "−X global",
            "Y": "+Y global", "-Y": "−Y global"}
COMP = "comp"                                    # direção "Componentes": Fx Fy Fz Mx My Mz de uma vez
COMPONENTES = {"no": ("fx", "fy", "fz", "mx", "my", "mz"), "momento": ("mx", "my", "mz"),
               "dist": ("fx", "fy", "fz"), "ponto": ("fx", "fy", "fz")}     # barra: qx qy qz / Px Py Pz (23/dez)
EIXOS = {"X": np.array([1.0, 0, 0]), "Y": np.array([0, 1.0, 0]), "Z": np.array([0, 0, 1.0])}
UNIDADE = {"no": "kN", "momento": "kN·m", "dist": "kN/m", "ponto": "kN"}
REPARTE = {"item": "Por item", "total": "Total repartido", "pressao": "Pressão × área"}
# acima disso o valor é suspeito (provável N digitado como kN, ou mm como m) — só aviso
LIMITE = {"no": 5000.0, "momento": 5000.0, "dist": 500.0, "ponto": 5000.0}
APOIO_PERSONALIZADO = "Personalizado"
NORMA = ("no", "dist")                           # tipos que aceitam a carga segundo a norma


def alvo(tipo: str) -> str:
    """"nos" ou "barras": o que o clique escolhe."""
    return ALVO[tipo]


def vetor(direcao: str) -> np.ndarray:
    """Direção da tela ("Gravity", "X", "-Y"…) → vetor unitário global."""
    if direcao == "Gravity":
        return -EIXOS["Z"]
    sinal = -1.0 if direcao.startswith("-") else 1.0
    return sinal * EIXOS[direcao.lstrip("-")]


def gdl_de_texto(txt: str) -> tuple:
    """"U1 U2 U3 R3" → (True, True, True, False, False, True). Aceita vírgula, espaço, minúsculas."""
    ks = {t.strip().upper() for t in str(txt).replace(",", " ").replace(";", " ").split() if t.strip()}
    ruins = ks - set(GDL)
    if ruins:
        raise ValueError(f"grau de liberdade desconhecido: {', '.join(sorted(ruins))} (use U1 U2 U3 R1 R2 R3)")
    return tuple(g in ks for g in GDL)


def restricao(par: dict) -> tuple:
    """Graus de liberdade presos do apoio: o tipo pronto ou, em Personalizado, o texto "U1 U2 …". Com atrito as
    translações ficam presas (o contato decide na análise)."""
    nome = par.get("apoio", "Engaste")
    r = gdl_de_texto(par.get("gdl", "")) if nome == APOIO_PERSONALIZADO else tuple(APOIOS[nome])
    if par.get("atrito") and any(r):
        r = (True, True, True) + tuple(r[3:])
    return r


def comprimento(m, f: int) -> float:
    b = m.barras[f]
    return float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))


def distancia(m, f: int, par: dict) -> float:
    """Distância (mm, a partir do nó I) da carga concentrada: absoluta ou fração do comprimento."""
    L = comprimento(m, f)
    d = float(par.get("dist", 0.0))
    return d * L if par.get("medida") == "rel" else d


def carga_norma(par: dict):
    """CargaNorma escolhida (par["norma"] = id) ou None = valor digitado."""
    if not par.get("norma"):
        return None
    from nucleo import cargas_norma as CN
    c = CN.POR_ID.get(par["norma"])
    if c is None:
        raise ValueError(f"carga da norma desconhecida: {par['norma']}")
    return c


def _modo(par: dict) -> str:
    from nucleo.carga_direcoes import modo
    return modo(par)


def _f(par: dict, k: str, padrao: float = 0.0) -> float:
    return float(par.get(k, padrao) or 0.0)


def forca_no(tipo: str, sel, par: dict) -> np.ndarray:
    """Vetor [Fx Fy Fz Mx My Mz] (N, N·mm) que CADA nó recebe: direção × valor, componentes ou a força fixa da
    norma; "total repartido" divide pelo nº de nós."""
    F = np.zeros(6)
    c = carga_norma(par) if tipo == "no" else None
    if c is not None:
        from nucleo import cargas_norma as CN
        P = CN.pontual_fixa(c)
        if P is None:
            raise ValueError(f"{c.norma} {c.item} depende do vão: aplique na barra (Distribuída na barra)")
        F[:3] = vetor(par.get("direcao", "Gravity")) * P * 1e3
        return F
    if _modo(par) == "comp":
        for i, k in enumerate(("fx", "fy", "fz", "mx", "my", "mz")):
            if k in COMPONENTES[tipo]:
                F[i] = _f(par, k) * (1e3 if i < 3 else 1e6)
    else:
        d, v = vetor(par.get("direcao", "Gravity")), _f(par, "valor")
        if tipo == "no":
            F[:3] = d * v * 1e3
        else:
            F[3:] = d * v * 1e6
    if par.get("reparte") == "total" and len(sel) > 1:
        F = F / len(sel)
    return F


def trechos(m, sel, par: dict) -> dict:
    """Distribuída digitada: {barra: (a, b, qa, qb)} em mm e kN/m, no sentido da direção da tela. Total repartido:
    força total (kN) ÷ soma dos comprimentos; pressão × área: F = p·A, F/n em cada barra (uniforme)."""
    sel = [f for f in sel if f in m.barras]
    v = _f(par, "valor")
    vb = _f(par, "valor_fim", v) if par.get("variavel") else v
    rep, n = par.get("reparte", "item"), len(sel)
    Ltot = sum(comprimento(m, f) for f in sel) or 1.0
    out = {}
    for f in sel:
        L = comprimento(m, f)
        if rep == "total":
            q = v * 1e3 / Ltot
            out[f] = (0.0, L, q, q)
        elif rep == "pressao":
            q = v * _f(par, "area", 1.0) / max(n, 1) * 1e3 / L
            out[f] = (0.0, L, q, q)
        elif par.get("trecho"):
            a, b = _f(par, "a"), _f(par, "b", L)
            if not -0.5 <= a < b <= L + 0.5:
                raise ValueError(f"trecho de {a:g} a {b:g} mm fora da barra {f} (L = {L:.0f} mm)")
            out[f] = (max(a, 0.0), min(b, L), v, vb)
        else:
            out[f] = (0.0, L, v, vb)
    return out


def pontos(m, sel, par: dict) -> dict:
    """Concentrada: {barra: (x mm, P kN)}; "total repartido" divide P pelo nº de barras."""
    sel = [f for f in sel if f in m.barras]
    P = _f(par, "valor") / (len(sel) if par.get("reparte") == "total" and sel else 1)
    out = {}
    for f in sel:
        x, L = distancia(m, f, par), comprimento(m, f)
        if not -0.5 <= x <= L + 0.5:
            raise ValueError(f"distância {x:g} mm fora da barra {f} (L = {L:.0f} mm)")
        out[f] = (min(max(x, 0.0), L), P)
    return out


def avisos_parametros(tipo: str, par: dict) -> list[str]:
    """Problemas do que foi digitado antes de aplicar: valor zero, valor acima do plausível (unidade trocada?)."""
    if tipo == "apoio":
        av = [] if any(restricao(par)) else ["nenhum grau de liberdade preso: o apoio será RETIRADO dos nós"]
        return av + (["μ tem de ser maior que zero"] if par.get("atrito") and not _f(par, "mu") > 0 else [])
    if tipo == "sapata":                         # dados conferidos por nucleo/sapatas_dados.normalizar
        try:
            from nucleo.sapatas_dados import normalizar
            normalizar(par.get("sapata"))
        except ValueError as e:
            return [str(e)]
        return []
    if tipo in NORMA and par.get("norma"):
        return []
    if _modo(par) == "comp" and tipo in COMPONENTES:
        return [] if any(_f(par, k) for k in COMPONENTES[tipo]) else ["todos os componentes são zero"]
    out = []
    v = _f(par, "valor")
    if v == 0 and not (tipo == "dist" and par.get("variavel") and _f(par, "valor_fim")):
        out.append("valor zero")
    vmax = max(abs(v), abs(_f(par, "valor_fim")) if par.get("variavel") else 0.0)
    if vmax > LIMITE[tipo] and par.get("reparte") != "pressao":
        out.append(f"{vmax:g} {UNIDADE[tipo]} é muito alto — unidade trocada (N em vez de kN)?")
    if tipo == "ponto" and par.get("medida") == "rel" and not 0 <= _f(par, "dist") <= 1:
        out.append("distância relativa fora de 0–1")
    if tipo == "dist" and par.get("reparte") == "pressao" and not _f(par, "area") > 0:
        out.append("área carregada zero")
    return out


def _seta(ponto, d, valor, comp, texto, **extra) -> dict:
    """Seta com a ponta no ponto, no sentido d × sinal do valor, de comprimento comp."""
    s = d * (np.sign(valor) or 1.0)
    return {"ponto": ponto - s * comp, "vetor": s * comp, "texto": texto, **extra}


def previa(m, tipo: str, sel, par: dict, tam: float = 1000.0) -> list[dict]:
    """O que seria aplicado: [{"ponto", "vetor" (comprimento de desenho), "texto", "no"/"barra"}]. tam = tamanho
    do modelo (escala das setas). Apoio: [{"no", "restricao"}]. Entidades que não existem mais ficam de fora."""
    if tipo == "sapata":                         # prévia da sapata: sólidos (interface/janela/sapata_vista)
        return []
    if tipo == "apoio":
        r = restricao(par)
        return [{"no": j, "ponto": np.asarray(m.juntas[j], float), "restricao": r} for j in sel if j in m.juntas]
    comp = 0.12 * tam
    if tipo in ("no", "momento"):
        nos = [j for j in sel if j in m.juntas]
        F = forca_no(tipo, nos, par)
        forca = bool(np.any(F[:3]))
        V = F[:3] / 1e3 if forca else F[3:] / 1e6
        mod = float(np.linalg.norm(V))
        if not mod:
            return []
        txt = f"{_fmt(mod)} {'kN' if forca else 'kN·m'}"
        return [_seta(np.asarray(m.juntas[j], float), V / mod, 1.0, comp, txt, no=j, momento=not forca)
                for j in nos]
    from nucleo.carga_direcoes import entradas
    out = []
    for e in entradas(m, tipo, sel, par):
        f = e[1]
        b = m.barras[f]
        pi, pj = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
        u = (pj - pi) / (float(np.linalg.norm(pj - pi)) or 1.0)
        if e[0] == "pontual":
            x, P = e[3], e[4] / 1e3
            out.append(_seta(pi + u * x, e[2], P, comp, f"{_fmt(abs(P))} kN @ {_fmt(x, 0)} mm", barra=f))
            continue
        a, bb, qa, qb = e[3]
        mesmo = qa * qb >= 0                       # mesmo sinal: o valor sem sinal (a seta já dá o sentido)
        va, vb = (abs(qa), abs(qb)) if mesmo else (qa, qb)
        for k, x in enumerate(np.linspace(a, bb, 5)):
            q = qa + (qb - qa) * (x - a) / max(bb - a, 1e-9)
            cq = (0.05 + 0.05 * abs(q) / max(abs(qa), abs(qb), 1e-9)) * tam
            txt = (f"{_fmt(va)}" + (f" a {_fmt(vb)}" if qb != qa else "") + " kN/m") if k == 2 else ""
            out.append(_seta(pi + u * x, e[2], q, cq, txt, barra=f))
    return out


def aplicar(m, tipo: str, sel, par: dict, editando=None) -> str:
    """Grava no modelo (padrão par["padrao"], criado se não existir). Devolve a mensagem do log; ValueError se não
    der (nada selecionado, valor zero, fora da barra, entidade que sumiu) — e aí o modelo fica como estava.
    editando = chave da árvore (("nodal", p, k), ("dist", p, k), ("pontual", p, k), ("fixacao", j)): a carga /
    fixação antiga sai e a nova entra (pode trocar o padrão, os nós ou as barras)."""
    if editando is None:
        return _aplicar(m, tipo, sel, par)
    from nucleo import carga_clique_editar as E
    antes = copy.deepcopy((m.padroes, m.restricoes, m.atrito, m.chumbadores))
    try:
        E.retirar(m, editando, sel)
        return _aplicar(m, tipo, sel, par) + " (editada)"
    except ValueError:
        for atual, velho in zip((m.padroes, m.restricoes, m.atrito, m.chumbadores), antes):
            atual.clear()
            atual.update(velho)
        raise


def _aplicar(m, tipo: str, sel, par: dict) -> str:
    from nucleo.edicao.links_cargas import definir_apoio, definir_atrito
    sel = list(dict.fromkeys(sel))
    if not sel:
        raise ValueError("Nada selecionado: clique nos " + ("nós" if ALVO[tipo] == "nos" else "barras") + " na vista.")
    falta = [e for e in sel if e not in (m.juntas if ALVO[tipo] == "nos" else m.barras)]
    if falta:
        raise ValueError(f"{'Nó(s)' if ALVO[tipo] == 'nos' else 'Barra(s)'} que não existe(m) mais: "
                         f"{', '.join(map(str, falta))}")
    if tipo == "sapata":                         # sapata isolada nos apoios clicados (nucleo/sapatas, 22/dez)
        from nucleo.sapatas import aplicar_clique
        return aplicar_clique(m, sel, par)
    if tipo == "apoio":
        r = restricao(par)
        mu = _f(par, "mu") if par.get("atrito") and any(r) else None
        if mu is not None and not mu > 0:
            raise ValueError("o coeficiente de atrito μ tem de ser maior que zero")
        from nucleo import chumbadores as CH
        ch = CH.normalizar(par.get("chumb")) if par.get("chumbador") and any(r) else None   # erro antes de mudar
        for j in sel:
            definir_apoio(m, j, r)
            if any(r):
                definir_atrito(m, j, mu)
                CH.definir(m, j, ch)
        nome = next((k for k, v in APOIOS.items() if tuple(v) == r), " ".join(g for g, x in zip(GDL, r) if x))
        nome = f"deslizante com atrito μ = {_fmt(mu)}" if mu is not None else nome
        auto = ch and ch["auto"] and ch["produto"] != "todos"             # "todos" já diz automático no texto
        nome += f", chumbador {CH.texto(ch)}" + (" (automático)" if auto else "") if ch else ""
        return f"Apoio {nome} em {len(sel)} nó(s): {', '.join(map(str, sel))}"
    p = str(par.get("padrao", "")).strip().replace(" ", "_")
    if not p:
        raise ValueError("Escolha ou digite o padrão de carga.")
    from nucleo.carga_direcoes import entradas
    dirn = par.get("direcao", "Gravity")
    rot = _rotulo_direcao(m, par)
    c = carga_norma(par) if tipo in NORMA else None
    ents = entradas(m, tipo, sel, par)             # tudo calculado e conferido ANTES de mexer no modelo
    if c is None and not any(np.any(e[2]) if e[0] == "nodal" else (any(e[3][2:]) if e[0] == "dist" else e[4])
                             for e in ents):
        raise ValueError("Todos os componentes são zero." if _modo(par) == "comp" else
                         "Valor zero: digite o valor da carga.")
    novo = p not in m.padroes
    if novo:
        m.padroes[p] = Padrao(p)
    n = len(sel)
    if c is not None and tipo == "dist":
        from nucleo import cargas_norma as CN
        memos = CN.aplicar(m, p, sel, c, par.get("cn_par") or {}, dirn)
        return f"{p}: {c.norma} {c.item} — {c.titulo} ({rot}). " + "; ".join(memos) + (" — padrão novo" if novo else "")
    gravar(m, p, ents)
    if c is not None:
        F = ents[0][2]
        msg = f"{p}: {c.norma} {c.item} — {c.titulo}: {_fmt(F[:3] @ vetor(dirn) / 1e3)} kN ({rot}) em {n} nó(s)"
    elif tipo in ("no", "momento"):
        msg = f"{p}: {TIPOS[tipo].lower()} " + _texto_F(ents[0][2]) + (f" ({rot})" if rot else "") + f" em {n} nó(s)"
    elif tipo == "dist":
        e0 = ents[0]
        a, b, qa, qb = e0[3]
        varia = len({round(e[3][2], 9) for e in ents}) > 1 and _modo(par) != "comp"
        msg = (f"{p}: {_fmt(abs(qa))}" + (f" a {_fmt(abs(qb))}" if qb != qa else "") + " kN/m" if _modo(par) != "comp"
               else f"{p}: " + _texto_comp(par, "kN/m"))
        msg += (" (por barra: varia com o comprimento)" if varia else "") + (f" ({rot})" if rot else "")
        msg += f" em {n} barra(s)"
        if par.get("reparte") == "pressao":
            Ft = _f(par, "valor") * _f(par, "area")
            msg += (f" — pressão {_fmt(_f(par, 'valor'))} kN/m² × {_fmt(_f(par, 'area'))} m² = {_fmt(Ft)} kN, "
                    f"{_fmt(Ft / n)} kN em cada uma das {n} barra(s)")
    else:
        P = _texto_comp(par, "kN") if _modo(par) == "comp" else f"{_fmt(abs(ents[0][4]) / 1e3)} kN"
        msg = f"{p}: {P}" + (f" ({rot})" if rot else "") + f" concentrada em {n} barra(s)"
    return msg + (" — padrão novo" if novo else "")


def gravar(m, p: str, ents) -> None:
    """Grava as entradas (nucleo/carga_direcoes.entradas) no padrão p, que já existe."""
    from nucleo.linha_tempo import carga
    pad = m.padroes[p]
    for e in ents:
        if e[0] == "nodal":
            pad.nos.append((e[1], np.asarray(e[2], float).reshape(6).copy()))
        elif e[0] == "dist":
            pad.barras.append(CargaBarra(e[1], np.asarray(e[2], float).copy(), [tuple(map(float, e[3]))]))
        else:
            pad.pontos.append(CargaPonto(e[1], np.asarray(e[2], float).copy(), float(e[3]), float(e[4])))
    carga(m, p)


def _rotulo_direcao(m, par: dict) -> str:
    """Texto da direção no log: "−X global", "+2 local", "normal ao Plano XY…"; componentes: vazio."""
    from nucleo import carga_direcoes as CD
    md = CD.modo(par)
    if md == "comp":
        return "local" if par.get("sistema") == "local" else ""
    if md == "plano":
        v = CD.vetor_plano(m, par)
        s = "normal ao" if par.get("sentido", "normal") == "normal" else f"a {_fmt(_f(par, 'ang'))}° no"
        return f"{s} {par.get('plano') or next(iter(CD.planos(m)))}, direção {CD.texto_vetor(v)}"
    d = str(par.get("direcao", "Gravity"))
    return DIRECOES.get(d) or CD.LOCAIS.get(d, d)


def _texto_comp(par: dict, un: str) -> str:
    eixos = ("1", "2", "3") if par.get("sistema") == "local" else ("x", "y", "z")
    letra = "q" if un == "kN/m" else "P"
    return ", ".join(f"{letra}{e} = {_fmt(_f(par, k))}" for e, k in zip(eixos, ("fx", "fy", "fz")) if _f(par, k)) + \
        f" {un}"


def _texto_F(F) -> str:
    f = ", ".join(f"{e} = {_fmt(v / 1e3)}" for e, v in zip(("Fx", "Fy", "Fz"), F[:3]) if abs(v) > 1e-9)
    mo = ", ".join(f"{e} = {_fmt(v / 1e6)}" for e, v in zip(("Mx", "My", "Mz"), F[3:]) if abs(v) > 1e-9)
    return "; ".join(x for x in (f and f + " kN", mo and mo + " kN·m") if x)


def _fmt(v: float, casas: int = 3) -> str:
    return f"{float(v):.{casas}f}".rstrip("0").rstrip(".").replace(".", ",") if casas else f"{float(v):.0f}"
