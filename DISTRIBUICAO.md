# Compilar e preparar o código 0.7.25

Esta cópia é **somente código e recursos**, preparada em 11/12/2026. O instalador completo pessoal não faz parte da publicação. Todos os motores externos devem ser instalados/configurados separadamente. A integração CAP3 foi mantida; nenhum binário CAP3 foi copiado.

## Ambiente Windows x64

Python 3.12 x64 com Tcl/Tk. Ambiente usado no desenvolvimento: Python 3.12.14, PyInstaller 6.22.3, hooks 2026.9 e Inno Setup 7.1.1. Não houve reconstrução completa desta pasta em uma máquina limpa.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe distribution\audit_public.py
```

O verificador lê arquivos rastreados por Git, quando houver repositório, ou o conteúdo da pasta sem diretórios locais de build/ambiente. É uma barreira contra inclusões acidentais, não uma garantia de ausência de qualquer segredo.

## Executar com dados isolados

Em uma sessão PowerShell dedicada, a partir da raiz:

```powershell
$qaRoot = Join-Path $PWD 'work-local-test'
New-Item -ItemType Directory -Force -Path $qaRoot | Out-Null
$env:LOCALAPPDATA = $qaRoot
$env:MANTICORA_DATA_DIR = Join-Path $qaRoot 'MantiCora'
$env:MANTICORA_LIBRARY_DB = Join-Path $env:MANTICORA_DATA_DIR 'library.sqlite3'
.\.venv\Scripts\python.exe bootstrap.py
```

Feche a sessão ao terminar. Os modos `--check-release <pasta>` e `--check-storage <pasta>` do programa também são diagnósticos para dados isolados. O primeiro precisa dos motores externos para os testes completos e tem uma segunda execução para reabertura. Os testes curtos não validam convergência científica.

## Build local

```powershell
.\.venv\Scripts\python.exe distribution\build_app.py
```

A saída é `Windows/MantiCora-0.7.25/`, com `_internal`. O script usa o manifesto DPI, o ícone, os módulos locais e as dependências Python. Não incorpora os motores. Leia VERSION de app.py e mantenha a versão do script Inno sincronizada ao preparar outra versão.

Se for necessário montar uma **prévia local base**, sem motores:

```powershell
.\.venv\Scripts\python.exe distribution\package_release.py --preview --no-portable-zip
```

Use a pasta impressa pelo comando como StageDir. Instale Inno Setup separadamente e indique seu ISCC.exe:

```powershell
$releaseDir = 'C:\pasta\impressa\pelo\empacotador'
$iscc = 'C:\pasta\do\Inno Setup\ISCC.exe'
& $iscc ("/DStageDir=" + (Join-Path $releaseDir 'MantiCora-preview')) ("/DOutputDir=" + $releaseDir) .\distribution\MantiCora.iss
if ($LASTEXITCODE -ne 0) { throw 'Falha no instalador' }
```

Nesta cópia o nome do instalador identifica **BASE-PREVIA**, e `--with-engines` é recusado. O modo `--public` para binários continua bloqueado pela política: conferir fontes correspondentes e licenças nativas antes de liberar qualquer instalador. Não remova os bloqueios somente para fazer o comando passar. A publicação do código usa a pasta limpa, não o diretório de staging de uma prévia binária.

## Publicar o código

1. Revisar README, créditos, licença e auditoria.
2. Executar testes e `distribution/audit_public.py`.
3. Conferir `git status --short` e `git diff --cached --stat`.
4. Criar o repositório GitHub na conta desejada, sem enviar a pasta de trabalho privada.
5. Configurar remoto, fazer o primeiro commit e enviar a branch main. Criar tag/release `v0.7.25` marcada como prévia, depois de conferir o commit.

O repositório local foi inicializado sem commit e sem remoto. Informe seu nome/e-mail Git conscientemente antes de commitar: esses metadados ficam públicos. Não use `git add` na pasta de desenvolvimento privada. O ZIP entregue contém esta árvore sem `.git`.

## Estado das validações

Na prévia pessoal 0.7.25, testes isolados verificaram instalação, atualização desde 0.7.22, bancos preservados, reabertura/exportação, proteínas Vector NTI e motores. Em 26/11/2026 o autor informou a revisão dos fluxos reais da interface. Não equivale a testar um novo instalador público ou Windows limpo. A versão 0.7.26 baixa atualizações do GitHub. A assinatura digital continua pendente.
