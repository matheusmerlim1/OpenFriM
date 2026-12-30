"""Análise em CASCAS (27/dez): cada BARRA vira automaticamente cascas pelas superfícies médias do perfil
(nucleo/casca_perfil), como o "converter membro estrutural em casca" do SOLIDWORKS. O modelo da análise é uma CÓPIA
do modelo (o do usuário não muda) com:

- malha própria por barra: estações ao longo da barra (lado ≤ tamanho do elemento do perfil) × pontos das paredes
  da seção; cada quadrilátero vira uma área de casca (seção de área pela espessura e material da parede). As paredes
  que se encontram (alma–mesa, cantos do tubo) dividem os nós da linha de encontro;
- ligação nas juntas (regra): a seção da ponta da barra fica presa à junta por um CORPO RÍGIDO (Body constraint do
  SAP2000; "chapa de topo rígida") — apoios, molas, cargas nodais e as outras barras que chegam na junta agem por
  ela. O empenamento da seção fica impedido nas pontas (como numa chapa de topo). Rótula/liberação/mola parcial
  na ponta: o corpo rígido vai a um nó mestre próprio, ligado à junta só nos graus que a barra transmite
  (nucleo/casca_rotulas);
- ponto de inserção (cardinal) e deslocamentos de nó (joint offsets): a casca fica no eixo deslocado, como a barra
  na análise em barras (o corpo rígido da ponta faz o trecho rígido até a junta);
- junta no meio do vão (outra barra, apoio ou carga nodal sobre a barra — nucleo.sap.geometria.nos_no_meio): uma
  estação da malha passa por ela e a seção dessa estação fica presa à junta por corpo rígido;
- cargas na barra (distribuídas e concentradas, direção global): forças nos nós da FACE onde a carga chega — os
  pontos da seção mais afastados no sentido contrário ao da carga (gravidade → mesa de cima; no tubo, a geratriz de
  cima), repartidas por igual entre eles; ao longo da barra pelas funções lineares de cada estação (forças
  equivalentes, a resultante e o momento são os da carga). Carga axial: todos os pontos da seção;
- peso próprio: o das cascas (γ·t de cada parede, nucleo/sap/areas_sap); temperatura/deformação imposta na barra
  convertida não entra (aviso).
Barra sem paredes conhecidas (seção maciça, cabo…) ou marcada "manter como barra" continua barra, ligada à junta.
Esforços da barra convertida: integrados nas seções de corte (nucleo/casca_esforcos) para a verificação de norma.

Ajustes (Configurar cascas) em m.verificacao["CascaPerfis"]: {"<barra>": {"malha", "barra" (manter como barra)},
"<barra>:<parede>": {"t", "mat", "form", "ref", "razao", "excluir"}} e "CascaTamPerfil" (0 = automático)."""
from __future__ import annotations

import copy

import numpy as np

from . import areas as AR
from . import casca_config as CC
from .casca_estacoes import _estacoes, _face, _forcas_estacoes  # noqa: F401 (casca-5: separadas)
from .casca_perfil import secao, tamanho_auto

K_PERFIS, K_TAM = "CascaPerfis", "CascaTamPerfil"


def ajustes(m) -> dict:
    import json
    x = CC._v(m).get(K_PERFIS) or {}
    if isinstance(x, str):
        try:
            x = json.loads(x)
        except ValueError:
            x = {}
    return x if isinstance(x, dict) else {}


def definir(m, chave: str, **campos) -> None:
    """Ajuste da barra ("12") ou da parede ("12:alma"): campos None/"" apagam; sem campo nenhum a entrada sai."""
    todos = ajustes(m)
    d = dict(todos.get(chave) or {})
    for c, x in campos.items():
        if c not in ("malha", "barra", "t", "mat", "form", "ref", "razao", "excluir"):
            raise ValueError(f"campo {c!r} inválido")
        if c == "mat" and x not in (None, "") and x not in m.materiais:
            raise ValueError(f"material {x!r} não existe")
        if c in ("malha", "t") and x not in (None, "") and not float(x) > 0:
            raise ValueError(f"{c} tem de ser maior que zero")
        if x is None or x == "" or x is False:
            d.pop(c, None)
        else:
            d[c] = float(x) if c in ("malha", "t", "razao") else x
    if d:
        todos[chave] = d
    else:
        todos.pop(chave, None)
    if todos:
        CC._v(m)[K_PERFIS] = todos
    else:
        CC._v(m).pop(K_PERFIS, None)


def regerar(m) -> None:
    """Volta ao automático: apaga todos os ajustes das cascas dos perfis."""
    CC._v(m).pop(K_PERFIS, None)


def tam_geral(m) -> float:
    try:
        return float(CC._v(m).get(K_TAM) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def tamanho(m, f: int, ajuste: dict | None = None, L: float = 0.0) -> float:
    """Tamanho do elemento da barra: o da mão (barra ou geral) ou o automático — este com o ajuste de memória
    (nucleo/casca_malha_auto; sem ajuste ou fator 1 = o automático exato)."""
    aj = ajustes(m).get(str(f)) or {}
    s = m.secoes.get(m.barras[f].get("secao")) or {}
    mao = float(aj.get("malha") or 0.0) or tam_geral(m)
    if mao:
        return mao
    if ajuste and ajuste.get("fator", 1.0) > 1.0:
        from .casca_malha_auto import tamanho as tam_aj
        return tam_aj(tamanho_auto(s), L, ajuste["fator"], ajuste["n_min"])
    return tamanho_auto(s)


_CAMPOS_SECAO = ("Shape", "t3", "t2", "tf", "tw", "t2b", "tfb")     # os que casca_perfil.paredes/secao leem


def _linhas(s: dict, tam: float) -> tuple:
    """((nome, t), …) das paredes de secao(s, tam) — r54: guardadas pelos campos que secao lê e pelo tamanho (a árvore
    do Configurar cascas pedia a seção de cada barra: pórtico de 2 046 barras, 0,49 → ~0,06 s); () sem paredes."""
    try:
        ch = (tuple(repr(s.get(k)) for k in _CAMPOS_SECAO), float(tam))
    except (TypeError, ValueError):
        ch = None
    v = _LINHAS.get(ch) if ch is not None else None
    if v is None:
        g = secao(s, tam)
        v = () if g is None else tuple((nome, t) for nome, _, t in g["linhas"])
        if ch is not None:
            if len(_LINHAS) > 256:
                _LINHAS.clear()
            _LINHAS[ch] = v
    return v


_LINHAS: dict = {}


def paredes_da_barra(m, f: int) -> list[dict]:
    """[{"chave", "nome", "t", "mat", "form", "ref", "excluir"}] das paredes da barra (efetivas), [] se fica barra."""
    b = m.barras[f]
    s = m.secoes.get(b.get("secao")) or {}
    aj = ajustes(m)
    if (aj.get(str(f)) or {}).get("barra"):
        return []
    out = []
    for nome, t in _linhas(s, tamanho(m, f)):
        a = aj.get(f"{f}:{nome}") or {}
        out.append({"chave": f"{f}:{nome}", "nome": nome, "t": float(a.get("t") or t),
                    "mat": a.get("mat") or s.get("Material", ""), "form": a.get("form", ""), "ref": a.get("ref", ""),
                    "excluir": bool(a.get("excluir"))})
    return out


def _eixo(m, f: int, s: dict):
    """(início, fim, e1, e2, e3) do eixo da casca: as juntas + ponto de inserção + deslocamentos de nó."""
    from .sap.geometria import _offset_cardinal, deslocamentos_no
    b = m.barras[f]
    e1, e2, e3 = m.eixos(f)
    xi, xj = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
    cp = int(b.get("cardinal", 10) or 10)
    if cp in (10, 11) and not b.get("jt_off"):
        return xi, xj, e1, e2, e3
    card = _offset_cardinal(cp, s, e2, e3)
    oi, oj = deslocamentos_no(m, f)
    return xi + card + oi, xj + card + oj, e1, e2, e3


def converter(m, ajuste: dict | None = None, so=None):
    """Cópia do modelo com as barras convertidas em cascas (ver o cabeçalho). Na cópia: casca_mapa = {barra:
    {"x": estações no eixo, "xs": as mesmas no comprimento da barra (juntas), "juntas": (n_est, n_pts) juntas da
    malha, "pts": pontos da seção, "c": centroide de cada estação, "E": eixos 1, 2, 3, "areas": [(área, faixa)]}},
    avisos_casca, casca_rotulas (nucleo/casca_rotulas) e casca_ajuste (malha automática que cabe na memória,
    nucleo/casca_malha_auto; ajuste=None calcula). so = só essas barras viram casca (casca-5, modo inteligente)."""
    from . import casca_malha_auto as CMA
    if ajuste is None:
        ajuste = CMA.ajuste(m, so=so)
    from . import casca_rotulas as CR, liberacoes_instaveis as LI, casca_controle as CTL, casca_ligacoes as CL
    from .sap.geometria import nos_no_meio
    mc = copy.deepcopy(m)
    mc.casca_mapa, mc.avisos_casca, mc.casca_convertido = {}, list(CMA.textos(ajuste)), True
    mc.casca_ajuste = ajuste
    CC.definir_modelo(mc, "cascas")                  # a cópia é sempre a análise em cascas (ajustes de casca_config)
    from . import casca_chapas as CCH                # casca-5: chapas "carga"/"diafragma" → casca
    CCH.tipos_para_casca(mc)
    _areas_nas_barras(mc)
    prox = [max([0, *mc.juntas]) + 1, max([0, *mc.areas]) + 1]
    aj = ajustes(m)
    areas_cfg = dict(CC._todas(mc))
    if "CORPO_CASCA" not in mc.secoes_area:
        mc.secoes_area["CORPO_CASCA"] = AR.secao_area_padrao("corpo")
    meio_vao = nos_no_meio(m) if m.barras else {}
    instaveis, nulas, lig = {}, [], CL.planejar(m, ajuste, so)      # casca-5: geometria real das ligações
    for f in sorted(m.barras):
        b = m.barras[f]
        s = m.secoes.get(b.get("secao")) or {}
        if (aj.get(str(f)) or {}).get("barra") or (so is not None and f not in so):
            continue
        Lj = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
        tam = tamanho(m, f, ajuste, Lj)
        g = secao(s, tam)
        if g is None:
            continue
        A, B, e1, e2, e3 = _eixo(m, f, s)
        L = float(np.linalg.norm(B - A))
        if not (L > 1e-6 and Lj > 1e-6):              # r50: comprimento nulo dava NaN na malha ("NaN to integer")
            nulas.append(f)
            continue
        meio = [(c * L / Lj, j) for c, j in meio_vao.get(f, ()) if 1e-6 < c < Lj - 1e-6]
        x = CL.estacoes(lig, f, _estacoes(L, tam, [c for c, _ in meio], CTL.estacoes_barra(m, tam, A, B, L)), L, tam)
        n = len(x) - 1
        P3 = np.outer(g["pts"][:, 0], e2) + np.outer(g["pts"][:, 1], e3)          # (n_pts, 3) a partir do eixo
        C = A + np.outer(x / max(L, 1e-12), B - A)                                # centroide de cada estação
        J = np.zeros((n + 1, len(P3)), int)
        for k in range(n + 1):
            for i, p in enumerate(P3):
                J[k, i] = prox[0]
                mc.juntas[prox[0]] = C[k] + p
                prox[0] += 1
        CL.mover(lig, f, mc, J)                        # ponta aparada: no plano da parede da principal
        lista = []
        for nome, ids, t in g["linhas"]:
            a = aj.get(f"{f}:{nome}") or {}
            if a.get("excluir"):
                continue
            t = float(a.get("t") or t)
            mat = a.get("mat") or s.get("Material", "")
            sec = f"CASCA_{t:g}_{mat}"
            if sec not in mc.secoes_area:
                mc.secoes_area[sec] = AR.secao_area_padrao("casca", mat, t)
            for k in range(n):
                for i, j in zip(ids, ids[1:]):
                    mc.areas[prox[1]] = {"nos": [int(J[k, i]), int(J[k + 1, i]), int(J[k + 1, j]), int(J[k, j])],
                                         "secao": sec, "perfil": f"{f}:{nome}", "eixo1": "lado"}
                    extra = {c: a[c] for c in ("form", "ref", "razao") if a.get(c) not in (None, "")}
                    if extra:
                        areas_cfg[f"area:{prox[1]}"] = extra
                    lista.append((prox[1], k))
                    prox[1] += 1
        E = np.array([e1, e2, e3], float)
        pontas = [(0, CR.mestre(mc, b["i"], b, "I", E, prox)), (n, CR.mestre(mc, b["j"], b, "J", E, prox))]
        pontas += [(int(np.argmin(np.abs(x - c))), int(j)) for c, j in meio]
        for k, jt in CL.pontas_presas(lig, f, pontas, n):                         # corpo rígido na seção
            mc.areas[prox[1]] = {"nos": [int(jt), *map(int, J[k])], "secao": "CORPO_CASCA"}
            prox[1] += 1
        c_ = LI.instavel(b.get("rel_i"), b.get("rel_j"))
        if c_:
            instaveis[f] = c_
        _cargas(mc, f, x, J, P3, e1, L, Lj)
        mc.casca_mapa[f] = {"x": x, "xs": x * (Lj / max(L, 1e-12)), "juntas": J, "pts": g["pts"], "c": C, "E": E,
                            "areas": lista, "linhas": g["linhas"]}
        del mc.barras[f]
    if areas_cfg:
        CC._v(mc)[CC.K_AREAS] = areas_cfg
    CL.amarrar(mc, lig)                              # casca-5: ponta aparada soldada na parede da principal
    CCH.ligar(mc, m, meio_vao)                       # casca-5: chapas na superfície média, ligadas aos perfis
    if nulas:
        lista = ", ".join(m.nome_barra(f) for f in nulas[:8])
        mc.avisos_casca.append(f"Cascas: barras de comprimento nulo ficam como barra (não viram casca): {lista}")
    if instaveis:
        lista = ", ".join(f"{f} ({', '.join(c)})" for f, c in sorted(instaveis.items())[:8])
        mc.avisos_casca.append(f"Cascas: liberação nas duas pontas das barras {lista} — a casca fica sem rigidez "
                               "nesse movimento (mecanismo)")
    return mc


def _areas_nas_barras(mc) -> None:
    """Casca 4: carga de área sem rigidez (Uniform to Frame) → cargas nas barras das bordas ANTES da conversão (a
    mesma repartição de barras; _cargas as leva aos nós da malha). Antes ia aos cantos (contra a segurança)."""
    from .sap.areas_sap import _cargas_area_analise, _tipo_area
    from .sap.modelo_sap import CargaBarra
    for nome, p in mc.padroes.items():
        sem = [ca for ca in getattr(p, "areas", []) if ca.area in mc.areas
               and _tipo_area(mc, mc.areas[ca.area]) not in AR.COM_RIGIDEZ]
        if not sem:
            continue
        barras, nos, tmp = {}, {}, copy.copy(p)
        tmp.areas, tmp.peso_proprio = sem, 0.0
        _cargas_area_analise(mc, [(nome, 1.0)], barras, nos, peso_padrao=lambda c: tmp)
        p.barras = list(p.barras) + [CargaBarra(f, np.asarray(d, float), list(t)) for f, cs in barras.items()
                                     for d, t in cs]
        p.nos = list(p.nos) + [(j, np.asarray(F, float)) for j, F in nos.items()]
        ids = {id(ca) for ca in sem}
        p.areas = [ca for ca in p.areas if id(ca) not in ids]


def _cargas(mc, f, x, J, P3, e1, L, Lj=None) -> None:
    """Cargas da barra f → forças nos nós da malha (regra no cabeçalho); tira as da barra. Lj = comprimento entre
    as juntas (as distâncias das cargas são medidas nele; o eixo deslocado pode ter outro, L)."""
    if Lj and abs(Lj - L) > 1e-9:
        x, L = x * (Lj / L), Lj

    def forca(k, i, F3):
        return int(J[k, i]), np.r_[F3, np.zeros(3)]
    for nome, p in mc.padroes.items():
        novas = []
        for cb in [c for c in p.barras if c.barra == f]:
            d = np.asarray(cb.direcao, float)
            face = _face(P3, d, e1)
            F = _forcas_estacoes(x, cb.trechos, L)
            for k, Fk in enumerate(F):
                for i in face:
                    novas.append(forca(k, i, d * Fk / len(face)))
        for cp in [c for c in p.pontos if c.barra == f]:
            d = np.asarray(cp.direcao, float)
            face = _face(P3, d, e1)
            k = int(np.clip(np.searchsorted(x, cp.dist) - 1, 0, len(x) - 2))
            r = (cp.dist - x[k]) / max(x[k + 1] - x[k], 1e-12)
            for kk, w in ((k, 1 - r), (k + 1, r)):
                for i in face:
                    novas.append(forca(kk, i, d * cp.P * w / len(face)))
        if any(c[0] == f for c in list(p.deformacoes) + list(getattr(p, "curvaturas", []))
               + list(getattr(p, "distorcoes", []))):
            mc.avisos_casca.append(f"Cascas: padrão {nome}: deformação/temperatura na barra {f} não entra nas cascas")
        p.barras = [c for c in p.barras if c.barra != f]
        p.pontos = [c for c in p.pontos if c.barra != f]
        if any(c.barra == f for c in getattr(p, "momentos", [])):        # erros-37: momento concentrado
            mc.avisos_casca.append(f"Cascas: padrão {nome}: momento concentrado na barra {f} não entra nas cascas")
            p.momentos = [c for c in p.momentos if c.barra != f]
        p.deformacoes = [c for c in p.deformacoes if c[0] != f]
        if hasattr(p, "curvaturas"):
            p.curvaturas = [c for c in p.curvaturas if c[0] != f]
        if hasattr(p, "distorcoes"):
            p.distorcoes = [c for c in p.distorcoes if c[0] != f]
            p.curvaturas_var = [c for c in p.curvaturas_var if c[0] != f]
        p.nos = list(p.nos) + novas


def modelo_analise(proj):
    """O modelo que a análise do projeto usa: o próprio proj.sap em BARRAS; em CASCAS a cópia convertida (guardada
    até a próxima edição — Projeto._entrada a descarta junto com as malhas)."""
    m = proj.sap
    if not CC.em_cascas(m):
        return m
    mc = proj.__dict__.get("_sap_casca")
    if mc is None:
        from .casca_inteligente import modelo_misto     # casca-5: Inteligente = modelo misto (Cascas: tudo)
        mc = modelo_misto(m, proj.combos_aco()) if CC.modelo(m) == "inteligente" else converter(m)
        aj = mc.casca_ajuste
        if aj is not None and not aj["cabe"]:            # nem a malha mais grossa cabe: aviso, nunca MemoryError
            raise MalhaNaoCabe(mc.avisos_casca[0])
        proj.__dict__["_sap_casca"] = mc
    return mc


class MalhaNaoCabe(RuntimeError):
    """A malha das cascas não cabe na memória nem no tamanho automático máximo (texto traduzível)."""


def malha_analise(proj, combo: str, reaproveitada):
    """Malha de cálculo da combinação sobre o modelo de análise (modelo_analise); em CASCAS os avisos da conversão
    entram nos avisos da malha. `reaproveitada` = nucleo.sap.mastan_cargas.malha."""
    sap = modelo_analise(proj)
    r = reaproveitada(sap, combo, proj._moldes, leve=True, cache=proj._cargas)
    if sap is not proj.sap and getattr(sap, "avisos_casca", None):
        r[1].setdefault("avisos", []).extend(sap.avisos_casca)
    if sap is not proj.sap and getattr(sap, "casca_rotulas", None):     # rótula na casca: o mecanismo que ela
        from .verificar_rigidez import mecanismos                         # forma é o da barra (mesmas liberações;
        avs = r[1].setdefault("avisos", [])                               # na casca o pivô não chega a ~0)
        avs += [x["texto"] for x in mecanismos(proj.sap) or () if x["texto"] not in avs]
    if getattr(sap, "casca_partes", None):                       # casca-5: pedaços da barra (modo inteligente)
        r[1]["casca_partes"] = sap.casca_partes
    if sap is not proj.sap and "casca_barras" not in r[1]:      # esforços integrados (nucleo/casca_esforcos)
        from .casca_esforcos import preparar
        preparar(sap, r[0].geometria() if hasattr(r[0], "geometria") else r[0], r[1])
    return r
