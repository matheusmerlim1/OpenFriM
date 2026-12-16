"""Abrir peça/montagem do SOLIDWORKS sem o SOLIDWORKS: ler_sldprt/ler_sldasm → o dicionário que
nucleo.leitor_sw.aplicar recebe (o mesmo formato do caminho pelo SOLIDWORKS, nucleo.sw_com/sw_montagem)."""
from pathlib import Path, PureWindowsPath

import numpy as np

from .leitor import dados_leitor_sw, ler_sldprt
from .montagem import existe, ler_sldasm


def dados_peca(caminho, progresso=None) -> dict:
    """Peça soldada (.SLDPRT) → dados do leitor_sw; "avisos" = o que não foi lido (corpos não prismáticos…).
    progresso(k, n, etapa): andamento por corpo (barra de progresso da interface)."""
    pc = (lambda k, n: progresso(k, n, f"Lendo {Path(caminho).name}: corpo {k}/{n}")) if progresso else None
    r = ler_sldprt(caminho, progresso=pc)
    d = dados_leitor_sw(r)
    for mb in d["membros"]:
        mb["material"] = mb.get("material") or d["material"]
    d["avisos"] = list(r.get("avisos", []))
    if d.get("curtos"):
        d["avisos"].append(f"{d['curtos']} corpo(s) mais curto(s) que a própria seção (arruela, porca, anel) "
                           "fora do modelo")
    return d


def achar_peca(ref: str, pasta: Path) -> Path | None:
    """Arquivo referenciado pela montagem: o caminho gravado, ou o mesmo nome na pasta da montagem (montagem
    copiada/levada para outra máquina)."""
    if not ref:
        return None
    if existe(ref):
        return Path(ref)
    for q in (pasta / PureWindowsPath(ref).name, pasta / ref):
        if existe(q):
            return q
    return None


def _mover(mb: dict, cadeia: list[dict]) -> dict:
    """Membro com as barras levadas do sistema da peça ao da montagem (componente → submontagens → raiz)."""
    def T(pts):
        P = np.asarray(pts, float).reshape(-1, 3)
        for c in cadeia:
            P = P @ np.asarray(c["rotacao"], float) + np.asarray(c["translacao"], float)
        return P
    barras = [{"a": T(b["a"])[0].tolist(), "b": T(b["b"])[0].tolist(),
               "corte": T(b["corte"]).tolist() if len(b.get("corte") or []) else []} for b in mb["barras"]]
    return dict(mb, barras=barras)


def config_ativa(modelos: dict, comps: list[dict]) -> tuple[str | None, list[str]]:
    """Modelo (configuração) da montagem principal a usar. O COMPINSTANCETREE lista os componentes uma vez por
    configuração da montagem (16/dez: 9 configurações = peças 9 vezes no mesmo lugar). Raiz = modelo de montagem
    que nenhum componente usa; entre as configurações dela: a sem o bit 0x80 nos flags (as outras, nos arquivos
    vistos, têm), depois a de carimbo de modificação maior, depois a primeira. Devolve (id, nomes das configs)."""
    usados = {c["modelo"] for c in comps}
    pais = {c["pai_modelo"] for c in comps}
    raizes = [k for k in modelos if k in pais and k not in usados]
    if not raizes:
        return None, []
    sem80 = [k for k in raizes if not modelos[k]["flags"] & 0x80]
    cand = sem80 if sem80 else raizes
    k = max(cand, key=lambda k: (modelos[k]["carimbo"], -cand.index(k)))
    return k, [modelos[x]["config"] for x in raizes]


def dados_montagem(caminho, progresso=None) -> dict:
    """Montagem (.SLDASM) → dados do leitor_sw com as barras de todas as peças ativas na posição da montagem.
    Peças suprimidas ficam de fora; peça não encontrada vira aviso. Submontagens: segue o modelo (configuração)
    de cada componente e compõe as transformações. progresso(k, n, etapa): andamento (peça a peça e, dentro da
    peça, corpo a corpo) — a barra de progresso da interface (16/dez)."""
    caminho = Path(caminho)
    a = ler_sldasm(caminho)
    comps = a["componentes"]
    raiz, configs = config_ativa(a.get("modelos", {}), comps)
    avisos = [x for x in a["avisos"] if "não encontrada" not in x]
    if len(configs) > 1:
        avisos.append(f"montagem com {len(configs)} configurações; usada '{a['modelos'][raiz]['config']}' "
                      f"(outras: {', '.join(c for c in configs if c != a['modelos'][raiz]['config'])})")
    filhos: dict[str, list] = {}
    for c in comps:
        if not c["suprimido"]:
            filhos.setdefault(c["pai_modelo"], []).append(c)
    membros, cache, faltam, lidos = [], {}, set(), []          # lidos: como sw_montagem.juntar (andaime → ligar)
    pecas = {c["arquivo"] for c in comps if not c["suprimido"] and c["tipo"] == "PART"}
    n_pecas = max(len(pecas), 1)

    def visitar(c, cadeia, prof=0):
        cadeia = [c] + cadeia                              # peça → … → raiz
        if c["tipo"] == "ASSEMBLY":
            for f in filhos.get(c["modelo"], []) if prof < 20 else []:
                visitar(f, cadeia, prof + 1)
            return
        if c["tipo"] != "PART":
            return
        p = achar_peca(c["arquivo"], caminho.parent)
        if p is None:
            faltam.add(c["arquivo"])
            return
        if p not in cache:
            k0 = len(cache)

            def pc(k, n, etapa):                           # a peça k0 de n_pecas, corpo k de n
                if progresso:
                    progresso(int(1000 * (k0 + k / max(n, 1)) / n_pecas), 1000,
                              f"Lendo peças {k0 + 1}/{n_pecas} — {etapa}")
            pc(0, 1, p.name)
            try:
                cache[p] = dados_peca(p, pc)
            except Exception as e:                          # peça ilegível não derruba a montagem
                cache[p] = {"membros": [], "avisos": [f"não lida ({e})"]}
            avisos.extend(f"{p.name}: {x}" for x in cache[p]["avisos"])
        membros.extend(_mover(mb, cadeia) for mb in cache[p]["membros"])
        lidos.append({"nome": p.stem, "membros": len(cache[p]["membros"]), "corpos": 0})

    for c in filhos.get(raiz, []):
        visitar(c, [])
    avisos += [f"peça não encontrada (nem na pasta da montagem): {x}" for x in sorted(faltam)]
    return {"arquivo": str(caminho), "material": "", "corpos": [], "membros": membros, "avisos": avisos,
            "componentes": lidos}


def ler(caminho, progresso=None) -> dict:
    """Peça ou montagem, pela extensão. progresso(k, n, etapa) opcional (barra de progresso)."""
    if str(caminho).lower().endswith(".sldasm"):
        return dados_montagem(caminho, progresso)
    return dados_peca(caminho, progresso)
