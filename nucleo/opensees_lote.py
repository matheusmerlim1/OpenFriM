"""Várias combinações de 1ª ordem num processo só do OpenSees (17/dez, rodada 2 de tempo).

Cada combinação abria um OpenSees.exe que relia a malha inteira (~0,25 s num andaime de 30 mil elementos) e o
Python gerava o script inteiro (~0,3 s) a partir do Modelo completo copiado (~0,15 s). Combinações com a mesma
malha (mesmo molde, nucleo.sap.malha_leve) e os mesmos apoios com recalque têm a MESMA parte do modelo no script:
aqui ela é escrita uma vez e cada combinação acrescenta só o seu padrão de cargas (gerado direto dos arrays da
malha leve, com a mesma formatação de opensees.tcl) e a análise; entre uma e outra, "remove loadPattern",
"reset" (domínio ao estado inicial) e "setTime 0.0". A análise (numeração RCM, sistema UmfPack) é declarada uma vez
e serve a todas: o domínio é o mesmo, a rigidez é montada e fatorada de novo em cada "analyze" (algorithm Linear) —
antes um "wipeAnalysis" por combinação refazia também a numeração e a análise simbólica (~0,25 s por combinação no
andaime de 17 mil barras; 18/dez, rodada 6). A saída de cada combinação sai IGUAL, byte a byte, à de um processo só para ela (testes/test_opensees_lote.py).

Qualquer coisa fora do normal num grupo (processo com erro, saída faltando, "analyze failed" no trecho de uma
combinação, padrão que não bate com o do script completo) → essas combinações rodam sozinhas, como antes, e o erro
(se houver) é o mesmo de antes."""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from . import opensees as O, opensees_saida as OS, temperatura_barra as TB

MARCA = "OPENFRIM_COMBINACAO"


def padrao(ids_nos, restr: np.ndarray, F: np.ndarray, pres: np.ndarray, ids_el, w: np.ndarray,
           temp: np.ndarray, aux: list | None = None) -> list[str]:
    """Linhas do padrão de cargas de opensees.tcl (timeSeries … "}") a partir dos arrays da combinação (F já com
    as forças nodais equivalentes da carga linear, leve_padrao; aux = linhas dos nós auxiliares das molas)."""
    num = O._num                                    # repr(float): com os floats de tolist(), repr direto (o mesmo)
    o = ["timeSeries Linear 1", "pattern Plain 1 1 {"]
    nz = np.flatnonzero((F != 0).any(axis=1))
    for k, v in zip(nz.tolist(), F[nz].tolist()):
        o.append(f"  load {ids_nos[k]} " + " ".join(map(repr, v)))
    o += aux or []
    for k in np.flatnonzero((restr & (pres != 0)).any(axis=1)):
        for g in range(6):
            if restr[k, g] and pres[k, g]:
                o.append(f"  sp {ids_nos[k]} {g + 1} {num(pres[k, g])}")
    nz = np.flatnonzero((w != 0).any(axis=1))
    for e, (wx, wy, wz) in zip(nz.tolist(), w[nz].tolist()):
        o.append(f"  eleLoad -ele {ids_el[e]} -type -beamUniform {wy!r} {wz!r} {wx!r}")
    o.append("}")
    return o


def partes(txt: str) -> tuple[list, list, list]:
    """Script de opensees.tcl → (modelo, padrão, análise) em linhas."""
    L = txt.splitlines()
    i = L.index("timeSeries Linear 1")
    j = L.index("}", i)
    return L[:i], L[i:j + 1], L[j + 1:]


def chave(leve) -> tuple:
    """Mesma chave = mesma parte do modelo no script: o molde (geometria) e os GDL com recalque (linhas fix)."""
    restr = leve.restricoes()
    return id(leve.molde), (restr & (leve.pres != 0)).tobytes()


def _script(grupo: list, saidas: list[str], base: tuple, nos_aux: dict | None = None) -> str:
    """Script de várias combinações: modelo uma vez; por combinação, padrão + análise (saída própria)."""
    modelo, _, analise, nome_saida = base
    o = list(modelo)
    for k, (leve, sai) in enumerate(zip(grupo, saidas)):
        o.append(f'puts stderr "{MARCA} {k}"')
        o += leve_padrao(leve, nos_aux)
        resto = [x.replace(f'"{nome_saida}.', f'"{sai}.') for x in analise]   # recorders binários próprios
        if k:                                       # as listas e a análise já existem
            resto = [x for x in resto if not x.startswith(("set NOS ", "set ELS ", "set FIB "))]
            i, j = resto.index("system UmfPack"), resto.index("analysis Static")
            del resto[i:j + 1]
        # "remove recorders" (fim de opensees.tcl) fecha os arquivos ANTES do reset
        o += resto + ["remove loadPattern 1", "remove timeSeries 1", "reset", "setTime 0.0"]
    return "\n".join(o) + "\n"


def leve_padrao(leve, nos_aux: dict | None = None) -> list[str]:
    """Padrão de cargas da malha leve (com a parte Δw da carga linear nos nós, como opensees.tcl). nos_aux = os nós
    auxiliares das molas de ponta do script (opensees.tcl(info=…)): a parte dessas pontas vai neles (erros-17)."""
    geo = leve.geometria()
    F = leve.F
    paux: dict = {}
    if leve.dw.any():
        from .carga_linear import nodais_equivalentes
        F = F + nodais_equivalentes(geo, leve.dw, aux=paux)[0]
    if TB.ativa(leve.temp):                          # deformação imposta: forças equivalentes (erros-16)
        from .temperatura_barra import nodais_equivalentes as _temp_eq
        F = F + _temp_eq(geo, leve.temp, aux=paux)[0]
    if paux and nos_aux is None:                    # sem o script: os nós que opensees.tcl dá
        inf: dict = {}
        O.tcl(geo, "1a", Path("x.out"), info=inf)
        nos_aux = inf["aux"]
    from .opensees_rotula import correcao           # carga uniforme em barra rotulada com cortante (como tcl)
    cr = correcao(geo, leve.w)
    if cr is not None:
        F = F + cr[0]
    return padrao([n.id for n in geo.nos], leve.restricoes(), F, leve.pres, [b.id for b in geo.barras],
                  leve.w, leve.temp, O.linhas_aux(paux, nos_aux) if paux else [])


def _ler_leve(arq: Path, leve) -> list:
    """Resultados da combinação + o engaste da parte Δw da carga linear (nucleo.carga_linear)."""
    res = O._ler(arq, leve.geometria(), O.TIPO["1a"])
    if leve.dw.any():
        from .carga_linear import corrigir_esforcos, nodais_equivalentes
        corrigir_esforcos(res, nodais_equivalentes(leve.geometria(), leve.dw)[1])
    if TB.ativa(leve.temp):                          # + engaste da deformação imposta (erros-16, 47)
        from .carga_linear import corrigir_esforcos
        from .temperatura_barra import nodais_equivalentes as _temp_eq
        corrigir_esforcos(res, _temp_eq(leve.geometria(), leve.temp, aux={})[1])
    from .opensees_rotula import correcao
    cr = correcao(leve.geometria(), leve.w)
    if cr is not None:
        from .carga_linear import corrigir_esforcos
        corrigir_esforcos(res, cr[1])
    return res


def rodar_grupo(grupo: list, nomes: list[str], pasta: Path, secoes_sap: dict | None,
                timeout: float = 3600) -> list:
    """[(passos, log) ou None] por combinação do grupo (None = rodar sozinha). grupo = malhas leves com a mesma
    chave(); nomes = nomes seguros dos arquivos (Projeto._seguro)."""
    pasta.mkdir(parents=True, exist_ok=True)
    info: dict = {}
    ref = O.tcl(grupo[0].modelo(), "1a", Path(f"{nomes[0]} - 1a.out"), secoes_sap, info=info)
    modelo, pad, analise = partes(ref)
    if leve_padrao(grupo[0], info["aux"]) != pad:   # garantia: o padrão dos arrays é o do script completo
        return [None] * len(grupo)
    saidas = [f"{n} - 1a.out" for n in nomes]
    for sai in saidas:                              # resto de uma rodada interrompida não passa por resultado
        OS.apagar(pasta / sai)
    script = pasta / f"{nomes[0]} - 1a - lote.tcl"
    script.write_text(_script(grupo, saidas, (modelo, pad, analise, saidas[0]), info["aux"]), encoding="utf-8")
    try:
        p = subprocess.run([str(O.OPENSEES), script.name], cwd=pasta, capture_output=True, text=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return [None] * len(grupo)
    texto = p.stdout + p.stderr
    trechos = texto.split(MARCA)
    out = []
    for k, (leve, sai) in enumerate(zip(grupo, saidas)):
        arq = pasta / sai
        seg = trechos[k + 1] if k + 1 < len(trechos) else ""
        if p.returncode or "analyze failed" in seg or not O._tem_passo(arq):
            OS.apagar(arq)
            out.append(None)
            continue
        log = trechos[0] + MARCA + seg
        (pasta / f"{nomes[k]} - 1a.log").write_text(log, encoding="utf-8", errors="replace")
        out.append((_ler_leve(arq, leve), log))
        OS.apagar(arq)
    script.unlink(missing_ok=True)
    return out


def _elegivel(proj, c: str):
    """Malha leve da combinação se ela pode ir em lote: malha leve, sem apoio com atrito (iterado por fora do motor
    com modelos próprios desde a 1ª rodada); senão None. Cabos e cintas vão: a 1ª rodada da iteração é a da malha."""
    from . import atrito as AT
    from .sap.malha_leve import MalhaLeve
    try:
        leve, mapa = proj._entrada(c)
    except Exception:  # noqa: BLE001 — o erro volta pela rodada sozinha
        return None
    sem = not AT.apoios(proj.sap, mapa) and not mapa.get("molas") \
        and not mapa.get("molas_chao")                            # atrito / molas: rodada própria
    return leve if isinstance(leve, MalhaLeve) and sem else None


def rodar_projeto(proj, combos: list[str], progresso=None) -> dict:
    """1ª ordem no OpenSees das combinações elegíveis, em grupos (mesma chave) divididos entre os trabalhadores
    (1/6 da RAM livre); cada resultado entra em Projeto.rodar(pronto=…) (cabos/cintas frouxos rodam lá, no motor).
    Devolve combo → Rodada ou exceção; as que o lote não rodou ficam para Projeto.rodar.

    Em fluxo (18/dez, rodada 6): o OpenSees de um pedaço (tam combinações da mesma chave) começa assim que as malhas
    dele ficam prontas, enquanto as das outras combinações ainda são montadas (montar_mastan de outro molde, ~2 s no
    andaime de 17 mil barras); Projeto.rodar(pronto=…) só depois de todas montadas (mexe nas malhas guardadas).
    Os pedaços são os mesmos de antes (por chave, na ordem, de tam em tam)."""
    import math
    import sys
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from . import paralelo as PA
    if len(combos) < 2 or len({proj._seguro(c) for c in combos}) < len(combos):
        return {}
    pasta = proj.pasta_calculo
    feitos: dict = {}
    montadas = threading.Event()
    leves: dict = {}

    def um(cs):
        res = rodar_grupo([leves[c] for c in cs], [proj._seguro(c) for c in cs], pasta, proj.sap.secoes)
        montadas.wait()
        for c, r in zip(cs, res):
            if r is not None:
                try:
                    feitos[c] = proj.rodar(c, "1a", "opensees", pronto=r)
                except Exception as e:  # noqa: BLE001 — devolvida no lugar da rodada (como rodar_varias)
                    feitos[c] = e
        return cs
    grupos: dict = {}
    tarefas: list = []
    n = tam = 0
    ex = None
    try:
        for c in combos:
            lv = _elegivel(proj, c)
            if lv is None:
                continue
            leves[c] = lv
            if not n:                                   # memória pela malha da 1ª (a geometria é a mesma)
                n = PA.trabalhadores(len(combos), PA.mb_por_rodada(6 * len(lv.geometria().nos), "opensees", "1a"))
                tam = max(1, math.ceil(len(combos) / n))
                if sys.platform != "emscripten":
                    ex = ThreadPoolExecutor(max_workers=n)
            g = grupos.setdefault(chave(lv), [])
            g.append(c)
            if len(g) == tam:                           # pedaço cheio: já roda
                tarefas.append((list(g), ex.submit(um, list(g)) if ex else None))
                g.clear()
        for g in grupos.values():
            if g:
                tarefas.append((list(g), ex.submit(um, list(g)) if ex else None))
        montadas.set()
        cont = 0
        for cs, fut in tarefas:                         # na ordem das tarefas (como paralelo.mapear)
            try:
                fut.result() if fut else um(cs)
            except Exception:  # noqa: BLE001 — pedaço com erro inesperado: as combinações dele rodam sozinhas
                pass
            if progresso:
                for c in cs:
                    if c in feitos:
                        cont += 1
                        progresso(cont, len(combos), c)
        return feitos
    finally:
        montadas.set()
        if ex:
            ex.shutdown(wait=True)
