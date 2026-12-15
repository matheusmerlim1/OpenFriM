"""Montagem do SOLIDWORKS (.sldasm) → membros estruturais de todas as peças soldadas, já no sistema da montagem.

Cada componente ATIVO (não suprimido; os ocultos também entram — oculto é só vista) que é peça com membros é lido
por nucleo.sw_com.ler_doc e levado ao sistema da montagem pela transformação do componente (IMathTransform.ArrayData:
rotação 0–8 por linhas, translação 9–11 em m, escala 12; ponto da montagem = ponto da peça · R · s + t, a mesma
convenção do ModelToSketchTransform usado em sw_com). Submontagens: GetComponents(False) já devolve todos os níveis
com a transformação até a montagem de topo.

A leitura pelo COM (ler_montagem) só funciona com o SOLIDWORKS; transformar/juntar são puros e testados."""
from __future__ import annotations

from pathlib import Path

import numpy as np

_PONTOS = ("a", "b", "corte")           # barra: pontos (mm)
_PONTOS_CORPO = ("centro", "origem", "anel")
_VETORES_CORPO = ("normal",)


def matriz(arr) -> tuple[np.ndarray, np.ndarray, float]:
    """(R 3×3, t em mm, escala) do ArrayData do SOLIDWORKS."""
    a = np.asarray(arr, float)
    return a[:9].reshape(3, 3), a[9:12] * 1000.0, float(a[12] if len(a) > 12 and a[12] else 1.0)


def _pt(p, R, t, s):
    return (np.asarray(p, float) @ R) * s + t


def transformar(dados: dict, arr) -> dict:
    """Cópia de dados (ler_doc) com barras e corpos no sistema da montagem."""
    R, t, s = matriz(arr)
    membros = []
    for mb in dados.get("membros", []):
        barras = []
        for br in mb.get("barras", []):
            nb = dict(br)
            for k in _PONTOS:
                if br.get(k) is not None and len(br[k]):
                    nb[k] = np.round(_pt(br[k], R, t, s), 4).tolist()
            if br.get("cortes"):
                nb["cortes"] = [np.round(_pt(c, R, t, s), 3).tolist() if c is not None and len(c) else c
                                for c in br["cortes"]]
            barras.append(nb)
        membros.append({**mb, "barras": barras})      # segs = perfil 2D (plano do perfil): não muda
    corpos = []
    for c in dados.get("corpos", []):
        nc = dict(c)
        for k in _PONTOS_CORPO:
            if c.get(k) is not None:
                nc[k] = _pt(c[k], R, t, s).tolist()
        for k in _VETORES_CORPO:
            if c.get(k) is not None:
                nc[k] = (np.asarray(c[k], float) @ R).tolist()
        if c.get("furos"):
            nc["furos"] = [_pt(f, R, t, s).tolist() for f in c["furos"]]
        corpos.append(nc)
    return {**dados, "membros": membros, "corpos": corpos}


Y_PARA_Z = [1, 0, 0, 0, 0, 1, 0, -1, 0, 0, 0, 0, 1]      # (x, y, z) → (x, −z, y): o Y do SOLIDWORKS vira o Z (vertical)


def vertical_y(dados: dict) -> dict:
    """Documento com Y para cima (padrão do SOLIDWORKS) → sistema do programa (Z para cima, gravidade em −Z)."""
    return transformar(dados, Y_PARA_Z)


def juntar(partes: list[tuple[str, dict, list]], arquivo: str = "") -> dict:
    """[(nome do componente, dados da peça, ArrayData)] → um só dicionário (como ler_peca) com "componentes"."""
    membros, corpos, comps, mats = [], [], [], []
    for nome, dados, arr in partes:
        d = transformar(dados, arr)
        for mb in d["membros"]:
            membros.append({**mb, "recurso": f"{nome}/{mb.get('recurso', '')}",
                            "material": mb.get("material") or d.get("material", "")})
        corpos += [{**c, "nome": f"{nome}/{c.get('nome', '')}"} for c in d["corpos"]]
        comps.append({"nome": nome, "membros": len(d["membros"]), "corpos": len(d["corpos"])})
        if d.get("material"):
            mats.append(d["material"])
    return {"arquivo": arquivo, "material": mats[0] if mats else "", "membros": membros, "corpos": corpos,
            "componentes": comps}


def ler_montagem(caminho: str | Path, pid: int | None = None, log=lambda t: None) -> dict:
    """Abre a montagem SÓ PARA LEITURA (nada é gravado), lê as peças soldadas ativas e fecha se abriu aqui."""
    from . import sw_com as C, sw_proprio
    import pythoncom
    from win32com.client import VARIANT
    C._pc().CoInitialize()
    if pid:
        sw, criado = C.conectar(pid), False
    else:
        sw, pid, criado = sw_proprio.conectar(log)
    caminho = str(Path(caminho).resolve())
    try:
        e = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
        w = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
        doc = sw.OpenDoc6(caminho, 2, 1 | 2, "", e, w)                 # montagem, silencioso + só leitura
        if doc is None:
            raise RuntimeError(f"o SOLIDWORKS não abriu {caminho} (erro {e.value})")
        try:
            try:
                C.prop(doc, "ResolveAllLightWeightComponents", False)
            except Exception:  # noqa: BLE001
                pass
            partes, lidas, sup = [], {}, 0
            for c in C.prop(doc, "GetComponents", False) or ():
                if C.prop(c, "IsSuppressed"):
                    sup += 1
                    continue
                arq = str(C.prop(c, "GetPathName"))
                if not arq.lower().endswith(".sldprt"):
                    continue
                if arq not in lidas:
                    md = C.prop(c, "GetModelDoc2")
                    lidas[arq] = C.ler_doc(md, log) if md is not None else {"membros": [], "corpos": []}
                dados = lidas[arq]
                if not dados["membros"] and not dados["corpos"]:
                    continue
                nome = str(C.prop(c, "Name2"))
                partes.append((nome, dados, list(C.prop(C.prop(c, "Transform2"), "ArrayData"))))
                log(f"{nome}: {len(dados['membros'])} membro(s), {len(dados['corpos'])} corpo(s)")
            log(f"{len(partes)} componente(s) lido(s); {sup} suprimido(s) na configuração ativa (fora)")
            d = juntar(partes, caminho)
            d["arquivos"] = [a for a, x in lidas.items() if x["membros"] or x["corpos"]]   # peças: mudou → avisa
            return d
        finally:
            try:
                sw.CloseDoc(C.prop(doc, "GetTitle"))
            except Exception:  # noqa: BLE001
                pass
    finally:
        if criado:
            sw_proprio.fechar(pid)
