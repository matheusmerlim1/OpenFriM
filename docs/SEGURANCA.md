# Segurança do OpenFriM

Resumo do que o programa protege e de como as versões oficiais são assinadas.

## Versões e atualização assinadas

- Cada release publica o pacote (`OpenFriM-windows.zip`) e o manifesto do programa com um arquivo `.sig` ao lado
  (formato `OpenFriM-assinatura-1`: nome, SHA-256 e assinatura **Ed25519** desses dados).
- A **chave pública** fica no código (`nucleo/seguranca/chave_publica.py`) e é embutida no instalador.
  A verificação é feita em Python puro (`nucleo/seguranca/ed25519.py`) e, no instalador, em C#.
- O programa confere a assinatura antes de chamar o instalador; o instalador confere de novo e só então extrai.
  Pacote sem assinatura, com assinatura de outro arquivo ou adulterado é recusado e nada é instalado.
- Na extração, caminho absoluto ou com `..` (zip-slip) é recusado.
- Ao abrir, o programa confere em 2º plano os arquivos instalados contra o manifesto assinado.

### Onde fica a chave privada

A chave **privada** nunca entra no repositório: fica em `~/.openfrim-dev/release_ed25519.pem`, fora do
repositório (ou no caminho da variável `OPENFRIM_CHAVE_RELEASE`; senha opcional em `OPENFRIM_CHAVE_SENHA`).
`ferramentas/assinar_release.py` recusa usar uma chave que esteja dentro do repositório, e os testes conferem que
nenhum `.pem` foi versionado. Os testes de assinatura usam pares de chaves gerados na hora.

## Caches em disco

Resultados, verificações e figuras guardados em disco levam um selo **HMAC-SHA256** com uma chave local aleatória
(`~/.openfrim/chave_cache`, criada na 1ª vez). Arquivo sem selo, de outra máquina ou alterado é ignorado antes de
qualquer `pickle.loads` — um cache copiado de fora não executa código.

## Arquivos abertos pelo usuário

- **.$2k / .s2k** (`nucleo/sap/entrada_valida.py`): arquivo acima de 1 GiB não é lido; arquivo sem nenhuma tabela
  `TABLE:` (lixo, binário) é recusado; número `nan`/`inf` em campo numérico, campo ausente ou texto onde se espera
  número dão mensagem com tabela, registro e campo. A abertura falha inteira: nada é gravado e o modelo aberto
  continua como estava.
- **Modelo de folha (.json)** do detalhamento: limite de tamanho, tipos conferidos e números finitos.
- Programas externos (OpenSees, Code_Aster, SOLIDWORKS, git) são chamados com lista de argumentos, sem shell;
  nomes de combinação viram nomes de arquivo só com letras, números, `-`, `_` e espaço.
- O código não usa `eval`/`exec` nem `pickle` de dados que não passaram pelo selo.

## Versão web (docs/app)

O modelo aberto na página não sai do navegador. O texto vindo do modelo é posto na página só com `textContent`
(nunca `innerHTML`). O Python da página (Pyodide) é baixado do CDN jsDelivr.

## Como relatar um problema

Abra uma *issue* no repositório descrevendo o problema sem anexar dados de cliente.
