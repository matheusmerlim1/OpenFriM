"""Grava o modelo como PEÇA SOLDADA nativa do SOLIDWORKS (.sldprt), no SOLIDWORKS próprio do OpenFriM (área de trabalho
virtual separada — nucleo/sw_proprio.py; o SOLIDWORKS do usuário não é tocado).

Como o usuário modela: recurso Soldagem → UM esboço 3D com as linhas das barras → UM membro estrutural por perfil (um
grupo por barra, cada um com o seu ângulo). O perfil de cada seção é gravado como perfil de soldagem (.sldlfp) na pasta
"<nome> - perfis SOLIDWORKS" ao lado da peça, desenhado com o contorno da seção do OpenFriM (nucleo.perfil_3d: os
raios do catálogo do SOLIDWORKS, a forma editada ou as dimensões) — o sólido fica igual ao da vista 3D do programa.

Orientação: num esboço 3D, o SOLIDWORKS põe o perfil de uma linha na direção u com os eixos (e0, f0) de base_perfil(u)
(medido no Gerador de modelo 3D do Navisworks, perfis.base_perfil) girados pelo ângulo do grupo. O contorno é gravado
com x = eixo local 2 e y = eixo local 3 (base de mesma mão do SOLIDWORKS: e2 × e3 = eixo 1); o ângulo do grupo é o que
leva e0 até o eixo local 2 da barra; o ponto de inserção (cardinal) desloca a linha.

Datacard (padrão Friplan): Title/TitlePT, Spec/SpecPT, Material/MaterialPT, Mass, Description na peça; Title/TitlePT,
Spec/SpecPT (com o comprimento), Material/MaterialPT e Mass em cada item da lista de corte. Material: o da biblioteca
do SOLIDWORKS de mesmo nome (o OpenFriM aplica o material à PEÇA — a API não aplica por corpo); sem equivalente, o
nome do material do modelo vai como texto nas propriedades.

Aparar/Estender de perfil: recurso nativo Aparar/Estender do SOLIDWORKS depois dos membros (nucleo/sw_aparar.py)."""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

import numpy as np

SNAPS = (9, 60, 249, 266, 275, 276)      # capturas do esboço desligadas durante a criação (como o Gerador NWD)
SW_TEXTO, SW_SUBSTITUIR = 30, 1          # swCustomInfoText, swCustomPropertyReplaceValue
EQUIVALENTES = {"A36": ("solidworks materials", "ASTM A36 Steel"),
                "S355": ("SolidWorks DIN Materials", "1.0045 (S355JR)"),
                "S235": ("SolidWorks DIN Materials", "1.0038 (S235JRG2)"),
                "AISI1020": ("solidworks materials", "AISI 1020")}


# ---------------------------------------------------------------- geometria (sem SOLIDWORKS)

def base_perfil(u) -> tuple[np.ndarray, np.ndarray]:
    """(e0, f0): eixos X e Y do esboço do perfil, no modelo, para um membro de ângulo 0 na direção u (esboço 3D)."""
    a, b, c = (float(x) for x in np.asarray(u, float) / np.linalg.norm(u))
    if c < -1 + 1e-9:
        return np.array([1.0, 0, 0]), np.array([0, -1.0, 0])
    return (np.array([1 - a * a / (1 + c), -a * b / (1 + c), -a]),
            np.array([-a * b / (1 + c), 1 - b * b / (1 + c), -b]))


def angulo_grupo(u, e2) -> float:
    """Ângulo (rad) do grupo que leva o X do esboço do perfil até o eixo local 2 da barra."""
    e0, f0 = base_perfil(u)
    return math.atan2(float(e2 @ f0), float(e2 @ e0))


def nome_arquivo(nome: str) -> str:
    """Nome de arquivo/recurso aceito pelo SOLIDWORKS. O perfil com deslocamento do nó ("<seção> @x,y", planejar)
    vira "<seção> desl x_y" com "p" no lugar do ponto decimal: o SOLIDWORKS recusava gravar o .sldlfp com "@", "," e
    pontos no nome (erro 8, 19/dez)."""
    txt = str(nome)
    if " @" in txt:
        base, desl = txt.rsplit(" @", 1)
        txt = f"{base} desl {desl.replace(',', '_').replace('.', 'p')}"
    return re.sub(r'[\\/:*?"<>|@,]+', "_", txt).strip() or "perfil"


def planejar(m) -> dict:
    """{"perfis": {perfil: [anéis (x = local 2, y = local 3), mm]}, "membros": {membro: [(p1, p2, ângulo), …] em mm},
    "perfil_de"/"secao_de"/"material": {membro: nome}, "barras": {membro: [barras]}, "comprimento": {membro: mm}} —
    barras de comprimento nulo ficam de fora. A linha do esboço fica no NÓ (como o usuário modela): o ponto de inserção
    e o deslocamento do nó vão para o desenho do perfil (perfil "<seção> @x,y"), e a peça volta ligada. Membro = um por
    seção/perfil; barras de Treliça vão num membro com o nome da feature e da função (trelica_combinar.marcador), que a
    leitura reagrupa na feature."""
    from .perfil_3d import aneis, deslocamento_caixa, eixos_barra
    from .sap.geometria import deslocamentos_no
    from .trelica_combinar import marcadores
    marc = marcadores(m)
    perfis, membros, perfil_de, secao_de, material, barras, comp = {}, {}, {}, {}, {}, {}, Counter()
    chave_membro: dict = {}
    for f in sorted(m.barras):
        b = m.barras[f]
        nome = b.get("secao")
        s = m.secoes.get(nome, {})
        ni, nj = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
        oi, oj = deslocamentos_no(m, f) if b.get("jt_off") else (np.zeros(3), np.zeros(3))
        xi, xj = ni + oi, nj + oj
        if np.linalg.norm(xj - xi) < 1e-6:
            continue
        x1, e2, e3 = eixos_barra(xi, xj, float(b.get("ang", 0.0) or 0.0))
        c = deslocamento_caixa(int(b.get("cardinal", 10) or 10), s)
        if np.allclose(oi, oj, atol=1e-6):                    # linha no nó; o resto no desenho do perfil
            o2, o3 = round(float(c[1] + oi @ e2), 6), round(float(c[0] + oi @ e3), 6)
            p1, p2 = ni + (oi @ x1) * x1, nj + (oi @ x1) * x1
        else:                                                  # nós com deslocamentos diferentes: linha deslocada
            o2 = o3 = 0.0
            p1, p2 = xi + c[0] * e3 + c[1] * e2, xj + c[0] * e3 + c[1] * e2
        pk = nome if abs(o2) < 1e-6 and abs(o3) < 1e-6 else f"{nome} @{round(o2, 3):g},{round(o3, 3):g}"
        if pk not in perfis:
            perfis[pk] = [np.c_[r[:, 1] + o2, r[:, 0] + o3] for r in aneis(s)]
        rotulo = marc.get(f, nome)
        if (rotulo, pk) not in chave_membro:
            k = sum(1 for r, _ in chave_membro if r == rotulo)
            chave_membro[(rotulo, pk)] = rotulo if not k else f"{rotulo} ({k + 1})"
        mb = chave_membro[(rotulo, pk)]
        perfil_de[mb], secao_de[mb], material[mb] = pk, nome, s.get("Material") or ""
        membros.setdefault(mb, []).append((p1, p2, angulo_grupo(xj - xi, e2)))
        barras.setdefault(mb, []).append(f)
        comp[mb] += float(np.linalg.norm(xj - xi))
    from .sw_aparar import plano_aparos
    aparos, avisos = plano_aparos(m)                          # Aparar/Estender de perfil → recurso Trim/Extend do SW
    return {"perfis": perfis, "membros": membros, "perfil_de": perfil_de, "secao_de": secao_de, "material": material,
            "barras": barras, "comprimento": dict(comp), "aparos": aparos, "avisos_aparos": avisos}


def vertices_previstos(p1, p2, anel, ang) -> np.ndarray:
    """Vértices do sólido na ponta p1 (mm), como o SOLIDWORKS os põe (testes de orientação)."""
    e0, f0 = base_perfil(np.subtract(p2, p1))
    ex, ey = math.cos(ang) * e0 + math.sin(ang) * f0, -math.sin(ang) * e0 + math.cos(ang) * f0
    return np.array([np.asarray(p1, float) + x * ex + y * ey for x, y in anel])


def material_sw(nome: str) -> tuple[str, str] | None:
    """(biblioteca, material) do SOLIDWORKS para o material do modelo — o de mesmo nome ou o equivalente."""
    from . import materiais as M
    if nome in EQUIVALENTES:
        return EQUIVALENTES[nome]
    for bib, mats in M.bibliotecas().items():
        if not bib.startswith("SOLIDWORKS — "):
            continue
        for mt in mats:
            if nome in (mt.nome_modelo, mt.nome):
                return bib.split(" — ", 1)[1], mt.nome
    return None


# ---------------------------------------------------------------- SOLIDWORKS (COM)

def _call(obj, nome, *args):
    """Chama MÉTODO mesmo quando o pywin32 o confunde com propriedade (DISPID guardado por nome — sw_invoca, r25:
    cada nome aqui é de uma interface só)."""
    import win32com.client
    from . import sw_invoca as I
    r = I.metodo(obj, "gravar", nome, *args)
    return win32com.client.Dispatch(r) if type(r).__name__ == "PyIDispatch" else r


def _arr(objs):
    import pythoncom
    from win32com.client import VARIANT
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, [getattr(x, "_oleobj_", x) for x in objs])


def _nova_peca(sw):
    return sw.NewDocument(sw.GetUserPreferenceStringValue(8), 0, 0, 0)        # template de peça padrão


def _plano_frontal(doc):
    from .sw_com import prop
    f = prop(doc, "FirstFeature")
    while f is not None:
        if prop(f, "GetTypeName2") == "RefPlane":
            return f                                                         # 1º plano = frontal (XY)
        f = prop(f, "GetNextFeature")
    raise RuntimeError("peça sem plano frontal")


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
    a passar ao membro: "" — com uma configuração só, o SOLIDWORKS não aceita o nome dela ("default")."""
    from . import sw_invoca as I
    from .sw_com import prop
    doc = _nova_peca(sw)
    try:
        skm = doc.SketchManager
        doc.ClearSelection2(True)
        _plano_frontal(doc).Select2(False, 0)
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
        return ""
    finally:
        sw.CloseDoc(prop(doc, "GetTitle"))


def _props(mgr, valores):
    for nome, valor in valores:
        try:
            _call(mgr, "Add3", nome, SW_TEXTO, str(valor), SW_SUBSTITUIR)
        except Exception:  # noqa: BLE001 — propriedade é complemento: segue
            pass


def _datacard(doc, arquivo: Path, titulo: str, mat_txt: str | None, plano: dict) -> int:
    """Propriedades da peça e dos itens da lista de corte (padrão Friplan). Devolve quantos itens ganharam datacard."""
    from .sw_com import prop
    nome = arquivo.name
    mat = f'"SW-Material@{nome}"' if mat_txt is None else mat_txt
    spec = "Estrutura metálica — " + ", ".join(sorted(set(plano["secao_de"].values())))
    _props(doc.Extension.CustomPropertyManager(""), [
        ("Title", titulo), ("TitlePT", titulo), ("Spec", spec), ("SpecPT", spec),
        ("Material", mat), ("MaterialPT", mat),
        ("Mass", f'"SW-Mass@{nome}"'), ("Description", "Gerado pelo OpenFriM")])
    n = 0
    f = prop(doc, "FirstFeature")
    while f is not None:
        if prop(f, "GetTypeName2") == "SolidBodyFolder":
            sub = prop(f, "GetFirstSubFeature")
            while sub is not None:
                if prop(sub, "GetTypeName2") == "CutListFolder":
                    ref = f"@@@{prop(sub, 'Name')}@{nome}"
                    perfil = _perfil_do_item(sub, plano)
                    m_item = f'"SW-Material{ref}"' if mat_txt is None else mat_txt
                    sp = f'{perfil} x "LENGTH{ref}"mm'
                    _props(sub.CustomPropertyManager, [
                        ("Title", "Perfil " + perfil), ("TitlePT", "Perfil " + perfil), ("Spec", sp), ("SpecPT", sp),
                        ("Material", m_item), ("MaterialPT", m_item), ("Mass", f'"SW-Mass{ref}"')])
                    n += 1
                sub = prop(sub, "GetNextSubFeature")
        f = prop(f, "GetNextFeature")
    return n


def _perfil_do_item(pasta, plano: dict) -> str:
    """Perfil do item da lista de corte: a seção cujo membro gerou o 1º corpo do item."""
    from .sw_com import prop
    try:
        corpos = list(prop(prop(pasta, "GetSpecificFeature2"), "GetBodies") or ())   # pasta → BodyFolder (19/dez)
        for c in corpos:
            for fe in (prop(c, "GetFeatures") or ()):
                if prop(fe, "GetTypeName2") == "WeldMemberFeat":
                    nm = str(prop(fe, "Name"))
                    return next((s for k, s in plano["secao_de"].items() if nome_arquivo(k) == nm), nm)
    except Exception:  # noqa: BLE001
        pass
    return next(iter(plano["secao_de"].values()), "")


def gravar_sldprt(m, caminho: str | Path, log=lambda t: None, pid: int | None = None) -> dict:
    """Grava o modelo como peça soldada .sldprt. pid: SOLIDWORKS de teste (OPENFRIM_SW_PID); sem ele, o próprio
    (aberto e fechado aqui se não estava aberto). Devolve {"arquivo", "membros", "barras", "perfis", "material"}."""
    import pythoncom
    from . import sw_com, sw_proprio
    from . import sw_invoca as I
    from .sw_com import prop
    caminho = Path(caminho).resolve()
    plano = planejar(m)
    if not plano["membros"]:
        raise ValueError("o modelo não tem barras para gravar no SOLIDWORKS")
    pythoncom.CoInitialize()
    if pid:
        sw, criado = sw_com.conectar(pid), False
    else:
        sw, pid, criado = sw_proprio.conectar(log)
    try:
        pasta = caminho.parent / f"{caminho.stem} - perfis SOLIDWORKS"
        libs = {}
        for pk, anel in plano["perfis"].items():
            arq = pasta / (nome_arquivo(pk) + ".sldlfp")
            libs[pk] = (arq, gravar_perfil(sw, anel, arq))
        log(f"{len(libs)} perfil(is) de soldagem gravados em {pasta.name}")
        for k in SNAPS:
            sw.SetUserPreferenceToggle(k, False)
        doc = _nova_peca(sw)
        try:
            with I.SemRedesenho(sw, doc):     # sem redesenhar vista/árvore durante a criação (r25)
                fm, skm = doc.FeatureManager, doc.SketchManager
                _call(fm, "InsertWeldmentFeature")
                doc.ClearSelection2(True)
                skm.Insert3DSketch(True)
                skm.AddToDB, skm.AutoSolve = True, False
                segs = {nome: [I.chamar(skm, "skm", "CreateLine", *(p1 / 1000.0), *(p2 / 1000.0))
                               for p1, p2, _ in L] for nome, L in plano["membros"].items()}
                skm.AddToDB, skm.AutoSolve = False, True
                skm.Insert3DSketch(True)
                for nome, L in plano["membros"].items():
                    grupos = []
                    for sg, (_, _, ang) in zip(segs[nome], L):
                        g = _call(fm, "CreateStructuralMemberGroup")
                        g.Segments = _arr([sg])
                        g.Angle = float(ang)
                        try:
                            g.ApplyCornerTreatment = False
                        except Exception:  # noqa: BLE001
                            pass
                        grupos.append(g)
                    doc.ClearSelection2(True)
                    arq, cfg = libs[plano["perfil_de"][nome]]
                    fe = _call(fm, "InsertStructuralWeldment5", str(arq), 1, True, _arr(grupos), cfg)
                    if fe is None:
                        raise RuntimeError(f"o SOLIDWORKS não criou o membro estrutural {nome}")
                    try:
                        fe.Name = nome_arquivo(nome)
                    except Exception:  # noqa: BLE001
                        pass
                    log(f"membro estrutural {nome}: {len(L)} barra(s)")
                from .sw_aparar import aplicar_sw
                for t in plano["avisos_aparos"]:
                    log("aviso: " + t)
                aplicar_sw(doc, fm, plano, _arr, log, _call)
                mats = Counter(plano["material"][n] for n in plano["membros"] for _ in plano["membros"][n])
                mat_modelo = mats.most_common(1)[0][0] if mats else ""
                eq = material_sw(mat_modelo) if mat_modelo else None
                mat_txt = None
                if eq:
                    _call(doc, "SetMaterialPropertyName2", "", eq[0], eq[1])
                else:
                    mat_txt = mat_modelo or "-"
                if len(mats) > 1:
                    log("aviso: a peça leva um material só (" + (eq[1] if eq else mat_modelo) + "); no modelo há "
                        + ", ".join(sorted(mats)))
                _call(doc, "ForceRebuild3", False)
                n_itens = _datacard(doc, caminho, caminho.stem, mat_txt, plano)
                _call(doc, "ForceRebuild3", False)
            caminho.parent.mkdir(parents=True, exist_ok=True)
            e = doc.SaveAs3(str(caminho), 0, 1)
            if e or not caminho.exists():
                raise RuntimeError(f"o SOLIDWORKS não salvou {caminho} (erro {e})")
            log(f"datacard em {n_itens} item(ns) da lista de corte")
        finally:
            try:
                sw.CloseDoc(prop(doc, "GetTitle"))
            except Exception:  # noqa: BLE001
                pass
    finally:
        if criado:
            sw_proprio.fechar(pid)
    return {"arquivo": str(caminho), "membros": len(plano["membros"]),
            "barras": sum(len(v) for v in plano["membros"].values()), "perfis": sorted(set(plano["secao_de"].values())),
            "material": (eq[1] if eq else mat_modelo)}
