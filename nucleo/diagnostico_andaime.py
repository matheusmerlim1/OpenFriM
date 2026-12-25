"""Sugestões do diagnóstico para ANDAIME de tubo e abraçadeira (pedido de 18/dez: "+tubo no feixe, abraçadeira de
segurança, mudar apoio/carga…"). Quando a barra que falha é um tubo de uma feature de andaime (Andaime, Plataforma,
Envolvente, Pega viga, Mão francesa, Contraventamento — nucleo.abracadeiras.FEATURES) ou um tubo solto, o
diagnóstico (nucleo.diagnostico) diz O QUE mudar e ONDE (ferramenta/feature e campo), com uma estimativa:

- tubo que falha (flexão, compressão, equação (9) da EN 12811-1, flecha) → mais um tubo no feixe (n → n+1): a
  razão é refeita com a seção do feixe (AISC: mesma norma da verificação; eq. (9): esforço por tubo ÷ (n+1)/n);
- montante comprimido com flambagem → travar no meio com travessa/diagonal (Contraventamento, Incluir tubo, altura
  do nível): razão refeita com L/2;
- carga concentrada no meio de um vão de tubo → levar a carga para perto do nó/montante ou acrescentar transversal
  no ponto de carga (momento P·a·b/L);
- abraçadeira que escorrega → abraçadeira de segurança encostada (2·Fs,d), trocar a classe/giratória por fixa
  (Tabela C.1) ou dividir a carga com mais um tubo/abraçadeira (÷ (n+1)/n) — nucleo.diagnostico_apoios;
- apoio com arrancamento ou reação alta → ancorar, lastro, distribuir em mais pés, mudar o apoio
  (nucleo.diagnostico_apoios).

Tudo é estimativa com os esforços da análise já feita: o tubo/abraçadeira a mais muda a rigidez e redistribui os
esforços — cada sugestão termina pedindo para rodar de novo."""
from __future__ import annotations

import numpy as np

from nucleo import abracadeiras as AB
from nucleo import diagnostico_papeis as PP
from nucleo import diagnostico_sugestoes as SG
from .idioma import formatar as _f
from .idioma import t as _t
from .texto_br import num as _b

RODAR = "Estimativa com os esforços atuais: rode a análise de novo para confirmar"
FEIXE_CAMPO = {("andaime", "longarina"): "Tubos em cada longarina", ("andaime", "travessa"): "Tubos em cada travessa",
               ("plataforma", "longarina"): "Tubos em cada longarina",
               ("plataforma", "travessa"): "Tubos em cada travessa",
               ("mao", "viga"): "Tubos no feixe da viga", ("mao", "diagonal"): "Tubos no feixe da inclinada",
               ("mao", "pendural"): "Tubos em cada pendural", ("mao", "transversal"): "Tubos em cada transversal"}
NIVEL_CAMPO = {"andaime": "Altura de cada nível", "plataforma": "Altura máx. de cada nível (abaixo)",
               "envolve": "Passo entre anéis"}
VERTICAIS = ("montante", "banzo", "coluna", "poste")
MAX_TUBOS = 6                              # feixe: tenta até n + MAX_TUBOS - 1 tubos
PERTO = 150.0                              # mm: carga "perto do nó" (abraçadeira encostada ao montante)


def mapa(m) -> dict | None:
    """{"tubos": [(a, b, papel, feature | None)], "tubo": {barra: índice}, "barras": {índice: [barras]},
    "no_feat": {nó: feature}} dos tubos de andaime do modelo; None se não há nenhum (modelo sem andaime)."""
    from nucleo import trelica3d as T3
    from nucleo.esboco import esboco_do_modelo
    tubos, tubo, usadas, no_feat = [], {}, set(), {}
    for t in T3.lista(esboco_do_modelo(m)):
        usadas |= set(t.get("barras", []))
        if t["tipo"] not in AB.FEATURES:
            continue
        try:
            tub = AB._tubos(m, t)
        except ValueError:
            continue
        fs = [f for f in t.get("barras", []) if f in m.barras and AB.eh_tubo(m, f)]
        base = len(tubos)
        tubos += [(a, b, p, t) for a, b, p in tub]
        for f, k in zip(fs, AB._tubos_das_barras(m, fs, tub)):
            if k is not None:
                tubo[f] = base + k
        for f in fs:
            for q in ("i", "j"):
                no_feat.setdefault(m.barras[f][q], t)
    for (a, b, papel), g in AB._tubos_soltos(m, usadas):
        tubos.append((np.asarray(a, float), np.asarray(b, float), papel, None))
        for f in g:
            tubo[f] = len(tubos) - 1
    if not tubos:
        return None
    barras: dict = {}
    for f, k in tubo.items():
        barras.setdefault(k, []).append(f)
    return {"tubos": tubos, "tubo": tubo, "barras": barras, "no_feat": no_feat}


def do(papel: str, prep: str = "d") -> str:
    """'do montante' / 'da longarina' (prep "d"), 'neste montante' (prep "nest"), 'o montante' (prep "" ou "o")… —
    frase inteira no idioma da tela (nucleo.diagnostico_papeis; antes artigo + papel concatenados em português)."""
    return PP.frase(papel, prep or "o")


def nome_feature(tb: dict | None) -> str:
    return tb["nome"] if tb else _t("tubo solto")


def _secao_tubo(m, f: int) -> dict | None:
    s = m.secoes.get(m.barras[f]["secao"], {})
    return s if str(s.get("Shape", "")) == "Pipe" and s.get("t3") and s.get("tw") else None


def _razao_feixe(proj, x: dict, s: dict, n: int, n2: int, aisc: dict | None, abrac_res: dict | None,
                 pts: dict | None) -> float:
    """Razão do item x com o feixe de n2 tubos (no lugar de n)."""
    from nucleo import feixe_conjunto as FC
    f = x["barra"]
    lin = x["razao"] * n / n2                                      # esforço por tubo ÷ n2/n (resistência ∝ n)
    if FC.eh_conjunto(s):
        return lin
    if x["tipo"] == "barra" and aisc and f in aisc:
        from nucleo.andaime import dados_tubo
        from nucleo.normas.aisc360_16 import Secao
        try:
            sec = Secao.do_sap(dados_tubo(float(s["t3"]), float(s["tw"]), n2, s.get("Material", "A36")))
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            return lin
        rz = SG.razao_com(proj, f, aisc[f], pts if pts is not None else SG.estacoes_todas(proj, f), sec=sec)
        return lin if rz is None else rz
    if x["tipo"] == "tubo":
        te = next((y for y in ((abrac_res or {}).get("tubos_en") or {}).get("tubos", []) if y["barra"] == f), None)
        if te and all(k in te for k in ("N", "M", "V", "D", "t", "fy")):
            from nucleo.normas import en12811 as EN
            k = n / n2
            gm = ((abrac_res or {}).get("tubos_en") or {}).get("gama_m", EN.GAMA_M_ELU)
            return float(EN.verificar_secao(te["N"] * k, te["M"] * k, te["V"] * k, te["D"], te["t"], te["fy"],
                                            gm)["razao"])
    return lin


def feixe(proj, x: dict, mp: dict, aisc=None, abrac_res=None, pts=None) -> dict | None:
    """Mais um tubo no feixe (n → n2, o menor n2 que passa, até n + MAX_TUBOS - 1)."""
    m = proj.sap
    f = x["barra"]
    s = _secao_tubo(m, f)
    if s is None or f not in mp["tubo"]:
        return None
    _, _, papel, t = mp["tubos"][mp["tubo"][f]]
    n = max(1, int(s.get("Tubos", 1) or 1))
    n2, rz = n, x["razao"]
    for n2 in range(n + 1, n + MAX_TUBOS):
        rz = _razao_feixe(proj, x, s, n, n2, aisc, abrac_res, pts)
        if rz <= 1.0:
            break
    campo = FEIXE_CAMPO.get((t["tipo"], papel)) if t else None
    onde = _f("Ajustar tubo (aba 3) → clique {} → 'Tubos juntos (feixe)' = {}", do(papel, 'nest'), n2) + (
        "; " + _f("ou, para todos os tubos iguais, {} → '{}' = {}", nome_feature(t), _t(campo), n2) if campo else
        f" ({nome_feature(t)})")
    ok = _t("passa" if rz <= 1 else "ainda não passa")
    return {"acao": "feixe", "n": n, "n2": n2, "razao": rz, "onde": onde, "feature": nome_feature(t), "papel": papel,
            "texto": _f("acrescentar tubo no feixe {}: {} → {} tubo(s) juntos — razão {} → {} ({}; resistência e "
                        "rigidez ∝ nº de tubos). Onde: {}. {} (o feixe mais rígido atrai mais esforço).", do(papel),
                        n, n2, _b(x['razao']), _b(rz), ok, onde, _t(RODAR))}


def travar_montante(proj, x: dict, mp: dict, aisc=None, pts=None) -> dict | None:
    """Montante comprimido com flambagem: travessa/diagonal no meio (L → L/2), razão refeita pela norma."""
    m = proj.sap
    f = x["barra"]
    if x["tipo"] != "barra" or x.get("modo") not in ("flambagem", "compressao", "combinada") or not aisc \
            or f not in aisc or f not in mp["tubo"]:
        return None
    _, _, papel, t = mp["tubos"][mp["tubo"][f]]
    if papel not in VERTICAIS and not SG._vertical(m, f):
        return None
    tv = SG.travamento(proj, f, aisc[f], pts)
    if not tv or tv["razao"] >= x["razao"] * 0.97:
        return None
    campo = NIVEL_CAMPO.get(t["tipo"]) if t else None
    nivel = "; " + _f("ou {} → '{}' {} → {} mm", nome_feature(t), _t(campo), _b(t.get('nivel', 0), 0),
                      _b(t.get('nivel', 0) / 2, 0)) if campo and t.get("nivel") else ""
    onde = _f("Contraventamento (aba 3: clique nas linhas de dois montantes, 'Distância máx. entre horizontais' ≤ "
              "{} mm) ou Incluir tubo (Função: Travessa, do meio deste montante ao vizinho)", _b(tv['L2'], 0)) + nivel
    ok = _t("passa" if tv["razao"] <= 1 else "ainda não passa")
    return {"acao": "travar", **tv, "onde": onde, "feature": nome_feature(t), "papel": papel,
            "texto": _f("travar {} no meio com transversal/diagonal (comprimento de flambagem {} → {} mm): razão {} → "
                        "{} ({}). Onde: {}. {}.", do(papel, "o"), _b(tv['L'], 0), _b(tv['L2'], 0), _b(x['razao']),
                        _b(tv['razao']), ok, onde, _t(RODAR))}


def _cargas_no_tubo(m, fs: list, u: np.ndarray, a: np.ndarray) -> list[tuple[float, float, str]]:
    """Cargas concentradas no tubo: [(P perpendicular ao tubo em kN, posição s ao longo do tubo em mm, padrão)]."""
    nos = {m.barras[f][q] for f in fs for q in ("i", "j")}
    out = []

    def perp(F):
        F = np.asarray(F, float)[:3]
        return float(np.linalg.norm(F - (F @ u) * u))
    for nome, pad in m.padroes.items():
        for j, F in pad.nos:
            if j in nos:
                out.append((perp(F) / 1e3, float((np.asarray(m.juntas[j], float) - a) @ u), nome))
        for c in pad.pontos:
            if c.barra in fs:
                pi = np.asarray(m.juntas[m.barras[c.barra]["i"]], float)
                pj = np.asarray(m.juntas[m.barras[c.barra]["j"]], float)
                p = pi + (pj - pi) / np.linalg.norm(pj - pi) * float(c.dist)
                out.append((perp(np.asarray(c.direcao, float) * c.P) / 1e3, float((p - a) @ u), nome))
    return [c for c in out if c[0] > 1e-6]


def _adj(m, mp: dict) -> dict:
    """{nó: {barras}} do modelo (calculado uma vez por diagnóstico)."""
    if "adj" not in mp:
        adj: dict = {}
        for f, b in m.barras.items():
            for n in (b["i"], b["j"]):
                adj.setdefault(n, set()).add(f)
        mp["adj"] = adj
    return mp["adj"]


def _apoios_do_tubo(m, mp: dict, fs: list, u: np.ndarray, a: np.ndarray) -> list[float]:
    """Posições (s, mm) ao longo do tubo dos nós onde outra peça se liga (montante, travessa, abraçadeira)."""
    nos = {m.barras[f][q] for f in fs for q in ("i", "j")}
    proprias, adj = set(fs), _adj(m, mp)
    ligados = {n for n in nos if adj.get(n, set()) - proprias}
    ligados |= {j for j in nos if j in m.restricoes and any(m.restricoes[j])}
    return sorted(float((np.asarray(m.juntas[j], float) - a) @ u) for j in ligados)


def carga_concentrada(proj, x: dict, mp: dict) -> list[dict]:
    """Carga concentrada longe dos apoios num tubo que falha por flexão/flecha: mover a carga para perto do nó ou
    acrescentar transversal no ponto de carga. [] se não houver."""
    m = proj.sap
    f = x["barra"]
    if f not in mp["tubo"] or SG._vertical(m, f):
        return []
    if x["tipo"] == "barra" and x.get("modo") not in ("flexao_forte", "flexao_fraca", "flambagem_lateral", "combinada"):
        return []
    if x["tipo"] not in ("barra", "tubo", "flecha"):
        return []
    k = mp["tubo"][f]
    a, b, papel, t = mp["tubos"][k]
    L = float(np.linalg.norm(b - a))
    if L <= 0:
        return []
    u = (b - a) / L
    fs = mp["barras"].get(k, [f])
    sup = _apoios_do_tubo(m, mp, fs, u, a)
    pior = None
    for P, s, pad in _cargas_no_tubo(m, fs, u, a):
        esq = [q for q in sup if q < s - 1.0]
        dir_ = [q for q in sup if q > s + 1.0]
        if not esq or not dir_:
            continue
        sl, sr = esq[-1], dir_[0]
        aa, bb, Lv = s - sl, sr - s, sr - sl
        if min(aa, bb) <= max(PERTO, 0.15 * Lv):
            continue
        Mp = P * aa * bb / Lv / 1e3                                       # kN·m
        if pior is None or Mp > pior["M"]:
            pior = {"P": P, "a": min(aa, bb), "Lv": Lv, "M": Mp, "padrao": pad}
    if pior is None:
        return []
    P, Lv = pior["P"], pior["Lv"]
    M2 = P * PERTO * (Lv - PERTO) / Lv / 1e3
    red = 100 * (1 - M2 / pior["M"])
    feat = nome_feature(t)
    base = _f("carga concentrada de {} kN (padrão {}) a {} mm do apoio mais próximo, num vão de {} mm {}: momento "
              "P·a·b/L = {} kN·m", _b(P, 2), pior['padrao'], _b(pior['a'], 0), _b(Lv, 0), do(papel),
              _b(pior['M'], 3))
    return [{"acao": "mover_carga", "M": pior["M"], "M2": M2, "reducao": red, "P": P, "Lv": Lv,
             "onde": _f("Cargas → padrão {}", pior['padrao']), "feature": feat,
             "texto": _f("{}. Mudar a carga para perto do nó/montante (≤ {} mm): momento → {} kN·m (−{} % da parcela "
                         "desta carga). Onde: Cargas → padrão {} (mover a carga para o nó da abraçadeira junto ao "
                         "montante). {}.", base, _b(PERTO, 0), _b(M2, 3), _b(red, 0), pior['padrao'], _t(RODAR))},
            {"acao": "transversal", "feature": feat, "onde": _t("Incluir tubo (Função: Travessa)"),
             "texto": _f("ou acrescentar transversal no ponto de carga: Incluir tubo (aba 3, Função: Travessa) do "
                         "ponto de carga {} ao tubo paralelo ({}) — a carga passa a ir direto para a transversal e o vão {} "
                         "se divide em dois. {}.", do(papel, 'dest'), feat, do(papel), _t(RODAR))}]


def sugestoes_tubo(proj, x: dict, mp: dict, aisc=None, abrac_res=None, pts=None) -> list[dict]:
    """Sugestões de andaime para uma barra/tubo/flecha/cortante que falha (vazio se não é tubo de andaime)."""
    if x.get("barra") not in mp["tubo"]:
        return []
    out = [s for s in (feixe(proj, x, mp, aisc, abrac_res, pts), travar_montante(proj, x, mp, aisc, pts)) if s]
    return out + carga_concentrada(proj, x, mp)


def aplicar(proj, diag: dict, aisc: dict | None, abrac_res: dict | None, pts_cache: dict | None = None) -> bool:
    """Acrescenta as sugestões de andaime às falhas, abraçadeiras e apoios de diag (in place). True se mudou algo."""
    from nucleo import diagnostico_apoios as DA
    mp = mapa(proj.sap)
    if mp is None:
        return False
    pts_cache = pts_cache if pts_cache is not None else {}
    mudou = False
    for x in diag["falhas"]:
        if x["tipo"] == "abracadeira":
            novas = DA.sugestoes_abracadeira(x, abrac_res)
            if novas:
                x["sugestoes"] = novas
                mudou = True
            continue
        if x.get("barra") not in mp["tubo"]:
            continue
        pts = pts_cache.get(x["barra"])
        if pts is None and x["tipo"] == "barra":
            pts = pts_cache[x["barra"]] = SG.estacoes_todas(proj, x["barra"], diag.get("analise", "1a"))
        novas = sugestoes_tubo(proj, x, mp, aisc, abrac_res, pts)
        if novas:
            trocadas = {s["acao"] for s in novas}                    # o travar genérico sai se o do andaime diz onde
            if x["tipo"] == "tubo":
                trocadas.add("travar")                               # "tubo duplo / travessa": dito acima, com o onde
            x["sugestoes"] = novas + [s for s in x.get("sugestoes", []) if s["acao"] not in trocadas]
            mudou = True
    mudou = DA.sugestoes_apoios(proj, diag["reacoes"], mp) or mudou
    return mudou
