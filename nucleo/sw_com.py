"""Leitura de peça soldada pelo SOLIDWORKS (COM, pywin32) → dicionário de nucleo.leitor_sw.

Só funciona com o SOLIDWORKS instalado. A peça é aberta SÓ PARA LEITURA e em silêncio; se já estava aberta, é lida
como está e continua aberta; se foi aberta aqui, é fechada no fim (sem salvar).

Por membro estrutural (WeldMemberFeat): configuração do perfil, arquivo da biblioteca, esboço do perfil (subrecurso
ProfileFeature), linhas dos grupos (esboço 3D: coordenadas do modelo; esboço 2D: transformadas) e, para cada linha, o
contorno do sólido num plano perpendicular no meio dela (malha das faces do membro) — com ele o leitor acha a rotação,
o espelhamento e a posição da linha no perfil. Material: o do corpo (lista de corte) ou o da peça."""
from __future__ import annotations

from pathlib import Path

from . import sw_invoca as I
from .sw_corte import caixas, corte, corte_corpos
from .sw_malha import triangulos
from .sw_membro import PASSO_ARCO, _esboco_para_modelo, _membro, _ponto, linhas_do_segmento, segmentos_perfil

__all__ = ["caixas", "corte", "corte_corpos", "triangulos", "PASSO_ARCO", "_esboco_para_modelo", "_membro", "_ponto",
           "linhas_do_segmento", "segmentos_perfil"]   # reexportados (corte e malha do sólido, leitura do membro)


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


def pids_abertos() -> set[int]:
    """PIDs dos SOLIDWORKS abertos, só pelos nomes da Running Object Table (sem pegar o objeto de nenhum)."""
    pc = _pc()
    out = set()
    try:
        rot, ctx = pc.GetRunningObjectTable(), pc.CreateBindCtx(0)
        for mk in rot.EnumRunning():
            n = mk.GetDisplayName(ctx, None)
            if n.startswith("SolidWorks_PID_"):
                out.add(int(n.rsplit("_", 1)[1]))
    except Exception:  # noqa: BLE001 — sem ROT (sem COM): nenhum
        pass
    return out


def instancias(pids=None) -> dict:
    """{pid: SldWorks} dos SOLIDWORKS abertos (cada um registra 'SolidWorks_PID_<pid>' na Running Object Table).
    pids: só esses — o objeto dos outros (o SOLIDWORKS do usuário, o de outro programa) nem é pedido: com um deles
    ocupado, pegar todos levava 1,8 s a cada conexão (rodada 24 de tempo)."""
    import win32com.client
    pc = _pc()
    out = {}
    try:
        rot, ctx = pc.GetRunningObjectTable(), pc.CreateBindCtx(0)
        for mk in rot.EnumRunning():
            n = mk.GetDisplayName(ctx, None)
            if n.startswith("SolidWorks_PID_"):
                if pids is not None and int(n.rsplit("_", 1)[1]) not in pids:
                    continue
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
        sw = instancias({int(pid)}).get(int(pid))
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


# ---------------------------------------------------------------- material

def _material(obj, config: str = "") -> str:
    import pythoncom
    import win32com.client
    from win32com.client import VARIANT
    try:
        d = win32com.client.dynamic.Dispatch(getattr(obj, "_oleobj_", obj))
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
    try:                                    # recursos crus pelo Invoke direto (sw_invoca, r25)
        f = I.chamar(doc, "doc", "FirstFeature")
        while f is not None:
            if I.chamar(f, "recurso", "GetTypeName2") == "WeldMemberFeat":
                nome = I.chamar(f, "recurso", "Name")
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
            f = I.chamar(f, "recurso", "GetNextFeature")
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
