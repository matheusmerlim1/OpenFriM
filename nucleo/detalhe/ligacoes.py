"""Detalhes típicos das ligações de contraventamento (folha "Detalhes de ligação").

Os nós onde chega uma barra inclinada (contraventamento, diagonal de treliça, mão francesa) são agrupados por tipo
de ligação — as mesmas seções no plano da ligação, com os mesmos ângulos (±TOL_ANG; a ligação espelhada é a mesma)
— e cada tipo vira um detalhe ("DETALHE C — LIGAÇÃO — TÍPICO n LOCAIS") desenhado NO PLANO do contraventamento: vista
própria "lig:nx,ny,nz" (nucleo/detalhe/projecao.base), círculo em volta do nó, com as cotas, o ângulo, as soldas e
os rótulos automáticos (nucleo/detalhe/detalhe_auto) e uma nota curta de execução. As vistas são editáveis como as
outras (est["vistas"][id]: apagada, pos, escala, título). A folha sai com est["opcoes"]["ligacoes"] = True (botão
"Detalhes de ligação" da aba Detalhamento, que liga/desliga)."""
from __future__ import annotations

import contextlib
import math
import string
from dataclasses import dataclass, field

import numpy as np

from nucleo import idioma as I
from nucleo.detalhe import formatos as F

TOL_ANG = 2.0             # graus: ângulos dentro disso = mesma ligação
MAX_TIPOS = 8
INCLINADA = 0.985         # |componente| máxima da direção para a barra contar como inclinada (~10° dos eixos)
NO_PLANO = 0.1            # |d·n| máximo para a barra estar no plano da ligação
R_MIN, R_MAX = 120.0, 600.0
R_PAPEL = 45.0            # raio do círculo no papel buscado na escolha da escala
PAD_LIG = (45.0, 72.0, 48.0, 20.0)   # (esq, dir, baixo, cima): rótulos, soldas, título em 2 linhas e a nota
NOTA_EXEC = ("Execução: cortar as peças no ângulo indicado e ajustar no eixo do nó;",
             "soldar com filete contínuo (perna no símbolo). Limpar e pintar.")


@dataclass
class Tipo:
    no: int                           # nó representativo (o primeiro)
    nos: list
    normal: tuple
    barras: list                      # barras do nó representativo no plano
    assinatura: list = field(default_factory=list)      # [(seção, ângulo)] ordenado
    variantes: list = field(default_factory=list)       # família (ligacoes_familia): [(nó, barras, nós)]


def _dir(m, f, n) -> np.ndarray:
    b = m.barras[f]
    o = b["j"] if b["i"] == n else b["i"]
    d = np.asarray(m.juntas[o], float) - np.asarray(m.juntas[n], float)
    L = float(np.linalg.norm(d))
    return d / L if L > 1e-6 else d


def _inclinada(d) -> bool:
    return float(np.max(np.abs(d))) < INCLINADA


def _ligacao(m, n, fs):
    """(normal do plano, barras no plano, assinatura) da ligação no nó n, ou None."""
    ds = {f: _dir(m, f, n) for f in fs}
    diag = [f for f in fs if _inclinada(ds[f])]
    if not diag or len(fs) < 2:
        return None
    d = ds[diag[0]]
    outras = sorted((f for f in fs if f != diag[0]), key=lambda f: _inclinada(ds[f]))     # principal primeiro
    for f in outras:
        nv = np.cross(d, ds[f])
        if np.linalg.norm(nv) > 0.1:
            nv /= np.linalg.norm(nv)
            break
    else:
        return None
    k = int(np.argmax(np.abs(nv)))
    nv = nv if nv[k] > 0 else -nv
    plano = [f for f in fs if abs(float(ds[f] @ nv)) < NO_PLANO]
    ref = ds[next((f for f in plano if not _inclinada(ds[f])), plano[0])]
    sig = []
    for f in plano:
        a = math.degrees(math.acos(max(-1.0, min(1.0, abs(float(ds[f] @ ref))))))    # agudo: espelhada = igual
        sig.append((str(m.barras[f].get("secao")), round(a, 1)))
    return tuple(float(x) for x in nv), plano, sorted(sig)


def _igual(a, b) -> bool:
    return len(a) == len(b) and all(s == t and abs(x - y) <= TOL_ANG for (s, x), (t, y) in zip(a, b))


def tipos(m, barras) -> list[Tipo]:
    """Tipos de ligação com barra inclinada entre as barras desenhadas (mais locais primeiro)."""
    por_no: dict = {}
    for f in barras:
        b = m.barras.get(f)
        if b:
            for n in (b["i"], b["j"]):
                por_no.setdefault(n, []).append(f)
    out: list[Tipo] = []
    for n in sorted(por_no, key=str):
        lg = _ligacao(m, n, por_no[n])
        if lg is None:
            continue
        nv, plano, sig = lg
        t = next((t for t in out if _igual(t.assinatura, sig)), None)
        if t is None:
            out.append(Tipo(n, [n], nv, plano, sig))
        else:
            t.nos.append(n)
    from nucleo.detalhe import ligacoes_familia as LF       # iguais a menos do ângulo: um detalhe com tabela
    return LF.juntar(sorted(out, key=lambda t: -len(t.nos)))[:MAX_TIPOS]


def nome_vista(nv) -> str:
    return "lig:" + ",".join(f"{x:.4f}" for x in nv)


def _raio(m, t: Tipo) -> float:
    """Raio do recorte: o nó inteiro — ~2,2× a maior altura de seção que chega nele, e os nós colados (excentricidade)
    com folga — para o nó ocupar a maior parte do círculo."""
    R = _raio_secao(m, t)
    return min(R_MAX, max(R, _raio_colados(m, t, R)))


def _raio_secao(m, t: Tipo) -> float:
    dm = 0.0
    for f in t.barras:
        s = m.secoes.get(m.barras[f].get("secao")) or {}
        with contextlib.suppress(TypeError, ValueError):
            dm = max(dm, float(s.get("t3") or 0.0), float(s.get("t2") or 0.0))
    return max(R_MIN, min(R_MAX, 2.2 * dm if dm > 0 else R_MAX))


def _raio_colados(m, t: Tipo, R: float) -> float:
    """O raio que pega os nós colados ao nó do tipo t (a menos de R/2 dele): 1,3× a distância deles."""
    c = np.asarray(m.juntas[t.no], float)
    ds = [float(np.linalg.norm(np.asarray(m.juntas[n], float) - c)) for f in t.barras
          for n in (m.barras[f]["i"], m.barras[f]["j"])]
    return max([0.0] + [1.3 * d for d in ds if 1e-6 < d < 0.5 * R])


def _recorte(m, g3d, t: Tipo, R: float) -> tuple:
    """(barras do nó, nome da vista, centro, geometria aparada) do recorte de raio R em volta do nó do tipo t."""
    from nucleo.detalhe import ampliado as AM, aparar as AP, projecao as P
    c3 = np.asarray(m.juntas[t.no], float)
    perto = [f for f, a, b in zip(g3d.barras, g3d.xi, g3d.xj) if _dist(c3, a, b) < 0.35 * R]   # só as do nó
    nome = nome_vista(t.normal)
    g_no = P.parte(m, g3d, perto)
    proj = P.projetar(g_no, nome)
    cx, cy = _centrar(AM.recorte(proj, P.ponto_vista(nome, c3), R), P.ponto_vista(nome, c3), R)
    return perto, nome, cx, cy, AP.aparar(AM.recorte(proj, (cx, cy), R), g_no)


def _raio_topo(m, t: Tipo, v) -> float | None:
    """30/dez (galpão, detalhe E: a seta dos "Itens 8, 10" — U 100 de topo, 10 mm no papel a 1:10, com o topo do
    montante e as vigas chegando nele — sem lugar a 3 mm de nó e canto): peça vista de topo SEM ponto do contorno
    a PERTO mm de nó e canto → a escala seguinte com o círculo do mesmo tamanho no papel (a peça 2× maior), se o
    raio menor ainda pega o nó inteiro (R_MIN e os nós colados)."""
    from nucleo.detalhe import chamada_livre as CL, detalhe_lugar as DL
    E = np.asarray(v.geo.eixos, float).reshape(-1, 2, 2)
    topo = [f for f, e in zip(v.geo.barras, E) if float(np.hypot(*(e[1] - e[0]))) < 1e-6]
    es = [e for e in F.ESCALAS if e < v.escala]
    if not topo or not es:
        return None
    K = CL.cantos(v)
    rp = float(v.circulo) / v.escala

    def sem_lugar(f):
        P = CL.casco(v, f)
        H = np.asarray([tuple(n) for n in CL.nos(v) if not CL.dentro(n, P, 0.0)] + [tuple(k) for k in K],
                       float).reshape(-1, 2)
        return len(H) and all(np.hypot(*(H - p).T).min() < CL.PERTO for p, _d in DL._pontos_barra(v, f, rp))
    if not any(sem_lugar(f) for f in topo):
        return None
    R2 = float(v.circulo) * es[-1] / v.escala                   # o mesmo círculo no papel: o empacotamento não muda
    return R2 if R2 >= max(R_MIN, _raio_colados(m, t, _raio_secao(m, t))) else None


def _letras(est, pular=()) -> list[str]:
    usadas = {str(c.get("numero")) for c in est.get("chamadas") or ()} | set(pular)
    return [c for c in string.ascii_uppercase[2:] + string.ascii_uppercase[:2] if c not in usadas]


def titulo(letra: str, n: int) -> str:
    locais = I.t("LOCAIS") if n > 1 else I.t("LOCAL")
    return f"{I.t('DETALHE')} {letra} — {I.t('LIGAÇÃO')} — {I.t('TÍPICO')} {n} {locais}"     # padrão dos títulos


def vistas(m, g3d, est, pular=()) -> list:
    """Vistas de detalhe (folha.Vista com circulo, sem lugar ainda) de cada tipo de ligação."""
    from nucleo.detalhe.folha import Vista
    out = []
    ts = tipos(m, list(g3d.barras))
    for k, (t, letra) in enumerate(zip(ts, _letras(est, pular))):
        R = _raio(m, t)
        perto, nome, cx, cy, geo = _recorte(m, g3d, t, R)
        esc = next((e for e in F.ESCALAS if R / e <= R_PAPEL), F.ESCALAS[-1])
        v = Vista(nome, titulo(letra, len(t.nos)), geo, float(esc), (0.0, 0.0), cx, cy, id=f"lig:{k + 1}")
        v.circulo = R
        R2 = _raio_topo(m, t, v)
        if R2:                                                # peça de topo sem lugar para a seta: 1 escala acima
            R, esc = R2, next(e for e in F.ESCALAS if R2 / e <= R_PAPEL)
            perto, nome, cx, cy, geo = _recorte(m, g3d, t, R)
            v = Vista(nome, titulo(letra, len(t.nos)), geo, float(esc), (0.0, 0.0), cx, cy, id=f"lig:{k + 1}")
            v.circulo, v.escala_max = R, float(esc)           # o empacotamento não a reduz (nucleo/detalhe/empacotar)
        v.pad = _pad(m, perto)
        from nucleo.detalhe.rotulos_esq import precisa
        v.rot_esq = precisa(geo, (cx, cy), R)                # rótulos também à esquerda: o espaço deles
        if v.rot_esq:
            v.pad = (max(v.pad[0], v.pad[1]),) + tuple(v.pad[1:])
        v.variantes, v.normal_lig = t.variantes, t.normal
        if t.variantes:                                       # tabela das variantes embaixo da nota
            from nucleo.detalhe import ligacoes_familia as LF
            v.pad = (v.pad[0], v.pad[1], v.pad[2] + LF.altura_tabela(m, t), v.pad[3])
        out.append(v)
    return out


def _pad(m, barras) -> tuple:
    """PAD_LIG com a direita do tamanho dos rótulos ("Item N: <tipo do perfil> <perfil>", ~2,5 mm de texto)."""
    n = max([len(str(m.barras[f].get("secao") or "")) for f in barras] + [0])
    return (PAD_LIG[0], max(PAD_LIG[1], 14.0 + 1.6 * (32 + n)), PAD_LIG[2], PAD_LIG[3])


def _centrar(geo, no, R: float) -> tuple[float, float]:
    """Centro do recorte no meio do que aparece (o nó não fica encostado na borda com meio círculo vazio), com o
    nó a no máximo 0,45 R do centro."""
    pts = np.asarray(geo.eixos, float).reshape(-1, 2)
    if not len(pts):
        return no
    c = (pts.min(axis=0) + pts.max(axis=0)) / 2
    d = c - np.asarray(no, float)
    n = float(np.hypot(*d))
    if n > 0.45 * R:
        d *= 0.45 * R / n
    return float(no[0] + d[0]), float(no[1] + d[1])


def _dist(p, a, b) -> float:
    ab = b - a
    t = float(np.clip((p - a) @ ab / max(float(ab @ ab), 1e-9), 0.0, 1.0))
    return float(np.linalg.norm(p - (a + t * ab)))


def nota(v) -> dict:
    """Nota de execução embaixo do título do detalhe (anotação "dtxt" de nucleo/detalhe/detalhe_auto)."""
    rp = float(v.circulo) / v.escala
    return {"id": f"{v.id}:exec", "tipo": "dtxt", "texto": "\n".join(I.t(t) for t in NOTA_EXEC),
            "pos": (0.0, -rp - 36.0), "lado": 0.0}


def vistas_desenho(m, g3d, est, pular=()) -> list:
    """Vistas dos detalhes típicos de ligação (as não apagadas); lugar e escala final: nucleo/detalhe/empacotar."""
    if not (est.get("opcoes") or {}).get("ligacoes"):
        return []
    ed = est.get("vistas") or {}
    return [v for v in vistas(m, g3d, est, pular) if not (ed.get(v.id) or {}).get("apagada")]


def letras_corte(vs: list, bases: list, est) -> None:
    """Letra única do CORTE de cada detalhe de base (v.letra_corte), fora das letras dos detalhes e das chamadas do
    usuário (29/dez: dois "CORTE A-A" na mesma folha, do detalhe A e do detalhe C)."""
    dets = [str(v.titulo).split()[1] for v in vs if len(str(v.titulo).split()) > 1]
    livres = iter(_letras(est, dets))
    for v in bases:
        v.letra_corte = next(livres, "Z")


def seguintes(m, fo, folhas, est, geos, lista=None) -> list:
    """Folhas "Detalhes" que entram logo depois de fo (folha.gerar): os detalhes que não couberam nela e (depois
    das vistas ortogonais, 1× no desenho) os detalhes típicos de treliça, base e ligação — todos numa fila única,
    empacotados pela área real de cada um (nucleo/detalhe/empacotar)."""
    from nucleo.detalhe import empacotar as EP
    from nucleo.detalhe.folha import Folha
    vs = list(fo.extras.pop("detalhes_fora", None) or [])
    if fo.tipo in ("vistas", "unica") and not any(f.extras.get("tipicos") for f in folhas) and \
            (est.get("opcoes") or {}).get("ligacoes"):
        from nucleo.detalhe import bases as BA, trelicas as TR
        fo.extras["tipicos"] = True
        tre = TR.vistas_desenho(fo, m, geos.g3d_inteiro, est, lista)            # elevação de cada tipo de treliça
        usadas = [v.titulo.split()[1] for v in tre]
        bas = BA.vistas_desenho(fo, m, geos.g3d_inteiro, est, usadas)
        usadas += [v.titulo.split()[1] for v in bas]
        ligs = vistas_desenho(m, geos.g3d_inteiro, est, usadas)
        from nucleo.detalhe import ligacoes_familia as LF
        LF.marcas(m, fo, ligs, est)                            # D1, D2… das famílias na vista mãe
        vs += tre + bas + ligs
        letras_corte(vs, bas, est)

    def nova(k):
        return Folha(0, fo.formato, "detalhes", id=f"{fo.id}.D" + (str(k + 1) if k else ""), modelo=fo.modelo)
    return EP.folhas(fo, vs, m, lista, est, nova)
