"""Lê a biblioteca de perfis de soldagem do SOLIDWORKS (data/weldment profiles/<norma>/*.sldlfp) e grava o catálogo
LOCAL de perfis do OpenFriM (nucleo.perfis_sw.ARQ_CATALOGO). Os dados são do SOLIDWORKS: ficam só nesta máquina, fora
do repositório.

Cada arquivo .sldlfp é uma peça com uma configuração por tamanho; o esboço do perfil (ProfileFeature) é lido em cada
configuração (linhas e arcos, sem geometria de construção) e gravado em bruto (ARQ_BRUTO); depois
nucleo.perfis_sw.catalogo_de_brutos calcula as propriedades exatas pelo contorno.

uso: python -P ferramentas/importar_perfis_sw.py PID [filtro]   (PID = instância do SOLIDWORKS aberta por
     Gerador de modelo 3D do Navis Works/testes/sw_instancias.py abrir)
     python -P ferramentas/importar_perfis_sw.py --refazer        (recalcula o catálogo a partir do bruto, sem SW)
"""
import json
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from nucleo import perfis_sw as P  # noqa: E402

GERADOR = RAIZ.parent / "Gerador de modelo 3D do Navis Works"
PASTA = Path(r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\data\weldment profiles")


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


def main():
    if sys.argv[1:2] == ["--refazer"]:
        bruto = json.loads(P.ARQ_BRUTO.read_text(encoding="utf-8"))
    else:
        sys.path[:0] = [str(GERADOR), str(GERADOR / "testes")]
        from nwd2sw.sw import api
        import sw_instancias
        pid = int(sys.argv[1])
        filtro = sys.argv[2].lower() if len(sys.argv) > 2 else ""
        if pid not in sw_instancias.ler():
            sys.exit(f"PID {pid} não é uma instância registrada por sw_instancias.py")
        sw = api.conectar_sem_mover(pid)
        bruto = json.loads(P.ARQ_BRUTO.read_text(encoding="utf-8")) if P.ARQ_BRUTO.exists() else {}
        P.ARQ_BRUTO.parent.mkdir(parents=True, exist_ok=True)
        for arq in sorted(PASTA.rglob("*.sldlfp")):
            chave = arq.relative_to(PASTA).as_posix()
            if filtro not in chave.lower() or chave in bruto:
                continue
            t = time.time()
            try:
                bruto[chave] = ler_arquivo(sw, arq)
            except Exception as ex:                     # noqa: BLE001 — segue com os demais arquivos
                print(f"  ERRO {chave}: {ex}", flush=True)
                continue
            print(f"{chave}: {len(bruto[chave])} tamanhos ({time.time() - t:.0f} s)", flush=True)
            P.ARQ_BRUTO.write_text(json.dumps(bruto, ensure_ascii=False), encoding="utf-8")
    proprio = json.loads((RAIZ / "nucleo" / "dados" / "perfis_aisc.json").read_text(encoding="utf-8"))
    cat, avisos = P.catalogo_de_brutos(bruto, proprio)
    P.ARQ_CATALOGO.write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
    por = {}
    for v in cat.values():
        por[v["forma"]] = por.get(v["forma"], 0) + 1
    print(f"{len(cat)} perfis → {P.ARQ_CATALOGO}  {por}")
    for a in avisos[:40]:
        print("  aviso:", a)
    if len(avisos) > 40:
        print(f"  … +{len(avisos) - 40} avisos")


if __name__ == "__main__":
    main()
