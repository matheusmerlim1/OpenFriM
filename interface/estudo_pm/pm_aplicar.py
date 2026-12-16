"""Habilitar campos e aplicar o PropertyManager no modelo (cargas, pressão, áreas, apoios, links)."""
from __future__ import annotations
import numpy as np
from nucleo import cargas_norma as CN
from nucleo import modelador as M
from nucleo.conversor_sap import DIRECOES, CargaBarra, Padrao
from interface.estudo_pm.constantes import DIRECOES_TELA, nome_sinal
from interface.estudo_pm.textos import fmt, nome_apoio, texto_nodal


class AplicarPMMixin:
    """Habilitar campos e aplicar o PropertyManager no modelo (cargas, pressão, áreas, apoios, links). (parte de PainelPM)."""

    def _habilitar(self, *_):
        self.sp_qb.setEnabled(self.ck_var.isChecked())
        self.sp_a.setEnabled(not self.ck_inteira.isChecked())
        self.sp_b.setEnabled(not self.ck_inteira.isChecked())
        total = self.rb_total.isChecked() and not self.editando
        press = self.rb_pressao.isChecked() and not self.editando and self.modo == "dist"
        self.sp_q.setSuffix(" kN/m² (pressão)" if press else " kN (total)" if total else " kN/m")
        self.ck_var.setEnabled(not (total or press))
        self.sp_area_press.setEnabled(press)
        self.rb_pressao.setVisible(self.modo == "dist")
        self.sp_area_press.setVisible(self.modo == "dist")
        self.lb_pressao.setVisible(press)
        if press:
            F = self.sp_q.value() * self.sp_area_press.value()
            n = len([e for e in self.sel if not isinstance(e, tuple)])
            self.lb_pressao.setText(f"F = p·A = {fmt(self.sp_q.value())} × {fmt(self.sp_area_press.value())} = "
                                    f"<b>{fmt(F)} kN</b>" + (f"; {fmt(F / n)} kN em cada uma das {n} barra(s)" if n
                                                             else ""))
        for s in self.sp_F:
            s.setSuffix(" kN (total)" if total else " kN")

    # ---- aplicar ---------------------------------------------------------------------------------------------
    def aplicar(self) -> str:
        """Grava no modelo o que está no painel. Devolve a mensagem para o log; ValueError se faltar algo."""
        m = self.m
        if not self.sel:
            raise ValueError("Nada selecionado: clique nos " + ("nós" if self.alvo == "nos" else "barras") +
                             " na vista 3D.")
        if self.modo == "material":
            return self.aplicar_material()
        if self.modo == "link" and self.cinta_dados():
            return self.aplicar_cinta(m)
        if self.modo == "link":
            gdl = self.gdl_link()
            if not any(gdl):
                raise ValueError("Marque pelo menos um grau de liberdade preso.")
            if self.editando and len(self.sel) != 2:
                raise ValueError("Um link liga exatamente dois nós.")
            prop = M.prop_link_para(m, gdl)
            if self.editando:
                M.remover_link(m, self.editando[1])
            ks = M.ligar_nos(m, self.sel, prop, "pares" if self.editando or self.rb_pares.isChecked() else "ao primeiro")
            return f"Link {M.tipo_link(gdl)} ({prop}): {len(ks)} — " + ", ".join(
                f"nós {m.links[k]['i']}–{m.links[k]['j']}" for k in ks)
        if self.modo == "area":
            from nucleo import areas as AR
            cs, av = self.contornos_area()
            if not cs:
                raise ValueError("As barras escolhidas ainda não fecham um contorno. " + " ".join(av))
            nm = self.cb_area_sec.currentData()
            if not nm:
                tipo = self.cb_area_tipo.currentData()
                k = 1
                while f"{tipo.upper()}{k}" in m.secoes_area:
                    k += 1
                nm = f"{tipo.upper()}{k}"
                M.definir_secao_area(m, nm, tipo, M.material_padrao(m) if tipo in AR.COM_RIGIDEZ else "",
                                     self.sp_area_t.value() if tipo in AR.COM_RIGIDEZ else 0.0)
            ja = {tuple(sorted(a["nos"])) for a in m.areas.values()}
            novas = [M.adicionar_area(m, c, nm) for c in cs if tuple(sorted(c)) not in ja]
            if not novas:
                raise ValueError("Esses contornos já têm área.")
            msg = f"Área(s) {', '.join(map(str, novas))} com a seção {nm}"
            if self.ck_area_carga.isChecked():
                p = self.cb_padrao.currentText().strip().replace(" ", "_")
                if not p:
                    raise ValueError("Escolha ou digite o padrão da carga de área.")
                if p not in m.padroes:
                    m.padroes[p] = Padrao(p)
                for k in novas:
                    M.carga_area(m, p, k, self.cb_area_dir.currentText(), self.sp_area_q.value() * 1e-3)
                msg += f"; carga {fmt(self.sp_area_q.value())} kN/m² ({self.cb_area_dir.currentText()}) em {p}"
            return msg + ("" if not av else " — ignorado: " + "; ".join(av))
        if self.modo == "fixacao":
            r = tuple(ck.isChecked() for ck in self.ck_gdl)
            if self.editando and self.editando[1] not in self.sel:
                M.definir_apoio(m, self.editando[1], M.APOIOS["Livre"])
            nos = self.nos_selecionados()
            mu = self.sp_mu.value() if self.ck_atrito.isChecked() and any(r) else None
            for j in nos:
                M.definir_apoio(m, j, r)
                if any(r):
                    M.definir_atrito(m, j, mu)
            r = m.restricoes.get(nos[0], r) if nos else r
            linhas = [e[1] for e in self.sel if isinstance(e, tuple)]
            return (f"Fixação {nome_apoio(r, mu)} em {len(nos)} nó(s): {', '.join(map(str, nos))}"
                    + (f" (linhas das barras {', '.join(map(str, linhas))})" if linhas else ""))
        p = self.cb_padrao.currentText().strip()
        if not p:
            raise ValueError("Escolha ou digite o padrão de carga.")
        novo = p not in m.padroes
        if novo:
            p = p.replace(" ", "_")
            m.padroes[p] = Padrao(p)
        if self.editando:                               # editar = tira a antiga e grava a nova (pode trocar padrão)
            tipo, pe, k = self.editando
            if tipo == "nodal":
                del m.padroes[pe].nos[k]
            else:
                velha = m.padroes[pe].barras.pop(k)
                for t in velha.trechos[1:]:             # os outros trechos da mesma carga ficam como estavam
                    m.padroes[pe].barras.append(CargaBarra(velha.barra, velha.direcao, [t]))
        n = len(self.sel)
        if self.g_norma.isChecked() and not self.editando:
            c = self.carga_norma()
            if c is None:
                raise ValueError("Escolha a carga da norma.")
            d = DIRECOES_TELA[self.cb_cn_dir.currentText()]
            if self.modo == "nodal":
                P = CN.pontual_fixa(c) * 1e3
                nome, sinal = nome_sinal(d)
                F = np.r_[np.asarray(DIRECOES[nome], float) * P * sinal, np.zeros(3)]
                for j in self.sel:
                    M.carga_nodal(m, p, j, F)
                return (f"{p}: {c.norma} {c.item} — {c.titulo}: {P / 1e3:.3f} kN ({self.cb_cn_dir.currentText()}) "
                        f"em {n} nó(s)").replace(".", ",")
            memos = CN.aplicar(m, p, list(self.sel), c, self.parametros_norma(), d)
            return f"{p}: {c.norma} {c.item} — {c.titulo} ({self.cb_cn_dir.currentText()}). " + "; ".join(memos)
        if self.modo == "nodal":
            div = n if self.rb_total.isChecked() and not self.editando else 1
            F = np.r_[[s.value() * 1e3 / div for s in self.sp_F], [s.value() * 1e6 / div for s in self.sp_M]]
            if not np.any(F):
                raise ValueError("Todos os componentes são zero.")
            for j in self.sel:
                M.carga_nodal(m, p, j, F)
            return f"{p}: força/momento em {n} nó(s) — {texto_nodal('', F)[4:]}"
        d, sinal = nome_sinal(DIRECOES_TELA[self.cb_dir.currentText()])     # −X/−Y/−Z: valor negativo
        qa = self.sp_q.value()
        if self.rb_pressao.isChecked() and not self.editando:     # pressão × área, igual para cada barra
            F = qa * self.sp_area_press.value()                     # kN
            if F == 0:
                raise ValueError("Pressão ou área zero.")
            for f in self.sel:
                qf = F / n * 1e3 / self._comprimento(f)            # kN ÷ mm × 1000 = kN/m
                M.carga_distribuida(m, p, f, d, sinal * qf, sinal * qf)
            return (f"{p}: pressão {fmt(qa)} kN/m² × {fmt(self.sp_area_press.value())} m² = {fmt(F)} kN "
                    f"({self.cb_dir.currentText()}), {fmt(F / n)} kN em cada uma das {n} barra(s)"
                    + (" — padrão novo" if novo else ""))
        if self.rb_total.isChecked() and not self.editando:
            Ltot = sum(self._comprimento(f) for f in self.sel)
            qa = qa * 1e3 / Ltot                         # kN ÷ mm → kN/mm → ×1000 = kN/m
            qb = qa
        else:
            qb = self.sp_qb.value() if self.ck_var.isChecked() else qa
        if qa == 0 and qb == 0:
            raise ValueError("Valor zero.")
        for f in self.sel:
            if self.ck_inteira.isChecked():
                M.carga_distribuida(m, p, f, d, sinal * qa, sinal * qb)
            else:
                M.carga_distribuida(m, p, f, d, sinal * qa, sinal * qb, self.sp_a.value(), self.sp_b.value())
        return (f"{p}: {fmt(qa)}" + (f" a {fmt(qb)}" if qb != qa else "") +
                f" kN/m ({self.cb_dir.currentText()}) em {n} barra(s)" + (" — padrão novo" if novo else ""))
