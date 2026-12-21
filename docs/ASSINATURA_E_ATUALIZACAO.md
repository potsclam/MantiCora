# Assinatura digital e atualização

A assinatura digital do instalador ainda está pendente.

## Assinatura digital

A assinatura Authenticode identifica o publicador e permite verificar integridade. Assinar não garante que os avisos SmartScreen desapareçam imediatamente. A Microsoft descreve opções de certificado e serviço; Artifact Signing, na modalidade individual, está limitado a EUA/Canadá. Para contratação como pessoa física no Brasil, esse caminho não atende à elegibilidade atual. [Microsoft](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options).

Para o MantiCora, avaliar primeiro **SignPath Foundation**, que oferece um programa para projetos abertos, sujeito a aprovação. Exige projeto publicado/mantido e componentes com licenças abertas; o pacote pessoal com CAP3 não deve ser presumido elegível. O certificado da fundação identifica a própria fundação como publicadora. Alternativa: certificado comercial de assinatura de código, confirmando com a autoridade emissora elegibilidade no Brasil, custo e custódia da chave. [Condições SignPath](https://signpath.org/terms), [candidatura](https://signpath.org/apply).

Fluxo técnico proposto: compilar em ambiente controlado → assinar executável próprio → montar instalador → assinar instalador → verificar assinatura → calcular hashes finais → publicar. Preservar assinaturas dos componentes de terceiros. A chave deve ficar em serviço protegido ou hardware compatível, nunca no Git. Usar timestamp e SHA256 conforme o provedor.

Exemplo conceitual para certificado já provisionado no armazenamento do Windows, com Windows SDK instalado (substituir identificador e URL do serviço de timestamp):

```powershell
signtool sign /sha1 IDENTIFICADOR_DO_CERTIFICADO /fd SHA256 /tr URL_TIMESTAMP_DO_PROVEDOR /td SHA256 MantiCora.exe
signtool verify /pa /v MantiCora.exe
```

`/sha1` seleciona o certificado; `/fd SHA256` define o algoritmo do arquivo. Para serviços em nuvem, use o conector do provedor em vez de adaptar esse exemplo cegamente. [SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool).

## Atualização automática

A partir da versão 0.7.26, o MantiCora consulta a versão estável mais recente em https://github.com/potsclam/MantiCora/releases após a abertura e a cada 24 horas enquanto estiver aberto. Em Ajuda, é possível verificar manualmente ou desativar os downloads automáticos.

Use uma tag como v0.7.27 e anexe MantiCora-0.7.27-setup.exe à Release correspondente. O atualizador verifica a origem, o tamanho e o SHA-256 fornecido pela API do GitHub. O usuário decide quando executar o instalador. A verificação de integridade não substitui a assinatura digital.
