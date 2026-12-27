"""Linga: elemento próprio (pedido de 22/dez) — cabo de aço, corrente ou cinta sintética que só trabalha à TRAÇÃO.

O usuário não escolhe perfil: dá o tipo, o diâmetro (ou a largura da cinta), a WLL/CMT (t) e, se quiser, a MBL (kN),
o EA e o peso por metro. Por dentro a linga continua sendo uma barra (m.barras[f]["linga"] = dados) com:
  - seção automática "LINGA-<tipo>-D<d>" (círculo maciço do diâmetro nominal) e material próprio com E = EA / A —
    o EA dá a rigidez axial; as pontas são rotuladas (sem momento), então I e J não pesam;
  - a marca de cabo (nucleo/cabos.py): na análise (1ª e 2ª ordem; flambagem e inelástica com os estados da 1ª) a
    linga comprimida fica FROUXA (rigidez ~0, esforço zero) e a análise repete até estabilizar;
  - no .$2k: a tabela "OPENSEES INTERFACE - LINGAS" com os dados e, para o SAP2000, o limite de compressão 0
    (nucleo/so_tracao.py).

EA típico (valores de referência, editáveis — o do fabricante prevalece):
  - cabo de aço: área metálica ≈ 0,5·π·d²/4 e módulo efetivo do cabo ≈ 100 GPa (cabo de 6 pernas com alma de aço);
  - corrente: 2 seções do elo (2·π·d²/4) com módulo efetivo ≈ 54 GPa (EA ≈ 85·d² kN, d em mm, corrente sem malhete);
  - cinta de poliéster: alongamento ≈ 3 % na WLL → EA = WLL·g / 0,03; sem WLL, 1 t a cada 30 mm de largura.

Peso por metro (kg/m; 0 = sem peso). Típico (referência, editável — o do fabricante prevalece):
  - cabo de aço ≈ 0,0040·d² (d em mm; Ø20 ≈ 1,6 kg/m); corrente grau 80 ≈ 0,022·d² (Ø13 ≈ 3,7 kg/m);
  - cinta de poliéster ≈ 0,008 kg/m por mm de largura (60 mm ≈ 0,5 kg/m).
Fora do modelo de içamento o peso entra na análise pelo material automático (γ = peso·g / A → padrão com peso
próprio); no modelo de içamento a linga fica sem peso (o gancho tem de ficar sobre o CG) e o peso dela só é
informado (tabela e memória do içamento). Arquivo sem a coluna Peso: 0 (resultados iguais aos de antes).
Unidades N e mm."""
from __future__ import annotations

import copy
import math

G = 9.80665
TABELA = "OPENSEES INTERFACE - LINGAS"
PREFIXO = "LINGA-"
TIPOS = {
    "cabo": {"nome": "Cabo de aço", "sigla": "CA", "dim": "Diâmetro do cabo de aço", "E": 100000.0, "fator_A": 0.5,
             "kg_m": 0.0040},
    "corrente": {"nome": "Corrente", "sigla": "CR", "dim": "Diâmetro do elo", "E": 54400.0, "fator_A": 2.0,
                 "kg_m": 0.022},
    "cinta": {"nome": "Cinta sintética (poliéster)", "sigla": "CS", "dim": "Largura da cinta", "alongamento": 0.03,
              "mm_por_t": 30.0, "kg_m_largura": 0.008},
}
PADRAO = {"tipo": "cabo", "d": 20.0, "wll": 0.0, "mbl": 0.0, "EA": 0.0, "peso": 0.0}


def normalizar(dados: dict | None) -> dict:
    """Dados completos da linga (tipo conhecido, números ≥ 0); EA = 0 = típico do tipo."""
    d = {**PADRAO, **{k: v for k, v in (dados or {}).items() if v is not None}}
    tipo = str(d.get("tipo") or "cabo")
    d["tipo"] = tipo if tipo in TIPOS else "cabo"
    for k in ("d", "wll", "mbl", "EA", "peso"):
        try:
            d[k] = max(0.0, float(d[k]))
        except (TypeError, ValueError):
            d[k] = float(PADRAO[k])
    if d["d"] <= 0:
        d["d"] = PADRAO["d"]
    if d.get("antes") in (None, ""):
        d.pop("antes", None)
    return d


def ea_tipico(dados: dict) -> float:
    """EA típico (N) pelo tipo e pela dimensão (ver o cabeçalho)."""
    d = normalizar(dados)
    t = TIPOS[d["tipo"]]
    if d["tipo"] == "cinta":
        wll = d["wll"] or d["d"] / t["mm_por_t"]
        return wll * G * 1e3 / t["alongamento"]
    return t["E"] * t["fator_A"] * math.pi * d["d"] ** 2 / 4


def peso_tipico(dados: dict) -> float:
    """Peso por metro típico (kg/m) pelo tipo e pela dimensão (ver o cabeçalho)."""
    d = normalizar(dados)
    t = TIPOS[d["tipo"]]
    if d["tipo"] == "cinta":
        return t["kg_m_largura"] * d["d"]
    return t["kg_m"] * d["d"] ** 2


def ea(dados: dict) -> float:
    """EA usado na análise (N): o informado ou o típico."""
    d = normalizar(dados)
    return d["EA"] or ea_tipico(d)


def texto(dados: dict) -> str:
    """'Cabo de aço Ø20 mm, WLL 3,2 t' — rótulo na árvore, nas tabelas e na memória."""
    d = normalizar(dados)
    t = TIPOS[d["tipo"]]
    dim = f"{d['d']:g} mm" if d["tipo"] == "cinta" else f"Ø{d['d']:g} mm"
    out = f"{t['nome']} {dim}"
    if d["wll"]:
        out += f", WLL {d['wll']:g} t".replace(".", ",")
    return out


def _d_geom(d: dict) -> float:
    """Diâmetro do círculo da seção automática (cinta: a largura dobrada em feixe ≈ largura/4)."""
    return max(d["d"] / 4, 5.0) if d["tipo"] == "cinta" else d["d"]


def secao(m, dados: dict, nome: str | None = None, com_peso: bool = True) -> str:
    """Seção automática da linga (círculo maciço; material próprio com E = EA/A e γ = peso por metro / A — sem
    peso com com_peso=False, no modelo de içamento). Mesmo nome com outro EA ganha o sufixo -EA<kN>; com outro
    peso, -P<kg/m>."""
    from nucleo.modelador import material_padrao, secao_parametrica
    d = normalizar(dados)
    EA = ea(d)
    dg = _d_geom(d)
    nome = nome or f"{PREFIXO}{TIPOS[d['tipo']]['sigla']}-D{d['d']:g}"
    s0 = m.secoes.get(nome)
    if s0 is not None and abs(_ea_secao(m, nome) - EA) > 1e-6 * EA:
        nome = f"{nome}-EA{EA / 1e3:.0f}"
    A = math.pi * dg ** 2 / 4
    gama = d["peso"] * G / 1e3 / A if d["peso"] and com_peso else 0.0
    g0 = float((m.materiais.get(nome) or {}).get("gama", 0.0))
    if nome in m.secoes and abs(g0 - gama) > 1e-9 * max(gama, g0):
        nome = f"{nome}-P{d['peso']:g}" if gama else f"{nome}-P0"
    base = m.materiais.get(material_padrao(m)) or {"E": 200000.0, "nu": 0.3, "gama": 0.0}
    m.materiais[nome] = {**copy.deepcopy(base), "E": EA / A, "gama": gama}
    s = secao_parametrica(nome, "Pipe", nome, dg, tw=dg / 2)
    s.update(Shape="Circle", t2=dg)
    m.secoes[nome] = s
    return nome


def _ea_secao(m, nome: str) -> float:
    s = m.secoes.get(nome) or {}
    return float(s.get("Area", 0.0)) * float((m.materiais.get(s.get("Material")) or {}).get("E", 0.0))


def dados_da_secao(m, nome: str, tipo: str = "cabo") -> dict:
    """Dados da linga a partir de uma seção (arquivo antigo / barra convertida): Ø = altura da seção e o EA dela."""
    s = m.secoes.get(nome) or {}
    d = float(s.get("t3") or s.get("t2") or PADRAO["d"])
    EA = _ea_secao(m, nome)
    return normalizar({"tipo": tipo, "d": d, "EA": EA if EA > 0 else 0.0})


def lingas(m) -> list[int]:
    """Barras que são lingas, em ordem (r55: filtra antes de ordenar — a vista chama a cada desenho)."""
    return sorted(f for f, b in m.barras.items() if b.get("linga"))


def _do_icamento(m, f: int) -> bool:
    """f é uma das lingas do modelo de içamento (essas ficam sem peso: o gancho tem de ficar sobre o CG)."""
    from nucleo.icamento import config
    return f in ((config(m) or {}).get("lingas") or [])


def definir(m, f: int, dados: dict, nome_secao: str | None = None, com_peso: bool | None = None) -> str:
    """Barra f vira linga (seção automática, só tração, pontas rotuladas). Devolve o nome da seção.
    com_peso None = com peso, menos nas lingas do modelo de içamento."""
    from nucleo import cabos as CB
    b = m.barras[f]
    antes = (b.get("linga") or {}).get("antes") or (b.get("secao") if not b.get("linga") else None)
    d = normalizar(dados)
    if antes and antes != nome_secao and not str(antes).startswith(PREFIXO):
        d["antes"] = antes
    b["secao"] = secao(m, d, nome_secao, not _do_icamento(m, f) if com_peso is None else com_peso)
    b["linga"] = d
    CB.definir(m, f, True)
    return b["secao"]


def desfazer(m, f: int, secao_nova: str | None = None) -> str:
    """Linga volta a ser barra comum (com o perfil dado, o de antes ou o primeiro perfil que não é de linga)."""
    from nucleo import cabos as CB
    b = m.barras[f]
    d = b.pop("linga", None) or {}
    CB.definir(m, f, False)
    alvo = secao_nova or d.get("antes")
    if alvo not in m.secoes:
        alvo = next((n for n in m.secoes if not n.startswith(PREFIXO)), b["secao"])
    b["secao"] = alvo
    return alvo


def migrar(m) -> list[int]:
    """Arquivo antigo: as lingas do modelo de içamento (IcLingas) eram barras com perfil redondo. Viram lingas com
    o EA da seção delas (mesma rigidez, agora só tração). Devolve as barras convertidas."""
    from nucleo.icamento import config
    from nucleo import cabos as CB
    cfg = config(m)
    out = []
    for f in (cfg or {}).get("lingas", []):
        b = m.barras.get(f)
        if b is None or b.get("linga"):
            continue
        b["linga"] = dados_da_secao(m, b["secao"])
        CB.definir(m, f, True)
        out.append(f)
    return out


# ---- .$2k --------------------------------------------------------------------------------------------------------
def linhas_s2k(m, nome_barra) -> list[dict]:
    out = []
    for f in lingas(m):
        d = normalizar(m.barras[f]["linga"])
        r = {"Frame": nome_barra(f), "Tipo": d["tipo"], "D": d["d"], "WLL": d["wll"], "MBL": d["mbl"], "EA": d["EA"],
             "Peso": d["peso"]}
        if d.get("antes"):
            r["Antes"] = d["antes"]
        out.append(r)
    return out


def ler_s2k(m, linhas: list[dict] | None, barra) -> None:
    """Relê a tabela: dados em m.barras[f]["linga"] e a marca de cabo (só tração)."""
    for r in linhas or []:
        try:
            f = barra(r["Frame"])
        except (KeyError, ValueError):
            continue
        if f not in m.barras:
            continue
        d = {"tipo": str(r.get("Tipo", "cabo")), "d": r.get("D"), "wll": r.get("WLL"), "mbl": r.get("MBL"),
             "EA": r.get("EA"), "peso": r.get("Peso")}
        if r.get("Antes") not in (None, ""):
            d["antes"] = str(r["Antes"])
        m.barras[f]["linga"] = normalizar(d)
        m.barras[f]["cabo"] = True


# ---- içamento: dados da linga para os critérios ------------------------------------------------------------------
def completar_olhal(m, f: int, g: dict | None) -> dict | None:
    """Dados do olhal (icamento_criterios) com a MBL e o diâmetro da linga do elemento quando o olhal não os traz."""
    d = (m.barras.get(f) or {}).get("linga")
    if g is None or not d:
        return g
    g = dict(g)
    if not float(g.get("linga_mbl") or 0) and d.get("mbl"):
        g["linga_mbl"] = float(d["mbl"])
    if not float(g.get("linga_d") or 0) and d.get("tipo") == "cabo":
        g["linga_d"] = float(d["d"])
    return g


def peso_kg(m, f: int) -> float:
    """Peso da linga f (kg) = comprimento × peso por metro."""
    b = m.barras[f]
    L = math.dist(m.juntas[b["i"]], m.juntas[b["j"]]) / 1e3
    return L * normalizar(b.get("linga"))["peso"]


def texto_peso_icamento(m) -> str | None:
    """Frase informativa com o peso das lingas do modelo de içamento (None sem peso informado)."""
    from nucleo.icamento import config
    fs = [f for f in ((config(m) or {}).get("lingas") or []) if f in m.barras and m.barras[f].get("linga")]
    kg = sum(peso_kg(m, f) for f in fs)
    if kg <= 0:
        return None
    kn = f"{kg * G / 1e3:.2f}".replace(".", ",")
    return (f"Peso das lingas: {kg:.1f} kg ({kn} kN)".replace(".", ",") + " — informativo: as lingas entram na "
            "análise sem peso (o gancho fica sobre o CG) e este peso não é somado ao peso içado.")


def tabela_memoria(m) -> tuple | None:
    """(título, colunas, linhas) das lingas para a memória de cálculo (None sem lingas)."""
    fs = lingas(m)
    if not fs:
        return None
    grupos: dict = {}
    for f in fs:
        d = normalizar(m.barras[f]["linga"])
        ch = (d["tipo"], d["d"], d["wll"], d["mbl"], round(ea(d)), d["peso"])
        grupos.setdefault(ch, []).append(m.nome_barra(f))
    lin = []
    for (tipo, dd, wll, mbl, EA, peso), nomes in grupos.items():
        lin.append([", ".join(map(str, nomes)), TIPOS[tipo]["nome"], f"{dd:g}".replace(".", ","),
                    f"{wll:g}".replace(".", ",") if wll else "–", f"{mbl:g}".replace(".", ",") if mbl else "–",
                    f"{EA / 1e3:,.0f}".replace(",", "."), f"{peso:.3g}".replace(".", ",") if peso else "–"])
    return ("Lingas", ["Barras", "Tipo", "Ø / largura (mm)", "WLL (t)", "MBL (kN)", "EA (kN)", "Peso (kg/m)"], lin)
