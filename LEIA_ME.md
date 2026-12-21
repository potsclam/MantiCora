> Esta entrega contém apenas código e recursos. As referências abaixo ao instalador descrevem os testes da prévia pessoal; não há instalador público neste repositório.

# MantiCora 0.7.26 — guia de uso

Atualizado em 26/11/2026. Publicação preliminar de código para Windows x64. Autor: Matheus Potsclam Barro. Código próprio GPLv3. Para compilar e distribuir, consulte [DISTRIBUICAO.md](DISTRIBUICAO.md).

## Instalar e atualizar

Execute `MantiCora-0.7.26-setup.exe` com o programa fechado. O instalador por usuário reconhece a instalação registrada anterior e atualiza os arquivos da aplicação. Na tela final, criar atalho na área de trabalho e abrir o programa são opções independentes. O menu Ajuda permite consultar o GitHub e desativar o download automático. Feche o aplicativo antes de executar a atualização baixada. A biblioteca fica fora da pasta do aplicativo e é preservada por atualização/desinstalação.

O instalador pessoal usado nos testes incluía esses motores, mas NÃO acompanha esta publicação. Neste repositório, instale Python/dependências e configure os motores separadamente; veja README.md. SPAdes Windows é uma adaptação independente experimental; a alternativa WSL exige instalação externa. A redistribuição pública do CAP3 continua pendente de esclarecimento; esta prévia não é uma publicação pública.

## Biblioteca e salvamento

Há bancos separados de sequências, oligos e proteínas. A importação do backup Vector NTI contempla os três tipos e suas pastas. Arquivos importados não são movidos nem sobrescritos automaticamente. Pastas da biblioteca organizam documentos dentro do programa.

Use Ctrl para selecionar itens separados e Shift para intervalos. Desde a 0.7.25, as análises usam a seleção do último painel utilizado: biblioteca à esquerda ou tabela central. Abra a janela de análise depois de selecionar as entradas; ela captura uma cópia dessas entradas. Se mudar a seleção ou editar as fontes depois, reabra a janela.

O salvamento automático mantém a biblioteca local. Confira o indicador de salvamento. Backups com versões, lixeira e recuperação complementam o salvamento; não substituem uma cópia de segurança externa.

Na instalação padrão, os dados ficam em `%LOCALAPPDATA%\MantiCora`: `library.sqlite3`, `oligos.sqlite3` e `proteins.sqlite3`, além de análises, configurações e backups. Uma recuperação pode redirecionar o banco principal para uma cópia validada. Não copie somente um dos bancos para transportar todo o ambiente. Para cópia externa dos arquivos locais, feche o programa antes de copiar a pasta inteira.

## Edição, proteínas e iniciadores

Ative Permitir edição para alterar bases. Use os comandos de seleção, copiar/colar, excluir e desfazer/refazer disponíveis no editor. Revise anotações após alterações. A visualização de cromatogramas precisa de sinais AB1 reais: um registro importado cujo nome termina em `.ab1` pode não conter esses sinais.

ORFs/anotações podem ser traduzidas e salvas no banco de proteínas. O desenho de primers é destinado a DNA; não foi implementado desenho de primers a partir de proteínas.

No Primer3, **Usar seleção como região permitida** preenche a região em que os primers podem ser escolhidos. Região alvo tem outra função: precisa ser abrangida pelo produto. Revise tamanho do produto, Tm e demais limites. Nenhum candidato encontrado não significa necessariamente ambiguidades na sequência.

Os oligos usados no mapa ficam associados à sequência. Retirar do mapa remove os iniciadores adicionados por essa função, sem apagar o banco de oligos. PCR virtual e localização por similaridade não comprovam eficiência nem especificidade experimental.

## Alinhamento e filogenia

Selecione duas ou mais sequências e abra MAFFT. Escolha estratégia, CPUs e, se necessário, detecção de orientação. Revise o alinhamento e corte colunas/pontas antes da filogenia. Use seleção e menu de contexto para as edições disponíveis. Exporte por **Exportar alinhamento**; FASTA alinhado mantém os gaps, mas não conserva todo o estado de edição do projeto.

Roda do mouse: rolar leituras. Shift + roda: zoom. Cromatogramas ficam desativados inicialmente e só aparecem quando há sinais vinculados.

ModelFinder, IQ-TREE e MrBayes têm configurações próprias. Não há mais fluxo automático MAFFT → árvore na interface. Selecione um alinhamento revisado para iniciar a filogenia; este fluxo de DNA exige pelo menos quatro sequências. O ModelFinder apresenta os modelos avaliados. MrBayes também permite um bloco de código personalizado, que deve corresponder às coordenadas e aos táxons do alinhamento.

Resultados de filogenia ficam disponíveis no programa para exportação. MrBayes preserva o arquivo `.nex` e a árvore de consenso `.bayes.con.tre`, identificados a partir do nome do alinhamento. A conclusão da execução não comprova convergência: revise os diagnósticos das cadeias. Bootstrap e probabilidade posterior são medidas diferentes.

## Montagem

- **Sanger interno:** sobreposições conservadoras sem gaps; até 100 leituras de até 5000 nt. Não resolve indels ou repetições complexas.
- **CAP3:** montagem de novo. Incluir um genoma entre as entradas não o transforma em referência de mapeamento. O adaptador atual não envia qualidades Phred ao CAP3.
- **Guiada por referência · BLASTn:** selecione uma referência linear e as leituras, escolha explicitamente a referência e ajuste identidade, comprimento mínimo e cobertura da leitura. Padrões: 95%, 80 nt e 70%. Usa o melhor alinhamento local elegível; posicionamentos ambíguos são rejeitados. Preserva leituras não posicionadas em documentos separados. A referência não vota no consenso nem conta na cobertura; regiões sem cobertura recebem N. Pontas não alinhadas são omitidas e inserções são posicionadas pela borda esquerda: revise regiões complexas. Não é o mesmo algoritmo do Geneious.
- **SPAdes / Windows (experimental):** integração com montador nativo externo para FASTQ; ajuste leituras pareadas, CPUs e memória. **SPAdes / WSL** usa instalação Linux externa.

Resultados de montagem são guardados como documentos, sem abrir automaticamente o visualizador. O consenso pode ser salvo na biblioteca ou exportado. A ficha da análise registra entradas, parâmetros e motores, com opção de repetir. Leituras duplicadas, incluindo cópias reverso-complementares, contam separadamente: confira as entradas para não superestimar suporte e cobertura.

## Outras análises e limites

Restrição e gel permitem comparar digestões e tamanhos de fragmentos; o gel é esquemático, não experimental. BLAST local não envia sequências automaticamente à internet. Transferência de anotações, ORFs e comparação de diferenças exigem revisão; não são confirmação de genes ou análise estatística de variantes. Identidade por janelas não equivale ao algoritmo SimPlot.

FASTA não preserva anotações, qualidades, cromatogramas ou histórico. GenBank também não preserva todo o estado do aplicativo. Use o projeto MantiCora para conservar os vínculos e recursos compatíveis.

## Validação atual

O instalador 0.7.25 passou em testes isolados neste Windows: instalação, atualização desde 0.7.22, preservação dos bancos, reabertura/exportação, importação de 113 proteínas Vector NTI e execução de MAFFT, CAP3, Primer3, ModelFinder, IQ-TREE e MrBayes. Os testes curtos verificam funcionamento, não validade científica ou convergência.

Em 26/11/2026, o autor informou ter revisado os fluxos reais pela interface nesta versão: seleção, alinhamento/corte, montagem guiada, oligos no mapa e salvamento. Essa validação do usuário complementa os testes automatizados. Ainda não foi documentado um teste do pacote final em Windows limpo.

## Revisão de montagens — atualização de 12/12/2026

- Anotações: mostra genes, ORFs e outras anotações das fontes nas posições da montagem, com setas de orientação e níveis separados quando há sobreposição. Passe o mouse sobre a seta para ver o nome. Desmarque Anotações para ocultar. Não transfere anotações automaticamente ao consenso.
- Clique nos nomes das leituras para selecionar; Ctrl acrescenta/remove e Shift seleciona um intervalo. Delete, Backspace, Remover leituras ou o menu do botão direito removem as leituras apenas deste contig. Os documentos originais permanecem na biblioteca.
- O consenso e a cobertura são recalculados nas posições atuais. Desfazer remoção e Refazer remoção permitem reverter a operação, inclusive após salvar/reabrir o projeto. A referência da montagem guiada e pelo menos uma leitura devem permanecer.
- Refazer montagem abre as configurações com as fontes restantes do contig e os parâmetros disponíveis da análise anterior. Revise montador, referência e parâmetros e clique Executar. O novo resultado recebe documento e pasta próprios; a montagem atual é preservada. A execução usa a fila existente, com progresso e cancelamento.
- Na montagem guiada, a nova referência deve ser uma das fontes oferecidas na janela. Fontes ausentes precisam ser restauradas. Montagens sem posicionamento de leituras não podem ser refeitas por esse atalho. Arquivos FASTQ externos não são reutilizados automaticamente.

Esta revisão altera o código-fonte; o instalador 0.7.25 produzido anteriormente não inclui estes recursos.
