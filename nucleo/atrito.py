"""Apoio deslizante com atrito (Coulomb): o nó fica preso enquanto a força horizontal cabe no atrito (|H| ≤ μ·N),
desliza quando passa (a força de atrito μ·N age contra o movimento) e levanta quando o apoio ficaria tracionado
(N < 0: apoio só comprime).

No modelo: m.atrito = {junta: μ}; a fixação da junta (m.restricoes) diz as rotações — as translações são as do
contato (vertical só comprime; horizontais pelo atrito). No .$2k: tabela própria OPENSEES INTERFACE - ATRITO
(Joint, Mu); no arquivo só do SAP2000 o apoio fica como fixo (U1 U2 U3).

Análise (qualquer motor: solver interno, OpenSees, PyNite, Code_Aster): iteração do estado de cada apoio por fora
do motor — cada rodada é linear (1ª ordem) ou P-Δ (2ª ordem) com o apoio preso, deslizando (horizontais livres +
força de atrito aplicada) ou levantado (livre), até os estados e as forças de atrito pararem de mudar.
Eixos da malha de análise (MASTAN2): Y = vertical (Z do SAP2000), X e Z horizontais."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

TABELA = "OPENSEES INTERFACE - ATRITO"
MAX_ITER = 40
TOL = 1e-3                     # variação relativa das forças de atrito para parar
MECANISMO = 1e6                # deslocamento ≥ 1e6 × tamanho do modelo = mecanismo (matriz quase singular)
H, V = (0, 2), 1               # GDL horizontais e vertical na malha de análise
ESTADOS = {"preso": "preso (aderente)", "desliza": "deslizou", "levanta": "levantou (sem contato)"}


@dataclass
class Apoio:
    no: int                    # nó da malha de análise
    junta: int                 # junta do modelo
    mu: float
    estado: str = "preso"
    forca: np.ndarray = field(default_factory=lambda: np.zeros(2))   # atrito aplicado (X, Z da malha)
    N: float = 0.0             # força normal (compressão > 0)


def apoios(m, mapa: dict) -> list[Apoio]:
    return [Apoio(mapa["juntas"][j], j, float(mu)) for j, mu in sorted(getattr(m, "atrito", {}).items())
            if j in mapa.get("juntas", {}) and mu is not None]


def _livre(a: Apoio) -> int:
    """Eixo horizontal (0 = X, 1 = Z da malha) mais próximo da direção da força de atrito: o do deslizamento."""
    return 0 if abs(a.forca[0]) >= abs(a.forca[1]) else 1


def _modelo(base, aps: list[Apoio]):
    """Cópia da malha com cada apoio no estado atual."""
    mod = base.copia()                               # = deepcopy, objeto a objeto (Modelo.copia)
    for a in aps:
        no = mod.no(a.no)
        r, c = list(no.restricao), list(no.carga)
        if a.estado == "preso":
            r[0] = r[1] = r[2] = True
        elif a.estado == "desliza":                     # livre só na direção do deslizamento (a transversal solta
            r[0] = r[1] = r[2] = True                      # vira mecanismo: a peça giraria em planta)
            r[H[_livre(a)]] = False
            c[0] += a.forca[0]
            c[2] += a.forca[1]
        else:                                          # levantou: nó livre (as rotações também)
            r = [False] * 6
        no.restricao, no.carga = tuple(r), tuple(c)
    return mod


def _atualizar(aps: list[Apoio], res, tolN: float) -> bool:
    """Novo estado de cada apoio pelo resultado; de preso para deslizando só o mais solicitado por rodada (soltar
    todos de uma vez pode tirar um apoio que, com a redistribuição, seguraria). Devolve True se algum estado mudou."""
    R, D = res.reacoes, res.desloc
    novos = {}
    pior = (1.0 + TOL, None, None)
    for a in aps:
        k = a.no - 1
        N = float(R[k, V])
        if a.estado == "preso":
            Hv = np.array([R[k, H[0]], R[k, H[1]]])
            a.N = N
            if N < -tolN:
                novos[id(a)] = "levanta"
            elif np.linalg.norm(Hv) > tolN:
                razao = np.linalg.norm(Hv) / max(a.mu * max(N, 0.0), tolN)
                if razao > pior[0]:
                    pior = (razao, a, Hv)
        elif a.estado == "desliza":
            e = _livre(a)
            u = float(D[k, H[e]])
            a.N = N
            if N < -tolN:
                novos[id(a)] = "levanta"
            elif abs(u) > 1e-9 and u * a.forca[e] > 0:
                novos[id(a)] = "preso"     # andaria a favor do atrito: a força motriz cabe no atrito → volta a prender
            else:                          # direção: a do atrito + a reação transversal que o apoio ainda dá
                Hd = a.forca.copy()
                Hd[1 - e] += R[k, H[1 - e]]
                a.forca = a.mu * max(N, 0.0) * Hd / max(np.linalg.norm(Hd), 1e-30)
        else:
            a.N = 0.0
            if float(D[k, V]) < 0:          # desceu abaixo do apoio: volta a ter contato
                novos[id(a)] = "preso"
    if pior[1] is not None and id(pior[1]) not in novos:
        a, Hv = pior[1], pior[2]
        novos[id(a)] = "desliza"
        a.forca = a.mu * max(a.N, 0.0) * Hv / np.linalg.norm(Hv)
    mudou = False
    for a in aps:
        if id(a) in novos and novos[id(a)] != a.estado:
            a.estado = novos[id(a)]
            mudou = True
    return mudou


def resolver(base, aps: list[Apoio], rodar) -> tuple[list, list[str]]:
    """rodar(modelo) → lista de Resultados (o último é o final). Devolve (passos, avisos)."""
    if not aps:
        return rodar(base), []
    escala = max([abs(c) for no in base.nos for c in no.carga[:3]] + [1.0])
    tolN = 1e-9 * escala
    antes = None
    passos = None
    n_max = max(MAX_ITER, 4 * len(aps))

    xyz = np.array([[no.x, no.y, no.z] for no in base.nos], float).reshape(-1, 3)
    limite = MECANISMO * max(float(np.ptp(xyz, axis=0).max()) if len(xyz) else 0.0, 1.0)

    def mecanismo(motivo, e=None):
        soltos = ", ".join(str(a.junta) for a in aps if a.estado != "preso")
        raise ValueError(f"Os apoios com atrito não seguram a estrutura nesta combinação (deslizaram ou "
                         f"levantaram: {soltos}) — a força horizontal passa do atrito disponível μ·N e não "
                         f"há outro apoio horizontal. ({motivo})") from e

    def rodar_seguro():
        try:
            r = rodar(_modelo(base, aps))
        except Exception as e:  # noqa: BLE001 — sistema singular (OpenSees/solver): mecanismo
            if any(a.estado != "preso" for a in aps):
                mecanismo(e, e)
            raise
        # 23/dez: com E = 199 947,98 MPa (A36 do SAP2000) a matriz do mecanismo deixou de ser EXATAMENTE singular
        # (arredondamento) e o solver devolvia deslocamento de 1e12 mm em vez do erro — o deslocamento absurdo
        # (≥ MECANISMO × tamanho do modelo) também é mecanismo
        d = getattr(r[-1], "desloc", None) if r else None
        # erros-23: desde o erros-22 o solver resolve o mecanismo CARREGADO como o SAP2000 (aviso, GDL em
        # .empurrados) em vez de parar — com apoio deslizando/levantando isso é o atrito que não segura
        emp = sorted({i for p in r or [] for i in getattr(p, "empurrados", None) or []})
        if emp and any(a.estado != "preso" for a in aps):
            mecanismo(f"mecanismo carregado em {len(emp)} GDL")
        if d is not None and any(a.estado != "preso" for a in aps):
            dmax = float(np.abs(np.asarray(d, float)[:, :3]).max(initial=0.0))
            if not np.isfinite(dmax) or dmax >= limite:
                mecanismo(f"deslocamento de {dmax:.3g} mm")
        return r
    for it in range(1, n_max + 1):
        passos = rodar_seguro()
        mudou = _atualizar(aps, passos[-1], tolN)
        forcas = np.array([a.forca for a in aps] + [[a.N, 0.0] for a in aps])
        if not mudou and antes is not None and np.abs(forcas - antes).max() <= TOL * max(np.abs(forcas).max(), tolN):
            break
        antes = forcas
    else:
        it = n_max
    if mudou:
        passos = rodar_seguro()
    final = passos[-1]
    for a in aps:                           # reação do apoio que desliza = a força de atrito (aplicada como carga)
        k = a.no - 1
        if a.estado == "desliza":
            e = _livre(a)
            final.reacoes[k, H[e]] = a.forca[e]
            final.reacoes[k, H[1 - e]] += a.forca[1 - e]
        elif a.estado == "levanta":
            final.reacoes[k, :] = 0.0
    final.atrito = {a.junta: (a.estado, a.mu, a.N, float(np.linalg.norm(a.forca)) if a.estado == "desliza" else
                              float(np.hypot(final.reacoes[k, H[0]], final.reacoes[k, H[1]]))) for a in aps
                    for k in [a.no - 1]}
    return passos, [resumo(aps, it)]


def resumo(aps: list[Apoio], it: int) -> str:
    """Linha para as mensagens: quais apoios deslizaram/levantaram."""
    grupos: dict[str, list] = {}
    for a in aps:
        grupos.setdefault(a.estado, []).append(a.junta)
    partes = [f"{ESTADOS[e]}: {', '.join(map(str, sorted(js)))}" for e, js in grupos.items()]
    return f"Atrito (μ·N, Coulomb) em {len(aps)} apoio(s), {it} iteração(ões) — " + "; ".join(partes)


def linhas_s2k(m, nome_junta) -> list[dict]:
    return [{"Joint": nome_junta(j), "Mu": float(mu)} for j, mu in sorted(getattr(m, "atrito", {}).items())]


def ler_s2k(linhas: list[dict], junta) -> dict:
    out = {}
    for r in linhas or []:
        try:
            out[junta(r["Joint"])] = float(str(r["Mu"]).replace(",", "."))
        except (KeyError, ValueError):
            continue
    return out
