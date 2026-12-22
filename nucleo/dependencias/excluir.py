"""Excluir um item do modelo em três modos (o "Confirm Delete" do SOLIDWORKS):

- "dependentes": o item E todos os dependentes (diretos e transitivos) saem — do mais fundo para o item;
- "quebrar": só o item sai e os dependentes diretos ficam válidos e independentes (``reparar`` — o que isso faz em
  cada tipo está na docstring de nucleo/dependencias/reparar.py);
- "erro": só o item sai; os dependentes continuam apontando para ele e ficam com ERRO (``erros``) até serem
  corrigidos (editar, trocar a referência ou quebrar). Para o erro sobreviver ao que o modelo já limpa sozinho: o esboço
  de um plano excluído guarda o plano perdido; as barras de linhas excluídas ganham a marca "_ref_perdida" (só na
  memória: ao salvar e reabrir o .$2k a marca some e as barras ficam soltas, como no modo "quebrar").
Em qualquer modo saem junto os absorvidos (cargas nas barras que saem, recursos da chapa, links de nós soltos,
relações/cotas das linhas). Quem chama guarda o marco de desfazer antes (Ctrl+Z desfaz o conjunto)."""
from __future__ import annotations

from .grafo import dependentes
from .itens import barras_do_item, chapa, esboco
from .reparar import reparar

MODOS = {"dependentes": "Excluir também os dependentes",
         "quebrar": "Quebrar as referências (os dependentes ficam sem erro)",
         "erro": "Só o item (os dependentes ficam com erro até serem corrigidos)"}
ENTIDADES = ("linhas", "arcos", "pontos")


def _remover_plano(m, nome: str, com_entidades: bool) -> None:
    """Apaga o plano; as entidades dos esboços que estavam nele continuam com o nome dele (erro ou quebrar depois)."""
    from nucleo.esboco_modelo.plano_ref import excluir_plano
    e = esboco(m)
    guarda = [(o, o["plano"]) for t in ENTIDADES for o in e.get(t, []) if o.get("esboco") and o.get("plano") == nome]
    excluir_plano(m, nome, com_entidades)
    vivos = {id(o) for t in ENTIDADES for o in e.get(t, [])}
    for o, pl in guarda:
        if id(o) in vivos:
            o["plano"] = pl


def _remover_entidade(m, item) -> None:
    from nucleo.relacoes.operacoes import limpar_referencias
    e = esboco(m)
    chave = "arcos" if item[0] == "arco" else "linhas"
    e[chave] = [o for o in e.get(chave, []) if o["id"] != item[2]]
    limpar_referencias(e)


def _remover_carga(m, item) -> None:
    pad = m.padroes.get(item[1])
    lst = None if pad is None else {"nodal": pad.nos, "dist": pad.barras, "pontual": pad.pontos,
                                    "carga_area": getattr(pad, "areas", [])}[item[0]]
    if lst is not None and item[2] < len(lst):
        lst.pop(item[2])


def _remover(m, item, com_entidades: bool = False) -> None:
    """Tira só o item (tolerante: item que já saiu não é erro)."""
    from nucleo import acessorios as ACC, aparar_perfil as AP, cantos as K, chapas as CH, modelador as M
    from nucleo import trelica3d as T3
    from nucleo.arvore_modelo import excluir_barras
    from nucleo.esboco_modelo import esbocos as ES
    t, e = item[0], esboco(m)
    if t == "plano":
        _remover_plano(m, item[1], com_entidades)
    elif t == "esboco":
        ES.remover(e, item[1])
    elif t == "chapa" and chapa(m, item[1]) is not None:
        CH.remover(m, item[1])
    elif t == "recurso_chapa":
        c = chapa(m, item[1])
        if c is not None and item[3] < len(c.get(item[2]) or []):
            c[item[2]] = [x for k, x in enumerate(c[item[2]]) if k != item[3]]
            try:
                CH.reconstruir(m, c["nome"])
            except (ValueError, KeyError, IndexError, AttributeError, TypeError):
                pass
    elif t == "trelica" and any(x["nome"] == item[1] for x in T3.lista(e)):
        T3.apagar(m, item[1])
    elif t == "acessorio":
        ACC.remover(m, e, item[1])
    elif t == "canto":
        K.remover(m, e, item[1])
    elif t == "aparo":
        AP.remover(m, e, item[1])
    elif t in ("membro", "membros", "barras"):
        excluir_barras(m, barras_do_item(m, item))
    elif t == "secao":
        m.secoes.pop(item[1], None)
    elif t == "material":
        m.materiais.pop(item[1], None)
    elif t == "fixacao":
        if item[1] in m.juntas:
            M.definir_apoio(m, item[1], M.APOIOS["Livre"])
        m.restricoes.pop(item[1], None)
    elif t == "link":
        M.remover_link(m, item[1])
    elif t == "sapata":
        getattr(m, "sapatas", {}).pop(item[1], None)
    elif t in ("nodal", "dist", "pontual", "carga_area"):
        _remover_carga(m, item)
    elif t == "peso_proprio" and item[1] in m.padroes:
        m.padroes[item[1]].peso_proprio = 0.0
    elif t == "combo":
        m.combos.pop(item[1], None)
    elif t == "padrao":
        m.padroes.pop(item[1], None)
    elif t == "area":
        from nucleo.edicao.areas import remover_area
        remover_area(m, item[1])
    elif t in ("linha", "arco", "aresta"):
        _remover_entidade(m, item)
    elif t == "chapa_carga" and chapa(m, item[1]) is not None:
        chapa(m, item[1]).pop("carga", None)


def _preparar(m, item, deps, modo: str) -> None:
    """Antes de tirar o item sem os dependentes: guarda o que o erro (ou o quebrar) vai precisar depois."""
    e = esboco(m)
    if item[0] == "plano":
        from nucleo.esboco import planos_do_modelo
        p = next((q for q in planos_do_modelo(m) if q.nome == item[1]), None)
        for s in e.get("esbocos", []):
            if p is not None and s["plano"] == item[1]:
                s["_plano_perdido"] = (p.origem.copy(), p.u.copy(), p.v.copy())
    if modo != "erro" or item[0] not in ("esboco", "linha"):
        return
    ref = f"a linha do {item[1]}" if item[0] == "esboco" else f"a linha L{item[2]} do {item[1]}"
    for d in deps:
        if d.get("nivel") == 1 and d["item"][0] == "barras":
            for f in d["item"][1]:
                if f in m.barras:
                    m.barras[f]["_ref_perdida"] = ref


def excluir(m, item, modo: str = "erro") -> dict:
    """Exclui o item no modo dado (MODOS). Devolve {"item", "modo", "dependentes"} (os dependentes de antes)."""
    if modo not in MODOS:
        raise ValueError(f"modo de exclusão inválido: {modo}")
    item = tuple(item)
    deps = dependentes(m, item)
    if modo == "dependentes":
        for d in reversed(deps):
            if not d["absorvido"]:
                _remover(m, d["item"], True)
        _remover(m, item, True)
    else:
        _preparar(m, item, deps, modo)
        _remover(m, item, False)
        if modo == "quebrar":
            for d in deps:
                if d.get("nivel") == 1 and not d["absorvido"]:
                    reparar(m, d["item"])
    return {"item": item, "modo": modo, "dependentes": deps}
