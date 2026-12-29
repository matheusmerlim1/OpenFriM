"""Renomear pela árvore (como o FeatureManager do SOLIDWORKS: clique lento, F2 ou botão direito › Renomear).

Os nomes são referências — renomear atualiza todas elas, e o arquivo salvo reabre igual:

- plano criado: ``Plano.nome`` em ``e["planos"]``, o "plano" das linhas, arcos e pontos e o "plano" de cada esboço;
- esboço: ``e["esbocos"]``, o "esboco" das linhas, arcos e pontos, o esboço das chapas e dos furos por esboço;
- chapa: ``e["chapas"]`` e o "chapa" das áreas de casca dela (``m.areas``);
- treliça / torre / andaime / contraventamento: ``e["trelicas"]`` (as barras são achadas pela lista "barras");
- acessório (reforço, tampa, solda): ``e["acessorios"]`` e o "reforco" das áreas de casca do reforço;
- furo por esboço (Hole Wizard): o nome em ``chapa["furos_esboco"]``.

O carimbo da linha do tempo ("t") fica no próprio item, então não muda. Cotas e relações guardam o id das entidades
(L5, A2, P3), não nomes. Os planos XY/XZ/YZ da origem e o Esboço 3D têm nome fixo: o programa os reconhece pelo nome
("Plano XY (Z = 0)" etc.) ao abrir arquivos antigos e ao adotar modelos importados — renomear não é permitido.
A chave é a mesma dos itens da árvore (interface/estudo_pm/arvore.py). Padrões de carga, combinações e membros
estruturais (perfil): nucleo/renomear_cargas.py (mesmas funções, chamadas daqui)."""
from __future__ import annotations

import re

import numpy as np

from .esboco_modelo.linhas import esboco_do_modelo, planos_do_modelo
from .esboco_modelo.plano_ref import BASES
from .esboco_modelo.planos import ESBOCO_3D, plano_base
from . import renomear_cargas as RC
from .renomear_cargas import _numero

TIPOS = ("plano", "esboco", "chapa", "trelica", "acessorio", "recurso_chapa") + RC.TIPOS
RESERVADOS = BASES + (ESBOCO_3D, "Modelo", "-")
PROIBIDOS = '";|\t\r\n'
TAMANHO = 80
_AUTO = re.compile(r"Plano (XY|XZ|YZ) \([XYZ] = (.+)\)")
_ENT = ("linhas", "arcos", "pontos")
BLOQUEIO_BASE = ("Os planos XY, XZ e YZ da origem e o Esboço 3D têm nome fixo (o programa os reconhece pelo nome). "
                 "Para um nome próprio, crie um plano a partir deste (botão direito › Plano a partir deste…, "
                 "Coincidente) e renomeie o novo.")


def _e(m) -> dict:
    return esboco_do_modelo(m)


def _furo(m, chave):
    """Furo por esboço da chave ("recurso_chapa", chapa, "furos_esboco", k) ou None."""
    if len(chave) < 4 or chave[2] != "furos_esboco":
        return None
    c = next((c for c in _e(m).get("chapas", []) if c["nome"] == chave[1]), None)
    fs = (c or {}).get("furos_esboco") or []
    return fs[chave[3]] if isinstance(chave[3], int) and 0 <= chave[3] < len(fs) else None


def _lista(m, tipo: str) -> list:
    return _e(m).get({"esboco": "esbocos", "chapa": "chapas", "trelica": "trelicas",
                      "acessorio": "acessorios"}[tipo], [])


def nome_de(m, chave) -> str | None:
    """Nome editável do item (o que aparece na caixa de edição); None se o item não existe ou não tem nome."""
    if not chave or chave[0] not in TIPOS or len(chave) < 2:
        return None
    if chave[0] in RC.TIPOS:
        return RC.nome_de(m, chave)
    if chave[0] == "plano":
        return chave[1] if any(p.nome == chave[1] for p in planos_do_modelo(m)) or chave[1] == ESBOCO_3D else None
    if chave[0] == "recurso_chapa":
        fe = _furo(m, chave)
        return fe["nome"] if fe else None
    return next((x["nome"] for x in _lista(m, chave[0]) if x["nome"] == chave[1]), None)


def motivo_bloqueio(m, chave) -> str | None:
    """None se o item pode ser renomeado; senão, a dica do porquê (mostrada ao usuário)."""
    if chave and chave[0] in RC.TIPOS and len(chave) > 1:
        return RC.motivo_bloqueio(m, chave)
    if chave and chave[0] == "plano" and len(chave) > 1 and chave[1] in BASES + (ESBOCO_3D,):
        return BLOQUEIO_BASE
    if nome_de(m, chave) is None:
        return "Este item não tem nome próprio para renomear."
    return None


def _usados(m, chave) -> set[str]:
    """Nomes que o novo nome não pode repetir (mesmo tipo; planos e esboços juntos — o duplo clique na árvore
    decide entre "editar o esboço" e "esboço novo no plano" pelo nome)."""
    e = _e(m)
    t = chave[0]
    if t in ("plano", "esboco"):
        return ({p.nome for p in planos_do_modelo(m)} | {s["nome"] for s in e.get("esbocos", [])} |
                {o.get("plano") or "" for k in _ENT for o in e.get(k, [])}) - {""}
    if t == "recurso_chapa":
        return {fe["nome"] for c in e.get("chapas", []) for fe in c.get("furos_esboco") or []}
    return {x["nome"] for x in _lista(m, t)}


def motivo_nome(novo: str) -> str:
    """Por que o nome não pode ir para o .$2k ("" se pode): aspas/;/|/tabulação/quebra de linha, mais de TAMANHO
    caracteres ou só um número. Erros-45: também na seção nova (Editar perfil, Pilar/Viga de concreto), que aceitava
    'TUBO 2" A' — salvo e reaberto, virava "TUBO 2" e as barras ficavam sem a seção."""
    if any(c in novo for c in PROIBIDOS):
        return 'O nome não pode ter aspas ("), ponto e vírgula (;) nem barra vertical (|).'
    if len(novo) > TAMANHO:
        return f"O nome pode ter no máximo {TAMANHO} caracteres."
    if _numero(novo):
        return "O nome não pode ser só um número (o arquivo .$2k o leria como número)."
    return ""


def validar(m, chave, novo: str) -> str:
    """Nome limpo (sem espaços nas pontas) ou ValueError com a mensagem para o usuário."""
    if chave and chave[0] in RC.TIPOS:
        return RC.validar(m, chave, novo)
    motivo = motivo_bloqueio(m, chave)
    if motivo:
        raise ValueError(motivo)
    antigo = nome_de(m, chave)
    novo = (novo or "").strip()
    if not novo:
        raise ValueError("O nome não pode ficar vazio.")
    if novo == antigo:
        return novo
    m_ = motivo_nome(novo)
    if m_:
        raise ValueError(m_)
    if novo in RESERVADOS:
        raise ValueError(f'"{novo}" é um nome reservado do programa.')
    if novo in _usados(m, chave) - {antigo}:
        raise ValueError(f'Já existe um item com o nome "{novo}". Escolha outro nome.')
    if chave[0] == "plano":
        _validar_auto(m, antigo, novo)
    return novo


def _validar_auto(m, antigo: str, novo: str):
    """"Plano XZ (Y = 500)" é o nome que o programa dá ao plano criado sozinho; só vale se o plano for esse mesmo."""
    a = _AUTO.fullmatch(novo)
    if not a:
        return
    try:
        q = plano_base(a.group(1), float(a.group(2).replace(",", ".")))
    except ValueError:
        q = None
    p = next(p for p in _e(m)["planos"] if p.nome == antigo)
    if q is None or q.nome != novo or not (np.allclose(p.origem, q.origem, atol=1e-6) and
                                           abs(abs(float(p.normal @ q.normal)) - 1) < 1e-9):
        raise ValueError(f'"{novo}" é o nome automático de outro plano. Escolha outro nome.')


def renomear(m, chave, novo: str) -> str:
    """Renomeia o item da árvore e atualiza todas as referências. Devolve a mensagem para o registro ("" se o nome
    não mudou). ValueError com a mensagem se o nome for recusado (nada muda)."""
    if chave and chave[0] in RC.TIPOS:
        return RC.renomear(m, chave, novo)
    novo = validar(m, chave, novo)
    antigo = nome_de(m, chave)
    if novo == antigo:
        return ""
    e = _e(m)
    t = chave[0]
    if t == "plano":
        next(p for p in e["planos"] if p.nome == antigo).nome = novo
        for o in (o for k in _ENT for o in e.get(k, []) if o.get("plano") == antigo):
            o["plano"] = novo
        for s in e.get("esbocos", []):
            if s["plano"] == antigo:
                s["plano"] = novo
        return f"Plano {antigo} renomeado para {novo}."
    if t == "esboco":
        next(s for s in e["esbocos"] if s["nome"] == antigo)["nome"] = novo
        for o in (o for k in _ENT for o in e.get(k, []) if o.get("esboco") == antigo):
            o["esboco"] = novo
        for c in e.get("chapas", []):
            if c.get("esboco") == antigo:
                c["esboco"] = novo
            for fe in c.get("furos_esboco") or []:
                if fe.get("esboco") == antigo:
                    fe["esboco"] = novo
        return f"{antigo} renomeado para {novo}."
    if t == "recurso_chapa":
        _furo(m, chave)["nome"] = novo
        return f"{antigo} renomeado para {novo}."
    x = next(x for x in _lista(m, t) if x["nome"] == antigo)
    x["nome"] = novo
    campo = {"chapa": "chapa", "acessorio": "reforco"}.get(t)
    for a in (getattr(m, "areas", {}) or {}).values() if campo else ():
        if a.get(campo) == antigo:
            a[campo] = novo
    return f"{antigo} renomeado para {novo}."


def nova_chave(chave, novo: str) -> tuple:
    """Chave do item na árvore depois de renomear (o furo continua pelo índice)."""
    if chave[0] == "recurso_chapa":
        return tuple(chave)
    return (chave[0], novo) + tuple(chave[2:])


def nome_fixo(m, chave) -> str | None:
    """Dica do item de nome fixo (Renomear aparece desligado no menu); None se não é fixo."""
    if not chave or len(chave) < 2:
        return None
    if chave[0] == "plano" and chave[1] in RESERVADOS:
        return BLOQUEIO_BASE
    return RC.motivo_fixo(m, chave) if chave[0] in RC.TIPOS else None
