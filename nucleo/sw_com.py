"""Leitura de peça soldada pelo SOLIDWORKS (COM, pywin32) → dicionário de nucleo.leitor_sw.

Só funciona com o SOLIDWORKS instalado. A peça é aberta SÓ PARA LEITURA e em silêncio; se já estava aberta, é lida
como está e continua aberta; se foi aberta aqui, é fechada no fim (sem salvar).

Por membro estrutural (WeldMemberFeat): configuração do perfil, arquivo da biblioteca, esboço do perfil (subrecurso
ProfileFeature), linhas dos grupos (esboço 3D: coordenadas do modelo; esboço 2D: transformadas) e, para cada linha, o
contorno do sólido num plano perpendicular no meio dela (malha das faces do membro) — com ele o leitor acha a rotação,
o espelhamento e a posição da linha no perfil. Material: o do corpo (lista de corte) ou o da peça."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

PASSO_ARCO = 10.0                    # graus: arco do esboço vira trechos retos de até 10° (como membro_arcos)


# ---------------------------------------------------------------- COM

def _pc():
    import pythoncom
    return pythoncom


def prop(o, nome, *a):
    """Late binding: alguns métodos sem argumento viram propriedade; objeto COM devolvido não é chamado."""
    v = getattr(o, nome)
    if not a and hasattr(v, "_oleobj_"):
        return v
    return v(*a) if callable(v) else v


def instancias() -> dict:
    """{pid: SldWorks} dos SOLIDWORKS abertos (cada um registra 'SolidWorks_PID_<pid>' na Running Object Table)."""
    import win32com.client
    pc = _pc()
    out = {}
    try:
        rot, ctx = pc.GetRunningObjectTable(), pc.CreateBindCtx(0)
        for mk in rot.EnumRunning():
            n = mk.GetDisplayName(ctx, None)
            if n.startswith("SolidWorks_PID_"):
                try:
                    out[int(n.rsplit("_", 1)[1])] = win32com.client.Dispatch(
                        rot.GetObject(mk).QueryInterface(pc.IID_IDispatch))
                except Exception:  # noqa: BLE001 — instância ocupada/fechando
                    continue
    except Exception:  # noqa: BLE001 — sem ROT (sem COM): nenhuma
        pass
    return out


def conectar(pid: int | None = None):
    """O SOLIDWORKS do PID (testes: OPENFRIM_SW_PID); sem PID, a instância PRÓPRIA do OpenFriM, numa área de trabalho
    virtual separada (nucleo/sw_proprio.py) — nunca o SOLIDWORKS em que o usuário está trabalhando."""
    if pid:
        sw = instancias().get(int(pid))
        if sw is None:
            raise RuntimeError(f"o SOLIDWORKS de PID {pid} não está aberto")
        return sw
    from . import sw_proprio
    return sw_proprio.conectar()[0]


def disponivel() -> bool:
    try:
        import winreg
        winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, r"SldWorks.Application\CLSID")
        return True
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------- esboço do perfil

def segmentos_perfil(sk) -> list:
    """Linhas e arcos do esboço do perfil em mm (coordenadas do esboço), numa chamada cada (GetLines2/GetArcs2).
    Estilo ≠ contínuo = linha de centro/construção → ignorada."""
    out = []
    L = prop(sk, "GetLines2", 1) or ()
    for i in range(0, len(L), 12):
        v = L[i:i + 12]
        if v[2] != 0:
            continue
        out.append(["L"] + [round(x * 1000, 4) for x in (v[6], v[7], v[9], v[10])])
    A = prop(sk, "GetArcs2") or ()
    for i in range(0, len(A), 16):
        v = A[i:i + 16]
        if v[2] != 0:
            continue
        s, e, c = (v[6], v[7]), (v[9], v[10]), (v[12], v[13])
        if abs(s[0] - e[0]) < 1e-9 and abs(s[1] - e[1]) < 1e-9:
            r = math.hypot(s[0] - c[0], s[1] - c[1])
            out.append(["C", round(c[0] * 1000, 4), round(c[1] * 1000, 4), round(r * 1000, 4)])
        else:
            out.append(["A"] + [round(x * 1000, 4) for x in (*s, *e, *c)] + [int(v[15])])
    return out


# ---------------------------------------------------------------- linhas dos grupos

def _esboco_para_modelo(sk):
    """Função ponto do esboço (m) → modelo (mm). Esboço 3D: identidade."""
    try:
        if prop(sk, "Is3D"):
            return lambda p: np.asarray(p, float) * 1000
        a = np.array(prop(prop(sk, "ModelToSketchTransform"), "ArrayData"), float)
    except Exception:  # noqa: BLE001
        return lambda p: np.asarray(p, float) * 1000
    R, t, s = a[:9].reshape(3, 3), a[9:12], a[12] or 1.0
    Ri = np.linalg.inv(R)
    return lambda p: ((np.asarray(p, float) - t) @ Ri / s) * 1000


def _ponto(p):
    return (prop(p, "X"), prop(p, "Y"), prop(p, "Z"))


def linhas_do_segmento(seg) -> list[tuple[np.ndarray, np.ndarray]]:
    """Segmento do grupo → [(a, b)] em mm no modelo (arco: trechos retos de até PASSO_ARCO)."""
    import win32com.client
    d = win32com.client.dynamic.Dispatch(seg._oleobj_)
    para = _esboco_para_modelo(prop(seg, "GetSketch"))
    tipo = prop(seg, "GetType")
    if tipo == 0:                                                       # linha
        return [(para(_ponto(prop(d, "GetStartPoint2"))), para(_ponto(prop(d, "GetEndPoint2"))))]
    if tipo == 1:                                                       # arco
        c = para(_ponto(prop(d, "GetCenterPoint2")))
        a = para(_ponto(prop(d, "GetStartPoint2")))
        b = para(_ponto(prop(d, "GetEndPoint2")))
        u, v = a - c, b - c
        r = float(np.linalg.norm(u))
        normal = np.cross(u, v)
        if np.linalg.norm(normal) < 1e-9 * r * r:                     # semicírculo: normal pelo sentido do arco
            normal = np.array(prop(d, "GetNormalVector") or (0, 0, 1), float)
        normal /= np.linalg.norm(normal)
        try:
            sentido = int(prop(d, "Direction"))                       # 1 anti-horário em torno da normal do esboço
        except Exception:  # noqa: BLE001
            sentido = 1
        ang = math.atan2(float(np.cross(u, v) @ normal), float(u @ v))
        if sentido < 0:
            ang = ang - 2 * math.pi if ang > 0 else ang
        elif ang < 0:
            ang += 2 * math.pi
        k = max(1, int(math.ceil(abs(math.degrees(ang)) / PASSO_ARCO)))
        w = np.cross(normal, u)
        pts = [c + u * math.cos(ang * i / k) + w * math.sin(ang * i / k) for i in range(k + 1)]
        return list(zip(pts[:-1], pts[1:]))
    return []


# ---------------------------------------------------------------- corte do sólido

def triangulos(feat, nomes: set | None = None) -> list[np.ndarray]:
    """Malha das faces do recurso, por corpo sólido: [(n, 3, 3) em mm] (cada linha do membro costuma virar um corpo).
    nomes: recebe os nomes dos corpos (corpos_do_doc não precisa procurar face a face de novo)."""
    por = {}
    for fc in prop(feat, "GetFaces") or ():
        t = prop(fc, "GetTessTriangles", True)
        if not t:
            continue
        try:
            chave = str(prop(prop(fc, "GetBody"), "Name"))
        except Exception:  # noqa: BLE001
            chave = ""
        por.setdefault(chave, []).append(np.asarray(t, float).reshape(-1, 3, 3) * 1000)
    if nomes is not None:
        nomes |= set(por)
    return [np.vstack(v) for v in por.values()]


def corte_corpos(corpos: list[np.ndarray], a, b, raio: float, t: float = 0.5) -> np.ndarray:
    """Corte no meio da linha só do corpo que está nela (o mais perto da linha): membro paralelo vizinho do mesmo
    recurso não entra."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    e1 = (b - a) / np.linalg.norm(b - a)
    meio = a + (b - a) * t
    melhor, dist = np.zeros((0, 3)), np.inf
    for tri in corpos:
        P = corte(tri, a, b, raio, t)
        if not len(P):
            continue
        r = P - meio
        r -= (r @ e1)[:, None] * e1
        d = float(np.linalg.norm(r, axis=1).min())
        if d < dist:
            melhor, dist = P, d
    return melhor


def corte(tri: np.ndarray, a, b, raio: float, t: float = 0.5) -> np.ndarray:
    """Pontos do contorno do sólido no plano perpendicular à linha a–b no meio dela (só a até `raio` da linha)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    e1 = (b - a) / np.linalg.norm(b - a)
    meio = a + (b - a) * t
    if not len(tri):
        return np.zeros((0, 3))
    d = (tri - meio) @ e1                                               # (n, 3) distância dos vértices ao plano
    cruza = (d.min(axis=1) < 0) & (d.max(axis=1) > 0)
    T, D = tri[cruza], d[cruza]
    # cada triângulo que cruza o plano dá um segmento do contorno (2 arestas cortadas); face plana comprida vira
    # poucos triângulos longos → os segmentos são reamostrados (senão o corte teria só os cantos)
    cortes = np.full((len(T), 3, 3), np.nan)
    for k, (p0, p1) in enumerate(((0, 1), (1, 2), (2, 0))):
        m = (D[:, p0] * D[:, p1]) < 0
        s = D[m, p0] / (D[m, p0] - D[m, p1])
        cortes[m, k] = T[m, p0] + (T[m, p1] - T[m, p0]) * s[:, None]
    ok = ~np.isnan(cortes[:, :, 0])
    segs = [cortes[i][ok[i]][:2] for i in range(len(T)) if ok[i].sum() >= 2]
    passo = max(raio / 80, 0.5)
    pts = []
    for p, q in segs:
        n = max(1, int(math.ceil(np.linalg.norm(q - p) / passo)))
        pts.append(p + (q - p) * (np.arange(n + 1)[:, None] / n))
    P = np.vstack(pts) if pts else np.zeros((0, 3))
    if len(P):
        r = P - meio
        r -= (r @ e1)[:, None] * e1
        P = P[np.linalg.norm(r, axis=1) <= raio]
    return P


# ---------------------------------------------------------------- material

def _material(obj, config: str = "") -> str:
    import pythoncom
    import win32com.client
    from win32com.client import VARIANT
    try:
        d = win32com.client.dynamic.Dispatch(obj._oleobj_)
    except Exception:  # noqa: BLE001
        return ""
    for nome in ("GetMaterialPropertyName2", "GetMaterialPropertyName"):
        try:
            db = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BSTR, "")
            r = getattr(d, nome)(config, db)
            if isinstance(r, tuple):
                r = r[0]
            if r:
                return str(r)
        except Exception:  # noqa: BLE001
            continue
    return ""


# ---------------------------------------------------------------- peça

def abrir(sw, caminho: str | Path):
    """(documento, aberto_aqui). Só para leitura, em silêncio."""
    import pythoncom
    from win32com.client import VARIANT
    caminho = str(Path(caminho).resolve())
    for d in prop(sw, "GetDocuments") or ():
        try:
            if str(prop(d, "GetPathName")).lower() == caminho.lower():
                return d, False
        except Exception:  # noqa: BLE001
            continue
    e = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    w = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    # documento VISÍVEL (na instância própria, que fica na área de trabalho virtual separada): aberto invisível, o
    # SOLIDWORKS não tem a malha das faces (GetTessTriangles → exceção) nem as linhas do esboço (GetLines2 vazio)
    doc = sw.OpenDoc6(caminho, 1, 1 | 2, "", e, w)                    # peça, silencioso + só leitura
    if doc is None:
        raise RuntimeError(f"o SOLIDWORKS não abriu {caminho} (erro {e.value})")
    return doc, True


CAIU = (-2147417848, -2147417851, -2147023174, -2147023170)   # desconectado / exceção no servidor / RPC indisponível


class SolidworksCaiu(RuntimeError):
    """O SOLIDWORKS parou no meio da leitura (o que já foi lido fica em `feitos`)."""


def _caiu(ex) -> bool:
    return bool(getattr(ex, "args", None)) and ex.args[0] in CAIU


def ler_doc(doc, log=lambda t: None, feitos: dict | None = None) -> dict:
    """Membros estruturais do documento aberto → dicionário de nucleo.leitor_sw. feitos = {nome: membro} já lidos
    (numa tentativa anterior que derrubou o SOLIDWORKS): pulados; o membro que derrubou é tentado de novo."""
    from . import perfis_sw as P
    feitos = {} if feitos is None else feitos
    mat_peca = _material(doc)
    ordem = []
    try:
        f = prop(doc, "FirstFeature")
        while f is not None:
            if prop(f, "GetTypeName2") == "WeldMemberFeat":
                nome = prop(f, "Name")
                ordem.append(nome)
                if nome not in feitos:
                    try:
                        feitos[nome] = _membro(f, mat_peca, P)
                        log(f"{nome}: {feitos[nome]['perfil']} — {len(feitos[nome]['barras'])} linha(s)")
                    except Exception as ex:  # noqa: BLE001 — segue com os demais membros
                        if _caiu(ex):
                            raise SolidworksCaiu(nome) from ex
                        feitos[nome] = {"recurso": nome, "perfil": "", "segs": [], "barras": [], "erro": str(ex)}
                        log(f"{nome}: não lido ({ex})")
            f = prop(f, "GetNextFeature")
    except SolidworksCaiu:
        raise
    except Exception as ex:  # noqa: BLE001
        if _caiu(ex):
            raise SolidworksCaiu(ordem[-1] if ordem else "") from ex
        raise
    from .sw_corpos import corpos_do_doc
    try:                                    # chapas e demais corpos (não membros)
        corpos = corpos_do_doc(doc, log, {c for mb in feitos.values() for c in mb.get("_corpos", ())}
                               if feitos and all("_corpos" in mb or mb.get("erro") for mb in feitos.values()) else None)
    except Exception as ex:  # noqa: BLE001
        if _caiu(ex):
            raise SolidworksCaiu("corpos") from ex
        corpos = []
        log(f"corpos que não são membros: não lidos ({ex})")
    return {"arquivo": str(prop(doc, "GetPathName")), "material": mat_peca,
            "membros": [feitos[n] for n in ordem if n in feitos], "corpos": corpos}


def _membro(f, mat_peca, P) -> dict:
    d = prop(f, "GetDefinition")
    segs = []
    sub = prop(f, "GetFirstSubFeature")
    while sub is not None:
        if prop(sub, "GetTypeName2") == "ProfileFeature":
            segs = segmentos_perfil(prop(sub, "GetSpecificFeature2"))
            break
        sub = prop(sub, "GetNextSubFeature")
    tam = 0.0
    if segs:
        try:
            pts = np.vstack(P.aneis_de_segmentos(segs))
            tam = float(np.linalg.norm(np.ptp(pts, axis=0)))
        except ValueError:
            tam = 0.0
    corpos: set = set()
    tri = triangulos(f, corpos)
    mat = ""
    faces = prop(f, "GetFaces") or ()
    if faces:
        try:
            mat = _material(prop(faces[0], "GetBody"))
        except Exception:  # noqa: BLE001
            mat = ""
    barras = []
    for g in prop(d, "Groups") or ():
        for s in prop(g, "Segments") or ():
            for a, b in linhas_do_segmento(s):
                if np.linalg.norm(b - a) < 1e-6:
                    continue
                br = {"a": np.round(a, 4).tolist(), "b": np.round(b, 4).tolist()}
                if tam:
                    # 3 cortes: o do meio pode cair justo na face de outro membro que cruza ali
                    br["corte"] = np.round(corte_corpos(tri, a, b, 1.05 * tam), 3).tolist()
                    br["cortes"] = [np.round(corte_corpos(tri, a, b, 1.05 * tam, t), 3).tolist() for t in (0.3, 0.7)]
                barras.append(br)
    return {"recurso": prop(f, "Name"), "perfil": str(prop(d, "ConfigurationName") or ""),
            "biblioteca": str(prop(d, "WeldmentProfilePath") or ""), "material": mat or "", "segs": segs,
            "barras": barras, "_corpos": sorted(corpos)}


def ler_peca(caminho: str | Path, pid: int | None = None, log=lambda t: None, tentativas: int = 3) -> dict:
    """Lê a peça soldada (abre só para leitura; fecha se abriu aqui). Se o SOLIDWORKS PRÓPRIO cai no meio (peça
    grande — peça grande, 15/dez), abre outro e continua dos membros que faltam (o que derrubou é tentado de novo)."""
    pc = _pc()
    pc.CoInitialize()
    from . import sw_proprio
    feitos: dict = {}
    for k in range(tentativas):
        if pid:
            sw, criado = conectar(pid), False
        else:                               # SOLIDWORKS próprio, na área de trabalho virtual separada
            sw, pid_p, criado = sw_proprio.conectar(log)
        try:
            doc, aqui = abrir(sw, caminho)
            try:
                return ler_doc(doc, log, feitos)
            finally:
                if aqui:
                    try:
                        sw.CloseDoc(prop(doc, "GetTitle"))
                    except Exception:  # noqa: BLE001
                        pass
        except SolidworksCaiu as ex:
            if pid or k == tentativas - 1:  # SOLIDWORKS do usuário: não reabre
                raise RuntimeError(f"o SOLIDWORKS parou lendo {ex} ({len(feitos)} membro(s) já lidos)") from ex
            log(f"o SOLIDWORKS parou lendo {ex}; abrindo outro e continuando ({len(feitos)} membro(s) já lidos)…")
        finally:
            if criado:                      # aberto só para esta leitura: fecha (RAM ≤ 1/6 da livre)
                sw_proprio.fechar(pid_p)
    raise RuntimeError("leitura do SOLIDWORKS não concluída")
