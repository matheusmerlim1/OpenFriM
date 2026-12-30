"""Combinações analisáveis do projeto guardadas (rodada 63 de tempo, 29/dez).

Projeto.combos é uma propriedade e cada chamada refazia combos_analisaveis (expande todas as combinações: ~12 ms no
modelo de 672 combinações; a janela chama várias vezes por troca de combinação, Relatório, abraçadeiras…). Agora o
resultado fica guardado junto com uma CHAVE do que a expansão lê do modelo — nome/tipo/casos das combinações,
nome/tipo/cargas/inicial dos casos e nomes dos padrões (nucleo.sap.modelo_sap.expandir). A chave é refeita a cada
chamada (~20× mais barata que a expansão) e comparada por igualdade: qualquer edição em combinações, casos ou padrões
refaz a lista, que sai sempre nova (quem recebe pode alterar sem mexer no guardado)."""
from __future__ import annotations

CHAVE = "_combos_cache"          # em Projeto.__dict__: (chave, modelo, lista)


def _tupla(x):
    """Cópia imutável de listas (pares [caso, fator] em lista também: a chave não pode seguir o objeto alterado)."""
    return tuple(_tupla(e) for e in x) if isinstance(x, (list, tuple)) else x


def _pares(x):
    """[(caso, fator)…] → tupla de tuplas (o caminho comum, sem recursão); outro formato → _tupla."""
    try:
        return tuple(map(tuple, x)) if x else _tupla(x)
    except TypeError:
        return _tupla(x)


def chave(m) -> tuple:
    """Tudo o que combos_analisaveis/expandir lê do modelo (comparável por igualdade)."""
    cb = tuple((n, c.get("tipo"), _pares(c.get("casos"))) if isinstance(c, dict) else (n, c)
               for n, c in (getattr(m, "combos", None) or {}).items())
    cs = tuple((n, c.get("tipo"), _pares(c.get("cargas")), c.get("inicial")) if isinstance(c, dict) else (n, c)
               for n, c in (getattr(m, "casos", None) or {}).items())
    return cb, cs, tuple(getattr(m, "padroes", None) or ())


def combos(proj) -> list[str]:
    """= combos_analisaveis(proj.sap) or list(proj.sap.padroes), refeita só quando a chave muda."""
    m = proj.sap
    k = chave(m)
    g = proj.__dict__.get(CHAVE)
    if g is None or g[1] is not m or g[0] != k:
        from .conversor_sap import combos_analisaveis
        g = (k, m, combos_analisaveis(m) or list(m.padroes))
        proj.__dict__[CHAVE] = g
    return list(g[2])
