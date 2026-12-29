"""Estado de edição do detalhamento (o que o usuário ajustou na tela) e onde ele fica guardado.

Só as edições são guardadas — o desenho é refeito do modelo a cada vez, então, se o modelo mudar, as vistas se
atualizam e as edições continuam valendo para o que ainda existe (cotas pelo id, balões pela chave do item):
    formato        — "A0" … "A4", "A3R" = retrato (None = padrão A3) — o das folhas sem formato próprio
    folhas         — [{"id", "tipo", "nome", "formato", "escala"}] abas de folha (nucleo/detalhe/folhas; [] = as 2
                     automáticas)
    vistas_usuario — [{"id", "tipo", "folha", "pos", "pai"}] vistas inseridas (nucleo/detalhe/folhas)
    cotas_usuario  — [{"id", "vista", "tipo", "nos", ...}] cotas da Cota inteligente (nucleo/detalhe/cotas_usuario)
    modelos        — {nome: modelo de folha} usados nas folhas ("modelo" do registro da folha) — vão junto com o
                     projeto (nucleo/detalhe/modelos_folha)
    carimbo        — {campo: texto} (escala, folha e peso: automáticos se não escritos)
    vistas         — {vista: {"pos": [x, y] centro no papel, "escala": n de 1:n, "titulo", "ocultas": [barras],
                     "apagada", "alinhada"}}
    cotas          — {id: {"lado": afastamento (mm), "texto": texto escrito, "oculta": bool}}
    baloes         — {chave do item: {"pos": [x, y] relativo à vista, "oculto": bool}}
    baloes_usuario — [{"id", "vista", "barra", "pos", "ponta"}] balões colocados clicando numa barra
    notas          — [{"id", "folha" (id da folha), "pos", "texto", "gerais": bloco NOTAS GERAIS}]
    chamadas       — [{"id", "folha", "tipo" (detalhe | nota | corte | solda), "ponta", "pos", "texto", "numero",
                     "cor", "contorno"}]
                     (nucleo/detalhe/chamadas)
    opcoes         — {"cores": perfis coloridos por família, "rotulos": item e comprimento nas barras do pórtico,
                      "eixo": lista com o comprimento entre nós (sem: o de corte, nucleo/detalhe/comprimento_corte),
                      "ocultas": linhas ocultas das ortogonais — removidas (padrão), tracejadas, visiveis}
Gravado no .$2k do projeto (m.detalhamento) na tabela própria OPENSEES INTERFACE - DETALHAMENTO, em pedaços de JSON
codificados (%XX, prefixo "~", como os títulos da vista: o leitor do .$2k separa campos por espaço). O SAP2000
ignora a tabela; arquivo antigo, sem ela, abre sem edições.

Preferências do usuário (não do projeto): os textos padrão do carimbo (ex.: desenhado por) — em
~/.openfrim/detalhamento.json (OPENFRIM_DETALHE_PREFS muda o arquivo; os testes usam um temporário). A assinatura
NÃO fica aqui: é a protegida por senha (nucleo/assinatura_senha), pedida a cada exportação."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from urllib.parse import quote, unquote

TABELA = "OPENSEES INTERFACE - DETALHAMENTO"
PEDACO = 180


def novo() -> dict:
    return {"v": 1, "formato": None, "carimbo": {}, "vistas": {}, "cotas": {}, "baloes": {}, "baloes_usuario": [],
            "notas": [], "folhas": [], "vistas_usuario": [], "cotas_usuario": [], "modelos": {},
            "chamadas": [], "opcoes": {}}


def normalizar(d) -> dict:
    """Estado completo (chaves que faltam com o padrão; tipos errados descartados)."""
    out = novo()
    if isinstance(d, dict):
        for k, v in d.items():
            if k in out and isinstance(v, type(out[k])) or (k == "formato" and isinstance(v, str)):
                out[k] = v
    return out


def do_modelo(m) -> dict:
    """m.detalhamento (criado se faltar)."""
    d = getattr(m, "detalhamento", None)
    if not isinstance(d, dict) or "baloes" not in d:
        d = normalizar(d)
        m.detalhamento = d
    for k, v in novo().items():                      # estado de versão anterior: chaves novas
        d.setdefault(k, v)
    return d


def copia(d: dict) -> dict:
    return copy.deepcopy(d)


def vazio(d) -> bool:
    return normalizar(d) == novo()


def linhas_s2k(m) -> list[dict]:
    d = getattr(m, "detalhamento", None)
    if not d or vazio(d):
        return []
    txt = json.dumps(normalizar(d), ensure_ascii=False, separators=(",", ":"))
    return [{"Parte": k + 1, "Dados": "~" + quote(txt[i:i + PEDACO], safe="")}
            for k, i in enumerate(range(0, len(txt), PEDACO))]


def ler_s2k(m, linhas) -> None:
    """Junta os pedaços na ordem; texto inválido = sem edições (o desenho sai automático)."""
    partes = []
    for r in linhas or []:
        try:
            k = int(float(r.get("Parte")))
        except (TypeError, ValueError):
            continue
        s = str(r.get("Dados") or "")
        partes.append((k, unquote(s[1:]) if s.startswith("~") else s))
    if not partes:
        return
    try:
        m.detalhamento = normalizar(json.loads("".join(p for _, p in sorted(partes))))
    except ValueError:
        m.detalhamento = novo()


# ---- preferências do usuário -----------------------------------------------------------------------------------
def arquivo_prefs() -> Path:
    alt = os.environ.get("OPENFRIM_DETALHE_PREFS")
    return Path(alt) if alt else Path.home() / ".openfrim" / "detalhamento.json"


def prefs() -> dict:
    try:
        d = json.loads(arquivo_prefs().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_prefs(d: dict) -> None:
    p = arquivo_prefs()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
