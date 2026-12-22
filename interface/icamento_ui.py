"""Diálogo do içamento: gerar o modelo de içamento (olhais, gancho, lingas, fatores da norma) ou, num modelo de
içamento, verificar. Na janela o botão Içamento abre o painel (interface/icamento_painel) num modelo comum; este
diálogo fica para verificar o modelo de içamento. As lingas usam os mesmos campos do painel (GrupoLinga: tipo,
Ø/largura, WLL, MBL, EA e peso por metro — 22/dez; antes só o diâmetro, sempre cabo de aço)."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout)

from interface.icamento_criterios_ui import GrupoCriterios, abrir_referencia, eh_pacote, normas
from interface.lingas_ui import GrupoLinga
from nucleo import icamento as I
from nucleo import icamento_criterios as IC


def _spin(v, a, b, casas=2, suf=""):
    s = QDoubleSpinBox(decimals=casas, minimum=a, maximum=b, value=v)
    if suf:
        s.setSuffix(suf)
    return s


class DialogoIcamento(QDialog):
    """acao = "gerar" (self.params para icamento.montar) ou "verificar"."""

    def __init__(self, pai, m, nos=None):
        super().__init__(pai)
        self.m, self.acao, self.params, self.op, self.criterios = m, None, {}, None, None
        self.setWindowTitle("Içamento")
        self.resize(640, 720)
        v = QVBoxLayout(self)
        self.lb_erro = QLabel(styleSheet="color:#c62828", wordWrap=True)
        cfg = I.config(m)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.rejected.connect(self.reject)
        if cfg and eh_pacote(cfg["norma"]):
            self._verificar_pacote(v, bb, cfg)
            return
        if cfg:
            J = m.nome_junta
            v.addWidget(QLabel(
                f"<b>Modelo de içamento</b> — {cfg['norma']}<br>{cfg['fatores']}<br>"
                f"Olhais: {', '.join(J(j) for j in cfg['olhais'])}; gancho: nó {J(cfg['gancho'])}; "
                f"{len(cfg['lingas'])} lingas.<br><br>Verificar: barras pela norma do modelo, com ICAM_OLHAL nas que "
                "chegam aos olhais e ICAM_GERAL nas demais; forças nas lingas e nos olhais (estática, de projeto e "
                "lateral).", wordWrap=True))
            bb.button(QDialogButtonBox.Ok).setText("Verificar içamento")
            bb.accepted.connect(lambda: self._fim("verificar"))
            v.addStretch()
            v.addWidget(bb)
            return
        v.addWidget(QLabel(
            "Gera uma <b>cópia</b> do modelo pendurada no gancho (o original não muda): peso e CG pelos padrões "
            "escolhidos, gancho na vertical do CG, uma linga por olhal, combinações ICAM_ESTATICO / ICAM_GERAL / "
            "ICAM_OLHAL com os fatores da norma.", wordWrap=True))
        f = QFormLayout()
        self.ed_olhais = QLineEdit("; ".join(m.nome_junta(j) for j in (nos or I.olhais_sugeridos(m))))
        self.ed_olhais.setToolTip("Nós onde ficam os olhais (rótulos dos nós, separados por ;)")
        f.addRow("Olhais (nós):", self.ed_olhais)
        g = QGroupBox("Peso içado (padrões de carga)")
        gh = QHBoxLayout(g)
        self.ck_pad = {}
        peso = set(I.padroes_peso(m))
        for p in m.padroes:
            ck = QCheckBox(p, checked=p in peso)
            self.ck_pad[p] = ck
            gh.addWidget(ck)
        gh.addStretch()
        f.addRow(g)
        self.cb_norma = QComboBox()
        self.cb_norma.addItems(normas())
        f.addRow("Fatores:", self.cb_norma)
        self.cb_local = QComboBox()
        self.cb_local.addItems(I.LOCAIS)
        self.cb_local.setCurrentText("Offshore")
        f.addRow("Local (DAF, Tab. 16-1):", self.cb_local)
        self.cb_skl = QComboBox()
        for t, x in I.SKL.items():
            self.cb_skl.addItem(t, x)
        f.addRow("SKL (DNV 16.2.6):", self.cb_skl)
        h = QHBoxLayout()
        self.sp_man = [_spin(2.0, 1, 5), _spin(1.35, 1, 5), _spin(2.0, 1, 5)]
        for t, s in zip(("barras do olhal", "demais", "olhal"), self.sp_man):
            h.addWidget(QLabel(t))
            h.addWidget(s)
        f.addRow("Fatores manuais:", h)
        self.sp_cont = _spin(1.0, 1.0, 1.5, 2)
        self.sp_cont.setToolTip("Contingência de peso (objeto não pesado): multiplica o peso em todas as combinações")
        f.addRow("Contingência de peso:", self.sp_cont)
        self.sp_h = _spin(0.0, 0.0, 200.0, 2, " m")
        self.sp_h.setSpecialValueText("automática (linga mais aberta a 60°)")
        f.addRow("Gancho acima do olhal mais alto:", self.sp_h)
        self.linga = GrupoLinga()                 # os mesmos campos do painel do içamento
        self.sp_d = self.linga.sp_d
        f.addRow(self.linga)
        self.sp_lat = _spin(5.0, 0.0, 20.0, 1, " %")
        self.sp_lat.setToolTip("API RP 2A 5.4.2.1: força lateral no olhal = 5 % da carga estática da linga")
        f.addRow("Força lateral no olhal:", self.sp_lat)
        v.addLayout(f)
        v.addWidget(self.lb_erro)
        bb.button(QDialogButtonBox.Ok).setText("Gerar modelo de içamento")
        bb.accepted.connect(lambda: self._fim("gerar"))
        v.addWidget(bb)
        self.cb_norma.currentTextChanged.connect(self._habilitar)
        self._habilitar()

    def _verificar_pacote(self, v, bb, cfg):
        """Modelo de içamento do pacote completo: escolher as verificações (uma, várias ou todas) e os parâmetros."""
        J = self.m.nome_junta
        self.resize(640, 760)
        v.addWidget(QLabel(
            f"<b>Modelo de içamento</b> — {cfg['norma']}<br>{cfg['fatores']}<br>Olhais: "
            f"{', '.join(J(j) for j in cfg['olhais'])}; gancho: nó {J(cfg['gancho'])}; {len(cfg['lingas'])} lingas."
            "<br>Marque as verificações a rodar (cada uma separada ou várias juntas).", wordWrap=True))
        self.criterios = GrupoCriterios(IC.opcoes(self.m), [J(j) for j in cfg["olhais"]])
        pai = self.parent()
        self.criterios.referencia.connect(
            lambda: abrir_referencia(self, lambda: (getattr(pai, "proj", None), getattr(pai, "aisc", None))))
        from interface.esboco.paineis import rolagem
        v.addWidget(rolagem(self.criterios), 1)
        v.addWidget(self.lb_erro)
        bb.button(QDialogButtonBox.Ok).setText("Verificar içamento")
        bb.accepted.connect(lambda: self._fim("verificar"))
        v.addWidget(bb)

    def _habilitar(self):
        n = self.cb_norma.currentText()
        self.cb_local.setEnabled(n.startswith("DNV"))
        self.cb_skl.setEnabled(n.startswith("DNV"))
        for s in self.sp_man:
            s.setEnabled(n == "Manual")

    def ler(self) -> dict:
        nomes = {self.m.nome_junta(j): j for j in self.m.juntas}
        olhais = []
        for t in self.ed_olhais.text().replace(",", ";").split(";"):
            if not t.strip():
                continue
            if t.strip() not in nomes:
                raise ValueError(f"nó '{t.strip()}' não existe")
            olhais.append(nomes[t.strip()])
        if len(set(olhais)) < 2:
            raise ValueError("escolha ao menos 2 olhais diferentes")
        pads = [p for p, ck in self.ck_pad.items() if ck.isChecked()]
        if not pads:
            raise ValueError("marque os padrões que formam o peso içado")
        return dict(olhais=list(dict.fromkeys(olhais)), padroes=pads, norma=self.cb_norma.currentText(),
                    altura=self.sp_h.value() * 1000, local=self.cb_local.currentText(), skl=self.cb_skl.currentData(),
                    contingencia=self.sp_cont.value(), diametro=self.sp_d.value(), lateral=self.sp_lat.value() / 100,
                    manual=tuple(s.value() for s in self.sp_man), linga=self.linga.dados())

    def _fim(self, acao: str):
        if acao == "gerar":
            try:
                self.params = self.ler()
            except ValueError as e:
                self.lb_erro.setText(str(e))
                return
        if self.criterios is not None:
            self.op = self.criterios.opcoes()
            if not self.op["verificacoes"]:
                self.lb_erro.setText("marque ao menos uma verificação")
                return
        self.acao = acao
        self.accept()
