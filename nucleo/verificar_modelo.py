"""Verificar modelo (pedido de 22/dez: botão antes do Rodar que diz se o modelo está pronto): junta o Conferir
entradas (nucleo/conferir_entradas.py) e o que falta para a análise fazer sentido:

- fixação: pelo menos um apoio; os apoios juntos prendem as translações X, Y e Z e os giros (corpo rígido, por parte
  da estrutura — conferir_entradas.gdl_livres) e a estrutura não é mecanismo (matriz de rigidez sem modo nulo —
  nucleo/verificar_rigidez.py; pega apoios alinhados + rótulas, que davam deslocamentos de metros sem aviso);
- carga: pelo menos uma carga aplicada (nó, barra, área, recalque…). Só o peso próprio vale como carga (a análise
  roda e dá resultado), mas sai um aviso: nenhuma carga foi aplicada pelo usuário;
- material e seção: pelo menos um material e um perfil / treliça / chapa definidos E atribuídos; toda barra com
  seção, toda seção com material (as de área com espessura e material — validar);
- onde há carga: o nó carregado tem barra/área ligada (senão a carga some — erro do Conferir entradas) e a barra
  carregada tem perfil e material.

verificar(m) → itens no formato do Conferir entradas ({"nivel", "tipo", "texto", "nos", "barras"}), erros primeiro;
pronto(itens) → True quando não há erro. Sem Qt."""
from __future__ import annotations

from nucleo import conferir_entradas as CE
from nucleo.conferir_entradas import _item, _lista
from nucleo.sem_gc import sem_gc_em

BARRAS_RODAR = 1500          # ao Rodar, a rigidez só é conferida até aqui (~1 s; o botão confere sempre)
COM_RIGIDEZ_AREA = ("membrana", "placa", "casca")


def _substituidos(texto: str) -> bool:
    """Mensagens do validar() que este módulo repete com os nós/barras para destacar."""
    return (texto == "nenhum apoio definido" or texto == "nenhum padrão de carga"
            or (texto.startswith("barra ") and ": seção '" in texto)
            or (texto.startswith("seção ") and ": material '" in texto))


def _apoios(m) -> list[dict]:
    if m.restricoes:
        return []
    return [_item("erro", "apoio", "Nenhuma fixação (apoio): a estrutura fica solta no espaço. Use Fixação (aba 5) "
                  "e prenda as translações X, Y e Z em pelo menos um nó (ou em vários).")]


def _tem_carga(p) -> bool:
    return bool(p.nos or p.barras or p.pontos or getattr(p, "momentos", None) or getattr(p, "areas", None)
                or p.recalques or p.deformacoes
                or getattr(p, "curvaturas", None) or getattr(p, "distorcoes", None)
                or getattr(p, "temp_areas", None) or p.gerado)


def _cargas(m) -> list[dict]:
    if any(_tem_carga(p) for p in m.padroes.values()):
        return []
    if any(p.peso_proprio for p in m.padroes.values()):
        return [_item("aviso", "carga", "Só o peso próprio: nenhuma carga aplicada (nó, barra ou área). Se é isso "
                      "mesmo, pode rodar; senão use Cargas (aba 5).")]
    return [_item("erro", "carga", "Nenhuma carga aplicada (nem peso próprio): a análise daria tudo zero. Use "
                  "Cargas (aba 5) ou o peso próprio num padrão.")]


def _secao_ok(m, f) -> tuple[bool, bool]:
    """(tem seção definida, a seção tem material definido)."""
    s = m.secoes.get(m.barras[f].get("secao"))
    return s is not None, s is not None and s.get("Material") in m.materiais


def _materiais_secoes(m) -> list[dict]:
    out = []
    areas_rig = {k: a for k, a in m.areas.items()
                 if (m.secoes_area.get(a.get("secao")) or {}).get("tipo") in COM_RIGIDEZ_AREA}
    if not m.materiais:
        out.append(_item("erro", "material", "Nenhum material definido: escolha pelo menos um (Material, aba 2)."))
    if not m.secoes and not any(s.get("tipo") in COM_RIGIDEZ_AREA for s in m.secoes_area.values()):
        out.append(_item("erro", "secao", "Nenhum perfil / treliça / chapa definido: escolha pelo menos um (aba 2)."))
    sem_sec = [f for f in m.barras if not _secao_ok(m, f)[0]]
    if sem_sec:
        nomes = sorted({str(m.barras[f].get("secao")) for f in sem_sec})
        out.append(_item("erro", "secao", f"{len(sem_sec)} barra(s) sem perfil definido ({_lista(sem_sec)}; seção "
                         f"{_lista(nomes, 4)}) — escolha o perfil.", barras=sem_sec))
    por_sec: dict = {}
    for f, b in m.barras.items():
        por_sec.setdefault(b.get("secao"), []).append(f)
    for nome, s in m.secoes.items():
        if s.get("Material") not in m.materiais:
            fs = por_sec.get(nome, [])
            out.append(_item("erro", "material", f"Perfil {nome}: material '{s.get('Material')}' não definido"
                             + (f" — usado em {len(fs)} barra(s)" if fs else ""), barras=fs))
        c = s.get("Concreto") or {}
        falta = sorted({c[k] for k in ("aco_long", "aco_estribo") if c.get(k) and c[k] not in m.materiais})
        if falta:                                       # armadura de seção de concreto (o .$2k aponta RebarMatL)
            fs = por_sec.get(nome, [])
            out.append(_item("erro", "material", f"Seção de concreto {nome}: aço da armadura "
                             f"{', '.join(falta)} não definido (Material concreto, aba 4)", barras=fs))
    usados = {m.secoes[b["secao"]].get("Material") for b in m.barras.values() if b.get("secao") in m.secoes}
    usados |= {m.secoes_area[a["secao"]].get("Material") for a in areas_rig.values()}
    if m.materiais and (m.barras or areas_rig) and not usados & set(m.materiais):
        out.append(_item("erro", "material", "Nenhum material atribuído: as barras/chapas não usam nenhum dos "
                         "materiais definidos."))
    if (m.secoes or m.secoes_area) and not m.barras and not areas_rig:
        out.append(_item("erro", "secao", "Perfil definido mas não atribuído: o modelo não tem barras nem chapas."))
    return out


def _onde_ha_carga(m) -> list[dict]:
    """Barra carregada sem perfil/material; nó carregado só com barras sem perfil."""
    out, vistos = [], set()
    ruins = {f for f in m.barras if not all(_secao_ok(m, f))}
    if not ruins:
        return out
    por_no: dict = {}
    for f, b in m.barras.items():
        for k in ("i", "j"):
            por_no.setdefault(b[k], []).append(f)
    for nome, p in m.padroes.items():
        barras = sorted({c.barra for c in list(p.barras) + list(p.pontos) if c.barra in ruins})
        if barras:
            out.append(_item("erro", "carga", f"Padrão {nome}: carga em barra(s) sem perfil ou material "
                             f"({_lista(barras)}) — a carga não tem onde agir.", barras=barras))
        nos = sorted({j for j, _ in p.nos if por_no.get(j) and all(f in ruins for f in por_no[j])} - vistos)
        if nos:
            vistos.update(nos)
            fs = sorted({f for j in nos for f in por_no[j]})
            out.append(_item("erro", "carga", f"Padrão {nome}: carga no(s) nó(s) {_lista(nos)}, ligados só a barra(s) "
                             "sem perfil ou material.", nos, fs))
    return out


def _mecanismo(m, itens: list[dict], rigidez: bool) -> list[dict]:
    """Matriz de rigidez: só quando o resto da fixação e dos perfis está certo (senão a malha nem monta)."""
    bloqueia = {"apoio", "secao", "material"}
    if not rigidez or any(x["nivel"] == "erro" and (x["tipo"] in bloqueia or x["tipo"] == "modelo") for x in itens):
        return []
    from nucleo import verificar_rigidez as VR
    r = VR.mecanismos(m)
    if r is None:
        return [_item("aviso", "apoio", "Não deu para conferir a rigidez (modelo grande com casca/diafragma): o "
                      "mecanismo interno não foi verificado.")]
    return [_item("erro", "apoio", x["texto"], x["nos"], x["barras"]) for x in r]


@sem_gc_em
def verificar(m, rigidez: bool = True) -> list[dict]:
    """Conferir entradas + fixação, carga, material, perfil e mecanismo pela rigidez; erros primeiro."""
    itens = [x for x in CE.conferir(m) if not (x["tipo"] == "modelo" and _substituidos(x["texto"]))]
    itens = _apoios(m) + _cargas(m) + _materiais_secoes(m) + _onde_ha_carga(m) + itens
    itens += _mecanismo(m, itens, rigidez)
    from nucleo import casca_soltas as CS                       # casca solta / quase encostada (27/dez)
    cascas = CS.verificar(m)
    itens = [x for x in itens if not CS.coberto(x, cascas)] + cascas
    from nucleo.sapatas import avisos_modelo                     # sapatas sem apoio / sem pilar (22/dez)
    itens += [_item("aviso", "apoio", t, [j], []) for t, j in avisos_modelo(m)]
    return sorted(itens, key=lambda x: x["nivel"] != "erro")


def equilibrio(proj) -> list[dict]:
    """Rodadas já feitas em que a soma das reações não fecha com a soma das cargas (nucleo/equilibrio): erro — o
    resultado dessa análise não vale (23/dez)."""
    from nucleo.equilibrio import das_rodadas
    return [_item("erro", "carga", t) for t in das_rodadas(list(getattr(proj, "rodadas", {}).values()))]


def pronto(itens: list[dict]) -> bool:
    return not any(x["nivel"] == "erro" for x in itens)


def resumo(itens: list[dict]) -> str:
    """"Modelo pronto para rodar" / "… (2 aviso(s))" / "Corrija antes de rodar: 2 erro(s), 1 aviso(s)"."""
    if pronto(itens):
        na = len(itens)
        return "Modelo pronto para rodar" + (f" ({na} aviso(s) para olhar)" if na else "")
    ne = sum(x["nivel"] == "erro" for x in itens)
    return f"Corrija antes de rodar: {ne} erro(s), {len(itens) - ne} aviso(s)"
