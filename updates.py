# SPDX-License-Identifier: GPL-3.0-only
"""Download verified GitHub release assets without running downloaded programs."""
import hashlib, json, os, queue, re, tempfile, threading, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from app_paths import DATA_ROOT

REPO='potsclam/MantiCora'
API='https://api.github.com/repos/'+REPO
ROOT=DATA_ROOT/'updates'
LIMIT=1024**3

def version(value):
    if not re.fullmatch(r'v?[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}',value):
        raise ValueError('Versão inválida no GitHub.')
    return tuple(map(int,value.lstrip('v').split('.')))

def metadata(path):
    with urlopen(Request(API+path,headers={'User-Agent':'MantiCora-updater','Accept':'application/vnd.github+json'}),timeout=15) as response:
        return json.loads(response.read(2_000_000))

def select_asset(release,current):
    tag=release['tag_name']
    if release.get('draft') or release.get('prerelease') or version(tag)<=version(current):return
    name='MantiCora-'+tag.lstrip('v')+'-setup.exe'
    asset=next((a for a in release['assets'] if a['name']==name),None)
    if not asset:raise ValueError('A versão publicada ainda não tem o instalador '+name+'.')
    url='https://github.com/'+REPO+'/releases/download/'+tag+'/'+name
    digest=asset.get('digest') or ''
    if asset.get('browser_download_url')!=url or not re.fullmatch('sha256:[0-9a-f]{64}',digest) or not 0<asset['size']<=LIMIT:
        raise ValueError('Não foi possível validar a origem, o tamanho ou o SHA-256 do instalador.')
    return name,url,digest[7:],asset['size']

def fetch(asset,folder):
    name,url,expected,size=asset
    folder.mkdir(parents=True,exist_ok=True)
    dest=folder/name
    if dest.exists() and dest.stat().st_size==size:
        with dest.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()==expected:return dest
    temp=None
    try:
        with urlopen(Request(url,headers={'User-Agent':'MantiCora-updater'}),timeout=45) as response:
            if not response.geturl().startswith('https://'):raise ValueError('Download sem HTTPS.')
            with tempfile.NamedTemporaryFile(dir=folder,delete=False,suffix='.part') as f:
                temp=Path(f.name)
                digest=hashlib.sha256()
                while block:=response.read(1024*1024):
                    if f.tell()+len(block)>size:raise ValueError('Tamanho inesperado.')
                    f.write(block)
                    digest.update(block)
                if f.tell()!=size or digest.hexdigest()!=expected:raise ValueError('Download incompleto ou SHA-256 incorreto.')
        temp.replace(dest)
        return dest
    finally:
        if temp:temp.unlink(missing_ok=True)

def check(current,folder):
    try:release=metadata('/releases/latest')
    except HTTPError as error:
        if error.code!=404:raise
        metadata('')
        return 'Ainda não há uma versão estável publicada.',None
    asset=select_asset(release,current)
    if not asset:return 'Você já está com a versão mais recente.',None
    return 'Atualização verificada e baixada.',fetch(asset,folder)

def install_menu(app,menu,current,persist):
    import tkinter as tk
    from tkinter import messagebox
    disabled=ROOT/'automatic-off'
    auto=tk.BooleanVar(master=app,value=not disabled.exists())
    results=queue.Queue()
    busy=False
    def toggle():
        try:
            ROOT.mkdir(parents=True,exist_ok=True)
            if auto.get():disabled.unlink(missing_ok=True)
            else:disabled.touch()
        except OSError as error:
            auto.set(not disabled.exists())
            messagebox.showerror('Atualizações',str(error),parent=app)
    def finish(manual):
        nonlocal busy
        try:msg,path=results.get_nowait()
        except queue.Empty:
            app.after(400,lambda:finish(manual))
            return
        busy=False
        if path:
            if messagebox.askyesno('Atualização disponível',msg+'\n'+path.name+'\n\nSalve o trabalho e feche o MantiCora antes de executar o instalador. Abrir a pasta agora?',parent=app):
                os.startfile(str(path.parent))
        elif manual:messagebox.showinfo('Atualizações',msg,parent=app)
    def start(manual=False):
        nonlocal busy
        if busy:
            if manual:messagebox.showinfo('Atualizações','Verificação ou download em andamento.',parent=app)
            return
        if not manual and not auto.get():return
        busy=True
        def worker():
            try:result=check(current,ROOT)
            except Exception as error:result=('Falha ao consultar ou baixar a atualização. '+str(error),None)
            results.put(result)
        threading.Thread(target=worker,daemon=True).start()
        app.after(400,lambda:finish(manual))
    def periodic():
        app.after(86400000,periodic)
        start()
    menu.add_separator()
    menu.add_command(label='Verificar atualizações…',command=lambda:start(True))
    menu.add_checkbutton(label='Baixar atualizações automaticamente',variable=auto,command=toggle)
    if persist and not os.environ.get('MANTICORA_DATA_DIR'):app.after(15000,periodic)


