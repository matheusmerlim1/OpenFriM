"""ler_sldprt(caminho): tudo o que se tira de um .SLDPRT sem o SOLIDWORKS — seções do contêiner, propriedades,
lista de corte, corpos e membros (eixo, comprimento e seção de cada corpo prismático).

O caminho da geometria é o Parasolid da partição (nucleo.sldprt.parasolid → topologia → membros), exato (vértices
e curvas do B-rep). Ligação membro ↔ item da lista de corte: pelo comprimento (LENGTH do item, ±0,5 mm) e,
havendo mais de um item com esse comprimento, pela quantidade (= nº de corpos de mesma seção e comprimento).

dados_leitor_sw(r) converte o resultado no dicionário que nucleo.leitor_sw.aplicar recebe do COM."""
from __future__ import annotations

from pathlib import Path

from . import container as C
from . import membros as M
from . import parasolid as X
from . import propriedades as PR
from . import topologia as T

TOL_COMP = 0.5          # mm — comprimento do corpo × LENGTH do item da lista de corte


_SIMPLES = frozenset((str, int, float, bool, type(None)))


def _limpo(v):
    """numpy → tipos do Python (para JSON). Tipos simples passam direto (16/dez: milhões de pontos → tempo)."""
    if type(v) in _SIMPLES:
        return v
    if isinstance(v, dict):
        return {k: _limpo(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [x if type(x) in _SIMPLES else list(x) if type(x) is list and all(type(y) in _SIMPLES for y in x)
                else _limpo(x) for x in v]
    if hasattr(v, "item") and not isinstance(v, (str, bytes)):
        return v.item()
    return v


PADRAO = ("I", "C", "L", "T", "Box", "Pipe", "O")     # formas de perfil: nunca chapa, mesmo curtas


def _tipo(m: dict) -> str:
    if not m.get("prismatico") or "secao" not in m:
        return "outro"
    s = m["secao"]
    curto = m["comprimento"] <= 0.5 * max(s["largura"], s["altura"])
    return "chapa" if curto and s["forma"] not in PADRAO else "membro"


def _chave(m: dict) -> tuple:
    s = m["secao"]
    return (round(m["comprimento"]), s["forma"], *sorted((round(s["largura"]), round(s["altura"]))))


def _ligar_corte(membros: list[dict], itens: list[dict]) -> None:
    """Membro ↔ item da lista de corte: mesmo comprimento; entre vários, o item cuja quantidade é o nº de corpos
    iguais (mesma seção e comprimento). Grava "perfil", "item_corte", "material" e "ligacao"."""
    grupos: dict[tuple, list] = {}
    for m in membros:
        grupos.setdefault(_chave(m), []).append(m)
    for lista in grupos.values():
        m0 = lista[0]
        cand = [it for it in itens if it["comprimento"] is not None and not it["excluido"]
                and abs(it["comprimento"] - m0["comprimento"]) <= TOL_COMP]
        mesma_qtd = [it for it in cand if it["quantidade"] == len(lista)]
        escolha, como = None, ""
        if len({it["descricao"] for it in mesma_qtd}) == 1:
            escolha, como = mesma_qtd[0], "comprimento e quantidade"
        elif len({it["descricao"] for it in cand}) == 1:
            escolha, como = cand[0], "comprimento"
        for m in lista:
            if escolha is not None:
                m.update(perfil=escolha["descricao"], item_corte=escolha["nome"], material=escolha["material"],
                         ligacao=como)
            elif cand:
                m["candidatos_corte"] = sorted({it["descricao"] for it in cand})


def geometria(secoes: dict[str, bytes], config: int = 0, progresso=None) -> tuple[dict, dict, list[str]]:
    """(cabeçalho Parasolid, {corpo: dados de membros.membro}, avisos) da configuração `config`."""
    sec = secoes.get(f"Contents/Config-{config}-Partition")
    if not sec:
        return {}, {}, [f"sem a seção Contents/Config-{config}-Partition (sem geometria)"]
    xt = X.particao(sec)
    cab = X.cabecalho(xt)
    if cab["tipo"] != "partition":
        return cab, {}, ["partição Parasolid não reconhecida"]
    corpos = T.corpos(X.nos(xt))
    return cab, M.membros(corpos, progresso), []


def ler_sldprt(caminho, config: int = 0, progresso=None) -> dict:
    """Lê o arquivo (só leitura) → {"arquivo", "secoes" [{nome, tam}], "documento", "propriedades",
    "propriedades_config", "lista_corte", "parasolid", "corpos" [todos], "membros" [tipo == membro],
    "chapas" [prisma curto: chapa], "avisos"}. Coordenadas em mm."""
    caminho = Path(caminho)
    lista = C.secoes(caminho.read_bytes())
    secoes = {s["nome"]: s["dados"] for s in lista}
    avisos = []
    if not lista:
        avisos.append("nenhuma seção encontrada (arquivo anterior ao SOLIDWORKS 2015 ou não é do SOLIDWORKS)")
    itens = PR.lista_corte(secoes)
    cab, geo, av = geometria(secoes, config, progresso)
    avisos += av
    corpos = []
    for i, m in geo.items():
        m = dict(m, corpo=i, tipo=_tipo(m))
        corpos.append(m)
        for a in m.get("avisos", ()):
            avisos.append(f"corpo {i}: {a}")
    membros = [m for m in corpos if m["tipo"] == "membro"]
    _ligar_corte(membros, [it for it in itens if it["config"] == config])
    return _limpo({"arquivo": str(caminho), "secoes": [{"nome": s["nome"], "tam": s["tam"]} for s in lista],
                   "documento": PR.documento(secoes), "propriedades": PR.propriedades_arquivo(secoes),
                   "propriedades_config": PR.propriedades_configuracoes(secoes), "lista_corte": itens,
                   "parasolid": cab, "corpos": corpos, "membros": membros,
                   "chapas": [m for m in corpos if m["tipo"] == "chapa"], "avisos": avisos})


def dados_leitor_sw(r: dict) -> dict:
    """Resultado de ler_sldprt → dicionário de nucleo.leitor_sw: um "membro" por (perfil, seção), com as suas
    barras. Perfil = descrição do item da lista de corte (ou "SEÇÃO <forma> <largura>x<altura>" se não ligou);
    a mesma descrição com seções diferentes (descrição genérica, item trocado) ganha as medidas no nome."""
    grupos: dict[tuple, dict] = {}
    curtos = 0
    for m in r["membros"]:
        s = m["secao"]
        if m.get("comprimento", 1e9) < max(s["largura"], s["altura"]):   # arruela, porca, anel: não é barra
            curtos += 1
            continue
        medidas = f"{s['largura']:g}x{s['altura']:g}"
        nome = m.get("perfil") or f"SEÇÃO {s['forma'] or 'G'} {medidas}"
        chave = (nome, s["forma"], round(s["A"]), *sorted((round(s["largura"]), round(s["altura"]))))
        g = grupos.setdefault(chave, {"recurso": nome, "perfil": nome, "biblioteca": "", "segs": m["segs"],
                                      "material": m.get("material", ""), "barras": []})
        g["barras"].append({"a": m["a"], "b": m["b"], "corte": m.get("corte", [])})
    por_nome: dict[str, int] = {}
    for (nome, *_r) in grupos:
        por_nome[nome] = por_nome.get(nome, 0) + 1
    for (nome, forma, _a, w, h), g in grupos.items():
        if por_nome[nome] > 1:
            g["recurso"] = g["perfil"] = f"{nome} ({forma} {w}x{h})"
    return {"arquivo": r["arquivo"], "material": r["propriedades"].get("Material", ""), "corpos": [],
            "membros": list(grupos.values()),
            "curtos": curtos}                                 # corpos mais curtos que a seção (fora do modelo)
