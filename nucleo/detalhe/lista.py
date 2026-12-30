"""Lista de corte da folha de conjunto: a mesma da Lista de material (nucleo/lista_material: peças iguais — mesmo
perfil, material e comprimento a menos de 1 mm — num item só), nas colunas da folha:
Item | Qtd. | Título | Comprimento (mm) | Material | Massa (kg) (massa de UMA peça, como a lista do SOLIDWORKS) e uma
linha de total com a massa de tudo (a mesma do carimbo).

Cada item tem uma chave estável (perfil + comprimento, ou tipo + título) para os balões: se o modelo mudar e o item
continuar existindo, o balão editado pelo usuário continua no mesmo item, mesmo que o número mude."""
from __future__ import annotations

from dataclasses import dataclass, field

from nucleo import idioma as I

COLUNAS = ("Item", "Qtd.", "Título", "Comprimento (mm)", "Material", "Massa (kg)")
# rodapé da tabela: comprimento de corte (como o SOLIDWORKS: aparado nos encaixes — nucleo/detalhe/comprimento_corte)
# ou, com a opção "eixo", o do eixo entre nós (o da Lista de material)
NOTA = "Comprimento de corte: aparado na face da peça em que a barra chega (fibra mais longa)"
NOTA_EIXO = "Comprimento entre nós (eixo das barras); o corte real desconta os encaixes nas outras peças"
NOTA_AUX = "Fora da lista (elementos de cálculo, não fabricados)"


@dataclass
class ItemCorte:
    numero: int
    chave: str
    qtd: int
    titulo: str
    comprimento: float | None
    material: str
    massa: float | None                     # de uma peça
    massa_total: float | None
    barras: list = field(default_factory=list)


@dataclass
class ListaCorte:
    itens: list
    massa_total: float
    por_barra: dict                         # barra → número do item
    auxiliares: list = field(default_factory=list)   # [(título, qtd, motivo)] — nucleo/detalhe/auxiliares
    por_no: dict = field(default_factory=dict)        # ("Chumbador"/"Placa"/"Bloco", nó) → nº (lista_base)

    def linhas(self) -> list[list[str]]:
        """Linhas de texto da tabela (sem cabeçalho), com a de total no fim."""
        out = [[str(it.numero), str(it.qtd), it.titulo, _comp(it.comprimento), it.material, _num(it.massa, 1)]
               for it in self.itens]
        if out:
            out.append(["", "", I.t("Total"), "", "", _num(self.massa_total, 1)])
        return out

    def rodape_aux(self) -> str:
        """Linha do rodapé com os elementos de cálculo que ficaram fora ("" sem nenhum)."""
        if not self.auxiliares:
            return ""
        return I.t(NOTA_AUX) + ": " + "; ".join(f"{t} × {q}" for t, q, _ in self.auxiliares)

    def item(self, chave: str) -> ItemCorte | None:
        return next((it for it in self.itens if it.chave == chave), None)


def _num(v, casas: int) -> str:
    if v is None:
        return ""
    return f"{float(v):.{casas}f}".replace(".", I.decimal())


def _comp(v) -> str:
    """Comprimento como na lista do SOLIDWORKS: inteiro sem casas ("2500"), senão 1 casa ("860,2")."""
    if v is None:
        return ""
    return str(round(float(v))) if abs(float(v) - round(float(v))) < 0.05 else _num(v, 1)


def _sem_repetir(t: str) -> str:
    """"Perfil U U 3 x 1/8" → "Perfil U 3 x 1/8" (a forma repetida no nome do perfil)."""
    ps = t.split(" ")
    return " ".join(p for k, p in enumerate(ps) if k == 0 or p != ps[k - 1])


def chave_item(it: dict) -> str:
    if it["tipo"] == "perfil":
        return f"perfil|{it['secao']}|{it['nome']}|{round(float(it['L']))}"
    from nucleo.lista_material_tabela import titulo
    L = it.get("L")
    return f"{it['tipo']}|{titulo(it)}|{'' if L is None else round(float(L))}"


def _titulo(it: dict, titulo) -> str:
    """Perfil com nome nominal em polegadas: "Tubo Ø 1.1/2\" x 3/16\"" (nucleo/detalhe/nominal); senão o da Lista de
    material, sem a forma repetida."""
    if it["tipo"] == "perfil":
        from nucleo.detalhe.nominal import nominal
        dim = nominal(it.get("forma"), it.get("perfil"), float(it.get("t3") or 0), float(it.get("tw") or 0))
        if dim:
            return _sem_repetir(f"{I.t(it['nome'])} {dim}")
    return _sem_repetir(titulo(it))


def lista_corte(m, barras=None, eixo: bool = False) -> ListaCorte:
    """Itens de corte do modelo (barras = só estas; None = todas). eixo = comprimento entre nós (o da Lista de
    material); senão o de corte (aparado nos encaixes: peças iguais só com o mesmo comprimento de corte).
    Elementos de cálculo (links rígidos, material sem peso, cabos/lingas — nucleo/detalhe/auxiliares) ficam fora
    dos itens e da massa; vão só em `auxiliares` (rodapé)."""
    from nucleo.detalhe.auxiliares import classificador
    from nucleo.lista_material import lista
    from nucleo.lista_material_tabela import titulo
    res = lista(m, juntar="continuo")             # peças físicas: o pilar contínuo é uma peça (como no SOLIDWORKS)
    motivo_item = classificador(m)
    pcs = [p for p in res["pecas"] if not motivo_item(p)]
    its = [it for it in res["itens"] if not motivo_item(it)] if eixo else _itens_corte(m, pcs)
    sel = None if barras is None else set(barras)
    itens, por_barra, total, aux = [], {}, 0.0, {}
    for p in res["pecas"]:
        mt = motivo_item(p)
        if mt and (sel is None or sel.intersection(p.get("barras") or ())):
            k = (_titulo(p, titulo), mt)
            aux[k] = aux.get(k, 0) + int(p["qtd"])
    for it in its:
        bs = list(it.get("barras") or [])
        if sel is not None:
            if it["tipo"] != "perfil" or not sel.intersection(bs):
                continue
        n = len(itens) + 1
        mt = it.get("massa_total")
        total += float(mt or 0.0)
        mat = str(it.get("material") or "")
        itens.append(ItemCorte(n, chave_item(it), int(it["qtd"]), _titulo(it, titulo), it.get("L"), mat,
                               it.get("massa"), mt, bs))
        for f in bs:
            por_barra[f] = n
    por_no: dict = {}
    if sel is None:                     # peças da base: chumbador (nº), placa e bloco (nucleo/detalhe/lista_base)
        from nucleo.detalhe.lista_base import completar
        total += completar(m, res["pecas"], its, itens, por_no)
    return ListaCorte(itens, total, por_barra, [(t, q, mt) for (t, mt), q in aux.items()], por_no)


def _itens_corte(m, pecas: list[dict]) -> list[dict]:
    """Itens da lista com o comprimento de corte de cada peça de perfil (massa e área na mesma proporção)."""
    from nucleo.detalhe.comprimento_corte import recuos
    from nucleo.lista_material import agrupar
    perf = [p for p in pecas if p["tipo"] == "perfil"]
    novas = []
    for p, r in zip(perf, recuos(m, [p["barras"] for p in perf])):
        L = float(p["L"] or 0.0)
        Lc = max(L - r, 0.1 * L)
        k = Lc / L if L > 0 else 1.0
        novas.append(dict(p, L=Lc, massa=p["massa"] * k, area=p["area"] * k))
    its = agrupar(novas + [p for p in pecas if p["tipo"] != "perfil"])
    for it in its:
        q = it["qtd"]
        it["massa_total"] = None if it.get("massa") is None else it["massa"] * q
    return its


def titulo_secao(m, secao: str) -> str:
    """Título do perfil sem o nome da peça ("Tubo Ø 101,6 × 2", "Perfil U 3 x 1/8") — lista consolidada."""
    from nucleo.lista_material_tabela import titulo_consolidado
    s = m.secoes.get(secao) or {}
    g = {"tipo": "perfil", "forma": str(s.get("Shape") or ""), "perfil": str(s.get("Perfil") or secao),
         "t3": float(s.get("t3") or 0.0), "tw": float(s.get("tw") or 0.0)}
    from nucleo.lista_material import NOMES_FORMA
    from nucleo.detalhe.nominal import nominal
    dim = nominal(g["forma"], g["perfil"], g["t3"], g["tw"])
    if dim:
        return _sem_repetir(f"{I.t(NOMES_FORMA.get(g['forma'], 'Perfil'))} {dim}")
    return _sem_repetir(titulo_consolidado(g))
