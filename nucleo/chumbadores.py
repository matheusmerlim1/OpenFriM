"""Chumbadores nos apoios (base em concreto, 19/dez): ao fixar um nó o usuário pode dizer que a fixação é por
chumbadores num piso/bloco de concreto; depois da análise o programa verifica o grupo pelo ACI 318-19 Capítulo 17
(nucleo/chumbadores_aci.py) com as reações do apoio em cada combinação e mostra o chumbador especificado.

No modelo: m.chumbadores = {junta: {...}} (campos e padrões em nucleo/chumbadores_dados.PADRAO): tipo ("pos" =
pós-instalado, furo no concreto existente; "pre" = pré-concretado com cabeça/porca), linhas × colunas e
espaçamentos sx, sy (mm), diâmetro, material, hef (mm), f'c (MPa), fissurado, borda ca,min (mm; None = longe de
bordas), espessura ha (mm; None = não informada), Np do fabricante (kN; pós-instalado), automático (menor diâmetro e
hef que passam), graute sob a placa e fator de majoração das reações (None = automático).
Produto de catálogo (21/dez, "produto" = id da família em nucleo/chumbadores_catalogo, ex. Hilti HIT-HY 200 + HAS-D):
o diâmetro é o tamanho do produto, a hef é a do ETA e a verificação é pela EN 1992-4 (nucleo/chumbadores_en1992);
o automático escolhe o menor tamanho da família que passa. Genérico (produto None): ACI 318-19 Cap. 17. Produto
só com cargas últimas e fator de segurança do fabricante (Âncora): carga admissível do fabricante
(nucleo/chumbadores_adm, reações de serviço × 1,0). produto "todos" (D.TODOS): automático entre o genérico e todos
os produtos do catálogo — o mínimo que passa pelo critério escolhido (nucleo/chumbadores_auto).
Ligação (21/dez, nucleo/chumbadores_geom): placa de base (linhas × colunas) ou ressalto de concreto com a barra
soldada nos n chumbadores em circunferência (raio = meia seção da barra do apoio + d/2, posto aqui em resultados;
bordas pelas 4 faces do ressalto; quantidade automática n_auto = a menor de G.QTDS que passa).
Vergalhão (21/dez, nucleo/chumbadores_vergalhao): material "CA-50" = barra nervurada pré-concretada, ponta reta
(aderência, ld do ACI 25.4.2.4) ou com gancho (eh, ACI 17.6.3.2.2 b); diâmetros da série V8…V32.

Carga: a reação do apoio (F1 F2 F3 M1 M2 M3). O ACI é de estados-limites: reação de combinação de serviço (ASD,
sem majoração) × 1,6; combinação já majorada × 1,0 (nucleo/comparacao.combos_majoradas; sem padrão permanente,
pela norma do modelo). No .$2k: tabela própria OPENSEES INTERFACE - CHUMBADORES (o arquivo só do SAP2000 não leva)."""
from __future__ import annotations

import json

from nucleo import chumbadores_aci as A
from nucleo import chumbadores_adm as ADM
from nucleo import chumbadores_catalogo as K
from nucleo import chumbadores_dados as D
from nucleo import chumbadores_en1992 as E
from nucleo import chumbadores_geom as G
from nucleo import chumbadores_vergalhao as VG

TABELA = "OPENSEES INTERFACE - CHUMBADORES"
_NUM = ("sx", "sy", "hef", "fc")
_OPC = ("borda", "ha", "np", "fator")
_CACHE: dict = {}
CHAVES = ("aco_tracao", "cone", "pullout", "lateral", "fendilhamento", "aco_corte", "borda", "pryout", "adm_tracao",
          "adm_corte", "limites", "interacao")
NOMES = {"aco_tracao": "Aço à tração", "cone": "Ruptura do cone de concreto", "pullout": "Arrancamento / aderência",
         "lateral": "Ruptura lateral", "fendilhamento": "Fendilhamento", "aco_corte": "Aço ao corte",
         "borda": "Ruptura da borda ao corte", "pryout": "Pryout — alavanca",
         "adm_tracao": "Tração ÷ Nadm (fabricante)", "adm_corte": "Corte ÷ Vadm (fabricante)",
         "limites": "Limites do catálogo", "interacao": "Interação tração × corte"}


def _norma(ch: dict):
    """Módulo da verificação: ACI 318-19 (genérico), EN 1992-4 (produto com ETA) ou carga admissível do fabricante."""
    p = ch.get("produto")
    if not p:
        return A
    return ADM if K.admissivel(p) else E


def rotulos(ch: dict) -> dict:
    return VG.rotulos(A.ROTULOS, ch) if VG.e_vergalhao(ch) else _norma(ch).ROTULOS


def rotulo_governa(r: dict) -> str:
    """Verificação que governa um resultado de resultados(), com o item da norma do chumbador."""
    return rotulos(r["ch"]).get(r["governa"], "–")


def normalizar(ch: dict | None) -> dict:
    """Dados completos e conferidos (ValueError com a explicação se algo não serve)."""
    c = {**D.PADRAO, **(ch or {})}
    if c["tipo"] not in D.TIPOS:
        raise ValueError(f"tipo de chumbador desconhecido: {c['tipo']}")
    for k, ops in (("auto_criterio", D.CRITERIOS), ("auto_tipos", D.AUTO_TIPOS), ("carga_fs", D.CARGAS_FS)):
        if c[k] not in ops:
            raise ValueError(f"{k} desconhecido: {c[k]} (use {', '.join(ops)})")
    c["produto"] = c.get("produto") or None
    VG.normalizar(c)                                                # ponta/eh; CA-50 ⇔ série do vergalhão
    if c["produto"] == D.TODOS and c["d"] not in D.DIAMETROS and not D.vergalhao(c["d"]):
        c["d"] = D.PADRAO["d"]                         # vindo de um produto: o genérico do automático volta ao padrão
    if c["produto"] in (None, D.TODOS):
        D.diametro(c["d"])                                           # genérico (também o do automático-todos)
    D.material(c["material"])
    c["linhas"], c["colunas"] = int(c["linhas"]), int(c["colunas"])
    if not (1 <= c["linhas"] <= 10 and 1 <= c["colunas"] <= 10):
        raise ValueError("linhas e colunas de chumbadores: de 1 a 10")
    for k in _NUM:
        c[k] = float(c[k])
    for k in _OPC:
        c[k] = float(c[k]) if c[k] not in (None, "") and float(c[k]) > 0 else None
    if c["hef"] <= 0 or c["fc"] <= 0:
        raise ValueError("hef e f'c têm de ser maiores que zero")
    if (c["colunas"] > 1 and c["sx"] <= 0) or (c["linhas"] > 1 and c["sy"] <= 0):
        raise ValueError("espaçamento entre chumbadores tem de ser maior que zero")
    for k in ("fissurado", "auto", "graute"):
        c[k] = bool(c[k])
    G.normalizar(c)
    if c["produto"] == D.TODOS:
        c["auto"] = True
    elif c["produto"]:
        if c["d"] not in K.tamanhos(c["produto"]):
            if not c["auto"]:
                K.item(c["produto"], c["d"])                       # ValueError com os tamanhos da família
            c["d"] = K.tamanhos(c["produto"])[0]
        c["tipo"], c["hef"] = "pos", float(K.item(c["produto"], c["d"])["hef"])
    return c


def definir(m, j: int, ch: dict | None):
    """Chumbador na junta j (que tem de ser apoio); None tira."""
    if ch is None:
        m.chumbadores.pop(j, None)
        return
    if not any(m.restricoes.get(j, ())):
        raise ValueError(f"o nó {j} não é apoio: fixe o nó antes de pôr o chumbador")
    m.chumbadores[j] = normalizar(ch)


def n_chumbadores(ch: dict) -> int:
    return G.n(ch)


def texto(ch: dict) -> str:
    """'4 × M16 ASTM F1554 Gr 36, hef 120 mm (pós-instalado)' ou '4 × Hilti HAS-D M16 (HIT-HY 200), hef 125 mm';
    ressalto: + ' em ressalto 300 × 300 × 300 mm (R 92 mm), soldados na barra'."""
    return _texto(ch) + G.texto(ch)


def _texto(ch: dict) -> str:
    p = ch.get("produto")
    if p == D.TODOS:
        return f"{n_chumbadores(ch)} × automático entre todos os produtos ({D.AUTO_TIPOS[ch['auto_tipos']]})"
    if p:
        tipo = K.familia(p)["tipo"]
        if K.admissivel(p):
            return (f"{n_chumbadores(ch)} × {K.texto_item(p, ch['d'])} — {tipo}, carga admissível do fabricante "
                    f"(Fs {ADM.fs(ch):g})")
        return f"{n_chumbadores(ch)} × {K.texto_item(p, ch['d'])}, hef {ch['hef']:.0f} mm — {tipo}"
    if VG.e_vergalhao(ch):
        return VG.texto(ch, n_chumbadores(ch))
    return (f"{n_chumbadores(ch)} × {D.texto_diametro(ch['d'])} {D.MATERIAIS[ch['material']][0]}, hef "
            f"{ch['hef']:.0f} mm ({D.TIPOS_CURTO[ch['tipo']]})")


def avisos_geometria(ch: dict) -> list[str]:
    """Mínimos de espaçamento, borda e embutimento (Petrobras N-0134: embutimento ≥ 5d no pós-instalado; espaçamento
    ≥ 3d e ≥ 100 mm; borda ≥ 4d e ≥ 100 mm) e hef ≤ max(2/3·ha; ha − 100 mm) no pós-instalado (ACI 17.9.4)."""
    if ch.get("produto") == D.TODOS:
        return []                                                   # avisos do escolhido, no resultado
    if ch.get("produto"):
        return (ADM.avisos(ch) if K.admissivel(ch["produto"]) else K.avisos(ch)) + G.avisos(ch)   # catálogo / ETA
    d = D.diametro(ch["d"])[0]
    out = []
    if ch["tipo"] == "pos" and ch["hef"] < 5 * d - 1e-6:
        out.append(f"embutimento hef = {ch['hef']:.0f} mm < 5d = {5 * d:.0f} mm (N-0134)")
    smin = max(3 * d, 100.0)
    for k, s in G.espacamentos(ch):
        if s < smin - 1e-6:
            out.append(f"espaçamento {k} = {s:.0f} mm < {smin:.0f} mm (3d e 100 mm, N-0134)")
    cmin, c = max(4 * d, 100.0), G.c_min(ch)
    if c is not None and c < cmin - 1e-6:
        out.append(f"distância à borda {c:.0f} mm < {cmin:.0f} mm (4d e 100 mm, N-0134)")
    if ch["tipo"] == "pos" and ch["ha"] and ch["hef"] > max(2 * ch["ha"] / 3, ch["ha"] - 100) + 1e-6:
        out.append(f"hef = {ch['hef']:.0f} mm grande para a espessura ha = {ch['ha']:.0f} mm (ACI 17.9.4)")
    if ch["fc"] > A.FC_MAX[ch["tipo"]]:
        out.append(f"f'c limitado a {A.FC_MAX[ch['tipo']]:.0f} MPa no cálculo (ACI 17.3.1)")
    if ch["tipo"] == "pos" and not ch["np"]:
        out.append("Np do fabricante (ETA/ESR) — não verificado")
    if VG.e_vergalhao(ch):                                          # a solda vai no aviso do vergalhão
        return out + [a for a in G.avisos(ch) if a != G.NOTA_SOLDA] + VG.avisos(ch)
    return out + G.avisos(ch)


def fator(m, combo: str, ch: dict, adm: bool | None = None) -> float:
    """Fator que leva a reação da combinação ao valor de cálculo do ACI 318 / EN 1992-4 (estados-limites); carga
    admissível do fabricante (adm; None = pelo produto): 1,0 (reação de serviço)."""
    if ch.get("fator"):
        return float(ch["fator"])
    if K.admissivel(ch.get("produto")) if adm is None else adm:
        return 1.0
    from nucleo.comparacao import combos_majoradas
    maj = combos_majoradas(m, [combo])
    if maj is None:
        from nucleo.normas import NORMAS, metodo_do_modelo, norma_do_modelo
        maj = NORMAS[norma_do_modelo(m)]["majoradas"](metodo_do_modelo(m))
    return 1.0 if maj else D.FATOR_SERVICO


def verificar(ch: dict, cargas: list) -> dict:
    """Envoltória do grupo: cargas = [(combo, R (N, N·mm), fator)]. Devolve a pior combinação com as razões."""
    pior = None
    for combo, R, fat in cargas:
        f = A.forcas(ch, [fat * x for x in R])
        r = _norma(ch).razoes(ch, f)
        k, v = max(((k, v) for k, v in r.items() if v is not None), key=lambda kv: kv[1], default=("aco_tracao", 0.0))
        if pior is None or v > pior["razao"]:
            pior = {"combo": combo, "fator": fat, "Nua": f["Nua"], "Vua": f["Vua"], "razoes": r, "governa": k,
                    "razao": v, "sem_braco": f["sem_braco"]}
    return pior or {"combo": "–", "fator": 1.0, "Nua": 0.0, "Vua": 0.0, "razoes": {}, "governa": None,
                    "razao": 0.0, "sem_braco": []}


def hefs_genericos(ch: dict, d: str) -> list[float]:
    """hef testadas no automático do genérico para o diâmetro d: a partir da digitada (pós-instalado: ≥ 5d), limitadas
    pela espessura do concreto (ACI 17.9.4)."""
    lista = D.HEF_PRE if ch["tipo"] == "pre" else D.HEF_POS
    dn = D.diametro(d)[0]
    hmin = max(ch["hef"], 5 * dn if ch["tipo"] == "pos" else 0.0)
    hefs = sorted({hmin, *[h for h in lista if h >= hmin]})
    if ch["tipo"] == "pos" and ch["ha"]:
        hefs = [h for h in hefs if h <= max(2 * ch["ha"] / 3, ch["ha"] - 100)] or hefs[:1]
    elif G.ressalto(ch):                                            # cabeça com cobrimento no ressalto + laje
        hefs = [h for h in hefs if h <= ch["ha"] - G.COBRIMENTO] or hefs[:1]
    return [float(h) for h in hefs]


def automatico(ch: dict, cargas: list, cargas_adm: list | None = None) -> tuple[dict, dict]:
    """Menor diâmetro (da mesma família: métrica ou polegada) e, nele, a menor hef ≥ a digitada que passam
    (razão ≤ 1); no pós-instalado a hef começa em 5d. Nada passa: o maior diâmetro com a maior hef.
    Produto de catálogo: o menor tamanho da família que passa (hef do ETA / embutimento da tabela); nada passa: o
    maior. produto "todos": nucleo/chumbadores_auto (cargas_adm = as mesmas reações com fator 1,0).
    Ressalto com quantidade automática (n_auto): a menor quantidade de G.QTDS que passa (em cada uma, a busca de
    diâmetro/hef acima); nada passa: a de menor razão."""
    if G.ressalto(ch) and ch.get("n_auto"):
        melhor = None
        for q in G.QTDS:
            c, res = automatico({**ch, "n": q, "n_auto": False}, cargas, cargas_adm)
            c = {**c, "n_auto": True}
            if res["razao"] <= 1.0:
                return c, res
            if melhor is None or res["razao"] < melhor[1]["razao"]:
                melhor = (c, res)
        return melhor
    if not ch["auto"] and ch.get("produto") != D.TODOS:
        return ch, verificar(ch, cargas)
    if ch.get("produto") == D.TODOS:
        from nucleo.chumbadores_auto import automatico_todos
        return automatico_todos(ch, cargas, cargas if cargas_adm is None else cargas_adm)
    if ch.get("produto"):
        ult = None
        for d in K.tamanhos(ch["produto"]):
            c = normalizar({**ch, "d": d})
            ult = (c, verificar(c, cargas))
            if ult[1]["razao"] <= 1.0:
                break
        return ult
    ult = None
    for d in D.familia(ch["d"]):
        for h in hefs_genericos(ch, d):
            c = {**ch, "d": d, "hef": h}
            res = verificar(c, cargas)
            ult = (c, res)
            if res["razao"] <= 1.0:
                return c, res
    return ult


def _cargas(m, ch: dict, j: int, reac: list, adm: bool | None = None) -> list:
    """[(combo, R em N e N·mm, fator)] do apoio j; reac = [(combo, {junta: linha da tabela de reações (kN)})]."""
    out = []
    for combo, rs in reac:
        r = rs.get(j)
        if r is not None:
            R = [r["F1"] * 1e3, r["F2"] * 1e3, r["F3"] * 1e3, r["M1"] * 1e6, r["M2"] * 1e6, r["M3"] * 1e6]
            out.append((combo, R, fator(m, combo, ch, adm)))
    return out


def resultados(proj, rodadas: list | None = None) -> list[dict]:
    """Por apoio com chumbador: o chumbador especificado (o digitado ou o do automático), a combinação que governa,
    Nua e Vua de cálculo do grupo (N), as razões e a verificação que governa, e os avisos."""
    m = proj.sap
    chs = {j: c for j, c in sorted(getattr(m, "chumbadores", {}).items()) if j in m.restricoes}
    if not chs:
        return []
    rods = list(proj.rodadas.values()) if rodadas is None else list(rodadas)
    rods = [r for r in rods if r.analise != "flamb" and r.final.reacoes is not None]
    if not rods:
        return []
    chave = (id(proj), tuple((id(r), r.combo, r.segundos) for r in rods), json.dumps(chs, sort_keys=True, default=str),
             json.dumps(getattr(m, "verificacao", {}), sort_keys=True, default=str))
    if chave in _CACHE:
        return _CACHE[chave]
    reac = [(rod.combo, {r["Joint"]: r for r in proj.reacoes(rod)}) for rod in rods]
    out = []
    for j, ch in chs.items():
        ch = normalizar(ch)
        if G.ressalto(ch):
            ch["r_membro"] = G.meia_secao(m, j)                     # chumbadores encostados na barra do apoio
        cargas = _cargas(m, ch, j, reac)
        adm = _cargas(m, ch, j, reac, adm=True) if ch["produto"] == D.TODOS else None
        auto = ch["auto"] or (G.ressalto(ch) and ch["n_auto"])
        esp, res = automatico(ch, cargas, adm) if auto else (ch, verificar(ch, cargas))
        av = avisos_geometria(esp) + [f"momento {e} sem braço (uma fila de chumbadores): não resistido pelo grupo"
                                      for e in res["sem_braco"]]
        out.append({"junta": j, "nome": m.nome_junta(j), "ch": esp, "texto": texto(esp), **res, "avisos": av})
    _CACHE.clear()
    _CACHE[chave] = out
    return out


def notas(res: list[dict]) -> list[str]:
    """Notas das normas usadas nos resultados (ACI 318-19 para o genérico, EN 1992-4 + ETA para os produtos com ETA,
    carga admissível do fabricante para os de catálogo) e a regra do automático entre todos os produtos."""
    prods = {r["ch"].get("produto") for r in res}
    out = [D.NOTA] if None in prods else []
    if any(VG.e_vergalhao(r["ch"]) for r in res):
        out.append(VG.NOTA)
    for p in sorted(x for x in prods if x and x != D.TODOS):
        f = K.familia(p)
        if K.admissivel(p):
            out.append(f"{ADM.NOTA} {f['nome']} ({f['tipo']}): {f['fonte']}; Fs: {f['fs_fonte']}.")
        else:
            out.append(f"{E.NOTA} {f['nome']} ({f['tipo']}): {f['fonte']}.")
    if any(r["ch"].get("origem") == D.TODOS for r in res):
        from nucleo.chumbadores_auto import NOTA as NOTA_AUTO
        out.append(NOTA_AUTO)
    return out


def nota_relatorio(res: list[dict]) -> str:
    base = ("Nua, Vua = tração e corte de cálculo do grupo (reação × fator: 1,6 nas combinações de serviço, 1,0 nas "
            "majoradas); razão = solicitação ÷ resistência de cálculo.")
    if any(K.admissivel(r["ch"].get("produto")) for r in res):
        base += (" Carga admissível do fabricante: reação de serviço × 1,0 por chumbador; razão = N/Nadm e V/Vadm "
                 "(Nadm = Nult/Fs); interação linear N/Nadm + V/Vadm ≤ 1,0.")
    if any(r["ch"].get("produto") and not K.admissivel(r["ch"]["produto"]) for r in res):
        base += " EN 1992-4: interação (7.2.3) = maior de (N/NRd,s)² + (V/VRd,s)² e βN^1,5 + βV^1,5."
    if any(not r["ch"].get("produto") for r in res):
        base += " ACI 318-19: interação (17.8.3) = (N + V)/1,2."
    if any(G.ressalto(r["ch"]) for r in res):
        base += " " + G.NOTA
    return " ".join([base, *notas(res)])


NOTA_RELATORIO = ("Nua, Vua = tração e corte de cálculo do grupo (reação × fator: 1,6 nas combinações de serviço, "
                  "1,0 nas majoradas); razão = solicitação ÷ φ·resistência; interação (17.8.3) = (N + V)/1,2. "
                  + D.NOTA)


def resumo(r: dict) -> str:
    """'4 × M16 ASTM F1554 Gr 36, hef 120 mm (pós-instalado) — razão 0,63 (ruptura do cone de concreto)'."""
    gov = rotulo_governa(r).split(" (")[0]
    return f"{r['texto']} — razão {r['razao']:.2f} ({gov})".replace(".", ",")


COLUNAS = ["Apoio", "Chumbador especificado", "Combinação", "Fator", "Nua (kN)", "Vua (kN)",
           *[NOMES[k] for k in CHAVES], "Razão", "Governa", "Observação"]


def tabela(proj, rodadas: list | None = None):
    """Tabela "Chumbadores" no formato das Tabelas de resultados (Ctrl+T): (nome, colunas, linhas), kN."""
    lin = []
    for r in resultados(proj, rodadas):
        rz = [round(r["razoes"][k], 3) if r["razoes"].get(k) is not None else "–" for k in CHAVES]
        lin.append([r["nome"], r["texto"], r["combo"], r["fator"], r["Nua"] / 1e3, r["Vua"] / 1e3, *rz,
                    round(r["razao"], 3), rotulo_governa(r), "; ".join(r["avisos"]) or "–"])
    return ("Chumbadores", list(COLUNAS), lin)


def linhas_log(proj, rodadas: list | None = None) -> list[str]:
    out = [f"Chumbador no apoio {r['nome']}: {resumo(r)}; {r['combo']} (reação × {r['fator']:g}): Nua = "
           f"{r['Nua'] / 1e3:.3g} kN, Vua = {r['Vua'] / 1e3:.3g} kN"
           + (f" — atenção: {'; '.join(r['avisos'])}" if r["avisos"] else "") for r in resultados(proj, rodadas)]
    if out:
        out += ["Chumbadores: " + t for t in notas(resultados(proj, rodadas))]
    return out


def rotulo_vista(r: dict) -> str:
    """Texto curto do rótulo na vista 3D: '4×M16 F1554 Gr 36 hef 120 — 0,63'."""
    ch = r["ch"]
    p = ch.get("produto")
    if p:
        hef = ("" if K.admissivel(p) else f" hef {ch['hef']:.0f}") + (" ressalto" if G.ressalto(ch) else "")
        return (f"{n_chumbadores(ch)}×{K.familia(p)['vista']} {K.texto_tamanho(p, ch['d'])}{hef} — "
                f"{r['razao']:.2f}").replace(".", ",")
    if VG.e_vergalhao(ch):
        return f"{VG.vista(ch, n_chumbadores(ch))}{' ressalto' if G.ressalto(ch) else ''} — {r['razao']:.2f}".replace(
            ".", ",")
    mat = D.MATERIAIS[ch["material"]][0].replace("ASTM ", "").replace("ISO 898-1 classe", "ISO")
    res = " ressalto" if G.ressalto(ch) else ""
    return f"{n_chumbadores(ch)}×{D.texto_diametro(ch['d'])} {mat} hef {ch['hef']:.0f}{res} — {r['razao']:.2f}".replace(
        ".", ",")


# ---- gravação (.$2k): nucleo/chumbadores_s2k ------------------------------------------------------------------
def linhas_s2k(m, nome_junta) -> list[dict]:
    from nucleo.chumbadores_s2k import linhas_s2k as f
    return f(m, nome_junta)


def ler_s2k(linhas: list[dict] | None, junta) -> dict:
    from nucleo.chumbadores_s2k import ler_s2k as f
    return f(linhas, junta)
