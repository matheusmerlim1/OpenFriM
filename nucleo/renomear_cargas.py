"""Renomear padrões de carga, combinações e membros estruturais pela árvore (16/dez) — mesma entrada do
nucleo/renomear.py (clique lento, F2, botão direito › Renomear), com as referências deles:

- padrão ("padrao", nome): m.padroes (a ordem fica — a cor do padrão vem da posição), o caso de mesmo nome que o
  SAP2000 cria para cada padrão (m.casos) e as cargas dos casos, os fatores das combinações, a fonte de massa
  (m.massa["cargas"]) e os blocos da fadiga;
- combinação ("combo", nome): m.combos, as combinações que a usam, os blocos da fadiga e a lista "Combos13" da
  verificação (combinações com +1/3); nos dois, os títulos da vista editados para ela (m.titulos_vista);
- membro estrutural ("membro", seção, cardinal, ângulo): o nome do membro na árvore é o nome do PERFIL (seção) —
  renomear troca a seção em m.secoes (SectionName), nas barras, nas linhas do esboço, nos perfis das treliças e nas
  cores por perfil. Seção de catálogo guarda o perfil de origem em "Perfil" (biblioteca do SAP2000, vista 3D e
  troca de material continuam achando o perfil). Vale para TODAS as barras com essa seção (o membro é um
  agrupamento por perfil e alinhamento).

Os resultados (rodadas por combinação, verificação por barra) são renomeados em renomear_resultados — renomear não
muda a análise.

Nomes fixos: DEAD (padrão em que a importação do SOLIDWORKS põe o peso dos corpos), os padrões EN_… (gerados pela
EN 12811 — gerar de novo apaga pelo prefixo) e as combinações ICAM_… do içamento (a análise de içamento as acha
pelo nome). Nome novo não pode repetir padrão, combinação ou caso (o SAP2000 usa um nome só para os três), ter
espaço ou aspas, ser só número, nem ter a forma L<n> (as combinações geradas L1, L2… são apagadas ao gerar de novo)."""
from __future__ import annotations

import re

TIPOS = ("padrao", "combo", "membro")
FIXOS_PADRAO = ("DEAD",)
PREFIXO_EN = "EN_"
PROIBIDOS = '";|\t\r\n'
TAMANHO = 80
_L = re.compile(r"^L\d+$")


def _combos_fixas() -> tuple:
    from .icamento import COMBOS
    return tuple(COMBOS.values())


def nome_de(m, chave) -> str | None:
    t = chave[0]
    if t == "padrao":
        return chave[1] if chave[1] in m.padroes else None
    if t == "combo":
        return chave[1] if chave[1] in m.combos else None
    if t == "membro" and len(chave) >= 2:
        return chave[1] if chave[1] in m.secoes and any(b.get("secao") == chave[1] for b in m.barras.values()) else None
    return None


def motivo_fixo(m, chave) -> str | None:
    """Dica quando o nome é fixo (o programa precisa dele); None se pode renomear."""
    t, nm = chave[0], chave[1] if len(chave) > 1 else ""
    if t == "padrao" and nm in FIXOS_PADRAO:
        return (f"O padrão {nm} tem nome fixo: a importação do SOLIDWORKS e os modelos prontos põem nele o peso "
                "próprio e as cargas permanentes. Crie outro padrão para um nome próprio.")
    if t == "padrao" and nm.startswith(PREFIXO_EN):
        return (f"Os padrões {PREFIXO_EN}… são gerados pelas cargas da EN 12811 (gerar de novo apaga e refaz pelo "
                "prefixo) — o nome é fixo.")
    if t == "combo" and nm in _combos_fixas():
        return "As combinações ICAM_… são do içamento (a análise as acha pelo nome) — o nome é fixo."
    return None


def motivo_bloqueio(m, chave) -> str | None:
    fixo = motivo_fixo(m, chave)
    if fixo:
        return fixo
    if nome_de(m, chave) is None:
        return "Este item não tem nome próprio para renomear."
    return None


def _numero(txt: str) -> bool:
    """O .$2k leria o nome como número (sem aspas): "12", "1,5", "inf", "nan"."""
    try:
        float(txt.replace(",", "."))
        return True
    except ValueError:
        return False


def validar(m, chave, novo: str) -> str:
    """Nome limpo ou ValueError com a mensagem para o usuário."""
    motivo = motivo_bloqueio(m, chave)
    if motivo:
        raise ValueError(motivo)
    t, antigo = chave[0], nome_de(m, chave)
    novo = (novo or "").strip()
    if not novo:
        raise ValueError("O nome não pode ficar vazio.")
    if novo == antigo:
        return novo
    if any(c in novo for c in PROIBIDOS) or (t != "membro" and " " in novo):
        raise ValueError("O nome não pode ter aspas (\"), ponto e vírgula (;) nem barra vertical (|)"
                         + ("" if t == "membro" else ", nem espaço (SAP2000)") + ".")
    if len(novo) > TAMANHO:
        raise ValueError(f"O nome pode ter no máximo {TAMANHO} caracteres.")
    if _numero(novo):
        raise ValueError("O nome não pode ser só um número (o arquivo .$2k o leria como número).")
    if t == "membro":
        if novo in m.secoes:
            raise ValueError(f'Já existe um perfil (seção) com o nome "{novo}". Escolha outro nome.')
        return novo
    if novo in (set(m.padroes) | set(m.combos) | set(m.casos)) - {antigo}:
        raise ValueError(f'Já existe um padrão, combinação ou caso com o nome "{novo}". Escolha outro nome.')
    if novo.startswith("@") or novo in FIXOS_PADRAO or novo.startswith(PREFIXO_EN) or novo in _combos_fixas():
        raise ValueError(f'"{novo}" é um nome reservado do programa.')
    if t == "combo" and _L.match(novo):
        raise ValueError(f'"{novo}" é nome das combinações geradas (L1, L2…), que são refeitas ao gerar de novo.')
    return novo


def _trocar_chave(d: dict, antigo, novo) -> dict:
    """Mesmo dicionário com a chave trocada, na mesma posição."""
    itens = list(d.items())
    d.clear()
    d.update((novo if k == antigo else k, v) for k, v in itens)
    return d


def _fatores(lista, antigo, novo) -> list:
    return [(novo if p == antigo else p, f) for p, f in lista]


def _fadiga(m, antigo, novo):
    fad = getattr(m, "fadiga", None) or {}
    if fad.get("blocos"):
        fad["blocos"] = [tuple(novo if (k < 2 and x == antigo) else x for k, x in enumerate(b)) for b in fad["blocos"]]


def _titulos(m, antigo, novo):
    """Títulos da vista editados para a combinação/padrão (chave (vista, combinação)) seguem o nome novo."""
    t = getattr(m, "titulos_vista", None) or {}
    for (v, c) in [k for k in t if k[1] == antigo]:
        t[(v, novo)] = t.pop((v, c))


def _padrao(m, antigo, novo):
    m.padroes[antigo].nome = novo
    _trocar_chave(m.padroes, antigo, novo)
    if antigo in m.casos:
        _trocar_chave(m.casos, antigo, novo)
    for cs in m.casos.values():
        if cs.get("cargas"):
            cs["cargas"] = _fatores(cs["cargas"], antigo, novo)
    for c in m.combos.values():
        c["casos"] = _fatores(c["casos"], antigo, novo)
    massa = getattr(m, "massa", None) or {}
    if massa.get("cargas"):
        massa["cargas"] = _fatores(massa["cargas"], antigo, novo)
    _fadiga(m, antigo, novo)
    _titulos(m, antigo, novo)


def _combo(m, antigo, novo):
    _trocar_chave(m.combos, antigo, novo)
    for c in m.combos.values():
        c["casos"] = _fatores(c["casos"], antigo, novo)
    _fadiga(m, antigo, novo)
    _titulos(m, antigo, novo)
    v = getattr(m, "verificacao", None) or {}
    if v.get("Combos13"):
        nomes = [c.strip() for c in str(v["Combos13"]).replace(",", ";").split(";") if c.strip()]
        v["Combos13"] = "; ".join(novo if c == antigo else c for c in nomes)


def _membro(m, antigo, novo) -> int:
    from .edicao.secoes import catalogo, perfil_base
    base = perfil_base(m, antigo)
    s = m.secoes[antigo]
    if "Perfil" not in s and base in catalogo():
        s["Perfil"] = base                         # o perfil de catálogo continua achado pelo nome de origem
    s["SectionName"] = novo
    _trocar_chave(m.secoes, antigo, novo)
    n = 0
    for b in m.barras.values():
        if b.get("secao") == antigo:
            b["secao"] = novo
            n += 1
    e = getattr(m, "esboco", None) or {}
    for ln in e.get("linhas", []):
        if ln.get("perfil") == antigo:
            ln["perfil"] = novo
    for t in e.get("trelicas", []):
        for k in [k for k in t if k.startswith("p_") and t[k] == antigo]:
            t[k] = novo
    cores = (getattr(m, "cores", None) or {}).get("perfil") or {}
    if antigo in cores:
        _trocar_chave(cores, antigo, novo)
    return n


def renomear(m, chave, novo: str) -> str:
    """Renomeia e atualiza as referências. Devolve a mensagem para o registro ("" se não mudou)."""
    novo = validar(m, chave, novo)
    antigo = nome_de(m, chave)
    if novo == antigo:
        return ""
    t = chave[0]
    if t == "padrao":
        _padrao(m, antigo, novo)
        return f"Padrão de carga {antigo} renomeado para {novo} (combinações, casos e fonte de massa atualizados)."
    if t == "combo":
        _combo(m, antigo, novo)
        return f"Combinação {antigo} renomeada para {novo}."
    n = _membro(m, antigo, novo)
    return f"Perfil {antigo} renomeado para {novo} ({n} barra(s))."


def nova_chave(chave, novo: str) -> tuple:
    return (chave[0], novo) + tuple(chave[2:])


def renomear_resultados(proj, chave, antigo: str, novo: str, aisc: dict | None = None):
    """Leva os resultados já calculados para o nome novo: rodadas (combinação, análise) e a verificação por barra
    (combinação que governa / seção). Padrão analisado sozinho (modelo sem combinações) também é chave de rodada."""
    if antigo == novo:
        return
    t = chave[0]
    if t in ("padrao", "combo") and proj is not None:
        for (c, a) in [k for k in proj.rodadas if k[0] == antigo]:
            rod = proj.rodadas.pop((c, a))
            rod.combo = novo
            proj.rodadas[(novo, a)] = rod
        from .projeto_rodadas import ordenar
        ordenar(proj)                                   # o renomeado no lugar dele na ordem do modelo
    campo = "secao" if t == "membro" else "combo"
    for r in (aisc or {}).values():
        if isinstance(r, dict) and r.get(campo) == antigo:
            r[campo] = novo
