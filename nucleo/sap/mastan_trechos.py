"""Trechos das barras na malha de cálculo (nucleo/sap/mastan.montar_mastan): pontos de corte de cada barra, nós dos
trechos feitos em lote, coordenada SAP → MASTAN e o que só depende da geometria guardado no cache do Projeto. Saiu de
nucleo/sap/mastan.py (370 linhas) na rodada 51 de tempo/organização — o mesmo código; os nomes continuam
importáveis de nucleo.sap.mastan."""
from __future__ import annotations

import math

import numpy as np

from nucleo import liberacoes_instaveis as LI
from nucleo.modelo import No

EM_LOTE = True           # r31: nós dos trechos feitos juntos e grade direta com carga de 0 a L; False = como antes


def _nos_adiados(nos: list, adiados: list, desl: dict) -> None:
    """Nós dos trechos das barras (r31): os mesmos No que novo_no(xi + di + (xj + dj − xi − di)·(c / L)) faria um a
    um, feitos de uma vez — a mesma conta em numpy, termo a termo e na mesma ordem (bit a bit), e o para_mastan em
    colunas (+ 0.0 nas três, o sinal do zero igual); nos[id − 1] era o lugar guardado (None)."""
    if not adiados:
        return
    ids, ibs, cs, ls = zip(*adiados)
    linha = {ib: k for k, ib in enumerate(desl)}
    lin = np.array([linha[ib] for ib in ibs])
    xi, xj, di, dj = (np.array([v[k] for v in desl.values()], float)[lin] for k in range(4))
    t = (np.array(cs, float) / np.array(ls, float))[:, None]
    p = xi + di + (xj + dj - xi - di) * t
    for k, x, y, z in zip(ids, (p[:, 0] + 0.0).tolist(), (p[:, 2] + 0.0).tolist(), (-p[:, 1] + 0.0).tolist()):
        nos[k - 1] = No(k, x, y, z)


def para_mastan(p_sap) -> tuple[float, float, float]:
    """SAP_PARA_MASTAN @ p_sap (X, Y = Zs, Z = −Ys) sem o produto do numpy: as entradas da matriz são 0 e ±1, então
    cada coordenada é a do SAP exata — e o + 0.0 dá o mesmo sinal do zero que a soma com os produtos por 0 (rodada 9
    de tempo; testes/test_tempo_mastan_r9.py confere bit a bit com o produto, zeros com sinal incluídos)."""
    p0, p1, p2 = p_sap.tolist() if isinstance(p_sap, np.ndarray) else (float(v) for v in p_sap)
    return p0 + 0.0, p2 + 0.0, -p1 + 0.0


def _cortes(b: dict, f: int, L: float, trecho_max: float, cargas_barra: dict, pontuais: dict, internos: dict,
            nas_barras: dict) -> list:
    """Pontos de corte da barra (grade regular + quebras de carga + nós no meio), em ordem, e por último a lista
    `meio` [(x, nó ou ("P", ponto da chapa))] que montar_mastan usa para ligar os nós."""
    nseg = 1 if b.get("cabo") else max(1, math.ceil(L / trecho_max))   # cabo: um elemento (sem flexão no vão)
    if nseg == 1 and b.get("rel_i") and b.get("rel_j") and not b.get("cabo") and LI.instavel(b["rel_i"], b["rel_j"]):
        nseg = 2                               # liberação instável: o mecanismo vai para o nó do meio (erros-22)
    cb = cargas_barra.get(f)
    if L / nseg > 1e-3 and not (pontuais.get(f) or internos.get(f) or nas_barras.get(f)) and (
            not cb or EM_LOTE and all(a in (0.0, L) and c in (0.0, L) for _, tr in cb for a, c, _, _ in tr)):
        # só a grade (quase todas as barras): L·k/n já em ordem e afastados > 1e-6 — o mesmo que o conjunto
        # ordenado e filtrado abaixo, sem montá-lo (rodada 9 de tempo); carga distribuída na barra inteira (de 0 a
        # L) não acrescenta corte (r31)
        return [0.0, *(L * k / nseg for k in range(1, nseg)), L, []]
    cortes = {0.0, L}
    cortes |= {L * k / nseg for k in range(1, nseg)}
    for _, tr in cargas_barra.get(f, ()):
        for a, c, _, _ in tr:
            cortes.add(a)
            cortes.add(c)
    for x, _ in pontuais.get(f, ()):
        cortes.add(min(max(float(x), 0.0), L))
    meio = internos.get(f, [])
    nb = nas_barras.get(f)
    if nb:
        xs_j = [x for x, _ in meio]
        meio = [(x, q if isinstance(q, tuple) and q[0] == "X" else ("P", q)) for x, q in nb   # cruzamento (erros-42)
                if all(abs(x - y) > 1e-3 for y in xs_j)] + meio
    for x, _ in meio:                          # malha automática nos nós intermediários (AtJoints)
        cortes = {c for c in cortes if abs(c - x) > 1e-3} | {x}
    cortes = sorted(c for c in cortes if -1e-9 <= c <= L + 1e-9)
    cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] > 1e-6]
    cortes.append(meio)
    return cortes


def _guardado(cache: dict | None, nome: str, conta):
    """Resultado que só depende da geometria do modelo (nós no meio, abraçadeiras que giram, eixos, comprimentos),
    guardado no cache de cargas do Projeto — o mesmo que já guarda os pesos das barras e é limpo em
    Projeto.atualizar (rodada 8 de tempo: o 2º molde do F5 não refaz ~0,15 s no andaime grande). Só leitura depois
    de guardado: montar_mastan não muda nenhum deles."""
    if cache is None:
        return conta()
    ch = ("geometria", nome)
    if ch not in cache:
        cache[ch] = conta()
    return cache[ch]
