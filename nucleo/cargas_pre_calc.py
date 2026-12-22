"""Cargas pré-estabelecidas — contas e aplicação no modelo (a biblioteca está em nucleo/cargas_pre.py).

Conversões (unidades de tela: kN, m):
  γ (kN/m³) × espessura (m)            → kN/m² (revestimento, enchimento, camada)
  kN/m² × largura de influência (m)    → kN/m na barra
  kN/m² × área de influência (m²)      → kN no nó;   kN/m × comprimento de influência (m) → kN no nó
  kN/m² na área/chapa                   → carga de área (nucleo/edicao/areas.carga_area, N/mm² = kN/m² × 1e-3)
  kN na barra                           → concentrada no meio do vão
Vento simplificado (NBR 6123, 4.2 e 5.3.3): q = 0,613·Vk² (N/m²), Vk = V0·S1·S2·S3, S2 de
nucleo/vento_nbr6123.s2 (Tabelas 1 e 2); pressão = Cp (ou Ca) × q, o coeficiente digitado pelo usuário.

A gravação usa as mesmas regras do painel Cargas (nucleo/carga_clique.aplicar) e a carga de área do modelador:
o que se aplica aqui é carga comum (árvore, tabelas, .$2k), só o padrão novo já nasce com o tipo (Dead/Live/Wind)."""
from __future__ import annotations

from nucleo import cargas_pre as CP

ALVOS = {"barras": "Barras", "nos": "Nós", "areas": "Áreas / chapas"}
TIPO_PADRAO = {"DEAD": "Dead", "LIVE": "Live", "WIND": "Wind"}


def _f(v: float, c: int = 3) -> str:
    s = f"{float(v):.{c}f}".rstrip("0").rstrip(".")
    return (s or "0").replace(".", ",")


def valor_base(item: CP.ItemCarga, valor: float | None = None, espessura: float | None = None):
    """(valor, unidade, memória) do item com o valor/espessura editados: kN/m³ vira kN/m² pela espessura (m)."""
    v = item.valor if valor is None else float(valor)
    if item.unidade != "kN/m³":
        return v, item.unidade, f"{_f(v)} {item.unidade}"
    e = item.espessura if espessura is None else float(espessura)
    if not e > 0:
        raise ValueError("dê a espessura da camada (m) para transformar o peso específico em kN/m²")
    q = v * e
    return q, "kN/m²", f"γ = {_f(v)} kN/m³ × e = {_f(e)} m = {_f(q)} kN/m²"


def converter(v: float, un: str, alvo: str, largura: float = 1.0, area: float = 1.0, comprimento: float = 1.0):
    """(valor, unidade no alvo, memória). ValueError se a unidade não serve para o alvo."""
    if alvo == "barras":
        if un == "kN/m²":
            if not largura > 0:
                raise ValueError("a largura de influência tem de ser maior que zero")
            q = v * largura
            return q, "kN/m", f"{_f(v)} kN/m² × {_f(largura)} m de largura de influência = {_f(q)} kN/m"
        if un in ("kN/m", "kN"):
            return v, un, f"{_f(v)} {un}" + (" no meio do vão de cada barra" if un == "kN" else "")
    elif alvo == "nos":
        if un == "kN":
            return v, "kN", f"{_f(v)} kN em cada nó"
        if un == "kN/m²":
            if not area > 0:
                raise ValueError("a área de influência tem de ser maior que zero")
            P = v * area
            return P, "kN", f"{_f(v)} kN/m² × {_f(area)} m² de área de influência = {_f(P)} kN"
        if un == "kN/m":
            if not comprimento > 0:
                raise ValueError("o comprimento de influência tem de ser maior que zero")
            P = v * comprimento
            return P, "kN", f"{_f(v)} kN/m × {_f(comprimento)} m de comprimento de influência = {_f(P)} kN"
    elif alvo == "areas":
        if un == "kN/m²":
            return v, "kN/m²", f"{_f(v)} kN/m² na área"
        raise ValueError(f"carga em {un} não vai para área: aplique em barras ou nós")
    else:
        raise ValueError(f"alvo desconhecido: {alvo}")
    raise ValueError(f"unidade {un} não serve para {ALVOS[alvo].lower()}")


def vento(V0: float, S1: float, S3: float, categoria: str, classe: str, z: float, cp: float = 1.0):
    """(pressão kN/m², memória) — NBR 6123 4.2: Vk = V0·S1·S2·S3, q = 0,613·Vk²; pressão = Cp × q."""
    from nucleo import vento_nbr6123 as V
    if not V0 > 0:
        raise ValueError("V0 tem de ser maior que zero (isopletas, Figura 1)")
    S2, Vk, q = V.q_vento(float(z), float(V0), float(S1), categoria, classe, float(S3))
    p = cp * q / 1e3
    memo = (f"S2 = {_f(S2)} (cat. {categoria}, classe {classe}, z = {_f(z, 1)} m); Vk = {_f(V0, 1)} × {_f(S1, 2)} × "
            f"{_f(S2)} × {_f(S3, 2)} = {_f(Vk, 2)} m/s; q = 0,613 × Vk² = {_f(q / 1e3)} kN/m²; "
            f"Cp × q = {_f(cp, 2)} × {_f(q / 1e3)} = {_f(p)} kN/m²")
    return p, memo


def padrao_sugerido(m, item: CP.ItemCarga) -> str:
    """O padrão do modelo com o tipo do item (Dead/Live/Wind), senão o nome sugerido (DEAD, LIVE, WIND)."""
    tipo = TIPO_PADRAO.get(item.padrao, "")
    if item.padrao in getattr(m, "padroes", {}):
        return item.padrao
    for nome, p in getattr(m, "padroes", {}).items():
        if tipo and getattr(p, "tipo", "") == tipo:
            return nome
    return item.padrao


def _nome(p: str) -> str:
    return str(p or "").strip().replace(" ", "_")


def preparar_padrao(m, padrao: str, tipo: str) -> bool:
    """Cria o padrão (já com o tipo do SAP2000) se não existe. True = criou."""
    from nucleo.sap.modelo_sap import Padrao
    p = _nome(padrao)
    if not p:
        raise ValueError("Escolha ou digite o padrão de carga.")
    if p in m.padroes:
        return False
    m.padroes[p] = Padrao(p, tipo=TIPO_PADRAO.get(tipo, tipo if tipo in TIPO_PADRAO.values() else ""))
    return True


def parametros_painel(padrao: str, direcao: str, valor: float) -> dict:
    """Parâmetros no formato de nucleo/carga_clique (valor por item, barra inteira, sem norma)."""
    return {"padrao": _nome(padrao), "direcao": direcao or "Gravity", "valor": float(valor), "valor_fim": float(valor),
            "reparte": "item", "variavel": False, "trecho": False, "medida": "rel", "dist": 0.5, "area": 1.0}


def aplicar(m, alvo: str, ids, valor: float, unidade: str, padrao: str, direcao: str = "Gravity",
            tipo: str = "DEAD", origem: str = "") -> str:
    """Grava a carga já convertida (valor na unidade do alvo) em cada barra/nó/área. Mensagem do log; ValueError
    sem mudar nada se não der (sem seleção, valor zero, área que não existe)."""
    from nucleo import carga_clique as CC
    ids = list(dict.fromkeys(int(k) for k in ids))
    if not ids:
        raise ValueError(f"Nada escolhido: dê os números {'das áreas' if alvo == 'areas' else 'dos ' + alvo}.")
    if not float(valor):
        raise ValueError("Valor zero: ajuste o valor da carga.")
    if alvo == "areas":
        falta = [a for a in ids if a not in m.areas]
        if falta:
            raise ValueError(f"Área(s) que não existe(m): {', '.join(map(str, falta))}")
        if unidade != "kN/m²":
            raise ValueError(f"carga em {unidade} não vai para área")
    else:
        if unidade == "kN/m²":
            raise ValueError("converta antes: kN/m² × largura (barras) ou × área (nós)")
        tipo_cc = "no" if alvo == "nos" else ("dist" if unidade == "kN/m" else "ponto")
        if alvo == "nos" and unidade != "kN":
            raise ValueError("nos nós a carga é uma força (kN)")
        donos = m.juntas if alvo == "nos" else m.barras
        falta = [k for k in ids if k not in donos]
        if falta:
            raise ValueError(f"{'Nó(s)' if alvo == 'nos' else 'Barra(s)'} que não existe(m): "
                             f"{', '.join(map(str, falta))}")
    novo = preparar_padrao(m, padrao, tipo)
    p = _nome(padrao)
    try:
        if alvo == "areas":
            from nucleo.edicao.areas import carga_area
            v = CC.vetor(direcao or "Gravity")
            for a in ids:
                carga_area(m, p, a, v, float(valor) * 1e-3)
            msg = f"{p}: {_f(valor)} kN/m² ({CC.DIRECOES.get(direcao, direcao)}) em {len(ids)} área(s)"
        else:
            msg = CC.aplicar(m, tipo_cc, ids, parametros_painel(p, direcao, valor))
    except ValueError:
        if novo:
            m.padroes.pop(p, None)
        raise
    return msg + (" — padrão novo" if novo and "padrão novo" not in msg else "") + (f" — {origem}" if origem else "")


def origem(item: CP.ItemCarga) -> str:
    """Texto curto de onde a carga saiu (vai para o log)."""
    return f"pré-estabelecida: {item.titulo} ({item.fonte()})"
