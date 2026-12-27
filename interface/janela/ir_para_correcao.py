"""Ir para a correção (pedido de 23/dez: "depois de fazer uma análise e encontrar erro, permita ao clicar ele direcionar
para a aba ou recurso que precisa ser colocado ou editado para resolver o problema").

Cada item do Verificar modelo / Conferir entradas ({"nivel", "tipo", "texto", "nos", "barras"} de
nucleo/verificar_modelo.py, nucleo/conferir_entradas.py e nucleo/verificar_rigidez.py) e cada falha do Diagnóstico
({"tipo": "barra" | "cortante" | "tubo" | "flecha" | "abracadeira", "barra" | "no"}) ganha um ALVO: ``alvo(item)``
dá a chave e ``ALVOS[chave]`` = (onde vai — o texto da dica do botão —, função que leva lá). A função troca a aba da
faixa de comandos, abre o painel certo e já deixa os nós/barras do item escolhidos:

- fixação / mecanismo → 5 Fixações e cargas › Fixação com os nós suspeitos selecionados e realçados;
- liberações (rótulas) → as barras no painel Barras (liberações e molas);
- material → Materiais com as barras escolhidas; material sem Fy → o material no painel Materiais;
- perfil / seção (e carga em barra sem perfil) → Membro estrutural com as linhas dessas barras escolhidas;
- carga → Cargas no padrão do item (nós ou barras escolhidos); combinação → o editor da combinação; padrão fora
  de toda combinação → Norma e parâmetros (gerar as combinações de novo);
- concreto (armadura) → o diálogo da seção de concreto; sapata → o painel Sapata do nó;
- nós soltos / unidades do modelo → painel Nós; áreas → painel Áreas; link → Link;
- falha de barra no Diagnóstico → Membro estrutural da barra (trocar o perfil); abraçadeira → a abraçadeira.

``ir_para(j, item, preencher=None)`` executa (preencher(diálogo) → bool substitui o exec() dos diálogos modais nos
testes) e devolve a chave usada (None = o item não tem para onde ir)."""
from __future__ import annotations

import re

_PADRAO = re.compile(r"[Pp]adrão(?: de carga)? (\S+?):?\s")
_COMBO = re.compile(r"[Cc]ombinação (\S+?)[: ]")
_PERFIL = re.compile(r"^(?:Perfil|Seção de concreto|Seção|seção) (\S+?):")
_MATERIAL = re.compile(r"^[Mm]aterial (\S+?):")


def _aba(j, numero: str) -> None:
    """Mostra a aba da faixa cujo nome começa pelo número (as abas foram renumeradas e podem mudar de nome)."""
    cm = getattr(j, "cm", None)
    if cm is None:
        return
    nome = next((n for n in cm.paginas if n.split(" ", 1)[0] == numero), None)
    if nome:
        cm.mostrar(nome)


def _ids(j, item) -> tuple[list, list]:
    m = j.proj.sap
    nos = [n for n in item.get("nos") or [] if n in m.juntas]
    barras = [f for f in item.get("barras") or [] if f in m.barras]
    if not barras and item.get("barra") in m.barras:
        barras = [item["barra"]]
    if not nos and item.get("no") in m.juntas:
        nos = [item["no"]]
    return nos, barras


def _realcar(j, nos, barras) -> None:
    j.destaque = ("conferir", tuple(nos), tuple(barras)) if nos or barras else j.destaque


# ---- classificação ------------------------------------------------------------------------------------------------
def alvo(item: dict) -> str | None:
    """Chave de ALVOS para o item (None = nada a abrir)."""
    t, txt = item.get("tipo"), str(item.get("texto", ""))
    baixo = txt.lower()
    if item.get("alvo") in ALVOS:                                 # o próprio item diz (padrão fora das combinações)
        return item["alvo"]
    if t in ("barra", "cortante", "tubo", "flecha"):              # falhas do Diagnóstico
        return "perfil_barra"
    if t == "abracadeira":
        return "abracadeira"
    if t == "apoio":
        if baixo.startswith("mecanismo"):
            return "mecanismo"
        if "não deu para conferir" in baixo:
            return None
        if "sapata" in baixo:
            return "fixacao" if "não é apoio" in baixo else "sapata"
        return "cargas" if "recalque" in baixo else "fixacao"
    if t == "ligacao":
        return "liberacoes"
    if t == "carga":
        return "perfil" if "sem perfil ou material" in baixo else "cargas"
    if t == "caso":
        return "combinacao" if baixo.startswith("combinação") else "cargas"
    if t == "material":
        if baixo.startswith("seção de concreto"):
            return "concreto"
        return "material"
    if t == "secao":
        return "perfil"
    if t == "unidade":
        if baixo.startswith("material"):
            return "material_editar"
        if baixo.startswith("seção"):
            return "perfil"
        return "cargas" if baixo.startswith("padrão") else "nos"
    if t == "geometria":
        return "nos"
    if t == "modelo":
        return _alvo_validar(baixo)
    return None


def _alvo_validar(baixo: str) -> str | None:
    """Mensagens do validar() (nucleo/edicao/validacao.py)."""
    regras = (("modelo sem barras", "perfil"), ("nenhum apoio", "fixacao"), ("nenhum padrão", "cargas"),
              ("padrão ", "cargas"), ("combinação ", "combinacao"), ("link ", "link"), ("área", "areas"),
              ("seção de área", "areas"), ("material ", "material_editar"), ("seção ", "material"),
              ("barra ", "barras"))
    return next((k for ini, k in regras if baixo.startswith(ini)), None)


# ---- destinos ------------------------------------------------------------------------------------------------------
def _fixacao(j, item, preencher=None):
    nos, barras = _ids(j, item)
    _aba(j, "5")
    j.abrir_carga_clique("apoio")
    j.cc_definir_selecao(nos)
    _realcar(j, nos, barras)
    j.desenhar()


def _liberacoes(j, item, preencher=None):
    _, barras = _ids(j, item)
    _aba(j, "2")
    j.editor.editar("Barras", ("barras", barras) if barras else None)
    if barras:
        j.selecionar(barras[0])
    _realcar(j, *_ids(j, item))
    j.desenhar()


def _material(j, item, preencher=None):
    _, barras = _ids(j, item)
    _aba(j, "2")
    j.abrir_pm("material")
    if barras:
        j.pm.definir_selecao(barras)
    j.desenhar()


def _material_editar(j, item, preencher=None):
    m = j.proj.sap
    k = _MATERIAL.match(str(item.get("texto", "")))
    nome = k.group(1) if k and k.group(1) in m.materiais else None
    _aba(j, "2")
    j.editor.editar("Materiais", ("material", nome) if nome else None)


def _linhas_das_barras(j, barras) -> list[int]:
    from nucleo import esboco as S
    m = j.proj.sap
    S.linhas_das_barras(m)
    alvo_ = set(barras)
    return [k for k in range(len(j.esb.linhas)) if alvo_ & set(S.barras_das_linhas(m, [k]))]


def _perfil(j, item, preencher=None):
    """Membro estrutural (aba 2) com as linhas das barras do item já escolhidas."""
    _, barras = _ids(j, item)
    m = j.proj.sap
    perfil = next((m.barras[f].get("secao") for f in barras if m.barras[f].get("secao") in m.secoes), None)
    j.esb.sel = _linhas_das_barras(j, barras) if barras else []
    j.esb.abrir_membro(perfil)
    _aba(j, "2")
    return j.esb.sel


def _perfil_barra(j, item, preencher=None):
    """Falha de uma barra (Diagnóstico): seleciona a barra e abre o Membro estrutural dela para trocar o perfil."""
    _, barras = _ids(j, item)
    if barras:
        j.selecionar(barras[0])
    return _perfil(j, {"barras": barras})


def _cargas(j, item, preencher=None):
    m = j.proj.sap
    nos, barras = _ids(j, item)
    k = _PADRAO.search(str(item.get("texto", "")) + " ")
    p = k.group(1) if k and k.group(1) in m.padroes else None
    _aba(j, "5")
    j.abrir_carga_clique("dist" if barras and not nos else "no", p)
    j.cc_definir_selecao(barras if barras and not nos else nos)
    _realcar(j, nos, barras)
    j.desenhar()


def _combinacao(j, item, preencher=None):
    k = _COMBO.search(str(item.get("texto", "")) + " ")
    nome = k.group(1) if k and k.group(1) in j.proj.sap.combos else None
    _aba(j, "6")
    return j.nova_combinacao(nome, preencher=preencher)


def _norma(j, item, preencher=None):
    """Padrão fora de toda combinação: o painel Norma e parâmetros (Gerar combinações da norma) — 25/dez."""
    _aba(j, "2")
    return j.editor.editar("Norma")


def _concreto(j, item, preencher=None):
    from interface.janela import concreto_acoes as A
    k = _PERFIL.match(str(item.get("texto", "")))
    nome = k.group(1) if k and k.group(1) in j.proj.sap.secoes else None
    _aba(j, "4")
    if nome is None:
        return A.material(j, preencher)
    return A.secao(j, nome=nome, preencher=preencher)


def _sapata(j, item, preencher=None):
    from interface.janela import sapata_painel as SPP
    nos, _ = _ids(j, item)
    _aba(j, "4")
    return SPP.abrir(j, nos[0] if nos else None)


def _nos(j, item, preencher=None):
    nos, _ = _ids(j, item)
    _aba(j, "1")
    j.editor.editar("Nós", ("nos", nos) if nos else None)
    _realcar(j, nos, [])
    j.desenhar()


def _barras(j, item, preencher=None):
    nos, barras = _ids(j, item)
    if not barras:
        k = re.match(r"barra (\d+)", str(item.get("texto", "")))
        barras = [int(k.group(1))] if k and int(k.group(1)) in j.proj.sap.barras else []
    _aba(j, "2")
    j.editor.editar("Barras", ("barras", barras) if barras else None)


def _areas(j, item, preencher=None):
    _aba(j, "2")
    j.editor.editar("Áreas")


def _link(j, item, preencher=None):
    _aba(j, "5")
    j.abrir_pm("link")


def _abracadeira(j, item, preencher=None):
    nos, _ = _ids(j, item)
    _aba(j, "3")                                                  # Analisar abraçadeiras: aba 3 (23/dez)
    if nos:
        j.escolher_abracadeira(nos[0])
    return j.abracadeiras(preencher)


ALVOS = {
    "fixacao": ("5 Fixações e cargas › Fixação, com os nós do problema selecionados", _fixacao),
    "mecanismo": ("5 Fixações e cargas › Fixação, com os nós que se movem selecionados (confira também as "
                  "rótulas/liberações das barras realçadas)", _fixacao),
    "liberacoes": ("2 Perfil › painel Barras: rótulas, liberações e molas das barras do problema", _liberacoes),
    "material": ("2 Perfil › Materiais, com as barras do problema escolhidas", _material),
    "material_editar": ("2 Perfil › painel Materiais: o material do problema", _material_editar),
    "perfil": ("2 Perfil › Membro estrutural, com as linhas das barras do problema escolhidas", _perfil),
    "perfil_barra": ("2 Perfil › Membro estrutural da barra, para trocar o perfil", _perfil_barra),
    "cargas": ("5 Fixações e cargas › Cargas, no padrão do problema", _cargas),
    "combinacao": ("6 Análise e ajustes › Combinações: editar a combinação", _combinacao),
    "norma": ("2 Perfil › Norma e parâmetros: gerar as combinações da norma de novo", _norma),
    "concreto": ("4 Concreto › seção de concreto (armadura e materiais)", _concreto),
    "sapata": ("4 Concreto › Sapata do nó", _sapata),
    "nos": ("1 Esboço › painel Nós, com os nós do problema", _nos),
    "barras": ("2 Perfil › painel Barras, com a barra do problema", _barras),
    "areas": ("2 Perfil › painel Áreas", _areas),
    "link": ("5 Fixações e cargas › Link", _link),
    "abracadeira": ("3 Treliça e pau de carga › Analisar abraçadeiras, com a abraçadeira escolhida", _abracadeira),
    "cascas": ("6 Análise e ajustes › Configurar cascas, com as cascas do problema", lambda j, item, p=None:
               _cascas(j, item)),
}


def _cascas(j, item):
    """Casca solta / quase encostada: realça os nós e abre o Configurar cascas (tolerância de união, excluir)."""
    nos, barras = _ids(j, item)
    _realcar(j, nos, barras)
    _aba(j, "6")
    from interface.janela.casca_ribbon import abrir_config
    return abrir_config(j)


def destino(item: dict) -> str:
    """Texto da dica do botão: para onde ele leva (vazio = nada a abrir)."""
    k = alvo(item)
    return ALVOS[k][0] if k else ""


def ir_para(j, item: dict, preencher=None) -> str | None:
    """Leva à correção do item (aba + painel + seleção). Devolve a chave de ALVOS usada."""
    k = alvo(item)
    if k is None or not getattr(j, "proj", None):
        return None
    ALVOS[k][1](j, item, preencher)
    j.log(f"Ir para a correção: {ALVOS[k][0]}.")
    return k
