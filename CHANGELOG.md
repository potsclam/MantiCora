# Histórico público

## 0.7.27

- Ao excluir documentos e pastas, o MantiCora grava a cópia na lixeira e salva a biblioteca em segundo plano. A interface deixa de aguardar a compactação completa.
- A lista de pastas passa por uma atualização a menos a cada exclusão.

## 0.7.26

- Anotações nas montagens, remoção reversível de leituras e nova montagem com as fontes restantes.
- Consulta às Releases do GitHub e download automático com verificação de tamanho e SHA-256. Instalação manual.
- Atualização da versão 0.7.25 testada em ambiente isolado no Windows.

## 0.7.25 — publicação preliminar do código

- Integração dos recursos de edição, biblioteca e análises descritos no README.
- Correção da origem da seleção: biblioteca lateral ou tabela central para MAFFT e demais análises.
- Montagem guiada por referência via BLASTn, separada de CAP3 de novo.
- Identidade visual fornecida pelo autor e documentação atualizada.
- Nesta preparação pública: motores/instaladores/dados pessoais excluídos, integração CAP3 preservada e empacotamento de motores desabilitado.

A pasta foi preparada em 11/12/2026. A tag `v0.7.25` ainda deve ser criada no momento da publicação; nenhuma release remota foi publicada por esta preparação.

## Revisão do código em 12/12/2026

- Anotações projetadas nas leituras, incluindo orientação reversa, gaps e níveis para sobreposições.
- Remoção de leituras com Ctrl/Shift, Delete e menu contextual; consenso/cobertura recalculados, desfazer/refazer persistentes.
- Refazer montagem com fontes restantes e revisão de parâmetros, preservando resultados anteriores.
- Sete testes novos, incluindo criação dos controles Tk, seleção, anotações, salvamento e formulário de nova montagem.
- Sem novo instalador e sem inclusão de motores externos.

