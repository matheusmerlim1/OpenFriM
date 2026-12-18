"""Combinar em treliça (18/dez), parte 2: depois que a geometria foi reconhecida (nucleo/trelica_reconhecer.py), a
função de cada barra real (banzo, montante, diagonal, planta — pelo segmento gerado onde ela cai) e, por função, o
perfil, a orientação (giro somado à automática de nucleo/trelica_orientar.py), o ponto no nó (eixo ou vértice) e a
excentricidade — escolhidos comparando o sólido de cada barra real (perfil_3d.solido) com o sólido que a Treliça
daria. Barras de uma função com perfis diferentes: Falha (a Treliça usa um perfil por função)."""
from __future__ import annotations

from collections import Counter

import numpy as np

from nucleo import trelica_orientar as TO
from nucleo.trelica_perfis import COM_VERTICE, REDONDAS
from nucleo.trelica_reconhecer import TOL, Falha

AMOSTRA = 12              # barras por função usadas para escolher a orientação


def base_secao(nome: str) -> str:
    """Seção sem o sufixo do espelho do SOLIDWORKS (leitor_sw cria "<seção>-ESP" para cantoneira espelhada)."""
    return nome[:-4] if nome.endswith("-ESP") else nome


def papeis(m, barras, gerados, tol: float = TOL) -> dict:
    """{barra: índice do segmento gerado (a, b, papel) onde ela cai}; banzo antes das outras funções (a ponta
    fechada no eixo sobrepõe o montante da ponta). Falha se uma barra não cai em nenhum."""
    GA = np.array([g[0] for g in gerados], float)
    GB = np.array([g[1] for g in gerados], float)
    L = np.linalg.norm(GB - GA, axis=1)
    U = (GB - GA) / L[:, None]
    ordem = np.array([TO.PAPEIS.index(g[2]) for g in gerados])
    out = {}
    for f in barras:
        ok = np.ones(len(GA), bool)
        for k in ("i", "j"):
            p = np.asarray(m.juntas[m.barras[f][k]], float)
            d = p - GA
            s = (d * U).sum(axis=1)
            perp = np.linalg.norm(d - s[:, None] * U, axis=1)
            ok &= (perp <= tol) & (s >= -tol) & (s <= L + tol)
        ks = np.where(ok)[0]
        if not len(ks):
            raise Falha(f"a barra {f} não faz parte da treliça reconhecida (tire-a da seleção)")
        out[f] = int(ks[np.argmin(ordem[ks])])
    return out


def _plano(pts, a, x1):
    """Pontos projetados no plano ⟂ ao eixo x1 que passa por a."""
    P = np.vstack(pts) - a
    return P - np.outer(P @ x1, x1)


def _erro(A, B) -> float:
    """Distância de Hausdorff entre dois conjuntos de pontos (vértices dos contornos)."""
    d = np.linalg.norm(A[:, None, :] - B[None, :, :], axis=2)
    return float(max(d.min(axis=0).max(), d.min(axis=1).max()))


def _desloc(m, f) -> np.ndarray:
    from nucleo.sap.geometria import deslocamentos_no
    return deslocamentos_no(m, f)[0] if m.barras[f].get("jt_off") else np.zeros(3)


def perfis(m, gerados, papel_de: dict, tol: float = TOL) -> tuple[dict, list[str]]:
    """Parâmetros por função {p_, g_, i_, e_} das barras reais e os avisos (orientação que não bate exatamente,
    excentricidade desigual). papel_de = {barra: índice do segmento gerado}."""
    from nucleo.perfil_3d import aneis_3d, solido
    por: dict = {}
    for f, gi in papel_de.items():
        por.setdefault(gerados[gi][2], []).append(f)
    par, avisos, sec_de = {}, [], {}
    for p, fs in por.items():
        cont = Counter(base_secao(m.barras[f]["secao"]) for f in fs)
        if len(cont) > 1:
            lista = ", ".join(f"{s} ({n})" for s, n in cont.most_common())
            raise Falha(f"as barras de {p} têm perfis diferentes: {lista} — a Treliça usa um perfil por função")
        sec_de[p] = next(iter(cont))
        par[f"p_{p}"] = sec_de[p]
    formas = {gi: str(m.secoes[sec_de[g[2]]].get("Shape", "")) for gi, g in enumerate(gerados) if g[2] in sec_de}
    itens = [(gi, g[0], g[1], g[2]) for gi, g in enumerate(gerados) if gi in formas]
    um = {**{f"e_{p}": 1.0 for p in TO.PAPEIS}, **{f"g_{p}": 0.0 for p in TO.PAPEIS},
          **{f"i_{p}": "eixo" for p in TO.PAPEIS}}
    amostras = {p: fs[:: max(1, len(fs) // AMOSTRA)][:AMOSTRA] for p, fs in por.items()}
    auto = TO.calcular(um, itens, formas,                     # (giro automático, 10, direção "para fora");
                       {papel_de[f] for a in amostras.values() for f in a})   # o giro só se usa na amostra
    for p, fs in por.items():
        s = m.secoes[sec_de[p]]
        sh = str(s.get("Shape", ""))
        fora = {f: auto[papel_de[f]][2] for f in fs}
        offs = {f: _desloc(m, f) for f in fs}
        e = 0.0
        if any(np.linalg.norm(o) > 1e-6 for o in offs.values()):
            vals = [float(offs[f] @ fora[f]) if fora[f] is not None else 0.0 for f in fs]
            e = float(np.median(vals))
            if any(np.linalg.norm(offs[f] - (e * fora[f] if fora[f] is not None else 0)) > tol for f in fs):
                avisos.append(f"{p}: deslocamentos dos nós diferentes entre as barras — usada a excentricidade "
                              f"{e:.1f} mm (para fora da face)")
            e = round(e, 1)
        par[f"e_{p}"] = e
        if sh in REDONDAS:
            par[f"g_{p}"], par[f"i_{p}"] = 0.0, "eixo"
            continue
        amostra = amostras[p]
        giros = tuple(TO.GIROS)                                # as orientações que o painel da Treliça oferece
        insercoes = ("eixo", "vertice") if sh in COM_VERTICE else ("eixo",)
        melhor = None
        for g in sorted(giros):
            for ins in insercoes:
                card = TO.CARDINAL.get(sh, 10) if ins == "vertice" else 10
                err = 0.0
                for f in amostra:
                    a, b, _ = gerados[papel_de[f]]
                    a, b = np.asarray(a, float), np.asarray(b, float)
                    x1 = (b - a) / np.linalg.norm(b - a)
                    o = e * fora[f] if fora[f] is not None else np.zeros(3)
                    ger = aneis_3d(a + o, b + o, s, card, ((auto[papel_de[f]][0] or 0.0) + g) % 360.0)
                    real = solido(m, f)[0]
                    err = max(err, _erro(_plano(ger, a, x1), _plano(real, a, x1)))
                if melhor is None or err < melhor[0] - 1e-6:
                    melhor = (err, g, ins)
        err, g, ins = melhor
        par[f"g_{p}"], par[f"i_{p}"] = (0.0 if abs(g % 360.0) < 1e-6 else g), ins
        if err > tol:
            avisos.append(f"{p} ({sec_de[p]}): a orientação real não é uma das da Treliça (diferença de {err:.1f} mm "
                          "no contorno) — ficou a mais próxima; confira o giro no painel")
    return par, avisos


def rotuladas(m, barras, papel_de: dict, gerados) -> bool:
    """Montantes/diagonais/planta rotulados nas pontas (maioria) → a Treliça fica com "rotuladas"."""
    fs = [f for f in barras if gerados[papel_de[f]][2] != "banzo"]
    rot = sum(1 for f in fs if any(r in ("M2I", "M3I", "M2J", "M3J") for r in tuple(m.barras[f].get("rel_i") or ())
                                   + tuple(m.barras[f].get("rel_j") or ())))
    return bool(fs) and rot * 2 > len(fs)
