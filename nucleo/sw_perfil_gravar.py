"""Perfis de soldagem (.sldlfp) que nucleo.sw_gravar grava ao lado da peça: o contorno da seção do OpenFriM num
esboço no plano frontal de uma peça nova. Saiu de nucleo/sw_gravar.py (rodada 25 de tempo), que reexporta os nomes.

Rodada 25: o esboço é criado sem redesenhar (sw_invoca.SemRedesenho) e com as linhas cruas (Invoke direto); um perfil
com o mesmo contorno de um .sldlfp já gravado pelo OpenFriM na mesma pasta (registro .openfrim_perfis.json com o hash
do contorno) não é refeito — regravar o mesmo modelo não abre de novo uma peça por perfil."""
from __future__ import annotations

from pathlib import Path

import numpy as np


def _nova_peca(sw):
    return sw.NewDocument(sw.GetUserPreferenceStringValue(8), 0, 0, 0)        # template de peça padrão


def _plano_frontal(doc):
    """1º plano da peça (frontal, XY), cru (sw_invoca, r25: sem embrulhar cada recurso)."""
    from . import sw_invoca as I
    f = I.chamar(doc, "doc", "FirstFeature")
    while f is not None:
        if I.chamar(f, "recurso", "GetTypeName2") == "RefPlane":
            return f                                                         # 1º plano = frontal (XY)
        f = I.chamar(f, "recurso", "GetNextFeature")
    raise RuntimeError("peça sem plano frontal")


def _assinatura(anel_mm: list) -> str:
    """Hash do contorno do perfil (anéis arredondados a 1e-4 mm): perfil igual ao já gravado não é refeito."""
    import hashlib
    import json
    return hashlib.sha1(json.dumps([np.round(np.asarray(r, float), 4).tolist() for r in anel_mm]).encode()).hexdigest()


def perfil_igual(arquivo: Path, anel_mm: list) -> bool:
    """O .sldlfp já existe e foi gravado pelo OpenFriM com o mesmo contorno (registro <pasta>/.openfrim_perfis.json)."""
    import json
    reg = arquivo.parent / ".openfrim_perfis.json"
    try:
        return arquivo.exists() and json.loads(reg.read_text(encoding="utf-8")).get(arquivo.name) == \
            _assinatura(anel_mm)
    except (OSError, ValueError):
        return False


def _registrar_perfil(arquivo: Path, anel_mm: list) -> None:
    import json
    reg = arquivo.parent / ".openfrim_perfis.json"
    try:
        d = json.loads(reg.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d[arquivo.name] = _assinatura(anel_mm)
    try:
        reg.write_text(json.dumps(d, indent=1, sort_keys=True), encoding="utf-8")
    except OSError:
        pass


def segmentos_perfil(anel_mm: list) -> tuple[list, list]:
    """Contornos do perfil → (linhas [(a, b)], círculos [(centro, raio)]) em mm. Aresta que aparece em DOIS contornos
    (2LU: as cantoneiras se tocam nas pontas) é interna e sai: o SOLIDWORKS não varre esboço com linhas sobrepostas
    — criava o membro sem corpo nenhum (19/dez)."""
    from .perfis_sw import _eh_circulo
    linhas, circulos, conta = [], [], {}
    for r in anel_mm:
        r = np.asarray(r, float)
        if _eh_circulo(r):
            c = r.mean(axis=0)
            circulos.append((c, float(np.linalg.norm(r - c, axis=1).mean())))
            continue
        for a, b in zip(r, np.roll(r, -1, axis=0)):
            if np.linalg.norm(b - a) > 1e-4:
                k = tuple(sorted((tuple(np.round(a, 3)), tuple(np.round(b, 3)))))
                conta[k] = conta.get(k, 0) + 1
                linhas.append((k, a, b))
    return [(a, b) for k, a, b in linhas if conta[k] == 1], circulos


def gravar_perfil(sw, anel_mm: list, arquivo: Path) -> str:
    """Perfil de soldagem (.sldlfp) com o contorno no plano frontal (origem = linha do membro). Devolve a configuração
    a passar ao membro: "" — com uma configuração só, o SOLIDWORKS não aceita o nome dela ("default").
    Perfil com o mesmo contorno já gravado aqui (perfil_igual) não é refeito (r25)."""
    from . import sw_invoca as I
    from .sw_com import prop
    if perfil_igual(arquivo, anel_mm):
        return ""
    doc = _nova_peca(sw)
    try:
        with I.SemRedesenho(sw, doc):       # sem redesenhar a cada linha (r25)
            skm = doc.SketchManager
            doc.ClearSelection2(True)
            I.metodo(_plano_frontal(doc), "recurso", "Select2", False, 0)
            skm.InsertSketch(True)
            skm.AddToDB, skm.AutoSolve = True, False
            linhas, circulos = segmentos_perfil(anel_mm)
            for c, raio in circulos:
                I.chamar(skm, "skm", "CreateCircleByRadius", float(c[0]) / 1000.0, float(c[1]) / 1000.0, 0.0,
                         raio / 1000.0)
            for a, b in linhas:
                I.chamar(skm, "skm", "CreateLine", float(a[0]) / 1000.0, float(a[1]) / 1000.0, 0.0,
                         float(b[0]) / 1000.0, float(b[1]) / 1000.0, 0.0)
            skm.AddToDB, skm.AutoSolve = False, True
            skm.InsertSketch(True)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        e = doc.SaveAs3(str(arquivo), 0, 1)
        if e or not arquivo.exists():
            raise RuntimeError(f"o SOLIDWORKS não gravou o perfil {arquivo.name} (erro {e})")
        _registrar_perfil(arquivo, anel_mm)
        return ""
    finally:
        sw.CloseDoc(prop(doc, "GetTitle"))
