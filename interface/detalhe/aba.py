"""Aba "9 Detalhamento" do CommandManager (depois da 8 Referência): as folhas de desenho do modelo aberto, como o
desenho do SOLIDWORKS. Ao abrir a aba, a área central troca a vista 3D pelo editor das folhas (interface/detalhe/
editor); ao sair, volta a vista 3D. Mesma lógica das outras abas, grupos separados por traço, da esquerda para a
direita:
    Folha     — Folha de conjunto (gera/atualiza do modelo), Gerar automático, Nova folha ▾ (em branco, prancha
                geral), Tamanho da folha ▾, Modelo de folha ▾ (padrão, abrir .json/.dxf/.slddrt/.drwdot, salvar)
    Vistas    — Inserir vista ▾ (paleta), Vista projetada, Ocultar barras, Cores por perfil, Rótulos das barras
    Anotação  — Cota inteligente ▾ (angular, cadeia, linha de base), Balão, Nota ▾ (notas gerais), Chamada de
                detalhe, Vista em corte, Símbolo de solda, Nota com chamada ▾ (vermelha), Detalhes de ligação
    Editar    — Desfazer/Refazer na folha (Ctrl+Z/Ctrl+Y na folha), Apagar da folha, Mostrar ocultos
    Exportar  — Exportar PDF, Exportar DXF"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox

from interface.detalhe import acoes
from nucleo import idioma as I
from nucleo.detalhe import formatos as F

TITULO = "9 Detalhamento"
DICA_ABA = ("Detalhamento: folhas de desenho do modelo (isométrica com a lista de corte e balões; vistas frontal, "
            "superior e lateral com as cotas), editáveis como no SOLIDWORKS; exporta PDF e DXF")
GRUPOS = {
    "Folha": ("Folha de conjunto", "Gerar automático", "Nova folha", "Tamanho da folha", "Modelo de folha"),
    "Vistas": ("Inserir vista", "Vista projetada", "Ocultar barras", "Cores por perfil", "Rótulos das barras",
               "Comprimento no eixo", "Linhas ocultas"),
    "Anotação": ("Cota inteligente", "Balão", "Nota", "Chamada de detalhe", "Vista em corte",
                  "Símbolo de solda", "Nota com chamada", "Detalhes de ligação"),
    "Editar": ("Desfazer na folha", "Refazer na folha", "Apagar da folha", "Mostrar ocultos"),
    "Exportar": ("Exportar PDF", "Exportar DXF"),
}


def editor(j):
    """Editor das folhas (criado na 1ª vez, no lugar da vista 3D)."""
    ed = getattr(j, "det_editor", None)
    if ed is None:
        from interface.detalhe.editor import EditorDetalhe
        from interface.detalhe.ferramentas import Ferramentas
        ed = j.det_editor = EditorDetalhe()
        Ferramentas(ed)
        ed.hide()
        j._grade_centro.addWidget(ed, 0, 1)
        ed.mudou.connect(lambda: (setattr(j, "modificado", True), j._titulo()))
    return ed


def entrar(j):
    """Mostra as folhas do modelo aberto no lugar da vista 3D."""
    m = getattr(getattr(j, "proj", None), "sap", None)
    ed = editor(j)
    if m is None:
        return ed
    ed.abrir(m)
    j.divisor.hide()
    ed.show()
    return ed


def sair(j):
    ed = getattr(j, "det_editor", None)
    if ed is not None and not ed.isHidden():
        if ed.ferramentas is not None:
            ed.ferramentas.ativar(None)
        ed.hide()
        j.divisor.show()


def ativa(j) -> bool:
    ed = getattr(j, "det_editor", None)
    return ed is not None and not ed.isHidden()


def _no_editor(j, func):
    """Comando da faixa: abre a aba se preciso e aplica no editor."""
    if not ativa(j):
        j.cm.mostrar(TITULO)
    ed = entrar(j) if not ativa(j) else j.det_editor
    if ed.m is not None:
        func(ed)


def _pasta(j) -> Path:
    arq = getattr(getattr(j, "proj", None), "arquivo", None)
    return Path(arq).parent if arq else Path.home()


def _nome(j, ext: str) -> str:
    arq = getattr(getattr(j, "proj", None), "arquivo", None)
    return str(_pasta(j) / ((Path(arq).stem if arq else "detalhamento") + " - detalhamento" + ext))


def exportar_pdf(j, arquivo: str | None = None, pedir_senha=None):
    """Arquivo › PDF: todas as folhas; a senha da assinatura é opcional (sem ela o campo sai em branco)."""
    ed = entrar(j) if not ativa(j) else j.det_editor
    if ed.m is None:
        return None
    if arquivo is None:
        arquivo, _ = QFileDialog.getSaveFileName(j, I.t("Exportar PDF"), _nome(j, ".pdf"), "PDF (*.pdf)")
        if not arquivo:
            return None
    from interface.detalhe import exportar as EX
    from nucleo.detalhe import folha as FO
    ass = EX.assinatura_com_senha(j, pedir_senha)
    des = FO.gerar(ed.m, ed.estado, assinatura=ass, cache=ed._cache)
    r = EX.pdf(des, arquivo)
    j.log(f"Detalhamento salvo em PDF: {r}" + ("" if ass else f" ({I.t('sem assinatura')})"))
    return r


def exportar_dxf(j, arquivo: str | None = None):
    ed = entrar(j) if not ativa(j) else j.det_editor
    if ed.m is None:
        return None
    if arquivo is None:
        arquivo, _ = QFileDialog.getSaveFileName(j, I.t("Exportar DXF"), _nome(j, ".dxf"), "DXF (*.dxf)")
        if not arquivo:
            return None
    from nucleo.detalhe import dxf
    try:
        r = dxf.exportar(ed.des, arquivo)
    except OSError as ex:
        QMessageBox.warning(j, I.t("Exportar DXF"), str(ex))
        return None
    j.log(f"Detalhamento salvo em DXF: {r}")
    return r


def _autobalao(ed):
    from interface.detalhe import acoes_folhas as AF
    sel = [it.dados["id"] for it in ed.selecionados() if it.tipo == "vista"]
    vs = sel or [v.id for v in ed.des.folhas[ed.k].vistas if v.id.rsplit("/", 1)[-1] not in ("iso", "u:iso")]
    ed.pilha.beginMacro(I.t("Autobalão"))
    for vid in vs:
        AF.autobalao(ed, vid)
    ed.pilha.endMacro()


def _notas_gerais(ed):
    acoes.notas_gerais(ed, ed.des.folhas[ed.k].id)


def _ferr(j, nome, arg=None):
    return lambda: _no_editor(j, lambda ed: ed.ferramentas.ativar(nome, arg))


def _ocultas(j, modo):
    return lambda: _no_editor(j, lambda ed: acoes.ocultas(ed, modo))


def _com_demo(c, demo):
    """c() da faixa com o ícone próprio do comando (interface/icones_detalhe*) e o balão animado de antes (a cena
    vem do nome do botão ou, sem ela, da propriedade "demo" — que era o nome do ícone repetido)."""
    def f(ic, *a, **kw):
        ac = c(ic, *a, **kw)
        ac.setProperty("demo", demo)
        return ac
    return f


def aba_detalhamento(j, cm, c):
    from interface.detalhe import acoes_folhas as AF, dialogos as DG
    from nucleo.detalhe import projecao as P
    tb, ct, rc = _com_demo(c, "tabela"), _com_demo(c, "cota"), _com_demo(c, "recarregar")
    p = cm.aba(TITULO, DICA_ABA)
    p.grande(tb("dt_conjunto", "Folha de conjunto", lambda: _no_editor(j, lambda ed: ed.regenerar(ajustar=True)),
               "Folhas do modelo aberto: 1 = isométrica com a lista de corte e os balões; 2 = vistas frontal, "
               "superior e lateral com as cotas (atualiza com o modelo; as suas edições continuam valendo)"))
    p.grande(rc("dt_automatico", "Gerar automático", lambda: _no_editor(j, acoes.automatico),
               "Escolha o que entra (folhas, vistas de plano, detalhes, notas gerais, formato e escala; lembra a "
               "última) e volta vistas, escalas, cotas e balões ao automático (carimbo, notas e balões "
               "colocados ficam)"))
    p.grande(tb("dt_nova", "Nova folha", lambda: _no_editor(j, lambda ed: AF.nova_folha(
        ed, "branca", ed.des.folhas[ed.k].formato)), "Folha nova em branco (a aba \"+\" embaixo da folha faz o "
                                                    "mesmo; clique direito na aba: renomear, duplicar, apagar)"),
             [tb("dt_prancha", "Prancha geral", lambda: _no_editor(j, lambda ed: AF.nova_folha(
                 ed, "geral", ed.des.folhas[ed.k].formato)),
                "Folha com o pórtico, a isométrica, a superior e a lateral (cada uma com a sua escala), malha de "
                "eixos com bolhas, níveis e a tabela de quantidades consolidadas"),
              tb("dt_unica", "Folha única", lambda: _no_editor(j, lambda ed: AF.nova_folha(
                  ed, "unica", ed.des.folhas[ed.k].formato)),
                "Vistas frontal, superior, lateral e isométrica com a lista de detalhamento e a consolidada numa folha "
                "só (escala de cada vista escolhida para caber)")])
    tam = [tb("dt_formato_" + f, f"Folha {f}", lambda f=f: _no_editor(j, lambda ed: acoes.formato(ed, f)),
             f"Folha {f} ({F.BASE[f][0]:.0f} × {F.BASE[f][1]:.0f} mm)") for f in F.BASE]
    def _girar(retrato):
        return lambda: _no_editor(j, lambda ed: acoes.formato(ed, ed.des.folhas[ed.k].formato, retrato))
    tam += [tb("dt_paisagem", "Paisagem", _girar(False), "Folha deitada"),
            tb("dt_retrato", "Retrato", _girar(True), "Folha em pé")]
    j.ac_det_tamanho = tb("dt_tamanho", "Tamanho da folha", lambda: _no_editor(j, DG.propriedades_folha),
                         "Tamanho da folha atual: A0 a A4, paisagem ou retrato, escala da folha")
    p.grande(j.ac_det_tamanho, tam)
    from interface.detalhe import modelos_ui as MU
    mods = [tb("dt_modelo_padrao", "Modelo padrão do OpenFriM", lambda: _no_editor(j, lambda ed: MU.aplicar(ed, None)),
              "Volta a folha atual para a moldura e o carimbo do OpenFriM"),
            tb("dt_modelo_abrir", "Abrir modelo de folha", lambda: _no_editor(j, MU.abrir),
              "Abre um modelo de folha: .json do OpenFriM, .dxf (formato de folha do SOLIDWORKS salvo como DXF) ou "
              ".slddrt/.drwdot (convertido pelo SOLIDWORKS próprio do OpenFriM, fora da sua tela)"),
            tb("dt_modelo_salvar", "Salvar modelo de folha", lambda: _no_editor(j, MU.salvar),
              "Salva o modelo da folha atual num .json para usar em outros projetos")]
    p.grande(tb("dt_modelo", "Modelo de folha", lambda: _no_editor(j, MU.abrir),
               "Formato da folha (moldura + carimbo) como no SOLIDWORKS: abre .json, .dxf, .slddrt ou .drwdot — os "
               "campos do carimbo ($PRP, SCALE, SHEET, WEIGHT, TITLE…) viram campos editáveis"), mods)
    p.separador()
    vis = [ct("dt_vista_" + t, P.NOMES[t].capitalize(), _ferr(j, "vista:" + t), "Clique na folha onde a vista vai")
           for t in P.TIPOS]
    p.grande(ct("dt_inserir_vista", "Inserir vista", _ferr(j, "vista:iso"),
               "Paleta de vistas: escolha a vista (seta) e clique na folha onde ela vai"), vis)
    p.coluna([ct("dt_projetada", "Vista projetada", _ferr(j, "projetada"),
                "Vista projetada: clique na vista-mãe e ao lado, acima ou abaixo dela — fica alinhada com a mãe"),
              ct("dt_ocultar_barras", "Ocultar barras", _ferr(j, "ocultar_barras"),
                "Esconde numa vista as barras clicadas (propriedades da vista: mostrar de novo)")])
    p.coluna([ct("dt_cores", "Cores por perfil", lambda: _no_editor(j, lambda ed: acoes.opcao(ed, "cores")),
                "Liga/desliga as cores por família de perfil (tubo, perfil U, cantoneira…) em todas as vistas, com a "
                "cor na tabela de quantidades; desligado = preto e branco (PDF e DXF saem como na tela)"),
              ct("dt_rotulos", "Rótulos das barras", lambda: _no_editor(j, lambda ed: acoes.opcao(ed, "rotulos")),
                "Liga/desliga o nº do item e o comprimento (m) ao longo de cada barra do pórtico da prancha geral"),
              ct("dt_eixo", "Comprimento no eixo", lambda: _no_editor(j, lambda ed: acoes.opcao(ed, "eixo")),
                "Lista de detalhamento com o comprimento entre nós (eixo das barras) em vez do comprimento de corte "
                "(aparado na face das peças em que a barra chega, como o SOLIDWORKS); a Lista de material não muda")])
    p.grande(ct("dt_linhas_ocultas", "Linhas ocultas", lambda: _no_editor(j, acoes.ocultas),
               "Linhas ocultas nas vistas ortogonais (a barra atrás de outra): removidas, tracejadas ou visíveis — "
               "clique troca; a seta escolhe"),
             [ct("dt_ocultas_removidas", "Ocultas removidas", _ocultas(j, "removidas"),
                "O trecho de barra atrás de outra não é desenhado (como \"Linhas ocultas removidas\" do SOLIDWORKS)"),
              ct("dt_ocultas_tracejadas", "Ocultas tracejadas", _ocultas(j, "tracejadas"),
                "O trecho de barra atrás de outra sai fino e tracejado (\"Linhas ocultas visíveis\")"),
              ct("dt_todas_visiveis", "Todas visíveis", _ocultas(j, "visiveis"),
                "Tudo desenhado, sem esconder nada (como antes)")])
    p.separador()
    cts = [ct("dt_cota_angular", "Cota angular", _ferr(j, "cota_ang"),
              "Ângulo: vértice, as 2 pontas e onde o arco fica"),
           ct("dt_cota_cadeia", "Cota em cadeia", _ferr(j, "cadeia"), "Cotas sucessivas entre os nós clicados"),
           ct("dt_cota_base", "Cota de linha de base", _ferr(j, "base"), "Todas a partir do 1º nó clicado")]
    p.grande(ct("dt_cota_inteligente", "Cota inteligente", _ferr(j, "cota"),
               "Cota inteligente: clique 2 nós e onde a cota fica (acima/abaixo = horizontal, ao lado = vertical, "
               "diagonal = alinhada); o mesmo nó 2× = elevação — mede o modelo e acompanha as mudanças"), cts)
    p.grande(ct("dt_balao", "Balão", _ferr(j, "balao"),
               "Balão: clique numa barra de uma vista — o número é o do item da lista de corte daquela barra "
               "(arraste para mover; Delete apaga)"),
             [ct("dt_autobalao", "Autobalão", lambda: _no_editor(j, _autobalao),
                "Autobalão: um balão por item da lista de corte na vista selecionada (todas as vistas da folha, "
                "se nenhuma estiver selecionada)")])
    p.grande(ct("dt_nota", "Nota", _ferr(j, "nota"),
               "Nota de texto: clique onde ela vai e escreva (duplo clique edita; arraste para mover)"),
             [ct("dt_notas_gerais", "Notas gerais", lambda: _no_editor(j, _notas_gerais),
                "Bloco NOTAS GERAIS acima do carimbo, com um texto padrão genérico (duplo clique edita; arraste "
                "para mover)")])
    p.coluna([ct("dt_chamada_detalhe", "Chamada de detalhe", _ferr(j, "detalhe"),
                "Chamada de detalhe: clique no que vai ser detalhado numa vista — círculo em volta, o símbolo com a "
                "letra e a vista ampliada DETALHE A num lugar livre (arraste a vista ou o símbolo; duplo clique troca "
                "a letra; clique direito no símbolo: raio da região)"),
              ct("dt_corte", "Vista em corte", _ferr(j, "corte"),
                "Vista em corte: clique o início e o fim da linha de corte numa vista ortogonal (horizontal ou "
                "vertical) — a vista CORTE A-A olha para o lado das setas (à esquerda do traço; desenhe ao contrário "
                "para inverter) e mostra só o que está além do plano"),
              ct("dt_solda", "Símbolo de solda", _ferr(j, "solda"),
                "Símbolo de solda de filete: clique na junta (a seta aponta) e escreva a dimensão (perna, mm) — "
                "arraste a linha de referência; duplo clique edita; clique direito: todo o contorno")])
    p.grande(ct("dt_nota_chamada", "Nota com chamada", _ferr(j, "chamada"),
               "Nota com seta: clique onde a seta aponta e escreva o texto (arraste o texto; duplo clique edita)"),
             [ct("dt_nota_chamada_vermelha", "Nota com chamada vermelha", _ferr(j, "chamada", "#c62828"),
                "Nota com seta em vermelho (observação de revisão)")])
    j.ac_det_ligacoes = ct("dt_ligacoes", "Detalhes de ligação",
                           lambda: _no_editor(j, lambda ed: acoes.opcao(ed, "ligacoes")),
                          "Liga/desliga a folha Detalhes de ligação: um detalhe típico por tipo de ligação com barra "
                          "inclinada (contraventamento, diagonal, mão francesa), no plano dela, com cotas, ângulo, "
                          "solda, rótulos e a nota de execução — \"TÍPICO — n LOCAIS\"")
    p.coluna([j.ac_det_ligacoes])
    p.separador()
    p.coluna([tb("dt_desfazer", "Desfazer na folha", lambda: _no_editor(j, lambda ed: ed.desfazer()),
                "Desfazer a última edição da folha"),
              tb("dt_refazer", "Refazer na folha", lambda: _no_editor(j, lambda ed: ed.refazer()),
                "Refazer a edição desfeita")])
    p.coluna([tb("dt_apagar", "Apagar da folha", lambda: _no_editor(j, lambda ed: acoes.ocultar(ed, ed.selecionados())),
                "Apagar/ocultar o que está selecionado na folha (vista, cota, balão, nota) — Delete"),
              tb("dt_mostrar_ocultos", "Mostrar ocultos", lambda: _no_editor(j, acoes.mostrar_ocultos),
                "Mostra de novo as cotas, os balões e as vistas automáticas apagados")])
    p.separador()
    p.grande(tb("dt_pdf", "Exportar PDF", lambda: exportar_pdf(j),
               "Salva todas as folhas num PDF (vetorial); a senha da assinatura é opcional"),
             [tb("dt_pdf_sem_ass", "PDF sem assinatura", lambda: exportar_pdf(j, pedir_senha=lambda: None),
                "Salva o PDF com o campo de assinatura em branco, sem pedir a senha")])
    p.grande(tb("dt_dxf", "Exportar DXF", lambda: exportar_dxf(j),
               "Salva as folhas num DXF (mm; camadas moldura, carimbo, vistas, cotas, balões, tabela, texto)"))
    cm.abas.currentChanged.connect(lambda _k: entrar(j) if cm.atual() == TITULO else sair(j))
    return p
