"""Abas do diálogo do Relatório (21/dez, "uma aba para o usuário personalizar o relatório"): cada função monta uma
aba e guarda os controles no diálogo (dlg.<nome>). Os valores iniciais vêm de `dados` (padrão = memória aprovada)."""
from __future__ import annotations

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDateEdit, QDoubleSpinBox, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QRadioButton,
                               QSpinBox, QVBoxLayout, QWidget)

from interface.esboco.paineis import combo
from nucleo.memoria_calculo import opcoes as OP
from nucleo.memoria_mc import PADRAO_DADOS

# identificação pedida ao usuário (10/dez): vai na capa do Word, no 1º slide do PowerPoint e no topo do SMath
CAMPOS_ID = [("titulo", "Título do relatório"), ("elaborado", "Autor"), ("verificado", "Verificador"),
             ("aprovado", "Aprovador")]
CAMPOS_CAPA = [("numero", "Nº do documento"), ("cliente", "Cliente"), ("projeto", "Projeto"), ("revisao", "Revisão"),
               ("registro", "Registro profissional"), ("art", "ART nº"),
               ("responsavel", "Engenheiro responsável"), ("conselho", "Conselho (ex.: CREA-UF)")]
# com engenheiro responsável informado, autor/verificador/aprovador deixam de ser obrigatórios (capa de 23/dez)
OPCIONAIS_COM_RESPONSAVEL = ("elaborado", "verificado", "aprovado")


def spin(lo, hi, v, dec=2, passo=0.05, sufixo="", prefixo="") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSingleStep(passo)
    s.setSuffix(sufixo)
    s.setPrefix(prefixo)
    s.setValue(float(v))
    return s


def grade(caixas: dict, colunas: int) -> QGridLayout:
    g = QGridLayout()
    for i, c in enumerate(caixas.values()):
        g.addWidget(c, i // colunas, i % colunas)
    return g


def botoes(cb_todos, cb_nenhum, extra=None) -> QHBoxLayout:
    h = QHBoxLayout()
    for t, f in (("Todos", cb_todos), ("Nenhum", cb_nenhum), *([extra] if extra else [])):
        b = QPushButton(t)
        b.clicked.connect(lambda *_, f=f: f())
        h.addWidget(b)
    h.addStretch(1)
    return h


def aba_identificacao(dlg, dados: dict) -> QWidget:
    w = QWidget()
    v = QVBoxLayout(w)
    gi = QGroupBox("Identificação do relatório (obrigatória — Word, PowerPoint e SMath)")
    fi = QGridLayout(gi)                       # r50: título na linha toda, os outros 2 por linha (5 linhas empilhadas:
    for i, (k, t) in enumerate(CAMPOS_ID):     # a janela passava de 720 px de altura e o Gerar ficava fora da tela)
        dlg.ed[k] = QLineEdit(str(dados.get(k, "")) if k != "titulo" or dados.get(k) != PADRAO_DADOS["titulo"]
                              else "")
        dlg.ed[k].setPlaceholderText({"titulo": "ex.: Memória de cálculo — plataforma de acesso"}.get(k, "nome"))
        lin, col = (0, 0) if i == 0 else ((i + 1) // 2, 2 * ((i + 1) % 2))
        fi.addWidget(QLabel(t + " *:"), lin, col)
        fi.addWidget(dlg.ed[k], lin, col + 1, 1, 3 if i == 0 else 1)
    dlg.dt_data = QDateEdit()
    dlg.dt_data.setCalendarPopup(True)
    dlg.dt_data.setDisplayFormat("dd/MM/yyyy")
    d0 = QDate.fromString(str(dados.get("data", "")), "dd/MM/yyyy")
    dlg.dt_data.setDate(d0 if d0.isValid() and dados.get("data") else QDate.currentDate())
    fi.addWidget(QLabel("Data de emissão *:"), 2, 2)
    fi.addWidget(dlg.dt_data, 2, 3)
    v.addWidget(gi)
    dlg.gb_mc = QGroupBox("Memória de cálculo (Word) — demais dados da capa")
    fm = QGridLayout(dlg.gb_mc)
    for i, (k, t) in enumerate(CAMPOS_CAPA):
        dlg.ed[k] = QLineEdit(str(dados.get(k, "")))
        fm.addWidget(QLabel(t + ":"), i // 2, 2 * (i % 2))
        fm.addWidget(dlg.ed[k], i // 2, 2 * (i % 2) + 1)
    lin = (len(CAMPOS_CAPA) + 1) // 2
    dlg.ck_titulo_cab = QCheckBox("Título do relatório também no cabeçalho de cada folha")
    dlg.ck_titulo_cab.setChecked(bool(dados.get("titulo_cabecalho", True)))
    fm.addWidget(dlg.ck_titulo_cab, lin, 0, 1, 4)
    dlg.ed_docs = QPlainTextEdit(str(dados.get("documentos", "")))
    dlg.ed_docs.setPlaceholderText("Documentos de referência (um por linha): desenhos, especificações…")
    dlg.ed_docs.setFixedHeight(60)
    fm.addWidget(QLabel("Documentos:"), lin + 1, 0)
    fm.addWidget(dlg.ed_docs, lin + 1, 1, 1, 3)
    dlg.ed_intro = QPlainTextEdit(str(dados.get("introducao", "")))
    dlg.ed_intro.setPlaceholderText("Objetivo da memória (vazio = texto automático)")
    dlg.ed_intro.setFixedHeight(50)
    fm.addWidget(QLabel("Introdução:"), lin + 2, 0)
    fm.addWidget(dlg.ed_intro, lin + 2, 1, 1, 3)
    v.addWidget(dlg.gb_mc)
    v.addStretch(1)
    return w


def aba_secoes(dlg, dados: dict) -> QWidget:
    """Índices (sumário, listas, símbolos), seções da memória e o detalhe das propriedades das seções."""
    w = QWidget()
    v = QVBoxLayout(w)
    off = set(dados.get("secoes_off") or ())
    gi = QGroupBox("Índices no início (Word)")
    dlg.ck_ind = {k: QCheckBox(t) for k, t in OP.INDICES.items()}
    dlg.ck_simbolos = QCheckBox("Lista de símbolos")
    dlg.ck_simbolos.setToolTip("Tabela com todas as variáveis das equações no início; as equações deixam de "
                               "repetir a legenda \"onde:\"")
    for k, c in dlg.ck_ind.items():
        c.setChecked(k not in off)
    dlg.ck_simbolos.setChecked(bool(dados.get("lista_simbolos")))
    gi.setLayout(grade({**dlg.ck_ind, "simbolos": dlg.ck_simbolos}, 4))
    v.addWidget(gi)
    gs = QGroupBox("Seções da memória (Word) — as de resultado ficam na aba Conteúdo")
    vs = QVBoxLayout(gs)
    dlg.ck_sec = {k: QCheckBox(t) for k, (t, _) in OP.SECOES.items()}
    for k, c in dlg.ck_sec.items():
        c.setChecked(k not in off)
    vs.addLayout(grade(dlg.ck_sec, 2))
    vs.addLayout(botoes(lambda: dlg.marcar_secoes(True), lambda: dlg.marcar_secoes(False)))
    v.addWidget(gs)
    h = QHBoxLayout()
    h.addWidget(QLabel("Propriedades das seções:"))
    dlg.cb_det_sec = combo(OP.DETALHE_SECOES, OP.valor(dados, "detalhe_secoes"))
    h.addWidget(dlg.cb_det_sec, 1)
    v.addLayout(h)
    v.addStretch(1)
    return w


def aba_verificacao(dlg, dados: dict, verificacoes: list[str], normas_modelo: list[str]) -> QWidget:
    """Verificações que entram, normas das barras, nível de detalhe, passo a passo e critério de flecha."""
    from nucleo.memoria_calculo import flecha_els as FE, flecha_secao as FS
    from nucleo.normas import NORMAS
    from nucleo.passo_a_passo import PASSO_MODOS
    w = QWidget()
    v = QVBoxLayout(w)
    gn = QGroupBox("Normas da verificação das barras (cada uma marcada é verificada e mostrada no relatório)")
    vn = QVBoxLayout(gn)
    dlg.ck_norma = {n: QCheckBox(n) for n in NORMAS}
    for n, c in dlg.ck_norma.items():
        c.setToolTip(NORMAS[n].get("titulo", n))
        c.setChecked(n in normas_modelo)
    vn.addLayout(grade(dlg.ck_norma, 4))
    dlg.normas_modelo = list(normas_modelo)
    v.addWidget(gn)
    gv = QGroupBox("Verificações que entram (as que o modelo tem)")
    vv = QVBoxLayout(gv)
    off = set(dados.get("verificacoes_off") or ())
    dlg.ck_verif = {k: QCheckBox(OP.VERIFICACOES[k]) for k in verificacoes if k in OP.VERIFICACOES}
    for k, c in dlg.ck_verif.items():
        c.setChecked(k not in off)
    vv.addLayout(grade(dlg.ck_verif, 3))
    vv.addLayout(botoes(lambda: dlg.marcar_verif(True), lambda: dlg.marcar_verif(False)))
    v.addWidget(gv)
    f = QFormLayout()
    dlg.cb_nivel = combo(OP.NIVEIS, OP.valor(dados, "nivel"))
    f.addRow("Nível de detalhe:", dlg.cb_nivel)
    dlg.cb_passo = combo(PASSO_MODOS, dados.get("passo", "pior"))
    dlg.cb_passo.setToolTip("Pior caso: uma barra por seção (a de maior razão). Cada elemento: o relatório de "
                            "todas as barras verificadas, como o relatório por elemento do SAP2000.")
    f.addRow("Passo a passo da verificação:", dlg.cb_passo)
    dlg.sp_passo_min = spin(0.0, 2.0, OP.valor(dados, "passo_min"))
    dlg.sp_passo_min.setSpecialValueText("todas as barras")
    dlg.sp_passo_min.setToolTip("Passo a passo só das barras com razão maior ou igual a este valor (0 = todas)")
    f.addRow("Passo a passo só com razão ≥:", dlg.sp_passo_min)
    v.addLayout(f)
    dlg.ck_verificar = QCheckBox("Verificar as barras pela norma do modelo, se ainda não verificou (passo a "
                                 "passo no Word, no PowerPoint e no SMath)")
    dlg.ck_verificar.setChecked(bool(dados.get("verificar", True)))
    v.addWidget(dlg.ck_verificar)
    gf = QGroupBox("Flechas (estado-limite de serviço)")
    ff = QFormLayout(gf)
    dlg.cb_crit = combo(FS.CRITERIOS, FS.criterio(dados))
    ff.addRow("Critério de flecha:", dlg.cb_crit)
    dlg.cb_viga = QComboBox()
    for k, (t, d, g) in FE.TABELA_C1.items():
        if g == "L":
            dlg.cb_viga.addItem(f"{t} — L/{d}", k)
    k0 = (dados.get("tipo_flecha") or {}).get("viga") or FE.AUTO["viga"]
    dlg.cb_viga.setCurrentIndex(max(dlg.cb_viga.findData(k0), 0))
    ff.addRow("Vigas (Anexo C):", dlg.cb_viga)
    dlg.sp_flecha = spin(50, 2000, float(dados.get("limite_flecha") or 360), 0, 10, prefixo="L / ")
    ff.addRow("Flecha admissível (por barra):", dlg.sp_flecha)
    v.addWidget(gf)
    v.addStretch(1)
    return w


def aba_figuras(dlg, dados: dict, lista_vistas) -> QWidget:
    w = QWidget()
    v = QVBoxLayout(w)
    v.addWidget(QLabel("Imagens (Word e PowerPoint), uma por combinação:"))
    dlg.lst_vistas = lista_vistas
    v.addWidget(lista_vistas, 1)
    f = QFormLayout()
    dlg.cb_tam_fig = combo(OP.TAMANHOS_FIG, float(OP.valor(dados, "largura_fig")))
    f.addRow("Tamanho das figuras (Word):", dlg.cb_tam_fig)
    dlg.sp_razao = spin(0.0, 2.0, float(dados.get("razao_rotulo") or 0.80))
    dlg.sp_razao.setToolTip("Na figura da razão, número e razão só das barras acima deste valor")
    f.addRow("Rotular razão acima de:", dlg.sp_razao)
    v.addLayout(f)
    dlg.ck_deformada = QCheckBox("Resultados na geometria deformada (escala da tela) — desmarcado: indeformada, "
                                 "só as cores")
    dlg.ck_deformada.setChecked(bool(OP.valor(dados, "deformada_fig")))
    v.addWidget(dlg.ck_deformada)
    return w


def aba_formatacao(dlg, dados: dict) -> QWidget:
    """ABNT (a formatação da memória aprovada) ou personalizada; página, logotipo e tabelas."""
    w = QWidget()
    v = QVBoxLayout(w)
    gt = QGroupBox("Texto")
    vt = QVBoxLayout(gt)
    h = QHBoxLayout()
    dlg.rb_abnt = QRadioButton("Padrão ABNT (Arial 10, justificado, espaço simples, margens 2,5/2,0 cm)")
    dlg.rb_pers = QRadioButton("Personalizado")
    dlg.grp_fmt = QButtonGroup(w)
    for rb in (dlg.rb_abnt, dlg.rb_pers):
        dlg.grp_fmt.addButton(rb)
        h.addWidget(rb)
    h.addStretch(1)
    vt.addLayout(h)
    pers = OP.valor(dados, "formatacao") == "personalizado"
    (dlg.rb_pers if pers else dlg.rb_abnt).setChecked(True)
    g = QGridLayout()
    dlg.cb_fonte = QComboBox()
    dlg.cb_fonte.setEditable(True)
    dlg.cb_fonte.addItems(list(OP.FONTES))
    dlg.sp_fonte = spin(7, 16, 10, 1, 0.5, " pt")
    dlg.cb_alin = combo(OP.ALINHAMENTOS, "justificado")
    dlg.cb_esp = combo(OP.ESPACAMENTOS, 1.0)
    dlg.sp_marg = [spin(0.5, 5.0, x, 1, 0.1, " cm") for x in OP.ABNT["margens"]]
    for i, (t, wd) in enumerate((("Fonte:", dlg.cb_fonte), ("Tamanho:", dlg.sp_fonte), ("Alinhamento:", dlg.cb_alin),
                                 ("Espaçamento:", dlg.cb_esp))):
        g.addWidget(QLabel(t), i // 2, 2 * (i % 2))
        g.addWidget(wd, i // 2, 2 * (i % 2) + 1)
    for i, (t, sp) in enumerate(zip(("Margem esquerda:", "Margem direita:", "Margem superior:", "Margem inferior:"),
                                    dlg.sp_marg)):
        g.addWidget(QLabel(t), 2 + i // 2, 2 * (i % 2))
        g.addWidget(sp, 2 + i // 2, 2 * (i % 2) + 1)
    vt.addLayout(g)
    dlg._fmt_pers = {k: dados.get(k) for k in OP.ABNT if pers and dados.get(k) is not None}
    v.addWidget(gt)
    gp = QGroupBox("Página e tabelas")
    gp_l = QGridLayout(gp)
    dlg.cb_papel = combo({k: k for k in OP.PAPEIS}, OP.valor(dados, "papel"))
    dlg.cb_orient = combo(OP.ORIENTACOES, OP.valor(dados, "orientacao"))
    dlg.ed_logo = QLineEdit(str(OP.valor(dados, "logo") or ""))
    dlg.ed_logo.setPlaceholderText("opcional: imagem no cabeçalho de cada página")
    bl = QPushButton("…")
    bl.clicked.connect(dlg.escolher_logo)
    dlg.ck_dividir = QCheckBox("Tabelas longas e estreitas em duas colunas lado a lado")
    dlg.ck_dividir.setChecked(bool(OP.valor(dados, "dividir_tabelas")))
    dlg.sp_max_lin = QSpinBox()
    dlg.sp_max_lin.setRange(0, 10000)
    dlg.sp_max_lin.setSpecialValueText("todas")
    dlg.sp_max_lin.setValue(int(OP.valor(dados, "max_linhas") or 0))
    gp_l.addWidget(QLabel("Papel:"), 0, 0)
    gp_l.addWidget(dlg.cb_papel, 0, 1)
    gp_l.addWidget(QLabel("Orientação:"), 0, 2)
    gp_l.addWidget(dlg.cb_orient, 0, 3)
    gp_l.addWidget(QLabel("Logotipo:"), 1, 0)
    hl = QHBoxLayout()
    hl.addWidget(dlg.ed_logo, 1)
    hl.addWidget(bl)
    gp_l.addLayout(hl, 1, 1, 1, 3)
    gp_l.addWidget(dlg.ck_dividir, 2, 0, 1, 4)
    gp_l.addWidget(QLabel("Máximo de linhas por tabela:"), 3, 0, 1, 2)
    gp_l.addWidget(dlg.sp_max_lin, 3, 2)
    v.addWidget(gp)
    v.addStretch(1)
    dlg.rb_abnt.toggled.connect(lambda _: dlg.formatacao_mudou())
    return w
