"""Catálogo de perfis, seções e materiais: paramétricas, do catálogo, de entrada e padrões."""
from __future__ import annotations
import json
import math
from functools import lru_cache
from pathlib import Path
from nucleo.edicao.constantes import FORMAS, MATERIAIS_PADRAO


@lru_cache(maxsize=1)
def catalogo_proprio() -> dict:
    arq = Path(__file__).resolve().parents[1] / "dados" / "perfis_aisc.json"
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}


@lru_cache(maxsize=1)
def catalogo() -> dict:
    """Catálogo próprio (AISC, Gerdau, DIN, ArcelorMittal) + a biblioteca de perfis do SOLIDWORKS desta máquina,
    se foi importada (ferramentas/importar_perfis_sw.py; dados do SOLIDWORKS ficam só no computador)."""
    from nucleo.perfis_sw import carregar
    from nucleo.perfis_usuario import carregar as meus_perfis
    cat = dict(carregar())
    cat.update(catalogo_proprio())                   # nome igual: vale o catálogo próprio
    for nome, e in meus_perfis().items():            # Meus perfis (criados pelo usuário): não tapam os do catálogo
        cat.setdefault(nome, e)
    return cat


def entrada(nome):
    """= catalogo().get(nome), sem esperar o catálogo inteiro quando ele ainda não foi lido (rodada 8 de tempo):
    catálogo próprio, depois o do SOLIDWORKS pelo índice (nucleo.perfis_sw_indice), depois Meus perfis — a mesma
    precedência do catalogo(). Sem índice válido, lê o catálogo inteiro (como antes). Os perfis do SOLIDWORKS vêm
    com o contorno, que o catálogo inteiro não guarda (r47, perfis_sw.completo)."""
    if catalogo.cache_info().currsize:
        e = catalogo().get(nome)
        if e is not None and isinstance(nome, str):
            from nucleo import perfis_sw as PS           # r47: o do SOLIDWORKS com o contorno, pelo índice
            if e is PS.carregar().get(nome):
                return PS.completo(nome)
        return e
    prop = catalogo_proprio()
    if nome in prop:
        return prop[nome]
    from nucleo import perfis_sw as PS
    from nucleo.perfis_sw_indice import SEM_INDICE, entrada as entrada_sw
    e = entrada_sw(PS.ARQ_CATALOGO, nome)
    if e is SEM_INDICE:
        catalogo()                                       # lido (e indexado) agora: a resposta vem como acima
        return entrada(nome)
    return e if e is not None else _meus_perfis().get(nome)


def _meus_perfis() -> dict:
    """Meus perfis (arquivo pequeno), relido só quando o arquivo muda."""
    from nucleo import perfis_usuario as PU
    try:
        st = PU.arquivo().stat()
        chave = (str(PU.arquivo()), st.st_size, st.st_mtime_ns)
    except OSError:
        chave = None
    if _MEUS.get("chave") != chave or chave is None:
        _MEUS.update(chave=chave, dados=PU.carregar())
    return _MEUS["dados"]


_MEUS: dict = {}


def precarregar():
    """Lê o catálogo numa thread (rodada 2 de tempo, 17/dez): a janela não espera os ~25 MB do catálogo do
    SOLIDWORKS (~0,6–0,8 s) para aparecer; a leitura corre enquanto a janela está parada, e quem pedir o catálogo
    antes do fim espera a mesma leitura (perfis_sw.carregar)."""
    import threading
    t = threading.Thread(target=catalogo, name="catalogo-perfis", daemon=True)
    t.start()
    return t


def _ret_props(rets):
    """rets = [(y0, y1, z0, z1)] (y = eixo 2 / altura, z = eixo 3 / largura) → A, yc, zc, I33 (em torno de z),
    I22 (em torno de y), Z33, Z22 (plásticos)."""
    A = sum((y1 - y0) * (z1 - z0) for y0, y1, z0, z1 in rets)
    yc = sum((y1 - y0) * (z1 - z0) * (y0 + y1) / 2 for y0, y1, z0, z1 in rets) / A
    zc = sum((y1 - y0) * (z1 - z0) * (z0 + z1) / 2 for y0, y1, z0, z1 in rets) / A
    I33 = sum((z1 - z0) * ((y1 - yc) ** 3 - (y0 - yc) ** 3) / 3 for y0, y1, z0, z1 in rets)
    I22 = sum((y1 - y0) * ((z1 - zc) ** 3 - (z0 - zc) ** 3) / 3 for y0, y1, z0, z1 in rets)

    def plastico(eixo):
        k = 0 if eixo == "y" else 2
        lim = (min(r[k] for r in rets), max(r[k + 1] for r in rets))

        def area_abaixo(c):
            return sum(max(0.0, min(r[k + 1], c) - r[k]) * (r[3 - k] - r[2 - k] if k == 0 else r[1] - r[0])
                       for r in rets)
        lo, hi = lim
        for _ in range(80):
            c = (lo + hi) / 2
            lo, hi = (c, hi) if area_abaixo(c) < A / 2 else (lo, c)
        c = (lo + hi) / 2
        Z = 0.0
        for r in rets:
            a0, a1 = r[k], r[k + 1]
            w = r[3] - r[2] if k == 0 else r[1] - r[0]
            for s0, s1 in ((a0, min(a1, c)), (max(a0, c), a1)):
                if s1 > s0:
                    Z += w * (s1 - s0) * abs((s0 + s1) / 2 - c)
        return Z
    return A, yc, zc, I33, I22, plastico("y"), plastico("z")


def tubo_exato(D: float, t: float) -> dict:
    """Tubo circular como o SAP2000 calcula pelo Ø externo e pela parede (20/dez): A, I, J = 2I, S, Z e a área de
    cortante AS = I·2t/Q (Q = momento estático da meia seção, (D³ − di³)/12) — 0,50·A no tubo fino até 0,75·A na
    barra maciça; conferido no SAP2000 26 (Ø33,4×4,76: AS = 218,05; Ø60,3×15: 1 142,6)."""
    di = D - 2 * t
    A, I, Q = math.pi / 4 * (D ** 2 - di ** 2), math.pi / 64 * (D ** 4 - di ** 4), (D ** 3 - di ** 3) / 12
    return {"A": A, "I": I, "J": 2 * I, "S": 2 * I / D, "Z": (D ** 3 - di ** 3) / 6, "AS": I * 2 * t / Q}


def as3_sap(forma: str, bf: float, tf: float) -> float:
    """Área de cortante na direção das mesas como o SAP2000: U (Channel) = 2·bf·tf; I = 5/3·bf·tf (2·bf·tf·5/6)."""
    return (2.0 if forma == "C" else 5 / 3) * bf * tf


def normalizar_como_sap(s: dict) -> dict:
    """Seção lida de arquivo: o que o SAP2000 recalcula pelas dimensões (tubo e U definidos por dimensão, fora da
    biblioteca): áreas de cortante sempre; A, I, J, S, Z do tubo quando diferem < 1 % do círculo exato (tubo vindo
    do SOLIDWORKS pelo polígono — o SAP2000 analisava o círculo e o OpenFriM o polígono)."""
    if str(s.get("FromFile", "")).strip().lower() in ("yes", "true") or s.get("Composto"):
        return s
    forma, d, tw = s.get("Shape"), float(s.get("t3") or 0), float(s.get("tw") or 0)
    if forma == "Pipe" and d > 0 and 0 < tw <= d / 2:
        e = tubo_exato(d, tw)
        s["AS2"] = s["AS3"] = e["AS"]
        sem = not float(s.get("Area") or 0) > 0            # casca-5: Pipe só com t3/tw (sem Area): o SAP2000 calcula
        if sem or all(abs(float(s.get(k) or 0) / e[v] - 1) < 0.01
                      for k, v in (("Area", "A"), ("I33", "I"), ("I22", "I"))):
            s.update(Area=e["A"], I33=e["I"], I22=e["I"], TorsConst=e["J"], S33=e["S"], S22=e["S"], Z33=e["Z"],
                     Z22=e["Z"])
    elif forma == "Channel" and float(s.get("t2") or 0) > 0 and float(s.get("tf") or 0) > 0:
        s["AS3"] = as3_sap("C", float(s["t2"]), float(s["tf"]))
        from nucleo.sap.props_sap import u_pelas_dimensoes      # U fora da biblioteca: tudo pelas dimensões
        s.update(u_pelas_dimensoes(s, str(s.get("SectionName", ""))))   # (erros-10; arquivo de antes: catálogo)
    return s


def secao_parametrica(nome: str, forma: str, material: str, d: float, bf: float = 0.0, tf: float = 0.0,
                      tw: float = 0.0) -> dict:
    """Propriedades de seção (campos do SAP2000) a partir das dimensões, sem raios de concordância.
    forma: "I" (d, bf, tf, tw), "C" (d, bf, tf, tw; abas para +3), "Pipe" (d = Ø externo, tw = parede) ou "Box"
    (tubo retangular de canto vivo: d = altura, bf = largura, tf = parede das mesas, tw = das almas)."""
    if forma == "Box":
        return _box(nome, material, d, bf, tf or tw, tw or tf)
    s = {"SectionName": nome, "Material": material, "Shape": FORMAS[forma], "t3": d}
    if forma == "Pipe":
        D, t = d, tw
        di = D - 2 * t
        if t <= 0 or di < 0:
            raise ValueError("tubo: parede inválida")
        e = tubo_exato(D, t)
        s.update(t2=D, tw=t, Area=e["A"], I33=e["I"], I22=e["I"], TorsConst=e["J"], AS2=e["AS"], AS3=e["AS"],
                 S33=e["S"], S22=e["S"], Z33=e["Z"], Z22=e["Z"], Cw=0.0)
        return s
    if min(d, bf, tf, tw) <= 0 or 2 * tf >= d or tw >= bf:
        raise ValueError("dimensões inválidas")
    h = d - 2 * tf
    if forma == "I":
        rets = [(d / 2 - tf, d / 2, -bf / 2, bf / 2), (-d / 2, -d / 2 + tf, -bf / 2, bf / 2),
                (-h / 2, h / 2, -tw / 2, tw / 2)]
    else:
        rets = [(d / 2 - tf, d / 2, 0, bf), (-d / 2, -d / 2 + tf, 0, bf), (-h / 2, h / 2, 0, tw)]
    A, _, zc, I33, I22, Z33, Z22 = _ret_props(rets)
    # torção e empenamento pelas fórmulas do SAP2000 (placas: Σ b·t³/3·(1 − 0,63 t/b); Cw do I só com as mesas) —
    # conferidas contra as seções W150X29.8, W410X38.8 e C150X75X6.5 do caso de validação (08/dez)
    J = 2 * bf * tf ** 3 / 3 * (1 - 0.63 * tf / bf) + h * tw ** 3 / 3 * (1 - 0.63 * tw / h)
    s.update(t2=bf, tf=tf, tw=tw, t2b=bf, tfb=tf, Area=A, I33=I33, I22=I22, TorsConst=J, AS2=d * tw,
             AS3=as3_sap(forma, bf, tf), S33Top=2 * I33 / d, S33Bot=2 * I33 / d, Z33=Z33, Z22=Z22)
    if forma == "I":
        s.update(S22Left=2 * I22 / bf, S22Right=2 * I22 / bf, Cw=tf * bf ** 3 * (d - tf) ** 2 / 24)
    else:
        bp, hp = bf - tw / 2, d - tf
        s.update(S22Left=I22 / zc, S22Right=I22 / (bf - zc),
                 Cw=tf * bp ** 3 * hp ** 2 / 12 * (3 * bp * tf + 2 * hp * tw) / (6 * bp * tf + hp * tw))
    return s


def _box(nome: str, material: str, d: float, bf: float, tf: float, tw: float) -> dict:
    """Tubo retangular (Box/Tube) de canto vivo: as propriedades que o SAP2000 calcula pelas dimensões."""
    from nucleo.sap.props_sap import props_sap
    s = {"SectionName": nome, "Material": material, "Shape": "Box/Tube", "t3": d, "t2": bf, "tf": tf, "tw": tw,
         "Cw": 0.0}
    p = props_sap(s)
    if p is None:
        raise ValueError("tubo retangular: dimensões inválidas")
    bi, di = bf - 2 * tw, d - 2 * tf
    s33, s22 = p["I33"] / (d / 2), p["I22"] / (bf / 2)
    s.update(p, S33Top=s33, S33Bot=s33, S22Left=s22, S22Right=s22, Z33=(bf * d * d - bi * di * di) / 4,
             Z22=(d * bf * bf - di * bi * bi) / 4)
    return s


def material_padrao(m) -> str:
    return "A36" if "A36" in m.materiais else next(iter(m.materiais), "A36")


def garantir_material(m, material: str, props: dict | None = None) -> str:
    """Põe o material no modelo se ainda não existir: props dados (diálogo Material), lista padrão (A36,
    A572Gr50…) ou a biblioteca (nucleo.materiais)."""
    if material not in m.materiais:
        if props is None and material in MATERIAIS_PADRAO:
            props = dict(MATERIAIS_PADRAO[material])
        if props is None:
            from nucleo.materiais import procurar
            mt = procurar(material)
            if mt is not None and mt.estrutural:
                props = mt.props()
        if props is None:
            raise ValueError(f"material '{material}' não existe no modelo nem na biblioteca")
        m.materiais[material] = dict(props)
    return material


def registrar_secao(m, s: dict, material: str | None = None) -> str:
    """Põe no modelo (se preciso) a seção s já calculada — material garantido; nome = SectionName + "-material"
    quando o material foi pedido — e devolve o nome (tubo/feixe do andaime e feixe em ação conjunta)."""
    garantir_material(m, s["Material"])
    nome = s["SectionName"] + (f"-{material}" if material else "")
    if nome not in m.secoes:
        s["SectionName"] = nome
        m.secoes[nome] = s
    return nome


def perfil_base(m, secao: str) -> str:
    """Perfil de uma seção (W250X32.7-A572Gr50 → W250X32.7), também depois de reabrir o .$2k (sufixo = material)."""
    sec = m.secoes.get(secao) or {}
    if "Perfil" in sec:
        return sec["Perfil"]
    mat = sec.get("Material", "")
    if mat and secao.endswith("-" + mat) and secao[:-len(mat) - 1]:
        return secao[:-len(mat) - 1]
    return secao


def aplicar_material(m, barras, material: str, props: dict | None = None) -> dict:
    """Troca o material das barras (Editar material do SW): cada barra vai para a seção "perfil + material".
    Devolve {barra: seção nova}."""
    garantir_material(m, material, props)
    out = {}
    for f in barras:
        b = m.barras[f]
        nova = secao_para(m, perfil_base(m, b["secao"]), material)
        b["secao"] = nova
        out[f] = nova
    return out


def secao_para(m, perfil: str, material: str | None = None) -> str:
    """Nome da seção do perfil no material pedido (cria se preciso). Seção é perfil + material (como no SAP2000):
    o mesmo perfil em outro material vira a seção "<perfil>-<material>". material None = a do modelo/A36."""
    if material is None:
        if perfil in m.secoes:
            return perfil
        material = material_padrao(m)
    garantir_material(m, material)
    base = m.secoes.get(perfil)
    if base is not None and (base.get("Material") == material or base.get("Concreto")):
        return perfil                                # seção de concreto: material próprio (nucleo/concreto)
    if base is None and perfil not in catalogo():
        raise ValueError(f"perfil '{perfil}' não existe no modelo nem no catálogo")
    nome = perfil if base is None else f"{perfil}-{material}"
    if nome not in m.secoes:
        if perfil in catalogo():
            m.secoes[nome] = secao_catalogo(perfil, material)
            m.secoes[nome]["SectionName"] = nome
        else:
            m.secoes[nome] = dict(base, SectionName=nome, Material=material)
        if nome != perfil:
            m.secoes[nome]["Perfil"] = perfil
    elif m.secoes[nome].get("Material") != material:
        raise ValueError(f"já existe a seção '{nome}' com outro material")
    return nome


def secao_catalogo(perfil: str, material: str) -> dict:
    """Seção com as propriedades tabeladas (com raios de concordância; SOLIDWORKS: calculadas pelo contorno); U fora
    da biblioteca do SAP2000 com as das dimensões, como o SAP2000 (props_sap.u_pelas_dimensoes)."""
    s = secao_de_entrada(catalogo()[perfil], perfil, material)
    if s.get("Shape") == "Channel":                  # U fora da biblioteca do SAP2000: pelas dimensões (erros-10)
        from nucleo.sap.props_sap import u_pelas_dimensoes
        s = u_pelas_dimensoes(s, perfil)
    return s


def secao_de_entrada(p: dict, perfil: str, material: str) -> dict:
    """Seção do SAP2000 a partir de uma entrada no formato do catálogo (catálogo, SOLIDWORKS ou perfil editado)."""
    if "secao" in p:                                 # perfil do SOLIDWORKS de outra forma (caixão, cantoneira, tê…)
        s = {"SectionName": perfil, "Material": material, **p["secao"]}
        if p.get("Editado"):
            s["Editado"] = dict(p["Editado"])
        if p.get("Composto"):                        # perfil composto (Meus perfis): as partes, para reabrir
            s["Composto"] = [dict(q) for q in p["Composto"]]
        return s
    s = {"SectionName": perfil, "Material": material, "Shape": FORMAS[p["forma"]]}
    if p["forma"] == "Pipe":
        a_s = tubo_exato(p["D"], p["t"])["AS"]          # o SAP2000 recalcula a de cortante pelo Ø e pela parede
        s.update(t3=p["D"], t2=p["D"], tw=p["t"], Area=p["A"], I33=p["I"], I22=p["I"], TorsConst=p["J"],
                 AS2=a_s, AS3=a_s, S33=p["S"], S22=p["S"], Z33=p["Z"], Z22=p["Z"], Cw=0.0)
        if p.get("Editado"):
            s["Editado"] = dict(p["Editado"])
        return s
    s.update(t3=p["d"], t2=p["bf"], tf=p["tf"], tw=p["tw"], t2b=p["bf"], tfb=p["tf"], Area=p["A"], I33=p["Ix"],
             I22=p["Iy"], TorsConst=p["J"], AS2=p["d"] * p["tw"], AS3=as3_sap(p["forma"], p["bf"], p["tf"]),
             S33Top=p["Sx"], S33Bot=p["Sx"], Z33=p["Zx"], Z22=p["Zy"], Cw=p["Cw"])
    if p["forma"] == "C":
        s.update(S22Left=p["Iy"] / p["x"], S22Right=p["Iy"] / (p["bf"] - p["x"]))
    else:
        s.update(S22Left=p["Sy"], S22Right=p["Sy"])
    if p.get("Editado"):                             # Meus perfis: forma e dimensões para reabrir a edição
        s["Editado"] = dict(p["Editado"])
    return s
