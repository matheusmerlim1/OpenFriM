"""Mecanismo sem carga no solver interno (24/dez): um GDL livre que só se move como corpo rígido — o caso típico é
o pilar com a torção livre nas duas pontas, ou um nó de barras todas rotuladas — deixa K[livre, livre] singular
("Singular matrix"), mas o SAP2000 resolve o modelo quando nenhuma carga empurra esse movimento.

Aqui, quando a fatoração falha (ou sai com pivô ~0, que só dá ruído no deslocamento), as colunas de pivô ~0 da LU
(cada uma é um GDL do mecanismo) ganham uma mola com a rigidez da própria diagonal e a matriz é fatorada de novo. Em
cada solução a força nessas molas é conferida: sem carga no mecanismo ela é ~0 e o resultado é o mesmo do SAP2000
(as molas não recebem nada); com carga no mecanismo o erro "Singular matrix" sobe como antes. Modelos que já
fatoravam não passam por aqui (resultado idêntico)."""
from __future__ import annotations

import numpy as np

TOL_PIVO = 1e-14            # |U_ii| / |A_ii| abaixo disto: coluna dependente das anteriores (pivô de arredondamento).
# Mecanismo de verdade: 0 ou 1e-18 a 2e-16 (barra inclinada com a torção livre). Era 1e-11: o joint offset de 1,2 mm
# (trecho rígido 30× a maior barra) dá pivô legítimo de 8e-12 × a diagonal (a barra ao lado do trecho rígido) — virava
# "mecanismo" falso com aviso na 1ª ordem e a flambagem perdia o 1º modo (24/dez, test_erro_flambagem_mecanismo)
TOL_FORCA = 1e-6            # força nas molas do mecanismo / maior carga: acima disto a carga empurra o mecanismo
EPS_ESPARSA = 1e-15         # regularização só para localizar os pivôs ~0 na LU esparsa (< TOL_PIVO; fora da solução)
NOMES_GDL = ("UX", "UZ", "UY", "RX", "RZ", "RY")   # GDL da malha (X, Z, −Y) com os nomes do modelo (X, Y, Z)


def _diag(A) -> np.ndarray:
    return np.abs(np.asarray(A.diagonal(), float))


def pivos_pequenos(lu: np.ndarray, A) -> np.ndarray:
    """Colunas de A com pivô ~0 na LU densa (dgetrf: a coluna k de U é a coluna k de A; só as linhas trocam)."""
    d = _diag(A)
    return np.flatnonzero(np.abs(np.diag(lu)) <= TOL_PIVO * np.maximum(d, 1e-300))


def gdl_mecanismo(A) -> np.ndarray:
    """Índices (em A) dos GDL de mecanismo: as colunas de pivô ~0 da LU."""
    if not hasattr(A, "tocsc"):
        from scipy.linalg.lapack import dgetrf
        lu, _, _ = dgetrf(np.asarray(A, float))
        return pivos_pequenos(lu, A)
    from scipy.sparse import diags
    from .superlu_dono import splu
    d = _diag(A)
    try:
        lu = splu((A + diags(EPS_ESPARSA * np.maximum(d, 1.0))).tocsc())
    except RuntimeError:
        return np.zeros(0, int)
    u = np.abs(lu.U.diagonal())
    col = np.asarray(lu.perm_c)                 # A[perm_r][:, perm_c] = L·U: U[k, k] é da coluna perm_c[k] de A
    return np.sort(col[u <= TOL_PIVO * np.maximum(d[col], 1e-300)])


def com_molas(A, idx: np.ndarray, k: np.ndarray):
    if hasattr(A, "tocsc"):
        from scipy.sparse import coo_matrix
        return (A + coo_matrix((k, (idx, idx)), shape=A.shape)).tocsc()
    B = np.array(A, float, copy=True)
    B[idx, idx] += k
    return B


def _confere(A, x, b) -> bool:
    """A·x ≈ b (resíduo ≤ 1e-6 × |b|) e x finito: a solução sem molas vale (matriz mal condicionada, não singular)."""
    x = np.asarray(x)
    if not np.all(np.isfinite(x)):
        return False
    r = np.asarray(A @ x) - np.asarray(b)
    return float(np.abs(r).max(initial=0.0)) <= 1e-6 * max(float(np.abs(b).max(initial=0.0)), 1e-300)


def travado(A, fatorar_fn, reserva=None):
    """Função b → x de A·x = b com os GDL do mecanismo travados por mola (fatorar_fn: A → resolve). Sem mecanismo
    a localizar → numpy.linalg.LinAlgError("Singular matrix"); com carga no mecanismo: reserva = a solução sem molas
    (fatoração que passou só por arredondamento) ou, sem ela, a solução com as molas e os GDL empurrados em
    .empurrados (erros-22, como o SAP2000). A função devolvida tem .travados (índices em A)."""
    idx = np.zeros(0, int)
    B = A
    for _ in range(4):                          # uma passada costuma achar todos; as seguintes só conferem
        novos = np.setdiff1d(gdl_mecanismo(B), idx)
        if not novos.size:
            break
        idx = np.union1d(idx, novos)
        d = _diag(A)
        k = np.where(d[idx] > 0, d[idx], max(float(d.max(initial=0.0)), 1.0))
        B = com_molas(A, idx, k)
    if not idx.size:
        raise np.linalg.LinAlgError("Singular matrix")
    base = fatorar_fn(B)

    def resolve(b):
        x = base(b)
        f = k.reshape((-1,) + (1,) * (np.ndim(x) - 1)) * np.asarray(x)[idx]
        fl = np.abs(f).reshape(len(idx), -1).max(axis=1)
        empurra = fl > TOL_FORCA * max(float(np.abs(b).max(initial=0.0)), 1e-300)
        if empurra.any() and reserva is not None:               # a carga empurra o "mecanismo": era só mal
            xr = reserva(b)                                     # condicionado? — a solução de antes, se ela
            if _confere(A, xr, b):                              # resolve o sistema (erros-22: sem conferir, o
                return xr                                       # mecanismo com carga saía com ruído ~1e15)
        # mecanismo exato com carga (erros-22): como o SAP2000 ("THE STRUCTURE IS UNSTABLE OR ILL-CONDITIONED"), a
        # parcela da carga que empurra o mecanismo fica na mola (não entra nos esforços) e o resto sai igual; o GDL
        # vai para resolve.empurrados (aviso). Antes: LinAlgError("Singular matrix") até a tela do usuário.
        resolve.empurrados = idx[empurra].tolist()
        return x
    resolve.travados = idx
    resolve.empurrados = []
    return resolve


def _lista(gdl_malha: list[int], nome_no) -> str:
    """"3 RX; nó interno 8 UZ; …" — separados por "; " (erros-23): o tradutor traduz cada pedaço ("nó interno {}"
    → "internal joint {}"); com ", " o nó interno ficava em português no meio da frase en/es."""
    gdl = [f"{nome_no(i // 6 + 1)} {NOMES_GDL[i % 6]}" for i in sorted(set(gdl_malha))]
    return "; ".join(gdl[:8]) + (f"; … (+{len(gdl) - 8})" if len(gdl) > 8 else "")


def aviso(travados_malha: list[int], nome_no) -> list[str]:
    """[texto] dos GDL travados (índices globais da malha: 6·(nó − 1) + g); nome_no(nó da malha) → nome."""
    if not travados_malha:
        return []
    lista = _lista(travados_malha, nome_no)
    return [f"Mecanismo sem carga travado pelo programa (nó e GDL: {lista}): o GDL só se move como corpo "
            "rígido (ex.: barra com a torção livre nas duas pontas). Nenhuma carga o empurra, então os resultados "
            "são os do SAP2000; para tirar o aviso, prenda esse GDL num apoio."]


def aviso_empurrado(gdl_malha: list[int], nome_no) -> list[str]:
    """[texto] dos GDL sem rigidez (mecanismo) que recebem carga — erros-22, como o aviso do SAP2000."""
    if not gdl_malha:
        return []
    lista = _lista(gdl_malha, nome_no)
    return [f"Estrutura instável: a carga empurra um mecanismo (nó e GDL: {lista}) — o GDL não tem rigidez. Como no "
            "SAP2000 (\"THE STRUCTURE IS UNSTABLE OR ILL-CONDITIONED\"), essa parcela da carga não entra nos "
            "esforços nem nas reações e o deslocamento desse GDL não vale (o SAP2000 mostra ~1e18). Prenda o GDL "
            "num apoio ou tire a liberação."]
