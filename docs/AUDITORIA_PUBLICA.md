# Auditoria da preparação pública — 0.7.25

Atualizado em 12/12/2026. Escopo: a pasta de código preparada para GitHub, não a aprovação jurídica de um instalador completo.

## Conteúdo e privacidade

- Mantidos os módulos públicos e adicionada a edição de montagens. Os módulos alterados foram sincronizados com a árvore de desenvolvimento; scripts públicos de distribuição conservam suas restrições próprias.
- Inclusão por lista permitida: código próprio, scripts de distribuição, requisitos, guias atuais, recursos visuais e avisos de licença.
- Excluídos motores, executáveis, DLLs, wheels, instaladores, bancos SQLite, análises, importações, backups, snapshots, projetos e histórico da pasta privada.
- Histórico Git começa vazio, sem commit nem remoto. Não foi copiado histórico de desenvolvimento.
- Verificação por padrões não encontrou caminhos pessoais Windows, chaves privadas ou formatos comuns de tokens nas entradas públicas. Isso não é uma garantia de detecção de todos os segredos possíveis.
- Nomes de amostras e dados experimentais da biblioteca não foram importados. Créditos de Matheus Potsclam Barro e contatos/URLs institucionais contidos em avisos de terceiros são intencionais.
- PNGs: somente perfil de cor, DPI e identificação do software no original; não foi encontrado campo de GPS/câmera ou caminho pessoal. O original do autor foi mantido. A composição descartada manticora-art.png não foi incluída.

## Licenças e fontes

Código próprio mantém LICENSE GPL-3.0-only e autoria. Todos os módulos principais tinham cabeçalho SPDX. As artes são creditadas separadamente; não foi atribuída uma nova licença a elas sem decisão do autor.

Foram conferidos 22 arquivos-fonte Python disponíveis no arquivo local de fontes: hashes iguais ao manifesto de obtenção. Catálogo público em fontes-dependencias.json. Não foram copiados esses arquivos-fonte de terceiros para o repositório.

Foram reconferidos os 67 avisos de licença inventariados contra os arquivos locais/materiais do pacote 0.7.25: todos presentes e com hash correspondente. O repositório preserva 114 arquivos de avisos no total, considerando os textos adicionais existentes no inventário. A lista de hashes está em DEPENDENCIAS.json. Um hash de licença não prova a correspondência do código-fonte de um executável.

**Resultado para a entrega atual:** nenhum componente binário de terceiros é incorporado. Os motores são externos; os imports Python são instalados pelo usuário. Integração CAP3 mantida, executável e runtime CAP3 ausentes. Os scripts desta cópia recusam empacotamento com motores e mantêm bloqueada a liberação pública de binários.

**Resultado para o instalador pessoal completo:** conferência ainda não encerrada; não é autorizado para publicação por este relatório. Evidências em evidencias-pacote-privado.json.

| Grupo | Conferido | Ainda necessário antes de distribuir binários |
|---|---|---|
| Python / bibliotecas Python | 22 sdists e avisos por hash | Relacionar cada wheel/binário, receitas de build e bibliotecas nativas aos fontes/avisos exigidos |
| Primer3/primer3-py | sdist do wrapper e avisos do wrapper/núcleo | Conferir conteúdo incorporado e disponibilizar materiais correspondentes ao build final |
| MAFFT Windows / Cygwin e utilitários | Avisos locais | Fontes correspondentes das versões efetivamente fornecidas, patches e materiais de build aplicáveis |
| IQ-TREE e MrBayes | Versões e avisos registrados | Fontes correspondentes e configurações dos builds Windows distribuídos |
| BLAST+ | Avisos e versão local | Conferir dependências nativas e avisos de terceiros do pacote efetivo |
| SPAdes Windows | Commit do port e avisos disponíveis | Correspondência das bibliotecas estáticas, runtime e materiais da adaptação |
| CAP3 | Integração própria e termos oficiais consultados | Resposta sobre redistribuição; não presumir autorização |

Não foi declarado encerramento das pendências binárias com base apenas em links aos projetos ou nos 22 sdists. Essas pendências não exigem incorporar os binários nesta primeira publicação de código.

## Testes desta preparação

A preparação anterior tinha quatro testes: versão/ausência de motores; configuração CAP3 externa; seleção biblioteca/tabela; bloqueio do empacotamento público de motores. Sintaxe Python e hashes de avisos são conferidos por distribution/audit_public.py. Nenhuma análise real ou biblioteca pessoal foi alterada.

A compilação completa e a instalação em Windows limpo não foram repetidas para esta pasta. O histórico de testes da prévia pessoal não equivale à validação de um novo pacote público.

## Antes do envio

Conferir arquivos preparados no Git e os créditos; definir a conta e o repositório remoto; fazer o commit com identidade Git consciente; criar tag/release preliminar somente depois de revisar. Não anexar o instalador COMPLETO-PREVIA privado a essa Release. Assinatura e atualização são propostas documentadas, não serviços ativados.

Revisão de 12/12/2026: sete testes de montagem adicionados (remoção, referência protegida, desfazer persistente, projeção de anotações e controles Tk). Suíte completa: 11 testes passaram, incluindo os controles Tk. Auditoria: 234 arquivos, sem achados nas regras de varredura e hashes de licença conferidos. Não foram alteradas bibliotecas pessoais.


