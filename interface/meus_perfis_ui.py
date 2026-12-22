"""Janela Meus perfis (como Define › Section Properties › Frame Sections do SAP2000): criar, editar e remover perfis
do catálogo do usuário; depois eles aparecem no seletor de perfis (norma "Meus perfis") para qualquer modelo."""
from __future__ import annotations

from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QVBoxLayout)

from nucleo import perfis_usuario as PU

BASE = "W200X26.6"            # perfil de partida de um perfil novo (forma I; troca-se a forma no diálogo)


class DialogoMeusPerfis(QDialog):
    def __init__(self, pai=None, editar=None):
        """editar(pai, secao, nome, material, cat, exec_) → como perfil_editar_ui.editar_perfil (testes trocam)."""
        super().__init__(pai)
        from interface.perfil_editar_ui import editar_perfil
        self.editar = editar or editar_perfil
        self.setWindowTitle("Meus perfis (catálogo do usuário)")
        self.resize(520, 420)
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Perfis criados por você — aparecem no seletor de perfis, na norma <b>Meus perfis</b>, "
                           "em qualquer modelo (como as seções definidas no SAP2000)."))
        h = QHBoxLayout()
        self.lista = QListWidget()
        h.addWidget(self.lista, 1)
        col = QVBoxLayout()
        for txt, fn in (("Novo…", self.novo), ("Novo perfil composto…", self.novo_composto),
                        ("Editar…", self.editar_sel), ("Remover", self.remover_sel)):
            b = QPushButton(txt)
            b.clicked.connect(lambda *_, f=fn: f())
            col.addWidget(b)
        col.addStretch(1)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        col.addWidget(fechar)
        h.addLayout(col)
        v.addLayout(h)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        self.atualizar()

    def atualizar(self):
        self.lista.clear()
        cat = PU.carregar()
        for n in PU.nomes():
            e = cat[n]
            self.lista.addItem(f"{n}  —  {e.get('familia', '')}, A = {e.get('A', 0) / 100:.2f} cm²")
        self.lb.setText(f"Arquivo: {PU.arquivo()}")

    def selecionado(self) -> str | None:
        k = self.lista.currentRow()
        ns = PU.nomes()
        return ns[k] if 0 <= k < len(ns) else None

    def _abrir(self, secao, nome):
        d = self.editar(self, secao, nome, secao.get("Material", "A36"), None, exec_=False)
        d.ck_catalogo.setChecked(True)
        d.ck_catalogo.setEnabled(False)                    # aqui o perfil SEMPRE vai para o catálogo
        if (secao.get("Editado") or secao.get("Desenho")) and nome in PU.nomes():          # editando um perfil SEU: pode manter o nome
            d.permitir = nome
            d.ed_nome.setText(nome)
        return d

    def novo(self, preencher=None):
        from nucleo.modelador import secao_catalogo
        d = self._abrir(secao_catalogo(BASE, "A36"), "MEU-PERFIL")
        d.ed_nome.setText(self._nome_livre("MEU-PERFIL"))
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        self.atualizar()
        return d.resultado[0] if ok and d.resultado else None

    def _composto(self, nome, partes, permitir=None, opcoes=None):
        from interface.perfil_composto_ui import DialogoPerfilComposto
        d = DialogoPerfilComposto(self, nome, partes, permitir=permitir, opcoes=opcoes)
        d.ck_catalogo.setChecked(True)
        d.ck_catalogo.setEnabled(False)                    # aqui o perfil SEMPRE vai para o catálogo
        return d

    def novo_composto(self, preencher=None):
        """Perfil composto (partes soldadas: 2 cantoneiras em U, 2L, caixões, I + chapa…)."""
        d = self._composto(self._nome_livre("COMPOSTO"), None)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        self.atualizar()
        return d.resultado[0] if ok and d.resultado else None

    def editar_sel(self, preencher=None):
        nome = self.selecionado()
        if nome is None:
            return None
        e = PU.carregar()[nome]
        if e.get("Composto"):                                    # composto: reabre a tabela de partes
            d = self._composto(nome, [dict(p) for p in e["Composto"]], permitir=nome,
                               opcoes=(e.get("secao") or {}).get("CompostoDados"))
            ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
            if ok and d.resultado and d.resultado[0] != nome:
                PU.remover(nome)
            self.atualizar()
            return d.resultado[0] if ok and d.resultado else None
        from nucleo.modelador import secao_de_entrada
        d = self._abrir(secao_de_entrada(PU.carregar()[nome], nome, "A36"), nome)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if ok and d.resultado and d.resultado[0] != nome:      # renomeado: o antigo sai
            PU.remover(nome)
        self.atualizar()
        return d.resultado[0] if ok and d.resultado else None

    def remover_sel(self, confirmar=True):
        nome = self.selecionado()
        if nome is None:
            return False
        if confirmar and QMessageBox.question(self, "Meus perfis", f"Remover {nome} do catálogo? (Modelos que já o "
                                              "usam guardam a seção e não mudam.)") != QMessageBox.Yes:
            return False
        PU.remover(nome)
        self.atualizar()
        return True

    @staticmethod
    def _nome_livre(base):
        from nucleo.modelador import catalogo
        k = 1
        while f"{base}-{k}" in catalogo():
            k += 1
        return f"{base}-{k}"
