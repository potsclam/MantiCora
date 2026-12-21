# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Build only the application; engines and personal data are never collected."""
import ast,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
tree=ast.parse((root/'app.py').read_text(encoding='utf-8'))
version=next(n.value.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in n.targets))
args=[sys.executable,'-m','PyInstaller','--noconfirm','--windowed','--onedir','--name','MantiCora-'+version,'--icon',str(root/'assets/manticora.ico'),'--add-data',str(root/'assets')+';assets','--paths',str(root),'--collect-data','Bio','--collect-all','primer3','--distpath',str(root/'Windows'),'--workpath',str(root/'build'),'--specpath',str(root/'build')]
args+=['--manifest',str(root/'distribution/manticora.manifest')]
for p in sorted(root.glob('*.py')):
    if p.stem!='bootstrap':args+=['--hidden-import',p.stem]
for name in ('pandas','scipy','IPython','pytest','PyQt5','PyQt6','PySide6','PySide2','torch','jax','cv2','sympy','notebook'):args+=['--exclude-module',name]
args+=[str(root/'bootstrap.py')]
if __name__=='__main__':subprocess.run(args,check=True,cwd=root)
