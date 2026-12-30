"""Edições do detalhamento (todas desfazíveis, pelo EditorDetalhe.editar): o que o arrastar, o duplo clique, o
Delete e os botões da faixa fazem no estado de edição (nucleo/detalhe/estado)."""
from __future__ import annotations

from nucleo import idioma as I
from nucleo.detalhe import formatos as F


def _id_nota(e: dict) -> int:
    return 1 + max([int(n.get("id", 0)) for n in e["notas"]] + [0])


def _id_balao(e: dict) -> int:
    return 1 + max([int(b.get("id", 0)) for b in e["baloes_usuario"]] + [0])


def mover_vista(ed, vid: str, centro):
    ed.editar(I.t("Mover vista"), lambda e: e["vistas"].setdefault(vid, {}).update(pos=[float(centro[0]),
                                                                                        float(centro[1])]))


def escala_vista(ed, vid: str, n: float | None):
    def f(e):
        v = e["vistas"].setdefault(vid, {})
        if n:
            v["escala"] = float(n)
        else:
            v.pop("escala", None)
    ed.editar(I.t("Escala da vista"), f)


def afastar_cota(ed, cid: str, lado: float):
    ed.editar(I.t("Mover cota"), lambda e: e["cotas"].setdefault(cid, {}).update(lado=float(lado)))


def texto_cota(ed, cid: str, texto: str):
    def f(e):
        c = e["cotas"].setdefault(cid, {})
        if texto.strip():
            c["texto"] = texto.strip()
        else:
            c.pop("texto", None)
    ed.editar(I.t("Texto da cota"), f)


def mover_balao(ed, bid: str, pos):
    pos = [float(pos[0]), float(pos[1])]

    def f(e):
        if bid.startswith("u:"):
            for b in e["baloes_usuario"]:
                if "u:" + str(b.get("id")) == bid:
                    b["pos"] = pos
        else:
            e["baloes"].setdefault(bid[2:], {})["pos"] = pos
    ed.editar(I.t("Mover balão"), f)


def balao_usuario(ed, vista: str, barra, pos):
    def f(e):
        e["baloes_usuario"].append({"id": _id_balao(e), "vista": vista, "barra": barra,
                                    "pos": [float(pos[0]), float(pos[1])]})
    ed.editar(I.t("Balão"), f)


def nova_nota(ed, folha: str, pos, texto: str):
    """folha = id da folha (nucleo/detalhe/folhas)."""
    if not str(texto).strip():
        return
    ed.editar(I.t("Nota"), lambda e: e["notas"].append({"id": _id_nota(e), "folha": str(folha),
                                                        "pos": [float(pos[0]), float(pos[1])], "texto": texto}))


def _nota(e, nid):
    return next((n for n in e["notas"] if "nota:" + str(n.get("id")) == nid), None)


def mover_nota(ed, nid: str, pos):
    ed.editar(I.t("Mover nota"), lambda e: (_nota(e, nid) or {}).update(pos=[float(pos[0]), float(pos[1])]))


def texto_nota(ed, nid: str, texto: str):
    def f(e):
        n = _nota(e, nid)
        if n is None:
            return
        if texto.strip():
            n["texto"] = texto
        else:
            e["notas"].remove(n)
    ed.editar(I.t("Texto da nota"), f)


# ---- chamadas (detalhe e nota com chamada) e opções da prancha ----------------------------------------------------
def nova_chamada(ed, folha: str, tipo: str, ponta, texto: str = "", cor: str | None = None, vista=None):
    """Chamada na folha (nucleo/detalhe/chamadas): ponta = onde se clicou; o símbolo/texto fica acima, à direita.
    Detalhe com a vista do clique (vista): ligado a ela, com a vista ampliada "DETALHE X" (nucleo/detalhe/
    ampliado); a letra é a próxima livre (A, B…), como no SOLIDWORKS."""
    from nucleo.detalhe import chamadas as CH
    if tipo in ("nota", "solda") and not str(texto).strip():
        return

    def f(e):
        c = {"id": CH.novo_id(e), "folha": str(folha), "tipo": tipo, "ponta": [float(ponta[0]), float(ponta[1])],
             "pos": [float(ponta[0]) + (16.0 if tipo == "detalhe" else 12.0), float(ponta[1]) + 12.0]}
        if ed.des:                                     # o símbolo não sai da moldura nem cai sobre outra coisa
            from nucleo.detalhe import ocupacao as OC
            ev = [x.ret for x in OC.elementos(ed.des, ed.k) if x.tipo in ("balao", "titulo", "nota", "tabela",
                                                                          "chamada", "campo")]
            c["pos"] = CH.dentro(ed.des.folhas[ed.k], c, ev)
        if tipo == "detalhe":
            c["numero"] = CH.proxima_letra(e)
            CH.ligar(c, vista)
        else:
            c["texto"] = str(texto)
        if cor:
            c["cor"] = cor
        e["chamadas"].append(c)
    ed.editar(I.t({"detalhe": "Chamada de detalhe", "solda": "Símbolo de solda"}.get(tipo, "Nota com chamada")), f)


def contorno_solda(ed, cid: str):
    """Liga/desliga a solda em todo o contorno (círculo na quebra da linha) do símbolo de solda."""
    def f(e):
        c = _chamada(e, cid)
        if c is not None:
            c["contorno"] = not c.get("contorno")
    ed.editar(I.t("Solda em todo o contorno"), f)


def notas_gerais(ed, folha: str):
    """Bloco NOTAS GERAIS na folha (texto padrão genérico, acima do carimbo); se já há um, só o seleciona."""
    from nucleo.detalhe import anotacoes as AN
    fo = next((f for f in ed.des.folhas if f.id == str(folha)), ed.des.folhas[ed.k])
    if any(n.get("gerais") for n in fo.notas):
        return
    pos, t = AN.colocar_gerais(fo, AN.texto_padrao())    # lugar livre; sem lugar, linhas quebradas
    ed.editar(I.t("Notas gerais"), lambda e: e["notas"].append(
        {"id": _id_nota(e), "folha": str(folha), "pos": [float(pos[0]), float(pos[1])], "texto": t, "gerais": True}))


def novo_corte(ed, folha: str, vista, a, b):
    """Linha de corte a → b (papel) na vista ortogonal "vista": vista em corte "CORTE A-A" olhando para a esquerda
    de a → b (nucleo/detalhe/corte). False se a linha não dá uma vista padrão."""
    from nucleo.detalhe import ampliado as AM, chamadas as CH, corte as CT
    if vista is None:
        return False
    pa, pb = AM.do_papel(vista, *a), AM.do_papel(vista, *b)
    if not CT.direcoes(vista.nome, pa, pb):
        return False
    ed.editar(I.t("Vista em corte"), lambda e: e["chamadas"].append(
        {"id": CH.novo_id(e), "folha": str(folha), "tipo": "corte", "vista": vista.id, "a": list(pa), "b": list(pb),
         "numero": CH.proxima_letra(e, "corte")}))
    return True


def _chamada(e, cid):
    return next((c for c in e["chamadas"] if "chamada:" + str(c.get("id")) == cid), None)


def mover_chamada(ed, cid: str, pos):
    ed.editar(I.t("Mover chamada"), lambda e: (_chamada(e, cid) or {}).update(pos=[float(pos[0]), float(pos[1])]))


def texto_chamada(ed, cid: str, texto: str):
    """Nota: o texto (vazio = apagar); detalhe: o número/letra do detalhe."""
    def f(e):
        c = _chamada(e, cid)
        if c is None:
            return
        chave = "numero" if c.get("tipo") == "detalhe" else "texto"
        if str(texto).strip():
            c[chave] = str(texto).strip() if chave == "numero" else texto
        elif chave == "texto":
            e["chamadas"].remove(c)
    ed.editar(I.t("Texto da chamada"), f)


def raio_detalhe(ed, cid: str, raio_mod: float):
    """Raio (mm do modelo) da região da chamada de detalhe ligada a uma vista: a vista ampliada acompanha."""
    if not raio_mod or float(raio_mod) <= 0:
        return
    ed.editar(I.t("Raio do detalhe"), lambda e: (_chamada(e, cid) or {}).update(raio_mod=float(raio_mod)))


def raio_chamada(ed, cid: str, raio: float, raio0: float, raio_mod: float = 0.0):
    """Círculo do detalhe arrastado pela borda: raio no papel; ligada a uma vista, o raio da região (mm do modelo)
    na mesma proporção."""
    if not raio or float(raio) <= 0 or not raio0:
        return
    if raio_mod:
        return raio_detalhe(ed, cid, float(raio_mod) * float(raio) / float(raio0))
    ed.editar(I.t("Raio do detalhe"), lambda e: (_chamada(e, cid) or {}).update(raio=float(raio)))


def opcao(ed, chave: str, valor: bool | None = None):
    """Liga/desliga uma opção do desenho ("cores": perfis por família; "rotulos": item e comprimento nas barras)."""
    atual = bool((ed.estado.get("opcoes") or {}).get(chave))
    novo = (not atual) if valor is None else bool(valor)
    ed.editar(I.t("Opções do desenho"), lambda e: e.setdefault("opcoes", {}).update({chave: novo}))


def ocultas(ed, modo: str | None = None):
    """Linhas ocultas das vistas ortogonais: "removidas", "tracejadas" ou "visiveis" (None = a seguinte da lista)."""
    from nucleo.detalhe import ocultas as OC
    if modo not in OC.MODOS:
        atual = OC.modo(ed.estado)
        modo = OC.MODOS[(OC.MODOS.index(atual) + 1) % len(OC.MODOS)]
    ed.editar(I.t("Linhas ocultas"), lambda e: e.setdefault("opcoes", {}).update({"ocultas": modo}))


def campo(ed, chave: str, texto: str):
    def f(e):
        if str(texto).strip():
            e["carimbo"][chave] = str(texto).strip()
        else:
            e["carimbo"].pop(chave, None)
    ed.editar(I.t("Carimbo"), f)


def formato(ed, fmt: str, retrato: bool | None = None):
    """Tamanho da folha atual (A0–A4; retrato None = mantém a orientação dela)."""
    from nucleo.detalhe import folhas as FL
    fo = ed.des.folhas[ed.k]
    fid = fo.id.split(".L")[0]                       # continuação da lista: a folha de conjunto
    ret = F.retrato(fo.formato) if retrato is None else retrato
    fmt = F.nome(fmt, ret)

    def f(e):
        r = next((r for r in FL.fixar(e, getattr(ed.des, "padrao", None)) if str(r["id"]) == fid), None)
        if r is not None:
            r["formato"] = fmt
    ed.editar(I.t("Formato da folha"), f)


def ocultar(ed, itens):
    """Delete: cota e balão automático ficam ocultos (Mostrar ocultos traz de volta); balão do usuário e nota saem."""
    alvo = [(it.tipo, it.g.id, dict(it.dados)) for it in itens
            if it.tipo in ("cota", "balao", "nota", "vista", "chamada")]
    if not alvo:
        return
    from interface.detalhe import acoes_folhas as AF
    vistas = [d["id"] for tp, _g, d in alvo if tp == "vista"]

    def f(e):
        for tp, gid, d in alvo:
            if tp == "vista":
                continue
            if tp == "cota" and d.get("usuario"):
                e["cotas_usuario"] = [c for c in e["cotas_usuario"] if str(c.get("id")) != str(d["rid"])]
            elif tp == "cota":
                e["cotas"].setdefault(d["id"], {})["oculta"] = True
            elif tp == "balao" and d.get("usuario"):
                e["baloes_usuario"] = [b for b in e["baloes_usuario"] if "u:" + str(b.get("id")) != d["id"]]
            elif tp == "balao":
                e["baloes"].setdefault(d["chave"], {})["oculto"] = True
            elif tp == "nota":
                n = _nota(e, gid)
                if n is not None:
                    e["notas"].remove(n)
            elif tp == "chamada":
                c = _chamada(e, gid)
                if c is not None:
                    e["chamadas"].remove(c)
    ed.pilha.beginMacro(I.t("Apagar"))
    if len(alvo) > len(vistas):
        ed.editar(I.t("Apagar"), f)
    for vid in vistas:
        AF.apagar_vista(ed, vid)
    ed.pilha.endMacro()


def mostrar_ocultos(ed):
    def f(e):
        for c in e["cotas"].values():
            c["oculta"] = False
        for b in e["baloes"].values():
            b.pop("oculto", None)
        for v in e["vistas"].values():
            v.pop("apagada", None)
    ed.editar(I.t("Mostrar ocultos"), f)


def automatico(ed, escolha: dict | None = None):
    """Gerar automático: abre a escolha (folhas, vistas de plano, detalhes, notas gerais, formato/escala — nucleo/
    detalhe/automatico; lembra a última) e volta o detalhamento ao automático com ela (posições, escalas, cotas e
    balões), mantendo o carimbo, as notas e os balões colocados pelo usuário. Um só desfazer."""
    from interface.detalhe import dialogos as DG
    from nucleo.detalhe import automatico as AU
    esc = escolha if escolha is not None else DG.escolha_automatico(ed, AU.escolha_salva())
    if esc is None:
        return
    esc = AU.normalizar(esc)
    AU.guardar(esc)
    ed.pilha.beginMacro(I.t("Gerar automático"))
    ed.editar(I.t("Gerar automático"), lambda e: AU.aplicar(e, esc))
    if esc["notas"] and ed.des is not None:
        ed.editar(I.t("Notas gerais"), lambda e: AU.notas(ed.des, e))
    ed.pilha.endMacro()


# ---- avisos da cena -----------------------------------------------------------------------------------------
def soltou(ed, it):
    d = it.dados
    if it.tipo == "vista":
        mover_vista(ed, d["id"], it.posicao_papel())
    elif it.tipo == "cota" and d.get("usuario"):
        from interface.detalhe import acoes_folhas as AF
        AF.afastar_cota_usuario(ed, d)
    elif it.tipo == "cota":
        afastar_cota(ed, d["id"], d["lado"])
    elif it.tipo == "balao":
        mover_balao(ed, d["id"], d["pos"])
    elif it.tipo == "nota":
        mover_nota(ed, it.g.id, it.posicao_papel())
    elif it.tipo == "chamada" and d.get("_arrasto") == "raio":
        from nucleo.detalhe.chamadas import RAIO
        raio_chamada(ed, it.g.id, d.get("raio"), (it._ini_dados or {}).get("raio") or RAIO, d.get("raio_mod") or 0.0)
    elif it.tipo == "chamada":
        mover_chamada(ed, it.g.id, d["pos"])


def duplo(ed, it):
    d = it.dados
    if it.tipo == "campo":
        if d["chave"] == "responsavel":
            return
        k = d["chave"]
        t = ed.texto(I.t("Carimbo"), I.t(F.CAMPOS[k]), ed.des.folhas[ed.k].campos.get(k, ""))
        if t is not None:
            campo(ed, k, t)
    elif it.tipo == "cota" and d.get("usuario"):
        from interface.detalhe import dialogos as DG
        DG.propriedades_cota(ed, d)
    elif it.tipo == "cota":
        t = ed.texto(I.t("Texto da cota"), I.t("Texto (vazio = a medida)"), d["texto"])
        if t is not None:
            texto_cota(ed, d["id"], "" if t.strip() == d.get("auto") else t)
    elif it.tipo == "nota":
        t = ed.texto(I.t("Notas gerais") if d.get("gerais") else I.t("Nota"), I.t("Texto (vazio = apagar)"),
                     d.get("texto", ""))
        if t is not None:
            texto_nota(ed, it.g.id, t)
    elif it.tipo == "chamada":
        det = d.get("tipo") == "detalhe"
        sol = d.get("tipo") == "solda"
        t = ed.texto(I.t("Chamada de detalhe") if det else I.t("Símbolo de solda") if sol else I.t("Nota com chamada"),
                     I.t("Número do detalhe") if det else I.t("Dimensão do filete (mm; vazio = apagar)") if sol
                     else I.t("Texto (vazio = apagar)"), str(d.get("numero") if det else d.get("texto", "")))
        if t is not None:
            texto_chamada(ed, it.g.id, t)
    elif it.tipo == "vista":
        from interface.detalhe import dialogos as DG
        DG.propriedades_vista(ed, d)
