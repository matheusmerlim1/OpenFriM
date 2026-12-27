"""Camada de apresentação (PySide6 + PyVista): janela principal, esboço, painéis, diálogos e vistas."""
from interface import pyside_linecache as _PL

_PL.instalar()          # r47: a fonte dos módulos que o PySide6 confere não fica no linecache (~41 MB na abertura)
