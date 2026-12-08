"""Leitura de linhas de um arquivo IGES (.igs/.iges), por exemplo o esboço 3D / as linhas de centro de uma
estrutura soldada exportada do SOLIDWORKS (Salvar como › IGES, com "Exportar entidades de esboço" ligado).

Entidades lidas: 110 (linha), 106 formas 11/12/63 (polilinha), 126 de grau 1 (B-spline poligonal = polilinha);
matriz de transformação 124 aplicada. Arcos e superfícies são ignorados (contados em `ignoradas`).
Saída em mm (unidade do cabeçalho G: 1 pol, 2 mm, 4 pé, 5 mi, 6 m, 10 cm...).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

UNIDADE_MM = {1: 25.4, 2: 1.0, 3: 25.4, 4: 304.8, 5: 1609344.0, 6: 1000.0, 7: 1e6, 8: 0.0254, 9: 0.001, 10: 10.0,
              11: 1e-3}


def _campos(txt: str, delim: str, fim: str) -> list[str]:
    """Separa campos respeitando strings Hollerith (nHtexto)."""
    out, cur, k = [], "", 0
    while k < len(txt):
        c = txt[k]
        if c == "H" and cur.strip().isdigit():
            n = int(cur.strip())
            cur = txt[k + 1:k + 1 + n]
            k += 1 + n
            continue
        if c in (delim, fim):
            out.append(cur.strip())
            cur = ""
            if c == fim:
                break
        else:
            cur += c
        k += 1
    return out


def _int(s: str) -> int:
    """Campo inteiro do IGES; em branco = 0 (o SOLIDWORKS deixa campos do diretório vazios)."""
    return int(s.strip() or 0)


def _num(s: str) -> float:
    return float(s.replace("D", "E").replace("d", "e")) if s else 0.0


def ler_linhas(caminho: str | Path) -> tuple[list[tuple[np.ndarray, np.ndarray]], dict]:
    """[(p1, p2)] em mm e um resumo {"unidade", "ignoradas": {tipo: n}}."""
    sec = {"S": [], "G": [], "D": [], "P": []}
    for ln in Path(caminho).read_text(encoding="latin-1", errors="replace").splitlines():
        if len(ln) >= 73 and ln[72] in sec:
            sec[ln[72]].append(ln[:72])
    g = "".join(x for x in sec["G"])
    delim = g[2] if g.startswith("1H") else ","
    fim = g[6] if g[3:5] == "1H" else ";"
    gc = _campos(g, delim, fim)
    escala = _num(gc[12]) if len(gc) > 12 and gc[12] else 1.0
    unidade = int(_num(gc[13])) if len(gc) > 13 and gc[13] else 2
    fator = escala * UNIDADE_MM.get(unidade, 1.0)

    D = sec["D"]
    ents = {}
    for k in range(0, len(D) - 1, 2):
        a, b = D[k], D[k + 1]
        de = k + 1
        ents[de] = {"tipo": _int(a[0:8]), "par": _int(a[8:16]), "matriz": _int(a[48:56]),
                    "status": a[64:72], "forma": _int(b[32:40])}
    pdados: dict[int, str] = {}
    for ln in sec["P"]:
        de = _int(ln[64:72])
        pdados[de] = pdados.get(de, "") + ln[:64]

    def par(de):
        return _campos(pdados.get(de, ""), delim, fim)[1:]

    def transf(de, pts):
        while de:
            e = ents[de]
            v = [_num(x) for x in par(de)]
            R = np.array(v[:12]).reshape(3, 4)
            pts = pts @ R[:, :3].T + R[:, 3]
            de = e["matriz"]
        return pts

    linhas, ignoradas, de_linhas = [], {}, {}
    for de, e in ents.items():
        t = e["tipo"]
        if t == 110:
            v = [_num(x) for x in par(de)[:6]]
            pts = np.array([v[:3], v[3:6]])
        elif t == 106 and e["forma"] in (11, 12, 63):
            p = par(de)
            ip, n = int(_num(p[0])), int(_num(p[1]))
            if ip == 1:
                zt = _num(p[2])
                xy = [_num(x) for x in p[3:3 + 2 * n]]
                pts = np.column_stack([xy[0::2], xy[1::2], np.full(n, zt)])
            else:
                xyz = [_num(x) for x in p[2:2 + 3 * n]]
                pts = np.array(xyz).reshape(n, 3)
        elif t == 126 and int(_num(par(de)[1])) == 1:
            p = [_num(x) for x in par(de)]
            K, M = int(p[0]), int(p[1])
            n_nos = K + M + 2
            ini = 6 + n_nos + (K + 1)
            pts = np.array(p[ini:ini + 3 * (K + 1)]).reshape(K + 1, 3)
        else:
            if t not in (124, 0, 406, 212, 314):
                ignoradas[t] = ignoradas.get(t, 0) + 1
            continue
        pts = transf(e["matriz"], pts) * fator
        for a, b in zip(pts[:-1], pts[1:]):
            if np.linalg.norm(b - a) > 1e-6:
                de_linhas.setdefault(de, []).append(len(linhas))
                linhas.append((a, b))
    # esboços: o SOLIDWORKS grava cada esboço como um grupo (entidade 402) com as entidades dele, sem o nome
    grupos, usados = [], set()
    for de, e in ents.items():
        if e["tipo"] != 402:
            continue
        idx = sorted({i for x in par(de)[1:] for i in de_linhas.get(_int(x.split(".")[0]) if x.strip() else 0, [])})
        if idx:
            P = np.array([p for i in idx for p in linhas[i]])
            plano = next((f"{eixo} = {P[0, k]:.0f}" for k, eixo in enumerate("XYZ") if np.ptp(P[:, k]) < 1e-3), "3D")
            grupos.append({"nome": f"Esboço {len(grupos) + 1} — {len(idx)} linha(s), {plano}", "linhas": idx})
            usados.update(idx)
    soltas = [i for i in range(len(linhas)) if i not in usados]
    if soltas and grupos:
        grupos.append({"nome": f"Linhas fora de esboço (arestas de sólidos etc.) — {len(soltas)}", "linhas": soltas})
    return linhas, {"unidade": unidade, "fator_mm": fator, "ignoradas": ignoradas, "grupos": grupos}
