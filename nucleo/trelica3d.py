"""Treliças do pau de carga e andaimes no modelo: a feature guarda os parâmetros (linhas do esboço, nº de tubos, seção,
painel, padrão, perfis/tubo por papel) e as barras que gerou — editar refaz as barras. Vive em m.esboco["trelicas"]
e no .$2k na tabela "OPENSEES INTERFACE - TRELICAS". Tipos: "linha" (cada linha do esboço vira uma treliça com N
tubos), "torre" (o contorno fechado sobe com a altura dada), "andaime" (o retângulo vira grade de vãos com níveis —
nucleo/andaime.py), "envolve", "plataforma" e "pegaviga" (formas do andaime — nucleo/andaime_formas.py),
"guardacorpo" (nucleo/guarda_corpo.py) e "tubos"
(Tubos-N: só os tubos incluídos à mão — "extras" —, criada pelo Incluir tubo › "Nova feature", 19/dez).

Edição tubo a tubo, que sobrevive a refazer a estrutura (cada tubo é identificado pela posição das pontas):
"removidos" (tubos tirados), "ajustes" (tubo → [nº de tubos juntos, Ø, parede]) e "extras" (tubos incluídos)."""
from __future__ import annotations

import numpy as np

from nucleo.edicao.filtro_geo import cruz

from nucleo import andaime as A
from nucleo import andaime_formas as AV, ligar_features as LF, mao_francesa as MF
from nucleo import guarda_corpo as GC, guarda_corpo_peso as GCP
from nucleo import trelica_geo as TG, trelica_orientar as TO, trelica_perfis as TP
from nucleo.trelica_s2k import ler_s2k, linhas_s2k  # noqa: F401 — reexportados (.$2k)

TABELA = "OPENSEES INTERFACE - TRELICAS"
APOIOS_BASE = {"nenhum": "Sem apoio na base", "rotula": "Rotulado (só translações)", "engaste": "Engastado"}
PADRAO = dict(tipo="linha", pontas="ambas", tubos=3, b0=600.0, h0=600.0, b1=0.0, h1=0.0, painel=1000.0, padrao="x",
              rot=0.0, altura=6000.0, planta="nenhum", apoio="nenhum", inverter=False, rotuladas=True,
              p_banzo="Pipe100STD", p_montante="Pipe50STD", p_diagonal="Pipe50STD", p_planta="Pipe50STD", material="",
              nivel=2000.0, vao_c=2500.0, vao_l=1200.0, diagonais="zigue", faces="todas", base=True,
              modo_c="iguais", modo_l="iguais", vaos_c="", vaos_l="", horiz="todas", linhas_tubo=False,
              diametro=A.TUBO_D, parede=A.TUBO_T, afastados=False, **AV.PADRAO, **MF.PADRAO, **TO.PADRAO, **TG.PADRAO_LINHA)
PADRAO_ANDAIME = dict(apoio="rotula", planta="nenhum", afastados=True)   # tubos afastados + abraçadeiras (16/dez)
TUBOS = "tubos"                                               # feature só de tubos incluídos (como os soltos: no eixo,
PADRAO_TUBOS = dict(apoio="nenhum", planta="nenhum", afastados=False, rotuladas=False)   # sem rótula nem apoio)
NOMES = {"linha": "Treliça", "torre": "Torre", "andaime": "Andaime", "contrav": "Contraventamento", TUBOS: "Tubos",
         **AV.NOMES, **MF.NOMES}
CONTINUOS = {"linha": {"banzo"}, "torre": {"banzo"}, "andaime": {"montante"}, "contrav": {"montante"},
             TUBOS: {"montante"}, **AV.CONTINUOS, **MF.CONTINUOS}  # demais: rótula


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
    extra = PADRAO_ANDAIME if tipo in ("andaime", *AV.TIPOS) else PADRAO_TUBOS if tipo == TUBOS else {}
    t = {**PADRAO, **extra, "removidos": [], "ajustes": {}, "extras": [], **par, "tipo": tipo, "nome": f"{base}-{k}",
         "linhas": list(linhas), "barras": []}                 # Tubos: já nasce com os extras (incluir_tubo)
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
    if not ks and (t["tipo"] not in (*AV.SEM_LINHA, TUBOS) or t["linhas"]):
        raise ValueError(f"{t['nome']}: as linhas do esboço foram apagadas")
    if t["tipo"] in AV.COM_SEGMENTOS:                         # formas do andaime e mão francesa (andaime_formas)
        segs = AV.segmentos(t, ls, ks, m)
    elif t["tipo"] in ("torre", "andaime"):
        cantos = TG.contorno_fechado(ls, ks[0]) if len(ks) == 1 else TG.retangulo_de_linhas([ls[k] for k in ks])
        if cantos is None:
            raise ValueError(f"{'o andaime' if t['tipo'] == 'andaime' else 'a torre'} precisa de um contorno FECHADO "
                             "(ex.: retângulo) — a linha clicada não fecha")
        if t["tipo"] == "torre":
            segs = TG.torre(cantos, t["altura"], t["painel"], t["padrao"], t["planta"], bool(t["inverter"]),
                            **TG.opcoes(t, recuo=False))
        else:
            segs = A.da_feature(cantos, t)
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
                                     t["painel"], t["padrao"], t["rot"], t.get("pontas", "ambas"), **TG.opcoes(t))
    if not editados:
        return segs
    fora = set(t.get("removidos", []))
    segs = [s for s in segs if A.chave(s[0], s[1]) not in fora]
    return segs + [(*A.pontas_da_chave(k), p) for k, p in t.get("extras", [])]


def remover_barras(m, t: dict):
    """Tira as barras que a feature gerou e os nós que ficaram soltos (sem barra, área, link ou apoio)."""
    from nucleo.modelador import remover_barra, remover_no
    AV.antes_de_remover(m, t)                                 # pega viga: grampos (links) e viga emendada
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
            remover_no(m, j, solto=True)                      # sem barra, área nem link (usados): não varre
    t["barras"] = []
    AV.depois_de_remover(m, t)                                # guarda-corpo: viga partida nos postes emendada


def _secao(m, t: dict, papel: str, k: str) -> str:
    """Seção do tubo k: ajuste do tubo (nº de tubos juntos, Ø, parede) > tubo do andaime > perfil do papel."""
    mat = t.get("material") or None
    aj = t.get("ajustes", {}).get(k)
    if aj:
        return A.secao_tubo(m, aj[1], aj[2], int(aj[0]), mat)
    if t["tipo"] in ("andaime", "contrav", TUBOS, *AV.TIPOS):
        return A.secao_tubo(m, t["diametro"], t["parede"], A.n_feixe(t, papel, k), mat)
    return MF.secao(m, t, papel, mat) if t["tipo"] == MF.TIPO else TP.secao(m, t[f"p_{papel}"], mat)


def afastado(t: dict) -> bool:
    """Andaime com os tubos afastados e ligados por abraçadeiras (nucleo/andaime_exc.py); arquivos antigos: no eixo."""
    return t.get("tipo") in ("andaime", *AV.TIPOS, MF.TIPO) and bool(t.get("afastados", False))


def _diametro(t: dict, k: str) -> float:
    return float(t.get("ajustes", {}).get(k, (0, t["diametro"]))[1])


def deslocamentos(t: dict, segs: list) -> dict:
    """{chave do tubo: deslocamento} dos tubos inteiros (a, b, papel) da feature; vazio se no eixo. Tubos incluídos
    à mão ficam onde foram desenhados (entre nós que já existem)."""
    if not afastado(t):
        return {}
    ext = {k for k, _ in t.get("extras", [])}
    inteiros = {A.chave(a, b): (a, b, p) for a, b, p in segs if A.chave(a, b) not in ext}
    f = AV.deslocador(t) or A.deslocador(t)                   # formas/mão francesa; senão o do Andaime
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
        dent = (s > 1.0) & (s < L - 1.0) & (np.linalg.norm(cruz(pts - a, u), axis=1) <= 1.0)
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
    for p in TG.PAPEIS:                                       # perfil digitado em polegadas → nome em mm (seção que
        v = t.get(f"p_{p}", PADRAO[f"p_{p}"])                 # já está no modelo, ex. do SOLIDWORKS: fica)
        t[f"p_{p}"] = v if v in m.secoes else TP.canonico(v)
    inteiros = segmentos(m, t)                                # erro antes de mexer no modelo
    if GC.so_peso(t):                                         # guarda-corpo "só como peso": carga, nenhuma barra
        return GCP.aplicar(m, t, inteiros, GC.linhas_da_feature(m, t), remover_barras)
    from nucleo.andaime_exc import mover
    desl = deslocamentos(t, inteiros)
    segs = mover(_cortados(inteiros), desl, lambda k: _diametro(t, k))
    reais = {k: (a, b) for a, b, _, k in mover([(a, b, p, A.chave(a, b)) for a, b, p in inteiros], desl,
                                                lambda k: _diametro(t, k))}   # = tubos(m, t), sem refazer as contas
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
    if t["tipo"] == GC.TIPO:                                  # nós de antes: os novos que partem outra barra
        t["_nos0"] = set(m.juntas)                            # são emendados quando os postes saírem
    novas, papel_de = [], {}
    extra = dict.fromkeys(A.PAPEIS + MF.PAPEIS + AV.PAPEIS_EXTRA)
    ordem = list(TG.PAPEIS) + [p for p in extra if p not in TG.PAPEIS]
    for (papel, sec), ss in sorted(grupos.items(), key=lambda kv: (ordem.index(kv[0][0]), kv[0][1])):
        fs = importar_linhas(m, ss, sec, tol=1.0)
        if papel not in continuos and t.get("rotuladas"):
            orig = pontas[(papel, sec)]
            for f in fs:
                ri, rj = (tuple(np.round(m.juntas[m.barras[f][q]])) in orig for q in ("i", "j"))
                definir_rotulas(m, f, ("M2I", "M3I") if ri else (), ("M2J", "M3J") if rj else ())
        novas += fs
        papel_de.update(dict.fromkeys(fs, papel))
    TO.aplicar(m, t, papel_de)                                # perfis abertos: giro, inserção, excentricidade
    from nucleo.giro_barra import reaplicar as _giros
    _giros(m, t, novas, reais)                                # giro barra a barra guardado na feature (19/dez)
    if desl:                                                  # abraçadeiras entre os tubos afastados
        from nucleo import andaime_exc as AE
        reais = [(a, b, p) for a, b, p, _ in tubos(m, t)]
        abr, pedacos = AV.ligar(m, t, reais, novas)          # pares por tipo (andaime_formas.ligar)
        novas += pedacos + abr
        if t.get("rotuladas"):
            AE.rotular(m, reais, novas, abr, continuos)
    novas += LF.ligar(m, t, novas)                            # abraçadeiras com as outras peças (lig_ext)
    t["barras"] = [f for f in dict.fromkeys(novas) if f in m.barras]
    for f in t["barras"]:
        if t.get("t"):
            m.barras[f]["t"] = t["t"]
    if t["tipo"] in ("torre", "andaime", *AV.TIPOS) and t.get("apoio", "nenhum") != "nenhum":
        rest = APOIOS["Engaste" if t["apoio"] == "engaste" else "Rótula (fixo)"]
        if t["tipo"] in ("andaime", *AV.TIPOS) and t["apoio"] != "engaste":
            rest = (True, True, True, False, False, True)    # pé rotulado sem girar no eixo do montante: com todas
            # as abraçadeiras rotuladas, o montante interno girava solto (matriz singular, andaime 3 × 3 m, 15/dez)
        from nucleo.edicao.filtro_geo import nos_perto_de          # filtro largo + o teste exato de antes
        for j in nos_perto_de(m.juntas, pes, 1.0):
            definir_apoio(m, j, rest)
            if t.get("t"):
                from nucleo.linha_tempo import apoio
                apoio(m, j, t["t"])
    t["_perdidas"] = TC.restaurar(m, guardado, AV.depois_de_gerar(m, t, guardado))   # perdidas: avisadas
    from nucleo.aparar_perfil import reaplicar
    reaplicar(m)                                              # Aparar/Estender de perfil sobre as barras novas
    return t["barras"]


def editar(m, nome: str, **par) -> dict:
    t = next(t for t in lista(_e(m)) if t["nome"] == nome)
    velho = {k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v) for k, v in t.items()}
    from nucleo.trelica_acompanhar import antes_de_editar
    vizinhas = antes_de_editar(m, t, par)                     # colunas/tubos/cargas presos vão junto (22/dez)
    t.update(par)
    try:
        gerar(m, t)
    except ValueError:
        t.clear()
        t.update(velho)
        raise
    t["_vizinhas"] = vizinhas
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
            t.get("giros", {}).pop(k, None)
        if t["tipo"] == TUBOS and not t["extras"]:            # Tubos-N sem tubo nenhum: a feature sai
            apagar(m, t["nome"])
        else:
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
                 nome: str | None = None, solta: bool = False, nova_feature: bool = False) -> str | None:
    """Tubo novo entre os pontos a e b: entra na feature `nome` (ou na que tem barra passando por a ou b — nó ou meio
    da barra, que é dividida ali) e vale ao refazer;
    sem feature (ou solta=True: escolhido "fora das features"), vira barra solta com o tubo pedido;
    nova_feature=True: cria a feature Tubos-N com este tubo (Ø × parede dele = o padrão dela) e devolve o nome."""
    from nucleo.modelador import importar_linhas
    a, b = np.asarray(a, float), np.asarray(b, float)
    if float(np.linalg.norm(b - a)) < 1.0:
        raise ValueError("os dois pontos coincidem")
    k = A.chave(a, b)
    if nova_feature:
        A.secao_tubo(m, D, tw, n)                             # valida antes de criar
        aj = {} if int(n) == 1 else {k: [int(n), float(D), float(tw)]}
        return nova(m, TUBOS, [], diametro=float(D), parede=float(tw), extras=[[k, papel]], ajustes=aj)["nome"]
    ts = [] if solta else lista(_e(m))
    t = next((x for x in ts if x["nome"] == nome), None) if nome else None
    if nome and t is None and not solta:
        raise ValueError(f"a feature {nome} não existe mais")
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
    padrao = t["tipo"] in ("andaime", "plataforma", TUBOS) and (int(n), float(D), float(tw)) == (1, float(t["diametro"]), float(t["parede"]))
    if not padrao:                                            # tubo diferente do padrão da feature: fica no ajuste
        t["ajustes"][k] = [int(n), float(D), float(tw)]
    gerar(m, t)
    return t["nome"]
