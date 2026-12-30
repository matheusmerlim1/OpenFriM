"""Lista consolidada da folha (junto da lista de detalhamento, como no SOLIDWORKS): uma linha por especificação —

    LISTA CONSOLIDADA
    Item | Especificação | Comprimento total (m) | Material | Massa (kg)

Perfis agrupados pelo título da seção + material (nunca 2 linhas iguais; o comprimento é a soma das peças, em
metros), as demais peças (abraçadeira, chumbador…) pelo título com a quantidade "(23 pç)" e só a massa; "Total" no
fim (a massa é a mesma do carimbo). Fica embaixo da lista de detalhamento se couber em cima do carimbo; senão à
esquerda dela, no alto da moldura (nucleo/detalhe/folha e unica)."""
from __future__ import annotations

from nucleo import idioma as I
from nucleo.detalhe import formatos as F, tabela as T

COLUNAS = ("Item", "Especificação", "Comprimento total (m)", "Material", "Massa (kg)")
TITULO = "LISTA CONSOLIDADA"


def _num(v, casas) -> str:
    return "" if v is None else f"{float(v):.{casas}f}".replace(".", I.decimal())


def itens(m, lista) -> list[dict]:
    """[{"espec", "L" (m) ou None, "material", "massa", "qtd", "perfil"}] — perfis primeiro, na ordem da lista."""
    from nucleo.detalhe.lista import titulo_secao
    por: dict = {}
    for it in lista.itens:
        ps = it.chave.split("|")
        perfil = ps[0] == "perfil"
        esp = titulo_secao(m, ps[1]) if perfil else it.titulo
        q = por.setdefault((perfil, esp, it.material if perfil else ""),
                           {"espec": esp, "L": None, "material": it.material if perfil else "", "massa": None,
                            "qtd": 0, "perfil": perfil})
        q["qtd"] += int(it.qtd)
        if perfil and it.comprimento is not None:
            q["L"] = (q["L"] or 0.0) + it.qtd * float(it.comprimento) / 1000.0
        if it.massa_total is not None:
            q["massa"] = (q["massa"] or 0.0) + float(it.massa_total)
    from nucleo.detalhe.blocos import linha_lista
    return sorted(por.values(), key=lambda q: not q["perfil"]) + linha_lista(m)


def linhas(qs: list[dict]) -> list[list[str]]:
    out = []
    for k, q in enumerate(qs):
        esp = q["espec"] if q["perfil"] else f"{q['espec']} ({q['qtd']} {I.t('pç')})"
        out.append([str(k + 1), esp, _num(q["L"], 2), q["material"], _num(q["massa"], 1)])
    if out:
        out.append(["", I.t("Total"), _num(sum(q["L"] or 0.0 for q in qs), 2), "",
                    _num(sum(q["massa"] or 0.0 for q in qs), 1)])
    return out


def tabela(m, lista) -> dict | None:
    """{"cab", "linhas", "larguras", "w", "h"} — None sem itens."""
    lin = linhas(itens(m, lista))
    if not lin:
        return None
    cab = [I.t(c) for c in COLUNAS]
    ws = T.larguras(cab, lin)
    ws[2] = max(ws[2], T.largura_texto(cab[2]) + 2 * T.PAD)
    return {"cab": cab, "linhas": lin, "larguras": ws, "w": sum(ws), "h": T.H_TIT + T.H_CAB + len(lin) * T.H_LIN}


def colocar(r: F.Ret, car: F.Ret, ocupados: list, w: float, h: float) -> F.Ret | None:
    """Embaixo de um bloco da lista de detalhamento (alinhada à direita dele) em cima do carimbo; senão à esquerda de
    tudo, no alto; None = não cabe."""
    g = T.FOLGA

    def livre(q):
        return (r.contem(q) and not q.cruza(car, g - 1e-6) and not any(q.cruza(o, g - 1e-6) for o in ocupados)
                and q.x >= r.x + g - 1e-6 and q.y >= r.y + g - 1e-6)
    cands = [F.Ret(o.x2 - w, o.y - g - h, w, h) for o in sorted(ocupados, key=lambda o: -o.x2)]
    x2 = min([o.x for o in ocupados], default=r.x2) - g
    cands.append(F.Ret(x2 - w, r.y2 - g - h, w, h))
    if not ocupados:
        cands.insert(0, F.Ret(r.x2 - g - w, r.y2 - g - h, w, h))
    return next((q for q in cands if livre(q)), None)


def grupo(ret: F.Ret, tab: dict):
    """Grupo da tabela (camada TABELA): título, cabeçalho e linhas; a última (Total) com linha mais grossa."""
    from nucleo.detalhe.primitivas import FINA, MEDIA, Grupo
    ws, lin = tab["larguras"], tab["linhas"]
    w, hl, hc = ret.w, T.H_LIN, T.H_CAB
    xs = [0.0]
    for x in ws:
        xs.append(xs[-1] + x)
    yc = len(lin) * hl
    yt = yc + hc
    pr = [("l", 0, 0, w, 0, MEDIA), ("l", 0, ret.h, w, ret.h, MEDIA), ("l", 0, 0, 0, ret.h, MEDIA),
          ("l", w, 0, w, ret.h, MEDIA), ("l", 0, yt, w, yt, MEDIA), ("l", 0, yc, w, yc, FINA),
          ("t", w / 2, yt + T.H_TIT / 2, 3.0, I.t(TITULO), "cm", 0.0)]
    pr += [("l", x, 0, x, yt, FINA) for x in xs[1:-1]]
    pr += [("l", 0, k * hl, w, k * hl, MEDIA if k == 1 else FINA) for k in range(1, len(lin))]
    for x0, x1, s in zip(xs[:-1], xs[1:], tab["cab"]):
        pr.append(("t", (x0 + x1) / 2, yc + hc / 2, T.H_TXT, s, "cm", 0.0))
    for i, row in enumerate(lin):
        y = yc - (i + 0.5) * hl
        for c, (x0, x1, s) in enumerate(zip(xs[:-1], xs[1:], row)):
            pr.append(("t", x0 + T.PAD, y, T.H_TXT, s, "em", 0.0) if c == 1 and str(s).strip() else
                      ("t", (x0 + x1) / 2, y, T.H_TXT, T.celula(s), "cm", 0.0))
    return Grupo("tabela:consolidada", "TABELA", (ret.x, ret.y), pr, "tabela")
