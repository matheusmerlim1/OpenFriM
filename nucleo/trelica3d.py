"""Treliças do pau de carga e andaimes no modelo: a feature guarda os parâmetros (linhas do esboço, nº de tubos, seção,
painel, padrão, perfis/tubo por papel) e as barras que gerou — editar refaz as barras. Vive em m.esboco["trelicas"]
e no .$2k na tabela "OPENSEES INTERFACE - TRELICAS".

Tipos: "linha" (cada linha do esboço vira uma treliça com N tubos), "torre" (o contorno fechado sobe com a altura
dada) e "andaime" (o retângulo vira grade de vãos com níveis — nucleo/andaime.py).

Edição tubo a tubo, que sobrevive a refazer a estrutura (cada tubo é identificado pela posição das pontas):
"removidos" (tubos tirados), "ajustes" (tubo → [nº de tubos juntos, Ø, parede]) e "extras" (tubos incluídos)."""
from __future__ import annotations

import numpy as np

from nucleo import andaime as A
from nucleo import trelica_geo as TG

TABELA = "OPENSEES INTERFACE - TRELICAS"
APOIOS_BASE = {"nenhum": "Sem apoio na base", "rotula": "Rotulado (só translações)", "engaste": "Engastado"}
PADRAO = dict(tipo="linha", pontas="ambas", tubos=3, b0=600.0, h0=600.0, b1=0.0, h1=0.0, painel=1000.0, padrao="x",
              rot=0.0, altura=6000.0, planta="nenhum", apoio="nenhum", inverter=False, rotuladas=True,
              p_banzo="Pipe100STD", p_montante="Pipe50STD", p_diagonal="Pipe50STD", p_planta="Pipe50STD", material="",
              nivel=2000.0, vao_c=2500.0, vao_l=1200.0, diagonais="zigue", faces="todas", base=True,
              diametro=A.TUBO_D, parede=A.TUBO_T)
PADRAO_ANDAIME = dict(apoio="rotula", planta="nenhum")
NOMES = {"linha": "Treliça", "torre": "Torre", "andaime": "Andaime"}
CONTINUOS = {"linha": {"banzo"}, "torre": {"banzo"}, "andaime": {"montante"}}   # os demais: rotulados se pedido


def lista(e: dict) -> list[dict]:
    return e.setdefault("trelicas", [])


def _e(m) -> dict:
    from nucleo.esboco import esboco_do_modelo
    return esboco_do_modelo(m)


def nova(m, tipo: str, linhas: list[int], **par) -> dict:
    """Cria a feature (nome Treliça-N / Torre-N / Andaime-N), gera as barras e devolve a feature."""
    ts = lista(_e(m))
    base = NOMES[tipo]
    k = 1
    while any(t["nome"] == f"{base}-{k}" for t in ts):
        k += 1
    t = {**PADRAO, **(PADRAO_ANDAIME if tipo == "andaime" else {}), **par, "tipo": tipo, "nome": f"{base}-{k}",
         "linhas": list(linhas), "barras": [], "removidos": [], "ajustes": {}, "extras": []}
    gerar(m, t)
    ts.append(t)
    return t


def segmentos(m, t: dict, editados: bool = True) -> list:
    """Segmentos (a, b, papel) da feature a partir das linhas atuais do esboço; editados: sem os removidos e com os
    incluídos."""
    ls = _e(m)["linhas"]
    por_id = {ln["id"]: k for k, ln in enumerate(ls)}
    ks = [por_id[i] for i in t["linhas"] if i in por_id]
    if not ks:
        raise ValueError(f"{t['nome']}: as linhas do esboço foram apagadas")
    if t["tipo"] in ("torre", "andaime"):
        cantos = TG.contorno_fechado(ls, ks[0])
        if cantos is None:
            raise ValueError(f"{'o andaime' if t['tipo'] == 'andaime' else 'a torre'} precisa de um contorno FECHADO "
                             "(ex.: retângulo) — a linha clicada não fecha")
        if t["tipo"] == "torre":
            segs = TG.torre(cantos, t["altura"], t["painel"], t["padrao"], t["planta"], bool(t["inverter"]))
        else:
            segs = A.grade(cantos, t["altura"], t["nivel"], t["vao_c"], t["vao_l"], t["diagonais"], t["faces"],
                           t["planta"], bool(t["base"]))
    else:
        segs = []
        for k in ks:
            segs += TG.trelica_linha(ls[k]["a"], ls[k]["b"], int(t["tubos"]), t["b0"], t["h0"], t["b1"], t["h1"],
                                     t["painel"], t["padrao"], t["rot"], t.get("pontas", "ambas"))
    if not editados:
        return segs
    fora = set(t.get("removidos", []))
    segs = [s for s in segs if A.chave(s[0], s[1]) not in fora]
    return segs + [(*A.pontas_da_chave(k), p) for k, p in t.get("extras", [])]


def remover_barras(m, t: dict):
    """Tira as barras que a feature gerou e os nós que ficaram soltos (sem barra, área, link ou apoio)."""
    from nucleo.modelador import remover_barra, remover_no
    nos = set()
    for f in t.get("barras", []):
        if f in m.barras:
            nos |= {m.barras[f]["i"], m.barras[f]["j"]}
            remover_barra(m, f)
    usados = {b[k] for b in m.barras.values() for k in ("i", "j")} | \
             {n for a in m.areas.values() for n in a["nos"]} | {lk[k] for lk in m.links.values() for k in ("i", "j")}
    for j in nos - usados:
        if j in m.juntas:
            m.restricoes.pop(j, None)
            remover_no(m, j)
    t["barras"] = []


def _secao(m, t: dict, papel: str, k: str) -> str:
    """Seção do tubo k: ajuste do tubo (nº de tubos juntos, Ø, parede) > tubo do andaime > perfil do papel."""
    from nucleo.modelador import secao_para
    mat = t.get("material") or None
    aj = t.get("ajustes", {}).get(k)
    if aj:
        return A.secao_tubo(m, aj[1], aj[2], int(aj[0]), mat)
    if t["tipo"] == "andaime":
        return A.secao_tubo(m, t["diametro"], t["parede"], 1, mat)
    return secao_para(m, t[f"p_{papel}"], mat)


def gerar(m, t: dict) -> list[int]:
    """(Re)gera as barras: seção por tubo (_secao), papéis não contínuos rotulados nas pontas se pedido, apoio nos
    pés (torre e andaime) se pedido."""
    from nucleo.modelador import APOIOS, definir_apoio, definir_rotulas, importar_linhas
    segs = segmentos(m, t)                                    # erro antes de mexer no modelo
    grupos: dict = {}
    for a, b, p in segs:                                      # seções antes de mexer (tubo inválido: erro)
        grupos.setdefault((p, _secao(m, t, p, A.chave(a, b))), []).append((a, b))
    remover_barras(m, t)
    novas = []
    ordem = list(TG.PAPEIS) + [p for p in A.PAPEIS if p not in TG.PAPEIS]
    for (papel, sec), ss in sorted(grupos.items(), key=lambda kv: (ordem.index(kv[0][0]), kv[0][1])):
        fs = importar_linhas(m, ss, sec, tol=1.0)
        if papel not in CONTINUOS[t["tipo"]] and t.get("rotuladas"):
            for f in fs:
                definir_rotulas(m, f, ("M2I", "M3I"), ("M2J", "M3J"))
        novas += fs
    t["barras"] = [f for f in dict.fromkeys(novas) if f in m.barras]
    if t["tipo"] in ("torre", "andaime") and t.get("apoio", "nenhum") != "nenhum":
        pes = A.pes([(a, b, "montante") for a, b, p in segs if p in CONTINUOS[t["tipo"]]])
        rest = APOIOS["Engaste" if t["apoio"] == "engaste" else "Rótula (fixo)"]
        for j, c in m.juntas.items():
            if any(np.linalg.norm(c - p) <= 1.0 for p in pes):
                definir_apoio(m, j, rest)
    return t["barras"]


def editar(m, nome: str, **par) -> dict:
    t = next(t for t in lista(_e(m)) if t["nome"] == nome)
    velho = {k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v) for k, v in t.items()}
    t.update(par)
    try:
        gerar(m, t)
    except ValueError:
        t.clear()
        t.update(velho)
        raise
    return t


def apagar(m, nome: str):
    ts = lista(_e(m))
    t = next(t for t in ts if t["nome"] == nome)
    remover_barras(m, t)
    ts.remove(t)


# ---- tubo a tubo ---------------------------------------------------------------------------------------------------
def da_barra(m, f: int) -> dict | None:
    """Feature (treliça, torre ou andaime) que gerou a barra f."""
    return next((t for t in lista(_e(m)) if f in t.get("barras", [])), None)


def chave_da_barra(m, t: dict, f: int) -> str | None:
    """Tubo da feature (chave) que contém a barra f (a barra pode ser um pedaço dele)."""
    pi, pj = (np.asarray(m.juntas[m.barras[f][k]], float) for k in ("i", "j"))
    for a, b, _ in segmentos(m, t):
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        u = (b - a) / L
        if all(np.linalg.norm(np.cross(p - a, u)) <= 1.0 and -1.0 <= float((p - a) @ u) <= L + 1.0 for p in (pi, pj)):
            return A.chave(a, b)
    return None


def _por_feature(m, fs) -> tuple[dict, list[int]]:
    """Barras → {nome da feature: (feature, [chaves dos tubos])} e as barras soltas (fora de feature)."""
    grupos, soltas = {}, []
    for f in dict.fromkeys(fs):
        if f not in m.barras:
            continue
        t = da_barra(m, f)
        k = chave_da_barra(m, t, f) if t else None
        if k is None:
            soltas.append(f)
        else:
            grupos.setdefault(t["nome"], (t, []))[1].append(k)
    return grupos, soltas


def remover_tubos(m, fs) -> int:
    """Tira os tubos das barras (ficam fora quando a estrutura for refeita); barra solta: só apaga."""
    from nucleo.modelador import remover_barra
    grupos, soltas = _por_feature(m, fs)
    for f in soltas:
        remover_barra(m, f)
    for t, ks in grupos.values():
        extras = {x[0] for x in t["extras"]}
        t["removidos"] += [k for k in dict.fromkeys(ks) if k not in extras and k not in t["removidos"]]
        t["extras"] = [x for x in t["extras"] if x[0] not in ks]
        for k in ks:
            t["ajustes"].pop(k, None)
        gerar(m, t)
    return len(soltas) + sum(len(set(ks)) for _, ks in grupos.values())


def ajustar_tubos(m, fs, n: int, D: float, tw: float) -> int:
    """As barras passam a ter n tubos juntos de Ø D × tw (feixe); na feature fica guardado e vale ao refazer."""
    sec = A.secao_tubo(m, D, tw, n)                           # valida antes de mexer
    grupos, soltas = _por_feature(m, fs)
    for f in soltas:
        m.barras[f]["secao"] = sec
    for t, ks in grupos.values():
        for k in ks:
            t["ajustes"][k] = [int(n), float(D), float(tw)]
        gerar(m, t)
    return len(soltas) + sum(len(set(ks)) for _, ks in grupos.values())


def remover_tubo(m, f: int):
    remover_tubos(m, [f])


def ajustar_tubo(m, f: int, n: int, D: float, tw: float):
    ajustar_tubos(m, [f], n, D, tw)


def incluir_tubo(m, a, b, papel: str = "diagonal", n: int = 1, D: float = A.TUBO_D, tw: float = A.TUBO_T,
                 nome: str | None = None) -> str | None:
    """Tubo novo entre os pontos a e b: entra na feature `nome` (ou na que tem um nó em a ou b) e vale ao refazer;
    sem feature, vira barra solta com o tubo pedido."""
    from nucleo.modelador import importar_linhas
    a, b = np.asarray(a, float), np.asarray(b, float)
    k = A.chave(a, b)
    ts = lista(_e(m))
    t = next((x for x in ts if x["nome"] == nome), None) if nome else None
    if t is None:
        for x in ts:
            pts = [m.juntas[m.barras[f][q]] for f in x.get("barras", []) if f in m.barras for q in ("i", "j")]
            if any(min(np.linalg.norm(p - c) for c in (a, b)) <= 1.0 for p in pts):
                t = x
                break
    sec = A.secao_tubo(m, D, tw, n)
    if t is None:
        importar_linhas(m, [(a, b)], sec)
        return None
    t["removidos"] = [x for x in t["removidos"] if x != k]
    if k not in {x[0] for x in t["extras"]} and k not in {A.chave(p, q) for p, q, _ in segmentos(m, t)}:
        t["extras"].append([k, papel])
    padrao = t["tipo"] == "andaime" and (int(n), float(D), float(tw)) == (1, float(t["diametro"]), float(t["parede"]))
    if not padrao:                                            # tubo diferente do padrão da feature: fica no ajuste
        t["ajustes"][k] = [int(n), float(D), float(tw)]
    gerar(m, t)
    return t["nome"]


# ---- .$2k ----------------------------------------------------------------------------------------------------------
_NUM = ("tubos", "b0", "h0", "b1", "h1", "painel", "rot", "altura", "nivel", "vao_c", "vao_l", "diametro", "parede")
_TXT = ("pontas", "padrao", "planta", "apoio", "p_banzo", "p_montante", "p_diagonal", "p_planta", "material",
        "diagonais", "faces")
_SIM = ("inverter", "rotuladas", "base")


def linhas_s2k(e: dict) -> list[dict]:
    out = []
    for t in lista(e):
        d = {"Nome": t["nome"], "Tipo": t["tipo"], "Linhas": ";".join(map(str, t["linhas"])) or "-",
             "Barras": ";".join(map(str, t["barras"])) or "-",
             "Removidos": ";".join(t.get("removidos", [])) or "-",
             "Ajustes": ";".join(f"{k}:{n:g}:{D:g}:{tw:g}" for k, (n, D, tw) in t.get("ajustes", {}).items()) or "-",
             "Extras": ";".join(f"{k}:{p}" for k, p in t.get("extras", [])) or "-"}
        d.update({k.capitalize(): "Yes" if t.get(k, PADRAO[k]) else "No" for k in _SIM})
        d.update({k.capitalize(): float(t.get(k, PADRAO[k])) for k in _NUM})
        d.update({k.capitalize(): str(t.get(k, PADRAO[k]) or "-") for k in _TXT})
        out.append(d)
    return out


def _lista(v) -> list[str]:
    return [x for x in str(v).split(";") if x not in ("", "-")]


def ler_s2k(linhas: list[dict] | None) -> list[dict]:
    out = []
    for r in linhas or []:
        try:
            t = dict(PADRAO, nome=str(r["Nome"]), tipo=str(r["Tipo"]),
                     linhas=[int(float(x)) for x in _lista(r["Linhas"])],
                     barras=[int(float(x)) for x in _lista(r["Barras"])],
                     removidos=_lista(r.get("Removidos", "-")),
                     ajustes={x.split(":")[0]: [int(float(x.split(":")[1])), float(x.split(":")[2]),
                                                float(x.split(":")[3])] for x in _lista(r.get("Ajustes", "-"))},
                     extras=[x.split(":") for x in _lista(r.get("Extras", "-"))])
            for k in _SIM:
                t[k] = str(r.get(k.capitalize(), "Yes" if PADRAO[k] else "No")) == "Yes"
            for k in _NUM:
                t[k] = float(str(r.get(k.capitalize(), PADRAO[k])).replace(",", "."))
            t["tubos"] = int(t["tubos"])
            for k in _TXT:
                v = str(r.get(k.capitalize(), PADRAO[k]))
                t[k] = "" if v == "-" else v
        except (KeyError, ValueError, IndexError):
            continue
        out.append(t)
    return out
