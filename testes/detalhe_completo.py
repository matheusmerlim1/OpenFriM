"""Detalhamento completo de um modelo (como o usuário faria): folhas automáticas, NOTAS GERAIS em todas as folhas e
chamadas de detalhe A (base do pilar) e B (nó do topo) na 1ª vista frontal — para os testes de sobreposição."""
import numpy as np

from nucleo.detalhe import ampliado as AM, anotacoes as AN, chamadas as CH, estado as E, folha as FO


def _detalhe(est, fo, v, rel, num, raio=7.0):
    pts = v.geo.eixos.reshape(-1, 2)
    x0, y0, x1, y1 = v.geo.caixa
    alvo = np.array([x0 + rel[0] * (x1 - x0), y0 + rel[1] * (y1 - y0)])
    p = pts[np.argmin(((pts - alvo) ** 2).sum(1))]
    px, py = AM.no_papel(v, *p)
    c = {"id": CH.novo_id(est), "folha": fo.id, "tipo": "detalhe", "ponta": [px, py], "pos": [px + 14, py + 12],
         "raio": raio, "numero": num}
    CH.ligar(c, v)
    est["chamadas"].append(c)


def detalhar(m, est=None, detalhes=True, notas_antes=True):
    """→ (desenho, estado). notas_antes: as notas gerais entram antes dos detalhes (os detalhes procuram lugar)."""
    est = est or E.novo()
    d = FO.gerar(m, est, pref={})

    def notas(d):
        for fo in d.folhas:
            pos, t = AN.colocar_gerais(fo, AN.texto_padrao())
            est["notas"].append({"id": 900 + len(est["notas"]), "folha": fo.id, "pos": list(pos), "texto": t,
                                 "gerais": True})
    if notas_antes:
        notas(d)
    if detalhes:
        for fo in d.folhas:
            v = next((v for v in fo.vistas if v.id.endswith("frontal")), None)
            if v is not None:
                _detalhe(est, fo, v, (0.0, 0.0), "A")
                _detalhe(est, fo, v, (0.5, 1.0), "B")
                break
    d = FO.gerar(m, est, pref={})
    if not notas_antes:
        notas(d)
        d = FO.gerar(m, est, pref={})
    return d, est
