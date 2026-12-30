"""Detalhe típico da BASE DO PILAR (pedido do usuário 29/dez: "ficou confuso o detalhamento" — o detalhe A da base
era um recorte da vista frontal, com peças de outra profundidade, sem placa nem chumbador).

Cada apoio com chumbador (m.chumbadores; o ressalto comum às pernas de um pilar treliçado = uma base só, nucleo/
detalhe/blocos) é agrupado por tipo — mesma ligação (placa / ressalto / laje), chumbadores, concreto, posição das
pernas e perfis que chegam — e cada tipo vira UM desenho de fabricação "DETALHE A — BASE DO PILAR — TÍPICO — n
LOCAIS", com:
- ELEVAÇÃO só da face da frente do pilar (as peças de outra profundidade saem) até o 1º nó acima da base (as que
  passam dele são interrompidas com o símbolo de quebra; pilar sem nó perto mostra H_MOSTRA);
- concreto (bloco/ressalto, laje) hachurado, placa de base e graute (ligação "placa"), chumbadores em traço-ponto
  no concreto com o embutimento hef, a parte acima do concreto (soldada na perna, no ressalto/laje);
- PLANTA (corte A-A) ao lado: contorno do concreto e da placa, pernas, chumbadores e furos, cotados.
As anotações (cotas, EL, ângulo, soldas TÍP., rótulos) saem de nucleo/detalhe/bases_anotar. O círculo de detalhe
do usuário desenhado sobre uma base aponta este detalhe (com a letra dele), como o da treliça."""
from __future__ import annotations

import numpy as np

from nucleo import idioma as I
from nucleo.detalhe import formatos as F

TOL_PLANO = 1.0              # mm: nó na face da frente
H_CORTE = 1500.0             # mm: 1º nó acima mais longe que isso → pilar interrompido
H_MOSTRA = 600.0             # mm de pilar mostrados quando interrompido
ALT_PAPEL, LARG_PAPEL = 110.0, 80.0     # mm: tamanho buscado do desenho na escala automática


class Base:
    """Uma base: apoios (pernas) js, configuração do chumbador ch, bloco (nucleo/detalhe/blocos) ou None, topo z
    (nó do apoio) e centro em planta c."""

    def __init__(self, js, ch, bloco, z, c):
        self.js, self.ch, self.bloco, self.z, self.c = list(js), ch, bloco, float(z), tuple(map(float, c))


def apoios(m) -> list[Base]:
    from nucleo.detalhe import blocos as BL
    chs = getattr(m, "chumbadores", None) or {}
    out, usados = [], set()
    for b in BL.blocos(m):
        out.append(Base(b["js"], b["ch"], b, float(m.juntas[b["js"][0]][2]), b["c"]))   # z: pé do pilar
        usados |= set(b["js"])
    for j, ch in sorted(chs.items(), key=lambda kv: str(kv[0])):
        if j not in usados and j in m.juntas and isinstance(ch, dict):
            x, y, z = (float(v) for v in m.juntas[j])
            out.append(Base([j], ch, None, z, (x, y)))
    return out


def _incidentes(m, js, barras=None) -> list:
    js = set(js)
    return [f for f, b in m.barras.items() if (b["i"] in js or b["j"] in js) and (barras is None or f in barras)]


def assinatura(m, b: Base, barras) -> tuple:
    ch = b.ch
    rel = sorted((round(abs(float(m.juntas[j][0]) - b.c[0])), round(abs(float(m.juntas[j][1]) - b.c[1])))
                 for j in b.js)
    secs = sorted(str(m.barras[f].get("secao")) for f in _incidentes(m, b.js, barras))
    bl = (b.bloco["bx"], b.bloco["by"], b.bloco["h"]) if b.bloco else None
    from nucleo.chumbadores_base import base_sobre, placa
    return (ch.get("ligacao", "placa"), base_sobre(ch), placa(ch), int(ch.get("n") or 0), int(ch.get("linhas") or 0),
            int(ch.get("colunas") or 0), str(ch.get("d")), float(ch.get("hef") or 0), bl,
            float(ch.get("laje") or 0), tuple(rel), tuple(secs))


def tipos(m, barras) -> list[list[Base]]:
    """Bases das barras desenhadas agrupadas por tipo (mais locais primeiro)."""
    bs = set(barras)
    nos = {m.barras[f][k] for f in bs if f in m.barras for k in ("i", "j")}
    por: dict = {}
    for b in apoios(m):
        if set(b.js) <= nos and _incidentes(m, b.js, bs):
            por.setdefault(assinatura(m, b, bs), []).append(b)
    return sorted(por.values(), key=lambda g: -len(g))


def titulo(letra: str, n: int) -> str:
    locais = I.t("LOCAIS") if n > 1 else I.t("LOCAL")
    return f"{I.t('DETALHE')} {letra} — {I.t('BASE DO PILAR')} — {I.t('TÍPICO')} {n} {locais}"


def plano(m, b: Base) -> str:
    """Elevação que mostra as pernas afastadas: frontal (X) ou lateral (Y)."""
    p = np.array([m.juntas[j][:2] for j in b.js], float)
    return "lateral" if len(p) > 1 and np.ptp(p[:, 1]) > np.ptp(p[:, 0]) + 1.0 else "frontal"


def _cortar(m, g3d, fs, zc: float):
    """Geo3D das barras fs (P.parte de g3d) cortadas na altura zc → (geo3d, cortes [(ponto 3D, direção, barra)])."""
    from nucleo.detalhe import projecao as P
    g = P.parte(m, g3d, fs)
    xi, xj = np.array(g.xi, float).reshape(-1, 3), np.array(g.xj, float).reshape(-1, 3)
    an, tp, cortes, k_ok = list(g.aneis), list(g.tampas), [], []
    for k in range(len(g.barras)):
        a, b = xi[k].copy(), xj[k].copy()
        if min(a[2], b[2]) > zc + 1e-6:
            continue
        for ponta, p, q in ((0, a, b), (1, b, a)):
            if p[2] > zc + 1e-6:
                novo = q + (zc - q[2]) / (p[2] - q[2]) * (p - q)
                if ponta == 0:
                    if an[k] is not None:
                        an[k] = an[k] + (novo - p)
                    xi[k] = novo
                else:
                    xj[k] = novo
                t = list(tp[k])
                t[ponta] = False
                tp[k] = tuple(t)
                cortes.append((novo, (q - p) / max(float(np.linalg.norm(q - p)), 1e-9), g.barras[k]))
        k_ok.append(k)
    return P.Geo3D([g.barras[k] for k in k_ok], xi[k_ok].reshape(-1, 3), xj[k_ok].reshape(-1, 3),
                   [an[k] for k in k_ok], [tp[k] for k in k_ok], [g.furos[k] for k in k_ok]), cortes


def elevacao(m, g3d, b: Base) -> dict:
    """Peças, cortes e níveis da elevação da base b (face da frente até o 1º nó acima)."""
    from nucleo.detalhe import projecao as P
    nome = plano(m, b)
    r, u = P.base(nome)
    w = np.cross(r, u)                                   # para quem olha

    def dep(n):
        return float(np.asarray(m.juntas[n], float) @ w)
    desenhadas = set(g3d.barras)
    frente_d = max(dep(j) for j in b.js)

    def no_plano(n):
        return dep(n) >= frente_d - TOL_PLANO
    frente = [j for j in b.js if no_plano(j)]
    b1 = [f for f in _incidentes(m, frente, desenhadas) if no_plano(m.barras[f]["i"]) and no_plano(m.barras[f]["j"])
          and min(m.juntas[m.barras[f][k]][2] for k in ("i", "j")) >= b.z - 1.0]
    U = {m.barras[f][k] for f in b1 for k in ("i", "j")} - set(b.js)
    zs = [float(m.juntas[n][2]) for n in U if float(m.juntas[n][2]) > b.z + 1.0]
    zU = min(zs) if zs else None
    if zU is None or zU - b.z > H_CORTE:
        fs, zc, zU = b1, b.z + H_MOSTRA, None
    else:
        b2 = [f for f in _incidentes(m, U, desenhadas) if f not in b1 and no_plano(m.barras[f]["i"])
              and no_plano(m.barras[f]["j"])]
        fs, zc = b1 + b2, zU + max(200.0, 0.6 * (zU - b.z))
    g, cortes = _cortar(m, g3d, fs, zc)
    return {"nome": nome, "geo3d": g, "cortes": cortes, "zU": zU, "frente": frente, "pecas": set(fs)}


def escala(w: float, h: float) -> float:
    return float(next((e for e in F.ESCALAS if e >= 5 and w / e <= LARG_PAPEL and h / e <= ALT_PAPEL),
                      F.ESCALAS[-1]))


def vistas_desenho(fo, m, g3d, est, usadas=()) -> list:
    """Vistas dos detalhes típicos de base (elevação com a planta A-A ao lado), na fila do empacotamento.
    A letra é a do círculo do usuário sobre a base (fo.extras["base_chamadas"]), senão a próxima livre."""
    from nucleo.detalhe import bases_anotar as BA, ligacoes as LG
    ed = est.get("vistas") or {}
    fixas = fo.extras.get("base_chamadas") or ()
    livres = iter(LG._letras(est, list(usadas) + [str(le) for _i, le, _js in fixas]))
    out = []
    for k, grupo in enumerate(tipos(m, list(g3d.barras))):
        js = {j for b in grupo for j in b.js}
        letra = next((str(le) for _i, le, jj in fixas if set(jj) & js), None) or next(livres, "?")
        vid = f"base:{k + 1}"
        if (ed.get(vid) or {}).get("apagada"):
            continue
        b = grupo[0]
        el = elevacao(m, g3d, b)
        out.append(BA.vista_elevacao(m, b, el, titulo(letra, len(grupo)), vid, g3d))
    return out


def da_chamada(m, mae, c) -> list | None:
    """Apoios (js) da base dentro do círculo da chamada c na vista mãe (a de mais pernas; empate: a mais perto do
    centro), se houver base com chumbador nele; None = recorte comum."""
    from nucleo.detalhe import projecao as P
    cx, cy = (float(x) for x in c["centro"])
    R = float(c["raio_mod"])
    melhor = None
    for b in apoios(m):
        ds = [np.hypot(*(np.array(P.ponto_vista(mae.nome, m.juntas[j])) - (cx, cy))) for j in b.js]
        if min(ds) <= R:
            chave = (-len(b.js), float(min(ds)))
            if melhor is None or chave < melhor[0]:
                melhor = (chave, b.js)
    return list(melhor[1]) if melhor else None
