"""Documento de origem do modelo (pedido de 15/dez: "o modelo usa o arquivo do SOLIDWORKS; quando uma análise for
gerada a partir de um programa, sempre que for aberta verifica se houve alteração no documento; caso tenha, pergunte
se o usuário deseja atualizar a análise").

m.origem = {"tipo": "solidworks" | "iges" | "sap2000", "opcoes": {...}, "arquivos": [carimbo, ...]} — o 1º carimbo é o documento
aberto (peça, montagem ou IGES); os demais, as peças que a montagem usa (mudar só a peça não muda o .sldasm).
carimbo = {"arquivo", "data" (mtime), "tamanho", "sha256"}. Alterado = sumiu, ou data/tamanho mudaram E o conteúdo
(sha256) também — salvar sem mudar nada não incomoda. Gravado no .$2k na tabela OPENSEES INTERFACE - ORIGEM.

SAP2000 (16/dez): modelo .s2k/.$2k exportado pelo SAP2000 (sem a marca do OpenFriM) ou .sdb também vira documento
de origem; o projeto é gravado ao lado ("<nome> - OpenFriM.$2k"), nunca sobre o arquivo do SAP2000.

atualizar(m_velho, m_novo) (nucleo/origem_atualizar.py) leva para o modelo refeito do documento o que o usuário pôs
no modelo: perfil, material e fatores das barras iguais, apoios, cargas, padrões, combinações e preferências —
casando nós e barras pela posição. O que não casa vai para a lista de avisos."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path


TABELA = "OPENSEES INTERFACE - ORIGEM"


def sha256(arq) -> str:
    h = hashlib.sha256()
    with open(arq, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def carimbo(arq) -> dict:
    p = Path(arq).resolve()
    st = p.stat()
    return {"arquivo": str(p), "data": float(st.st_mtime), "tamanho": int(st.st_size), "sha256": sha256(p)}


def registrar(m, arq, tipo: str, dependencias=(), opcoes: dict | None = None) -> dict:
    deps = [d for d in dict.fromkeys(str(Path(x).resolve()) for x in dependencias)
            if d != str(Path(arq).resolve()) and Path(d).exists()]
    m.origem = {"tipo": tipo, "opcoes": dict(opcoes or {}), "arquivos": [carimbo(arq)] + [carimbo(d) for d in deps]}
    return m.origem


def alterados(m) -> list[tuple[str, str]]:
    """[(arquivo, "alterado em dd/mm/aaaa hh:mm" | "não encontrado")] dos documentos de origem."""
    o = getattr(m, "origem", None) or {}
    out = []
    for c in o.get("arquivos", []):
        p = Path(c["arquivo"])
        if not p.exists():
            out.append((str(p), "não encontrado"))
            continue
        st = p.stat()
        if abs(st.st_mtime - c["data"]) < 1e-3 and st.st_size == c["tamanho"]:
            continue
        if st.st_size != c["tamanho"] or sha256(p) != c["sha256"]:
            out.append((str(p), "alterado em " + time.strftime("%d/%m/%Y %H:%M", time.localtime(st.st_mtime))))
    return out


def principal(m) -> str | None:
    o = getattr(m, "origem", None) or {}
    return o["arquivos"][0]["arquivo"] if o.get("arquivos") else None


def linhas_s2k(m) -> list[dict]:
    o = getattr(m, "origem", None) or {}
    out = []
    for k, c in enumerate(o.get("arquivos", [])):
        d = {"Papel": "Documento" if k == 0 else "Peca", "Tipo": o.get("tipo", ""), "Arquivo": c["arquivo"],
             "Data": c["data"], "Tamanho": c["tamanho"], "Sha256": c["sha256"]}
        if k == 0 and o.get("opcoes"):
            d["Opcoes"] = ";".join(f"{k}:{float(v):g}" for k, v in o["opcoes"].items())     # números (bool = 0/1)
        out.append(d)
    return out


def ler_s2k(linhas) -> dict | None:
    if not linhas:
        return None
    o = {"tipo": "", "opcoes": {}, "arquivos": []}
    for r in linhas:
        c = {"arquivo": str(r.get("Arquivo", "")).strip('"'), "data": float(r.get("Data", 0)),
             "tamanho": int(float(r.get("Tamanho", 0))), "sha256": str(r.get("Sha256", ""))}
        if str(r.get("Papel")) == "Documento":
            o["tipo"] = str(r.get("Tipo", ""))
            for par in str(r.get("Opcoes", "") or "").strip('"').split(";"):
                k, _, v = par.partition(":")
                try:
                    o["opcoes"][k] = float(v)
                except ValueError:
                    pass
            o["arquivos"].insert(0, c)
        else:
            o["arquivos"].append(c)
    return o


# ---------------------------------------------------------------- SAP2000 e respostas do usuário
MARCA = b"gravado pelo opensees-interface"         # 1ª linha do .$2k/.s2k gravado pelo OpenFriM (escrever_s2k)


def e_projeto_openfrim(arq) -> bool:
    """O arquivo de texto do SAP2000 foi gravado pelo OpenFriM (projeto salvo ou cópia para o SAP2000)? Arquivo
    exportado pelo próprio SAP2000 começa com "File ... was saved on ..." e não tem a marca."""
    try:
        with open(arq, "rb") as f:
            return MARCA in f.read(512)
    except OSError:
        return False


def arquivo_projeto(arq) -> Path:
    """Projeto do OpenFriM ao lado do modelo do SAP2000: "<nome> - OpenFriM.$2k" (o arquivo do SAP2000 nunca é
    sobrescrito — é o documento de origem). Se já existe, "<nome> - OpenFriM (2).$2k", (3)…"""
    p = Path(arq)
    alvo = p.with_name(f"{p.stem} - OpenFriM.$2k")
    n = 2
    while alvo.exists():
        alvo = p.with_name(f"{p.stem} - OpenFriM ({n}).$2k")
        n += 1
    return alvo


def desvincular_se_mesmo(m, arq) -> bool:
    """Projeto gravado sobre o próprio documento de origem (ex.: Salvar como… por cima do .$2k do SAP2000): o
    vínculo deixaria de fazer sentido (o arquivo passa a ser o projeto) — é desfeito. True se desfez."""
    p = principal(m)
    if p and Path(p).resolve() == Path(arq).resolve():
        m.origem = None
        return True
    return False


def assinatura(mud) -> str:
    """Conteúdo atual (sha256) dos documentos que mudaram: se o usuário recusou a atualização com esta assinatura,
    não pergunta de novo até o documento mudar outra vez."""
    out = []
    for a, _txt in mud:
        p = Path(a)
        out.append(f"{p}:{sha256(p) if p.exists() else '-'}")
    return "|".join(sorted(out))


def atualizar(velho, novo, tol: float = 5.0, resumo: dict | None = None, perfis_do_arquivo: bool = False) -> list[str]:
    """Leva para o modelo refeito do documento o que o usuário pôs no modelo (nucleo/origem_atualizar.py);
    perfis_do_arquivo=True: as barras iguais ficam com o perfil do documento."""
    from .origem_atualizar import atualizar as _atualizar
    return _atualizar(velho, novo, tol, resumo, perfis_do_arquivo)


def texto_resumo(r: dict) -> str:
    """Resumo da atualização em linhas curtas (nucleo/origem_atualizar.py)."""
    from .origem_atualizar import texto_resumo as _texto
    return _texto(r)
