"""Edições de folhas, vistas e cotas do usuário no detalhamento (todas desfazíveis, pelo EditorDetalhe.editar) —
as abas de folha, Inserir vista / Vista projetada e a Cota inteligente, como no SOLIDWORKS."""
from __future__ import annotations

import copy

from nucleo import idioma as I
from nucleo.detalhe import ampliado as AM, corte as CT, folhas as FL, formatos as F, projecao as P

AUTO_VISTAS = ("iso", "frontal", "superior", "lateral", "g:portico", "g:iso", "g:superior", "g:lateral", "u:iso",
               "u:frontal", "u:superior", "u:lateral")
VISTAS_DA_FOLHA = {"conjunto": ("iso",), "vistas": ("frontal", "superior", "lateral"),
                   "geral": ("g:portico", "g:iso", "g:superior", "g:lateral"),
                   "unica": ("u:iso", "u:frontal", "u:superior", "u:lateral")}


def _tipo_vista(ed, vid: str) -> str:
    """Tipo de projeção de uma vista automática (as da prancha geral: o da vista gerada; o pórtico é uma lateral
    ou frontal)."""
    if vid in P.NOMES:
        return vid
    v = next((v for fo in ed.des.folhas for v in fo.vistas if v.id == vid), None)
    return v.nome if v is not None else "iso"


def _id_cota(e: dict) -> str:
    usados = {str(c.get("id")) for c in e["cotas_usuario"]}
    k = 1
    while f"c{k}" in usados:
        k += 1
    return f"c{k}"


# ---- folhas -------------------------------------------------------------------------------------------------------
def nova_folha(ed, tipo: str = "branca", formato: str | None = None, escala=None, nome: str = "") -> str:
    fid = {}

    def f(e):
        fs = _fixar(ed, e)
        fid["id"] = FL.novo_id(e)
        r = {"id": fid["id"], "tipo": tipo if tipo in FL.TIPOS_FOLHA else "branca"}
        if formato in F.FORMATOS:
            r["formato"] = formato
        if escala:
            r["escala"] = float(escala)
        if nome:
            r["nome"] = str(nome)
        fs.append(r)
    ed.editar(I.t("Nova folha"), f)
    ed.mostrar_id(fid["id"])
    return fid["id"]


def _pad(ed):
    """Folhas automáticas que a geração escolheu (folha única ou conjunto + vistas) — nucleo/detalhe/folhas."""
    return getattr(getattr(ed, "des", None), "padrao", None)


def _fixar(ed, e):
    return FL.fixar(e, _pad(ed))


def _reg(ed, e, fid):
    return next((r for r in _fixar(ed, e) if str(r["id"]) == str(fid)), None)


def renomear_folha(ed, fid: str, nome: str):
    def f(e):
        r = _reg(ed, e, fid)
        if r is not None:
            if str(nome).strip():
                r["nome"] = str(nome).strip()
            else:
                r.pop("nome", None)
    ed.editar(I.t("Renomear folha"), f)


def propriedades_folha(ed, fid: str, formato: str | None = None, escala=None, nome: str | None = None):
    """Tamanho (A0–A4, sufixo R = retrato), escala da folha (None = automática) e nome."""
    def f(e):
        r = _reg(ed, e, fid)
        if r is None:
            return
        if formato in F.FORMATOS:
            r["formato"] = formato
        if escala:
            r["escala"] = float(escala)
        else:
            r.pop("escala", None)
        if nome is not None:
            if str(nome).strip():
                r["nome"] = str(nome).strip()
            else:
                r.pop("nome", None)
    ed.editar(I.t("Propriedades da folha"), f)


def reordenar_folhas(ed, ids: list):
    def f(e):
        fs = _fixar(ed, e)
        pos = {str(i): k for k, i in enumerate(ids)}
        fs.sort(key=lambda r: pos.get(str(r["id"]), len(pos)))
    ed.editar(I.t("Reordenar folhas"), f)


def apagar_folha(ed, fid: str) -> bool:
    """Apaga a folha (fica pelo menos uma) com as vistas, notas, cotas e balões que estavam só nela."""
    est = ed.estado
    if len(FL.registros(est, _pad(ed))) <= 1 or _reg(ed, copy.deepcopy(est), fid) is None:
        return False

    def f(e):
        r = _reg(ed, e, fid)
        pre = FL.prefixos(e["folhas"]).get(str(fid), "")
        e["folhas"] = [x for x in e["folhas"] if x is not r]
        vs = {str(v["id"]) for v in e["vistas_usuario"] if str(v.get("folha")) == str(fid)}
        vs |= {pre + t for t in VISTAS_DA_FOLHA.get(r["tipo"], ())}
        for t in vs if pre else ():                     # edições das vistas próprias da folha apagada
            e["vistas"].pop(t, None)
        e["vistas_usuario"] = [v for v in e["vistas_usuario"] if str(v["id"]) not in vs]
        e["notas"] = [n for n in e["notas"] if str(n.get("folha")) != str(fid)]
        e["chamadas"] = [c for c in e["chamadas"] if str(c.get("folha")) != str(fid)]
        e["cotas_usuario"] = [c for c in e["cotas_usuario"] if str(c.get("vista")) not in vs]
        e["baloes_usuario"] = [b for b in e["baloes_usuario"] if str(b.get("vista")) not in vs]
    ed.editar(I.t("Apagar folha"), f)
    return True


def duplicar_folha(ed, fid: str) -> str | None:
    """Cópia da folha logo depois dela: as vistas (as automáticas viram vistas do usuário com as mesmas edições),
    notas, cotas do usuário e balões colocados. A cópia de uma folha automática é uma folha "branca"."""
    novo = {}

    def f(e):
        fs = _fixar(ed, e)
        r = _reg(ed, e, fid)
        if r is None:
            return
        nid = FL.novo_id(e)
        c = dict(r, id=nid, tipo="branca")
        if r.get("nome"):
            c["nome"] = f"{r['nome']} ({I.t('cópia')})"
        fs.insert(fs.index(r) + 1, c)
        mapa = {}
        origem = [dict(v) for v in e["vistas_usuario"] if str(v.get("folha")) == str(fid)]
        pre = FL.prefixos(fs).get(str(fid), "")
        origem += [{"id": pre + t, "tipo": _tipo_vista(ed, pre + t),
                    "pai": pre + FL.PAIS_AUTO[t] if t in FL.PAIS_AUTO else None}
                   for t in VISTAS_DA_FOLHA.get(r["tipo"], ())
                   if not (e["vistas"].get(pre + t) or {}).get("apagada")]
        for v in origem:
            mapa[str(v["id"])] = _proximo(e, mapa)
        for v in origem:
            nv = {"id": mapa[str(v["id"])], "tipo": v["tipo"], "folha": nid, "pai": mapa.get(str(v.get("pai")))}
            ed_v = copy.deepcopy(e["vistas"].get(str(v["id"])) or {})
            if v.get("pos") and "pos" not in ed_v:
                ed_v["pos"] = list(v["pos"])
            nv["pos"] = ed_v.pop("pos", None) or _pos_atual(ed, str(v["id"]))
            e["vistas_usuario"].append(nv)
            if ed_v:
                e["vistas"][nv["id"]] = ed_v
        for cu in [c for c in e["cotas_usuario"] if str(c.get("vista")) in mapa]:
            e["cotas_usuario"].append(dict(copy.deepcopy(cu), id=_id_cota(e), vista=mapa[str(cu["vista"])]))
        k = 1 + max([int(b.get("id", 0)) for b in e["baloes_usuario"]] + [0])
        for b in [b for b in e["baloes_usuario"] if str(b.get("vista")) in mapa]:
            e["baloes_usuario"].append(dict(copy.deepcopy(b), id=k, vista=mapa[str(b["vista"])]))
            k += 1
        kn = 1 + max([int(n.get("id", 0)) for n in e["notas"]] + [0])
        for n in [n for n in e["notas"] if str(n.get("folha")) == str(fid)]:
            e["notas"].append(dict(copy.deepcopy(n), id=kn, folha=nid))
            kn += 1
        from nucleo.detalhe import chamadas as CH
        for c in [c for c in e["chamadas"] if str(c.get("folha")) == str(fid)]:
            nc = dict(copy.deepcopy(c), id=CH.novo_id(e), folha=nid)
            if str(c.get("vista")) in mapa:                      # detalhe ligado: na cópia da vista-mãe
                nc["vista"] = mapa[str(c["vista"])]
                if e["vistas"].get(AM.id_vista(c)):
                    e["vistas"][AM.id_vista(nc)] = copy.deepcopy(e["vistas"][AM.id_vista(c)])
            e["chamadas"].append(nc)
        novo["id"] = nid
    ed.editar(I.t("Duplicar folha"), f)
    if novo.get("id"):
        ed.mostrar_id(novo["id"])
    return novo.get("id")


def _proximo(e, mapa) -> str:
    usados = set(mapa.values())
    k = 1
    while True:
        cand = f"v{k}"
        if cand not in usados and cand not in {str(v.get("id")) for v in e["vistas_usuario"]}:
            return cand
        k += 1


def _pos_atual(ed, vid: str):
    for fo in ed.des.folhas if ed.des else ():
        for v in fo.vistas:
            if v.id == vid:
                return [float(v.centro[0]), float(v.centro[1])]
    return None


# ---- vistas -------------------------------------------------------------------------------------------------------
def inserir_vista(ed, fid: str, tipo: str, pos, pai: str | None = None) -> str | None:
    if tipo not in P.NOMES:
        return None
    novo = {}

    def f(e):
        _fixar(ed, e)
        vid = FL.novo_id(e, "v")
        e["vistas_usuario"].append({"id": vid, "tipo": tipo, "folha": str(fid), "pai": pai,
                                    "pos": [float(pos[0]), float(pos[1])]})
        novo["id"] = vid
    ed.editar(I.t("Inserir vista"), f)
    return novo.get("id")


def vista_projetada(ed, pai, pos) -> str | None:
    """Vista projetada do SOLIDWORKS: o lado do clique em relação à vista-mãe escolhe a vista (1º diedro)."""
    tipo = FL.projetada(pai.nome, pos[0] - pai.centro[0], pos[1] - pai.centro[1])
    if tipo is None:
        return None
    fid = ed.des.folhas[ed.k].id
    return inserir_vista(ed, fid, tipo, pos, pai=pai.id)


def apagar_vista(ed, vid: str):
    """Vista automática fica apagada (Mostrar ocultos traz); a do usuário sai; a de detalhe sai com a chamada."""
    def f(e):
        if FL.base(vid).startswith((AM.PREFIXO, CT.PREFIXO)):   # detalhe/corte: sai a chamada
            cid = FL.base(vid)[len(AM.PREFIXO):]
            e["chamadas"] = [c for c in e["chamadas"] if str(c.get("id")) != cid]
            e["vistas"].pop(vid, None)
        elif FL.base(vid) in AUTO_VISTAS:               # automática (também a de uma 2ª folha: "<id>/g:iso")
            e["vistas"].setdefault(vid, {})["apagada"] = True
        else:
            e["vistas_usuario"] = [v for v in e["vistas_usuario"] if str(v["id"]) != vid]
            e["vistas"].pop(vid, None)
        for v in e["vistas_usuario"]:
            if v.get("pai") == vid:
                v["pai"] = None
        e["cotas_usuario"] = [c for c in e["cotas_usuario"] if str(c.get("vista")) != vid]
        e["baloes_usuario"] = [b for b in e["baloes_usuario"] if str(b.get("vista")) != vid]
    ed.editar(I.t("Apagar vista"), f)


def titulo_vista(ed, vid: str, titulo: str):
    def f(e):
        v = e["vistas"].setdefault(vid, {})
        if str(titulo).strip():
            v["titulo"] = str(titulo).strip()
        else:
            v.pop("titulo", None)
    ed.editar(I.t("Título da vista"), f)


def alinhar_vista(ed, vid: str, alinhada: bool):
    def f(e):
        v = e["vistas"].setdefault(vid, {})
        if alinhada:
            v.pop("alinhada", None)
        else:
            v["alinhada"] = False
    ed.editar(I.t("Alinhar vista") if alinhada else I.t("Soltar alinhamento"), f)


def ocultar_barras(ed, vid: str, barras):
    def f(e):
        v = e["vistas"].setdefault(vid, {})
        v["ocultas"] = sorted(set(v.get("ocultas") or []) | set(barras), key=str)
    ed.editar(I.t("Ocultar barras"), f)


def mostrar_barras(ed, vid: str):
    ed.editar(I.t("Mostrar barras"), lambda e: e["vistas"].setdefault(vid, {}).pop("ocultas", None))


def restaurar_vistas(ed):
    """As vistas automáticas apagadas voltam (Mostrar ocultos)."""
    def f(e):
        for v in e["vistas"].values():
            v.pop("apagada", None)
    ed.editar(I.t("Mostrar vistas"), f)


def autobalao(ed, vid: str) -> int:
    """Autobalão do SOLIDWORKS numa vista: um balão por item da lista de corte visível nela, fora da vista e
    espaçados (os da isométrica automática já existem). → quantos foram postos."""
    from nucleo.detalhe import baloes as B
    v = next((v for fo in ed.des.folhas for v in fo.vistas if v.id == vid), None)
    if v is None:
        return 0
    loc = {f: v.local(*p) for f, p in v.geo.meio.items()}
    hw, hh = v.meia
    its = [(it.numero, it.chave, it.barras) for it in ed.des.lista.itens]
    ja = {(b.get("vista"), b.get("barra")) for b in ed.estado["baloes_usuario"]}
    novos = [b for b in B.automaticos(its, loc, hw, hh) if (vid, b["barra"]) not in ja]
    from nucleo.detalhe import ocupacao as OC
    fo = next(fo for fo in ed.des.folhas if v in fo.vistas)
    novos = OC.baloes_livres(fo, v, novos)                 # dentro da folha, fora das outras vistas e tabelas

    def f(e):
        k = 1 + max([int(b.get("id", 0)) for b in e["baloes_usuario"]] + [0])
        for b in novos:
            e["baloes_usuario"].append({"id": k, "vista": vid, "barra": b["barra"],
                                        "pos": [float(b["pos"][0]), float(b["pos"][1])]})
            k += 1
    ed.editar(I.t("Autobalão"), f)
    return len(novos)


# ---- cotas do usuário ---------------------------------------------------------------------------------------------
def nova_cota(ed, vid: str, tipo: str, nos: list, modo: str = "a", lado: float = 10.0, serie: str | None = None):
    def f(e):
        r = {"id": _id_cota(e), "vista": str(vid), "tipo": tipo, "nos": list(nos), "modo": modo,
             "lado": float(lado)}
        if serie:
            r["serie"] = serie
        e["cotas_usuario"].append(r)
    ed.editar(I.t("Cota"), f)


def _cota(e, rid):
    return next((c for c in e["cotas_usuario"] if str(c.get("id")) == str(rid)), None)


def afastar_cota_usuario(ed, d: dict):
    from nucleo.detalhe import cotas_usuario as CU
    lado = float(d["lado"])
    k = int(d.get("ordem", 0) or 0)
    r0 = _cota(ed.estado, d["rid"]) or {}
    if r0.get("serie") == "base":
        lado -= k * CU.PASSO * (1 if lado >= 0 else -1)
    ed.editar(I.t("Mover cota"), lambda e: (_cota(e, d["rid"]) or {}).update(lado=lado))


def props_cota(ed, rid, **campos):
    """texto, prefixo, sufixo, tol, modo (h/v/a) da Cota inteligente."""
    def f(e):
        c = _cota(e, rid)
        if c is None:
            return
        for k, v in campos.items():
            if k in ("texto", "prefixo", "sufixo", "tol", "modo") and v is not None:
                if str(v) == "" and k != "modo":
                    c.pop(k, None)
                else:
                    c[k] = str(v)
    ed.editar(I.t("Propriedades da cota"), f)


def apagar_cota(ed, rid):
    ed.editar(I.t("Apagar"), lambda e: e.update(cotas_usuario=[c for c in e["cotas_usuario"]
                                                               if str(c.get("id")) != str(rid)]))
