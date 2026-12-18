"""Combinar em treliça (pedido de 18/dez): barras soltas — por exemplo os pedaços que vêm do SOLIDWORKS, um membro
estrutural por perfil e linhas partidas — viram UMA feature Treliça-N (tipo "linha" de nucleo/trelica3d.py), a mesma
de quando é criada no programa: editável no painel da Treliça (perfil/orientação por função, passo, faces, desenho das
diagonais…) e regenerável.

- reconhecer(m, barras): parâmetros da treliça que as barras formam (nucleo/trelica_reconhecer*.py) ou ValueError
  com o motivo (nada é criado);
- combinar(m, barras, ...): cria a linha do eixo no esboço e a feature com as barras originais em t["barras"] — o
  gerar da Treliça guarda e devolve cargas e apoios pela posição (trelica_cargas); nós compartilhados com barras de
  fora continuam ligados (costura dentro da tolerância);
- ida e volta SOLIDWORKS: marcador(t, papel, seção) é o nome do membro estrutural gravado (nucleo/sw_gravar.py:
  "Treliça-1 · banzo · L 38.1x38.1x3.175"); na leitura (nucleo/leitor_sw.py) reagrupar junta os membros com o mesmo
  marcador e refaz a feature sozinha."""
from __future__ import annotations

import re

import numpy as np

from nucleo import trelica3d as T3
from nucleo import trelica_reconhecer as R
from nucleo import trelica_reconhecer_perfis as RP

TOL = R.TOL
SEP = " · "
_RE = re.compile(r"^(?P<nome>.+?) · (?P<papel>banzo|montante|diagonal|planta) · ")


def marcador(t: dict, papel: str, secao: str) -> str:
    """Nome do membro estrutural no SOLIDWORKS para as barras de uma função da treliça."""
    return f"{t['nome']}{SEP}{papel}{SEP}{secao}"


def ler_marcador(recurso: str) -> tuple[str, str] | None:
    """(nome da feature, função) do nome de um membro estrutural gravado pelo programa; None se não é marcador."""
    r = _RE.match(str(recurso or ""))
    return (r.group("nome"), r.group("papel")) if r else None


def papeis_da_feature(m, t: dict) -> dict:
    """{barra: função} das barras da treliça (pelo segmento da feature onde cada barra cai)."""
    fs = [f for f in t.get("barras", []) if f in m.barras]
    if not fs:
        return {}
    segs = T3.segmentos(m, t)
    try:
        idx = RP.papeis(m, fs, segs, 1.0)
    except R.Falha:
        return {}
    return {f: segs[k][2] for f, k in idx.items()}


def marcadores(m) -> dict:
    """{barra: marcador} de todas as barras de Treliças (tipo linha) do modelo — para gravar no SOLIDWORKS."""
    from nucleo.esboco import esboco_do_modelo
    out = {}
    for t in T3.lista(esboco_do_modelo(m)):
        if t.get("tipo") == "linha":
            for f, p in papeis_da_feature(m, t).items():
                out[f] = marcador(t, p, m.barras[f]["secao"])
    return out


def reconhecer(m, barras, tol: float = TOL, dica: dict | None = None) -> dict:
    """{"a", "b" (linha do eixo), "par" (parâmetros da feature), "papel" ({barra: função}), "avisos", "resumo"}.
    dica = {barra: função} (marcador do SOLIDWORKS). ValueError (Falha) se as barras não formam treliça regular."""
    fs = [f for f in dict.fromkeys(barras) if f in m.barras]
    J = m.juntas
    segs = [(np.asarray(J[m.barras[f]["i"]], float), np.asarray(J[m.barras[f]["j"]], float)) for f in fs]
    dica = dica or {}
    geo = R.geometria(segs, tol, [k for k, f in enumerate(fs) if dica.get(f) == "banzo"])
    idx = RP.papeis(m, fs, geo["segs"], tol)
    extra, avisos = RP.perfis(m, geo["segs"], idx, tol)
    par = {**geo["par"], **extra, "rotuladas": RP.rotuladas(m, fs, idx, geo["segs"])}
    papel = {f: geo["segs"][k][2] for f, k in idx.items()}
    errados = [f for f, p in dica.items() if f in papel and papel[f] != p]
    if errados:
        avisos.append(f"{len(errados)} barra(s) marcadas no SOLIDWORKS com outra função — valeu a geometria")
    return {"a": geo["a"], "b": geo["b"], "par": par, "papel": papel, "avisos": avisos, "resumo": resumo(geo, papel)}


def resumo(geo: dict, papel: dict) -> str:
    """Texto curto do que foi reconhecido (log / painel)."""
    p = geo["par"]
    n = int(p["tubos"])
    sec = f"{p['h0']:.0f} mm de altura" if n == 2 else f"{p['b0']:.0f} × {p['h0']:.0f} mm"
    L = float(np.linalg.norm(geo["b"] - geo["a"]))
    cont = {k: sum(1 for v in papel.values() if v == k) for k in ("banzo", "montante", "diagonal", "planta")}
    return (f"{ {2: 'plana', 3: 'triangular', 4: 'caixão'}[n]} de {n} banzos, {sec}, {L:.0f} mm, "
            f"{round((L - p['recuo0'] - p['recuo1']) / p['painel'])} painéis de {p['painel']:.0f} mm, "
            f"{R.TG.PADROES[p['padrao']].split(' (')[0]} — "
            + ", ".join(f"{v} {k}(s)" for k, v in cont.items() if v))


def _sem_perfil_nas_linhas(m, fs) -> None:
    """Linhas do esboço com perfil (membro estrutural / SOLIDWORKS) cujas barras entram TODAS na treliça perdem o
    perfil — a feature passa a ser a dona delas (como em arvore_modelo.excluir_barras)."""
    from nucleo.esboco import esboco_do_modelo
    sai = set(fs)
    pontas = _pontas_das_barras(m)                             # uma vez (18/dez, tempo: antes, por linha)
    for ln in esboco_do_modelo(m)["linhas"]:
        if ln.get("perfil"):
            nela = barras_nas_linhas(m, [(ln["a"], ln["b"])], pontas=pontas)
            if nela and set(nela) <= sai:
                ln["perfil"] = ""


def _costurar(m, t: dict, externos: dict, tol: float) -> None:
    """Nó de ligação com o resto do modelo que a treliça regenerada deixou de usar (geometria do SOLIDWORKS fora do
    milímetro): o nó novo mais perto (até tol) é trocado por ele."""
    from nucleo.modelador import remover_no
    fs = [f for f in t["barras"] if f in m.barras]
    usados = {m.barras[f][k] for f in fs for k in ("i", "j")}
    for j, c in externos.items():
        if j not in m.juntas or j in usados:
            continue
        k = min(usados, key=lambda q: np.linalg.norm(m.juntas[q] - c), default=None)
        if k is None or np.linalg.norm(m.juntas[k] - c) > tol:
            continue
        for f in fs:
            for e in ("i", "j"):
                if m.barras[f][e] == k:
                    m.barras[f][e] = j
        if not any(k in (b["i"], b["j"]) for b in m.barras.values()):
            if k in m.restricoes and j not in m.restricoes:
                m.restricoes[j] = m.restricoes[k]
            m.restricoes.pop(k, None)
            remover_no(m, k, solto=True)
        usados = (usados - {k}) | {j}


def combinar(m, barras, par: dict | None = None, a=None, b=None, nome: str | None = None,
             tol: float = TOL) -> dict:
    """As barras viram a feature Treliça-N (par/a/b do reconhecer; sem eles, reconhece aqui). Devolve a feature."""
    from nucleo.esboco import esboco_do_modelo, nova_linha
    from nucleo.linha_tempo import agora
    fs = [f for f in dict.fromkeys(barras) if f in m.barras]
    if par is None or a is None or b is None:
        r = reconhecer(m, fs, tol)
        par, a, b = r["par"], r["a"], r["b"]
    sel = set(fs)
    nos = {m.barras[f][k] for f in fs for k in ("i", "j")}
    fora = {m.barras[f][k] for f in m.barras if f not in sel for k in ("i", "j")}
    externos = {j: np.asarray(m.juntas[j], float).copy() for j in nos & fora}
    e = esboco_do_modelo(m)
    ts = T3.lista(e)
    if not nome or any(x["nome"] == nome for x in ts):
        k = 1
        while any(x["nome"] == f"{T3.NOMES['linha']}-{k}" for x in ts):
            k += 1
        nome = f"{T3.NOMES['linha']}-{k}"
    ln = nova_linha(e, a, b)
    chaves = set(T3.PADRAO) | {"tubos"}
    t = {**T3.PADRAO, **{k: v for k, v in par.items() if k in chaves}, "tipo": "linha", "nome": nome,
         "linhas": [ln["id"]], "barras": fs, "removidos": [], "ajustes": {}, "extras": [], "t": agora(m)}
    t["tubos"] = int(t["tubos"])
    perfis = [(x, x.get("perfil")) for x in e["linhas"] if x.get("perfil")]
    _sem_perfil_nas_linhas(m, fs)
    try:
        T3.gerar(m, t)
    except ValueError:
        e["linhas"].remove(ln)
        for x, p in perfis:
            x["perfil"] = p
        raise
    ts.append(t)
    _costurar(m, t, externos, tol)
    return t


def _pontas_das_barras(m) -> tuple:
    """(barras, pontas i, pontas j) do modelo em matrizes (para barras_nas_linhas)."""
    fs = list(m.barras)
    return (fs, np.array([m.juntas[m.barras[f]["i"]] for f in fs], float),
            np.array([m.juntas[m.barras[f]["j"]] for f in fs], float))


def barras_nas_linhas(m, linhas, tol: float = 1.0, pontas=None) -> list[int]:
    """Barras do modelo com as duas pontas sobre uma das linhas (a, b) — a linha pode ter sido partida em várias.
    pontas: _pontas_das_barras(m) já calculado (o modelo não mudou)."""
    if not linhas or not m.barras:
        return []
    fs, I, Jp = pontas if pontas is not None else _pontas_das_barras(m)
    ok = np.zeros(len(fs), bool)
    for a, b in linhas:
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        if L <= tol:
            continue
        u = (b - a) / L
        dentro = np.ones(len(fs), bool)
        for P in (I, Jp):
            s = (P - a) @ u
            dentro &= (s >= -tol) & (s <= L + tol) & (np.linalg.norm(P - a - np.outer(s, u), axis=1) <= tol)
        ok |= dentro
    return [f for f, k in zip(fs, ok) if k]


def reagrupar(m, por_recurso: dict, tol: float = TOL) -> tuple[list[str], list[str]]:
    """Leitura do SOLIDWORKS: membros com marcador de treliça ({recurso: [linhas (a, b) do esboço]}) voltam a ser a
    feature Treliça. Devolve (nomes das features criadas, avisos)."""
    grupos: dict = {}
    for rec, linhas in por_recurso.items():
        mk = ler_marcador(rec)
        if mk:
            grupos.setdefault(mk[0], {}).update(dict.fromkeys(barras_nas_linhas(m, linhas), mk[1]))
    feitas, avisos = [], []
    for nome, dica in grupos.items():
        try:
            r = reconhecer(m, list(dica), tol, dica)
            t = combinar(m, list(dica), {**r["par"], "rotuladas": True}, r["a"], r["b"], nome, tol)
        except ValueError as ex:
            avisos.append(f"{nome}: os membros marcados não formam a treliça ({ex}) — ficaram como barras soltas; "
                          "use Combinar em treliça")
            continue
        feitas.append(t["nome"])
        avisos += [f"{t['nome']}: {a}" for a in r["avisos"]]
    return feitas, avisos
