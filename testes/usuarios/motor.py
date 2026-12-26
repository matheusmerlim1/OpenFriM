"""Usuários simulados — motor: um Usuario dirige a janela REAL do OpenFriM como uma pessoa, passo a passo, e mede.

Cada ação passa pelos widgets (clique com QTest no botão da faixa, na aba, no campo; teclas digitadas; Tab; ✓) e
vira um passo gravado com: onde está o controle (x, y global), em que painel/aba, quantas opções havia à vista
(Miller/Hick), distância e tamanho do alvo (Fitts), tempo da resposta (Doherty), cliques e teclas. As medições e a
análise ficam em testes/usuarios/medidas.py; os diálogos modais e o clique na vista 3D em testes/usuarios/vista.py.

Uso (ver testes/usuarios/roteiro_galpao.py):
    u = Usuario(janela, PERFIS["iniciante"], "galpao")
    u.etapa("geometria"); u.comando("Esboço"); u.campo("Início u, v", "0", idx=0) …; u.ok()
"""
from __future__ import annotations

import math
import os
import time

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QListWidget, QScrollArea, QToolButton, QWidget

from testes.usuarios import localizar as L
from testes.usuarios.motor_campos import Campos, NaoAchou, digitar  # noqa: F401 — usados por quem importa motor
from testes.usuarios import vista as V
from testes.usuarios.perfis import Perfil, ordem_de_busca


VERBOSO = os.environ.get("USIM_VERBOSO", "")




class Usuario(Campos):
    """Dirige a janela e grava os passos; campos, listas, botões e teclas em motor_campos.Campos."""
    def __init__(self, j, perfil: Perfil, projeto: str, pasta=None, prints: bool = False):
        self.j, self.perfil, self.projeto = j, perfil, projeto
        self.pasta, self.prints = pasta, prints and pasta is not None
        self.passos: list[dict] = []
        self.achados: list[dict] = []
        self.etapas: list[str] = []
        self.cursor: tuple[float, float] | None = None
        self.raiz_dialogo: QWidget | None = None          # diálogo modal sendo preenchido (vista.Dialogo)
        self._digitados: dict[str, list] = {}
        self._etapa = ""
        self.app = QApplication.instance()

    # ---- infraestrutura ------------------------------------------------------------------------------------------
    def pe(self, n: int = 3):
        for _ in range(n):
            self.app.processEvents()

    def etapa(self, nome: str):
        self._etapa = nome
        self.etapas.append(nome)

    def achado(self, tipo: str, texto: str, **extra):
        """Problema de usabilidade visto no caminho (Nielsen etc.)."""
        self.achados.append({"tipo": tipo, "texto": texto, "etapa": self._etapa, "passo": len(self.passos), **extra})

    def raiz(self) -> QWidget:
        if self.raiz_dialogo is not None:
            return self.raiz_dialogo
        return self.j

    def painel_de(self, w: QWidget) -> str:
        """Nome do lugar onde o controle está: faixa (aba), painel lateral (título), diálogo (título) ou dock."""
        j = self.j
        if w.window() is not j:
            return "diálogo: " + (w.window().windowTitle() or type(w.window()).__name__)
        if j.cm.isAncestorOf(w):
            return "faixa"
        pilha = j.pilha
        if pilha.isAncestorOf(w):
            cw = pilha.currentWidget()
            t = getattr(cw, "lb_titulo", None)
            if t is None:
                t = next((x for x in cw.findChildren(L.QLabel) if L.visivel(x) and x.text()), None)
            return "painel: " + (t.text().split("\n")[0][:40] if t is not None else type(cw).__name__)
        for nome, d in getattr(j, "_docks", {}).items():
            if d.isAncestorOf(w):
                return "dock: " + nome
        return "janela"

    def aba_faixa(self) -> str:
        return self.j.cm.atual()

    def _rolar_ate(self, w: QWidget) -> int:
        """Controle abaixo da parte visível do painel: o usuário rola (1 ação de roda) — devolve quantas rolagens."""
        n, pai = 0, w.parentWidget()
        while pai is not None:
            if isinstance(pai, QScrollArea):
                vp = pai.viewport()
                p = w.mapTo(vp, QPoint(0, 0))
                if p.y() < 0 or p.y() + w.height() > vp.height() or p.x() < 0 or p.x() + w.width() > vp.width():
                    pai.ensureWidgetVisible(w, 20, 20)
                    self.pe(1)
                    n += 1
            pai = pai.parentWidget()
        return n

    def _opcoes(self, w: QWidget) -> int:
        """Opções à vista na hora de decidir (Miller/Hick): controles habilitados visíveis do mesmo contêiner."""
        j = self.j
        if j.cm.isAncestorOf(w):
            pag = j.cm.pilha.currentWidget()
            return len([b for b in pag.findChildren(QToolButton) if L.visivel(b) and b.isEnabled()]) + j.cm.abas.count()
        cont = w.window() if w.window() is not j else (j.pilha.currentWidget() if j.pilha.isAncestorOf(w) else j)
        return len(L.controles(cont))

    def antes(self, w: QWidget) -> dict:
        """Painel, opções e posição ANTES da ação (o ✓ fecha o painel; depois não dá mais para ler)."""
        return {"painel": self.painel_de(w), "opcoes": self._opcoes(w), "geo": L.geometria(w), "em": len(self.passos)}

    def _registrar(self, acao: str, w: QWidget | None, rotulo: str, t_ms: float, cliques: int = 0, teclas: int = 0,
                   geo=None, opcoes: int | None = None, pre: dict | None = None, **extra) -> dict:
        if pre:
            geo, opcoes = pre["geo"], pre["opcoes"]
        x, y, lw, lh = geo if geo is not None else L.geometria(w)
        cx, cy = x + lw / 2, y + lh / 2
        dist = math.hypot(cx - self.cursor[0], cy - self.cursor[1]) if self.cursor else 0.0
        larg = max(1.0, min(lw, lh))
        p = {"n": len(self.passos) + 1, "etapa": self._etapa, "acao": acao, "alvo": rotulo,
             "classe": type(w).__name__ if w is not None else "vista3d",
             "painel": pre["painel"] if pre else (self.painel_de(w) if w is not None else "vista 3D"),
             "aba_faixa": self.aba_faixa(),
             "x": round(x), "y": round(y), "w": lw, "h": lh, "dist_px": round(dist, 1),
             "fitts_id": round(math.log2(dist / larg + 1), 2) if dist else 0.0,
             "opcoes": opcoes if opcoes is not None else (self._opcoes(w) if w is not None else 0),
             "t_ms": round(t_ms, 1), "cliques": cliques, "teclas": teclas, **extra}
        if pre and pre.get("em", len(self.passos)) < len(self.passos):
            self.passos.insert(pre["em"], p)              # passos do diálogo que esta ação abriu vêm depois dela
            for k, q in enumerate(self.passos):
                q["n"] = k + 1
        else:
            self.passos.append(p)
        self.cursor = (cx, cy)
        if VERBOSO:
            print(f"  passo {p['n']} {acao} {rotulo} ({p['painel']}) {p['t_ms']} ms", flush=True)
            if VERBOSO == "2" and acao in ("comando", "clique_vista", "dialogo_modal", "botao"):
                for c in L.controles(self._raizes()[0], habilitados=False):
                    print(f"      {type(c).__name__} {L.rotulo(c)[:60]!r} {L.geometria(c)}", flush=True)
        if self.prints:
            self.foto(f"{p['n']:03d}_{acao}")
        return p

    def foto(self, nome: str):
        V.foto(self, nome)

    def _clicar(self, w: QWidget, pos: QPoint | None = None):
        QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, pos if pos is not None else w.rect().center())

    def achar(self, texto: str, tipos=L.INTERATIVOS, raiz: QWidget | None = None, idx: int = 0) -> QWidget:
        """Acha pelo texto lido; idx = n-ésimo controle na MESMA LINHA depois do rótulo (ex.: 'Início u, v' u e v)."""
        for r in self._raizes(raiz):
            if idx or tipos is not L.INTERATIVOS:
                ws = [w for w in L.na_linha(r, texto) if isinstance(w, tipos)]
                if len(ws) > idx:
                    return ws[idx]
            w = L.achar(r, texto, tipos)
            if w is not None:
                return w
        esc = L.escondido(self._raizes(raiz)[0], texto)
        if esc is not None:
            self.achado("campo_escondido", f"'{texto}' existe mas não está visível (caixa recolhida/aba atrás)")
        raise NaoAchou(texto)

    def _raizes(self, raiz=None) -> list:
        """Onde o usuário olha: o que foi pedido; ou o diálogo aberto; ou o painel lateral aberto e depois a janela."""
        if raiz is not None:
            return [raiz]
        if self.raiz_dialogo is not None:
            return [self.raiz_dialogo]
        pilha = self.j.pilha
        return [pilha.currentWidget(), self.j] if pilha.currentIndex() > 0 else [self.j]

    # ---- ações ---------------------------------------------------------------------------------------------------
    def comando(self, nome: str, variante: str | None = None):
        """Comando da faixa: procura nas abas na ordem do perfil (cada aba aberta em vão = erro de caminho); passou
        da tolerância e o perfil conhece a busca → Ctrl+Shift+P; depois clica no botão (variante: seta ▾ + item)."""
        cm = self.j.cm
        abas = [cm.abas.tabText(i) for i in range(cm.abas.count())]
        erros = 0
        for aba in ordem_de_busca(self.perfil, nome, abas, cm.atual()):
            if aba != cm.atual():
                if erros >= self.perfil.tolerancia and self.perfil.usa_busca:
                    return self.procurar(nome, variante, erros)
                k = abas.index(aba)
                t = time.perf_counter()
                QTest.mouseClick(cm.abas, Qt.LeftButton, Qt.NoModifier, cm.abas.tabRect(k).center())
                self.pe()
                r = cm.abas.tabRect(k)
                g = cm.abas.mapToGlobal(r.topLeft())
                self._registrar("aba_faixa", cm.abas, aba, (time.perf_counter() - t) * 1000, cliques=1,
                                geo=(g.x(), g.y(), r.width(), r.height()), opcoes=len(abas), procurando=nome)
            b = cm.paginas[aba].botoes.get(nome) or L.achar(cm.pilha.currentWidget(), nome, (QToolButton,), True)
            if b is not None and L.visivel(b):
                break
            erros += 1
        else:
            self.achado("comando_sem_caminho", f"comando '{nome}' não está em nenhuma aba da faixa")
            raise NaoAchou(nome)
        if erros:
            self.achado("erro_de_caminho", f"'{nome}': {erros} aba(s) aberta(s) até achar", n=erros)
        rol = self._rolar_ate(b)
        if rol:
            self.achado("faixa_rolagem", f"'{nome}' fora da parte visível da faixa: precisou rolar")
        return self._clicar_botao(b, nome, variante, rol, erros)

    def _clicar_botao(self, b, nome, variante, rol=0, erros=0):
        pre = self.antes(b)
        t = time.perf_counter()
        n_menu, cliques = None, 1
        if variante:
            acs = [a for a in b.menu().actions() if not a.isSeparator()]
            alvo = next(a for a in acs if L.norm(a.text()).startswith(L.norm(variante)))
            n_menu, cliques = len(acs), 2
            self._com_vigia(alvo.trigger)                   # seta ▾ + item do menu (o QMenu.exec bloquearia)
        else:
            self._com_vigia(lambda: self._clicar(b))
        self.pe()
        return self._registrar("comando", b, nome + (f" › {variante}" if variante else ""),
                               (time.perf_counter() - t) * 1000, cliques=cliques + rol, rolagens=rol,
                               itens_menu=n_menu, erros_caminho=erros, pre=pre)

    def procurar(self, nome: str, variante=None, erros: int = 0):
        """Ctrl+Shift+P, digita o nome, Enter (o caminho de quem conhece a busca)."""
        from interface import procurar_comando as PC
        em = len(self.passos)
        t = time.perf_counter()
        d = PC.abrir(self.j, exec_=False)
        d.show()
        self.pe()
        ed = d.findChild(QLineEdit)
        digitar(ed, variante or nome)
        self.pe()
        lst = d.findChild(QListWidget)
        n = lst.count()
        alvo = L.norm(variante or nome)
        topo = lst.currentItem().text() if lst.currentItem() is not None else ""
        extra = 0
        def nome_item(t):                                   # "★ Analisar — Análise   [F5]" → "analisar"
            return L.norm(t).lstrip("★ ").split(" — ")[0].strip()
        if nome_item(topo) != alvo:                          # 1º da lista não é o comando procurado
            certo = next((lst.item(i) for i in range(n) if nome_item(lst.item(i).text()) == alvo), None)
            self.achado("busca_ordem", f"Procurar '{variante or nome}': 1º resultado é '{topo}'"
                        + (" — o certo está mais abaixo" if certo is not None else " — o comando não aparece"))
            if certo is not None:                          # quem lê a lista desce até o certo (setas)
                extra = lst.row(certo)
                lst.setCurrentItem(certo)
        self._com_vigia(lambda: QTest.keyClick(ed, Qt.Key_Return))
        self.pe()
        d.close()
        self.achado("usou_busca", f"'{nome}': não achou em {erros} aba(s); usou Procurar comando", n=erros)
        return self._registrar("procurar_comando", ed, nome, (time.perf_counter() - t) * 1000, cliques=0,
                               teclas=3 + len(variante or nome) + extra, opcoes=n, erros_caminho=erros,
                               pre={"painel": "diálogo: Procurar comando", "opcoes": n, "geo": L.geometria(ed),
                                    "em": em})

    def _com_vigia(self, fn):
        return V.com_vigia(self, fn)

    # ---- vista 3D (clique num ponto do modelo) -------------------------------------------------------------------
    def vista(self, ponto, nome: str = ""):
        return V.clicar_vista(self, ponto, nome)

    def dialogo(self, preencher, titulo: str = ""):
        return V.Dialogo(self, preencher, titulo)

    def esperar(self, nome: str, limite_s: float = 120.0):
        return V.esperar(self, nome, limite_s)

    def confere(self, ok: bool, texto: str):
        """O passo deu o resultado esperado no modelo? (senão o fluxo 'pareceu' funcionar e não funcionou)."""
        if not ok:
            self.achado("resultado_errado", texto)
        return ok

    def resumo(self) -> dict:
        from testes.usuarios.medidas import resumo
        return resumo(self)
