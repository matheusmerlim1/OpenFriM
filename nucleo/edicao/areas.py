"""Áreas (lajes, pisos, chapas): seções, painéis fechados e contornos formados por barras."""
from __future__ import annotations
import numpy as np
from nucleo.conversor_sap import ModeloSAP
from nucleo.edicao.constantes import _proximo
from nucleo.edicao.secoes import material_padrao


def definir_secao_area(m: ModeloSAP, nome: str, tipo: str = "carga", material: str = "", espessura: float = 0.0,
                       distribuicao: str = "Two way") -> str:
    """Seção de área: tipo em areas.TIPOS (carga, diafragma, corpo, membrana, placa, casca)."""
    from nucleo import areas as AR
    s = AR.secao_area_padrao(tipo, material or (material_padrao(m) if tipo in AR.COM_RIGIDEZ else ""),
                             espessura, distribuicao)
    AR.validar_secao(nome, s, m.materiais)
    m.secoes_area[nome] = s
    return nome


def adicionar_area(m: ModeloSAP, nos, secao: str) -> int:
    """Área de 3 ou 4 nós (na ordem do contorno) com a seção de área dada."""
    from nucleo import areas as AR
    nos = [int(j) for j in nos]
    if len(nos) not in (3, 4) or len(set(nos)) != len(nos):
        raise ValueError("área precisa de 3 ou 4 nós diferentes, na ordem do contorno")
    if any(j not in m.juntas for j in nos):
        raise ValueError("área com nó inexistente")
    if secao not in m.secoes_area:
        raise ValueError(f"seção de área '{secao}' não definida")
    AR.plano(np.array([m.juntas[j] for j in nos]))          # erro se não tiver superfície
    k = _proximo(m.areas)
    m.areas[k] = {"nos": nos, "secao": secao}
    return k


def remover_area(m: ModeloSAP, k: int, chapa: bool = True):
    """Tira a área e as cargas dela. chapa=True (remoção pedida pelo usuário): área de uma chapa do esboço tira a
    região dela da chapa (nucleo.chapas.area_removida) — senão reabrir o .$2k a recriava (22/dez); o próprio
    reconstruir das chapas e a remoção de nó passam chapa=False."""
    a = m.areas.pop(k, None)
    m.rotulos.get("areas", {}).pop(k, None)
    for p in m.padroes.values():
        p.areas = [c for c in getattr(p, "areas", []) if c.area != k]
    if chapa and a and a.get("chapa"):
        from nucleo.chapas import area_removida
        area_removida(m, a)


def carga_area(m: ModeloSAP, padrao: str, area: int, direcao, q: float) -> None:
    """Carga uniforme q (N/mm²; 1 kN/m² = 0,001) na área; direcao = nome de areas.DIRECOES, areas.NORMAL (normal ao
    plano da área, eixo local 3) ou vetor global."""
    from nucleo import areas as AR
    if area not in m.areas:
        raise ValueError(f"área {area} não existe")
    if isinstance(direcao, str) and direcao == AR.NORMAL:
        v = AR.plano(AR.cantos(m, area))[3]
    else:
        v = np.asarray(AR.DIRECOES[direcao] if isinstance(direcao, str) else direcao, float)
    v = v / np.linalg.norm(v)
    from nucleo.linha_tempo import carga
    m.padroes[padrao].areas.append(AR.CargaArea(area, v, float(q)))
    carga(m, padrao)


def paineis_fechados(m: ModeloSAP, barras=None, tol_plano: float = 1.0, normal=None) -> list[list[int]]:
    """Contornos fechados de 3 ou 4 barras (painéis de piso entre vigas, por ex.), planos e sem barra/nó por
    dentro — candidatos a área. barras = só entre essas (None = todas); normal = só painéis perpendiculares a ela
    (ex. (0, 0, 1) = pisos). Já cobertos por área ficam de fora."""
    fs = set(m.barras if barras is None else barras)
    viz: dict[int, set] = {}
    for f in fs:
        b = m.barras[f]
        viz.setdefault(b["i"], set()).add(b["j"])
        viz.setdefault(b["j"], set()).add(b["i"])
    existentes = {frozenset(a["nos"]) for a in m.areas.values()}
    achados, vistos = [], set()

    def plano_ok(ciclo):
        P = np.array([m.juntas[j] for j in ciclo])
        try:
            from nucleo import areas as AR
            c, e1, e2, e3 = AR.plano(P)
        except ValueError:
            return False
        if np.max(np.abs((P - c) @ e3)) > tol_plano:
            return False
        if normal is not None and abs(e3 @ (np.asarray(normal, float) / np.linalg.norm(normal))) < 0.99:
            return False
        uv = (P - c) @ np.array([e1, e2]).T            # convexo e sem nó por dentro
        n = len(uv)

        def x2(a, b):
            return float(a[0] * b[1] - a[1] * b[0])
        sinais = {np.sign(x2(uv[(k + 1) % n] - uv[k], uv[(k + 2) % n] - uv[(k + 1) % n])) for k in range(n)}
        if len(sinais - {0}) > 1:
            return False
        for j, q in m.juntas.items():
            if j in ciclo or abs((q - c) @ e3) > tol_plano:
                continue
            w = (q - c) @ np.array([e1, e2]).T
            dentro = all(x2(uv[(k + 1) % n] - uv[k], w - uv[k]) * next(iter(sinais - {0})) > 1e-6
                         for k in range(n))
            if dentro:
                return False
        return True
    for a in sorted(viz):
        for b in sorted(viz[a]):
            for c in sorted(viz[b] - {a}):
                if a in viz[c]:                                     # triângulo a-b-c
                    ch = frozenset((a, b, c))
                    if ch not in vistos and ch not in existentes and plano_ok([a, b, c]):
                        vistos.add(ch)
                        achados.append([a, b, c])
                for d in sorted(viz[c] - {a, b}):
                    if a in viz[d] and b not in viz[d] and c not in viz[a]:   # quadrilátero sem diagonal
                        ch = frozenset((a, b, c, d))
                        if ch not in vistos and ch not in existentes and plano_ok([a, b, c, d]):
                            vistos.add(ch)
                            achados.append([a, b, c, d])
    return achados


def contornos_das_barras(m: ModeloSAP, barras, tol_ang: float = 1e-3) -> tuple[list[list[int]], list[str]]:
    """Contornos fechados formados pelas barras escolhidas (cada grupo ligado em que todo nó tem 2 barras): nós
    dos cantos na ordem do contorno — nós intermediários alinhados saem. Devolve (contornos, avisos)."""
    from collections import defaultdict
    viz = defaultdict(list)
    for f in barras:
        if f in m.barras:
            b = m.barras[f]
            viz[b["i"]].append(b["j"])
            viz[b["j"]].append(b["i"])
    vistos, out, avisos = set(), [], []
    for j0 in list(viz):
        if j0 in vistos:
            continue
        grupo, pilha = set(), [j0]                     # componente ligado
        while pilha:
            j = pilha.pop()
            if j in grupo:
                continue
            grupo.add(j)
            pilha += [k for k in viz[j] if k not in grupo]
        vistos |= grupo
        if any(len(viz[j]) != 2 for j in grupo):
            avisos.append(f"as barras nos nós {', '.join(map(str, sorted(grupo)))} ainda não fecham um contorno "
                          "(cada nó precisa de exatamente 2 barras escolhidas)")
            continue
        ciclo, ant = [j0], None                         # percorre o ciclo
        while True:
            atual = ciclo[-1]
            prox = next(k for k in viz[atual] if k != ant) if ant is not None else viz[atual][0]
            if prox == j0:
                break
            ant = atual
            ciclo.append(prox)
        P = np.array([m.juntas[j] for j in ciclo])
        cantos = []
        for i in range(len(ciclo)):                    # tira os nós no meio de um lado reto
            a, b, c = P[i - 1], P[i], P[(i + 1) % len(P)]
            u, w = b - a, c - b
            if np.linalg.norm(np.cross(u / np.linalg.norm(u), w / np.linalg.norm(w))) > tol_ang:
                cantos.append(ciclo[i])
        if len(cantos) not in (3, 4):
            avisos.append(f"contorno com {len(cantos)} cantos (nós {', '.join(map(str, cantos))}): a área precisa de "
                          "3 ou 4 cantos — divida em painéis menores")
            continue
        out.append(cantos)
    return out, avisos
