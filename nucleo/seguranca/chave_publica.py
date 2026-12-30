"""Chave PÚBLICA Ed25519 das versões oficiais do OpenFriM (32 bytes em base64).

Só a pública fica aqui (no repositório e no programa). A PRIVADA, que assina o pacote do release e o manifesto
(ferramentas/assinar_release.py), fica FORA do repositório: variável de ambiente OPENFRIM_CHAVE_RELEASE (caminho
do .pem) ou ~/.openfrim-dev/release_ed25519.pem, cifrada com senha (OPENFRIM_CHAVE_SENHA) se quiser.

Para criar o par de chaves (uma vez, pelo mantenedor):
    python -P ferramentas/assinar_release.py --gerar-par
grava a privada em ~/.openfrim-dev/release_ed25519.pem (nunca dentro do repositório) e escreve a pública abaixo;
depois recompile o instalador (python -P ferramentas/gerar_instalador.py), que embute esta mesma chave.

A pública também fica ao lado da privada, em ~/.openfrim-dev/release_ed25519.pub.pem (PEM SubjectPublicKeyInfo);
testes/test_seguranca_chave_release.py confere que a chave abaixo é a desse arquivo.
Vazia = nenhuma atualização é aceita (o instalador de produção nem compila)."""
CHAVE_PUBLICA = "vEAaxFmrVtHS1uPc8H7a0hLa6J0B8X0819LWILID+Qw="   # base64 dos 32 bytes da chave pública Ed25519
