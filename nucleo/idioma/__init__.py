"""Idioma do que o programa EXIBE (tela, relatório, figuras): pt (padrão), en ou es.

O código e os dados continuam em português. Em outro idioma, os textos passam por t() no ponto em que são
mostrados/escritos (ganchos do Qt em interface/idioma_qt.py, figuras do pyvista/matplotlib, Word/PowerPoint/SMath
em nucleo/idioma/documentos.py). Em português nada é carregado nem instalado: t() devolve o próprio texto.

- atual() → "pt" | "en" | "es"; definir(cod) troca (e carrega os dicionários); carregar() relê.
- Ordem: variável de ambiente OPENFRIM_IDIOMA (testes, linha de comando) > definir() (a interface passa a
  configuração "geral/idioma" do QSettings) > "pt".
- Dicionários: nucleo/idioma/<cod>_*.json ({"exato": {pt: tr}, "modelos": {pt com {}: tr com {0},{1}…}}), todos
  mesclados; glossário dos nomes vindos do modelo do usuário (seções, perfis): <cod>_nomes.json ({pt: tr}).
- nome(s): nome do modelo traduzido só para exibir (o nome no modelo/.$2k nunca muda).
- Manutenção: ferramentas/idioma_cobertura.py lista os textos do código ainda sem tradução."""
from __future__ import annotations

import json
import os
from pathlib import Path

from nucleo.idioma.motor import DECIMAL, Identidade, Tradutor

IDIOMAS = {"pt": "Português", "en": "English", "es": "Español"}
PASTA = Path(__file__).resolve().parent
_ID = Identidade()
_atual = None                       # Tradutor ou Identidade
_pedido: str | None = None          # definir() sem variável de ambiente


def _valido(cod) -> str:
    cod = (cod or "").strip().lower()[:2]
    return cod if cod in IDIOMAS else "pt"


def _ler(cod: str) -> Tradutor:
    exato, modelos, nomes = {}, {}, {}
    for arq in sorted(PASTA.glob(f"{cod}_*.json")):
        try:
            d = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if arq.stem == f"{cod}_nomes":
            nomes.update({k: v for k, v in d.items() if isinstance(v, str) and k})
            continue
        exato.update(d.get("exato") or {})
        modelos.update(d.get("modelos") or {})
    return Tradutor(cod, exato, modelos, nomes)


def carregar(cod: str | None = None):
    """(Re)carrega o idioma: OPENFRIM_IDIOMA, senão cod/definir(), senão português."""
    global _atual
    escolhido = _valido(os.environ.get("OPENFRIM_IDIOMA") or cod or _pedido)
    _atual = _ID if escolhido == "pt" else _ler(escolhido)
    return _atual


def definir(cod: str | None):
    """Idioma da sessão (a interface chama no início com a configuração gravada)."""
    global _pedido
    _pedido = _valido(cod)
    return carregar()


def _tr():
    return _atual if _atual is not None else carregar()


def atual() -> str:
    return _tr().cod


def ativo() -> bool:
    """True fora do português (há o que traduzir)."""
    return _tr().cod != "pt"


def decimal() -> str:
    return DECIMAL.get(atual(), ",")


def t(s):
    """Texto do programa traduzido (exato, modelo de f-string, pedaços); sem tradução, o original."""
    return _tr().t(s)


def nome(s):
    """Nome vindo do modelo do usuário (seção, perfil, material) traduzido só para exibir."""
    return _tr().nome(s)


def texto(s):
    """Para exibir: t(); sem tradução, nome() (o texto pode ser um nome de seção)."""
    return _tr().texto(s)


def numeros(s):
    """Só o separador decimal do idioma."""
    return _tr().numeros(s)


def original(s):
    """Texto exibido → texto original em português (para comparar com as constantes do código)."""
    return _tr().original(s)


def lista(itens):
    return [texto(x) if isinstance(x, str) else x for x in itens]


def formatar(modelo: str, *vals) -> str:
    """modelo.format(*vals) no idioma (modelo com campos "{}"): o modelo é traduzido com marcas no lugar dos campos e
    os valores entram depois — um valor com ". " ou ": " ("'Distância máx. entre…'") não desloca os campos do modelo
    e campo vazio não impede a tradução (25/dez). Os valores de texto já vêm traduzidos por quem chama; o separador
    decimal de cada valor é o do idioma."""
    if not ativo():
        return modelo.format(*vals)
    marcas = [f"\u27e6{k}\u27e7" for k in range(len(vals))]
    base = modelo.format(*marcas)
    tr = t(base)
    if any(tr.count(m) != 1 for m in marcas):
        tr = base
    for m, v in zip(marcas, vals):
        tr = tr.replace(m, numeros(str(v)))
    return tr
