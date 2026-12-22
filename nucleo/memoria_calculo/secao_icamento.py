"""Içamento na memória de cálculo pelo pacote "DNV-ST-N001 + AISC 360-16 LRFD (completo)"
(nucleo/icamento_criterios.verificar): tabela "Códigos e critérios adotados", depois cada verificação feita — tabela,
nota e UF máximo com ATENDE/NÃO ATENDE. Devolve as linhas do resumo da conclusão."""
from __future__ import annotations

import math

from nucleo.memoria import br


def _cel(v) -> str:
    if v is None:
        return "–"
    if isinstance(v, bool):
        return "sim" if v else "não"
    if isinstance(v, (int, float)):
        if math.isinf(v):
            return "∞"
        return br(v, 3 if abs(v) < 10 else 1)
    return str(v)


def escrever(doc, num, proj, res: dict, pior: bool = False) -> list[list]:
    """num None = sem título numerado (a seção que chama já abriu o subtítulo). pior = só a linha de maior UF de
    cada verificação. → [[verificação, UF, item, texto, situação]] para o resumo."""
    from nucleo.icamento_criterios import PACOTE, situacao
    if num is not None:
        doc.titulo(num.sub(f"Içamento — {PACOTE}"), 2)
    doc.tabela("Içamento — códigos e critérios adotados", ["Item", "Critério"], res.get("criterios") or [],
               dividir=False)
    if res.get("fatores"):
        doc.par(f"Fatores de carga: {res['fatores']}.")
    from nucleo.lingas import texto_peso_icamento
    peso = texto_peso_icamento(proj.sap) if proj is not None else None   # peso das lingas: informativo
    if peso:
        doc.par(peso)
    resumo = []
    for chave, v in (res.get("verificacoes") or {}).items():
        doc.titulo(v["titulo"], 3)
        lin = list(v["linhas"])
        if pior and lin:
            lin = [max(lin, key=lambda x: x[-1] if isinstance(x[-1], (int, float)) else -1)]
        if lin:
            doc.tabela(f"Içamento — {v['titulo']}", v["colunas"], [[_cel(c) for c in x] for x in lin], fonte=7,
                       dividir=False)
        if v.get("nota"):
            doc.par(v["nota"], italico=True)
        sit = situacao(v)
        sem = v.get("sem_dados") or []
        num = [x for x in lin if isinstance(x[-1], (int, float))]
        uf = _cel(v["razao_max"]) if num else "–"
        if not num:
            txt = f"SEM DADOS — geometria/acessórios não informados: {', '.join(sem)}."
        else:
            txt = f"UF máximo = {uf} — {sit} (UF ≤ 1,00)."
            if sem:
                txt += f" Sem dados de geometria/acessórios (não verificados): {', '.join(sem)}."
        doc.par(txt, negrito=True)
        item = str(lin[0][0]) if lin else "–"
        if lin and not pior:
            item = str(max(lin, key=lambda x: x[-1] if isinstance(x[-1], (int, float)) else -1)[0]) if num else "–"
        resumo.append([f"Içamento — {v['titulo'].split(' — ')[0]}", uf, item, "maior UF", sit])
    for a in res.get("avisos") or ():
        doc.par(a, italico=True)
    return resumo
