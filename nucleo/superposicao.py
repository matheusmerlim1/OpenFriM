"""Superposição dos padrões de carga na 1ª ordem (19/dez, velocidade): cada combinação era analisada inteira — no
OpenSees ~0,3 s por combinação (montar e fatorar a rigidez de novo em cada "analyze"). Na análise linear de 1ª ordem
o resultado é linear nas cargas: resolve-se cada PADRÃO uma vez (solver interno: a mesma fatoração, todos os padrões
num só "resolver" com vários lados direitos; OpenSees: uma análise por padrão, num processo por trabalhador) e cada
combinação = Σ fator × padrão em deslocamentos, reações e esforços nas pontas dos elementos (os pontos
intermediários, as tensões e as verificações de norma saem dos esforços combinados, como antes saíam dos da
combinação). Combinações de combinações já chegam expandidas em padrões (modelo_sap.expandir); o peso próprio é o do
padrão (fator × peso_proprio), como em cargas_da_combinacao.

A diferença para a análise direta é só de arredondamento (tolerância dos testes: 1e-9 do maior valor do campo).

Só entra onde é EXATO em teoria — qualquer dúvida e a combinação roda inteira, como antes:
- 1ª ordem (Projeto.rodar_varias com analise = "1a"), motores "interno" e "opensees" (algorithm Linear, transformação
  Linear, materiais elásticos); 2ª ordem, flambagem e inelástica nunca;
- combinação na malha leve (molde reaproveitado: sem cascas nem carga de área), sem cabos nem cintas (só tração,
  iterados), sem apoio com atrito (iterado); no OpenSees também sem recalque nem deformação imposta (o OpenSees em
  lote não os junta; o erro da deformação imposta continua o de antes);
- as cargas da combinação nos arrays da malha (F, recalques, carga distribuída, deformação imposta) têm de ser
  Σ fator × as do padrão (TOL_CARGA) — pega qualquer montagem que não some (ex.: duas juntas no mesmo nó);
- pórtico plano (solver interno trava UZ/RX/RY): padrões e combinação com a mesma hipótese;
- só quando há menos padrões que combinações na mesma malha (senão não há ganho).
As abraçadeiras que giram (nucleo.abracadeira_giro) são liberações fixas na malha e um giro fixo da carga distribuída
— lineares, sem iteração —, e os links da malha são lineares (gap fechado, mola → rígida): entram na superposição
(GIRO_ABRACADEIRAS = False tira o modelo com abraçadeiras que giram). O escorregamento da abraçadeira não é modelado
(só verificado a partir dos esforços).

Desligar (comparação): superposicao.ATIVA = False ou a variável de ambiente OPENFRIM_SEM_SUPERPOSICAO=1."""
from __future__ import annotations

import os
import threading

import numpy as np

from nucleo import temperatura_barra as TB

ATIVA = True                   # False = toda combinação analisada inteira (como antes de 19/dez)
TOL_CARGA = 1e-10              # cargas da combinação × Σ fator·padrão (relativa ao maior valor do array)
MOTORES = ("interno", "opensees")
ADIANTAR = True                # r56: fatoração do molde numa thread durante a malha leve (adiantar)
GIRO_ABRACADEIRAS = True       # False = modelo com abraçadeiras que giram analisado inteiro (comparação)


def ativa() -> bool:
    """A superposição está ligada (constante ATIVA e sem OPENFRIM_SEM_SUPERPOSICAO)?"""
    return ATIVA and not os.environ.get("OPENFRIM_SEM_SUPERPOSICAO")


def _arrays(leve) -> tuple:
    """Cargas da malha leve que entram na análise: F, recalques, carga distribuída local e dT·α."""
    return leve.F, leve.pres, leve.w, TB.arrays(leve.temp)


def _plano(leve) -> bool:
    """A mesma regra de MalhaLeve.resolver_1a: pórtico plano XY sem carga nem recalque fora do plano."""
    from .sap.malha_leve import preparo
    from .solver_lote import carga_fora_do_plano
    return bool(preparo(leve.molde)["plano_geo"] and not (leve.F[:, 2:5].any() or leve.pres[:, 2:5].any())
                and not carga_fora_do_plano(leve.molde["modelo"], leve.w, leve.dw, leve.temp))


def soma_linear(leve, pats: list, fcs: list) -> bool:
    """As cargas da combinação (leve) são Σ fcs[k] × as do padrão pats[k], a menos de TOL_CARGA?"""
    for k, a in enumerate(_arrays(leve)):
        soma = np.zeros_like(a)
        escala = float(np.abs(a).max(initial=0.0))
        for pl, fc in zip(pats, fcs):
            b = _arrays(pl)[k]
            soma = soma + fc * b
            escala = max(escala, abs(fc) * float(np.abs(b).max(initial=0.0)))
        if float(np.abs(soma - a).max(initial=0.0)) > TOL_CARGA * escala:
            return False
    return True


def elegivel(proj, combo: str, motor: str):
    """(malha leve, [(padrão, fator)]) da combinação se ela pode ser superposta (regras do módulo); senão None."""
    from . import atrito as AT, cabos as CB
    from .sap.malha_leve import MalhaLeve
    from .sap.modelo_sap import expandir
    try:
        leve, mapa = proj._entrada(combo)
        casos = expandir(proj.sap, combo)
    except Exception:  # noqa: BLE001 — o erro volta pela rodada direta
        return None
    if not isinstance(leve, MalhaLeve) or not casos:
        return None
    if AT.apoios(proj.sap, mapa) or CB.elementos(proj.sap, mapa) or mapa.get("cintas"):
        return None
    if motor == "interno" and not leve.pode_lote():      # r55: guardado no molde (o mesmo Modelo)
        return None
    if motor == "opensees" and not _sem_impostos(leve):
        return None
    return leve, casos


def _sem_impostos(leve) -> bool:
    """Sem recalque nem deformação imposta (exigência do OpenSees em lote)."""
    _, pres, _, tmp = _arrays(leve)
    return not pres.any() and not tmp.any()


def leve_padrao(proj, molde: dict, nome: str):
    """Malha leve de UM padrão (fator 1) sobre o molde da combinação; None = padrão com carga de área."""
    from .sap.malha_leve import MalhaLeve
    from .sap.mastan_cargas import _padrao, cargas_da_combinacao
    if getattr(_padrao(proj.sap, nome, proj._cargas), "areas", None):
        return None
    cg = cargas_da_combinacao(proj.sap, [(nome, 1.0)], proj._cargas, barras=False)
    return MalhaLeve(molde, cg, dict(molde["mapa"]), f"padrão {nome}")


def _restr(pr: dict, plano: bool) -> np.ndarray:
    """GDL restritos da malha leve (pórtico plano: + UZ/RX/RY de todos os nós)."""
    restr = pr["restr"].copy()
    if plano:
        for g in (2, 3, 4):
            restr[g::6] = True
    return restr


def adiantar(leve, motor: str):
    """r56: monta a estrutura e fatora a rigidez do molde numa thread enquanto as outras combinações e os padrões
    montam a malha leve (a LU do SuperLU solta o GIL). É a MESMA conta de resolver_interno, guardada nos mesmos
    lugares (SL.estrutura, est.lu, com as travas deles): quem chega depois espera e reaproveita — resultado bit a
    bit. Devolve a thread (rodar espera por ela no fim) ou None (OpenSees / ADIANTAR = False)."""
    if motor != "interno" or not ADIANTAR:
        return None
    from . import solver_lote as SL, solver_rapido as SR
    from .sap.malha_leve import preparo
    molde = leve.molde
    pr = preparo(molde)
    mod, restr = molde["modelo"], _restr(pr, _plano(leve))

    def trabalho():
        try:
            SR._fatoracao(mod, SL.estrutura(mod, pr["chave"]), restr)
        except Exception:  # noqa: BLE001 — quem precisar refaz no caminho normal (e vê o erro lá)
            pass
    th = threading.Thread(target=trabalho, name="openfrim-fatoracao-molde", daemon=True)
    th.start()
    return th


def resolver_interno(molde: dict, pats: list, plano: bool) -> list[tuple]:
    """[(desloc, reações, esforços)] de cada padrão no solver interno: a mesma conta de solver_rapido.
    resolver_1a_arrays, com a fatoração da estrutura (guardada) e todos os padrões num só resolver."""
    from . import solver_lote as SL, solver_rapido as SR
    from .sap.malha_leve import preparo
    pr = preparo(molde)
    mod = molde["modelo"]
    est = SL.estrutura(mod, pr["chave"])
    restr = _restr(pr, plano)
    livre, sem, resolve = SR._fatoracao(mod, est, restr)
    k = len(pats)
    F, D, fs = np.zeros((est.ndof, k)), np.zeros((est.ndof, k)), []
    for j, pl in enumerate(pats):
        Fj, fj = est.cargas_arrays(pl.F.reshape(-1).copy(), pl.w, TB.arrays(pl.temp))
        F[:, j] = Fj
        fs.append(fj)
        D[restr, j] = pl.pres.reshape(-1)[restr]
    rhs = F[livre] - SR._k_livre_restr(est, restr, livre) @ D[restr]
    with est.trava:                              # SuperLU.solve não é garantidamente reentrante
        D[livre] = np.asarray(resolve(rhs)).reshape(-1, k)
        emp = SR.empurrados(livre, sem, resolve, F)    # mecanismo com carga (erros-22): o aviso vai pelo molde
    molde["_empurrados"] = emp
    R = est.K @ D - F
    R[livre] = 0.0
    R[sem] = 0.0
    n = est.n
    return [(D[:, j].reshape(n, 6), R[:, j].reshape(n, 6), est.esforcos(D[:, j], fs[j])) for j in range(k)]


def resolver_opensees(proj, pats: list, rotulo: str) -> tuple[list[tuple], str] | None:
    """([(desloc, reações, esforços)] de cada padrão, log) no OpenSees: os padrões em pedaços, um processo por
    trabalhador (nucleo.opensees_lote.rodar_grupo: modelo uma vez, um "analyze" por padrão). None = algum padrão
    não rodou (a combinação vai inteira, como antes)."""
    import math

    from . import opensees_lote as OL, paralelo as PA
    nomes = [f"superposicao {rotulo} {k}" for k in range(len(pats))]
    n = PA.trabalhadores(len(pats), PA.mb_por_rodada(6 * len(pats[0].geometria().nos), "opensees", "1a"))
    tam = max(1, math.ceil(len(pats) / n))
    pedacos = [list(range(i, min(i + tam, len(pats)))) for i in range(0, len(pats), tam)]
    res = PA.mapear(lambda ix: OL.rodar_grupo([pats[i] for i in ix], [nomes[i] for i in ix], proj.pasta_calculo,
                                              proj.sap.secoes), pedacos, len(pedacos))
    out, log = [], ""
    for ix, r in zip(pedacos, res):
        if isinstance(r, Exception) or any(x is None for x in r):
            return None
        for passos, lg in r:
            fim = passos[-1]
            out.append((fim.desloc, fim.reacoes, fim.esforcos))
            log = log or lg
    for nm in nomes:                             # os logs por padrão já foram lidos
        (proj.pasta_calculo / f"{nm} - 1a.log").unlink(missing_ok=True)
    return out, log


def combinar(sols: dict, casos: list, tipo: str):
    """Resultados da combinação = Σ fator × padrão (na ordem dos casos expandidos)."""
    from .modelo import Resultados
    d = r = e = None
    tmp: dict = {}
    for nome, fc in casos:                      # no lugar (23/dez): as mesmas somas, sem um array novo por parcela
        dp, rp, ep = sols[nome]
        if d is None:
            d, r, e = fc * dp, fc * rp, fc * ep
            continue
        for acc, x in ((d, dp), (r, rp), (e, ep)):
            t = tmp.get(x.shape)
            if t is None:
                t = tmp[x.shape] = np.empty_like(x)
            np.multiply(fc, x, out=t)
            acc += t
    return Resultados(tipo=tipo, fator_carga=1.0, desloc=d, reacoes=r, esforcos=e)


def _texto(casos: list) -> str:
    return " + ".join(f"{fc:g}×{nome}" for nome, fc in casos)


def _grupo(proj, itens: list, motor: str, rotulo: str) -> list[tuple] | None:
    """[(combo, Resultados, log)] das combinações do grupo (mesmo molde e mesma hipótese de plano) que dá para
    superpor; [] / None = nenhuma (rodam inteiras)."""
    nomes = list(dict.fromkeys(n for _, _, casos in itens for n, _ in casos))
    if len(nomes) >= len(itens):
        return None
    molde, plano = itens[0][1].molde, motor == "interno" and _plano(itens[0][1])
    pats = {}
    for n in nomes:
        try:
            pl = leve_padrao(proj, molde, n)
        except Exception:  # noqa: BLE001 — padrão que não monta: as combinações com ele vão inteiras
            pl = None
        if pl is None or (plano and not _plano(pl)) or (motor == "opensees" and not _sem_impostos(pl)):
            continue
        pats[n] = pl
    bons = [it for it in itens if all(n in pats for n, _ in it[2])
            and soma_linear(it[1], [pats[n] for n, _ in it[2]], [fc for _, fc in it[2]])]
    usados = list(dict.fromkeys(n for _, _, casos in bons for n, _ in casos))
    if len(bons) < 2 or len(usados) >= len(bons):
        return None
    lista = [pats[n] for n in usados]
    if motor == "interno":
        sols, log, tipo = resolver_interno(molde, lista, plano), "", "1a-elastica"
        if molde.pop("_empurrados", None):       # carga num mecanismo (erros-22): as combinações vão inteiras,
            return None                           # com o aviso do solver em cada uma
    else:
        r = resolver_opensees(proj, lista, rotulo)
        if r is None:
            return None
        (sols, log), tipo = r, "1a-elastica"
    por = dict(zip(usados, sols))
    _guardar_vivos(proj, motor, bons[0][0], molde, por)
    cab = f"Superposição: {len(usados)} padrões resolvidos uma vez para {len(bons)} combinações.\n"
    return [(c, combinar(por, casos, tipo), f"{cab}{c} = {_texto(casos)}\n{log}") for c, _, casos in bons]


def _guardar_vivos(proj, motor: str, combo: str, molde: dict, por: dict) -> None:
    """Guarda (na sessão, até Projeto.atualizar) a solução dos padrões de sobrecarga resolvidos aqui, com o mapa da
    malha em que foram resolvidos: a sobrecarga alternada (nucleo.normas.sobrecarga_alternada) usa a 1ª ordem de
    cada padrão vivo e não precisa resolvê-lo de novo (r29: no OpenSees ~0,5–0,8 s no galpão). Só os vivos."""
    from .normas.sobrecarga_alternada import VIVOS
    vivos = {n: v for n, v in por.items()
             if str(getattr(proj.sap.padroes.get(n), "tipo", "") or "").lower() in VIVOS}
    if vivos:
        g = proj.__dict__.setdefault("_sup_vivos", {})
        g.setdefault((motor, id(molde)), (molde, proj._entrada(combo)[1], {}))[2].update(vivos)


def vivo_guardado(proj, nome: str, motor: str, combo: str):
    """Esforços (nucleo.normas.lote.Combo) do padrão `nome` com fator 1, da solução guardada na superposição das
    combinações da mesma malha de `combo`; None = não guardado (o padrão roda no motor, como antes). Iguais aos do
    padrão analisado sozinho a menos do arredondamento da superposição, nas estações da malha das combinações."""
    g = proj.__dict__.get("_sup_vivos")
    if not g or not ativa():
        return None
    try:
        molde = getattr(proj._entrada(combo)[0], "molde", None)
    except Exception:  # noqa: BLE001 — o padrão roda no motor
        return None
    e = g.get((motor, id(molde)))
    if e is None or e[0] is not molde or nome not in e[2]:
        return None
    from .normas.lote import Combo
    from .saida_sap import esforcos_colunas
    est, cols = esforcos_colunas(proj.sap, e[1], combinar({nome: e[2][nome]}, [(nome, 1.0)], "1a-elastica"))
    return Combo(nome, est, cols)


def rodar(proj, combos: list[str], motor: str, progresso=None) -> dict:
    """1ª ordem por superposição das combinações que podem (regras do módulo): combo → Rodada (Projeto.rodar com
    pronto=…) ou exceção. As que ficam de fora seguem o caminho de antes (Projeto.rodar_varias)."""
    if not ativa() or motor not in MOTORES or len(combos) < 2:
        return {}
    if not GIRO_ABRACADEIRAS:
        from . import abracadeira_giro as AG
        if (AG.preparar(proj.sap) or {}).get("giram"):
            return {}
    grupos: dict = {}
    adiantada = None
    for c in combos:
        e = elegivel(proj, c, motor)
        if e is not None:
            if adiantada is None:
                adiantada = adiantar(e[0], motor) or False
            plano = motor == "interno" and _plano(e[0])
            grupos.setdefault((id(e[0].molde), plano), []).append((c,) + e)
    feitos: dict = {}
    for g, itens in enumerate(grupos.values()):
        if len(itens) < 2:
            continue
        try:
            prontos = _grupo(proj, itens, motor, str(g))
        except Exception:  # noqa: BLE001 — qualquer imprevisto: o grupo vai inteiro, como antes
            prontos = None
        for c, res, log in prontos or ():
            try:
                feitos[c] = proj.rodar(c, "1a", motor, pronto=([res], log))
            except Exception as e:  # noqa: BLE001 — devolvida no lugar da rodada (como rodar_varias)
                feitos[c] = e
            if progresso:
                progresso(len(feitos), len(combos), c)
    if adiantada:
        adiantada.join()
    return feitos
