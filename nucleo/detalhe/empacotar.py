"""Empacotamento das folhas de detalhe (pedido do usuário 29/dez: "detalhamento precisa ser otimizado, ficaram
algumas folhas com apenas 1 corte").

Todos os detalhes que não ficam na folha da vista-mãe — detalhes do usuário sem lugar (nucleo/detalhe/ampliado),
treliças típicas com a tabela de comprimentos (nucleo/detalhe/trelicas), bases típicas (nucleo/detalhe/bases) e
ligações típicas (nucleo/detalhe/ligacoes) — entram numa FILA ÚNICA e são encaixados nas folhas "Detalhes" pelo
retângulo REAL de cada um (geometria, cotas, rótulos, soldas, título, nota de execução e tabela, medidos com a
anotação automática na escala escolhida), respeitando o carimbo e o bloco de NOTAS GERAIS:
1. maiores primeiro, cada um no lugar livre mais alto e mais à esquerda da 1ª folha em que couber (na escala
   padrão dele ou até MENOS escalas menores); folha nova só quando não cabe em nenhuma;
2. em cada folha, os detalhes crescem (escala normalizada seguinte, até MAIS passos) enquanto todos ainda cabem —
   a maior escala que permite o encaixe (o detalhe pequeno numa folha folgada sai a 1:10 em vez de 1:20).
A escala editada pelo usuário fica fixa; a posição editada entra depois (folha._editar_vistas)."""
from __future__ import annotations

import numpy as np

from nucleo.detalhe import formatos as F

GAP = 4.0                  # mm livres entre dois detalhes / detalhe e carimbo
PASSO = 2.5                # mm da grade de busca
MENOS = 1                  # escalas menores que a padrão aceitas para não abrir folha nova
MAIS = 1                   # escalas maiores que a padrão quando a folha tem espaço
MAX_PAPEL = 0.5            # fração da moldura (largura/altura) até onde um detalhe cresce
MIN_CIRCULO = 20.0         # mm do papel: raio mínimo do círculo de um detalhe reduzido (29/dez: detalhe D a 1:10
                           # com as peças, o ângulo e as soldas amontoados)


def _nivel(n0: float, fixa: bool, s: int) -> float:
    """Escala do detalhe no nível s (0 = a padrão; +1 = uma escala normalizada maior; −1 = uma menor)."""
    if fixa or not s:
        return float(n0)
    es = sorted(set(F.ESCALAS) | {float(n0)})
    k = es.index(float(n0))
    return float(es[max(0, min(len(es) - 1, k - s))]) if es[max(0, min(len(es) - 1, k - s))] >= 2 else float(n0)


def _legivel(v, n: float, n0: float) -> float:
    """Não reduz o detalhe de círculo abaixo de MIN_CIRCULO no papel nem o que tem v.escala_max (peça de topo miúda,
    nucleo/detalhe/ligacoes._raio_topo) além dela (fica na escala padrão)."""
    R = getattr(v, "circulo", None)
    teto = getattr(v, "escala_max", None)
    return float(n0) if n > n0 and ((R and float(R) / n < MIN_CIRCULO) or (teto and n > teto)) else float(n)


class Medida:
    """Retângulo real (relativo ao centro da vista) de cada detalhe por escala, medido com a anotação automática."""

    def __init__(self, m, lista):
        self.m, self.lista, self.cache = m, lista, {}

    def __call__(self, v, n: float) -> F.Ret:
        k = (v.id, float(n))
        if k not in self.cache:
            self.cache[k] = _medir(self.m, v, float(n), self.lista)
        return self.cache[k]


def _medir(m, v, n: float, lista) -> F.Ret:
    from nucleo.detalhe import ampliado as AM, detalhe_auto as DT
    esc, cen, cot = v.escala, v.centro, v.cotas
    v.escala, v.centro, v.cotas = n, (0.0, 0.0), []
    try:
        if lista is not None:
            v.cotas = [dict(c, oculta=False) for c in (getattr(v, "anotar", None) or DT.anotar)(m, v, lista)]
        r = AM._desenhado(v)
    finally:
        v.escala, v.centro, v.cotas = esc, cen, cot
    if r is None:
        hw, hh = v.meia
        r = F.Ret(-hw, -hh, 2 * hw, 2 * hh)
    return r


def ocupados_fixos(fo) -> list[F.Ret]:
    """Carimbo e o lugar padrão do bloco de NOTAS GERAIS (sai em todas as folhas pelo Gerar automático)."""
    from nucleo.detalhe import anotacoes as AN
    c = F.carimbo(fo.formato, fo.modelo)
    r = F.moldura(fo.formato, fo.modelo)
    w, h = AN.tamanho_gerais(AN.texto_padrao())
    x = max(r.x + 2.0, min(c.x + 2.0, r.x2 - w - 2.0))
    y = min(c.y2 + 4.0 + h - AN.H_TIT, r.y2 - AN.H_TIT - 2.0)
    g = AN.FOLGA_GERAIS
    return [c, F.Ret(x - g, y + AN.H_TIT - h - g, w + 2 * g, h + 2 * g)]


def lugar(fo, rel: F.Ret, ocup: list) -> tuple[float, float] | None:
    """Centro da vista (rel = retângulo relativo ao centro) no lugar livre mais alto e mais à esquerda da folha."""
    r = F.moldura(fo.formato, fo.modelo)
    g = 2.0
    xs = np.arange(r.x + g, r.x2 - g - rel.w + 1e-6, PASSO)
    ys = np.arange(r.y2 - g - rel.h, r.y + g - 1e-6, -PASSO)
    if not len(xs) or not len(ys):
        return None
    X, Y = np.meshgrid(xs, ys)                          # linhas = y (de cima para baixo), colunas = x
    livre = np.ones(X.shape, bool)
    for o in ocup:
        livre &= (X + rel.w + GAP <= o.x) | (o.x2 + GAP <= X) | (Y + rel.h + GAP <= o.y) | (o.y2 + GAP <= Y)
    ij = np.argwhere(livre)
    if not len(ij):
        return None
    i, j = ij[0]
    return float(X[i, j] - rel.x), float(Y[i, j] - rel.y)


def _abs(rel: F.Ret, c) -> F.Ret:
    return F.Ret(rel.x + c[0], rel.y + c[1], rel.w, rel.h)


def _montar(fo, itens: list, med: Medida) -> list | None:
    """Posições [(v, n, centro)] de itens [(v, n)] numa folha vazia (maiores primeiro); None = não cabem."""
    ocup = ocupados_fixos(fo)
    out = []
    grandes = [it for it in itens if lugar(fo, med(*it), ocup) is None]    # maior que a folha vazia: no canto
    for v, n in grandes[:1]:
        c = _sem_lugar(fo, med(v, n))
        ocup.append(_abs(med(v, n), c))
        out.append((v, n, c))
    if len(grandes) > 1:
        return None
    for v, n in sorted((it for it in itens if it not in grandes), key=lambda it: -med(*it).w * med(*it).h):
        rel = med(v, n)
        c = lugar(fo, rel, ocup)
        if c is None:
            return None
        ocup.append(_abs(rel, c))
        out.append((v, n, c))
    return out


def _ffd(vistas: list, nivel, med: Medida, vazia) -> list[list]:
    """Primeiro encaixe, maiores primeiro: [(v, n)] por folha."""
    pilhas: list[list] = []
    for v in sorted(vistas, key=lambda v: -med(v, nivel(v)).w * med(v, nivel(v)).h):
        n = nivel(v)
        for p in pilhas:
            if _montar(vazia, p + [(v, n)], med) is not None:
                p.append((v, n))
                break
        else:
            pilhas.append([(v, n)])
    return pilhas


def folhas(fo, vistas: list, m, lista, est, nova) -> list:
    """Folhas de detalhe (nova(k) → Folha vazia k = 0, 1, …) com as vistas empacotadas: o MESMO nível de escala
    para todos (o maior que ainda dá o menor nº de folhas) e, depois, cada folha cresce o que couber."""
    if not vistas:
        return []
    med = Medida(m, lista)
    ed = est.get("vistas") or {}
    fixa = {v.id: bool((ed.get(v.id) or {}).get("escala")) for v in vistas}
    n0 = {v.id: float(v.escala) for v in vistas}
    vazia = nova(0)

    for v in vistas:                                 # nem a menor escala aceita cabe na folha vazia: reduz mais
        while not fixa[v.id] and lugar(vazia, med(v, _nivel(n0[v.id], False, -MENOS)), ocupados_fixos(vazia)) \
                is None and n0[v.id] < max(F.ESCALAS):
            n0[v.id] = _nivel(n0[v.id], False, -1)

    def nivel(s):
        return lambda v: _legivel(v, _nivel(n0[v.id], fixa[v.id], s), n0[v.id])
    alvo = len(_ffd(vistas, nivel(-MENOS), med, vazia))
    pilhas = None
    for s in range(MAIS - 1, -MENOS - 1, -1):          # o maior nível que ainda dá o menor nº de folhas
        pilhas = _ffd(vistas, nivel(s), med, vazia)
        if len(pilhas) <= alvo:
            break
    teto = {v.id: _nivel(n0[v.id], fixa[v.id], MAIS) for v in vistas}
    out = []
    for k, p in enumerate(pilhas):
        p = _crescer(vazia, p, teto, med)
        fl = nova(k)
        pos = _montar(fl, p, med) or [(v, n, _sem_lugar(fl, med(v, n))) for v, n in p]   # (não acontece)
        for v, n, c in sorted(pos, key=lambda t: (-t[2][1], t[2][0])):
            v.escala, v.centro = float(n), c
            fl.vistas.append(v)
        out.append(fl)
    return out


def _crescer(fo, p: list, teto: dict, med: Medida) -> list:
    """Cada detalhe sobe UMA escala normalizada (menor papel primeiro, até o teto) enquanto a folha comporta todos
    e ele não passa de MAX_PAPEL da moldura."""
    r = F.moldura(fo.formato, fo.modelo)
    p = list(p)
    for k in sorted(range(len(p)), key=lambda k: med(*p[k]).w * med(*p[k]).h):
        v, n = p[k]
        es = [float(x) for x in F.ESCALAS if teto[v.id] <= x < n]
        if not es:
            continue
        q = p[:k] + [(v, max(es))] + p[k + 1:]
        rel = med(v, max(es))
        if rel.w <= MAX_PAPEL * r.w and rel.h <= MAX_PAPEL * r.h and _montar(fo, q, med) is not None:
            p = q
    return p


def _sem_lugar(fo, rel: F.Ret) -> tuple[float, float]:
    """Detalhe maior que a folha vazia (já na menor escala aceita): no alto à esquerda (o usuário arrasta)."""
    r = F.moldura(fo.formato, fo.modelo)
    return float(r.x + 4.0 - rel.x), float(r.y2 - 4.0 - rel.y2)


def ocupacao(fo, med=None) -> float:
    """Fração da área útil (moldura − carimbo − notas gerais) coberta pelos detalhes da folha."""
    from nucleo.detalhe import ampliado as AM
    r = F.moldura(fo.formato, fo.modelo)
    util = r.w * r.h - sum(o.w * o.h for o in ocupados_fixos(fo))
    usado = 0.0
    for v in fo.vistas:
        q = AM._desenhado(v)
        usado += q.w * q.h if q is not None else 0.0
    return usado / max(util, 1e-9)


def conferir(des, minimo: float = 0.4) -> list[str]:
    """Aproveitamento das folhas de detalhe: folha com menos de `minimo` da área útil ocupada quando há folha de
    detalhes depois dela, e folha com um detalhe só quando outro detalhe (de outra folha, na escala dele) caberia
    no espaço livre dela."""
    from nucleo.detalhe import ampliado as AM
    det = [k for k, fo in enumerate(des.folhas) if fo.tipo == "detalhes"]
    out = []
    for i, k in enumerate(det):
        fo = des.folhas[k]
        oc = ocupacao(fo)
        if oc < minimo and i + 1 < len(det):
            out.append(f"folha {fo.numero}: só {oc:.0%} da área útil ocupada e há folha de detalhes depois")
        if len(fo.vistas) == 1:
            ocup = ocupados_fixos(fo) + [q for q in (AM._desenhado(v) for v in fo.vistas) if q is not None]
            for j in det:
                if j == k:
                    continue
                for v in des.folhas[j].vistas:
                    q = AM._desenhado(v)
                    if q is not None and lugar(fo, F.Ret(q.x - v.centro[0], q.y - v.centro[1], q.w, q.h), ocup):
                        out.append(f"folha {fo.numero}: um detalhe só e {v.titulo!r} (folha "
                                   f"{des.folhas[j].numero}) caberia nela")
                        break
    return out
