"""Ações sobre a seleção (deslocar, espelhar, padrões) e membro estrutural."""
from __future__ import annotations
from PySide6.QtWidgets import QDialog, QMessageBox
from interface.esboco_dialogos import DialogoDeslocar, DialogoPadraoCircular, DialogoPadraoLinear
from nucleo import esboco as S
from nucleo import esboco_geo as G
from nucleo import esboco_rel as R


class AcoesMembroMixin:
    """Ações sobre a seleção (deslocar, espelhar, padrões) e membro estrutural. (parte de ControleEsboco)."""

    # ---- ações sobre a seleção ----------------------------------------------------------------------------------
    def _refs_entidades(self):
        return [r for r in self.refs_sel() if "." not in r and r[0] in "LA"]

    def _acao(self, nome, f):
        self.marco()
        try:
            novas = f()
        except ValueError as ex:
            self.historico.pop()
            self._aviso(nome, str(ex))
            return None
        self.sel, self.sel_ext = [], []
        self._depois_de_mudar(f"{nome}: {len(novas) if isinstance(novas, list) else novas} entidade(s)")
        return novas

    def acao_construcao(self):
        refs = self._refs_entidades()
        if not refs:
            return self._aviso("Construção", "selecione linhas ou arcos")
        return self._acao("Construção", lambda: G.alternar_construcao(self.m, refs))

    def acao_deslocar(self, valores: dict | None = None):
        refs = self._refs_entidades()
        if not refs:
            return self._aviso("Deslocar", "selecione as linhas/arcos (contorno)")
        if valores is None:
            d = DialogoDeslocar(self.j, len(refs))
            if d.exec() != QDialog.Accepted:
                return None
            valores = d.valores()
        return self._acao("Deslocar", lambda: G.deslocar(self.m, self.plano, refs, **valores))

    def acao_espelhar(self, eixo: str | None = None):
        refs = self._refs_entidades()
        if eixo is None:
            centros = [r for r in refs if r[0] == "L" and R.entidade(S.esboco_do_modelo(self.m), r).get("centro")]
            eixo = centros[0] if len(centros) == 1 else (refs[-1] if refs and refs[-1][0] == "L" and not centros
                                                          else None)
        if eixo is None or len([r for r in refs if r != eixo]) == 0:
            return self._aviso("Espelhar", "selecione as entidades e UMA linha de centro (o eixo)")
        return self._acao("Espelhar", lambda: G.espelhar(self.m, self.plano, [r for r in refs if r != eixo], eixo))

    def acao_padrao_linear(self, valores: dict | None = None):
        refs = self._refs_entidades()
        if not refs:
            return self._aviso("Padrão linear", "selecione as entidades")
        if valores is None:
            d = DialogoPadraoLinear(self.j, len(refs))
            if d.exec() != QDialog.Accepted:
                return None
            valores = d.valores()
        return self._acao("Padrão linear", lambda: G.padrao_linear(self.m, self.plano, refs, **valores))

    def acao_padrao_circular(self, valores: dict | None = None):
        refs = self._refs_entidades()
        if not refs:
            return self._aviso("Padrão circular", "selecione as entidades (e, se quiser, um ponto = centro)")
        if valores is None:
            pts = [r for r in self.refs_sel() if "." in r or r[0] in "PO"]
            c = self.plano.para_2d(R.coord(S.esboco_do_modelo(self.m), pts[0])) if pts else (0.0, 0.0)
            d = DialogoPadraoCircular(self.j, len(refs), c)
            if d.exec() != QDialog.Accepted:
                return None
            valores = d.valores()
        return self._acao("Padrão circular", lambda: G.padrao_circular(self.m, self.plano, refs, **valores))

    def acao_converter(self):
        fora = [k for k in self.sel if not self._no_plano(self.linhas[k]["a"], self.linhas[k]["b"])]
        if not fora:
            return self._aviso("Converter entidades", "selecione linhas/barras de OUTRO plano (vista 3D) para "
                                                       "projetar neste plano")
        return self._acao("Converter entidades", lambda: G.converter_entidades(self.m, self.plano, linhas=fora))

    # ---- membro estrutural ---------------------------------------------------------------------------------------
    def abrir_membro(self, perfil: str | None = None, modo: str | None = None, elemento: str | None = None):
        """Membro estrutural (um botão só, 22/dez): modo "linhas" (linhas do esboço) ou "coord" (pontas X, Y, Z);
        None = o último usado. elemento "pilar"/"viga" (aba 4 Concreto, 23/dez): o mesmo painel em Norma
        "Concreto armado" com o tamanho típico do elemento; "tubo" (aba 3): só o Tubo de andaime."""
        from interface.esboco import membro_coordenadas as MC
        j = self.j
        if not j.proj:
            j.novo()
        pre = list(self.sel)
        from interface.esboco.membro_andaime import modo_tubo
        from interface.esboco.membro_concreto import ELEMENTOS
        tubo = elemento == "tubo"                          # Tubo de andaime (aba 3, 23/dez)
        nome = "tubo de andaime" if tubo else ELEMENTOS.get(elemento)   # mesmo título nas abas 2, 3 e 4 (23/dez)
        self.pmb.lb_titulo.setText("Membro estrutural" + (f" — {nome}" if nome else ""))
        modo_tubo(self.pmb, tubo)
        if elemento and not tubo:
            from nucleo.concreto.biblioteca import primeiro
            perfil = perfil or primeiro(elemento)
        if self.ativo:
            self.sair(True)
        S.linhas_das_barras(self.m)
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        atual = perfil or self.pmb.cb_perfil.currentText() or j.editor.cb_secao_nova.currentText()
        from interface.esboco.membro_concreto import e_concreto
        if not elemento and not perfil and e_concreto(self.pmb, atual):   # aba 2 Perfil: começa no aço
            atual = j.editor.cb_secao_nova.currentText()
        self.pmb.carregar_perfis(self.m, atual)
        self.membro = True
        j.pilha.setCurrentWidget(self.area_pmb)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("membro")
        if getattr(j, "cm", None) is not None:
            j.cm.mostrar("3 Treliça e pau de carga" if tubo else "4 Concreto" if elemento else "2 Perfil")
        self._docs_direita_membro = j.esconder_direita(True)
        j.modo_tela_cheia_esboco(True)
        self.gr_iniciar()                                  # membro novo: Grupo1 (editar troca pelos grupos dele)
        self._membro_sel(pre)
        if modo is not None:
            MC.definir_modo(self.pmb, modo)
        if MC.modo(self.pmb) == MC.COORD:
            self.pmb.e_p1[0].setFocus()
            self.pmb.e_p1[0].selectAll()
            j.log("Membro estrutural por coordenadas: escolha o perfil, digite início e fim (X, Y, Z em mm — ou cole "
                  "\"X, Y, Z\" no X) e clique em Adicionar barra (a próxima começa onde esta acabou; Ctrl+Z desfaz).")
        elif not self.linhas:
            j.log("Membro estrutural: não há linhas de esboço — desenhe primeiro (Esboço › Linha) ou importe um IGES.")

    def editar_membro(self, secao: str, cardinal: int = 10, ang: float = 0.0):
        """Editar um membro estrutural da árvore: abre o PropertyManager com as linhas dele já escolhidas, o perfil e
        o alinhamento atuais (como Editar recurso no SOLIDWORKS)."""
        from nucleo.arvore_modelo import grupos_membros
        from nucleo.esboco_modelo import membro_grupos as MG
        S.linhas_das_barras(self.m)
        alvo = set(grupos_membros(self.m).get((secao, int(cardinal), round(float(ang), 3)), []))
        ks = [k for k, ln in enumerate(self.linhas) if ln.get("perfil") and alvo & set(S.barras_das_linhas(self.m, [k]))]
        self.sel = ks
        sec = self.m.secoes.get(secao) or {}
        tubo = sec.get("Shape") == "Pipe" and secao.startswith("TUBO ")           # tubo de andaime: painel da aba 3
        conc = (sec.get("Concreto") or {}).get("elemento") if isinstance(sec.get("Concreto"), dict) else None
        self.abrir_membro(secao, elemento="tubo" if tubo else conc)
        if tubo:
            self.pmb.definir_andaime(int(sec.get("Tubos", 1)), float(sec["t3"]), float(sec["tw"]))
        nome = MG.membro_das_barras(self.m, alvo)
        if nome:                                           # membro com grupos (22/dez): reabre TODOS os grupos dele
            ks = self.gr_carregar_membro(nome, alvo)
        else:
            self.gr_iniciar([MG.grupo_novo("Grupo1", cardinal, ang, linhas=list(ks))])
        self._membro_sel(ks)
        self.pmb.lb_titulo.setText(f"Membro estrutural — editar {secao}")
        return ks

    def _linha_com_barra(self, k: int) -> dict:
        """Linha k do esboço + rotação e ponto de inserção da barra que está sobre ela (se já é membro)."""
        ln = dict(self.linhas[k])
        if ln.get("perfil"):
            from nucleo.esboco import _no_segmento
            for f, b in self.m.barras.items():
                if b.get("secao") != ln["perfil"]:
                    continue
                pi, pj = self.m.juntas[b["i"]], self.m.juntas[b["j"]]
                if _no_segmento(pi, ln["a"], ln["b"], 1.0) and _no_segmento(pj, ln["a"], ln["b"], 1.0):
                    from nucleo.giro_barra import base               # ângulo do membro, sem o giro da barra
                    ln["ang"], ln["cardinal"], ln["barra"] = base(self.m, f), b.get("cardinal", 10), f
                    break
        return ln

    def _membro_sel(self, idx):
        self.sel = sorted(set(idx))
        self.gr_sel_mudou()                                # grupo ativo + Segmentos do caminho (acoes_grupos)
        self.j.desenhar()

    def aplicar_membro(self, fechar: bool = True):
        """✓ (fechar=True) ou Recarregar (fechar=False: o painel fica aberto com as mesmas linhas — aplicar de novo
        troca o perfil delas, não duplica)."""
        from interface.esboco import membro_coordenadas as MC
        if MC.modo(self.pmb) == MC.COORD:
            return self.adicionar_coord(fechar)
        from nucleo.esboco_modelo import membro_grupos as MG
        esb = S.esboco_do_modelo(self.m)
        arcos = [k for k, o in enumerate(esb["arcos"]) if f"A{o['id']}" in self.sel_ext]
        grupos = self.gr_grupos()
        nlin = sum(len(g["linhas"]) for g in grupos)
        if not nlin and not arcos:
            QMessageBox.information(self.j, "Membro estrutural", "Clique nas linhas do esboço que viram barra.")
            return None
        self.marco()
        try:
            pm = self.pmb
            perfil = pm.perfil_escolhido(self.m)
            mat = pm.material()
            from nucleo.modelador import garantir_material
            garantir_material(self.m, mat, pm.material_props())
            pm.membro_nome = pm.membro_nome or MG.nome_livre(esb)
            r = MG.aplicar(self.m, pm.membro_nome, perfil, grupos, mat, self._cantos_membro) if nlin \
                else {"novas": [], "trocadas": []}
            card, ang = MG.efetivo(self.m.secoes.get(r.get("secao", perfil)), pm.seletor.cardinal, pm.sp_ang.value(),
                                   pm.ck_esp_h.isChecked(), pm.ck_esp_v.isChecked())
            if arcos:
                r["novas"] = list(r["novas"]) + list(G.membro_arcos(self.m, arcos, perfil, cardinal=card, ang=ang,
                                                                     material=mat))
        except ValueError as e:
            self.historico.pop()
            QMessageBox.warning(self.j, "Membro estrutural", str(e))
            return None
        self.sel_ext = []
        from nucleo.arestas_perfil import atualizar_e_resolver
        atualizar_e_resolver(self.m)                    # arestas usadas como referência seguem o perfil novo
        ng = len([g for g in grupos if g["linhas"]])
        self.j.log(f"Membro estrutural {r.get('secao', perfil)} ({self.pmb.material()}): {nlin} linha(s) em {ng} "
                   f"grupo(s) → {len(r['novas'])} barra(s) nova(s), {len(r['trocadas'])} trocada(s) de perfil.")
        if fechar:
            self.fechar_membro(redesenhar=False)
        self.j.editor.recarregar()
        self.j._modelo_mudou(desenhar=not fechar)
        if fechar:
            self.j.desenhar()
        return r

    def adicionar_coord(self, fechar: bool = False):
        """Por coordenadas: barra do início ao fim digitados com o perfil, material, alinhamento e rotação do painel.
        ✓ (fechar=True) com início = fim só fecha (nada digitado depois da última barra)."""
        import numpy as np
        from interface.esboco import membro_coordenadas as MC
        from nucleo.esboco_modelo.membro_pontas import membro_por_pontas
        pm, marcou = self.pmb, False
        try:
            p1, p2 = MC.pontas(pm)
            if fechar and np.allclose(p1, p2):
                self.fechar_membro()
                return None
            perfil, mat = pm.perfil_escolhido(self.m), pm.material()
            from nucleo.modelador import garantir_material
            if np.allclose(p1, p2):
                raise ValueError("início e fim são o mesmo ponto")
            self.marco()
            marcou = True
            garantir_material(self.m, mat, pm.material_props())
            from nucleo.esboco_modelo.membro_grupos import efetivo
            from nucleo.modelador import secao_para
            card, ang = efetivo(self.m.secoes.get(secao_para(self.m, perfil, mat)), pm.seletor.cardinal,
                                pm.sp_ang.value(), pm.ck_esp_h.isChecked(), pm.ck_esp_v.isChecked())
            r = membro_por_pontas(self.m, p1, p2, perfil, cardinal=card, ang=ang, material=mat)
            self.gr_coord(r)                             # a barra entra no grupo ativo
        except ValueError as e:
            if marcou:                                   # volta ao estado de antes (o erro pode ter criado a seção)
                vars(self.m).update(self.historico.pop())
            QMessageBox.warning(self.j, "Membro estrutural", str(e))
            return None
        for a, b in zip(pm.e_p1, pm.e_p2):              # a próxima barra começa onde esta acabou
            a.setText(b.text())
        self.j.log(f"Membro estrutural {r['secao']} por coordenadas: {len(r['novas'])} barra(s) nova(s), "
                   f"{len(r['trocadas'])} trocada(s) de perfil.")
        if fechar:
            self.fechar_membro(redesenhar=False)
        self.j.editor.recarregar()
        self.j._modelo_mudou(desenhar=not fechar)
        if fechar:
            self.j.desenhar()
        return r

    def fechar_membro(self, redesenhar: bool = True):
        if self.membro:
            self.j.esconder_direita(False, getattr(self, "_docs_direita_membro", None))
            self.j.modo_tela_cheia_esboco(False)
        self.membro, self.sel, self.sel_ext = False, [], []
        self._fechar_popup_membro()
        self.j.pilha.setCurrentIndex(0)
        self.j.canto.mostrar(None)
        if redesenhar:
            self.j.desenhar()
