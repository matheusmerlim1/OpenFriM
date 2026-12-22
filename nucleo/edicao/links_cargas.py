"""Links entre nós, apoios, rótulas e cargas nodais e distribuídas."""
from __future__ import annotations
import numpy as np
from nucleo.conversor_sap import DIRECOES, CargaBarra, ModeloSAP
from nucleo.edicao.constantes import NOMES_PROP_LINK, REL_I, REL_J, TIPOS_LINK, _proximo


def tipo_link(gdl) -> str:
    """Nome do tipo (Rígido / Rotulado) ou "Personalizado"."""
    g = [True if v is True else v for v in gdl]
    for nome, ref in TIPOS_LINK.items():
        if g == ref:
            return nome
    return "Personalizado"


def definir_prop_link(m: ModeloSAP, nome: str, gdl, tipo: str = "Linear") -> str:
    """Cria/altera a propriedade de link. gdl = 6 valores (U1 U2 U3 R1 R2 R3): True = fixo, número > 0 = rigidez
    (N/mm, N·mm/rad), None = livre."""
    nome = str(nome).strip()
    if not nome or any(c in nome for c in " \"'"):
        raise ValueError("nome da propriedade de link vazio ou com espaço/aspas")
    gdl = list(gdl)
    if len(gdl) != 6:
        raise ValueError("a propriedade de link precisa dos 6 graus de liberdade (U1 U2 U3 R1 R2 R3)")
    out = []
    for v in gdl:
        if v is True or v is None:
            out.append(v)
        elif v is False:
            out.append(None)
        else:
            k = float(v)
            if not k > 0:
                raise ValueError("rigidez de link tem de ser positiva")
            out.append(k)
    if not any(v is not None for v in out):
        raise ValueError("link sem nenhum grau de liberdade ligado não transmite nada")
    if tipo not in ("Linear", "Gap"):
        raise ValueError(f"tipo de link '{tipo}' não suportado")
    m.props_link[nome] = {**m.props_link.get(nome, {}), "tipo": tipo, "gdl": out}
    return nome


def prop_link_para(m: ModeloSAP, gdl) -> str:
    """Propriedade existente com esses GDL (Linear) ou uma nova (LINK_RIGIDO, LINK_ROTULADO, LINK1, LINK2…)."""
    g = [None if v is False else v for v in gdl]
    for nome, pr in m.props_link.items():
        if pr.get("tipo", "Linear") == "Linear" and list(pr["gdl"]) == g:
            return nome
    nome = NOMES_PROP_LINK.get(tipo_link(g))
    k = 1
    while nome is None or nome in m.props_link:
        nome, k = f"LINK{k}", k + 1
    return definir_prop_link(m, nome, g)


def adicionar_link(m: ModeloSAP, i: int, j: int, prop: str, ang: float = 0.0) -> int:
    """Link entre os nós i e j (podem estar no mesmo lugar). Devolve o nº; o par já ligado não ganha outro."""
    if i == j:
        raise ValueError("o link liga dois nós diferentes")
    if i not in m.juntas or j not in m.juntas:
        raise ValueError("nó do link não existe")
    if prop not in m.props_link:
        raise ValueError(f"propriedade de link '{prop}' não definida")
    for k, lk in m.links.items():
        if {lk["i"], lk["j"]} == {i, j}:
            lk["prop"], lk["ang"] = prop, float(ang)
            return k
    k = _proximo(m.links)
    m.links[k] = {"i": int(i), "j": int(j), "prop": prop, "ang": float(ang)}
    return k


def ligar_nos(m: ModeloSAP, nos, prop: str, modo: str = "pares") -> list[int]:
    """Links entre os nós escolhidos: "pares" = 1º–2º, 3º–4º…; "ao primeiro" = todos ao 1º nó (peça presa a um ponto)."""
    nos = list(dict.fromkeys(nos))
    if len(nos) < 2:
        raise ValueError("escolha pelo menos dois nós")
    if modo == "pares":
        if len(nos) % 2:
            raise ValueError("em pares: número par de nós (1º com 2º, 3º com 4º…)")
        pares = list(zip(nos[0::2], nos[1::2]))
    else:
        pares = [(nos[0], n) for n in nos[1:]]
    return [adicionar_link(m, a, b, prop) for a, b in pares]


def remover_link(m: ModeloSAP, k: int):
    m.links.pop(k, None)
    m.rotulos.get("links", {}).pop(k, None)


def nos_com_link(m: ModeloSAP) -> set:
    return {lk[c] for lk in m.links.values() for c in ("i", "j")}


def definir_apoio(m: ModeloSAP, j: int, restricao: tuple):
    if any(restricao):
        from nucleo.linha_tempo import apoio
        if j not in m.restricoes:
            apoio(m, j)
        m.restricoes[j] = tuple(bool(x) for x in restricao)
    else:
        m.restricoes.pop(j, None)
        getattr(m, "atrito", {}).pop(j, None)                    # sem fixação não há apoio com atrito
        getattr(m, "chumbadores", {}).pop(j, None)               # nem chumbador
        getattr(m, "sapatas", {}).pop(j, None)                   # nem sapata (nucleo/sapatas)


def definir_atrito(m: ModeloSAP, j: int, mu: float | None):
    """Apoio deslizante com atrito μ (Coulomb, só compressão) na junta j; None tira. As translações ficam presas na
    fixação (a análise solta conforme o contato); as rotações são as da fixação."""
    if mu is None:
        m.atrito.pop(j, None)
        return
    if not mu > 0:
        raise ValueError("o coeficiente de atrito μ tem de ser maior que zero")
    m.atrito[j] = float(mu)
    r = list(m.restricoes.get(j, (False,) * 6))
    r[0] = r[1] = r[2] = True
    m.restricoes[j] = tuple(r)


def definir_rotulas(m: ModeloSAP, f: int, inicio: tuple = (), fim: tuple = (), molas: dict | None = None):
    """inicio/fim com nomes do SAP2000: ("M2I", "M3I") / ("M2J", "M3J"), etc. molas = {liberação: rigidez} (Partial
    Fixity: N·mm/rad nos giros, N/mm nas translações); sem molas, ficam as que já havia nas liberações mantidas."""
    b = m.barras[f]
    b["rel_i"] = tuple(k for k in REL_I if k in inicio)
    b["rel_j"] = tuple(k for k in REL_J if k in fim)
    base = b.get("mola", {}) if molas is None else molas
    mola = {k: float(v) for k, v in base.items() if k in b["rel_i"] + b["rel_j"] and float(v) > 0}
    if mola:
        b["mola"] = mola
    else:
        b.pop("mola", None)


def tipo_padrao(p) -> str:
    """DesignType do padrão no SAP2000; sem tipo informado: Dead se tem peso próprio, senão Other."""
    return getattr(p, "tipo", "") or ("Dead" if p.peso_proprio else "Other")


def carga_nodal(m: ModeloSAP, padrao: str, j: int, F) -> None:
    from nucleo.linha_tempo import carga
    m.padroes[padrao].nos.append((j, np.asarray(F, float).reshape(6)))
    carga(m, padrao)


def carga_distribuida(m: ModeloSAP, padrao: str, f: int, direcao: str, qa: float, qb: float | None = None,
                      a: float = 0.0, b: float | None = None) -> None:
    """q em N/mm (= kN/m) na direção global ("Gravity", "X", "Y", "Z"); a, b em mm a partir do nó I."""
    bb = m.barras[f]
    L = float(np.linalg.norm(m.juntas[bb["j"]] - m.juntas[bb["i"]]))
    b = L if b is None else b
    if -1.0 <= a < 0:              # arredondamento de planilha (até 1 mm) é cortado na ponta da barra
        a = 0.0
    if L < b <= L + 1.0:
        b = L
    if not 0 <= a < b <= L:
        raise ValueError(f"trecho da carga fora da barra {f} (a = {a:g}, b = {b:g}, L = {L:g} mm)")
    from nucleo.linha_tempo import carga
    m.padroes[padrao].barras.append(CargaBarra(f, DIRECOES[direcao], [(a, b, qa, qa if qb is None else qb)]))
    carga(m, padrao)
