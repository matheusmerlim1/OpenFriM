"""Importar atalhos do SOLIDWORKS (registro/.sldreg, nomes da DLL) e a caixa Procurar comando.

Tudo com registro FALSO (.sldreg de exemplo e FonteReg) e nomes falsos: nada depende do SOLIDWORKS instalado e
nada é gravado no registro. Só o último teste lê a máquina real (só leitura) e é pulado sem SOLIDWORKS."""
import os

import pytest

from nucleo import atalhos_sw as SW
from nucleo.atalhos_sw_mapa import MAPA, equivalente, previa

NOMES = {32873: "Line", 32817: "Plane", 32885: "Circle", 33594: "Normal To", 32775: "Extruded Cut",
         33065: "Mate", 34118: "Redraw", 32884: "Sketch", 32803: "Delete", 32862: "Smart Dimension"}
nomes = NOMES.get

BASE = r"HKEY_CURRENT_USER\Software\SolidWorks\SOLIDWORKS 2023"
ACC = BASE + r"\Customization\tPlate{}\Custom Accelerators\{}\{}"
SLDREG = "\r\n".join([
    "Windows Registry Editor Version 5.00", "",
    r"[HKEY_CURRENT_USER\Software\SolidWorks\SOLIDWORKS 2024\General]", '"Qualquer"="1"', "",
    f"[{ACC.format(0, 'AddArray', '3_67')}]", '"fVirt"=dword:00000003', '"key"=dword:00000043',
    '"cmd"=dword:00008075', "",                                                    # C → Circle
    f"[{ACC.format(0, 'AddArray', '11_69')}]", '"fVirt"=dword:0000000b', '"key"=dword:00000045',
    '"cmd"=dword:00008007', "",                                                    # Ctrl+E → Extruded Cut
    f"[{ACC.format(0, 'AddArray', '7_77')}]", '"fVirt"=dword:00000007', '"key"=dword:0000004d',
    '"cmd"=dword:00008129', "",                                                    # Shift+M → Mate
    f"[{ACC.format(0, 'AddArray', '3_46')}]", '"fVirt"=dword:00000003', '"key"=dword:0000002e',
    '"cmd"=dword:00008023', "",                                                    # Delete → Delete
    f"[{ACC.format(1, 'AddArray', '3_67')}]", '"fVirt"=dword:00000003', '"key"=dword:00000043',
    '"cmd"=dword:000080e4', "",                                                    # C noutro modelo: perde p/ tPlate0
    f"[{ACC.format(0, 'SubArray', '3_46')}]", '"fVirt"=dword:00000003', '"key"=dword:0000002e',
    '"cmd"=dword:00008023', "",                                                    # tirado e posto de volta
    f"[{ACC.format(0, 'SubArray', '11_56')}]", '"fVirt"=dword:0000000b', '"key"=dword:00000038',
    '"cmd"=dword:0000833a', "",                                                    # Ctrl+8 Normal To removido
    f"[{ACC.format(0, 'SubArray', '11_82')}]", '"fVirt"=dword:0000000b', '"key"=dword:00000052',
    '"cmd"=dword:00008546', "",                                                    # Ctrl+R Redraw removido
    rf"[{BASE}\User Interface\Settings\Search Shortcuts]",
    '"CommandIDs"="32817 32873 33065 "', '"32817"="pl"', '"32873"="l"', '"33065"="ma"', ""])


@pytest.fixture()
def sldreg(tmp_path):
    p = tmp_path / "config.sldreg"
    p.write_bytes(b"\xff\xfe" + SLDREG.encode("utf-16-le"))      # como o SW grava (UTF-16)
    return str(p)


def test_tecla_qt_flags_e_teclas():
    assert SW.tecla_qt(11, 69) == "Ctrl+E"
    assert SW.tecla_qt(3, 46) == "Del"
    assert SW.tecla_qt(7, 77) == "Shift+M"
    assert SW.tecla_qt(1 | 4 | 16, ord("X")) == "Alt+Shift+X"
    assert SW.tecla_qt(1 | 8 | 16 | 4, 0x70) == "Ctrl+Alt+Shift+F1"
    assert [SW.tecla_qt(3, k) for k in (0x21, 0x22, 0x24, 0x23, 0x2D, 0x25, 0x28, 0x7B, 0x38, 0xBD)] == \
        ["PgUp", "PgDown", "Home", "End", "Ins", "Left", "Down", "F12", "8", "-"]
    assert SW.tecla_qt(2, ord("a")) == "A"                      # sem FVIRTKEY: código do caractere
    assert SW.tecla_qt(3, 0xFF) is None                         # tecla sem equivalente


def test_texto_e_o_portatil_do_qt():
    QtGui = pytest.importorskip("PySide6.QtGui")
    K = QtGui.QKeySequence
    for fv, k in ((11, 69), (3, 46), (21, 88), (29, 0x70), (3, 0x22), (9, 0xBB)):
        s = SW.tecla_qt(fv, k)
        assert K(s).toString(K.PortableText) == s


def test_sldreg_le_teclado_removidos_e_busca(sldreg):
    fonte = SW.abrir_sldreg(sldreg)
    assert SW.versoes(fonte) == [2024, 2023]
    assert SW.escolher_versao(fonte) == 2023                   # 2024 sem atalhos: fica a mais nova COM dados
    ats = SW.ler_atalhos(fonte, 2023, nomes)
    por = {(a.tipo, a.atalho): a for a in ats}
    assert por[("teclado", "C")].nome == "Circle"               # tPlate0 ganha do tPlate1
    assert por[("teclado", "Ctrl+E")].nome == "Extruded Cut" and por[("teclado", "Shift+M")].id == 33065
    assert ("removido", "Del") not in por                       # tirado e posto de volta: nada muda
    assert por[("removido", "Ctrl+8")].nome == "Normal To" and por[("removido", "Ctrl+R")].nome == "Redraw"
    assert [(a.atalho, a.nome) for a in ats if a.tipo == "busca"] == [("pl", "Plane"), ("l", "Line"), ("ma", "Mate")]
    assert sum(a.tipo == "teclado" for a in ats) == 4


def test_sem_nome_na_dll_usa_o_id_e_o_mapa_pelo_id():
    fonte = SW.FonteReg({r"SOLIDWORKS 2022\User Interface\Settings\Search Shortcuts":
                         {"CommandIDs": "32817 ", "32817": "pl"}})
    (a,) = SW.ler_atalhos(fonte, 2022, None)
    assert a.nome == "Comando 32817" and equivalente(a.id, a.nome) == "Ferramentas/Plano"


def test_ler_maquina_sem_solidworks_e_com_registro_falso():
    assert SW.ler_maquina(SW.FonteReg({}), nomes) is None
    ano, ats = SW.ler_maquina(SW.FonteReg({r"SOLIDWORKS 2021\User Interface\Settings\Search Shortcuts":
                                           {"CommandIDs": "32873", "32873": "l"}}), nomes)
    assert ano == 2021 and ats[0].nome == "Line"


def test_reg_continuacao_aspas_e_chave_removida():
    f = SW.ler_reg('REGEDIT4\n[HKEY_CURRENT_USER\\Software\\SolidWorks\\SOLIDWORKS 2023\\X]\n"a\\"b"="c:\\\\x"\n'
                   '"h"=hex:01,\\\n  02\n[-HKEY_CURRENT_USER\\Software\\SolidWorks\\SOLIDWORKS 2023\\Y]\n"z"="1"\n')
    assert f.valores(r"SOLIDWORKS 2023\X") == {'a"b': "c:\\x", "h": "hex:01,02"}
    assert f.valores(r"SOLIDWORKS 2023\Y") == {}


def test_mapa_pelo_nome_e_filtrado_pelos_comandos_existentes():
    assert equivalente(1, "Structural Member") == "Ferramentas/Membro estrutural"
    assert equivalente(1, "&Trim Entities") == "Ferramentas/Aparar"
    assert equivalente(33594, "Normal To").endswith("/Normal a")
    assert equivalente(1, "Mate") is None
    assert equivalente(1, "Line", {"Ferramentas/Plano"}) is None


def test_previa_situacoes():
    A = SW.AtalhoSW
    mapa = {"Ferramentas/Linha": "L", "Ferramentas/Círculo": "", "Arquivo/Exportar": "Ctrl+E", "Ferramentas/Corte": "",
            "Vista › Orientação (como no SOLIDWORKS)/Normal a": "Ctrl+8", "Ferramentas/Plano": ""}
    ats = [A(32873, "Line", "L", "teclado"), A(32885, "Circle", "C", "teclado"),
           A(32775, "Extruded Cut", "Ctrl+E", "teclado"), A(33065, "Mate", "Ctrl+M", "teclado"),
           A(32817, "Plane", "pl", "busca"), A(32873, "Line", "l", "busca"),
           A(33594, "Normal To", "Ctrl+8", "removido"), A(34118, "Redraw", "Ctrl+R", "removido")]
    pv = {(p.tipo, p.atalho): p for p in previa(ats, mapa, {"l": "Ferramentas/Linha"}, {"Arquivo/Exportar": "Exportar"})}
    assert pv[("teclado", "L")].acao is None and "já é" in pv[("teclado", "L")].situacao
    assert pv[("teclado", "C")].acao == "definir" and pv[("teclado", "C")].marcado
    cf = pv[("teclado", "Ctrl+E")]
    assert cf.acao == "definir" and not cf.marcado and "“Exportar”" in cf.situacao and "conflito" in cf.situacao
    assert pv[("teclado", "Ctrl+M")].chave is None and pv[("teclado", "Ctrl+M")].acao is None
    assert pv[("busca", "pl")].acao == "busca" and pv[("busca", "l")].acao is None
    assert pv[("removido", "Ctrl+8")].acao == "limpar" and pv[("removido", "Ctrl+R")].acao is None


def test_mapa_so_aponta_comandos_que_existem_na_janela():
    """Chaves do mapa = comandos do diálogo de atalhos (se um comando for renomeado, o mapa tem de acompanhar)."""
    pytest.importorskip("pyvistaqt")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interface.app import Janela
    from interface.atalhos import coletar
    j = Janela(fora_da_tela=True)
    try:
        chaves = {c.chave for c in coletar(j)}
        assert set(MAPA) - chaves == set()
    finally:
        j.modificado = False
        j.close()


def test_maquina_real_so_leitura():
    """Opcional: lê o SOLIDWORKS desta máquina (registro e DLL, só leitura)."""
    if os.name != "nt":
        pytest.skip("só no Windows")
    r = SW.ler_maquina()
    if r is None:
        pytest.skip("SOLIDWORKS não instalado")
    ano, ats = r
    assert ano >= 2000 and all(a.tipo in ("teclado", "busca", "removido") and a.atalho for a in ats)


def test_delete_do_sw_nao_vira_atalho_de_janela():
    """Del já age conforme o foco (árvore, vista, esboço): o Delete do SW não pode tomar a tecla para um comando."""
    assert equivalente(32803, "Delete") is None
