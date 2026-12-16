"""Vários esboços no mesmo plano (Esboço1, Esboço2…), como o FeatureManager do SOLIDWORKS.

Clicar num plano (ou escolher o plano no botão Esboço) abre um esboço NOVO nele; só o duplo clique num esboço da
árvore abre ele para editar. Dentro de um esboço, as entidades dos outros ficam cinza: servem para encostar o ponto,
mas não são selecionadas nem editadas. Esboço novo que sai vazio é descartado."""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from nucleo import esboco as S
from nucleo.esboco_modelo import esbocos as ES

COR_OUTRO_ESBOCO = "#a7b0b8"


class EsbocosMixin:
    """Esboço atual (nome), criação, troca de plano e exclusão. (parte de ControleEsboco)."""

    esboco_nome: str | None = None
    _esboco_novo: bool = False

    def limite_tempo(self) -> int | None:
        """Editando um esboço: o carimbo dele (a vista mostra só o que veio antes, como no SOLIDWORKS); senão None."""
        if not (self.ativo and self.esboco_nome) or not getattr(self.j, "proj", None):
            return None
        from nucleo.linha_tempo import do_esboco
        return do_esboco(self.m, self.esboco_nome)

    def _meu(self, o: dict) -> bool:
        """A entidade é editável no esboço aberto (as dos outros esboços, não)."""
        return not self.ativo or ES.pertence(o, self.esboco_nome)

    def _definir_esboco(self, esboco: str | None):
        """Logo depois de entrar: o esboço dado (editar) ou um novo no plano atual. As arestas de perfil usadas como
        referência são recalculadas (perfil trocado) e o que está preso nelas acompanha."""
        from nucleo.arestas_perfil import atualizar_e_resolver
        atualizar_e_resolver(self.m)
        e = S.esboco_do_modelo(self.m)
        if self.modo3d or self.plano is None:
            self.esboco_nome, self._esboco_novo = None, False
        elif esboco and esboco in ES.nomes(e):
            self.esboco_nome, self._esboco_novo = esboco, False
        else:
            from nucleo.linha_tempo import agora
            self.esboco_nome, self._esboco_novo = ES.novo(e, self.plano.nome, agora(self.m)), True
        if self.esboco_nome:
            self.j.log(f"{'Novo esboço' if self._esboco_novo else 'Editando'}: {self.esboco_nome} "
                       f"({self.plano.nome}).")

    def _marcar_esboco(self):
        if self.ativo and self.esboco_nome and self.plano is not None and not self.modo3d:
            e = S.esboco_do_modelo(self.m)
            ES.marcar(e, self.esboco_nome, self.plano.nome)
            for s in ES.lista(e):                        # esboço novo e ainda vazio segue o plano escolhido
                if s["nome"] == self.esboco_nome and self._esboco_novo and ES.vazio(e, s["nome"]):
                    s["plano"] = self.plano.nome

    def _trocar_plano_esboco(self):
        """Trocou o plano na lista do PropertyManager: esboço vazio muda de plano; com desenho, começa outro."""
        e = S.esboco_do_modelo(self.m)
        if self.modo3d:
            self._fechar_esboco()
            self.esboco_nome, self._esboco_novo = None, False
            return
        if self.esboco_nome and ES.vazio(e, self.esboco_nome) and self._esboco_novo:
            self._marcar_esboco()
            return
        self._fechar_esboco()
        self._definir_esboco(None)

    def _fechar_esboco(self):
        """Ao sair (✓): entidades novas ficam no esboço; esboço novo vazio é descartado."""
        self._marcar_esboco()
        e = S.esboco_do_modelo(self.m)
        if self.esboco_nome and self._esboco_novo and ES.vazio(e, self.esboco_nome):
            ES.remover(e, self.esboco_nome, com_entidades=False)

    def nomes_esbocos(self) -> list[str]:
        """Esboços com algo desenhado (os vazios não aparecem na escolha do painel "Editar esboço")."""
        e = S.esboco_do_modelo(self.m)
        return [n for n in ES.nomes(e) if any(ES.entidades(e, n).values())]

    def editar_esboco(self, nome: str, ferramenta: str = "selecionar"):
        """Duplo clique num esboço da árvore: abre ELE (no plano dele) para editar."""
        e = S.esboco_do_modelo(self.m)
        if nome not in ES.nomes(e):
            return False
        if self.ativo:
            self.sair(True)
        self.escolhendo, self.plano_sob = None, None
        self.j.canto.mostrar(None)
        self.entrar(plano=ES.plano_de(e, nome), ferramenta=ferramenta, esboco=nome)
        return True

    def excluir_esboco(self, nome: str, perguntar: bool = True):
        """Árvore › Excluir esboço (Del): apaga o esboço e o que foi desenhado nele (Ctrl+Z desfaz)."""
        e = S.esboco_do_modelo(self.m)
        n = sum(len(v) for v in ES.entidades(e, nome).values())
        if perguntar and QMessageBox.question(self.j, "Excluir esboço", f"Excluir {nome}"
                                              + (f" e as {n} entidade(s) dele?" if n else "?")) != QMessageBox.Yes:
            return None
        self.marco()
        ES.remover(e, nome)
        self.j.log(f"{nome} excluído.")
        self.j.arvore.carregar(self.m)
        self.j.desenhar()
        return n
