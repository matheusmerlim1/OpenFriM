"""Setas das cargas nodais de um padrão na vista "Cargas" (rodada 7 de tempo, 23/dez): normas, direções e pontas das
setas numa conta só por padrão (o andaime grande tem 91 mil cargas nodais — cada uma fazia 3 np.linalg.norm e meia
dúzia de contas numpy de 3 números, ~3 s por desenho). Mesmos pontos, na mesma ordem, e os mesmos textos de antes."""
from __future__ import annotations

import numpy as np

from interface.editor import fmt

CIANO = "#00b8d4"                    # item escolhido na árvore
EIXOS_F, EIXOS_M = ("Fx", "Fy", "Fz"), ("Mx", "My", "Mz")


def normas(V) -> np.ndarray:
    """|v| de cada linha (n, 3): √(((0 + v₀²) + v₁²) + v₂²) — a soma do produto escalar que np.linalg.norm faz num
    vetor de 3 números, o mesmo valor bit a bit (como nucleo.sap.nos_meio_lote.comprimentos)."""
    V = np.asarray(V, float).reshape(-1, 3)
    return np.sqrt(((0.0 + V[:, 0] * V[:, 0]) + V[:, 1] * V[:, 1]) + V[:, 2] * V[:, 2])


def _textos():
    """Texto "Fx = …, Fz = … kN" (escala 1e3) / "Mx = … kN·m" (1e6) lembrando os já escritos (as cargas do andaime se
    repetem muito): o mesmo texto de antes, sem refazer a conta para cada carga igual."""
    feitos: dict = {}

    def t(v, eixos, esc, un):
        ch = (*v, esc)
        s = feitos.get(ch)
        if s is None:
            s = feitos[ch] = ", ".join(f"{e} = {fmt(x / esc, 2)}" for e, x in zip(eixos, v) if abs(x) > 1e-9) + un
        return s
    return t


def setas_nodais(m, p, fc, ciano: set, cor_p: str, comp: float, fig: str | None, grupo, conc, rot, fig_info: list):
    """Acrescenta as setas e os rótulos das cargas nodais do padrão p (× fc), na ordem das cargas.
    ciano: índices k das cargas realçadas; grupo(cor) → (caudas, vetores, linhas) da cor; fig = cor da figura da
    memória (ou None): tudo em conc = (caudas, vetores) e "Q = … kN"; rot = (pontos, textos, cores) dos rótulos."""
    J = m.juntas
    itens = [(k, j, F) for k, (j, F) in enumerate(m.padroes[p].nos) if j in J]
    if not itens:
        return
    A = np.array([F for _, _, F in itens], float).reshape(len(itens), -1)
    F3, M3 = A[:, :3] * fc, A[:, 3:6] * fc
    nF, nM = normas(F3), normas(M3) if M3.shape[1] == 3 else np.zeros(len(itens))
    okF = nF > 0
    with np.errstate(divide="ignore", invalid="ignore"):
        V = (F3 / np.where(okF, nF, 1.0)[:, None]) * comp          # d·comp (d = F/|F|)
    C = np.array([J[j] for _, j, _ in itens], float) - V           # cauda = nó − d·comp
    rot_p, rot_t, rot_c = rot
    tx = _textos()
    for (k, j, _), f, mm, of, om, c, v, n in zip(itens, F3.tolist(), M3.tolist(), okF.tolist(), (nM > 0).tolist(),
                                                 C, V, nF.tolist()):
        cor = CIANO if k in ciano else cor_p
        caudas, vetores = conc if fig else grupo(cor)[:2]
        if of:
            caudas.append(c)
            vetores.append(v)
            rot_p.append(c)
            if fig:
                rot_t.append(f"Q = {fmt(n / 1e3, 2)} kN")
                fig_info.append((np.asarray(J[j], float), rot_t[-1]))
            else:
                rot_t.append(tx(f, EIXOS_F, 1e3, " kN"))
            rot_c.append(fig or cor)
        if om:
            rot_p.append(J[j])
            rot_t.append(tx(mm, EIXOS_M, 1e6, " kN·m"))
            rot_c.append(cor)


def ciano(dst, dgr, tipo: str, p) -> set:
    """Índices k das cargas (tipo, p, k) realçadas: o item escolhido na árvore (dst) e as do grupo (dgr)."""
    return {ch[2] for ch in [dst, *dgr] if ch and len(ch) == 3 and ch[0] == tipo and ch[1] == p}
