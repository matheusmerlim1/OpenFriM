"""Verificar norma em lote (rodada 9 de tempo, 18/dez): a razão de TODAS as estações de uma combinação numa conta
numpy, em vez do laço por estação de cada verificar_barra sobre ~1 milhão de dicts (modelo de 17 mil barras).

Como fica igual bit a bit: o lote só ESCOLHE a combinação que governa cada barra (a 1ª com a maior razão > 0, como o
`if r > melhor.razao` do laço); o Resultado sai da própria verificar_barra da norma chamada só com as estações dessa
combinação — a mesma conta de antes, que dá a mesma razão, equação, estação e detalhes. As razões do lote usam as
mesmas operações, na mesma ordem, dos números da norma (soma, divisão e multiplicação de float64 dão o mesmo
resultado em numpy e em Python; o √(M2² + M3²) do tubo vem do próprio math.hypot).

Cada norma dá preparar(sec, E, nu, Fy, L, metodo, **opcoes) → (linha, por_combo) ou None (barra pela norma inteira,
sem lote: forma sem lote, conta que levantaria erro, divisor nulo) e razoes(colunas, P, Mh, M2, M3) → razão de
cada estação. linha = constantes da barra (tupla de floats; colunas de razoes; coluna 0 = 1,0 no tubo de momento
resultante); por_combo(combo, xs, m3s) → linha da combinação ou None (divisor nulo → barra pela norma inteira); ou
({chave: linha}, chave(combo)) quando a linha só depende de uma chave da combinação (acréscimo de 1/3 da ASD)."""
from __future__ import annotations

import math

import numpy as np

from .aisc360_16 import Resultado

# formas verificadas só pela AISC 360 (e pela DNV, que usa as resistências dela): tubo retangular (aisc_tubo_ret)
FORMAS_SO_AISC = {"AISC 360": ("Box/Tube", "Tee", "Rectangular", "Circle", "Double Channel"),   # erros-33
                  "DNV-OS-C": ("Box/Tube",),
                  "AISC ASD": ("Box/Tube", "Angle", "Double Angle"),   # ASD 89/API como o SAP2000 (erros-13)
                  "API RP 2": ("Box/Tube", "Angle", "Double Angle")}
_SEG: dict = {}             # id(estrutura) → (estrutura, frames, ini, fim, posição de cada frame, segmento da estação)


class Combo:
    """Esforços de uma combinação para a norma: colunas (N, N·mm) de todas as estações, as barras em ordem e as
    estações de cada uma contíguas (ini, fim)."""
    __slots__ = ("nome", "xs", "P", "V2", "V3", "T", "M2", "M3", "frames", "fra", "ini", "fim", "pos", "seg", "_mh",
                 "_ext")

    def __init__(self, nome, est, cols):
        from ..saida_sap import COLS
        self.nome, self.xs = nome, est["x"]
        for k, m in zip(COLS, (1e3, 1e3, 1e3, 1e6, 1e6, 1e6)):
            setattr(self, k, cols[k] * m)                # o `list(cols[k] * m)` de estacoes_norma, sem a lista
        g = _SEG.get(id(est))
        if g is None or g[0] is not est:
            fr = np.asarray(est["frame"], dtype=np.int64)
            n = len(fr)
            ini = np.flatnonzero(np.r_[True, fr[1:] != fr[:-1]]) if n else np.zeros(0, int)
            fim = np.r_[ini[1:], n].astype(int)
            frames = [est["frame"][k] for k in ini]
            seg = np.repeat(np.arange(len(ini)), fim - ini)
            g = _SEG[id(est)] = (est, frames, fr[ini], ini, fim, {f: s for s, f in enumerate(frames)}, seg)
            while len(_SEG) > 8:
                _SEG.pop(next(iter(_SEG)))
        self.frames, self.fra, self.ini, self.fim, self.pos, self.seg = g[1:]
        self._mh = self._ext = None

    def extremos(self):
        """Por segmento, em listas: M3 da 1ª e da última estação, |M3| e |M2| delas, maior |M3| e |M2| e se há NaN
        (asd89.cm_cb_segmento, r42) — o que cm_eixos/_cb_asd tiram das estações ordenadas por x; None se em algum
        segmento x não está em ordem (aí a ordenação de cada barra, como antes). Guardado com os próprios M3/M2: a
        cópia da sobrecarga alternada (outro M3) calcula de novo."""
        if self._ext is None or self._ext[0] is not self.M3 or self._ext[1] is not self.M2:
            ext = False
            ini, fim, xs = self.ini, self.fim, np.asarray(self.xs, float)
            if len(ini) and len(xs):
                d = np.diff(xs)
                dentro = np.ones(len(d), bool)
                dentro[fim[:-1] - 1] = False                 # passagem de uma barra para a outra
                if not (d[dentro] < 0).any():
                    a3, a2, ult = np.abs(self.M3), np.abs(self.M2), fim - 1
                    nan = np.logical_or.reduceat(np.isnan(a3) | np.isnan(a2) | np.isnan(xs), ini)
                    ext = tuple(v.tolist() for v in (self.M3[ini], self.M3[ult], a3[ini], a3[ult], a2[ini], a2[ult],
                                                     np.maximum.reduceat(a3, ini), np.maximum.reduceat(a2, ini), nan))
            self._ext = (self.M3, self.M2, ext)
        return self._ext[2] or None

    def mh(self) -> np.ndarray:
        """math.hypot(M2, M3) de cada estação (o momento resultante do tubo, o mesmo número da norma)."""
        if self._mh is None:
            self._mh = np.array(list(map(math.hypot, self.M2.tolist(), self.M3.tolist())), float)
        return self._mh

    def pontos(self, s: int) -> list[dict]:
        """Estações do segmento s como as de estacoes_norma: {"x", "P", "V2", "V3", "T", "M2", "M3"} (np.float64)."""
        k, j = int(self.ini[s]), int(self.fim[s])
        return [{"x": x, "P": P, "V2": V2, "V3": V3, "T": T, "M2": M2, "M3": M3} for x, P, V2, V3, T, M2, M3 in
                zip(self.xs[k:j], self.P[k:j], self.V2[k:j], self.V3[k:j], self.T[k:j], self.M2[k:j], self.M3[k:j])]


def combo_da_rodada(proj, rod) -> Combo:
    from ..saida_sap import esforcos_colunas
    est, cols = esforcos_colunas(proj.sap, proj.mapa(rod.combo), rod.final)
    return Combo(rod.combo, est, cols)


def estacoes_completas(dados: list[Combo], f) -> dict:
    """{combo: estações} da barra em todas as combinações — o por_barra[f] de antes (estacoes_norma)."""
    out: dict = {}
    for cd in dados:
        s = cd.pos.get(f)
        if s is not None:
            out.setdefault(cd.nome, []).extend(cd.pontos(s))
    return out


def verificar(func, preparar, razoes, itens: list, dados: list[Combo], metodo, opc: dict) -> list:
    """itens = [(sec, E, nu, Fy, L, f)] → [Resultado] na mesma ordem, iguais aos de func com todas as estações."""
    n = len(itens)
    preps, feitos = [], {}
    for sec, E, nu, Fy, L, f in itens:
        chave = (id(sec), E, nu, Fy, L)               # barras da mesma seção, material e comprimento: as mesmas contas
        if chave not in feitos:
            p = None
            if preparar is not None:
                try:
                    p = preparar(sec, E, nu, Fy, L, metodo, **opc)
                except Exception:  # noqa: BLE001 — a barra vai pela norma inteira, que levanta o mesmo erro
                    p = None
            feitos[chave] = p
        preps.append(feitos[chave])
    inteira = np.array([p is None for p in preps], bool)
    if len(dados) < 2 or len({cd.nome for cd in dados}) != len(dados):
        inteira[:] = True               # 1 combinação: nada a escolher; repetida: as estações se juntavam
    melhor, venc = np.zeros(n), np.full(n, -1)
    fixas = [p[0] for p in preps if p is not None and p[1] is None]
    fixas += [next(iter(p[0].values())) for p in preps if p is not None and isinstance(p[0], dict)]
    nc = len(fixas[0]) if fixas else 0
    tab = np.full((n + 1, max(nc, 1)), math.nan)       # linha fixa de cada barra (NaN: por combinação/inteira)
    grupos: dict = {}                                  # chave(combo) → ([barras], {valor da chave: [linhas]})
    for i, p in enumerate(preps):
        if p is not None and p[1] is None:
            tab[i] = p[0]
        elif p is not None and isinstance(p[0], dict):
            g = grupos.setdefault(p[1], ([], {}))
            g[0].append(i)
            for k, lin in p[0].items():
                g[1].setdefault(k, []).append(lin)
    porc = [i for i, p in enumerate(preps) if p is not None and p[1] is not None and not isinstance(p[0], dict)]
    try:
        frs = np.array([it[5] for it in itens], np.int64)
    except (TypeError, ValueError, OverflowError):    # barras sem número inteiro: pela norma inteira
        frs, inteira[:] = np.zeros(n, np.int64), True
    if not inteira.all():
        for ci, cd in enumerate(dados):
            tabc = tab
            if grupos:                                 # linhas que dependem só de uma chave da combinação
                tabc = tab.copy()
                for chave, (ids, linhas) in grupos.items():
                    k = chave(cd.nome)
                    if k not in linhas:
                        inteira[ids] = True
                        continue
                    tabc[ids] = linhas[k]
            tab2 = _combo(cd, ci, frs, tabc, porc, itens, preps, inteira, razoes, melhor, venc)
            if tab2 is not tabc:
                tab = tab2
    out = []
    for i, (sec, E, nu, Fy, L, f) in enumerate(itens):
        if inteira[i]:
            out.append(func(sec, E, nu, Fy, L, estacoes_completas(dados, f), metodo, **opc))
        elif venc[i] < 0:
            out.append(Resultado())
        else:
            cd = dados[venc[i]]
            out.append(func(sec, E, nu, Fy, L, {cd.nome: cd.pontos(cd.pos[f])}, metodo, **opc))
    return out


def _combo(cd: Combo, ci: int, frs, tab, porc, itens, preps, inteira, razoes, melhor, venc) -> np.ndarray:
    """Razões de todas as estações da combinação; atualiza a maior razão (estrita, na ordem) de cada barra.
    Devolve a tabela de linhas fixas (aumentada se a 1ª linha por combinação definiu o nº de colunas)."""
    n = len(frs)
    if not n or not len(cd.frames):
        return tab
    ii = np.searchsorted(frs, cd.fra)
    ii = np.where((ii < n) & (frs[np.minimum(ii, n - 1)] == cd.fra), ii, n)
    extra = {}
    for i in porc:                                   # constantes que dependem da combinação (Cb, acréscimo de 1/3)
        s = cd.pos.get(itens[i][5])
        if s is None or inteira[i]:
            continue
        k, j = int(cd.ini[s]), int(cd.fim[s])
        fn = preps[i][1]
        lin = fn(cd.nome, cd.xs[k:j], cd.M3[k:j], cd.M2[k:j], seg=(cd, s)) if getattr(fn, "m2", False) else \
            fn(cd.nome, cd.xs[k:j], cd.M3[k:j])
        if lin is None:
            inteira[i] = True
        else:
            extra[s] = lin
    if extra and tab.shape[1] != len(next(iter(extra.values()))):
        tab = np.full((n + 1, len(next(iter(extra.values())))), math.nan)   # só linhas por combinação
    linhas = tab[ii]
    if extra:
        linhas[list(extra)] = list(extra.values())
    linhas[inteira[np.minimum(ii, n - 1)] & (ii < n)] = math.nan
    if np.isnan(linhas[:, 0]).all():
        return tab
    smax = np.maximum.reduceat(razoes_estacoes(cd, linhas[cd.seg].T, razoes), cd.ini)
    ok = ii < n
    b, v = ii[ok], smax[ok]
    sobe = v > melhor[b]
    melhor[b[sobe]] = v[sobe]
    venc[b[sobe]] = ci
    return tab

def razoes_estacoes(cd: Combo, C: np.ndarray, razoes) -> np.ndarray:
    """Razão de cada estação da combinação com as colunas C (uma linha da barra por estação); NaN → −∞."""
    mh = cd.mh() if (C[0] == 1.0).any() else np.zeros(len(cd.P))     # coluna 0 = tubo (momento resultante)
    with np.errstate(all="ignore"):
        if getattr(razoes, "torcao", False) and np.isfinite(C[-1]).any():     # tubo retangular: H3-6
            r = razoes(C, cd.P, mh, cd.M2, cd.M3, cd.V2, cd.V3, cd.T)
        else:
            r = razoes(C, cd.P, mh, cd.M2, cd.M3)
    return np.where(np.isnan(r), -np.inf, r)


AVISO_CAP = ("capacidades sobrescritas no SAP2000 (Pnc, Pnt, Mn3, Mn2 / Fa, Ft, Fb3, Fb2) não aplicadas nesta forma "
             "(cantoneira, dupla cantoneira, tubo retangular): razão com as capacidades do programa")


def verificar_modelo(sap, dados: list[Combo], norma: str, metodo, opc: dict) -> dict:
    """{barra: razão, equação, combinação…} de Projeto.verificar_aisc: as barras com estações em alguma combinação,
    em ordem, das formas verificadas pela norma (cantoneira simples e dupla só na AISC 360, sem lote)."""
    from ..conversor_sap import FORMAS_VERIFICADAS
    from . import NORMAS
    from .aisc360_16 import Secao
    from dataclasses import replace
    from .composto import verificavel
    from ..sap.props_sap import AVISO_SAP, de_projeto, fora_do_sap     # propriedades com que o SAP2000 dimensiona
    from .destravado import fatores
    from .fator_k import NORMAS_K, fatores_k
    from . import sobrescritas as SO
    formas = FORMAS_VERIFICADAS + (("Angle",) if norma.startswith("AISC 360") or "14762" in norma else ()) + \
        (("Double Angle",) if norma.startswith("AISC 360") else ()) + FORMAS_SO_AISC.get(norma[:8], ())
    com = set().union(*(cd.pos for cd in dados)) if dados else set()
    pelo_obj: set = set()
    ks = fatores(sap, pelo_obj)                      # comprimentos destravados por eixo, como o SAP2000 (19/dez)
    kk = fatores_k(sap) if norma in NORMAS_K else {}    # K dos pilares deslocáveis (ASD 89 / API, como o SAP2000)
    itens, info, secs, fora, sem_cap = [], [], {}, set(), set()
    for f, b in sorted(sap.barras.items()):
        if f not in com or b.get("linga") or str(b["secao"]).startswith("ABRACADEIRA"):
            continue                                 # linga: cabo/corrente/cinta; abraçadeira do andaime: EN 12811
        s = sap.secoes[b["secao"]]
        if s.get("Concreto"):                        # concreto (Rectangular/Circle): aba 4
            continue
        if str(s.get("Shape", "")) not in formas and not (norma.startswith("NBR") and verificavel(s)):
            continue
        mat = sap.materiais[s["Material"]]
        L = float(np.linalg.norm(sap.juntas[b["j"]] - sap.juntas[b["i"]]))
        if b.get("off"):                             # end offsets: comprimento livre, entre as faces (erros-37)
            L -= min(b["off"][0] + b["off"][1], 0.99 * L)
        kx, ky, kz = ks.get(f, (1.0, 1.0, 1.0))
        k33, k22 = kk.get(f, (1.0, 1.0))
        ow = SO.da_barra(sap, norma, f)              # sobrescritas do SAP2000 (erros-28)
        cbo = (ow.get("Cb", 0.0), SO.xl_cb(ow, norma in NORMAS_K),          # trecho do Cb (erros-28/29)
               ow.get("CmMajor", 0.0), ow.get("CmMinor", 0.0)) + SO.cap(ow, norma in NORMAS_K) + \
            (ow.get("K2Major", 1.0), ow.get("K2Minor", 1.0), mat.get("Fu", 0.0) * ow["AreaRatio"] if ow.get("AreaRatio")
             else 0.0)
        k = SO.fatores(ow, (kx, ky, kz), (k33, k22), norma in NORMAS_K) if ow else (kx * k33, ky * k22, kz)
        k = tuple(round(x, 6) for x in k)
        if (b["secao"], k, cbo) not in secs:         # uma Secao por seção e fatores (ids iguais no lote)
            base = secs.get(b["secao"]) or Secao.do_sap(de_projeto(s, b["secao"]))
            if b["secao"] not in secs and fora_do_sap(s, b["secao"]):
                fora.add(b["secao"])                 # mesa inclinada/cartola/telha: catálogo, com aviso (24/dez)
            secs.setdefault(b["secao"], base)
            secs[(b["secao"], k, cbo)] = replace(base, kx=k[0], ky=k[1], kz=k[2], cb_fixo=cbo[0], xl_cb=cbo[1],
                                                   cm_fixo=cbo[2:4], cap_fixo=cbo[4:8], k2=cbo[8:10],
                                                   fu_an=cbo[10])
        if any(cbo[4:8]) and s.get("Shape") in ("Angle", "Double Angle", "Box/Tube"):
            sem_cap.add(f)                           # capacidades sobrescritas só no I, U e tubo (erros-30)
        itens.append((secs[(b["secao"], k, cbo)], mat["E"], mat["nu"], ow.get("Fy") or mat["Fy"], L, f))
        info.append((f, b["secao"], L))
        if ow:
            ks[f] = k
    lams, lz = opc.get("kl_global"), opc.get("lz")
    opc = {k: v for k, v in opc.items() if k not in ("kl_global", "kl_avisos", "lz")}
    if lz:                                           # Lz fixo (torção travada nos nós): kz = Lz / L de cada barra
        itens = [(replace(sec, kz=float(lz) / L) if L > 0 else sec, E, nu, Fy, L, f)
                 for sec, E, nu, Fy, L, f in itens]
    if isinstance(lams, dict):                       # KL pela flambagem global (opção, nucleo.normas.kl_global)
        from .kl_global import verificar as verificar_kl
        res = verificar_kl(NORMAS[norma]["func"], itens, dados, metodo, opc, lams, lz, NORMAS[norma].get("lote"))
    else:
        preparar, razoes = NORMAS[norma].get("lote", (None, None))
        res = verificar(NORMAS[norma]["func"], preparar, razoes, itens, dados, metodo, opc)
    um = (1.0, 1.0, 1.0)
    out = {f: {"secao": sc, "L": L, "Lx": L * ks.get(f, um)[0], "Ly": L * ks.get(f, um)[1], "razao": r.razao,
               "eq": r.tipo, "combo": r.combo, "estacao": r.estacao, "detalhes": r.detalhes, "metodo": metodo,
               "norma": norma} for (f, sc, L), r in zip(info, res)}
    for f, sc, _ in info:
        if sc in fora:
            out[f]["aviso_sap"] = AVISO_SAP
    for f in sem_cap & set(out):
        out[f]["aviso"] = AVISO_CAP
    if norma in ("AISC ASD 1989", "API RP 2A-WSD"):     # fa ≥ F'e: sem razão, como o SAP2000 (erros-15)
        from .instavel import marcar
        marcar(out)
    if norma.startswith("AISC 360"):
        _cortante(out, itens, dados, metodo, opc.get("fatores", ()))
    if getattr(sap, "listas_auto", None) and not isinstance(lams, dict):    # lista Auto Select (erros-38)
        from .auto_select import escolher
        escolher(sap, out, itens, dados, norma, metodo, opc)
    if not isinstance(lams, dict):                   # com KL global o comprimento vem da flambagem, não do Lb do SAP
        from .destravado import AVISO
        for f in pelo_obj & set(out):                # Lb do objeto no SAP2000: pode estar sem travamento real (20/dez)
            out[f]["aviso"] = AVISO
    from ..concreto.verificacao import verificar as verificar_concreto     # barras de concreto (22/dez)
    out.update(verificar_concreto(sap, dados, norma, metodo))
    from .nao_prismatica import verificar as verificar_np                 # seção não prismática (erros-38)
    out.update(verificar_np(sap, dados, norma, metodo, opc, ks, formas))
    return out


def vmax_cortante(dados: list[Combo]) -> dict:
    """barra → [máx |V2|, combinação, máx |V3|, combinação] (a 1ª combinação com o maior, como no laço de antes:
    troca só com ">", começa em 0,0 e ""). Rodada 10 de tempo (23/dez): por combinação, todas as barras de uma vez
    (eram 17 mil barras × 250 combinações no laço do Python, ~2,5 s no andaime grande)."""
    ix: dict = {}                                    # barra → linha, na ordem em que aparecem
    por_pos: dict = {}                               # id(cd.pos) → (linhas, estações) (combinações da mesma malha)
    v2, c2, v3, c3, nomes = [], [], [], [], []
    for cd in dados:
        if not len(cd.ini):
            continue
        g = por_pos.get(id(cd.pos))
        if g is None or g[0] is not cd.pos:
            for f in cd.pos:
                if f not in ix:
                    ix[f] = len(ix)
            g = por_pos[id(cd.pos)] = (cd.pos, np.fromiter((ix[f] for f in cd.pos), np.int64, len(cd.pos)),
                                       np.fromiter(cd.pos.values(), np.int64, len(cd.pos)))
        if len(v2) < len(ix):
            n = len(ix) - len(v2)
            v2, v3 = np.r_[v2, np.zeros(n)], np.r_[v3, np.zeros(n)]
            c2, c3 = np.r_[c2, np.full(n, -1)].astype(np.int64), np.r_[c3, np.full(n, -1)].astype(np.int64)
        _, li, es = g
        nomes.append(cd.nome)
        for col, (vv, cc) in ((cd.V2, (v2, c2)), (cd.V3, (v3, c3))):
            m = np.maximum.reduceat(np.abs(col), cd.ini)[es]
            up = m > vv[li]
            vv[li[up]] = m[up]
            cc[li[up]] = len(nomes) - 1
    if not ix:
        return {}
    nm = [""] + nomes                                # −1 → "" (nunca trocou)
    return {f: [a, nm[b + 1], c, nm[d + 1]] for f, a, b, c, d in
            zip(ix, np.asarray(v2).tolist(), np.asarray(c2).tolist(), np.asarray(v3).tolist(), np.asarray(c3).tolist())}


def _cortante(out: dict, itens: list, dados: list[Combo], metodo, fatores: tuple = ()) -> None:
    """Cap. G (nucleo.normas.cortante): a razão da barra passa a ser o maior entre PMM e cortante, como no SAP2000."""
    from . import cortante
    from .aisc360_16 import _fator
    fator = _fator(metodo, None, fatores)
    vmax = vmax_cortante(dados)
    for sec, E, _, Fy, L, f in itens:
        Vc, v = cortante.resistencias(sec, E, Fy, L, fator), vmax.get(f)
        if Vc is None or v is None:
            continue
        r, eq, det = cortante.razao(Vc, v[0], v[2])
        o = out[f]
        o["detalhes"] = {**(o["detalhes"] or {}), "cortante": det}
        if r > o["razao"]:
            o.update(razao=r, eq=eq, combo=v[1] if det["razao2"] >= det["razao3"] else v[3], estacao=0.0)
