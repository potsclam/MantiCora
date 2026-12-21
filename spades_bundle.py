# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Prepare the bundled Linux SPAdes in the selected WSL user's directory."""
from pathlib import Path
import subprocess,hashlib
from app_paths import ROOT

VERSION='4.3.0'
SHA256='e88a8c533c8614dd4b7c5788cfcd46427848a0575267f97c690a75fd2a343034'

def prepare(runner,distro,wslpath):
    archive=ROOT/'engines/spades'/('SPAdes-'+VERSION+'-Linux.tar.gz')
    if not archive.is_file():return ['spades.py']
    def query(args):
        return subprocess.run(['wsl.exe','-d',distro,'--',*args],capture_output=True,text=True,errors='replace',timeout=30,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:home=query(['python3','-c','import os; print(os.path.expanduser("~/.local/share/MantiCora/spades/4.3.0"))'])
    except (OSError,subprocess.TimeoutExpired) as e:raise ValueError('SPAdes incluído: ative WSL, instale uma distribuição Linux com Python 3 e selecione seu nome no formulário.') from e
    if home.returncode or not home.stdout.strip().startswith('/'):
        raise ValueError('SPAdes incluído, mas WSL/Linux/Python 3 não está pronto. Configure a distribuição '+distro+'.')
    folder=home.stdout.strip();script=folder+'/SPAdes-'+VERSION+'-Linux/bin/spades.py'
    if query(['test','-f',script]).returncode:
        h=hashlib.sha256()
        with archive.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
        if h.hexdigest()!=SHA256:raise ValueError('Pacote SPAdes alterado ou incompleto; reinstale a prévia.')
        runner.log('Preparando SPAdes incluído no diretório do usuário Linux…\n')
        runner.command(['wsl.exe','-d',distro,'--','mkdir','-p',folder])
        runner.command(['wsl.exe','-d',distro,'--','tar','--no-same-owner','-xzf',wslpath(archive),'-C',folder])
    return ['python3',script]
