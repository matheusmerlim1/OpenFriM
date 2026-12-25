"""Usuários simulados — o que não é um widget comum: diálogos modais (esperados e inesperados), clique num ponto da
vista 3D e as fotos de cada passo.

Diálogo modal: o exec() do Qt prende o roteiro num laço próprio; um vigia (QTimer) olha QApplication.activeModalWidget()
enquanto a ação roda. Diálogo ESPERADO (u.dialogo(preencher)) é preenchido pelos mesmos métodos do Usuario com a raiz
no diálogo; INESPERADO (aviso, erro, pergunta) é fotografado, gravado como achado (com o texto e se diz como corrigir)
e fechado pelo botão padrão — como faria quem não sabe o que fazer.

Vista 3D: o clique passa pelo mesmo despacho da janela (Janela._clique_tela/_soltou, que recebem o interator VTK);
aqui o interator é um objeto com a mesma interface (posição do evento), porque a janela fora da tela não tem
interator. O ponto do modelo vira pixel pela câmera atual (como o usuário mira o nó na tela)."""
from __future__ import annotations

import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QMessageBox, QProgressBar

from testes.usuarios import localizar as L

VERBOS_CORRECAO = ("clique", "escolha", "abra", "use ", "marque", "digite", "selecione", "rode", "defina", "crie",
                   "aba ", "painel", "botão", "→", "›", "ajuste", "aumente", "diminua", "confira", "troque", "informe")


class _Comando:
    def SetAbortFlag(self, *_):
        pass


class _Iren:
    """Interator VTK mínimo: o que _clique_tela/_soltou leem do evento."""

    def __init__(self, x: float, y: float, ctrl: bool = False):
        self.x, self.y, self.ctrl = int(round(x)), int(round(y)), ctrl

    def GetEventPosition(self):
        return self.x, self.y

    def GetRepeatCount(self):
        return 0

    def GetControlKey(self):
        return int(self.ctrl)

    def GetCommand(self, *_):
        return _Comando()


def com_vigia(u, fn):
    """Roda a ação com um vigia de diálogo modal ligado enquanto ela durar."""
    estado = {"fim": False}

    def vigiar():
        if estado["fim"]:
            return
        d = QApplication.activeModalWidget()
        if d is not None and d is not u.raiz_dialogo and not getattr(d, "_usim_visto", False):
            d._usim_visto = True
            try:
                tratar(u, d)
            except Exception as e:                         # o vigia não pode deixar o diálogo preso na tela
                u.achado("roteiro_quebrou", f"no diálogo '{d.windowTitle()}': {type(e).__name__}: {e}")
                if d.isVisible():
                    fechar(d, aceitar=False)
        if not estado["fim"]:
            QTimer.singleShot(40, vigiar)

    QTimer.singleShot(20, vigiar)
    try:
        return fn()
    finally:
        estado["fim"] = True


def _texto(d) -> str:
    if isinstance(d, QMessageBox):
        return (d.text() + " " + d.informativeText()).strip()
    return ""


def tratar(u, d):
    """Diálogo modal apareceu durante a ação."""
    t0 = time.perf_counter()
    titulo = d.windowTitle() or type(d).__name__
    fila = getattr(u, "_esperado", None) or []
    esperado = fila.pop(0) if fila else None
    u.pe(2)
    if esperado is not None:
        ant, u.raiz_dialogo = u.raiz_dialogo, d
        try:
            u._registrar("dialogo_modal", d, titulo, (time.perf_counter() - t0) * 1000, opcoes=None)
            esperado(d)
        finally:
            u.raiz_dialogo = ant
        if d.isVisible():
            from PySide6.QtWidgets import QLabel
            erros = [lb.text() for lb in d.findChildren(QLabel) if lb.isVisible() and lb.text().strip()
                     and "c62828" in lb.styleSheet()]
            u.achado("dialogo_nao_fechou", f"'{titulo}' continuou aberto depois do OK" +
                     (f": {erros[0][:160]}" if erros else ""))
            fechar(d, aceitar=False)
        return
    txt = _texto(d)
    ok = any(v in txt.lower() for v in VERBOS_CORRECAO)
    grave = isinstance(d, QMessageBox) and d.icon() in (QMessageBox.Warning, QMessageBox.Critical)
    u._registrar("dialogo_inesperado", d, titulo, (time.perf_counter() - t0) * 1000, texto=txt[:300])
    u.achado("modal_inesperado", f"diálogo '{titulo}' interrompeu o fluxo: {txt[:160]}", msg=txt[:300])
    if grave and not ok:
        u.achado("erro_sem_caminho", f"mensagem '{titulo}' não diz como corrigir: {txt[:160]}")
    fechar(d, aceitar=not grave)


def fechar(d, aceitar: bool):
    """Fecha como uma pessoa: botão padrão (ou OK/Fechar); sem botão, Esc."""
    if isinstance(d, QMessageBox):
        b = d.defaultButton() or (d.buttons()[0] if d.buttons() else None)
        if b is not None:
            b.click()
            _garantir_fechado(d)
            return
    bb = d.findChild(QDialogButtonBox)
    if bb is not None:
        papel = QDialogButtonBox.AcceptRole if aceitar else QDialogButtonBox.RejectRole
        b = next((x for x in bb.buttons() if bb.buttonRole(x) == papel), None)
        if b is not None:
            b.click()
            _garantir_fechado(d)
            return
    if isinstance(d, QDialog):
        d.accept() if aceitar else d.reject()
    else:
        d.close()


def _garantir_fechado(d):
    if d.isVisible():
        d.reject() if isinstance(d, QDialog) else d.close()


class Dialogo:
    """with u.dialogo(preencher[, preencher2…]): u.botao('Material…') — os diálogos que abrirem, em ordem, são
    preenchidos por preencher(d)."""

    def __init__(self, u, preencher, titulo: str = ""):
        self.u, self.titulo = u, titulo
        self.fila = list(preencher) if isinstance(preencher, (list, tuple)) else [preencher]

    def __enter__(self):
        self.u._esperado = self.fila
        return self

    def __exit__(self, *exc):
        sobra = len(self.fila)
        self.u._esperado = None
        if sobra and exc[0] is None:
            self.u.achado("dialogo_nao_abriu", f"esperava o diálogo '{self.titulo}' e ele não abriu")
        return False


def ajustar_vista(j):
    """Janela fora da tela: a janela de desenho do VTK nasce com 0×0 px (sem interator que a acompanhe); fica do
    tamanho do widget da vista, como na tela de verdade."""
    w, h = j.vista.width(), j.vista.height()
    if tuple(j.vista.ren_win.GetSize()) != (w, h):
        j.vista.ren_win.SetSize(w, h)
        j.desenhar()


def para_tela(j, ponto) -> tuple[float, float]:
    ren = j.vista.renderer
    ren.SetWorldPoint(*map(float, ponto), 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


def clicar_vista(u, ponto, nome: str = ""):
    """Clique (aperta e solta sem mexer) no ponto do modelo como ele aparece na vista."""
    j = u.j
    ajustar_vista(j)
    j.vista.render()
    x, y = para_tela(j, ponto)
    rw, rh = j.vista.ren_win.GetSize()
    g = j.vista.mapToGlobal(j.vista.rect().topLeft())
    sx, sy = j.vista.width() / max(1, rw), j.vista.height() / max(1, rh)
    geo = (g.x() + x * sx - 12, g.y() + (rh - y) * sy - 12, 24, 24)      # tolerância de pega de 12 px
    ev = _Iren(x, y)
    t = time.perf_counter()
    com_vigia(u, lambda: (j._clique_tela(ev, None), j._soltou(ev, None)))
    u.pe()
    fora = not (0 <= x <= rw and 0 <= y <= rh)
    if fora:
        u.achado("alvo_fora_da_vista", f"ponto {tuple(ponto)} fora da área visível da vista 3D")
    return u._registrar("clique_vista", None, nome or str(tuple(ponto)), (time.perf_counter() - t) * 1000,
                        cliques=1, geo=geo, opcoes=0)


def foto(u, nome: str):
    """Print da janela inteira (painéis + vista); com diálogo aberto, o diálogo também."""
    from pathlib import Path
    pasta = Path(u.pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    u.pe(2)
    try:
        u.j.print_janela(str(pasta / f"{nome}.png"))
        if u.raiz_dialogo is not None:
            u.raiz_dialogo.grab().save(str(pasta / f"{nome}_dialogo.png"))
    except Exception as e:                                 # a foto não pode parar o roteiro
        u.achado("foto_falhou", f"{nome}: {e}")


ATUAL: dict = {"u": None, "pasta": None}


def instalar_arquivos(pasta):
    """Caixas de arquivo do sistema (Salvar como / Abrir) bloqueariam o roteiro: viram um passo 'dialogo_arquivo'
    que aceita o nome sugerido dentro de 'pasta' (uma pessoa aceitaria o nome e clicaria Salvar)."""
    from pathlib import Path
    from PySide6.QtWidgets import QFileDialog
    ATUAL["pasta"] = Path(pasta)

    def salvar(pai=None, titulo="", sugestao="", *a, **k):
        u = ATUAL["u"]
        nome = Path(str(sugestao or "arquivo")).name or "arquivo"
        if u is not None:
            u.passos.append({"n": len(u.passos) + 1, "etapa": u._etapa, "acao": "dialogo_arquivo", "alvo": titulo,
                             "classe": "QFileDialog", "painel": "diálogo: " + str(titulo), "aba_faixa": u.aba_faixa(),
                             "x": 0, "y": 0, "w": 0, "h": 0, "dist_px": 0, "fitts_id": 0, "opcoes": 0, "t_ms": 0,
                             "cliques": 1, "teclas": 0})
        ATUAL["pasta"].mkdir(parents=True, exist_ok=True)
        return str(ATUAL["pasta"] / nome), ""

    QFileDialog.getSaveFileName = staticmethod(salvar)
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(ATUAL["pasta"]))


def esperar(u, nome: str, limite_s: float = 120.0):
    """Espera o trabalho em 2º plano (análise, verificação, relatório) — mede o tempo e se havia barra de
    progresso/aviso de que está trabalhando (Nielsen: visibilidade do estado)."""
    t = time.perf_counter()
    viu_progresso = False
    while time.perf_counter() - t < limite_s:
        u.pe(1)
        rodando = [th for th, _ in getattr(u.j, "_threads", []) if th.isRunning()]
        msg = L.norm(u.j.statusBar().currentMessage())
        viu_progresso |= any(L.visivel(b) for b in u.j.findChildren(QProgressBar)) or \
            any(k in msg for k in ("rodando", "verificando", "analisando", "gerando", "aguarde", "%"))
        if not rodando:
            break
        time.sleep(0.02)
    u.pe()
    dt = (time.perf_counter() - t) * 1000
    if dt > 1000 and not viu_progresso:
        u.achado("espera_sem_progresso", f"'{nome}': {dt / 1000:.1f} s sem barra de progresso visível")
    u.passos.append({"n": len(u.passos) + 1, "etapa": u._etapa, "acao": "espera", "alvo": nome,
                    "classe": "", "painel": "trabalho", "aba_faixa": u.aba_faixa(), "x": 0, "y": 0,
                    "w": 0, "h": 0, "dist_px": 0, "fitts_id": 0, "opcoes": 0, "t_ms": round(dt, 1),
                    "cliques": 0, "teclas": 0, "progresso": viu_progresso})


def _numero(s: str):
    s = str(s).strip().replace("\u00a0", "").split(" ")[0]
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def conferir_valor(u, w, txt: str, rotulo: str):
    """O campo ficou com o que foi digitado? (vírgula decimal recusada, valor que volta ao padrão, limite do campo)."""
    if not hasattr(w, "cleanText"):
        return
    esperado, ficou = _numero(txt), _numero(w.cleanText())
    if esperado is not None and ficou is not None and abs(ficou - esperado) > 1e-9 * max(1.0, abs(esperado)):
        u.achado("valor_nao_ficou", f"'{rotulo}': digitado {txt}, o campo ficou com {w.text()}")
