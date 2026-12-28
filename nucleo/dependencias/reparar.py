"""Quebrar a referência de um item (modo "quebrar" do excluir, ou o botão "Quebrar a referência" de um item com erro):
o item fica VÁLIDO e independente do que sumiu. O que isso faz em cada tipo:

- esboço sem o plano → passa para um plano fixo no mesmo lugar (o plano excluído, guardado ao excluir, ou o plano
  ajustado aos pontos do esboço): um plano coincidente que já exista ou o novo "Plano fixo (EsboçoN)";
- chapa sem o esboço (ou sem barras do contorno) → as áreas dela ficam como áreas soltas (sem vínculo) e a feature
  sai; chapa/seção sem o material → passa para outro material do modelo (o 1º que sobra);
- furo sem o esboço → sai (os centros estavam no esboço) e a chapa é refeita;
- treliça/andaime sem as linhas → as linhas que faltam saem da feature; sem nenhuma, a feature sai e as barras que ela
  gerou ficam como barras soltas;
- membro cujas linhas sumiram → as barras ficam soltas (sem vínculo com o esboço);
- tratamento de canto → a barra que sumiu sai da ordem de corte; com menos de 2 barras (ou sem o nó), o canto sai;
- acessório sem barra/nó → sai (não tem onde ficar);
- Aparar/Estender → o corpo/limite que sumiu sai da feature; se ela não fica válida, sai (sem mexer nas outras);
- aresta de perfil → vira linha de construção comum (sem a referência);
- combinação → o padrão/combinação que sumiu sai da soma; carga de área da chapa → sai da chapa;
- fixação, link e cargas em nó/barra/área inexistente → saem."""
from __future__ import annotations

import numpy as np

from .itens import chapa, esboco

ENTIDADES = ("linhas", "arcos", "pontos")


def _pontos_esboco(e, nome) -> np.ndarray:
    pts = []
    for ln in e.get("linhas", []):
        if ln.get("esboco") == nome:
            pts += [ln["a"], ln["b"]]
    for o in e.get("arcos", []):
        if o.get("esboco") == nome:
            pts += [o["c"], o["a"], o["b"]]
    pts += [o["p"] for o in e.get("pontos", []) if o.get("esboco") == nome]
    return np.array(pts, float).reshape(-1, 3)


def plano_ajustado(P: np.ndarray, nome: str = ""):
    """Plano pelos pontos (mínimos quadrados); alinhado a XY/XZ/YZ quando a normal é a de um deles."""
    from nucleo.esboco_modelo.planos import Plano, plano_base
    from nucleo.esboco_modelo.plano_ref import plano_normal
    if not len(P):
        p = plano_base("XY", 0.0)
    else:
        c = P.mean(axis=0)
        _, s, vt = np.linalg.svd(P - c) if len(P) >= 2 else (None, np.zeros(3), np.eye(3))
        n = vt[-1] if len(s) >= 2 and s[1] > 1e-6 else None
        if n is None:                                         # pontos numa reta: o plano global mais "de frente"
            d = vt[0] if len(P) >= 2 else np.array([1.0, 0, 0])
            k = int(np.argmin(np.abs(d)))
            n = np.eye(3)[k] - d * d[k]
            n /= np.linalg.norm(n)
        for base, eixo in (("XY", 2), ("XZ", 1), ("YZ", 0)):
            if abs(abs(n[eixo]) - 1.0) < 1e-6:
                p = plano_base(base, round(float(c[eixo]), 6))
                break
        else:
            p = plano_normal(c, n)
    return Plano(nome, p.origem, p.u, p.v)


def _plano_fixo(m, s: dict) -> str:
    from nucleo.esboco import planos_do_modelo
    from nucleo.esboco_modelo.planos import Plano
    e = esboco(m)
    geo = s.pop("_plano_perdido", None)
    P = Plano("", *geo) if geo is not None else plano_ajustado(_pontos_esboco(e, s["nome"]))
    igual = next((q for q in planos_do_modelo(m) if abs(abs(float(q.normal @ P.normal)) - 1) < 1e-6
                  and abs(q.distancia(P.origem)) < 1.0), None)
    if igual is not None:
        return igual.nome
    usados = {q.nome for q in planos_do_modelo(m)}
    nome, k = f"Plano fixo ({s['nome']})", 2
    while nome in usados:
        nome, k = f"Plano fixo ({s['nome']}) {k}", k + 1
    P.nome = nome
    e["planos"].append(P)
    return nome


def _mover_esboco(m, s: dict, plano: str, projetar: bool = False) -> None:
    from nucleo.esboco import planos_do_modelo
    e = esboco(m)
    p = next((q for q in planos_do_modelo(m) if q.nome == plano), None)
    s["plano"] = plano
    for t in ENTIDADES:
        for o in e.get(t, []):
            if o.get("esboco") != s["nome"]:
                continue
            o["plano"] = plano
            if projetar and p is not None:
                for k in ("a", "b", "c", "p"):
                    if k in o:
                        q = np.asarray(o[k], float)
                        o[k] = q - p.distancia(q) * p.normal


def _material(m, atual) -> str | None:
    return next((x for x in m.materiais if x != atual), None)


def _dissolver_chapa(m, c: dict) -> None:
    """A chapa sai e as áreas dela ficam soltas (sem vínculo)."""
    for a in m.areas.values():
        if a.get("chapa") == c["nome"]:
            a.pop("chapa", None)
    esboco(m)["chapas"] = [x for x in esboco(m).get("chapas", []) if x is not c]


def _reparar_chapa(m, c: dict) -> bool:
    from nucleo import chapas as CH
    from nucleo.esboco_modelo import esbocos as ES
    if c.get("material") and m.materiais and c["material"] not in m.materiais and _material(m, None):
        c["material"] = _material(m, None)
    if c.get("esboco") and c["esboco"] not in ES.nomes(esboco(m)):
        _dissolver_chapa(m, c)
        return True
    if c.get("barras") and any(f not in m.barras for f in c["barras"]):
        c["barras"] = [f for f in c["barras"] if f in m.barras]
        try:
            if len(c["barras"]) < 3:
                raise ValueError
            CH.reconstruir(m, c["nome"])
        except (ValueError, KeyError, IndexError, AttributeError, TypeError, ZeroDivisionError):
            _dissolver_chapa(m, c)
    return True


def _reparar_trelica(m, nome) -> bool:
    from nucleo import trelica3d as T3
    from nucleo.andaime_formas import SEM_LINHA
    e = esboco(m)
    t = next((x for x in T3.lista(e) if x["nome"] == nome), None)
    if t is None:
        return False
    ids = {ln["id"] for ln in e.get("linhas", [])}
    t["linhas"] = [i for i in t.get("linhas", []) if i in ids]
    if not t["linhas"] and t["tipo"] not in (*SEM_LINHA, T3.TUBOS):
        e["trelicas"] = [x for x in T3.lista(e) if x is not t]    # barras ficam, soltas
    return True


def _reparar_canto(m, no) -> bool:
    from nucleo import cantos as K
    e = esboco(m)
    c = K.do_no(e, no)
    if c is None:
        return False
    pontas = {f for f, _ in K.barras_no(m, no)} if no in m.juntas else set()
    c["ordem"] = [f for f in c.get("ordem", []) if f in pontas]
    if no not in m.juntas or len(pontas) < 2:
        K.lista(e).remove(c)
    else:
        c["ordem"] += [f for f in sorted(pontas) if f not in c["ordem"]]
        K.aplicar_ligacao(m, c)
    return True


def _reparar_aparo(m, nome) -> bool:
    from nucleo import aparar_perfil as AP
    e = esboco(m)
    a = AP.por_nome(e, nome)
    if a is None:
        return False
    for k in ("corpos", "limites"):
        a[k] = [r for r in a.get(k, []) if r["barra"] in m.barras or AP.achar(m, r) is not None]
    try:
        AP.validar(a)
    except ValueError:
        AP.lista(e).remove(a)
    return True


def _reparar_cargas(m, item) -> bool:
    pad = m.padroes.get(item[1])
    if pad is None:
        return False
    if item[0] == "nodal":
        pad.nos = [(j, F) for j, F in pad.nos if j in m.juntas]
    elif item[0] == "dist":
        pad.barras = [c for c in pad.barras if c.barra in m.barras]
    elif item[0] == "pontual":
        pad.pontos = [c for c in pad.pontos if c.barra in m.barras]
        pad.momentos = [c for c in getattr(pad, "momentos", []) if c.barra in m.barras]
    else:
        pad.areas = [c for c in getattr(pad, "areas", []) if c.area in m.areas]
    return True


def reparar(m, item) -> bool:
    """Quebra as referências que faltam do item (ver a docstring do módulo). True se mudou algo."""
    t, e = item[0], esboco(m)
    if t == "esboco":
        s = next((x for x in e.get("esbocos", []) if x["nome"] == item[1]), None)
        from nucleo.esboco import ESBOCO_3D, planos_do_modelo
        if s is None or s["plano"] in {p.nome for p in planos_do_modelo(m)} | {ESBOCO_3D}:
            if s is not None:
                s.pop("_plano_perdido", None)
            return False
        _mover_esboco(m, s, _plano_fixo(m, s))
        return True
    if t == "chapa":
        c = chapa(m, item[1])
        return c is not None and _reparar_chapa(m, c)
    if t == "recurso_chapa":
        from .excluir import _remover
        _remover(m, item)
        return True
    if t == "trelica":
        return _reparar_trelica(m, item[1])
    if t == "canto":
        return _reparar_canto(m, item[1])
    if t == "acessorio":
        from nucleo import acessorios as ACC
        ACC.remover(m, e, item[1])
        return True
    if t == "aparo":
        return _reparar_aparo(m, item[1])
    if t == "convertida":
        from nucleo.esboco_modelo.regenerar import quebrar
        return bool(quebrar(m, [item[2]]))
    if t == "plano":                                      # plano por referências que sumiram: fica fixo onde está
        p = next((q for q in e.get("planos", []) if q.nome == item[1]), None)
        if p is None or not getattr(p, "refs", None):
            return False
        p.refs = None
        return True
    if t == "aresta":
        for ln in e.get("linhas", []):
            if ln["id"] == item[2]:
                ln.pop("ref_perfil", None)
        return True
    if t in ("membro", "barras"):
        from .itens import barras_do_item
        fs = barras_do_item(m, item) if t == "barras" else [f for f, b in m.barras.items() if b.get("_ref_perdida")]
        if t == "membro":
            from nucleo.arvore_modelo import chave_membro
            fs = [f for f in fs if ("membro",) + chave_membro(m, f) == tuple(item)]
        for f in fs:
            m.barras[f].pop("_ref_perdida", None)
        return bool(fs)
    if t == "secao":
        s, novo = m.secoes.get(item[1]), _material(m, None)
        if s is None or novo is None or s.get("Material") in m.materiais:
            return False
        s["Material"] = novo
        return True
    if t == "combo":
        d = m.combos.get(item[1])
        casos = set(m.padroes) | set(m.combos) | set(getattr(m, "casos", {}) or {})
        if d is not None:
            d["casos"] = [(q, f) for q, f in d["casos"] if q in casos or str(q).startswith("ACEL")]
        return d is not None
    if t == "chapa_carga":
        c = chapa(m, item[1])
        return c is not None and c.pop("carga", None) is not None
    if t in ("fixacao", "link"):
        from .excluir import _remover
        _remover(m, item)
        return True
    if t in ("nodal", "dist", "pontual", "carga_area"):
        return _reparar_cargas(m, item)
    return False


def opcoes_troca(m, item) -> list[str]:
    """Referências novas que dá para escolher para o item com erro (plano do esboço; esboço da chapa/furo)."""
    from nucleo.esboco import planos_do_modelo
    from nucleo.esboco_modelo import esbocos as ES
    if item[0] == "esboco":
        return [p.nome for p in planos_do_modelo(m)]
    if item[0] in ("chapa", "recurso_chapa"):
        return ES.nomes(esboco(m))
    return []


def trocar_referencia(m, item, novo: str) -> None:
    """Aponta o item para outra referência: esboço → outro plano (os pontos vão para o plano), chapa/furo → outro
    esboço (a chapa é refeita)."""
    from nucleo import chapas as CH
    e = esboco(m)
    if item[0] == "esboco":
        s = next(x for x in e["esbocos"] if x["nome"] == item[1])
        s.pop("_plano_perdido", None)
        _mover_esboco(m, s, novo, projetar=True)
        return
    c = chapa(m, item[1])
    if c is None:
        raise ValueError(f"{item[1]} não existe")
    if item[0] == "chapa":
        c["esboco"] = novo
    else:
        c["furos_esboco"][item[3]]["esboco"] = novo
    CH.reconstruir(m, c["nome"])
