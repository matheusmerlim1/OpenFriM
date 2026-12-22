"""Fadiga (AISC 360 Apêndice 3) e içamento (API RP 2A / DNV-ST-N001): diálogos, rodada em segundo plano e
tabelas de resultado."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from nucleo import fadiga as F
from nucleo import icamento as I
from interface.janela.icamento_vista import IcamentoVistaMixin


class FadigaIcamentoMixin(IcamentoVistaMixin):
    """Fadiga e içamento (parte de Janela)."""

    # ---- fadiga ------------------------------------------------------------------------------------------------
    def fadiga(self, escolher=None):
        """Fadiga: diálogo do espectro (blocos) e das categorias; grava no modelo e verifica em segundo plano.
        escolher(diálogo) → bool: testes (sem exec)."""
        from interface.fadiga_ui import DialogoFadiga
        if not self._pode_rodar():
            return None
        d = DialogoFadiga(self, self.proj.sap)
        ok = escolher(d) if escolher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return None
        self.proj.sap.fadiga = d.cfg
        self.modificado = True
        self._titulo()
        n = sum(x[2] for x in d.cfg["blocos"])
        self.log(f"Fadiga ({F.NORMA}): {len(d.cfg['blocos'])} bloco(s), {n:,.0f} ciclos, categoria "
                 f"{d.cfg['categoria']}…".replace(",", "."))
        self._em_segundo_plano(F.verificar, self._fadiga_ok, self.proj, d.cfg, self.cb_motor.currentData())
        return d.cfg

    def _fadiga_ok(self, res: dict):
        self.fadiga_res = res
        if not res:
            self.log("Fadiga: nenhuma barra verificada")
            return
        f, r = max(res.items(), key=lambda kv: kv[1]["razao"])
        acima = sum(x["razao"] > 1 for x in res.values())
        vida = "ilimitada" if math.isinf(r["vida"]) else f"{r['vida']:,.0f} ciclos".replace(",", ".")
        self.log(f"Fadiga: maior U = Δσ/F_SR = {r['razao']:.3f} na barra {self.proj.sap.nome_barra(f)} ({r['secao']}, "
                 f"categoria {r['cat']}, Δσ = {r['dsr']:.1f} MPa, F_SR = {r['fsr']:.1f} MPa, vida {vida}); "
                 f"{acima} barra(s) acima de 1,0")
        for a in F.avisos(res, F.config(self.proj.sap)):
            self.log("Fadiga: " + a)
        self._mostrar_tabelas_extra([F.tabela(res, self.proj.sap.nome_barra)])

    # ---- içamento ----------------------------------------------------------------------------------------------
    def icamento(self, escolher=None):
        """Içamento: num modelo comum, abre o painel com o modelo à vista (olhais por clique, prévia das lingas;
        ✓ gera a cópia pendurada no gancho e abre); num modelo de içamento, verifica (diálogo).
        escolher(diálogo) → bool: testes (sem exec)."""
        from interface.icamento_ui import DialogoIcamento
        if not self._pode_rodar():
            return None
        if I.config(self.proj.sap) is None:
            return self.abrir_icamento()
        d = DialogoIcamento(self, self.proj.sap, self._nos_escolhidos())
        ok = escolher(d) if escolher is not None else d.exec() == QDialog.Accepted
        if not ok or not d.acao:
            return None
        if d.acao == "verificar" and d.op is not None:
            return self._verificar_pacote(d.op)
        if d.acao == "verificar":
            self.log("Içamento: verificando (ICAM_GERAL, ICAM_OLHAL, ICAM_ESTATICO)…")
            self._em_segundo_plano(I.verificar, self._icamento_ok, self.proj, self.cb_motor.currentData())
            return "verificar"
        return self._gerar_icamento(d.params)

    def _nos_escolhidos(self) -> list:
        try:
            return list(dict.fromkeys(self.pm.nos_selecionados())) if self.pm.sel else []
        except AttributeError:
            return []

    def _gerar_icamento(self, prm: dict):
        from nucleo.projeto import Projeto
        if not self._descartar_ok():
            return None
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            n, r = I.montar(self.proj.sap, motor="interno", **prm)
        except (ValueError, RuntimeError, NotImplementedError) as e:
            QMessageBox.warning(self, "Içamento", str(e))
            return None
        finally:
            QApplication.restoreOverrideCursor()
        base = self.proj.arquivo
        arq = base.with_name(f"{base.stem} - içamento.$2k")
        Projeto(arq, arq.parent / f"{arq.stem} - opensees", n).salvar()
        self.abrir(str(arq))
        self.log(f"Içamento: peso {r['W'] / 1e3:.2f} kN, CG em X = {r['cg'][0]:.0f}, Y = {r['cg'][1]:.0f} mm; gancho "
                 f"{r['h'] / 1e3:.2f} m acima do olhal mais alto; {r['fatores']['texto']}")
        self.log(f"Modelo de içamento gravado em {arq.name} (o original não mudou). Verificar: botão Içamento de novo.")
        return arq

    def _icamento_ok(self, res: dict):
        self.icamento_res = res
        m = self.proj.sap
        self.log(f"Içamento: peso no gancho {res['W'] / 1e3:.2f} kN; {res['fatores']}")
        for x in res["lingas"]:
            self.log(f"  linga {m.nome_barra(x['linga'])} → olhal {m.nome_junta(x['olhal'])}: {x['angulo']:.1f}°, "
                     f"estática {x['F'] / 1e3:.2f} kN, projeto do olhal {x['F_proj'] / 1e3:.2f} kN, "
                     f"lateral {x['lateral'] / 1e3:.2f} kN")
        self._log_peso_lingas()
        for a in res["avisos"]:
            self.log("Içamento: " + a)
        if res["barras"]:
            self._verificou(res["barras"])
        self._mostrar_tabelas_extra([I.tabela(res, m)])

    def _verificar_pacote(self, op: dict):
        """Pacote DNV-ST-N001 + AISC 360-16 completo: grava as opções no modelo e roda as verificações marcadas."""
        from nucleo import icamento_criterios as IC
        IC.definir_opcoes(self.proj.sap, op)
        self.modificado = True
        self._titulo()
        self.log(f"Içamento ({IC.PACOTE}): verificando — {'; '.join(IC.VERIFICACOES[k] for k in op['verificacoes'])}…")
        self._em_segundo_plano(IC.verificar, self._icamento_pacote_ok, self.proj, op, self.cb_motor.currentData())
        return "verificar"

    def _icamento_pacote_ok(self, res: dict):
        from interface.icamento_criterios_ui import resumo, tabelas_resultado
        self.icamento_res = res
        for t in resumo(res):
            self.log(t)
        self._log_peso_lingas()
        if isinstance(res.get("barras"), dict) and res["barras"]:
            self._verificou(res["barras"])               # razão das barras na vista, como na verificação comum
        self._mostrar_tabelas_extra(tabelas_resultado(res))

    def _log_peso_lingas(self):
        """Peso das lingas do modelo de içamento (informativo: fora da análise e do peso içado — 22/dez)."""
        from nucleo.lingas import texto_peso_icamento
        t = texto_peso_icamento(self.proj.sap)
        if t:
            self.log("Içamento: " + t)

    def _mostrar_tabelas_extra(self, tabs: list):
        from interface.tabelas_ui import DialogoTabelas
        from nucleo.unidades import converter_tabela
        d = DialogoTabelas(self, [converter_tabela(t, getattr(self, "grafico", None)) for t in tabs],
                           self.proj.pasta_trabalho)
        self._dlg_tabelas = d
        d.show()
        return d

    def tabelas_fadiga_icamento(self) -> list:
        """Tabelas de fadiga e içamento já calculadas (Ctrl+T e relatório)."""
        out = []
        if getattr(self, "fadiga_res", None):
            out.append(F.tabela(self.fadiga_res, self.proj.sap.nome_barra))
        if getattr(self, "icamento_res", None):
            if "verificacoes" in self.icamento_res:      # pacote completo: uma tabela por verificação
                from interface.icamento_criterios_ui import tabelas_resultado
                out += tabelas_resultado(self.icamento_res)
            else:
                out.append(I.tabela(self.icamento_res, self.proj.sap))
        if getattr(self, "abrac_res", None):
            from nucleo import abracadeiras as AB
            out.append(AB.tabela(self.abrac_res, self.proj.sap.nome_junta))
            if self.abrac_res.get("tubos_en"):                  # tubos pela equação (9) da EN 12811-1
                from nucleo import tubos_en12811 as TE
                out.append(TE.tabela(self.abrac_res["tubos_en"], self.proj.sap.nome_barra))
        return out
