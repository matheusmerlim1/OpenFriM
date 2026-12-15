"""Documento de origem do modelo (pedido de 15/dez: "o modelo usa o arquivo do SOLIDWORKS; quando uma análise for
gerada a partir de um programa, sempre que for aberta verifica se houve alteração no documento; caso tenha, pergunte
se o usuário deseja atualizar a análise").

m.origem = {"tipo": "solidworks" | "iges", "opcoes": {...}, "arquivos": [carimbo, ...]} — o 1º carimbo é o documento
aberto (peça, montagem ou IGES); os demais, as peças que a montagem usa (mudar só a peça não muda o .sldasm).
carimbo = {"arquivo", "data" (mtime), "tamanho", "sha256"}. Alterado = sumiu, ou data/tamanho mudaram E o conteúdo
(sha256) também — salvar sem mudar nada não incomoda. Gravado no .$2k na tabela OPENSEES INTERFACE - ORIGEM.

atualizar(m_velho, m_novo) leva para o modelo refeito do documento o que o usuário pôs no modelo: apoios, cargas
nodais, cargas nas barras e pontuais, rótulas, padrões, combinações e preferências — casando nós e barras pela
posição. O que não casa vai para a lista de avisos."""
from __future__ import annotations

import copy
import hashlib
import time
from pathlib import Path

import numpy as np

TABELA = "OPENSEES INTERFACE - ORIGEM"


def sha256(arq) -> str:
    h = hashlib.sha256()
    with open(arq, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def carimbo(arq) -> dict:
    p = Path(arq).resolve()
    st = p.stat()
    return {"arquivo": str(p), "data": float(st.st_mtime), "tamanho": int(st.st_size), "sha256": sha256(p)}


def registrar(m, arq, tipo: str, dependencias=(), opcoes: dict | None = None) -> dict:
    deps = [d for d in dict.fromkeys(str(Path(x).resolve()) for x in dependencias)
            if d != str(Path(arq).resolve()) and Path(d).exists()]
    m.origem = {"tipo": tipo, "opcoes": dict(opcoes or {}), "arquivos": [carimbo(arq)] + [carimbo(d) for d in deps]}
    return m.origem


def alterados(m) -> list[tuple[str, str]]:
    """[(arquivo, "alterado em dd/mm/aaaa hh:mm" | "não encontrado")] dos documentos de origem."""
    o = getattr(m, "origem", None) or {}
    out = []
    for c in o.get("arquivos", []):
        p = Path(c["arquivo"])
        if not p.exists():
            out.append((str(p), "não encontrado"))
            continue
        st = p.stat()
        if abs(st.st_mtime - c["data"]) < 1e-3 and st.st_size == c["tamanho"]:
            continue
        if st.st_size != c["tamanho"] or sha256(p) != c["sha256"]:
            out.append((str(p), "alterado em " + time.strftime("%d/%m/%Y %H:%M", time.localtime(st.st_mtime))))
    return out


def principal(m) -> str | None:
    o = getattr(m, "origem", None) or {}
    return o["arquivos"][0]["arquivo"] if o.get("arquivos") else None


def linhas_s2k(m) -> list[dict]:
    o = getattr(m, "origem", None) or {}
    out = []
    for k, c in enumerate(o.get("arquivos", [])):
        d = {"Papel": "Documento" if k == 0 else "Peca", "Tipo": o.get("tipo", ""), "Arquivo": c["arquivo"],
             "Data": c["data"], "Tamanho": c["tamanho"], "Sha256": c["sha256"]}
        if k == 0 and o.get("opcoes"):
            d["Opcoes"] = ";".join(f"{k}:{float(v):g}" for k, v in o["opcoes"].items())     # números (bool = 0/1)
        out.append(d)
    return out


def ler_s2k(linhas) -> dict | None:
    if not linhas:
        return None
    o = {"tipo": "", "opcoes": {}, "arquivos": []}
    for r in linhas:
        c = {"arquivo": str(r.get("Arquivo", "")).strip('"'), "data": float(r.get("Data", 0)),
             "tamanho": int(float(r.get("Tamanho", 0))), "sha256": str(r.get("Sha256", ""))}
        if str(r.get("Papel")) == "Documento":
            o["tipo"] = str(r.get("Tipo", ""))
            for par in str(r.get("Opcoes", "") or "").strip('"').split(";"):
                k, _, v = par.partition(":")
                try:
                    o["opcoes"][k] = float(v)
                except ValueError:
                    pass
            o["arquivos"].insert(0, c)
        else:
            o["arquivos"].append(c)
    return o


# ---------------------------------------------------------------- atualizar o modelo refeito
def _no_em(m, p, tol: float):
    J = list(m.juntas.items())
    if not J:
        return None
    ids, P = zip(*J)
    d = np.linalg.norm(np.asarray(P, float) - np.asarray(p, float), axis=1)
    k = int(np.argmin(d))
    return ids[k] if d[k] <= tol else None


def _barra_igual(m_novo, m_velho, f: int, tol: float):
    """Barra do modelo novo com as mesmas pontas (em qualquer ordem) → (barra, invertida)."""
    b = m_velho.barras[f]
    i = _no_em(m_novo, m_velho.juntas[b["i"]], tol)
    j = _no_em(m_novo, m_velho.juntas[b["j"]], tol)
    if i is None or j is None:
        return None, False
    for g, c in m_novo.barras.items():
        if (c["i"], c["j"]) == (i, j):
            return g, False
        if (c["i"], c["j"]) == (j, i):
            return g, True
    return None, False


def atualizar(velho, novo, tol: float = 5.0) -> list[str]:
    """Leva para `novo` (refeito do documento) o que o usuário pôs em `velho`. Devolve os avisos."""
    av = []
    for n, r in velho.restricoes.items():
        k = _no_em(novo, velho.juntas[n], tol)
        if k is None:
            av.append(f"apoio do nó {n} {np.round(velho.juntas[n]).tolist()}: o nó não existe mais")
        else:
            novo.restricoes[k] = r
    for nome, p in velho.padroes.items():
        q = copy.deepcopy(p)
        q.nos, q.barras, q.pontos = [], [], []
        for j, F in p.nos:
            k = _no_em(novo, velho.juntas[j], tol)
            if k is None:
                av.append(f"{nome}: carga no nó {j} não levada (o nó não existe mais)")
            else:
                q.nos.append((k, F))
        for c in p.barras:
            g, inv = _barra_igual(novo, velho, c.barra, tol)
            local = isinstance(c.direcao, str) and c.direcao not in ("Gravity", "X", "Y", "Z")   # vetor = global
            if g is None or inv and local:
                av.append(f"{nome}: carga na barra {c.barra} não levada (a barra mudou)")
                continue
            L = float(np.linalg.norm(novo.juntas[novo.barras[g]["j"]] - novo.juntas[novo.barras[g]["i"]]))
            c2 = copy.deepcopy(c)
            c2.barra = g
            if inv:
                c2.trechos = [(L - b, L - a, qb, qa) for a, b, qa, qb in c.trechos]
            q.barras.append(c2)
        for c in p.pontos:
            b = velho.barras[c.barra]
            pi, pj = velho.juntas[b["i"]], velho.juntas[b["j"]]
            pt = pi + (pj - pi) / np.linalg.norm(pj - pi) * c.dist
            alvo = None
            for g, nb in novo.barras.items():
                a, z = novo.juntas[nb["i"]], novo.juntas[nb["j"]]
                L = float(np.linalg.norm(z - a))
                s = float((pt - a) @ (z - a)) / L
                if -tol <= s <= L + tol and np.linalg.norm(a + (z - a) / L * s - pt) <= tol:
                    alvo = (g, min(max(s, 0.0), L))
                    break
            if alvo is None:
                av.append(f"{nome}: carga pontual na barra {c.barra} não levada")
            else:
                c2 = copy.deepcopy(c)
                c2.barra, c2.dist = alvo
                q.pontos.append(c2)
        q.peso_proprio = p.peso_proprio
        novo.padroes[nome] = q
    for f, b in velho.barras.items():
        if b.get("rel_i") or b.get("rel_j"):
            g, inv = _barra_igual(novo, velho, f, tol)
            if g is not None:
                ri, rj = (b["rel_j"], b["rel_i"]) if inv else (b["rel_i"], b["rel_j"])
                novo.barras[g]["rel_i"], novo.barras[g]["rel_j"] = ri, rj
    novo.combos = copy.deepcopy(velho.combos)
    for nome in ("preferencias_aco", "verificacao", "cores"):
        if getattr(velho, nome, None):
            setattr(novo, nome, copy.deepcopy(getattr(velho, nome)))
    novo.materiais.update({k: v for k, v in velho.materiais.items() if k not in novo.materiais})
    if (velho.esboco or {}).get("trelicas"):
        av.append("features (andaime/torre/treliça) desenhadas no modelo não foram refeitas — confira")
    return av
