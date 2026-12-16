"""Montagem do SOLIDWORKS (.SLDASM) sem o SOLIDWORKS: peças referenciadas e posição de cada componente.

Fonte: a seção ``swXmlContents/COMPINSTANCETREE`` (XML) do contêiner:
- ``<swFile id swDocType="PART|ASSEMBLY" swPath>``: arquivos referenciados (caminho gravado na última vez que a
  montagem foi salva — pode não existir nesta máquina);
- ``<swModel id swFileRef swConfigurationName swBoundingBox>`` (caixa em metro) com os ``<swReference>`` dos
  componentes que ele contém (``swModelRef`` = o modelo do componente, ``swTransform`` = 16 números);
- swTransform: matriz 4×4 por linhas, convenção de vetor-linha: linhas 0–2 = eixos x, y, z do componente na
  montagem, linha 3 = translação (metro) e 1 → p_montagem = x·L0 + y·L1 + z·L2 + T (conferido em montagens
  reais: tubo ao longo de x local com L0 = (0, 0, 1) cai na faixa de z da caixa da montagem).

transformar(pontos_mm, componente) leva pontos da peça (mm) para a montagem (mm)."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from . import container as C


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _floats(txt: str | None) -> list[float]:
    try:
        return [float(x) for x in (txt or "").split()]
    except ValueError:
        return []


def matriz(transf: list[float]) -> tuple[np.ndarray, np.ndarray]:
    """(R 3×3 com os eixos do componente nas linhas, translação em mm) do swTransform (16 números)."""
    if len(transf) != 16:
        return np.eye(3), np.zeros(3)
    M = np.asarray(transf, float).reshape(4, 4)
    return M[:3, :3].copy(), M[3, :3] * 1000.0


def transformar(pontos_mm, componente: dict) -> np.ndarray:
    """Pontos (n×3, mm) no sistema da peça → sistema da montagem (mm)."""
    R = np.asarray(componente["rotacao"], float)
    t = np.asarray(componente["translacao"], float)
    return np.asarray(pontos_mm, float).reshape(-1, 3) @ R + t


def arvore(xml: bytes) -> dict:
    """XML do COMPINSTANCETREE → {"arquivos": {id: {...}}, "modelos": {id: {...}}, "componentes": [...]}."""
    t = re.sub(r"^\s*<\?xml[^>]*\?>", "", xml.decode("utf-8", "replace"))
    raiz = ET.fromstring(t)
    arquivos, modelos, comps = {}, {}, []
    for e in raiz.iter():
        nome = _local(e.tag)
        if nome == "swFile":
            arquivos[e.get("id")] = {"tipo": e.get("swDocType", ""), "caminho": e.get("swPath", "")}
        elif nome == "swModel":
            cx = _floats(e.get("swBoundingBox"))
            modelos[e.get("id")] = {"arquivo": e.get("swFileRef"), "config": e.get("swConfigurationName", ""),
                                    "caixa_mm": [v * 1000.0 for v in cx] if len(cx) == 6 else None,
                                    "flags": int(e.get("swConfigurationFlags") or 0),
                                    "carimbo": int(e.get("swLastModifiedStamp") or 0)}
            for r in e:
                if _local(r.tag) != "swReference":
                    continue
                R, tr = matriz(_floats(r.get("swTransform")))
                comps.append({"nome": r.get("swComponentName") or r.get("swName", ""),
                              "instancia": r.get("swReferenceNumber", ""), "modelo": r.get("swModelRef"),
                              "pai": e.get("id"), "pai_modelo": e.get("id"), "config": r.get("swConfigurationName", ""),
                              "suprimido": r.get("swSuppressed", "NO") == "YES",
                              "oculto": r.get("swHidden", "NO") == "YES",
                              "virtual": r.get("swIsVirtualComponent", "NO") == "YES",
                              "fora_da_lista": r.get("swExcludeFromBOM", "NO") == "YES",
                              "rotacao": R.round(12).tolist(), "translacao": tr.round(6).tolist()})
    for c in comps:
        md = modelos.get(c["modelo"], {})
        arq = arquivos.get(md.get("arquivo"), {})
        c.update(arquivo=arq.get("caminho", ""), tipo=arq.get("tipo", ""), caixa_mm=md.get("caixa_mm"))
        pai = arquivos.get(modelos.get(c["pai"], {}).get("arquivo"), {})
        c["pai"] = pai.get("caminho", "")
    return {"arquivos": arquivos, "modelos": modelos, "componentes": comps}


def existe(p) -> bool:
    """Path.exists sem exceção: caminho de rede de outra máquina dá OSError (WinError 1396) em vez de False."""
    try:
        return bool(p) and Path(p).is_absolute() and Path(p).exists()
    except OSError:
        return False


def ler_sldasm(caminho) -> dict:
    """Lê a montagem (só leitura) → {"arquivo", "referencias" [{tipo, caminho, existe}], "componentes"
    [{nome, instancia, arquivo, tipo, pai, config, suprimido, oculto, virtual, rotacao, translacao (mm),
    caixa_mm}], "avisos"}. Componentes de submontagens vêm com "pai" = caminho da submontagem (transformação
    relativa a ela)."""
    caminho = Path(caminho)
    secoes = C.ler_secoes(caminho)
    xml = secoes.get("swXmlContents/COMPINSTANCETREE")
    if not xml:
        return {"arquivo": str(caminho), "referencias": [], "componentes": [], "modelos": {}, "arquivos": {},
                "avisos": ["sem a seção swXmlContents/COMPINSTANCETREE (montagem antiga ou não é montagem)"]}
    arv = arvore(xml)
    refs = []
    for a in arv["arquivos"].values():
        p = a["caminho"]
        refs.append({"tipo": a["tipo"], "caminho": p, "existe": existe(p)})
    avisos = [f"referência não encontrada nesta máquina: {r['caminho']}" for r in refs
              if r["tipo"] == "PART" and not r["existe"]]
    return {"arquivo": str(caminho), "referencias": refs, "componentes": arv["componentes"], "avisos": avisos,
            "modelos": arv["modelos"], "arquivos": arv["arquivos"]}
