"""Carga por clique (pedido de 17/dez): o usuário escolhe o tipo (força no nó, momento no nó, carga distribuída na
barra, carga concentrada na barra a uma distância, apoio), o padrão, a direção e o valor, e clica nos nós/barras da
vista. Aqui fica a parte sem Qt: o que cada tipo pede, a prévia (setas com o valor, antes de confirmar) e a gravação
no modelo — pelas mesmas funções do modelador que o PropertyManager usa (carga_nodal, carga_distribuida,
definir_apoio), para não duplicar regra.

Unidades na tela: kN, kN/m, kN·m, mm. No modelo: N, N/mm (= kN/m), N·mm."""
from __future__ import annotations

import numpy as np

from nucleo.edicao.constantes import APOIOS
from nucleo.sap.modelo_sap import GDL, CargaPonto, Padrao

TIPOS = {"no": "Força no nó", "momento": "Momento no nó", "dist": "Distribuída na barra",
         "ponto": "Concentrada na barra", "apoio": "Apoio (fixação)"}
ALVO = {"no": "nos", "momento": "nos", "apoio": "nos", "dist": "barras", "ponto": "barras"}
# direção na tela → (eixo global, sinal); "Gravity" = −Z, como o SAP2000
DIRECOES = {"Gravity": "Gravidade (−Z)", "-Z": "−Z global", "Z": "+Z global", "X": "+X global", "-X": "−X global",
            "Y": "+Y global", "-Y": "−Y global"}
EIXOS = {"X": np.array([1.0, 0, 0]), "Y": np.array([0, 1.0, 0]), "Z": np.array([0, 0, 1.0])}
UNIDADE = {"no": "kN", "momento": "kN·m", "dist": "kN/m", "ponto": "kN"}
# acima disso o valor é suspeito (provável N digitado como kN, ou mm como m) — só aviso
LIMITE = {"no": 5000.0, "momento": 5000.0, "dist": 500.0, "ponto": 5000.0}
APOIO_PERSONALIZADO = "Personalizado"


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
    """Graus de liberdade presos do apoio: o tipo pronto ou, em Personalizado, o texto "U1 U2 …"."""
    nome = par.get("apoio", "Engaste")
    if nome == APOIO_PERSONALIZADO:
        return gdl_de_texto(par.get("gdl", ""))
    return tuple(APOIOS[nome])


def comprimento(m, f: int) -> float:
    b = m.barras[f]
    return float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))


def distancia(m, f: int, par: dict) -> float:
    """Distância (mm, a partir do nó I) da carga concentrada: absoluta ou fração do comprimento."""
    L = comprimento(m, f)
    d = float(par.get("dist", 0.0))
    return d * L if par.get("medida") == "rel" else d


def avisos_parametros(tipo: str, par: dict) -> list[str]:
    """Problemas do que foi digitado antes de aplicar: valor zero, valor acima do plausível (unidade trocada?)."""
    if tipo == "apoio":
        return [] if any(restricao(par)) else ["nenhum grau de liberdade preso: o apoio será RETIRADO dos nós"]
    v = float(par.get("valor", 0.0))
    out = []
    if v == 0 and not (tipo == "dist" and float(par.get("valor_fim", 0.0) or 0.0)):
        out.append("valor zero")
    vmax = max(abs(v), abs(float(par.get("valor_fim", 0.0) or 0.0)))
    if vmax > LIMITE[tipo]:
        out.append(f"{vmax:g} {UNIDADE[tipo]} é muito alto — unidade trocada (N em vez de kN)?")
    if tipo == "ponto" and par.get("medida") == "rel" and not 0 <= float(par.get("dist", 0.0)) <= 1:
        out.append("distância relativa fora de 0–1")
    return out


def previa(m, tipo: str, sel, par: dict, tam: float = 1000.0) -> list[dict]:
    """O que seria aplicado: [{"ponto", "vetor" (comprimento de desenho), "texto", "nos"/"barra"}]. tam = tamanho
    do modelo (escala das setas). Apoio: [{"no", "restricao"}]. Entidades que não existem mais ficam de fora."""
    out = []
    if tipo == "apoio":
        r = restricao(par)
        return [{"no": j, "ponto": np.asarray(m.juntas[j], float), "restricao": r} for j in sel if j in m.juntas]
    v = float(par.get("valor", 0.0))
    d = vetor(par.get("direcao", "Gravity"))
    comp = 0.12 * tam
    un = UNIDADE[tipo]
    txt = f"{_fmt(v)} {un}"
    if tipo in ("no", "momento"):
        for j in sel:
            if j in m.juntas:
                p = np.asarray(m.juntas[j], float)
                s = d * (np.sign(v) or 1.0)
                out.append({"no": j, "ponto": p - s * comp, "vetor": s * comp, "texto": txt, "momento": tipo == "momento"})
        return out
    for f in sel:
        if f not in m.barras:
            continue
        b = m.barras[f]
        pi, pj = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
        L = float(np.linalg.norm(pj - pi)) or 1.0
        u = (pj - pi) / L
        if tipo == "ponto":
            x = min(max(distancia(m, f, par), 0.0), L)
            s = d * (np.sign(v) or 1.0)
            out.append({"barra": f, "ponto": pi + u * x - s * comp, "vetor": s * comp,
                        "texto": f"{txt} @ {_fmt(x, 0)} mm"})
            continue
        vb = float(par.get("valor_fim", v) if par.get("variavel") else v)
        for k, x in enumerate(np.linspace(0.0, L, 5)):
            q = v + (vb - v) * x / L
            s = d * (np.sign(q) or 1.0)
            c = (0.05 + 0.05 * abs(q) / max(abs(v), abs(vb), 1e-9)) * tam
            out.append({"barra": f, "ponto": pi + u * x - s * c, "vetor": s * c,
                        "texto": (f"{_fmt(v)}" + (f" a {_fmt(vb)}" if vb != v else "") + f" {un}") if k == 2 else ""})
    return out


def aplicar(m, tipo: str, sel, par: dict) -> str:
    """Grava no modelo (padrão par["padrao"], criado se não existir). Devolve a mensagem do log; ValueError se não
    der (nada selecionado, valor zero, distância fora da barra, entidade que sumiu)."""
    from nucleo.edicao.links_cargas import carga_distribuida, carga_nodal, definir_apoio
    from nucleo.linha_tempo import carga
    sel = list(dict.fromkeys(sel))
    if not sel:
        raise ValueError("Nada selecionado: clique nos " + ("nós" if ALVO[tipo] == "nos" else "barras") + " na vista.")
    falta = [e for e in sel if e not in (m.juntas if ALVO[tipo] == "nos" else m.barras)]
    if falta:
        raise ValueError(f"{'Nó(s)' if ALVO[tipo] == 'nos' else 'Barra(s)'} que não existe(m) mais: "
                         f"{', '.join(map(str, falta))}")
    if tipo == "apoio":
        r = restricao(par)
        for j in sel:
            definir_apoio(m, j, r)
        nome = next((k for k, v in APOIOS.items() if tuple(v) == r), " ".join(g for g, x in zip(GDL, r) if x))
        return f"Apoio {nome} em {len(sel)} nó(s): {', '.join(map(str, sel))}"
    v = float(par.get("valor", 0.0))
    vb = float(par.get("valor_fim", v)) if tipo == "dist" and par.get("variavel") else v
    if v == 0 and vb == 0:
        raise ValueError("Valor zero: digite o valor da carga.")
    p = str(par.get("padrao", "")).strip().replace(" ", "_")
    if not p:
        raise ValueError("Escolha ou digite o padrão de carga.")
    novo = p not in m.padroes
    if novo:
        m.padroes[p] = Padrao(p)
    dirn = par.get("direcao", "Gravity")
    d = vetor(dirn)
    rot = DIRECOES.get(dirn, dirn)
    if tipo in ("no", "momento"):
        F = np.zeros(6)
        if tipo == "no":
            F[:3] = d * v * 1e3
        else:
            F[3:] = d * v * 1e6
        for j in sel:
            carga_nodal(m, p, j, F)
        msg = f"{p}: {TIPOS[tipo].lower()} {_fmt(v)} {UNIDADE[tipo]} ({rot}) em {len(sel)} nó(s)"
    elif tipo == "dist":
        nome, sinal = ("Gravity", 1.0) if dirn == "Gravity" else (dirn.lstrip("-"), -1.0 if dirn.startswith("-") else 1.0)
        for f in sel:
            carga_distribuida(m, p, f, nome, sinal * v, sinal * vb)
        msg = f"{p}: {_fmt(v)}" + (f" a {_fmt(vb)}" if vb != v else "") + f" kN/m ({rot}) em {len(sel)} barra(s)"
    else:
        for f in sel:
            x, L = distancia(m, f, par), comprimento(m, f)
            if not -0.5 <= x <= L + 0.5:
                raise ValueError(f"distância {x:g} mm fora da barra {f} (L = {L:.0f} mm)")
        for f in sel:
            x = min(max(distancia(m, f, par), 0.0), comprimento(m, f))
            m.padroes[p].pontos.append(CargaPonto(f, d.copy(), x, v * 1e3))
        carga(m, p)
        msg = f"{p}: {_fmt(v)} kN ({rot}) concentrada em {len(sel)} barra(s)"
    return msg + (" — padrão novo" if novo else "")


def _fmt(v: float, casas: int = 3) -> str:
    return f"{float(v):.{casas}f}".rstrip("0").rstrip(".").replace(".", ",") if casas else f"{float(v):.0f}"
