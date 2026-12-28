"""Barras que só trabalham à tração — cabos (nucleo/cabos.py) e lingas (elemento próprio, nucleo/lingas.py; as
duas iteradas à tração aqui) — na exportação para o SAP2000 e nos resultados.

- .$2k: tabela FRAME TENSION AND COMPRESSION LIMITS com limite de compressão 0 (TensLimit=No, CompLimit=Yes,
  Compression=0) nessas barras; o SAP2000 só aplica o limite em caso NÃO linear — nos lineares a barra trabalha
  nos dois sentidos, como aqui (comparação SAP2000 × OpenFriM de 22/dez: revisor exige elemento só de tração no
  rigging; com caso não linear e as 4 pernas tracionadas, forças iguais às do linear).
- Resultados: linga/cabo comprimido numa análise linear (barra listada em IcLingas sem a marca de cabo, que a
  leitura já converte em linga) = arranjo que não funciona (o cabo real afrouxa) → aviso.
"""
from __future__ import annotations

import numpy as np

TABELA = "FRAME TENSION AND COMPRESSION LIMITS"
TOL = 1.0                                          # N: compressão menor que isto é ruído numérico


def lingas(m) -> list[int]:
    """Lingas do modelo de içamento (config gravada em m.verificacao), [] se não for modelo de içamento."""
    from nucleo.icamento import config
    cfg = config(m)
    return [f for f in (cfg or {}).get("lingas", []) if f in m.barras]


def barras(m) -> list[int]:
    """Cabos e lingas (sem repetição, em ordem; lembradas enquanto o modelo está congelado)."""
    from nucleo.cabos import cabos
    from nucleo.varredura_congelada import lembrar
    return lembrar(m, "so_tracao", lambda: sorted(set(cabos(m)) | set(lingas(m))))


def linhas_s2k(m, nome_barra) -> list[dict]:
    from nucleo.sap.limites_barra import linhas_s2k as _limites          # erros-42: barras de terceiros
    return [{"Frame": nome_barra(f), "TensLimit": False, "CompLimit": True, "Compression": 0.0}
            for f in barras(m)] + _limites(m, nome_barra)


def proprias_s2k(T: dict) -> set[str]:
    """Nomes das barras do .$2k que o próprio programa marca como só tração (tabela de cabos e lingas da
    configuração de içamento) — a releitura não avisa do limite nelas."""
    from nucleo.cabos import TABELA as T_CABOS
    nomes = {str(r.get("Frame")) for r in T.get(T_CABOS) or []}
    v = (T.get("OPENSEES INTERFACE - VERIFICACAO") or [{}])[0]
    nomes |= {x for x in str(v.get("IcLingas", "") or "").split(";") if x}
    return {n[:-2] if n.endswith(".0") else n for n in nomes}


def limites_alheios(T: dict) -> list[str]:
    """Barras com limite de tração/compressão no .$2k que não são cabo/linga do programa."""
    proprias = proprias_s2k(T)
    out = []
    for r in T.get(TABELA) or []:
        n = str(r.get("Frame"))
        n = n[:-2] if n.endswith(".0") else n
        if n not in proprias:
            out.append(n)
    return out


def comprimidas(m, mapa: dict, res, lista: list | None = None) -> list[tuple[int, float]]:
    """[(barra, menor força normal em N, < 0)] das lingas/cabos comprimidos no resultado res da malha. lista = as
    barras(m) já calculadas (avisos: uma varredura do modelo por rodada, não duas)."""
    E = np.asarray(res.esforcos, float)
    out = []
    for f in barras(m) if lista is None else lista:
        els = (mapa.get("barras", {}).get(f) or {}).get("elementos") or []
        if not els:
            continue
        idx = np.asarray(els, int) - 1
        P = np.minimum(-E[idx, 0], E[idx, 6]).min()         # tração > 0 (P na ponta i = −F0, na ponta j = F6)
        if P < -TOL:
            out.append((f, float(P)))
    return out


def avisos(m, mapa: dict, passos: list, analise: str) -> list[str]:
    """Aviso de linga/cabo comprimido numa análise linear (1ª ou 2ª ordem elástica)."""
    if analise not in ("1a", "2a") or not passos:
        return []
    lista = barras(m)
    if not lista:
        return []
    c = comprimidas(m, mapa, passos[-1], lista)
    if not c:
        return []
    txt = ", ".join(f"{m.nome_barra(f)} ({P / 1e3:.3g} kN)" for f, P in c[:8]) + ("…" if len(c) > 8 else "")
    return [f"Linga/cabo comprimido na análise linear: {txt} — elemento só de tração (o cabo real afrouxa): o "
            "arranjo não funciona assim (gancho baixo, olhal mal posicionado) ou a barra devia ser cabo iterado"]


def envolver(executar, m, mapa: dict, combo: str, leve=None):
    """O executar do Projeto com os cabos/lingas (nucleo/cabos), as cintas (nucleo/cintas) e os limites de
    tração/compressão das barras de terceiros na rodada não linear (nucleo/sap/limites_barra, erros-42) iterados.
    leve = malha leve da combinação: caso não linear somado a outros → soma dos resultados de cada caso, como o
    SAP2000 (nucleo/sap/superposicao_casos, erros-43)."""
    from nucleo import cabos as CB, cintas as CI
    from nucleo.sap.limites_barra import envolver as _env
    from nucleo.sap.superposicao_casos import envolver as _somar
    base = CI.envolver(CB.envolver(executar, CB.elementos(m, mapa)), m, mapa)
    return _somar(lambda nome: _env(base, m, mapa, nome), m, combo, leve)
