# MantiCora

**Democratization of science**

![MantiCora](assets/manticora-128.png)

MantiCora é um aplicativo desktop de bioinformática para Windows, desenvolvido por **Matheus Potsclam Barro**. Reúne organização de sequências, oligos e proteínas, edição e integração com ferramentas de análise molecular.

**Versão 0.7.27 — [Releases para Windows](https://github.com/potsclam/MantiCora/releases).** Esta pasta não contém instalador, bibliotecas pessoais, dados experimentais ou motores externos. Não é uma declaração de versão 1.0 estável.

## Funcionalidades

- Biblioteca local com pastas, salvamento automático, backups, lixeira e recuperação.
- Importação FASTA, GenBank, FASTQ, AB1 e backup Vector NTI, incluindo proteínas.
- Edição, anotações, mapas, ORFs, tradução, primers e digestão virtual.
- Alinhamento MAFFT, visualização/edição e exportação de alinhamentos.
- Montagem Sanger interna, integração CAP3 e montagem guiada por referência via BLASTn.
- Integrações IQ-TREE/ModelFinder, MrBayes e SPAdes Windows/WSL.
- Ficha das análises com entradas, parâmetros, ferramentas e repetição.

## Executar pelo código

Requisitos: Windows x64, Python 3.12 x64 com Tcl/Tk e acesso às dependências Python. O ambiente de desenvolvimento usou Python 3.12.14. Na pasta do código, em PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe bootstrap.py
```

Não execute na mesma biblioteca aberta por outra instância. Para testes, use a configuração isolada em [DISTRIBUICAO.md](DISTRIBUICAO.md).

## Motores externos e CAP3

As integrações estão preservadas. **Nenhum executável de terceiros acompanha o repositório**, incluindo CAP3. Obtenha as ferramentas dos projetos oficiais e configure os caminhos em **Configurar ferramentas**, na janela de análise. MAFFT Windows precisa do pacote completo, incluindo seus utilitários; não copie apenas `mafft.bat`.

| Ferramenta | Uso | Projeto oficial |
|---|---|---|
| MAFFT | Alinhamento | https://mafft.cbrc.jp/alignment/software/ |
| IQ-TREE / ModelFinder | Filogenia / modelos | https://iqtree.github.io/ |
| MrBayes | Filogenia bayesiana | https://nbisweden.github.io/MrBayes/ |
| CAP3 | Montagem de novo | https://faculty.sites.iastate.edu/xqhuang/cap3-and-pcap-sequence-and-genome-assembly-programs |
| BLAST+ | Busca e montagem guiada | https://blast.ncbi.nlm.nih.gov/Blast.cgi?PAGE_TYPE=BlastDocs&DOC_TYPE=Download |
| SPAdes | Montagem NGS | https://github.com/ablab/spades |

SPAdes Windows experimental foi testado com uma adaptação independente, documentada em [dependências](DEPENDENCIAS_E_LICENCAS.md); a opção WSL usa instalação Linux externa. Primer3 é instalado como dependência Python, não como motor externo configurável.

CAP3 conserva seus próprios termos. O esclarecimento solicitado sobre redistribuição pública ainda está pendente; por isso seu executável não é fornecido. O programa não baixa motores automaticamente.

## Uso e limites

Selecione documentos com Ctrl/Shift na biblioteca ou tabela central; a última área utilizada fornece as entradas da análise. Revise o alinhamento e corte pontas antes da filogenia. Montagem guiada aceita referência linear, não usa a referência como voto no consenso e marca regiões sem cobertura com N. Cromatogramas exigem sinais reais, mesmo quando um registro importado tem `.ab1` no nome.

Consulte [LEIA_ME.md](LEIA_ME.md) para o fluxo completo e os limites científicos. Resultados requerem revisão: execução concluída não comprova convergência, especificidade de primers ou correção biológica.

## Desenvolvimento e documentação

- [Compilação e testes](DISTRIBUICAO.md)
- [Notas da versão](CHANGELOG.md)
- [Auditoria do conteúdo público](docs/AUDITORIA_PUBLICA.md)
- [Licenças e fontes](DEPENDENCIAS_E_LICENCAS.md)
- [Atualizações e assinatura digital](docs/ASSINATURA_E_ATUALIZACAO.md)
- [Como relatar problemas](CONTRIBUTING.md)

## Licença e créditos

Código próprio: **GPL-3.0-only**, conforme [LICENSE](LICENSE) e [COPYRIGHT.md](COPYRIGHT.md). Dependências têm termos próprios. A licença do código não atribui automaticamente licença à arte: veja [créditos visuais](assets/README.md). A ilustração original foi fornecida pelo autor, com composições adaptadas por IA. Referências científicas: [PROGRAMAS_E_REFERENCIAS.txt](PROGRAMAS_E_REFERENCIAS.txt).

### Revisão da montagem

Anotações vinculadas com orientação, seleção de leituras por Ctrl/Shift, remoção reversível e nova montagem a partir das fontes restantes. Veja as instruções em [LEIA_ME.md](LEIA_ME.md). A versão 0.7.27 inclui essas alterações e consulta o GitHub para baixar novas versões. As preferências ficam no menu Ajuda.

