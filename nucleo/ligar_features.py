"""Ligar a feature às outras peças com abraçadeiras (17/dez: modelar um andaime inteiro só com as ferramentas — torre,
deck, mão francesa e plataforma lateral são features separadas e precisam se prender umas nas outras, como na obra).

Opção "lig_ext" das features do andaime (Andaime, Envolvente, Plataforma, Mão francesa, Contraventamento): depois de
gerar os próprios tubos e abraçadeiras, cada tubo da feature que cruza um tubo de OUTRA feature ou um tubo solto
(seção Pipe fora de feature) a até FATOR × (D1 + D2)/2 (mais a meia largura dos feixes) ganha uma abraçadeira —
barra curta "ABRACADEIRA …" entre os dois eixos no ponto mais próximo (nucleo.ligar_tubos), ou o mesmo nó se os
eixos se cruzam. Tubos paralelos não ligam aqui (abraçadeira paralela: Verificar abraçadeiras).

As abraçadeiras ficam na feature que liga (refazê-la refaz as ligações). O nó no tubo da outra peça continua
lá; se a outra for refeita, o tubo novo é partido no mesmo nó (nucleo.edicao.nos_barras.importar_linhas) e a
ligação continua."""
from __future__ import annotations

import numpy as np

OPCOES = {"nao": "Só os próprios tubos", "sim": "Ligar às outras peças (abraçadeira onde cruza)"}
PADRAO = dict(lig_ext="nao")
TXT = ("lig_ext",)
SOBRA = 30.0            # mm: o cruzamento pode cair até isso além da ponta do tubo
TOL = 1.0


def largura(m, f: int, passo: float = 50.0) -> float:
    """"Diâmetro" efetivo da barra f para o limite: Ø do tubo + (N − 1) × passo num feixe de N tubos."""
    s = m.secoes.get(m.barras[f]["secao"], {})
    return float(s.get("t3", 48.3)) + (int(s.get("Tubos", 1) or 1) - 1) * passo


def _redonda(m, f: int) -> bool:
    """Barra de tubo/barra redonda (abraçadeira só abraça perfil redondo)."""
    return str(m.secoes.get(m.barras[f]["secao"], {}).get("Shape", "Pipe")) in ("Pipe", "Circle")


def _outros(m, t: dict) -> list[tuple]:
    """[(a, b, barras vivas, dona)] — tubos das outras features (dona = a feature) e soltos (dona = None)."""
    from nucleo import andaime_exc as AE
    from nucleo import trelica3d as T3
    from nucleo.esboco import esboco_do_modelo
    from nucleo.tubos_soltos import tubos_soltos
    out, usadas = [], set()
    for x in T3.lista(esboco_do_modelo(m)):
        usadas |= set(x.get("barras", []))
        if x is t or x.get("nome") == t.get("nome"):
            continue
        try:
            tb = [(a, b, p) for a, b, p, _ in T3.tubos(m, x)]
        except ValueError:
            continue
        for (a, b, _), fs in zip(tb, AE.barras_por_tubo(m, tb, x.get("barras", []))):
            fs = [f for f in fs if _redonda(m, f)]          # U/cantoneira de uma Treliça: abraçadeira não (17/dez)
            if fs:
                out.append((np.asarray(a, float), np.asarray(b, float), fs, x))
    for (a, b, _), fs in tubos_soltos(m, usadas):
        out.append((np.asarray(a, float), np.asarray(b, float), list(fs), None))
    return out


def ligar(m, t: dict, barras: list) -> list[int]:
    """Abraçadeiras da feature t com as outras peças (só com lig_ext = "sim"). barras = barras já geradas da feature.
    Devolve as barras novas da feature (abraçadeiras e pedaços dos próprios tubos partidos); os pedaços dos tubos
    das outras features entram na lista delas."""
    if t.get("lig_ext", "nao") != "sim":
        return []
    from nucleo import andaime_exc as AE
    from nucleo import trelica3d as T3
    from nucleo.ligar_tubos import FATOR, _mais_proximos, _no_no_tubo, _secao, eh_ligacao
    from nucleo.modelador import adicionar_barra
    outros = _outros(m, t)
    if not outros:
        return []
    meus = [(a, b, p) for a, b, p, _ in T3.tubos(m, t)]
    vivas = AE.barras_por_tubo(m, meus, [f for f in barras if f in m.barras and not eh_ligacao(m, f)])
    antes = {f for g in vivas for f in g}
    A2 = np.array([o[0] for o in outros])
    D2 = np.array([o[1] for o in outros]) - A2
    L2 = np.linalg.norm(D2, axis=1)
    U2 = D2 / L2[:, None]
    W2 = np.array([largura(m, o[2][0]) for o in outros])
    lo, hi = np.minimum(A2, A2 + D2), np.maximum(A2, A2 + D2)
    ja = {frozenset((b["i"], b["j"])) for f, b in m.barras.items() if eh_ligacao(m, f)}
    novas, ind = [], None                          # ind: grade de nós (o mesmo nó de adicionar_no, sem varrer)
    for (a, b, _), fs in zip(meus, vivas):
        if not fs:
            continue
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        u = (b - a) / L
        w1 = largura(m, fs[0])
        folga = FATOR * (w1 + W2.max()) / 2 + SOBRA
        perto = np.flatnonzero(np.all(lo <= np.maximum(a, b) + folga, axis=1) &
                               np.all(hi >= np.minimum(a, b) - folga, axis=1))
        for k in perto:
            r = _mais_proximos(a, u, L, A2[k], U2[k], L2[k], SOBRA)
            if r is None or r[2] > FATOR * (w1 + W2[k]) / 2:
                continue
            s, s2, d = r
            dona = outros[k][3]
            vivas_k = outros[k][2]
            n0 = set(vivas_k)
            if ind is None:
                from nucleo.edicao.filtro_geo import IndiceNos
                ind = IndiceNos(m)                     # daqui em diante os nós só entram por _no_no_tubo
            n2 = _no_no_tubo(m, vivas_k, A2[k], U2[k], s2, TOL, ind)
            if dona is not None:
                dona["barras"] += [f for f in vivas_k if f not in n0]
            n1 = _no_no_tubo(m, fs, a, u, s, TOL, ind)
            if n1 == n2 or frozenset((n1, n2)) in ja:
                continue
            ja.add(frozenset((n1, n2)))
            vertical2 = abs(U2[k][2]) > 0.99 and abs(u[2]) <= 0.99
            i, j = (n2, n1) if vertical2 else (n1, n2)          # tubo 1 = o vertical (como em ligar_tubos.pares)
            novas.append(adicionar_barra(m, i, j, _secao(m, m.barras[(outros[k][2] if vertical2 else fs)[0]]["secao"])))
    return novas + [f for g in vivas for f in g if f not in antes]
