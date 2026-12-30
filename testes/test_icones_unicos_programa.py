"""Ícones sem repetição no programa INTEIRO, fora do detalhamento (29/dez: "verifica todo programa se existe ícones
iguais… se tiver muda e deixa personalizado. Únicos ícones iguais que pode ter são no detalhamento"). A faixa de
comandos já tem testes/test_icones_unicos; aqui entram também as ações da janela (barra de arquivo, vistas, painel
direito, legenda, valores), os menus, os botões dos painéis (esboço, membro, cargas), a árvore do modelo (com o olho)
e os ícones feitos à parte (canto, aparar, reforço, olho, escolher perfil).

Identidade do ícone: o nome de interface.icones (os desenhos ficam em cache por (nome, tamanho) — o mesmo nome em 16 e
em 24 px é o mesmo ícone) ou, nos feitos à parte, o hash dos pixels. Dois COMANDOS diferentes não podem ter a mesma
identidade; o mesmo comando em dois lugares pode (MESMO). Item da árvore usa o ícone do comando que o cria
(ARVORE_COMANDO); sem comando, o ícone é só dele. A aba 9 Detalhamento fica de fora (é a exceção do usuário)."""
import hashlib
import os
import re
from collections import defaultdict
from pathlib import Path

import pytest

from testes import janela_modulo as JM
from testes.test_icones_unicos import ABA_DET, comandos

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
RAIZ = Path(__file__).resolve().parents[1]

# o mesmo comando com textos diferentes (dica do botão do painel × texto da faixa)
MESMO = {"Aparar entidades": "Aparar", "Converter entidades": "Converter", "Deslocar entidades": "Deslocar",
         "Espelhar entidades": "Espelhar", "Estender entidades": "Estender", "Geometria de construção": "Construção",
         "Cota": "Cota inteligente", "Membro": "Membro estrutural", "Novo plano": "Plano",
         "Escolher perfil vendo as cotas": "Escolher perfil", "Verificar abraçadeiras": "Verificar abraçadeiras",
         "Opções do gráfico": "Opções do gráfico", "Normal a": "Normal a"}
# ícone (nome) → comando que cria o item da árvore com esse ícone
ARVORE_COMANDO = {
    "plano": "Plano", "esboco": "Esboço", "esboco3d": "Esboço 3D", "chapa": "Chapa / Área",
    "membro": "Membro estrutural", "material": "Materiais", "fixacao": "Fixação", "link": "Link", "cargas": "Cargas",
    "combinacao": "Combinações", "forca": "Força no nó", "distribuida": "Distribuída na barra", "linha": "Linha",
    "linha_centro": "Linha de centro", "construcao": "Construção", "circulo": "Círculo", "arco_3p": "Arco por 3 pontos",
    "canto": "Canto", "aparar_perfil": "Aparar/Estender", "corte": "Corte", "furo": "Furo", "chanfro": "Chanfro",
    "pilar_concreto": "Pilar de concreto", "viga_concreto": "Viga de concreto", "laje_concreto": "Laje",
    "sapata": "Sapata", "cabo": "Cabo"}
# diferença média mínima (0–255, desenho recortado no contorno e levado a 24 × 24 sobre branco) entre ícones de
# comandos diferentes: abaixo dela o usuário vê os dois como o mesmo ícone. Sem exceções (30/dez: os pares de família
# — tipos de canto, formas do reforço, 3D × elevação, perfis da estrutura × resultados, linha de centro × pelo ponto
# médio, formatos do relatório, sapatas, Plano × Normal a e as capas das normas — foram redesenhados). O "material"
# antigo (chapa cinza lisa) ficava a 40,6 do "chapa": a métrica não pega esse caso (test_material_nao_lembra_chapa).
LIMITE_PARECIDO = 15.0
# ícones só da árvore (pastas e itens sem comando próprio)
SO_ARVORE = {"origem", "area", "pasta_resultados", "pasta_concreto"}
# arquivos da árvore: todo icone("x") literal deles está em ARVORE_COMANDO ou SO_ARVORE
ARQUIVOS_ARVORE = ("interface/estudo_pm/arvore.py", "interface/estudo_pm/arvore_features.py",
                   "interface/estudo_pm/arvore_concreto.py", "interface/estudo_pm/arvore_sapatas.py",
                   "interface/estudo_pm/arvore_membros.py", "interface/estudo_pm/arvore_grupos_carga.py",
                   "interface/lingas_ui.py")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _hash(icon, tam):
    from PySide6.QtGui import QImage
    im = icon.pixmap(tam, tam).toImage().convertToFormat(QImage.Format_ARGB32)
    return hashlib.sha1(bytes(im.constBits())[:im.sizeInBytes()]).hexdigest()


def _por_pixels():
    """(tamanho, hash) → nome, de todos os desenhos de interface.icones feitos até agora."""
    from PySide6.QtGui import QIcon
    from interface import icones as IC
    return {(t, _hash(QIcon(px), t)): n for (n, t), px in list(IC._FEITOS.items())}


def ident(icon, mapa):
    s = icon.availableSizes()
    t = s[0].width() if s else 32
    n = mapa.get((t, _hash(icon, t)))
    return ("nome", n) if n else ("px", _hash(icon, 32))


def chave(texto: str) -> str:
    """Texto do comando sem o detalhe: "Normal a (vista…)" → "Normal a"; "Cota…" → "Cota"."""
    t = " ".join(texto.replace("&", "").split())
    t = re.split(r" \(| — |: ", t)[0].rstrip("…. ")
    return MESMO.get(t, t)


@pytest.fixture(scope="module")
def j(app, tmp_path_factory):
    pytest.importorskip("pyvistaqt")
    from interface.app import Janela
    from nucleo.projeto import Projeto
    pasta = tmp_path_factory.mktemp("icones_programa")
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.abrir(RAIZ / "testes" / "usuarios" / "modelos" / "andaime.$2k", pasta))
    JM.marcar(w)
    app.processEvents()
    yield w
    JM.apagar(w)


def registros(j):
    """[(onde, comando, QIcon)] de todo ícone da janela fora da aba 9, mais os feitos à parte."""
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QListWidget, QMenu, QTabBar, QTreeWidget
    det = {id(a) for _, _, a in comandos(j, {ABA_DET})}
    out = [(o, t, a.icon()) for o, t, a in comandos(j) if not o.startswith(ABA_DET)]
    vistos = set()

    def menu(onde, m):
        if id(m) in vistos:
            return
        vistos.add(id(m))
        for a in m.actions():
            if a.isSeparator() or id(a) in det:
                continue
            out.append((onde, a.text() or a.toolTip(), a.icon()))
            if a.menu() is not None:
                menu(onde + " › " + a.text(), a.menu())
    for a in j.findChildren(QAction):
        if id(a) not in det:
            out.append(("janela", a.text() or a.toolTip(), a.icon()))
    for m in j.findChildren(QMenu):
        menu("menu " + m.title(), m)
    for b in j.findChildren(QAbstractButton):
        a = b.defaultAction() if hasattr(b, "defaultAction") else None
        if a is None or id(a) not in det:
            out.append(("botão " + type(b.parentWidget()).__name__, (a.text() if a else "") or b.text()
                        or b.toolTip(), b.icon()))
    for t in j.findChildren(QTabBar):
        out += [("aba", t.tabText(i), t.tabIcon(i)) for i in range(t.count())]
    for c in j.findChildren(QComboBox):
        out += [("combo", c.itemText(i), c.itemIcon(i)) for i in range(c.count())]
    for lw in j.findChildren(QListWidget):
        out += [("lista", lw.item(i).text(), lw.item(i).icon()) for i in range(lw.count())]
    for tr in j.findChildren(QTreeWidget):
        pilha = [tr.topLevelItem(i) for i in range(tr.topLevelItemCount())]
        while pilha:
            it = pilha.pop()
            pilha += [it.child(i) for i in range(it.childCount())]
            d = it.data(0, 256)
            tipo = d[0] if isinstance(d, tuple) and d else str(d)
            if tipo != "padrao":                              # o quadradinho da cor do padrão de carga
                out.append(("árvore", "árvore:" + tipo, it.icon(0)))
            for c in range(1, tr.columnCount()):
                out.append(("árvore", "olho", it.icon(c)))
    return out + feitos_a_parte()


def feitos_a_parte():
    from interface.esboco.acoes_reforco import icone_forma
    from interface.esboco.painel_aparo import icone_tipo
    from interface.esboco.popup_canto import icone_canto
    from interface.escolher_perfil_ui import icone_escolher
    from interface.estudo_pm.arvore_olho import icone_olho
    from nucleo import aparar_perfil as AP, cantos as K, reforco as RF
    out = [("popup_canto", t, icone_canto(k)) for k, t in K.BOTOES_SW.items()]
    out += [("painel_aparo", t, icone_tipo(k)) for k, t in AP.TIPOS.items()]
    out += [("reforço", "Forma " + t, icone_forma(k)) for k, t in RF.FORMAS.items()]
    out += [("olho", "olho", icone_olho(True)), ("olho", "olho", icone_olho(False)),     # Mostrar / Ocultar
            ("escolher perfil", "Escolher perfil", icone_escolher())]
    return out


def duplicatas(regs, mapa):
    """Identidade → comandos diferentes com ela."""
    por = defaultdict(set)
    for onde, texto, ic in regs:
        if ic is None or ic.isNull():
            continue
        idt = ident(ic, mapa)
        k = chave(texto)
        if k.startswith("árvore:") and idt[0] == "nome" and idt[1] in ARVORE_COMANDO:
            k = ARVORE_COMANDO[idt[1]]                         # o ícone do comando que cria o item
        por[idt].add(k)
    return {i: ks for i, ks in por.items() if len(ks) > 1}


def _rgb(icon):
    """Desenho recortado no contorno (alfa) e levado a 24 × 24 sobre branco (float, 24 × 24 × 3): a comparação
    não depende de onde nem de que tamanho o desenho está dentro dos 32 px."""
    import numpy as np
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QImage, QPainter
    im = icon.pixmap(32, 32).scaled(32, 32).toImage().convertToFormat(QImage.Format_ARGB32)
    a = np.frombuffer(bytes(im.constBits())[:im.sizeInBytes()], np.uint8).reshape(32, 32, 4)
    ys, xs = np.nonzero(a[:, :, 3] > 40)
    if not len(xs):
        return np.full((24, 24, 3), 255.0)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max(), ys.max()
    lado = max(x1 - x0, y1 - y0) + 1                     # quadrado em volta do desenho (mantém a proporção)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    r = QRect(int(round(cx - lado / 2)), int(round(cy - lado / 2)), lado, lado)
    out = QImage(24, 24, QImage.Format_RGB32)
    out.fill(QColor("white"))
    p = QPainter(out)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(QRect(0, 0, 24, 24), im, r)
    p.end()
    b = np.frombuffer(bytes(out.constBits())[:out.sizeInBytes()], np.uint8).reshape(24, 24, 4)[:, :, :3]
    return b.astype(float)


def parecidos(regs, mapa):
    """[(diferença média 0–255, comandos A, comandos B)] de todo par de ícones de comandos diferentes, do mais
    parecido ao menos."""
    import numpy as np
    por, ics = defaultdict(set), {}
    for _, texto, ic in regs:
        if ic is None or ic.isNull():
            continue
        idt = ident(ic, mapa)
        k = chave(texto)
        if k.startswith("árvore:") and idt[0] == "nome" and idt[1] in ARVORE_COMANDO:
            k = ARVORE_COMANDO[idt[1]]
        por[idt].add(k)
        ics.setdefault(idt, ic)
    ids = list(ics)
    m = np.stack([_rgb(ics[i]) for i in ids]).reshape(len(ids), -1)
    out = []
    for a in range(len(ids)):
        d = np.abs(m[a + 1:] - m[a]).mean(axis=1)
        for b in np.nonzero(d < 2 * LIMITE_PARECIDO)[0]:
            ia, ib = ids[a], ids[a + 1 + b]
            if not por[ia] & por[ib]:
                out.append((float(d[b]), sorted(por[ia]), sorted(por[ib])))
    return sorted(out)


def test_programa_sem_icone_repetido(j):
    """Com o modelo aberto e, de novo, com o esboço aberto (painel com as ferramentas, os planos e o Recarregar).
    O conftest fecha a janela de módulo no fim de cada teste: o esboço tem de ser neste mesmo teste."""
    regs = registros(j)
    assert len(regs) > 400, len(regs)
    j.esb.entrar(ferramenta="selecionar")
    try:
        QtWidgets.QApplication.processEvents()
        regs += registros(j)
    finally:
        j.esb.sair()
    dup = duplicatas(regs, _por_pixels())
    assert not dup, "\n".join(f"{i}: {sorted(ks)}" for i, ks in dup.items())


def test_icones_de_comandos_diferentes_nao_sao_parecidos(j):
    """Semelhança visual, não só pixel a pixel igual: nenhum par de comandos diferentes abaixo de LIMITE_PARECIDO."""
    pares = [(d, a, b) for d, a, b in parecidos(registros(j), _por_pixels()) if d < LIMITE_PARECIDO]
    assert not pares, "\n".join(f"{d:.1f}: {a} × {b}" for d, a, b in pares)


def test_material_nao_lembra_chapa(app):
    """29/dez: o Material era uma chapa cinza lisa (40,6 do "chapa"); agora é o corpo de prova de tração com o grau."""
    import numpy as np
    from interface.icones import icone
    m = _rgb(icone("material", 32))
    for n in ("chapa", "area", "estr_perfil", "pasta_concreto", "pasta_resultados"):
        assert np.abs(m - _rgb(icone(n, 32))).mean() > 45, n


def test_arvore_comandos_existem_com_o_mesmo_icone(j):
    """Cada ícone de ARVORE_COMANDO é mesmo o do comando citado (a tabela não esconde uma repetição)."""
    mapa = _por_pixels()
    faixa = {}
    for _, t, a in comandos(j):
        if not a.icon().isNull():
                faixa.setdefault(chave(t), ident(a.icon(), mapa))
    from interface.icones import icone
    for nome, cmd in ARVORE_COMANDO.items():
        icone(nome, 16)
        assert cmd in faixa, cmd
        assert faixa[cmd] == ("nome", nome), (nome, cmd, faixa[cmd])


def test_arvore_so_usa_icones_conhecidos():
    """Ícone novo na árvore entra numa das tabelas (e passa pela comparação acima)."""
    conhecidos = set(ARVORE_COMANDO) | SO_ARVORE | {"res_tensao"}       # res_tensao: o literal do "Tensões" é outro
    for f in ARQUIVOS_ARVORE:
        nomes = set(re.findall(r'icone\("([a-z0-9_]+)"', (RAIZ / f).read_text(encoding="utf-8")))
        assert nomes <= conhecidos, (f, nomes - conhecidos)
    assert "SP_DirIcon" not in (RAIZ / ARQUIVOS_ARVORE[0]).read_text(encoding="utf-8")   # pasta do Qt: todas iguais


def test_icones_so_da_arvore_nao_aparecem_em_comandos(j, app):
    """Origem, pastas Resultados/Concreto, Área e Aplicar e continuar: desenho próprio, diferente de todo comando."""
    from interface.icones import icone
    feitos = {n: _hash(icone(n, 32), 32) for n in SO_ARVORE | {"aplicar_continuar"}}
    assert len(set(feitos.values())) == len(feitos)
    faixa = {_hash(a.icon(), 32) for _, _, a in comandos(j) if not a.icon().isNull()}
    assert not faixa & set(feitos.values())


def test_nomes_diferentes_desenhos_diferentes(j):
    """Dois nomes de interface.icones (fora do dt_* da aba 9) não desenham os mesmos pixels."""
    from interface import icones as IC
    from interface.icones import icone
    vazio = _hash(icone("__nenhum__", 32), 32)
    nomes = {n for (n, _t) in list(IC._FEITOS) if not n.startswith("dt_")}
    por = defaultdict(set)
    for n in nomes:
        h = _hash(icone(n, 32), 32)
        if h != vazio:                                  # nome sem desenho (teste de outro módulo): não conta
            por[h].add(n)
    rep = [sorted(ns) for ns in por.values() if len(ns) > 1]
    assert not rep, rep


def test_arquivo_novo_de_icones_ate_400_linhas():
    from interface import icones_unicos3 as U3
    assert len(Path(U3.__file__).read_text(encoding="utf-8").splitlines()) <= 400
