"""Dependências entre os itens do modelo (como o "Confirm Delete" e os erros de referência do SOLIDWORKS), sem Qt.

O item é a MESMA chave (tupla) que a árvore do modelo usa: ("plano", nome), ("esboco", nome), ("chapa", nome),
("recurso_chapa", chapa, chave, k), ("trelica", nome), ("acessorio", nome), ("canto", nó), ("aparo", nome),
("membro", seção, ponto de inserção, ângulo), ("material", nome), ("fixacao", nó), ("link", k), ("padrao", nome),
("nodal"|"dist"|"pontual"|"carga_area", padrão, k), ("peso_proprio", padrão), ("combo", nome), ("area", k),
("linha"|"arco", esboço, id) — e alguns que só aparecem como dependentes: ("barras", (f, …)) (as barras de um membro
que estão sobre linhas de um esboço), ("secao", nome), ("aresta", esboço, id) (linha de referência na aresta de um
perfil), ("chapa_carga", chapa) (a carga de área definida na chapa) e ("entidades_plano", plano) (linhas soltas).

API: ``dependentes(m, item)`` (diretos e transitivos, com o vínculo), ``erros(m)`` (itens com referência quebrada e a
mensagem "onde"), ``excluir(m, item, modo)`` com modo "dependentes" | "quebrar" | "erro", ``reparar(m, item)``
(quebra a referência de um item com erro) e ``trocar_referencia`` (aponta o item para outro plano/esboço)."""
from __future__ import annotations

from .erros import erro_do_item, erros
from .excluir import MODOS, excluir
from .grafo import dependentes, diretos, mostra_dialogo
from .itens import TIPOS, nome, rotulo, tipo
from .reparar import opcoes_troca, reparar, trocar_referencia

__all__ = ["erro_do_item", "erros", "MODOS", "excluir", "dependentes", "diretos", "mostra_dialogo", "TIPOS", "nome",
           "rotulo", "tipo", "opcoes_troca", "reparar", "trocar_referencia"]
