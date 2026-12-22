# Segurança

Não descreva uma vulnerabilidade em uma issue pública. Use **Report a vulnerability** na
[aba Security](https://github.com/oyogi/crivo/security). Se o botão não aparecer, abra uma
issue pedindo apenas um contato privado. As correções entram na versão mais recente.

| Ponto sensível | Proteção |
|---|---|
| Modelo em pickle, que executa código ao ser carregado | O download confere o SHA-256 da release. Use `--model` só com arquivos de confiança. |
| Demo local | Atende só em `127.0.0.1`, limita o corpo a 32 KiB e não grava os textos. |
