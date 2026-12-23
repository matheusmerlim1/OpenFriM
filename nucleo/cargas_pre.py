"""Cargas pré-estabelecidas (pedido de 22/dez: "coloque normas tb, cargas pré estabelecidas tudo"): biblioteca de
cargas padrão de edificações e estruturas industriais — pesos específicos dos materiais, sobrecargas de uso, cargas
permanentes típicas, cargas em guarda-corpo e o vento simplificado da NBR 6123. Genérica: serve a modelo de concreto
e de aço. A aplicação (conversões, barras/nós/áreas) fica em nucleo/cargas_pre_calc.py.

Origem dos números (texto das normas no acervo do Projeto Uva; descrições nossas, só valor + item):
- ABNT NBR 8800:2008 4.5.2.9 e) (aço, ρa) e 4.5.3.1 e), 4.5.3.2 (concreto, ρc);
- concreto armado e simples (decisão do usuário de 23/dez, "segue a norma"): ABNT NBR 6118 8.2.2 — ρ = 2 500 kg/m³
  (armado) e 2 400 kg/m³ (simples), os mesmos da NBR 8800 4.5.3.1 e), adotados como 25 e 24 kN/m³, como o γ do
  material concreto do programa (nucleo/concreto/materiais.GAMA_CONCRETO). A NBR 6118 não está no acervo do
  Projeto Uva: o item é citado pelo número;
- ABNT NBR 7190-1:2022 Tabela 2 (madeira, classes D20 a D60, densidade a 12 %);
- Petrobras N-2891 Rev. A 6.3 (fluido de teste hidrostático); N-1602 Rev. C 5.6.2 e 5.6.3 a) (paralelepípedo de
  rocha, bloco de concreto intertravado);
- ABNT NBR 14718:2019 Tabela 1 (carga horizontal de uso em guarda-corpo);
- as cargas de nucleo/cargas_norma (NBR 8800 Anexo B, ISO 14122, DNV-OS-C101, ABS, N-0279, NR-18…) entram aqui
  sem repetir o número: o valor sai da própria CargaNorma.
A ABNT NBR 6120 (pesos e sobrecargas de edificações) NÃO está no acervo: os itens de ocupação de edifício, alvenarias,
solos e revestimentos entram como "valor típico — ajustar" (tipico=True), para o usuário conferir e editar."""
from __future__ import annotations

from dataclasses import asdict, dataclass

G = 9.80665                                   # m/s²: kg/m³ × g / 1000 = kN/m³

PESOS, USO, PERMANENTES, GUARDA, VENTO, MEUS = ("Pesos específicos dos materiais", "Sobrecargas de uso",
                                                "Cargas permanentes típicas", "Guarda-corpo e periferia",
                                                "Vento (NBR 6123)", "Meus itens")
CATEGORIAS = (PESOS, USO, PERMANENTES, GUARDA, VENTO, MEUS)
UNIDADES = ("kN/m³", "kN/m²", "kN/m", "kN")
TIPICO = "valor típico — ajustar"
SEM_6120 = "ABNT NBR 6120 fora do acervo: confira o valor na norma"


@dataclass(frozen=True)
class ItemCarga:
    id: str
    categoria: str
    sub: str
    titulo: str
    valor: float
    unidade: str                    # kN/m³ (× espessura), kN/m², kN/m, kN
    padrao: str = "DEAD"            # padrão sugerido: DEAD (permanente), LIVE (sobrecarga), WIND (vento)
    norma: str = ""
    item: str = ""
    tipico: bool = False            # sem fonte no acervo: valor típico para o usuário ajustar
    nota: str = ""
    espessura: float = 0.0          # m (itens em kN/m³ usados como camada: revestimento, enchimento)
    direcao: str = "Gravity"

    def fonte(self) -> str:
        if self.tipico:
            return TIPICO
        return f"{self.norma}, {self.item}" if self.item else self.norma


def _kg(rho: float) -> float:
    return round(rho * G / 1e3, 3)


def _pe(i, sub, titulo, rho=None, kn=None, norma="", item="", nota="", esp=0.0, tipico=False):
    v = _kg(rho) if rho is not None else float(kn)
    if rho is not None:
        nota = (f"ρ = {rho:,.0f} kg/m³ × g = {v:.2f} kN/m³".replace(",", " ").replace(".", ",")
                + (". " + nota if nota else ""))
    return ItemCarga(i, PESOS, sub, titulo, v, "kN/m³", "DEAD", norma, item, tipico, nota, esp)


def _tip(i, cat, sub, titulo, valor, un, padrao="DEAD", nota="", esp=0.0, direcao="Gravity"):
    return ItemCarga(i, cat, sub, titulo, float(valor), un, padrao, "", "", True, nota, esp, direcao)


CONC, METAL, MAD, FLU, ALV, SOLO, REV = ("Concreto", "Aço e metais", "Madeira", "Água e fluidos",
                                         "Alvenarias e argamassas", "Solos e agregados", "Pisos e pavimentos")
NBR8800, NBR7190, NBR6118 = "ABNT NBR 8800:2008", "ABNT NBR 7190-1:2022", "ABNT NBR 6118:2023"
NOTA_6118 = ("ρ = {} kg/m³ (NBR 6118 8.2.2 e NBR 8800 4.5.3.1 e)) adotado como {} kN/m³, o mesmo γ do material "
             "concreto do programa")
_MATERIAIS = [
    _pe("pe-concreto-armado", CONC, "Concreto armado", kn=25.0, norma=NBR6118, item="8.2.2",
        nota=NOTA_6118.format("2 500", "25")),
    _pe("pe-concreto-simples", CONC, "Concreto simples (sem armadura)", kn=24.0, norma=NBR6118, item="8.2.2",
        nota=NOTA_6118.format("2 400", "24")),
    _pe("pe-concreto-leve", CONC, "Concreto de baixa densidade (máximo)", rho=2200, norma=NBR8800, item="4.5.3.2",
        nota="faixa da norma: 1 500 a 2 200 kg/m³ sem armadura; ajuste ao traço"),
    _pe("pe-aco", METAL, "Aço estrutural", rho=7850, norma=NBR8800, item="4.5.2.9 e)"),
    *[_pe(f"pe-madeira-{c.lower()}", MAD, f"Madeira nativa classe {c} (12 % de umidade)", rho=r, norma=NBR7190,
          item="Tabela 2") for c, r in (("D20", 500), ("D30", 625), ("D40", 750), ("D50", 850), ("D60", 1000))],
    _pe("pe-fluido-teste", FLU, "Fluido de teste hidrostático (tubulação)", kn=10.0,
        norma="Petrobras N-2891 Rev. A", item="6.3", nota="salvo outro valor da disciplina de tubulação"),
    _pe("pe-agua", FLU, "Água", kn=10.0, tipico=True, nota=SEM_6120),
    _pe("pe-paralelepipedo", REV, "Paralelepípedo de granito/rocha (mínimo)", kn=23.5,
        norma="Petrobras N-1602 Rev. C", item="5.6.2", esp=0.15),
    _pe("pe-bloco-intertravado", REV, "Bloco de concreto intertravado", kn=15.7, norma="Petrobras N-1602 Rev. C",
        item="5.6.3 a)", esp=0.08),
    _pe("pe-argamassa", ALV, "Argamassa de cimento e areia", kn=21.0, tipico=True, nota=SEM_6120, esp=0.03),
    _pe("pe-bloco-ceramico", ALV, "Alvenaria de bloco cerâmico vazado", kn=13.0, tipico=True, nota=SEM_6120,
        esp=0.14),
    _pe("pe-bloco-concreto", ALV, "Alvenaria de bloco de concreto vazado", kn=14.0, tipico=True, nota=SEM_6120,
        esp=0.14),
    _pe("pe-tijolo-macico", ALV, "Alvenaria de tijolo maciço", kn=18.0, tipico=True, nota=SEM_6120, esp=0.115),
    _pe("pe-solo", SOLO, "Solo compactado (aterro)", kn=18.0, tipico=True, nota=SEM_6120 + "; use a sondagem"),
    _pe("pe-brita", SOLO, "Brita", kn=17.0, tipico=True, nota=SEM_6120),
    _pe("pe-areia", SOLO, "Areia seca", kn=17.0, tipico=True, nota=SEM_6120),
    _pe("pe-contrapiso", REV, "Contrapiso / regularização", kn=21.0, tipico=True, nota=SEM_6120, esp=0.04),
    _pe("pe-ceramica", REV, "Piso cerâmico com argamassa de assentamento", kn=18.0, tipico=True, nota=SEM_6120,
        esp=0.02),
]

EDIF, COB, PLAT, CONC_P, OFF = ("Edificações", "Coberturas", "Plataformas, passarelas e escadas",
                                "Cargas concentradas mínimas", "Offshore (convés)")
_USO_TIPICO = [
    _tip("uso-escritorio", USO, EDIF, "Escritórios", 2.5, "kN/m²", "LIVE", SEM_6120),
    _tip("uso-residencia", USO, EDIF, "Residências — dormitórios, sala, cozinha", 1.5, "kN/m²", "LIVE", SEM_6120),
    _tip("uso-corredor", USO, EDIF, "Corredores de uso comum", 3.0, "kN/m²", "LIVE", SEM_6120),
    _tip("uso-escada-edif", USO, EDIF, "Escadas de edifício (uso comum)", 3.0, "kN/m²", "LIVE", SEM_6120),
    _tip("uso-garagem", USO, EDIF, "Garagem de veículos leves", 3.0, "kN/m²", "LIVE", SEM_6120),
    _tip("uso-deposito", USO, EDIF, "Depósito (geral)", 5.0, "kN/m²", "LIVE",
         SEM_6120 + "; depende do material: γ × altura de empilhamento"),
    _tip("uso-casa-maquinas", USO, EDIF, "Casa de máquinas (elevadores)", 7.5, "kN/m²", "LIVE", SEM_6120),
    _tip("uso-passarela-pedestre", USO, PLAT, "Passarela de pedestres (edificação)", 5.0, "kN/m²", "LIVE", SEM_6120),
    _tip("uso-piso-industrial", USO, EDIF, "Piso industrial leve", 5.0, "kN/m²", "LIVE",
         SEM_6120 + "; equipamentos e empilhadeiras: valor do processo"),
]
FORRO, PISO, DIV, TELHA, METAL_P, TUBO = ("Forros e impermeabilização", "Revestimentos de piso", "Divisórias",
                                         "Telhas", "Pisos metálicos", "Tubulação e bandejamento")
_PERM_TIPICO = [
    _tip("perm-forro-gesso", PERMANENTES, FORRO, "Forro de gesso", 0.25, "kN/m²"),
    _tip("perm-forro-mineral", PERMANENTES, FORRO, "Forro de fibra mineral com estrutura", 0.10, "kN/m²"),
    _tip("perm-impermeabilizacao", PERMANENTES, FORRO, "Impermeabilização com proteção mecânica", 1.0, "kN/m²"),
    _tip("perm-divisoria-leve", PERMANENTES, DIV, "Divisória leve (gesso acartonado) por área de piso", 0.5,
         "kN/m²", nota="carga equivalente em área de piso"),
    _tip("perm-divisoria-linha", PERMANENTES, DIV, "Parede de gesso acartonado (por metro, pé-direito 3 m)",
         1.5, "kN/m", nota="ou: γ da alvenaria × espessura × altura"),
    _tip("perm-telha-aco", PERMANENTES, TELHA, "Telha de aço trapezoidal", 0.10, "kN/m²",
         nota="conferir no catálogo do fabricante (espessura)"),
    _tip("perm-telha-sanduiche", PERMANENTES, TELHA, "Telha sanduíche (aço + isolante)", 0.15, "kN/m²",
         nota="conferir no catálogo do fabricante"),
    _tip("perm-telha-fibrocimento", PERMANENTES, TELHA, "Telha de fibrocimento ondulada", 0.25, "kN/m²",
         nota="incluindo sobreposição; conferir no catálogo"),
    _tip("perm-grating", PERMANENTES, METAL_P, "Piso de grade (grating) de aço", 0.40, "kN/m²",
         nota="conferir no catálogo pela barra portante"),
    _tip("perm-chapa-xadrez", PERMANENTES, METAL_P, "Chapa xadrez 1/4\" (6,35 mm)", 0.50, "kN/m²",
         nota="ρ do aço × espessura com relevo"),
    _tip("perm-tubulacao-linha", PERMANENTES, TUBO, "Tubulação típica (por metro de viga)", 2.0, "kN/m",
         nota="ajustar pelas linhas reais (cheias)"),
    _tip("perm-bandeja-cabos", PERMANENTES, TUBO, "Bandeja de cabos (eletrocalha) cheia", 0.5, "kN/m",
         nota="ajustar pela ocupação da bandeja"),
    _tip("perm-guarda-corpo-peso", PERMANENTES, TUBO, "Peso de guarda-corpo tubular (por metro)", 0.3, "kN/m",
         nota="ou use a ferramenta Guarda-corpo (peso real)"),
]
NBR14718 = "ABNT NBR 14718:2019"
_GUARDA = [
    ItemCarga("gc-14718-privativo", GUARDA, "ABNT NBR 14718 (carga horizontal de uso)",
              "Uso privativo/áreas técnicas — até 6 pavimentos, regiões I–III", 0.40, "kN/m", "LIVE", NBR14718,
              "Tabela 1", nota="mais pavimentos e regiões IV–V: até 1,0 kN/m (Tabela 1)", direcao="X"),
    ItemCarga("gc-14718-coletivo-medio", GUARDA, "ABNT NBR 14718 (carga horizontal de uso)",
              "Uso coletivo, médio tráfego (até 2 500 pessoas)", 1.0, "kN/m", "LIVE", NBR14718, "Tabela 1",
              direcao="X"),
    ItemCarga("gc-14718-coletivo-alto", GUARDA, "ABNT NBR 14718 (carga horizontal de uso)",
              "Uso coletivo, alto tráfego (mais de 2 500 pessoas)", 1.8, "kN/m", "LIVE", NBR14718, "Tabela 1",
              direcao="X"),
]
VENTO_ITEM = ItemCarga("vento-nbr6123", VENTO, "Pressão do vento", "Pressão do vento q × Cp (simplificado)", 0.0,
                       "kN/m²", "WIND", "ABNT NBR 6123:1988", "4.2, 5.3.3, Tabelas 1 e 2",
                       nota="Vk = V0·S1·S2·S3; q = 0,613·Vk² (N/m²); pressão = Cp × q", direcao="X")

# cargas de nucleo/cargas_norma que entram na biblioteca: id → (categoria, subcategoria, padrão sugerido)
_DE_NORMA = {"nbr8800-cobertura": (USO, COB, "LIVE"), "nbr8800-laje-construcao": (USO, EDIF, "LIVE"),
             "iso14122-2-distribuida": (USO, PLAT, "LIVE"), "iso14122-3-escada-leve": (USO, PLAT, "LIVE"),
             "iso14122-3-escada-pesada": (USO, PLAT, "LIVE"), "abs-ergo-passarela-distribuida": (USO, PLAT, "LIVE"),
             "abs-ergo-plataforma-distribuida": (USO, PLAT, "LIVE"), "n0279-plataforma": (USO, PLAT, "LIVE"),
             "n0279-piso": (USO, PLAT, "LIVE"), "n0279-escada": (USO, PLAT, "LIVE"),
             "n0279-peso-piso": (PERMANENTES, METAL_P, "DEAD"), "n0279-tubulacao": (PERMANENTES, TUBO, "DEAD"),
             "iso14122-2-pontual": (USO, CONC_P, "LIVE"), "iso14122-3-degrau": (USO, CONC_P, "LIVE"),
             "abs-ergo-passarela-pontual": (USO, CONC_P, "LIVE"), "abs-ergo-plataforma-pontual": (USO, CONC_P, "LIVE"),
             "abs-ergo-escada-vertical": (USO, CONC_P, "LIVE"), "f1166-escada": (USO, CONC_P, "LIVE"),
             "nr18-travessao-superior": (GUARDA, "NR-18 (proteção de periferia)", "LIVE"),
             "nr18-travessao-intermediario": (GUARDA, "NR-18 (proteção de periferia)", "LIVE"),
             "nr18-rodape": (GUARDA, "NR-18 (proteção de periferia)", "LIVE"),
             "abs-ergo-passarela-guarda-corpo": (GUARDA, "Força pontual no corrimão", "LIVE"),
             "abs-ergo-plataforma-guarda-corpo": (GUARDA, "Força pontual no corrimão", "LIVE"),
             "abs-ergo-escada-corrimao": (GUARDA, "Força pontual no corrimão", "LIVE")}


def _das_normas() -> list[ItemCarga]:
    """Itens tirados de nucleo/cargas_norma: kN/m² (largura de influência 1 m), kN/m fixo ou força fixa (kN)."""
    from nucleo import cargas_norma as CN
    out = []
    for c in CN.CARGAS:
        chaves = {p.chave for p in c.parametros}
        if c.id in _DE_NORMA:
            cat, sub, pad = _DE_NORMA[c.id]
        elif c.id.startswith("dnv-c101-"):
            cat, sub, pad = USO, OFF, "LIVE"
        else:
            continue                                   # depende do vão (N-2891, ISO 7.3): fica no painel Cargas
        base = dict(categoria=cat, sub=sub, padrao=pad, norma=c.norma, item=c.item, nota=c.explicacao,
                    direcao=c.direcao)
        if c.id.startswith("dnv-c101-"):
            q = CN.calcular(c, 1000.0, {"tipo_dnv": 0.0, "largura": 1.0})[0]
            P = CN.calcular(c, 1000.0, {"tipo_dnv": 1.0})[1][0][0]
            out.append(ItemCarga("cn-" + c.id, titulo=c.titulo + " — q", valor=round(q, 4), unidade="kN/m²", **base))
            out.append(ItemCarga("cn-" + c.id + "-pu", titulo=c.titulo + " — PU", valor=round(P, 4), unidade="kN",
                                 **base))
        elif chaves == {"largura"}:
            q = CN.calcular(c, 1000.0, {"largura": 1.0})[0]
            out.append(ItemCarga("cn-" + c.id, titulo=c.titulo, valor=round(q, 4), unidade="kN/m²", **base))
        elif not chaves:
            q = CN.calcular(c, 1000.0)[0]
            out.append(ItemCarga("cn-" + c.id, titulo=c.titulo, valor=round(q, 4), unidade="kN/m", **base))
        elif CN.pontual_fixa(c) is not None:
            out.append(ItemCarga("cn-" + c.id, titulo=c.titulo, valor=round(CN.pontual_fixa(c), 4), unidade="kN",
                                 **base))
    return out


CATALOGO: list[ItemCarga] = [*_MATERIAIS, *_USO_TIPICO, *_das_normas(), *_PERM_TIPICO, *_GUARDA, VENTO_ITEM]
POR_ID = {i.id: i for i in CATALOGO}


def arvore(itens=None) -> dict:
    """{categoria: {subcategoria: [itens]}} na ordem do catálogo (Meus itens no fim)."""
    out: dict = {c: {} for c in CATEGORIAS}
    for i in (CATALOGO if itens is None else itens):
        out.setdefault(i.categoria, {}).setdefault(i.sub, []).append(i)
    return {c: s for c, s in out.items() if s}


def _sem_acento(t: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(ch) != "Mn")


def buscar(texto: str, itens=None) -> list[ItemCarga]:
    """Itens com TODAS as palavras do texto no título, subcategoria, categoria, norma ou nota (sem acento)."""
    palavras = _sem_acento(texto).split()
    base = CATALOGO if itens is None else itens
    if not palavras:
        return list(base)
    return [i for i in base
            if all(p in _sem_acento(" ".join((i.titulo, i.sub, i.categoria, i.norma, i.item, i.nota)))
                   for p in palavras)]


# ---- meus itens (gravados na configuração do usuário como lista de dicionários) ---------------------------------
def meu_item(titulo: str, valor: float, unidade: str, padrao: str = "DEAD", nota: str = "", espessura: float = 0.0,
             direcao: str = "Gravity", sub: str = "Cargas do usuário") -> ItemCarga:
    if unidade not in UNIDADES:
        raise ValueError(f"unidade {unidade!r} inválida (use {', '.join(UNIDADES)})")
    if not str(titulo).strip():
        raise ValueError("dê um nome ao item")
    import hashlib
    h = hashlib.sha1(f"{titulo}|{unidade}".encode("utf-8")).hexdigest()[:10]
    return ItemCarga(f"meu-{h}", MEUS, sub, str(titulo).strip(), float(valor), unidade, padrao or "DEAD", "",
                     "", False, nota or "definido pelo usuário", float(espessura), direcao)


def para_dict(i: ItemCarga) -> dict:
    return asdict(i)


def de_dict(d: dict) -> ItemCarga | None:
    """Item gravado → ItemCarga (None se estiver estragado: a lista do usuário não quebra a janela)."""
    try:
        return meu_item(d["titulo"], float(d["valor"]), d["unidade"], d.get("padrao", "DEAD"), d.get("nota", ""),
                        float(d.get("espessura", 0.0) or 0.0), d.get("direcao", "Gravity"),
                        d.get("sub") or "Cargas do usuário")
    except (KeyError, TypeError, ValueError):
        return None
