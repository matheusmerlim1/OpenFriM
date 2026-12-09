"""Prints de referência do SOLIDWORKS para comparar com a interface do programa (pedido de 09/dez: "tirar prints do
solidworks e ver como é a interface para ajustar o programa").

Só usa uma instância PRÓPRIA (aberta por "Gerador de modelo 3D do Navis Works/testes/sw_instancias.py abrir"), nunca a
do usuário. A janela fica no canto inferior direito (lugar combinado), com a maior parte fora da tela, e é capturada
inteira com PrintWindow — não tapa o trabalho do usuário.

Uso:  python ferramentas/sw_referencia.py PID [pasta_saida]
Saída: referencia_sw/NN_nome.png (local, fora do git)."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pythoncom
import win32con
import win32gui
import win32process
import win32ui
from win32com.client import VARIANT
from win32com.client import Dispatch  # noqa: F401

GERADOR = Path(__file__).resolve().parents[2] / "Gerador de modelo 3D do Navis Works"
sys.path.insert(0, str(GERADOR))
sys.path.insert(0, str(GERADOR / "testes"))

POS = (1268, 552)            # canto inferior direito do monitor principal (combinado com o usuário)
TAM = (1600, 1000)           # o resto fica fora da tela: o PrintWindow captura a janela inteira


def janela_do_pid(pid: int) -> int | None:
    achadas = []

    def cb(h, _):
        if win32process.GetWindowThreadProcessId(h)[1] == pid and win32gui.GetParent(h) == 0 and \
                win32gui.GetWindowText(h).startswith("SOLIDWORKS") and win32gui.GetClassName(h).startswith("Afx:"):
            achadas.append(h)
        return True
    win32gui.EnumWindows(cb, None)
    return achadas[0] if achadas else None


def posicionar(h):
    import ctypes
    if ctypes.windll.user32.IsZoomed(h):
        win32gui.ShowWindow(h, win32con.SW_SHOWNOACTIVATE)
    win32gui.SetWindowPos(h, 0, POS[0], POS[1], TAM[0], TAM[1],
                          win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE)


def capturar(h, arq: Path):
    """PrintWindow com PW_RENDERFULLCONTENT (2): pega a janela inteira, inclusive a parte fora da tela."""
    import ctypes
    from PIL import Image
    l, t, r, b = win32gui.GetWindowRect(h)
    w, hh = r - l, b - t
    hdc = win32gui.GetWindowDC(h)
    dc = win32ui.CreateDCFromHandle(hdc)
    mem = dc.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(dc, w, hh)
    mem.SelectObject(bmp)
    ctypes.windll.user32.PrintWindow(h, mem.GetSafeHdc(), 2)
    info = bmp.GetInfo()
    img = Image.frombuffer("RGB", (info["bmWidth"], info["bmHeight"]), bmp.GetBitmapBits(True), "raw", "BGRX", 0, 1)
    arq.parent.mkdir(parents=True, exist_ok=True)
    img.save(arq)
    win32gui.DeleteObject(bmp.GetHandle())
    mem.DeleteDC()
    dc.DeleteDC()
    win32gui.ReleaseDC(h, hdc)
    return arq


def main(pid: int, saida: Path):
    from nwd2sw.sw import api
    import sw_instancias
    if pid not in sw_instancias.ler():
        raise SystemExit(f"PID {pid} não é uma instância minha (registro do sw_instancias): não uso")
    sw = api.conectar_sem_mover(pid)
    h = janela_do_pid(pid)
    if h is None:
        raise SystemExit("janela não encontrada")
    posicionar(h)
    if not win32gui.IsWindowVisible(h):
        sw.Visible = True                          # aberta escondida: mostra já no canto combinado
        posicionar(h)
    sw.SetUserPreferenceToggle(10, False)          # swInputDimValOnCreate: sem caixa Modificar (não trava a automação)
    n = [0]

    def foto(nome, espera=1.5):
        time.sleep(espera)
        n[0] += 1
        arq = capturar(h, saida / f"{n[0]:02d}_{nome}.png")
        print("print:", arq)

    modelo = sw.GetUserPreferenceStringValue(8)    # swDefaultTemplatePart
    doc = sw.NewDocument(modelo, 0, 0, 0)
    sw.ActivateDoc3(doc.GetTitle, False, 0, VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0))
    foto("peca_nova", 3)
    ext, skm = doc.Extension, doc.SketchManager
    nada = VARIANT(pythoncom.VT_DISPATCH, None)
    doc.ClearSelection2(True)
    skm.InsertSketch(True)                          # Esboço sem plano selecionado: pede o plano
    foto("esboco_sem_plano_pede_plano", 2.5)
    skm.InsertSketch(True)
    doc.ClearSelection2(True)
    ext.SelectByID2("Front Plane", "PLANE", 0, 0, 0, False, 0, nada, 0)
    skm.InsertSketch(True)
    foto("esboco_no_plano_frontal")
    l1 = skm.CreateLine(0, -0.0635, 0, 0, 0.0635, 0)
    l2 = skm.CreateLine(0, 0, 0, 0.022352, 0, 0)
    skm.CreateCenterLine(0.017526, -0.026543, 0, 0.017526, 0.026543, 0)
    doc.ViewZoomtofit2()
    foto("linhas")
    doc.ClearSelection2(True)
    l1.Select4(False, nada)
    doc.AddDimension2(-0.03, 0, 0)
    doc.ClearSelection2(True)
    l2.Select4(False, nada)
    doc.AddDimension2(0.011, 0.012, 0)
    doc.ClearSelection2(True)
    doc.ViewZoomtofit2()
    foto("cotas")
    l1.Select4(False, nada)
    foto("linha_selecionada")
    doc.ClearSelection2(True)
    skm.InsertSketch(True)                          # sai do esboço
    foto("fora_do_esboco")
    sw.CloseDoc(doc.GetTitle)




SW_SKETCH, SW_LINE, SW_SMART_DIM, SW_NORMAL_TO = 45, 43, 38, 169


def esc(h):
    for msg in (win32con.WM_KEYDOWN, win32con.WM_KEYUP):
        win32gui.PostMessage(h, msg, win32con.VK_ESCAPE, 0)


def comandos_da_interface(pid: int, saida: Path):
    """Comandos como clicados na interface (RunCommand): Esboço sem plano (pede o plano), Esboço no plano (Normal a
    automático), Linha (PropertyManager Inserir linha), Cota inteligente (ajuda na barra de status)."""
    from nwd2sw.sw import api
    import sw_instancias
    if pid not in sw_instancias.ler():
        raise SystemExit(f"PID {pid} não é minha")
    sw = api.conectar_sem_mover(pid)
    h = janela_do_pid(pid)
    posicionar(h)
    sw.SetUserPreferenceToggle(10, False)
    n = [10]

    def foto(nome, espera=2.0):
        time.sleep(espera)
        n[0] += 1
        print("print:", capturar(h, saida / f"{n[0]:02d}_{nome}.png"))

    doc = sw.NewDocument(sw.GetUserPreferenceStringValue(8), 0, 0, 0)
    nada = VARIANT(pythoncom.VT_DISPATCH, None)
    doc.ClearSelection2(True)
    sw.RunCommand(SW_SKETCH, "")
    foto("ui_esboco_pede_plano", 3)
    esc(h)
    time.sleep(1)
    doc.Extension.SelectByID2("Front Plane", "PLANE", 0, 0, 0, False, 0, nada, 0)
    foto("ui_plano_selecionado")
    sw.RunCommand(SW_SKETCH, "")
    foto("ui_esboco_no_plano", 3)
    sw.RunCommand(SW_LINE, "")
    foto("ui_ferramenta_linha")
    esc(h)
    skm = doc.SketchManager
    skm.CreateLine(0, -0.0635, 0, 0, 0.0635, 0)
    skm.CreateLine(0, 0, 0, 0.022352, 0, 0)
    doc.ClearSelection2(True)
    sw.RunCommand(SW_SMART_DIM, "")
    foto("ui_cota_inteligente")
    esc(h)
    sw.CloseDoc(doc.GetTitle)


if __name__ == "__main__":
    # python ferramentas/sw_referencia.py PID [api|ui]
    pythoncom.CoInitialize()
    pid = int(sys.argv[1])
    saida = Path(__file__).resolve().parents[1] / "referencia_sw"
    (comandos_da_interface if (sys.argv[2:] or ["api"])[0] == "ui" else main)(pid, saida)
