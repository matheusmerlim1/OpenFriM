"""Treliças do pau de carga e andaimes no modelo: a feature guarda os parâmetros (linhas do esboço, nº de tubos, seção,
painel, padrão, perfis/tubo por papel) e as barras que gerou — editar refaz as barras. Vive em m.esboco["trelicas"]
e no .$2k na tabela "OPENSEES INTERFACE - TRELICAS". Tipos: "linha" (cada linha do esboço vira uma treliça com N
tubos), "torre" (o contorno fechado sobe com a altura dada), "andaime" (o retângulo vira grade de vãos com níveis —
nucleo/andaime.py) e "envolve" (torre de tubos em volta de um objeto central — nucleo/andaime_envolve.py).

Edição tubo a tubo, que sobrevive a refazer a estrutura (cada tubo é identificado pela posição das pontas):
"removidos" (tubos tirados), "ajustes" (tubo → [nº de tubos juntos, Ø, parede]) e "extras" (tubos incluídos)."""
from __future__ import annotations

import numpy as np

from nucleo import andaime as A
from nucleo import andaime_envolve as AV, mao_francesa as MF
from nucleo import trelica_geo as TG

TABELA = "OPENSEES INTERFACE - TRELICAS"
APOIOS_BASE = {"nenhum": "Sem apoio na base", "rotula": "Rotulado (só translações)", "engaste": "Engastado"}
PADRAO = dict(tipo="linha", pontas="ambas", tubos=3, b0=600.0, h0=600.0, b1=0.0, h1=0.0, painel=1000.0, padrao="x",
              rot=0.0, altura=6000.0, planta="nenhum", apoio="nenhum", inverter=False, rotuladas=True,
              p_banzo="Pipe100STD", p_montante="Pipe50STD", p_diagonal="Pipe50STD", p_planta="Pipe50STD", material="",
              nivel=2000.0, vao_c=2500.0, vao_l=1200.0, diagonais="zigue", faces="todas", base=True,
              modo_c="iguais", modo_l="iguais", vaos_c="", vaos_l="", horiz="todas", linhas_tubo=False,
              diametro=A.TUBO_D, parede=A.TUBO_T, afastados=False, **AV.PADRAO, **MF.PADRAO)
PADRAO_ANDAIME = dict(apoio="rotula", planta="nenhum", afastados=True)   # tubos afastados + abraçadeiras (16/dez)
NOMES = {"linha": "Treliça", "torre": "Torre", "andaime": "Andaime", "contrav": "Contraventamento", **AV.NOMES, **MF.NOMES}
CONTINUOS = {"linha": {"banzo"}, "torre": {"banzo"}, "andaime": {"montante"}, "contrav": {"montante"}, **AV.CONTINUOS, **MF.CONTINUOS}  # demais: rótula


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
    t = {**PADRAO, **(PADRAO_ANDAIME if tipo in ("andaime", AV.TIPO) else {}), **par, "tipo": tipo, "nome": f"{base}-{k}",
         "linhas": list(linhas), "barras": [], "removidos": [], "ajustes": {}, "extras": []}
    from nucleo.linha_tempo import agora
    t["t"] = agora(m)                                         # refazer não move a feature na linha do tempo
    gerar(m, t)
    ts.append(t)
    return t


def segmentos(m, t: dict, editados: bool = True) -> list:
    """Segmentos (a, b, papel) da feature a partir das linhas atuais do esboço; editados: sem os removidos e com os
    incluídos."""
    ls = _e(m)["linhas"]
    por_id = {ln["id"]: k for k, ln in enumerate(ls)}
    ks = [por_id[i] for i in t["linhas"] if i in por_id]
    if not ks and (t["tipo"] not in (AV.TIPO, MF.TIPO) or t["linhas"]):
        raise ValueError(f"{t['nome']}: as linhas do esboço foram apagadas")
    if t["tipo"] in (AV.TIPO, MF.TIPO):                       # envolvendo objeto / mão francesa: linha ou digitado
        segs = (AV if t["tipo"] == AV.TIPO else MF).segmentos(t, ls[ks[0]] if ks else None)
    elif t["tipo"] in ("torre", "andaime"):
        cantos = TG.contorno_fechado(ls, ks[0]) if len(ks) == 1 else TG.retangulo_de_linhas([ls[k] for k in ks])
        if cantos is None:
            raise ValueError(f"{'o andaime' if t['tipo'] == 'andaime' else 'a torre'} precisa de um contorno FECHADO "
                             "(ex.: retângulo) — a linha clicada não fecha")
        if t["tipo"] == "torre":
            segs = TG.torre(cantos, t["altura"], t["painel"], t["padrao"], t["planta"], bool(t["inverter"]))
        else:
            segs = A.grade(cantos, t["altura"], t["nivel"], t["vao_c"], t["vao_l"], t["diagonais"], t["faces"],
                           t["planta"], bool(t["base"]), t.get("modo_c", "iguais"), t.get("modo_l", "iguais"),
                           t.get("vaos_c", ""), t.get("vaos_l", ""))
    elif t["tipo"] == "contrav":
        if len(ks) != 2:
            raise ValueError(f"{t['nome']}: o contraventamento liga DUAS linhas")
        (a, b), (c, d) = ((ls[k]["a"], ls[k]["b"]) for k in ks)
        segs = A.contraventamento(a, b, c, d, t["painel"], t["diagonais"], t.get("horiz", "todas"),
                                  bool(t.get("linhas_tubo")))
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
    if t["tipo"] in ("andaime", "contrav", AV.TIPO):
        return A.secao_tubo(m, t["diametro"], t["parede"], 1, mat)
    return MF.secao(m, t, papel, mat) if t["tipo"] == MF.TIPO else secao_para(m, t[f"p_{papel}"], mat)


def afastado(t: dict) -> bool:
    """Andaime com os tubos afastados e ligados por abraçadeiras (nucleo/andaime_exc.py); arquivos antigos: no eixo."""
    return t.get("tipo") in ("andaime", AV.TIPO, MF.TIPO) and bool(t.get("afastados", False))


def _diametro(t: dict, k: str) -> float:
    aj = t.get("ajustes", {}).get(k)
    return float(aj[1]) if aj else float(t["diametro"])


def deslocamentos(t: dict, segs: list) -> dict:
    """{chave do tubo: deslocamento} dos tubos inteiros (a, b, papel) da feature; vazio se no eixo. Tubos incluídos
    à mão ficam onde foram desenhados (entre nós que já existem)."""
    if not afastado(t):
        return {}
    from nucleo import andaime_exc as AE
    ext = {k for k, _ in t.get("extras", [])}
    inteiros = {A.chave(a, b): (a, b, p) for a, b, p in segs if A.chave(a, b) not in ext}
    f = AV.deslocamentos if t["tipo"] == AV.TIPO else MF.deslocador(t) if t["tipo"] == MF.TIPO else AE.deslocamentos
    return f(inteiros, float(t["diametro"]), lambda k: _diametro(t, k))


def tubos(m, t: dict) -> list:
    """(a, b, papel, chave) de cada tubo inteiro como está no modelo (afastado, se for o caso); chave = a do eixo."""
    from nucleo.andaime_exc import mover
    segs = segmentos(m, t)
    return mover([(a, b, p, A.chave(a, b)) for a, b, p in segs], deslocamentos(t, segs), lambda k: _diametro(t, k))


def _cortados(segs: list) -> list:
    """Cada tubo partido nas pontas dos outros que caem no seu vão (ex.: travessa incluída no meio da longarina) —
    assim todos os pedaços ficam na feature. Devolve (a, b, papel, chave do tubo inteiro) — o ajuste vale no tubo todo."""
    pts = np.array([p for a, b, _ in segs for p in (a, b)], float).reshape(-1, 3)
    out = []
    for a, b, papel in segs:
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        u = (b - a) / L
        s = (pts - a) @ u
        dent = (s > 1.0) & (s < L - 1.0) & (np.linalg.norm(np.cross(pts - a, u), axis=1) <= 1.0)
        ss = [0.0] + sorted({round(float(x), 3) for x in s[dent]}) + [L]
        out += [(a + u * s0, a + u * s1, papel, A.chave(a, b)) for s0, s1 in zip(ss[:-1], ss[1:]) if s1 - s0 > 1.0]
    return out


def gerar(m, t: dict) -> list[int]:
    """(Re)gera as barras: seção por tubo (_secao), papéis não contínuos rotulados nas pontas ORIGINAIS do tubo se
    pedido (o ponto onde outro tubo o parte fica contínuo), apoio nos pés (torre e andaime) se pedido; as cargas e
    apoios que estavam nas barras/nós da feature voltam no mesmo lugar (trelica_cargas)."""
    from nucleo import trelica_cargas as TC
    from nucleo.modelador import APOIOS, definir_apoio, definir_rotulas, importar_linhas
    for k in ("vaos_c", "vaos_l"):                            # lista de vãos guardada limpa: "2000;2500;3000"
        t[k] = ";".join(f"{v:g}" for v in A.lista_vaos(t.get(k, "")))
    inteiros = segmentos(m, t)                                # erro antes de mexer no modelo
    from nucleo.andaime_exc import mover
    desl = deslocamentos(t, inteiros)
    segs = mover(_cortados(inteiros), desl, lambda k: _diametro(t, k))
    reais = {k: (a, b) for a, b, _, k in tubos(m, t)}           # pontas reais de cada tubo inteiro (rótulas)
    grupos: dict = {}
    for a, b, p, k in segs:                                   # seções antes de mexer (tubo inválido: erro)
        grupos.setdefault((p, _secao(m, t, p, k)), []).append((a, b))
    continuos = CONTINUOS[t["tipo"]]
    pes = A.pes([(a, b, "montante") for a, b, p, _ in segs if p in continuos]) if t["tipo"] != "linha" else []
    guardado = TC.guardar(m, t.get("barras", []), pes)
    pontas = {}                                               # (papel, seção) → pontas originais dos tubos
    for a, b, p, k in segs:
        pontas.setdefault((p, _secao(m, t, p, k)), set()).update(tuple(np.round(q)) for q in reais[k])
    remover_barras(m, t)
    novas = []
    ordem = list(TG.PAPEIS) + [p for p in A.PAPEIS + MF.PAPEIS if p not in TG.PAPEIS]
    for (papel, sec), ss in sorted(grupos.items(), key=lambda kv: (ordem.index(kv[0][0]), kv[0][1])):
        fs = importar_linhas(m, ss, sec, tol=1.0)
        if papel not in continuos and t.get("rotuladas"):
            orig = pontas[(papel, sec)]
            for f in fs:
                ri, rj = (tuple(np.round(m.juntas[m.barras[f][q]])) in orig for q in ("i", "j"))
                definir_rotulas(m, f, ("M2I", "M3I") if ri else (), ("M2J", "M3J") if rj else ())
        novas += fs
    if desl:                                                  # abraçadeiras entre os tubos afastados
        from nucleo import andaime_exc as AE
        reais = [(a, b, p) for a, b, p, _ in tubos(m, t)]
        abr, pedacos = MF.ligar(m, t, reais, novas) if t["tipo"] == MF.TIPO else AE.ligar(m, reais, novas)
        novas += pedacos + abr
        if t.get("rotuladas"):
            AE.rotular(m, reais, novas, abr, continuos)
    t["barras"] = [f for f in dict.fromkeys(novas) if f in m.barras]
    for f in t["barras"]:
        if t.get("t"):
            m.barras[f]["t"] = t["t"]
    if t["tipo"] in ("torre", "andaime", AV.TIPO) and t.get("apoio", "nenhum") != "nenhum":
        rest = APOIOS["Engaste" if t["apoio"] == "engaste" else "Rótula (fixo)"]
        if t["tipo"] in ("andaime", AV.TIPO) and t["apoio"] != "engaste":
            rest = (True, True, True, False, False, True)    # pé rotulado sem girar no eixo do montante: com todas
            # as abraçadeiras rotuladas, o montante interno girava solto (matriz singular, andaime 3 × 3 m, 15/dez)
        for j, c in m.juntas.items():
            if any(np.linalg.norm(c - p) <= 1.0 for p in pes):
                definir_apoio(m, j, rest)
                if t.get("t"):
                    from nucleo.linha_tempo import apoio
                    apoio(m, j, t["t"])
    t["_perdidas"] = TC.restaurar(m, guardado, MF.apoios(m, t, guardado) if t["tipo"] == MF.TIPO else t["barras"])  # perdidas: avisadas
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
    for a, b, _, k in tubos(m, t):
        L = float(np.linalg.norm(b - a))
        u = (b - a) / L
        if all(np.linalg.norm(np.cross(p - a, u)) <= 1.0 and -1.0 <= float((p - a) @ u) <= L + 1.0 for p in (pi, pj)):
            return k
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


def _na_barra(m, f: int, c) -> bool:
    """O ponto c está sobre a barra f (pontas incluídas, tolerância 1 mm)?"""
    p, q = (np.asarray(m.juntas[m.barras[f][k]], float) for k in ("i", "j"))
    L = float(np.linalg.norm(q - p))
    u = (q - p) / L
    s = float((c - p) @ u)
    return -1.0 <= s <= L + 1.0 and float(np.linalg.norm(c - p - s * u)) <= 1.0


def incluir_tubo(m, a, b, papel: str = "diagonal", n: int = 1, D: float = A.TUBO_D, tw: float = A.TUBO_T,
                 nome: str | None = None) -> str | None:
    """Tubo novo entre os pontos a e b: entra na feature `nome` (ou na que tem barra passando por a ou b — nó ou meio
    da barra, que é dividida ali) e vale ao refazer;
    sem feature, vira barra solta com o tubo pedido."""
    from nucleo.modelador import importar_linhas
    a, b = np.asarray(a, float), np.asarray(b, float)
    k = A.chave(a, b)
    ts = lista(_e(m))
    t = next((x for x in ts if x["nome"] == nome), None) if nome else None
    if t is None:
        t = next((x for x in ts if any(_na_barra(m, f, c) for f in x.get("barras", []) if f in m.barras
                                       for c in (a, b))), None)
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
_NUM = ("tubos", "b0", "h0", "b1", "h1", "painel", "rot", "altura", "nivel", "vao_c", "vao_l", "diametro", "parede") + AV.NUM + MF.NUM
_TXT = ("pontas", "padrao", "planta", "apoio", "p_banzo", "p_montante", "p_diagonal", "p_planta", "material",
        "diagonais", "faces", "modo_c", "modo_l", "vaos_c", "vaos_l", "horiz") + AV.TXT + MF.TXT
_SIM = ("inverter", "rotuladas", "base", "linhas_tubo", "afastados")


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
