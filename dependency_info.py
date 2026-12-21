# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Read-only local license inventory."""
def show(app):
    import tkinter as tk
    from tkinter import ttk,messagebox
    from engines_api import ROOT
    path=ROOT/'DEPENDENCIAS_E_LICENCAS.md'
    if not path.exists():messagebox.showinfo('Licenças','Inventário não encontrado: '+str(path),parent=app);return
    win=tk.Toplevel(app);win.title('Dependências e licenças');win.geometry('850x620')
    text=tk.Text(win,wrap='word',font=('Segoe UI',9));scroll=ttk.Scrollbar(win,command=text.yview);scroll.pack(side='right',fill='y');text.configure(yscrollcommand=scroll.set);text.pack(fill='both',expand=True);text.insert('end',path.read_text(encoding='utf-8'));text.configure(state='disabled')
    return win
