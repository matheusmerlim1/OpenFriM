"""Abraçadeiras que escorregam e giram (hipótese padrão; decisão do usuário de 16/dez): a abraçadeira não passa
momento e a verificação é só ao escorregamento (EN 12811-1, 10.2.3.4.1 e Anexo C).

No modelo (malha de cálculo, nucleo.sap.mastan) cada barra curta de abraçadeira (nucleo.ligar_tubos /
nucleo.andaime_exc: ponta i no eixo do tubo 1, ponta j no eixo do tubo 2, barra na normal comum n) passa a ser uma
ligação que só leva força:
- a barra vira dois trechos: o do tubo 1 com giro livre em torno do tubo 1 na ponta i, o do tubo 2 com giro livre em
  torno do tubo 2 na ponta j — a abraçadeira não torce nenhum dos dois tubos (MT = 0); na paralela (tubos no mesmo
  eixo) o giro da ponta j é na direção que falta;
- torção da barra quase nula (J × EPS): o momento cruciforme MB (em torno de n) também não passa;
- com isso a barra fica isostática: o que sobra é só o braço da própria força (F·e, do eixo de um tubo ao do outro),
  que vai para a FLEXÃO do tubo em que ele é flexão — estático, não depende de rigidez, e é o mesmo braço do ensaio
  de escorregamento (EN 74), já coberto por Fs,k. Rótula completa numa ponta só fazia mecanismo com carga (a
  longarina rolava no próprio eixo com a travessa por cima e força horizontal); um eixo por ponta num elemento só
  (os mesmos eixos locais nas duas pontas) deixava a diagonal da giratória deslizar solta;
- ESTABILIZADOR: barra paralela com seção EPS × a da abraçadeira, para o tubo que fica sem nada que trave o giro
  no próprio eixo (sem carga nesse giro) não deixar a matriz singular. Os momentos dele são da ordem de EPS e não
  entram na verificação.
As rótulas de ponta de tubo nos nós da abraçadeira (andaime_exc.rotular) deixam de valer: com o giro na abraçadeira,
seriam rótula dupla (mecanismo); o tubo segue contínuo pela abraçadeira, como na obra. Abraçadeira de que um tubo
depende sozinho (preso só por ela, sem apoio) fica rígida, como antes — girando, o tubo cairia —, com aviso, e é
verificada também a momento (MB, MT, (10)).
Caminho rígido (antigo): m.abracadeiras_rigidas = True (sem opção na interface; não é o padrão)."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

EPS = 1e-6                     # torção da abraçadeira e seção do estabilizador, × a da barra de abraçadeira
AVISO_RIGIDA = "abraçadeira rígida no modelo (o tubo só se prende nela): verificada também a momento"


def giram(m) -> bool:
    """Hipótese do modelo: True = abraçadeiras que giram (padrão)."""
    return not getattr(m, "abracadeiras_rigidas", False)


def _ligacoes(m) -> dict:
    """{barra de abraçadeira: (u1, u2)} — as que nucleo.abracadeiras reconhece (cabo e cinta fora)."""
    from nucleo.abracadeiras import abracadeiras
    return {x["ligacao"]: (np.asarray(x["u1"], float), np.asarray(x["u2"], float))
            for x in abracadeiras(m, so_barras=True) if x.get("ligacao") is not None}


def _componentes(m, fora: set) -> dict:
    """{nó: raiz} — partes do modelo ligadas sem passar pelas barras de `fora` (as de abraçadeira)."""
    pai: dict = {}

    def raiz(n):
        while pai.setdefault(n, n) != n:
            pai[n] = pai[pai[n]]
            n = pai[n]
        return n
    for f, b in m.barras.items():
        if f not in fora:
            pai[raiz(b["i"])] = raiz(b["j"])
    for lk in getattr(m, "links", {}).values():
        pai[raiz(lk["i"])] = raiz(lk["j"])
    return {n: raiz(n) for n in m.juntas}


def rigidas(m, cand=None) -> set[int]:
    """Abraçadeiras que ficam rígidas mesmo com a hipótese de giro: um dos dois lados (tubo e o que está preso nele
    sem passar por abraçadeira) só se segura nela — nenhuma outra abraçadeira, apoio ou link."""
    cand = list(_ligacoes(m) if cand is None else cand)
    if not cand:
        return set()
    comp = _componentes(m, set(cand))
    pontos: dict = {}

    def mais(n):
        pontos[comp[n]] = pontos.get(comp[n], 0) + 1
    for f in cand:
        for q in ("i", "j"):
            mais(m.barras[f][q])
    for n, rest in m.restricoes.items():
        if any(rest) and n in comp:
            mais(n)
    for lk in getattr(m, "links", {}).values():
        mais(lk["i"])
    return {f for f in cand if min(pontos[comp[m.barras[f][q]]] for q in ("i", "j")) < 2}


def preparar(m) -> dict | None:
    """{'giram': [barras que giram], 'u': {barra: (u1, u2)}, 'n': {barra: direção i→j}, 'rigidas': [...],
    'nos': {nós delas}, 'barras': {todas}}; None = caminho rígido ou sem barra de abraçadeira (andaime no eixo: o
    modelo não muda, só a verificação)."""
    if not giram(m):
        return None
    u = _ligacoes(m)
    if not u:
        return None
    rig = rigidas(m, u)
    gir = [f for f in u if f not in rig]
    n = {f: (m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]]) for f in gir}
    return {"giram": gir, "u": u, "n": {f: v / np.linalg.norm(v) for f, v in n.items()}, "rigidas": sorted(rig),
            "nos": {m.barras[f][q] for f in gir for q in ("i", "j")}, "barras": set(u)}


def liberacoes(m, f: int, ponta: str, giro: dict | None) -> tuple:
    """Liberações da ponta da barra na malha: a do modelo, menos a rótula de ponta de tubo num nó de abraçadeira que
    gira (o giro já está na abraçadeira; as duas juntas seriam rótula dupla — mecanismo)."""
    b = m.barras[f]
    rel = tuple(b.get(f"rel_{ponta}") or ())
    if not giro or not rel or b[ponta] not in giro["nos"] or f in giro["barras"]:
        return rel
    from nucleo.abracadeiras import eh_tubo
    if not eh_tubo(m, f) or str(m.secoes.get(b["secao"], {}).get("Shape", "")) != "Pipe":
        return rel
    return tuple(r for r in rel if r[:2] not in ("M2", "M3"))


def girar_carga(R0: np.ndarray, R1: np.ndarray, carga) -> tuple:
    """Carga distribuída dos eixos locais R0 (linhas x', y', z') para os eixos R1 do mesmo elemento."""
    q = R0.T @ np.asarray(carga, float)
    return tuple(float(v) for v in R1 @ q)


def _orientar(mod, b, y_alvo, registro: list | None = None) -> float:
    """Gira o elemento para o eixo local y' ficar em y_alvo (eixos MASTAN2; mesma conta de nucleo.sap.mastan),
    levando junto a carga distribuída (eixos locais); devolve o quanto girou (rad). registro recebe
    (elemento, eixos antes, eixos depois) — a malha reaproveitada gira a carga de cada combinação igual."""
    from nucleo.solver import eixos_locais
    ni, nj = mod.no(b.ni), mod.no(b.nj)
    xi, xj = np.array([ni.x, ni.y, ni.z]), np.array([nj.x, nj.y, nj.z])
    R0 = eixos_locais(xi, xj, 0.0)
    beta = math.atan2(float(y_alvo @ R0[2]), float(y_alvo @ R0[1]))
    Ra, Rd = eixos_locais(xi, xj, b.beta), eixos_locais(xi, xj, beta)
    if registro is not None:
        registro.append((b.id, Ra, Rd))
    b.carga_unif = girar_carga(Ra, Rd, b.carga_unif)
    if any(b.carga_var):
        b.carga_var = girar_carga(Ra, Rd, b.carga_var)
    d, b.beta = beta - b.beta, beta
    return d


def _partir(mod, info: dict, b) -> None:
    """Abraçadeira de um elemento só: parte no meio (cada metade com os seus eixos locais)."""
    from nucleo.modelo import Barra, Ligacao, No
    a, c = mod.no(b.ni), mod.no(b.nj)
    mod.nos.append(No(len(mod.nos) + 1, (a.x + c.x) / 2, (a.y + c.y) / 2, (a.z + c.z) / 2))
    nj, b.nj = b.nj, len(mod.nos)
    mod.barras.append(Barra(len(mod.barras) + 1, b.nj, nj, b.secao, b.material, beta=b.beta, lig_j=b.lig_j,
                            carga_unif=b.carga_unif, carga_var=b.carga_var))   # = malha leve (cópia do 1º trecho)
    b.lig_j = Ligacao()                                      # o meio é contínuo
    est = info["estacoes"]
    info["elementos"] = [b.id, len(mod.barras)]
    info["estacoes"] = [est[0], (est[0] + est[-1]) / 2, est[-1]]


def aplicar(mod, mapa: dict, giro: dict | None, giros: list | None = None) -> None:
    """Na malha já montada, em cada abraçadeira que gira: a barra em dois trechos — o do tubo 1 com y' no tubo 1 e
    giro livre em y' na ponta i, o do tubo 2 com y' no tubo 2 e giro livre em y' na ponta j (paralela: na direção
    que falta) —, torção ~0 e o estabilizador. info["theta"] vira lista (um ângulo por elemento). giros (lista)
    recebe (elemento, elemento de onde veio a carga, eixos antes, eixos depois) de cada elemento girado — a malha
    reaproveitada (nucleo.sap.mastan_cargas) refaz só o giro das cargas."""
    if not giro:
        return
    from nucleo.modelo import Barra, Ligacao
    from nucleo.sap.constantes import SAP_PARA_MASTAN
    secoes: dict = {}

    def variante(sid: int, nome: str, fator_j: float, fator: float) -> int:
        if (sid, nome) not in secoes:
            s = mod.secoes[sid - 1]
            mod.secoes.append(replace(s, id=len(mod.secoes) + 1, nome=f"{s.nome} {nome}", A=s.A * fator,
                                      Izz=s.Izz * fator, Iyy=s.Iyy * fator, J=s.J * fator_j, Cw=s.Cw * fator,
                                      Zzz=s.Zzz * fator, Zyy=s.Zyy * fator, Ayy=s.Ayy * fator, Azz=s.Azz * fator))
            secoes[(sid, nome)] = len(mod.secoes)
        return secoes[(sid, nome)]
    estab = []
    for f in giro["giram"]:
        info = mapa["barras"].get(f)
        if not info or not info["elementos"]:
            continue
        u1, u2 = giro["u"][f]
        if abs(float(u1 @ u2)) > 0.999:                     # paralela: a outra direção de giro (n × u1)
            u2 = np.cross(giro["n"][f], u1)
        partido = len(info["elementos"]) == 1
        if partido:
            _partir(mod, info, mod.barras[info["elementos"][0] - 1])
        els = [mod.barras[e - 1] for e in info["elementos"]]
        sid, th = els[0].secao, float(info.get("theta", 0.0) or 0.0)
        thetas = []
        fonte = els[0].id                                    # a metade nova (_partir) tem a carga do 1º trecho
        for k, b in enumerate(els):
            b.secao = variante(b.secao, "(gira)", EPS, 1.0)
            reg = []
            thetas.append(th + _orientar(mod, b, SAP_PARA_MASTAN @ (u2 if k == len(els) - 1 else u1), reg))
            if giros is not None:
                giros += [(e, b.id if not partido else fonte, *r) for e, *r in reg]
        info["theta"] = thetas
        els[0].lig_i = Ligacao(ky=0.0)                       # giro em torno do tubo 1
        els[-1].lig_j = Ligacao(ky=0.0)                      # giro em torno do tubo 2
        mod.barras.append(Barra(len(mod.barras) + 1, els[0].ni, els[-1].nj, variante(sid, "(estab.)", EPS, EPS),
                                els[0].material, beta=els[0].beta))
        estab.append(len(mod.barras))
    mapa["abracadeiras_giro"] = {"giram": list(giro["giram"]), "rigidas": list(giro["rigidas"]),
                                 "estabilizadores": estab}
    if giro["rigidas"]:
        mapa.setdefault("avisos", []).append(
            f"Abraçadeiras: {len(giro['rigidas'])} mantida(s) rígida(s) no modelo — o tubo só se prende nela(s) "
            "(girando, cairia); verificada(s) também a momento. Confira a montagem desses tubos.")


def avaliar(tipo: str, e: dict, rd: dict, gama_f: float) -> dict:
    """Razões (Ed/Rd) da abraçadeira que gira: só escorregamento, Fs,d ≥ Fs (ao longo de cada tubo na ortogonal; o
    maior na giratória e na paralela). Fp fica como informação (10.2.3.4.1 mantém Fs e Fp na abraçadeira que gira),
    sem governar; MB, MT e a (10) não se aplicam."""
    ed = {k: gama_f * e[k] for k in ("Fs1", "Fs2", "Fp")}
    if tipo == "RA":
        r = {"Fs1": ed["Fs1"] / rd["Fs"], "Fs2": ed["Fs2"] / rd["Fs"]}
    else:
        r = {"Fs": max(ed["Fs1"], ed["Fs2"]) / rd["Fs"]}
    info = {"Fp": ed["Fp"] / rd["Fp"]} if tipo == "RA" and "Fp" in rd else {}
    gov = max(r, key=r.get)
    aviso = "Fp acima de Fp,d (informativo: não governa com abraçadeira que gira)" if info.get("Fp", 0) > 1 else ""
    return {"razao": r[gov], "governa": gov, "razoes": r, "Ed": ed, "Rd": rd, "aviso": aviso, "giro": True,
            "info": info}
