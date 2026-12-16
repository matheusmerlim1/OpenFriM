"""Excluir pela árvore (Del / botão direito): link, fixação, cargas, peso próprio, combinação e padrão."""
from __future__ import annotations

from nucleo import modelador as M


def excluir(m, chave) -> str:
    """Tira o item da árvore do modelo e devolve a mensagem para o registro."""
    tipo = chave[0]
    if tipo == "link":
        lk = m.links.get(chave[1], {})
        M.remover_link(m, chave[1])
        return f"Link {m.nome_link(chave[1])} excluído (nós {lk.get('i')}–{lk.get('j')})"
    if tipo == "fixacao":
        M.definir_apoio(m, chave[1], M.APOIOS["Livre"])
        return f"Fixação do nó {chave[1]} excluída"
    if tipo == "nodal":
        m.padroes[chave[1]].nos.pop(chave[2])
        return f"Carga nodal excluída ({chave[1]})"
    if tipo == "dist":
        m.padroes[chave[1]].barras.pop(chave[2])
        return f"Carga distribuída excluída ({chave[1]})"
    if tipo in ("pontual", "carga_area"):
        getattr(m.padroes[chave[1]], "pontos" if tipo == "pontual" else "areas").pop(chave[2])
        return f"Carga {'pontual' if tipo == 'pontual' else 'de área'} excluída ({chave[1]})"
    if tipo == "peso_proprio":
        m.padroes[chave[1]].peso_proprio = 0.0
        return f"Peso próprio tirado de {chave[1]}"
    if tipo == "combo":
        c = chave[1]
        del m.combos[c]
        for d in m.combos.values():
            d["casos"] = [(q, f) for q, f in d["casos"] if q != c]
        return f"Combinação {c} excluída"
    if tipo == "padrao":
        p = chave[1]
        del m.padroes[p]
        for c in m.combos.values():
            c["casos"] = [(q, f) for q, f in c["casos"] if q != p]
        return f"Padrão {p} excluído (e tirado das combinações)"
    raise ValueError(chave)
