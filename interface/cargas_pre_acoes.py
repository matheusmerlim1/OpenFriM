"""Janela Cargas pré-estabelecidas — contas, aplicação, favoritos e Meus itens (parte de
interface/cargas_pre_ui.DialogoCargasPre).

Aplicar: "Pelos números" grava direto (nucleo/cargas_pre_calc.aplicar: mesmas regras do painel Cargas e da carga de
área); "Clicando na vista" abre o painel Cargas (força no nó, distribuída ou concentrada na barra) já com o padrão,
a direção e o valor convertido — o usuário clica nos nós/barras, vê a prévia e dá ✓ (Ctrl+Z desfaz); em áreas abre
a Carga de área (clique nas barras que fecham o piso). O padrão novo nasce com o tipo (Dead/Live/Wind)."""
from __future__ import annotations

import json
import re

from PySide6.QtWidgets import QInputDialog, QMessageBox

from interface import cargas_pre_anim as A
from nucleo import cargas_pre as CP
from nucleo import cargas_pre_calc as C
from nucleo import idioma as I

CH_FAV, CH_MEUS = "cargas_pre/favoritos", "cargas_pre/meus"
DIR_AREA = {"Gravity": "Gravidade (−Z)", "X": "+X", "-X": "−X", "Y": "+Y", "-Y": "−Y", "Z": "+Z", "-Z": "−Z"}


def numeros(txt: str) -> list[int]:
    """"1, 4 7-10" → [1, 4, 7, 8, 9, 10]. ValueError com o pedaço que não é número."""
    out = []
    for pedaco in re.split(r"[,;\s]+", str(txt or "").strip()):
        if not pedaco:
            continue
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", pedaco)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            out.extend(range(min(a, b), max(a, b) + 1))
        elif pedaco.isdigit():
            out.append(int(pedaco))
        else:
            raise ValueError(f"\"{pedaco}\" não é número (use 1, 4, 7-10)")
    return list(dict.fromkeys(out))


class AcoesCargasPre:
    """Contas, aplicar, favoritos e Meus itens. (parte de DialogoCargasPre)."""

    # ---- configuração do usuário -------------------------------------------------------------------------------
    def _ler(self, chave: str, padrao):
        if self.cfg is None:                                # sem configuração (testes): só nesta janela
            return self.__dict__.setdefault("_memoria", {}).get(chave, padrao)
        try:
            return json.loads(str(self.cfg.value(chave, json.dumps(padrao))))
        except ValueError:
            return padrao

    def _gravar(self, chave: str, valor):
        if self.cfg is None:
            self.__dict__.setdefault("_memoria", {})[chave] = valor
        else:
            self.cfg.setValue(chave, json.dumps(valor, ensure_ascii=False))

    def favoritos(self) -> list[str]:
        return [str(x) for x in self._ler(CH_FAV, []) if isinstance(x, str)]

    def meus(self) -> list:
        return [i for i in (CP.de_dict(d) for d in self._ler(CH_MEUS, []) if isinstance(d, dict)) if i is not None]

    def alternar_favorito(self):
        i = self.item_atual()
        if i is None:
            return
        fav = self.favoritos()
        fav = [x for x in fav if x != i.id] if i.id in fav else fav + [i.id]
        self._gravar(CH_FAV, fav)
        self.preencher_arvore(animar=True)
        self.selecionar(i.id)

    def salvar_meu(self, nome: str | None = None):
        """Guarda o valor atual (e a espessura) como item do usuário. nome=None pergunta (testes passam o nome)."""
        i = self.item_atual()
        if i is None:
            return None
        if nome is None:
            nome, ok = QInputDialog.getText(self, I.t("Meus itens"), I.t("Nome do item:"), text=I.t(i.titulo))
            if not ok:
                return None
        try:
            v, un = self._base()[:2] if i.id == CP.VENTO_ITEM.id else (self.sp_valor.value(), i.unidade)
            novo = CP.meu_item(nome, v, un, self.cb_padrao.currentText() or i.padrao,
                               f"a partir de: {i.titulo} ({i.fonte()})", self.sp_esp.value() if un == "kN/m³" else 0,
                               self.cb_dir.currentData() or i.direcao)
        except ValueError as e:
            self._erro(str(e))
            return None
        lista = [d for d in self._ler(CH_MEUS, []) if isinstance(d, dict) and CP.de_dict(d) is not None
                 and CP.de_dict(d).id != novo.id]
        self._gravar(CH_MEUS, lista + [CP.para_dict(novo)])
        self.preencher_arvore(animar=True)
        self.selecionar(novo.id)
        A.toast(self, I.t(f"Salvo em Meus itens: {novo.titulo}"), self.cfg)
        return novo

    def remover_meu(self):
        i = self.item_atual()
        if i is None or i.categoria != CP.MEUS:
            return False
        lista = [d for d in self._ler(CH_MEUS, []) if isinstance(d, dict) and getattr(CP.de_dict(d), "id", None)
                 != i.id]
        self._gravar(CH_MEUS, lista)
        self._gravar(CH_FAV, [x for x in self.favoritos() if x != i.id])
        self.preencher_arvore(animar=True)
        return True

    # ---- contas ------------------------------------------------------------------------------------------------
    def _base(self):
        """(valor, unidade, memória) do item com o que está nos campos (vento: Cp × q)."""
        i = self.item_atual()
        if i is None:
            raise ValueError("escolha um item na árvore")
        if i.id == CP.VENTO_ITEM.id:
            p, memo = C.vento(self.sp_v0.value(), self.sp_s1.value(), self.cb_s3.currentData(),
                              self.cb_cat.currentData(), self.cb_classe.currentData(), self.sp_z.value(),
                              self.sp_cp.value())
            return p, "kN/m²", memo
        return C.valor_base(i, self.sp_valor.value(), self.sp_esp.value())

    def calcular(self) -> dict:
        """{"valor", "unidade", "memo", "alvo"} já no alvo escolhido. ValueError se não der."""
        v, un, memo = self._base()
        alvo = self.cb_alvo.currentData()
        q, un2, memo2 = C.converter(v, un, alvo, self.sp_larg.value(), self.sp_area.value(), self.sp_comp.value())
        convertido = memo2 != f"{C._f(v)} {un}"
        if un != self.item_atual().unidade or self.item_atual().id == CP.VENTO_ITEM.id:   # γ × e ou vento
            memo = I.t(memo) + (" → " + I.t(memo2) if convertido else "")
        else:
            memo = I.t(memo2)
        return {"valor": q, "unidade": un2, "alvo": alvo, "memo": memo}

    def atualizar(self):
        """Mostra/esconde campos pelo item e pelo alvo e refaz a memória de cálculo."""
        i = self.item_atual()
        if i is None or not hasattr(self, "form"):
            return
        vento = i.id == CP.VENTO_ITEM.id
        alvo, f = self.cb_alvo.currentData(), self.form
        try:
            un = self._base()[1]
        except ValueError:
            un = i.unidade
        self.gr_vento.setVisible(vento)
        f.setRowVisible(self.sp_valor, not vento)
        f.setRowVisible(self.sp_esp, i.unidade == "kN/m³")
        vista = self.cb_escolher.currentData() == "vista"
        f.setRowVisible(self.ed_ids, not vista)
        f.setRowVisible(self.sp_larg, alvo == "barras" and un == "kN/m²")
        f.setRowVisible(self.sp_area, alvo == "nos" and un == "kN/m²")
        f.setRowVisible(self.sp_comp, alvo == "nos" and un == "kN/m")
        try:
            r = self.calcular()
            self.lb_memo.setStyleSheet("font-weight: 600;")
            self.lb_memo.setText(I.t("Carga") + ": " + r["memo"])
            self.bt_aplicar.setEnabled(True)
        except ValueError as e:
            self.lb_memo.setStyleSheet("font-weight: 600; color: #c62828;")
            self.lb_memo.setText(I.t(str(e)))
            self.bt_aplicar.setEnabled(False)

    # ---- aplicar -----------------------------------------------------------------------------------------------
    def _erro(self, txt: str):
        if getattr(self, "erro_hook", None):
            self.erro_hook(txt)
        else:
            QMessageBox.warning(self, I.t("Cargas pré-estabelecidas"), I.t(txt))

    def _modelo(self):
        j = self.j
        if j is not None and not getattr(j, "proj", None) and hasattr(j, "novo"):
            j.novo()
        return getattr(getattr(j, "proj", None), "sap", None)

    def aplicar(self) -> bool:
        i = self.item_atual()
        try:
            r = self.calcular()
        except ValueError as e:
            self._erro(str(e))
            return False
        m = self._modelo()
        if m is None:
            self._erro("Abra ou crie um modelo antes de aplicar.")
            return False
        padrao, direcao = self.cb_padrao.currentText(), self.cb_dir.currentData()
        if self.cb_escolher.currentData() == "vista":
            return self._na_vista(i, r, padrao, direcao)
        marcou = False
        try:
            ids = numeros(self.ed_ids.text())
            if not ids and r["alvo"] == "areas":
                ids = sorted(m.areas)
            if hasattr(self.j, "marco"):
                self.j.marco()                                  # Ctrl+Z desfaz
                marcou = True
            msg = C.aplicar(m, r["alvo"], ids, r["valor"], r["unidade"], padrao, direcao, i.padrao, C.origem(i))
        except ValueError as e:
            hist = getattr(getattr(self.j, "esb", None), "historico", None)
            if hist and marcou:                                 # só o marco desta tentativa (não o do usuário)
                hist.pop()
            self._erro(str(e))
            return False
        self._depois(msg, padrao)
        return True

    def _depois(self, msg: str, padrao: str):
        """Log, tabelas/árvore e vista no padrão aplicado, com o aviso rápido."""
        j, p = self.j, C._nome(padrao)
        if hasattr(j, "log"):
            j.log(msg)
        if getattr(j, "editor", None) is not None:
            j.editor.recarregar()
        if hasattr(j, "_modelo_mudou"):
            j._modelo_mudou()
        if hasattr(j, "cb_combo") and p in getattr(j.proj.sap, "padroes", {}):
            j.cb_combo.setCurrentText(p)
            j.cb_vista.setCurrentText("Cargas")
        if hasattr(j, "desenhar"):
            j.desenhar()
        self.ultima = msg
        alvo = j if hasattr(j, "isVisible") and j.isVisible() else self
        A.toast(alvo, I.t("Carga aplicada") + ": " + I.t(msg.split(" — pré-estabelecida")[0]), self.cfg)

    def _na_vista(self, i, r, padrao: str, direcao: str) -> bool:
        """Abre o painel Cargas (barras/nós) ou a Carga de área já preenchidos; o usuário clica e dá ✓."""
        j, m = self.j, self.proj_sap()
        if r["alvo"] == "areas":
            if not hasattr(getattr(j, "esb", None), "abrir_chapa"):
                self._erro("Carga de área pela vista não disponível aqui: use \"Pelos números\".")
                return False
            C.preparar_padrao(m, padrao, i.padrao)
            j.esb.abrir_chapa(barras=[], extra={"tipo": "carga", "carga": {
                "padrao": C._nome(padrao), "dir": DIR_AREA.get(direcao, "Gravidade (−Z)"), "q": r["valor"] * 1e-3}},
                titulo="Carga de área")
            self.hide()
            return True
        if not hasattr(j, "abrir_carga_clique"):
            self._erro("Painel Cargas não disponível aqui: use \"Pelos números\".")
            return False
        tipo = "no" if r["alvo"] == "nos" else ("dist" if r["unidade"] == "kN/m" else "ponto")
        pcc = j.abrir_carga_clique(tipo)
        if pcc is None:
            return False
        p = C._nome(padrao)
        pcc.definir("padrao", p)
        pcc.definir("direcao", direcao)
        pcc.definir("valor", r["valor"])
        pcc.definir("reparte", "item")
        if tipo == "ponto":
            pcc.definir("medida", "rel")
            pcc.definir("dist", 0.5)
        self._pendente = (p, i.padrao, p not in m.padroes, C.origem(i))
        if not self._ligado_pcc:
            pcc.ok.connect(self._apos_painel)                   # depois do ✓ / Recarregar do próprio painel
            pcc.recarregar.connect(self._apos_painel)
            self._ligado_pcc = True
        if hasattr(j, "log"):
            j.log(I.t("Cargas pré-estabelecidas: clique nos nós e confirme no painel (✓)." if tipo == "no" else
                      "Cargas pré-estabelecidas: clique nas barras e confirme no painel (✓).") + " " + C.origem(i))
        self.hide()
        return True

    def proj_sap(self):
        return getattr(getattr(self.j, "proj", None), "sap", None)

    def _apos_painel(self):
        """✓ do painel Cargas: o padrão criado ali recebe o tipo (Dead/Live/Wind) e aparece o aviso."""
        if not self._pendente:
            return
        p, tipo, criado, origem = self._pendente
        m = self.proj_sap()
        if m is None or p not in m.padroes or not m.padroes[p].nos and not m.padroes[p].barras \
                and not m.padroes[p].pontos:
            return
        if criado and not getattr(m.padroes[p], "tipo", ""):
            m.padroes[p].tipo = C.TIPO_PADRAO.get(tipo, "")
        self._pendente = None
        if hasattr(self.j, "log"):
            self.j.log(f"{p}: {origem}")
        A.toast(self.j if hasattr(self.j, "isVisible") else self, I.t(f"Carga aplicada no padrão {p}"), self.cfg)
