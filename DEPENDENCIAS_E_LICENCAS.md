# Dependências, licenças e fontes — código 0.7.25

Revisão em 11/12/2026. Este repositório distribui código próprio GPL-3.0-only, recursos visuais creditados e avisos de licença. Não contém código-fonte vendorizado, wheels, runtimes ou executáveis de terceiros. Dependências Python são instaladas pelo usuário; motores são configurados separadamente.

## Dependências declaradas

Os termos abaixo vêm dos metadados e avisos locais inventariados; dependências podem conter componentes com termos adicionais.

| Componente | Versão inventariada | Licença/termos declarados |
|---|---|---|
| biopython | 1.88 | LicenseRef-Biopython-License-Agreement |
| numpy | 2.5.4 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| matplotlib | 3.11.2 | Licença Matplotlib e componentes/fontes com termos próprios |
| primer3-py | 2.4.0 | GPL-2.0-or-later |
| pillow | 13.0.0 | MIT-CMU |
| contourpy | 1.4.0 | BSD-3-Clause |
| cycler | 0.12.1 | BSD-3-Clause (texto local) |
| fonttools | 4.68.0 | MIT |
| kiwisolver | 1.5.1 | BSD-3-Clause (texto local) |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause |
| pyparsing | 3.3.3 | MIT |
| python-dateutil | 4.0.0 | BSD-3-Clause |
| six | 1.17.0 | MIT |
| certifi | 2026.10.19 | MPL-2.0 |
| charset-normalizer | 3.5.2 | MIT |
| tzdata | 2026.6 | Apache-2.0 |
| pyinstaller | 6.22.3 | GPLv2-or-later with a special exception which allows to use PyInstaller to build and distribute non-free programs (including commercial ones) |
| pyinstaller-hooks-contrib | 2026.9 | License :: OSI Approved :: Apache Software License; License :: OSI Approved :: GNU General Public License v2 (GPLv2) |
| altgraph | 0.17.5 | MIT |
| pefile | 2024.8.26 | MIT |
| pywin32-ctypes | 0.2.3 | BSD-3-Clause |
| setuptools | 84.2.1 | MIT |
| Inno Setup | 7.1.1 x64 | Inno Setup License |
| mafft | 7.526 | Núcleo BSD; pacote Windows GPL e componentes adicionais |
| iqtree | 2.4.0 | GPLv2; inclui ModelFinder |
| mrbayes | 3.2.7 | GPLv3 |
| cap3 | VersionDate 12/21/07 | Termos restritos; uso gratuito para organizações sem fins lucrativos; empresas requerem acordo |
| blast | 2.17.0+ | Declaração NCBI e componentes de terceiros; consultar LICENSE local |
| spades | 4.3.0 | GPLv2 e componentes de terceiros; ver arquivos de licença do pacote |
| spades-native | 4.3.0-dev | GPL-2.0-only (SPAdes); PSF and bundled notices (Python) |

## Evidências e fontes

- Avisos preservados em LICENSE_INVENTORY, com hashes em DEPENDENCIAS.json.
- 22 arquivos-fonte Python já disponíveis localmente tiveram seus hashes reconferidos. URLs exatas, versões e hashes estão em docs/fontes-dependencias.json; os arquivos não são incluídos nesta entrega.
- 67 avisos de licença do inventário anterior foram localizados nas fontes locais ou no pacote 0.7.25 e conferidos por SHA256. Isso valida os avisos, não a correspondência entre cada binário e seu código-fonte.
- O registro spades 4.3.0 refere-se à integração Linux histórica; o adaptador Windows experimental foi testado com MrMufasii/SPAdes-for-Windows, commit dd8a4c6c168af05ac30293532ef83e208fcbbb50. Nenhuma dessas distribuições acompanha a pasta.

## Resultado da conferência

Para esta entrega de código, não há binários de dependências incorporados para os quais fornecer fontes correspondentes. Código próprio e scripts de build estão presentes; créditos e avisos foram preservados. Isso não certifica a conformidade de um instalador gerado posteriormente.

A conferência do instalador pessoal completo NÃO está encerrada: faltam demonstrar as fontes correspondentes e materiais de build dos motores e de todas as dependências nativas relevantes (inclusive componentes dos pacotes MAFFT/Cygwin e SPAdes). Os sdists Python e a captura de um repositório SPAdes, isoladamente, não comprovam essa correspondência. Os hashes nativos antigos da 0.7.16 não foram apresentados como auditoria da 0.7.25.

CAP3: integração preservada, executável ausente; esclarecimento de redistribuição ainda pendente. A página oficial declara condições de uso, sem esclarecer expressamente esse empacotamento: https://faculty.sites.iastate.edu/xqhuang/cap3-and-pcap-sequence-and-genome-assembly-programs.

GPLv3: veja LICENSE, especialmente as disposições de código-fonte e forma não fonte. A revisão técnica de inventário não é um parecer jurídico.

## Arte

Ilustração original declarada pelo autor, adaptações image_gen e arquivos descritos em assets/README.md. A licença do código não determina automaticamente a licença das imagens; COPYRIGHT.md mantém esse escopo separado.
