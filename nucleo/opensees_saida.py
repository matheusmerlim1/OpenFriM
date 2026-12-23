"""Saída BINÁRIA do OpenSees na 1ª e 2ª ordem elástica (18/dez, rodada 6 de tempo).

Antes, o procedimento Tcl "gravar" escrevia cada nó e cada barra com puts (3 comandos Tcl por nó; ~0,6 s por
combinação num andaime de 17 mil barras) e o Python relia o texto linha a linha (~0,22 s por combinação). Agora três
recorders binários (deslocamentos, reações, esforços locais) gravam os doubles direto, e o Python os lê com numpy.

Os recorders gravam a cada passo CONVERGIDO (commit do domínio) — o mesmo momento em que o script chamava "gravar"
(1ª ordem: depois do analyze; 2ª ordem: depois de cada incremento que convergiu). A reação vem calculada pelo próprio
recorder (como o comando "reactions").

O texto antigo saía com 20 casas decimais fixas ("%.20f") e o fator com "%f": para os resultados ficarem IGUAIS, bit a
bit, aos de antes, os valores com |v| < 1e-3 (onde 20 casas têm menos de 17 algarismos significativos) passam pela
mesma formatação; os demais já voltavam exatos do texto (testes/test_opensees_saida.py)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

EXT = (".d", ".r", ".e")          # deslocamentos, reações, esforços — acrescentados ao nome da saída (.out)
ANALISES = ("1a", "2a")


def recorders(arq: str, tem_barras: bool) -> list[str]:
    """Linhas Tcl dos recorders (depois de set NOS / set ELS). arq = nome da saída (.out) com barras '/'."""
    o = [f'recorder Node -binary "{arq}.d" -time -node {{*}}$NOS -dof 1 2 3 4 5 6 disp',
         f'recorder Node -binary "{arq}.r" -time -node {{*}}$NOS -dof 1 2 3 4 5 6 reaction']
    if tem_barras:
        o.append(f'recorder Element -binary "{arq}.e" -time -ele {{*}}$ELS localForce')
    return o


def arquivos(saida: Path) -> list[Path]:
    return [Path(str(saida) + e) for e in EXT]


def tem(saida: Path) -> bool:
    """A saída binária existe e tem ao menos um passo gravado."""
    d = Path(str(saida) + ".d")
    return d.exists() and d.stat().st_size > 8


def apagar(saida: Path):
    for a in arquivos(saida):
        a.unlink(missing_ok=True)


def _blocos(arq: Path, por_linha: int) -> np.ndarray:
    """(passos, 1 + por_linha) do arquivo binário: cada passo = doubles + '\\n' (BinaryFileStream do OpenSees)."""
    b = np.fromfile(arq, dtype=np.uint8)
    tam = 8 * (1 + por_linha) + 1
    if len(b) % tam or (len(b) and not (b[tam - 1::tam] == 10).all()):
        raise RuntimeError(f"OpenSees: saída binária inesperada ({arq.name}: {len(b)} bytes, passo de {tam})")
    return np.ascontiguousarray(b.reshape(-1, tam)[:, :-1]).view("<f8")


_E20 = 1e20                       # exato em double (2^20 · 5^20)
_LIM = 2.0 ** 53 / _E20           # abaixo disto, round(v·1e20) é inteiro exato em double
_SPLIT = 134217729.0              # 2^27 + 1 (divisão de Veltkamp)
_C = _SPLIT * _E20
_E20_H = _C - (_C - _E20)
_E20_L = _E20 - _E20_H


def _vezes_e20(a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """a·1e20 = p + err EXATO (TwoProduct de Dekker, sem fma)."""
    p = a * _E20
    c = _SPLIT * a
    ah = c - (c - a)
    al = a - ah
    return p, ((ah * _E20_H - p) + ah * _E20_L + al * _E20_H) + al * _E20_L


def _vinte_casas(x: np.ndarray) -> np.ndarray:
    """float("%.20f" % v) de cada v (|v| < 1e-4), vetorizado: N = v·10^20 arredondado (metade → par) é inteiro exato
    em double e N / 1e20 é a divisão correta (1e20 é exato). Empate ou fora da faixa → a formatação de texto."""
    p, err = _vezes_e20(x)
    r = np.rint(p)
    d = (p - r) + err                 # p − r é exato (|p| < 2^53)
    n = np.where(d > 0.5, r + 1.0, np.where(d < -0.5, r - 1.0, r))   # (r + 0 trocaria -0.0 por +0.0)
    out = n / _E20
    duvida = np.flatnonzero((np.abs(d) == 0.5) | ~(np.abs(x) < _LIM))
    if len(duvida):
        out[duvida] = [float("%.20f" % v) for v in x[duvida].tolist()]
    return out


def como_texto(a: np.ndarray) -> np.ndarray:
    """O valor que o texto antigo ("%.20f") dava: |v| ≥ 1e-4 tem ≥ 17 algarismos significativos em 20 casas (volta
    exato); abaixo, o arredondamento a 20 casas (_vinte_casas)."""
    k = np.flatnonzero(np.abs(a) < 1e-4)
    if len(k):
        a = a.copy()
        v = a.ravel()
        v[k] = _vinte_casas(v[k])
    return a


def pares_vinculo(mod) -> list[tuple[int, int, tuple]]:
    """(retido, vinculado, gdl) do equalDOF de cada link nulo, com o nó APOIADO como retido: o OpenSees
    (constraints Transformation) não aceita apoio no GDL vinculado."""
    restr = {n.id: any(n.restricao) for n in mod.nos}
    return [(c, a, gdl) if restr.get(c) and not restr.get(a) else (a, c, gdl)
            for a, c, gdl in getattr(mod, "vinculos", None) or []]


def transferir_vinculos(rea: np.ndarray, mod) -> np.ndarray:
    """Reação do apoio com link nulo (23/dez): o comando/recorder "reaction" do OpenSees soma só as barras ligadas ao
    próprio nó; a força que chega pelo equalDOF fica no nó VINCULADO (reação dele = força do vínculo). Sem passar
    para o apoio, o andaime com pino no pé somava 0,9 kN de reação para 4,8 kN de carga (SAP2000 4,8). Aqui a parte
    dos GDL vinculados vai para o nó retido, em cadeia até o apoio. rea (n_nos, 6) é alterada e devolvida."""
    pares = pares_vinculo(mod)
    if not pares:
        return rea
    idx = {n.id: k for k, n in enumerate(mod.nos)}
    pai = {c: (a, gdl) for a, c, gdl in pares}
    for _, c, _ in pares:
        k, no, vistos = idx[c], c, set()
        while no in pai and no not in vistos:          # sobe até o nó que não é vinculado a nenhum outro
            vistos.add(no)
            a, gdl = pai[no]
            g = [i for i, v in enumerate(gdl) if v]
            rea[idx[a], g] += rea[k, g]
            rea[k, g] = 0.0
            k, no = idx[a], a
    return rea


def ler(saida: Path, mod, tipo: str) -> list:
    """list[Resultados] (um por passo gravado) — o mesmo que opensees._ler daria com o texto antigo."""
    from .modelo import Resultados
    from .opensees_cisalhamento import acoplados, juntar
    n, m = len(mod.nos), len(mod.barras)
    acop = acoplados(mod, tipo)                      # U: + elementos de flexão no centro de cisalhamento
    me = m + len(acop)
    d = _blocos(Path(str(saida) + ".d"), 6 * n)
    r = _blocos(Path(str(saida) + ".r"), 6 * n)
    e = _blocos(Path(str(saida) + ".e"), 12 * me) if m else np.zeros((len(d), 1))
    if not (len(d) == len(r) == len(e)):
        raise RuntimeError("OpenSees: saída binária com nº de passos diferente entre os arquivos")
    livres = np.array([not any(no.restricao) for no in mod.nos], bool)
    res = []
    for k in range(len(d)):
        rea = transferir_vinculos(r[k, 1:].reshape(n, 6).copy(), mod)
        rea[livres] = 0.0
        rea = como_texto(rea)
        res.append(Resultados(tipo=tipo, fator_carga=float("%f" % d[k, 0]), desloc=como_texto(d[k, 1:].reshape(n, 6)),
                              reacoes=rea,
                              esforcos=juntar(como_texto(e[k, 1:].reshape(me, 12)), mod, acop) if m else
                              np.zeros((0, 12))))
    return res
