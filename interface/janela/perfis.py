"""Materiais, Meus perfis, editor de perfil e ações da árvore."""
from __future__ import annotations
from PySide6.QtWidgets import QInputDialog

# ação do menu da árvore → tipo do painel de cargas (interface/janela/carga_clique.py)
CARGA_DA_ARVORE = {"fixacao": "apoio", "nodal": "no", "momento": "momento", "dist": "dist", "ponto": "ponto"}


class PerfisMixin:
    """Materiais, Meus perfis, editor de perfil e ações da árvore. (parte de Janela)."""

    def mostrar_aba(self, titulo: str):
        """Aba do painel Modelo (Nós, Barras, Seções, Materiais, Cargas, Combinações, Norma) — só consulta (22/dez);
        editar: editor.editar(aba), painel da esquerda."""
        self.esconder_direita(False)
        d = self._docks["Modelo"]
        d.show()
        d.raise_()
        ab = self.editor.abas
        for k in range(ab.count()):
            if ab.tabText(k) == titulo:
                ab.setCurrentIndex(k)
                return True
        return False

    def editar_material(self, chave, escolher=None):
        """Editar material (SW): diálogo Material para as barras do membro (ou de todos os membros); OK troca."""
        from interface.material_ui import escolher_material
        from nucleo import modelador as M
        if not self.proj:
            return None
        m = self.proj.sap
        from nucleo.arvore_modelo import grupos_membros
        if chave and chave[0] == "membro":
            barras = list(grupos_membros(m).get(tuple(chave[1:]), []))
        elif chave and chave[0] == "membros":                    # vários perfis marcados com Shift/Ctrl
            gm = grupos_membros(m)
            barras = [f for ch in chave[1] for f in gm.get(tuple(ch[1:]), [])]
        else:
            barras = list(m.barras)
        if not barras:
            return None
        mats = {m.secoes.get(m.barras[f]["secao"], {}).get("Material") for f in barras}
        atual = next(iter(mats)) if len(mats) == 1 else None
        mt = (escolher or escolher_material)(self, atual, f"Editar material — {len(barras)} barra(s)")
        if mt is None:
            return None
        self.marco()                                            # r49: Ctrl+Z volta o material de antes
        novas = M.aplicar_material(m, barras, mt.nome_modelo, mt.props())
        self.modificado = True
        self.log(f"Material {mt.nome_modelo} ({mt.biblioteca} › {mt.nome}) em {len(barras)} barra(s): "
                 + ", ".join(sorted(set(novas.values()))))
        self.editor.recarregar()
        self._modelo_mudou(desenhar=False)
        self.desenhar()
        return novas

    def importar_biblioteca_sw(self):
        """Lê as bibliotecas de perfis do SOLIDWORKS desta máquina (pasta padrão + "Weldment Profile Folders" das
        opções, ex. a da empresa com os tubos NBR 5590) para o seletor de perfis. Só lê o que ainda não foi lido."""
        from nucleo import importar_perfis as IP
        pastas = IP.pastas()
        self.log("Biblioteca de perfis do SOLIDWORKS: lendo " + "; ".join(map(str, pastas))
                 + " (num SOLIDWORKS próprio, em segundo plano; pode levar alguns minutos)…")

        def fim(r):
            self.log(f"Biblioteca de perfis: {r['perfis']} perfis no seletor ({r['arquivos_novos']} arquivo(s) "
                     f"novo(s)); {len(r['avisos'])} perfil(is) não lido(s). Aparecem ao abrir o Membro estrutural.")
        self._em_segundo_plano(IP.importar, fim, "", lambda t: None)

    def meus_perfis(self, exec_: bool = True):
        """Catálogo do usuário (criar/editar/remover perfis) — o seletor de perfis passa a listá-los."""
        from interface.meus_perfis_ui import DialogoMeusPerfis
        d = DialogoMeusPerfis(self)
        if not exec_:
            return d
        d.exec()
        if getattr(self, "esb", None) is not None and hasattr(self.esb, "recarregar_perfis"):
            self.esb.recarregar_perfis()
        return d

    def editar_perfil(self, chave, editar=None):
        """Editar perfil das barras do membro (ou de todos os membros): diálogo com forma, dimensões e propriedades
        recalculadas; OK grava a seção editada e a atribui às barras."""
        from interface.perfil_editar_ui import editar_perfil, nome_livre
        from nucleo.modelador import catalogo
        if not self.proj:
            return None
        m = self.proj.sap
        if chave and chave[0] == "membro":
            from nucleo.arvore_modelo import grupos_membros
            barras = list(grupos_membros(m).get(tuple(chave[1:]), []))
        else:
            barras = list(m.barras)
        if not barras:
            return None
        nome = m.barras[barras[0]]["secao"]
        sec = m.secoes.get(nome)
        if sec is None:
            return None
        mat = sec.get("Material", "A36")
        gama = float((m.materiais.get(mat) or {}).get("gama", 7.69729e-5) or 7.69729e-5)
        if editar is None and sec.get("Composto"):          # perfil composto: tabela de partes
            from interface.perfil_composto_ui import editar_composto as editar
        r = (editar or editar_perfil)(self, sec, nome, mat, catalogo().get(sec.get("Perfil") or nome), gama)
        if not r:
            return None
        novo, s = r
        self.marco()                                            # r49: Ctrl+Z volta o perfil de antes
        novo = nome_livre(m, novo, barras)
        s["SectionName"] = novo
        m.secoes[novo] = s
        for f in barras:
            m.barras[f]["secao"] = novo
        self.modificado = True
        self.log(f"Perfil editado {novo} (de {nome}) em {len(barras)} barra(s): A = {s['Area'] / 100:.2f} cm², "
                 f"I33 = {s['I33'] / 1e4:.4g} cm⁴, I22 = {s['I22'] / 1e4:.4g} cm⁴")
        self.editor.recarregar()
        self._modelo_mudou(desenhar=False)
        self.desenhar()
        return novo

    def _arvore_acao(self, acao, p):
        from interface.lingas_ui import acao as acao_linga
        if acao_linga(self, acao, p):                            # converter em linga / voltar a barra (22/dez)
            return None
        if acao == "cor_padrao":                                 # quadrado do padrão / Cor do padrão… (23/dez)
            return self.cc_escolher_cor(p)
        if acao == "ocultar":                                    # olho / Mostrar / Ocultar (23/dez: todos os itens)
            return self.alternar_oculto(p)
        if acao == "ocultar_filhos":                             # Ctrl+clique no olho da pasta
            return self.alternar_oculto(p[0], filhos=p[1])
        if acao == "referencias":                                # Referências externas do esboço (23/dez)
            from interface.esboco.dialogo_referencias import abrir
            return abrir(self, p[1])
        if acao == "chapa":                                      # Chapa com o esboço clicado na árvore
            return self.esb.abrir_chapa(esboco=p[1])
        if acao == "plano_ref":                                  # Plano a partir deste (1ª referência = ele)
            return self.esb.abrir_plano_pm({"tipo": "plano", "nome": p[1]})
        if acao == "nova_combo":
            return self.nova_combinacao(p)
        if acao == "membro":
            self.esb.abrir_membro()
            return
        if acao == "editar_perfil":
            return self.editar_perfil(p)
        if acao == "combinar":                                   # vários membros marcados → Combinar em treliça
            from nucleo.arvore_modelo import grupos_membros
            gm = grupos_membros(self.proj.sap)
            return self.esb.iniciar_combinar(sorted({f for ch in p[1] for f in gm.get(tuple(ch[1:]), [])}))
        if acao == "editar_nodais":
            from interface.janela.editar_cargas_nos import editar
            return editar(self, p)
        if acao == "material":
            self.editar_material(p)
            return
        if acao == "link":
            self.abrir_pm(acao, p)
            return
        if acao in CARGA_DA_ARVORE:                              # painel de cargas já no tipo (18/dez)
            self.abrir_carga_clique(CARGA_DA_ARVORE[acao], p)
            return
        if not self.proj:
            self.novo()
        m = self.proj.sap
        if acao == "novo_padrao":
            nm, ok = QInputDialog.getText(self, "Novo padrão de carga", "Nome (ex.: LIVE, VENTO_X):")
            nm = nm.strip().replace(" ", "_")
            if ok and nm and nm not in m.padroes:
                self.marco()                                     # r49: entra no desfazer
                from nucleo.conversor_sap import Padrao
                m.padroes[nm] = Padrao(nm)
                self.log(f"Padrão {nm} criado")
        elif acao == "peso_proprio":
            if p is None:
                p, ok = QInputDialog.getItem(self, "Gravidade", "Padrão de carga:", list(m.padroes), 0, False)
                if not ok:
                    return
            f, ok = QInputDialog.getDouble(self, "Gravidade (peso próprio)", f"Multiplicador do peso próprio em {p} "
                                           "(1 = peso da estrutura; 0 = sem):", m.padroes[p].peso_proprio, 0, 10, 3)
            if not ok:
                return
            self.marco()                                         # r49: entra no desfazer
            m.padroes[p].peso_proprio = f
            self.log(f"{p}: peso próprio × {f:g}")
        elif acao == "so_este":
            self.arvore.ocultos = set(m.padroes) - {p}
            self.arvore.carregar(m)
            self._arvore_resultados()
            self.cb_vista.setCurrentText("Cargas (todas)")
            self.desenhar()
            return
        self.editor.recarregar()
        self._modelo_mudou()
