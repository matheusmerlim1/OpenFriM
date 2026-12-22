"""Editar a Treliça leva junto o que está preso nela (22/dez: mudar a altura da treliça no painel deixava as
colunas e os tubos presos no banzo de cima ANTIGO — nó solto no meio dos montantes novos).

Antes de regenerar (trelica3d.editar): os pontos da treliça velha e os da nova saem do mesmo gerador na mesma ordem;
se a topologia é a mesma (mesmo número de segmentos e as mesmas funções — mudou altura, largura, recuo, giro…),
cada ponto velho tem o seu ponto novo. Todo nó do modelo que está num ponto velho (da feature ou de outra peça:
coluna, tubo, apoio, carga) vai para o ponto novo. As barras de fora presas nele esticam junto; as cargas e apoios
guardados pela posição (trelica_cargas) acham o nó no lugar novo. Topologia diferente (outro passo, outro padrão):
nada se move (como antes)."""
from __future__ import annotations

import numpy as np

TOL = 1.0


def pares(velhos: list, novos: list, tol: float = TOL) -> list[tuple[np.ndarray, np.ndarray]]:
    """[(ponto velho, ponto novo)] dos segmentos (a, b, papel) na mesma ordem; [] se a topologia mudou."""
    if len(velhos) != len(novos) or any(v[2] != n[2] for v, n in zip(velhos, novos)):
        return []
    out, vistos = [], []
    for v, n in zip(velhos, novos):
        for k in (0, 1):
            p, q = np.asarray(v[k], float), np.asarray(n[k], float)
            if np.linalg.norm(q - p) <= tol or any(np.linalg.norm(p - x) <= tol for x in vistos):
                continue
            vistos.append(p)
            out.append((p, q))
    return out


def mover(m, velhos: list, novos: list, tol: float = TOL) -> list:
    """Move os nós do modelo que estão nos pontos velhos para os novos. Devolve os nós que mudaram de lugar."""
    ps = pares(velhos, novos, tol)
    if not ps or not m.juntas:
        return []
    ids = list(m.juntas)
    X = np.array([m.juntas[j] for j in ids], float)
    alvo = {}
    for p, q in ps:
        d = np.linalg.norm(X - p, axis=1)
        for k in np.where(d <= tol)[0]:
            alvo.setdefault(ids[k], q)
    for j, q in alvo.items():
        m.juntas[j] = np.asarray(q, float).copy()
    return list(alvo)


def antes_de_editar(m, t: dict, par: dict) -> list[str]:
    """Chamado por trelica3d.editar com a feature ainda velha (t) e os parâmetros novos (par). Só "linha". Devolve
    as OUTRAS features que tinham barras nos nós movidos (vizinhas na mesma coluna: a ponta delas foi junto —
    editá-las para a mesma medida, senão o banzo delas fica inclinado na ponta)."""
    from nucleo import trelica3d as T3
    from nucleo.esboco import esboco_do_modelo
    if t.get("tipo") != "linha":
        return []
    try:
        velhos = T3.segmentos(m, t, editados=False)
        novos = T3.segmentos(m, {**t, **par}, editados=False)
    except (ValueError, KeyError):
        return []
    movidos = set(mover(m, velhos, novos))
    if not movidos:
        return []
    return [x["nome"] for x in T3.lista(esboco_do_modelo(m)) if x is not t and any(
        f in m.barras and (m.barras[f]["i"] in movidos or m.barras[f]["j"] in movidos) for f in x.get("barras", []))]
