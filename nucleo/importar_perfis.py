"""Biblioteca de perfis de soldagem do SOLIDWORKS → catálogo LOCAL do OpenFriM (nucleo.perfis_sw.ARQ_CATALOGO).

Pastas (15/dez: "tem tubos que não estão no programa" — a biblioteca da empresa, ex. C:\\SolidworksDB\\Weldment
Profiles com os tubos NBR 5590, não era lida): todas as "Weldment Profile Folders" das opções do SOLIDWORKS
(registro, todas as versões) + a pasta padrão da instalação. Os dados são do SOLIDWORKS: ficam só nesta máquina.

Cada .sldlfp é uma peça com uma configuração por tamanho; o esboço do perfil (ProfileFeature) de cada configuração
é gravado em bruto (ARQ_BRUTO); nucleo.perfis_sw.catalogo_de_brutos calcula as propriedades exatas pelo contorno."""
from __future__ import annotations

import json
import time
from pathlib import Path

from nucleo import perfis_sw as P

PADRAO = Path(r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\data\weldment profiles")


def pastas() -> list[Path]:
    """Pastas de perfis que o SOLIDWORKS usa nesta máquina (as que existem), a padrão primeiro."""
    achadas = [PADRAO]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\SolidWorks") as raiz:
            i = 0
            while True:
                try:
                    versao = winreg.EnumKey(raiz, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(raiz, versao + r"\ExtReferences") as k:
                        v, _ = winreg.QueryValueEx(k, "Weldment Profile Folders")
                        achadas += [Path(p.strip()) for p in str(v).split(";") if p.strip()]
                except OSError:
                    continue
    except ImportError:                     # fora do Windows
        pass
    out = []
    for p in achadas:
        if p.is_dir() and all(p.resolve() != q.resolve() for q in out):
            out.append(p)
    return out


def chave(raiz: Path, arq: Path) -> str:
    """Pasta padrão: '<norma>/<arquivo>' (como antes); outra pasta: '<pasta-mãe>/<subpasta>/<arquivo>'."""
    rel = arq.relative_to(raiz).as_posix()
    return rel if raiz.resolve() == PADRAO.resolve() else f"{raiz.parent.name}/{rel}"


def segmentos(sk) -> list:
    """Linhas e arcos do esboço em mm, numa só chamada cada (GetLines2/GetArcs2: chamar segmento a segmento pelo COM
    custa ~40 ms por propriedade). Linha de estilo ≠ contínuo = linha de centro/construção → ignorada."""
    out = []
    L = sk.GetLines2(1) or ()
    for i in range(0, len(L), 12):
        v = L[i:i + 12]
        if v[2] != 0:                                  # estilo tracejado / traço-ponto: construção
            continue
        out.append(["L"] + [round(x * 1000, 4) for x in (v[6], v[7], v[9], v[10])])
    A = sk.GetArcs2 or ()
    for i in range(0, len(A), 16):
        v = A[i:i + 16]
        if v[2] != 0:
            continue
        s, e, c = (v[6], v[7]), (v[9], v[10]), (v[12], v[13])
        if abs(s[0] - e[0]) < 1e-9 and abs(s[1] - e[1]) < 1e-9:      # círculo completo
            r = ((s[0] - c[0]) ** 2 + (s[1] - c[1]) ** 2) ** 0.5
            out.append(["C", round(c[0] * 1000, 4), round(c[1] * 1000, 4), round(r * 1000, 4)])
        else:
            out.append(["A"] + [round(x * 1000, 4) for x in (*s, *e, *c)] + [int(v[15])])
    return out


def ler_arquivo(sw, arq: Path) -> dict:
    import pythoncom
    from win32com.client import VARIANT
    e = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    w = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    doc = sw.OpenDoc6(str(arq), 1, 1 | 2, "", e, w)
    if doc is None:
        return {}
    out = {}
    try:
        nomes = list(doc.GetConfigurationNames or ())
        if len(nomes) > 1:
            nomes = [c for c in nomes if c.lower() != "default"]
        f = doc.FirstFeature
        while f and f.GetTypeName2 != "ProfileFeature":
            f = f.GetNextFeature
        if f is None:
            return {}
        nome = f.Name
        for c in nomes:
            doc.ShowConfiguration2(c)
            out[c] = segmentos(doc.FeatureByName(nome).GetSpecificFeature2)   # o objeto antigo não se atualiza
    finally:
        sw.CloseDoc(doc.GetTitle)
    return out


def refazer_catalogo(bruto: dict) -> tuple[dict, list[str]]:
    from nucleo.edicao.secoes import catalogo, catalogo_proprio
    cat, avisos = P.catalogo_de_brutos(bruto, catalogo_proprio())
    P.ARQ_CATALOGO.parent.mkdir(parents=True, exist_ok=True)
    P.ARQ_CATALOGO.write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
    P.carregar.cache_clear()
    catalogo.cache_clear()
    return cat, avisos


def importar(filtro: str = "", log=print, refazer: bool = False, parar=lambda: False) -> dict:
    """Lê os .sldlfp que faltam no bruto (abre um SOLIDWORKS só do OpenFriM — nucleo/sw_proprio, nunca o do
    usuário), grava a cada arquivo e refaz o catálogo. Devolve {"perfis", "arquivos_novos", "avisos", "pastas"}."""
    bruto = json.loads(P.ARQ_BRUTO.read_text(encoding="utf-8")) if P.ARQ_BRUTO.exists() else {}
    novos = 0
    lista = [(r, a) for r in pastas() for a in sorted(r.rglob("*")) if a.suffix.lower() == ".sldlfp"]
    falta = [(r, a) for r, a in lista if filtro.lower() in chave(r, a).lower() and chave(r, a) not in bruto]
    if falta and not refazer:
        import pythoncom
        from nucleo import sw_proprio
        pythoncom.CoInitialize()
        sw, pid, criado = sw_proprio.conectar(log)
        P.ARQ_BRUTO.parent.mkdir(parents=True, exist_ok=True)
        try:
            for k, (raiz, arq) in enumerate(falta):
                if parar():
                    break
                ch, t = chave(raiz, arq), time.time()
                try:
                    bruto[ch] = ler_arquivo(sw, arq)
                except Exception as ex:                     # noqa: BLE001 — segue com os demais arquivos
                    log(f"  ERRO {ch}: {ex}")
                    continue
                novos += 1
                log(f"[{k + 1}/{len(falta)}] {ch}: {len(bruto[ch])} tamanho(s) ({time.time() - t:.0f} s)")
                P.ARQ_BRUTO.write_text(json.dumps(bruto, ensure_ascii=False), encoding="utf-8")
        finally:
            if criado:
                sw_proprio.fechar(pid)
    cat, avisos = refazer_catalogo(bruto)
    return {"perfis": len(cat), "arquivos_novos": novos, "avisos": avisos, "pastas": [str(p) for p in pastas()]}
