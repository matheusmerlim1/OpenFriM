"""Grupos no painel de cargas e no de Fixação (pedido de 23/dez: "todas as configurações tem que ter a parte de grupo
e a parte de seleção, mostrando qual linha foi selecionada ou qual ponto foi selecionado, permitindo editar e remover
ele depois"). Mesma ordem de caixas do Membro estrutural: Tipo → Grupos (interface/grupos_caixa.CaixaGrupos) →
"Configurações — <grupo>" (o antigo Selecionado) → Parâmetros. Em Configurações, a lista dos nós/barras do grupo
ativo (id + coordenadas / comprimento): clique realça na vista, Del / botão direito › Remover tira, Mover para ›
passa a outro grupo. Abrir mostra TODOS os grupos que já existem (fixações do modelo, cargas do padrão —
nucleo/carga_grupos) e um grupo novo; ✓ grava todos os grupos mudados (nucleo/carga_grupos_aplicar).
Um grupo só = o painel de antes. (parte de Janela)"""
from __future__ import annotations

import numpy as np

from nucleo import carga_clique as CC
from nucleo import carga_grupos as G

LIGADO = {"variavel": "trap", "trecho": "sim", "atrito": "sim", "chumbador": "sim"}


def categoria(tipo: str) -> str:
    return {"apoio": "fixacao", "sapata": "sapata"}.get(tipo, "carga")


class CargaGruposMixin:
    """Estado dos grupos do painel: cc_grupos (lista), cc_gr_ativo (índice)."""

    cc_grupos: list = []
    cc_gr_ativo = 0

    # ---- montar ------------------------------------------------------------------------------------------------
    def _cc_gr_montar(self):
        from interface.grupos_caixa import CaixaGrupos, CaixaItens
        from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton
        self.cc_caixa = CaixaGrupos()
        g = self.cc_g_itens = self.pcc.lb_sel.parentWidget()       # "Selecionado" vira "Configurações — <grupo>"
        g.setTitle("Configurações — Grupo1")                      # (como a do Membro estrutural)
        lay = self.pcc.layout()
        lay.insertWidget(lay.indexOf(g), self.cc_caixa)
        gv = g.layout()
        self.cc_lb_itens = QLabel("Nós/barras do grupo")
        gv.insertWidget(0, self.cc_lb_itens)
        self.cc_itens = CaixaItens()
        gv.insertWidget(1, self.cc_itens)
        h = QHBoxLayout()
        bt_rem = QPushButton("Remover")
        bt_rem.setToolTip("Tira do grupo os itens marcados na lista (Del)")
        bt_rem.clicked.connect(lambda: self.cc_gr_remover(self.cc_itens.marcados()))
        bt = QPushButton("Limpar")
        bt.setToolTip("Tira todos os nós/barras do grupo (clicar de novo num item na vista tira só ele)")
        bt.clicked.connect(lambda: self.cc_definir_selecao([]))
        h.addWidget(bt_rem)
        h.addWidget(bt)
        gv.addLayout(h)
        self.cc_caixa.escolheu.connect(self.cc_gr_trocar)
        self.cc_caixa.novo.connect(self.cc_gr_novo)
        self.cc_caixa.excluir.connect(self.cc_gr_excluir)
        self.cc_caixa.renomear.connect(self.cc_gr_renomear)
        self.cc_itens.clicou.connect(self.cc_gr_realcar)
        self.cc_itens.remover.connect(self.cc_gr_remover)
        self.cc_itens.mover.connect(self.cc_gr_mover)
        self.cc_grupos, self.cc_gr_ativo, self.cc_realce = [], 0, None
        self._cc_gr_cats, self._cc_gr_padroes, self._cc_carregando = set(), set(), False

    # ---- estado ------------------------------------------------------------------------------------------------
    def cc_gr_atual(self) -> dict | None:
        gs = getattr(self, "cc_grupos", None) or []
        return gs[self.cc_gr_ativo] if 0 <= self.cc_gr_ativo < len(gs) else None

    def _cc_gr_da_cat(self, cat: str) -> list[int]:
        return [k for k, g in enumerate(self.cc_grupos) if g["cat"] == cat and not g.get("excluido")]

    def _par_ui(self, par: dict) -> dict:
        """Parâmetros do núcleo (bool) → os do painel ("sim", "trap"…), por cima dos atuais."""
        from nucleo.carga_direcoes import modo
        out = {**self._cc_par, **{k: (LIGADO[k] if v else "") if k in LIGADO else v for k, v in par.items()}}
        if "direcao" in par or "modo" in par:
            out["modo"] = modo(par)
        out.pop("norma", None)
        out.pop("cn_par", None)
        return out

    def _par_cc(self, g: dict) -> dict:
        """Parâmetros do grupo no formato do núcleo (o ativo: os do painel, com a norma)."""
        if g is self.cc_gr_atual():
            return self.cc_parametros()
        par = {**g["par"]}
        for k, lig in LIGADO.items():
            par[k] = par.get(k) == lig
        if par.get("modo") == "comp":
            par["direcao"] = CC.COMP
        return par

    def _nome_novo(self) -> str:
        usados = {g["nome"] for g in self.cc_grupos}
        k = 1
        while f"Grupo{k}" in usados:
            k += 1
        return f"Grupo{k}"

    def _cc_gr_novo_dict(self, tipo: str, par: dict, sel=()) -> dict:
        return {"nome": self._nome_novo(), "cat": categoria(tipo), "tipo": tipo, "par": dict(par), "sel": list(sel),
                "orig": {}, "sujo": False, "excluido": False, "lido": False, "travado": False}

    def _cc_gr_carregar_cat(self, cat: str, padrao: str | None):
        """Põe na lista os grupos que já existem no modelo (uma vez por categoria / padrão)."""
        m = self.proj.sap
        if cat == "fixacao" and cat not in self._cc_gr_cats:
            for g in G.grupos_fixacao(m):
                d = self._cc_gr_novo_dict("apoio", self._par_ui(g["par"]), g["membros"])
                d.update(nome=g["nome"], orig={"nos": list(g["membros"])}, lido=g["lido"])
                self.cc_grupos.append(d)
        elif cat == "carga" and padrao and padrao not in self._cc_gr_padroes and padrao in m.padroes:
            self._cc_gr_padroes.add(padrao)
            for g in G.grupos_padrao(m, padrao):
                d = self._cc_gr_novo_dict(g["tipo"], self._par_ui(dict(g["par"], padrao=padrao)), g["membros"])
                d.update(nome=g["nome"], orig={"padrao": padrao, "itens": list(g["itens"])}, lido=g["lido"],
                         travado=g["travado"])
                self.cc_grupos.append(d)
        self._cc_gr_cats.add(cat)

    def cc_gr_iniciar(self, tipo: str, editando=None):
        """Abrir o painel: grupos do modelo da categoria (no padrão atual) e o ativo — o do item editado ou um novo."""
        self.cc_grupos, self.cc_gr_ativo, self.cc_realce = [], 0, None
        self._cc_gr_cats, self._cc_gr_padroes = set(), set()
        cat = categoria(tipo)
        p = editando[1] if editando and editando[0] != "fixacao" else self._cc_par.get("padrao")
        if cat != "sapata":
            self._cc_gr_carregar_cat(cat, p)
        ativo = self._cc_gr_do_item(editando) if editando else None
        if ativo is None:
            self.cc_grupos.append(self._cc_gr_novo_dict(tipo, self._cc_par, self.cc_sel if editando else ()))
            ativo = len(self.cc_grupos) - 1
        self._cc_gr_ativar(ativo)

    def _cc_gr_do_item(self, ch) -> int | None:
        """Grupo que contém a carga/fixação ch da árvore (ou o grupo ("grupo_carga", p, nome))."""
        for k, g in enumerate(self.cc_grupos):
            o = g["orig"]
            if ch[0] == "fixacao" and ch[1] in o.get("nos", ()):
                return k
            if ch[0] in ("nodal", "dist", "pontual") and o.get("padrao") == ch[1] and \
                    (ch[0], ch[2]) in o.get("itens", ()):
                return k
            if ch[0] == "grupo_carga" and o.get("padrao") == ch[1] and g["nome"] == ch[2]:
                return k
            if ch[0] == "grupo_fixacao" and g["cat"] == "fixacao" and g["nome"] == ch[1]:
                return k
        return None

    def _cc_gr_ativar(self, k: int):
        """O grupo k vai para o painel (tipo, parâmetros, seleção)."""
        self.cc_gr_ativo = k
        g = self.cc_grupos[k]
        self.cc_tipo, self.cc_sel = g["tipo"], list(g["sel"])
        self._cc_par.update(g["par"])
        self.cb_cc_tipo.blockSignals(True)
        self.cb_cc_tipo.setCurrentIndex(max(0, self.cb_cc_tipo.findData(g["tipo"])))
        self.cb_cc_tipo.blockSignals(False)

    def _cc_gr_salvar(self, sujo: bool = False):
        """O que está no painel volta para o grupo ativo."""
        g = self.cc_gr_atual()
        if g is None or self.cc_tipo is None:
            return
        g.update(tipo=self.cc_tipo, cat=categoria(self.cc_tipo), par=dict(self._cc_par), sel=list(self.cc_sel))
        if sujo and not getattr(self, "_cc_carregando", False):
            g["sujo"] = True

    # ---- ações da caixa ----------------------------------------------------------------------------------------
    def cc_gr_trocar(self, i: int):
        ks = self._cc_gr_da_cat(categoria(self.cc_tipo))
        if not 0 <= i < len(ks) or ks[i] == self.cc_gr_ativo:
            return
        self._cc_guardar()
        self._cc_gr_salvar()
        self.cc_norma.setChecked(False)                        # a norma escolhida é do grupo de antes
        self._cc_gr_ativar(ks[i])
        self.cc_realce = None
        self._cc_carregar()
        self.desenhar()

    def cc_gr_novo(self):
        self._cc_guardar()
        self._cc_gr_salvar()
        self.cc_grupos.append(self._cc_gr_novo_dict(self.cc_tipo, self._cc_par))
        self._cc_gr_ativar(len(self.cc_grupos) - 1)
        self.cb_cc_tipo.setEnabled(True)
        self._cc_carregar()
        self.desenhar()

    def cc_gr_excluir(self, i: int):
        ks = self._cc_gr_da_cat(categoria(self.cc_tipo))
        if not 0 <= i < len(ks):
            return
        g = self.cc_grupos[ks[i]]
        if g["orig"]:
            g["excluido"] = True
        else:
            self.cc_grupos.pop(ks[i])
        resto = self._cc_gr_da_cat(categoria(self.cc_tipo))
        if not resto:
            self.cc_grupos.append(self._cc_gr_novo_dict(self.cc_tipo, self._cc_par))
            resto = [len(self.cc_grupos) - 1]
        self._cc_gr_ativar(resto[min(i, len(resto) - 1)])
        self._cc_carregar()
        self.desenhar()

    def cc_gr_renomear(self, i: int, nome: str):
        ks = self._cc_gr_da_cat(categoria(self.cc_tipo))
        if 0 <= i < len(ks) and nome not in {g["nome"] for g in self.cc_grupos}:
            self.cc_grupos[ks[i]].update(nome=nome, renomeado=True)
            self._cc_gr_encher()

    def cc_gr_remover(self, ents):
        self.cc_realce = None
        self.cc_definir_selecao([e for e in self.cc_sel if e not in set(ents)])

    def cc_gr_mover(self, ents, i: int):
        """Itens do grupo ativo passam para o i-º grupo da caixa (mesmo alvo: nós ou barras)."""
        ks = self._cc_gr_da_cat(categoria(self.cc_tipo))
        if not 0 <= i < len(ks):
            return
        dest = self.cc_grupos[ks[i]]
        if CC.alvo(dest["tipo"]) != CC.alvo(self.cc_tipo):
            alvo = "nós" if CC.alvo(dest["tipo"]) == "nos" else "barras"
            self.log(f"{dest['nome']} é de {alvo}: não recebe estes itens")
            return
        dest["sel"] = list(dict.fromkeys(dest["sel"] + list(ents)))
        dest["sujo"] = True
        self.cc_definir_selecao([e for e in self.cc_sel if e not in set(ents)])

    def cc_gr_realcar(self, ent):
        self.cc_realce = ent
        self.desenhar()

    def cc_gr_tirar_dos_outros(self, nos):
        """Fixação: um nó fica num grupo só — entrar no ativo tira dos outros."""
        for k in self._cc_gr_da_cat("fixacao"):
            g = self.cc_grupos[k]
            if k != self.cc_gr_ativo and set(g["sel"]) & set(nos):
                g["sel"] = [j for j in g["sel"] if j not in set(nos)]
                g["sujo"] = True

    # ---- listas ------------------------------------------------------------------------------------------------
    def _cc_texto_grupo(self, g: dict) -> str:
        m = self.proj.sap
        n = len(g["sel"])
        try:
            if g["tipo"] == "apoio":
                desc = G.descricao_fixacao(self._par_cc(g))
            elif g["tipo"] == "sapata":
                desc = "Sapata"
            else:
                desc = f"{self._par_cc(g).get('padrao', '')}: " + G.descricao_carga(m, g["tipo"], self._par_cc(g))
        except (ValueError, KeyError, IndexError):
            desc = "—"
        alvo = "nó(s)" if CC.alvo(g["tipo"]) == "nos" else "barra(s)"
        return f"{g['nome']}{' *' if g.get('sujo') else ''} — {desc} — {n} {alvo}"

    def _cc_texto_item(self, ent) -> str:
        m = self.proj.sap
        if CC.alvo(self.cc_tipo) == "nos":
            if ent not in m.juntas:
                return f"Nó {ent} (não existe mais)"
            x, y, z = (float(v) for v in m.juntas[ent])
            return f"Nó {ent} — ({x:.0f}; {y:.0f}; {z:.0f})"
        if ent not in m.barras:
            return f"Barra {ent} (não existe mais)"
        b = m.barras[ent]
        L = float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))
        return f"Barra {ent} — L = {L:.0f} mm (nós {b['i']}–{b['j']})"

    def _cc_gr_encher(self):
        """Atualiza a caixa Grupos e a lista de itens do grupo ativo."""
        if getattr(self, "cc_caixa", None) is None:
            return
        cat = categoria(self.cc_tipo)
        self.cc_caixa.setVisible(cat != "sapata")
        self.cc_itens.setVisible(cat != "sapata")
        self.cc_lb_itens.setVisible(cat != "sapata")
        self._cc_gr_salvar()
        ks = self._cc_gr_da_cat(cat)
        nomes = [self.cc_grupos[k]["nome"] for k in ks]
        ativo = ks.index(self.cc_gr_ativo) if self.cc_gr_ativo in ks else 0
        self.cc_caixa.encher([self._cc_texto_grupo(self.cc_grupos[k]) for k in ks], ativo)
        g = self.cc_gr_atual()
        self.cc_g_itens.setTitle(f"Configurações — {g['nome']}" if g and cat != "sapata" else "Configurações")
        self.cc_itens.encher([(self._cc_texto_item(e), e) for e in self.cc_sel], nomes, ativo)

    # ---- aplicar -----------------------------------------------------------------------------------------------
    def cc_gr_aplicar(self) -> list[str]:
        """Grava os grupos mudados. ValueError: nada muda (a mensagem é a do grupo que falhou)."""
        from nucleo.carga_grupos_aplicar import aplicar_grupos
        self._cc_gr_salvar()
        gs = []
        for g in self.cc_grupos:
            par = self._par_cc(g)
            if g["cat"] == "sapata" and g is self.cc_gr_atual():
                g["sujo"] = g["sujo"] or bool(g["sel"])
            gs.append({**g, "par": par})
        if not any(g.get("sujo") or g.get("excluido") or g.get("renomeado") for g in gs):
            atual = self.cc_gr_atual() or {}
            if not atual.get("sel"):
                raise ValueError("Nada selecionado: clique nos " + ("nós" if CC.alvo(self.cc_tipo) == "nos"
                                                                     else "barras") + " na vista.")
            return ["Nada mudou nos grupos."]
        return aplicar_grupos(self.proj.sap, gs, self._cc_gr_padroes, "fixacao" in self._cc_gr_cats)
