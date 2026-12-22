"""Leitura dos atalhos do SOLIDWORKS (só leitura: registro do Windows, DLL de nomes ou arquivo .sldreg).

O SOLIDWORKS guarda, por versão, em HKCU\\Software\\SolidWorks\\SOLIDWORKS <ano>:
  - Customization\\tPlate<n>\\Custom Accelerators\\AddArray\\<fVirt>_<key>: atalhos de teclado criados pelo usuário
    (fVirt = flags ACCEL do Win32, key = código de tecla virtual, cmd = ID do comando); SubArray = atalhos de
    fábrica que o usuário tirou. tPlate0/1/2 = modelos por tipo de documento (peça/montagem/desenho): usa-se a
    união, com prioridade na ordem tPlate0, 1, 2;
  - User Interface\\Settings\\Search Shortcuts: atalhos de busca (letras digitadas que chamam o comando): valor
    CommandIDs = IDs separados por espaço, e um valor por ID com o texto.
O nome do comando sai da tabela de strings de <pasta do SW>\\lang\\<idioma>\\sldresu.dll ("descrição\\nNome curto").
O .sldreg (assistente Copiar configurações do SW) é um .reg do Windows: é só lido aqui, nunca importado no registro.
Nada aqui grava no registro nem abre o SOLIDWORKS. Sem Qt: o atalho sai em texto portátil do Qt ("Ctrl+E")."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

FVIRTKEY, FNOINVERT, FSHIFT, FCONTROL, FALT = 1, 2, 4, 8, 16
PLATES = ("tPlate0", "tPlate1", "tPlate2")
ACCEL = r"Customization\{plate}\Custom Accelerators"
BUSCA = r"User Interface\Settings\Search Shortcuts"
PASTA_PADRAO = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS"

_VK = {0x08: "Backspace", 0x09: "Tab", 0x0D: "Return", 0x1B: "Esc", 0x20: "Space", 0x21: "PgUp", 0x22: "PgDown",
       0x23: "End", 0x24: "Home", 0x25: "Left", 0x26: "Up", 0x27: "Right", 0x28: "Down", 0x2D: "Ins", 0x2E: "Del",
       0x6A: "*", 0x6B: "+", 0x6D: "-", 0x6E: ".", 0x6F: "/", 0xBA: ";", 0xBB: "=", 0xBC: ",", 0xBD: "-",
       0xBE: ".", 0xBF: "/", 0xC0: "`", 0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'"}
_VK.update({0x30 + i: str(i) for i in range(10)})                       # 0–9
_VK.update({0x60 + i: str(i) for i in range(10)})                       # teclado numérico 0–9
_VK.update({0x41 + i: chr(0x41 + i) for i in range(26)})                # A–Z
_VK.update({0x70 + i: f"F{i + 1}" for i in range(24)})                  # F1–F24


@dataclass
class AtalhoSW:
    id: int                 # ID do comando no SOLIDWORKS
    nome: str               # nome curto do comando (inglês, da DLL) ou "Comando <id>"
    atalho: str             # tecla(s) em texto portátil do Qt ("Ctrl+E") ou texto de busca ("pl")
    tipo: str               # "teclado" | "busca" | "removido"


def tecla_qt(fvirt: int, key: int) -> str | None:
    """Flags ACCEL + tecla → texto portátil do Qt ("Ctrl+Alt+Shift+X"); None se a tecla não tem equivalente."""
    if fvirt & FVIRTKEY:
        nome = _VK.get(int(key))
    else:                                                   # sem FVIRTKEY a tecla é o código do caractere
        nome = chr(key).upper() if 32 < key < 127 else None
    if not nome:
        return None
    mods = [m for f, m in ((FCONTROL, "Ctrl"), (FALT, "Alt"), (FSHIFT, "Shift")) if fvirt & f]
    return "+".join(mods + [nome])


# ---- fontes: registro do Windows ou arquivo .reg/.sldreg (caminhos relativos a Software\SolidWorks) ----------
class FonteRegistro:
    """HKCU\\Software\\SolidWorks (só leitura)."""
    RAIZ = r"Software\SolidWorks"

    def _abrir(self, caminho):
        import winreg
        return winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.RAIZ + ("\\" + caminho if caminho else ""))

    def subchaves(self, caminho: str) -> list[str]:
        import winreg
        try:
            with self._abrir(caminho) as k:
                return [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        except OSError:
            return []

    def valores(self, caminho: str) -> dict:
        import winreg
        try:
            with self._abrir(caminho) as k:
                return {n: v for n, v, _ in (winreg.EnumValue(k, i) for i in range(winreg.QueryInfoKey(k)[1]))}
        except OSError:
            return {}


class FonteReg:
    """Arquivo .reg / .sldreg já lido: {caminho (minúsculo) relativo a ...\\SolidWorks: {nome: valor}}."""

    def __init__(self, chaves: dict[str, dict]):
        self.chaves = {k.lower(): v for k, v in chaves.items()}

    def subchaves(self, caminho: str) -> list[str]:
        pre = (caminho.lower() + "\\") if caminho else ""
        out, vistos = [], set()
        for k in self.chaves:
            if k.startswith(pre) and len(k) > len(pre):
                nome = k[len(pre):].split("\\")[0]
                if nome not in vistos:
                    vistos.add(nome)
                    out.append(nome)
        return out

    def valores(self, caminho: str) -> dict:
        return dict(self.chaves.get(caminho.lower(), {}))


def _relativo(caminho: str) -> str | None:
    """'HKEY_CURRENT_USER\\Software\\SolidWorks\\SOLIDWORKS 2023\\X' → 'SOLIDWORKS 2023\\X' (None se não é do SW)."""
    m = re.search(r"(?:^|\\)software\\solidworks(?:\\|$)", caminho, re.I)
    if m:
        return caminho[m.end():].strip("\\")
    m = re.search(r"(?:^|\\)(solidworks \d{4}(?:\\.*)?)$", caminho, re.I)
    return m.group(1) if m else None


def _valor_reg(txt: str):
    if txt.startswith('"'):
        return re.sub(r'\\(.)', r'\1', txt[1:txt.rfind('"')])
    if txt.lower().startswith("dword:"):
        return int(txt[6:].strip() or "0", 16)
    return txt                                              # hex(...) e afins: guardado como texto, não é usado


def ler_reg(texto: str) -> FonteReg:
    """Interpreta o texto de um .reg/.sldreg (sem importar nada no registro)."""
    linhas, buf = [], ""
    for ln in texto.splitlines():                           # junta as linhas continuadas com "\"
        ln = ln.rstrip()
        if ln.endswith("\\") and not ln.startswith("["):
            buf += ln[:-1].strip()
            continue
        linhas.append(buf + ln.strip() if buf else ln)
        buf = ""
    chaves, atual = {}, None
    for ln in linhas:
        ln = ln.strip()
        if not ln or ln.startswith(";"):
            continue
        if ln.startswith("["):
            rel = None if ln.startswith("[-") else _relativo(ln.strip("[]"))
            atual = chaves.setdefault(rel, {}) if rel is not None else None
            continue
        if atual is None:
            continue
        m = re.match(r'^(@|"((?:[^"\\]|\\.)*)")\s*=\s*(.*)$', ln)
        if m and m.group(3) != "-":
            nome = "" if m.group(1) == "@" else re.sub(r'\\(.)', r'\1', m.group(2))
            atual[nome] = _valor_reg(m.group(3).strip())
    return FonteReg(chaves)


def abrir_sldreg(caminho: str) -> FonteReg:
    """Lê um .sldreg/.reg em UTF-16 (com BOM), UTF-8 ou ANSI."""
    with open(caminho, "rb") as f:
        dados = f.read()
    if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):
        texto = dados.decode("utf-16")
    else:
        try:
            texto = dados.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = dados.decode("cp1252", "replace")
    return ler_reg(texto)


# ---- leitura dos atalhos -------------------------------------------------------------------------------------
def versoes(fonte) -> list[int]:
    """Anos das versões do SOLIDWORKS presentes na fonte, do mais novo ao mais antigo."""
    anos = {int(m.group(1)) for s in fonte.subchaves("") if (m := re.fullmatch(r"solidworks (\d{4})", s, re.I))}
    return sorted(anos, reverse=True)


def _sem_nome(i: int) -> str:
    return f"Comando {i}"


def _accel(fonte, base, sub, tipo, nomes, vistos, out):
    for plate in PLATES:
        caminho = base + "\\" + ACCEL.format(plate=plate) + "\\" + sub
        for nome_chave in fonte.subchaves(caminho):
            v = fonte.valores(caminho + "\\" + nome_chave)
            try:
                fv, key, cmd = int(v["fVirt"]), int(v["key"]), int(v["cmd"])
            except (KeyError, TypeError, ValueError):
                continue
            seq = tecla_qt(fv, key)
            marca = (seq.lower(), cmd) if tipo == "removido" else seq.lower() if seq else None
            if not seq or marca in vistos:
                continue
            vistos.add(marca)
            out.append(AtalhoSW(cmd, nomes(cmd) or _sem_nome(cmd), seq, tipo))


def ler_atalhos(fonte, ano: int, nomes=None) -> list[AtalhoSW]:
    """Atalhos de teclado, removidos e de busca de uma versão. `nomes(id)` → nome curto do comando (ou None)."""
    nomes = nomes or (lambda i: None)
    base = f"SOLIDWORKS {ano}"
    tec, rem = [], []
    _accel(fonte, base, "AddArray", "teclado", nomes, set(), tec)
    _accel(fonte, base, "SubArray", "removido", nomes, set(), rem)
    novos = {(a.atalho.lower(), a.id) for a in tec}
    rem = [a for a in rem if (a.atalho.lower(), a.id) not in novos]    # tirado e posto de volta: nada muda
    busca = []
    v = fonte.valores(base + "\\" + BUSCA)
    for s in str(v.get("CommandIDs", "")).split():
        txt = str(v.get(s, "")).strip()
        if s.isdigit() and txt:
            busca.append(AtalhoSW(int(s), nomes(int(s)) or _sem_nome(int(s)), txt, "busca"))
    return tec + busca + rem


def tem_dados(fonte, ano: int) -> bool:
    base = f"SOLIDWORKS {ano}"
    caminhos = [base + "\\" + ACCEL.format(plate=p) + "\\" + s for p in PLATES for s in ("AddArray", "SubArray")]
    return bool(fonte.valores(base + "\\" + BUSCA)) or any(fonte.subchaves(c) for c in caminhos)


def escolher_versao(fonte) -> int | None:
    """A versão mais nova com atalhos gravados (sem nenhuma com dados: a mais nova; sem SW: None)."""
    anos = versoes(fonte)
    return next((a for a in anos if tem_dados(fonte, a)), anos[0] if anos else None)


# ---- nomes dos comandos (DLL de recursos do SOLIDWORKS) ------------------------------------------------------
def pasta_instalacao(ano: int | None) -> str | None:
    """Pasta do SOLIDWORKS (HKLM ...\\SOLIDWORKS <ano>\\Setup "SolidWorks Folder"; senão a pasta padrão)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\SolidWorks") as raiz:
            subs = [winreg.EnumKey(raiz, i) for i in range(winreg.QueryInfoKey(raiz)[0])]
        anos = sorted((s for s in subs if re.fullmatch(r"SOLIDWORKS \d{4}", s)), reverse=True)
        if ano is not None and f"SOLIDWORKS {ano}" in anos:
            anos.remove(f"SOLIDWORKS {ano}")
            anos.insert(0, f"SOLIDWORKS {ano}")
        for s in anos:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\SolidWorks\{s}\Setup") as k:
                    p = winreg.QueryValueEx(k, "SolidWorks Folder")[0]
                if p and os.path.isdir(p):
                    return p
            except OSError:
                continue
    except (ImportError, OSError):
        pass
    return PASTA_PADRAO if os.path.isdir(PASTA_PADRAO) else None


def dll_nomes(pasta: str | None) -> str | None:
    """lang\\english\\sldresu.dll (ou a de outro idioma instalado)."""
    if not pasta:
        return None
    lang = os.path.join(pasta, "lang")
    idiomas = ["english"] + (sorted(os.listdir(lang)) if os.path.isdir(lang) else [])
    for idi in idiomas:
        p = os.path.join(lang, idi, "sldresu.dll")
        if os.path.isfile(p):
            return p
    return None


def nome_curto(texto: str) -> str:
    """'descrição\\nNo&me curto' → 'Nome curto'."""
    return texto.split("\n")[-1].replace("&", "").strip()


def leitor_dll(caminho: str | None):
    """Função id → nome curto lendo a tabela de strings da DLL (ctypes, como arquivo de dados: nada é executado)."""
    if not caminho or os.name != "nt":
        return lambda i: None
    import ctypes
    from ctypes import wintypes
    k32, u32 = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32")
    k32.LoadLibraryExW.restype = wintypes.HMODULE
    k32.LoadLibraryExW.argtypes = [wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD]
    u32.LoadStringW.argtypes = [wintypes.HMODULE, wintypes.UINT, wintypes.LPWSTR, ctypes.c_int]
    h = k32.LoadLibraryExW(caminho, None, 0x22)            # LOAD_LIBRARY_AS_DATAFILE | AS_IMAGE_RESOURCE
    if not h:
        return lambda i: None
    cache = {}

    def nome(i: int) -> str | None:
        if i not in cache:
            b = ctypes.create_unicode_buffer(2048)
            n = u32.LoadStringW(h, int(i), b, 2048)
            cache[i] = (nome_curto(b.value[:n]) or None) if n else None
        return cache[i]
    return nome


def ler_maquina(fonte=None, nomes=None):
    """(ano, atalhos) do SOLIDWORKS deste computador; None se não há SOLIDWORKS no registro do usuário."""
    fonte = fonte or FonteRegistro()
    ano = escolher_versao(fonte)
    if ano is None:
        return None
    if nomes is None:
        nomes = leitor_dll(dll_nomes(pasta_instalacao(ano)))
    return ano, ler_atalhos(fonte, ano, nomes)


def ler_arquivo(caminho: str, nomes=None):
    """(ano, atalhos) de um .sldreg; nomes pela DLL do SW deste computador, se houver. None se não tem SW."""
    fonte = abrir_sldreg(caminho)
    ano = escolher_versao(fonte)
    if ano is None:
        return None
    if nomes is None:
        nomes = leitor_dll(dll_nomes(pasta_instalacao(ano)))
    return ano, ler_atalhos(fonte, ano, nomes)
