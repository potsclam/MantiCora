# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Export the current molecular-map drawing as vector or raster artwork."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,font as tkfont
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle,Ellipse,Polygon,Arc

def canvas_figure(canvas,width=180,height=110,font_size=9,background='white',textcolor='',family='DejaVu Sans'):
    fig=Figure(figsize=(width/25.4,height/25.4),dpi=300,facecolor=background);ax=fig.add_axes([.02,.02,.96,.96]);ax.set_facecolor(background)
    bounds=canvas.bbox('all') or (0,0,canvas.winfo_width(),canvas.winfo_height());x0,y0,x1,y1=bounds
    ax.set_xlim(x0-5,x1+5);ax.set_ylim(y1+5,y0-5);ax.set_aspect('equal');ax.axis('off')
    for item in canvas.find_all():
        kind=canvas.type(item);pts=canvas.coords(item)
        if not pts:continue
        def get(key):
            value=canvas.itemcget(item,key)
            # Presentation theme must not turn white-background exports into white text.
            if key in ('fill','outline'):
                value=getattr(canvas,'_item_colors',{}).get(item,('',{}))[1].get(key,value)
            if key in ('fill','outline') and value:
                rgb=canvas.winfo_rgb(value);return '#'+''.join(f'{v//257:02x}' for v in rgb)
            return value
        color=get('fill') if kind in ('line','text','polygon','rectangle','oval') else ''
        if kind=='text':
            anchor=get('anchor');ha='left' if 'w' in anchor else 'right' if 'e' in anchor else 'center';va='top' if 'n' in anchor else 'bottom' if 's' in anchor else 'center'
            ax.text(*pts[:2],get('text'),fontsize=font_size,fontfamily=family,color=textcolor or color or '#222222',ha=ha,va=va)
        elif kind=='arc':
            start=float(get('start'));end=start+float(get('extent'));ax.add_patch(Arc(((pts[0]+pts[2])/2,(pts[1]+pts[3])/2),pts[2]-pts[0],pts[3]-pts[1],theta1=min(-start,-end),theta2=max(-start,-end),edgecolor=get('outline') or '#555555',linewidth=float(get('width') or 1)*.6))
        elif kind=='line':ax.plot(pts[::2],pts[1::2],color=color or '#222222',linewidth=float(get('width') or 1)*.6)
        elif kind in ('rectangle','oval','polygon'):
            kwargs=dict(facecolor=color or 'none',edgecolor=get('outline') or 'none',linewidth=float(get('width') or 1)*.6)
            if kind=='rectangle':shape=Rectangle((pts[0],pts[1]),pts[2]-pts[0],pts[3]-pts[1],**kwargs)
            elif kind=='oval':shape=Ellipse(((pts[0]+pts[2])/2,(pts[1]+pts[3])/2),pts[2]-pts[0],pts[3]-pts[1],**kwargs)
            else:shape=Polygon(list(zip(pts[::2],pts[1::2])),**kwargs)
            ax.add_patch(shape)
    return fig

def export_map(widget):
    win=tk.Toplevel(widget);win.title('Exportar figura do mapa');values={}
    for i,(key,label,default) in enumerate([('width','Largura (mm)','180'),('height','Altura (mm)','110'),('font','Fonte (pt)','9'),('family','Família da fonte','DejaVu Sans'),('background','Cor de fundo','white'),('text','Cor dos textos (vazio: original)','')]):
        ttk.Label(win,text=label).grid(row=i,column=0,padx=8,pady=4);v=tk.StringVar(value=default);values[key]=v;ttk.Entry(win,textvariable=v).grid(row=i,column=1,padx=8)
    def save():
        path=filedialog.asksaveasfilename(parent=win,defaultextension='.svg',filetypes=[('SVG','*.svg'),('PDF','*.pdf'),('PNG','*.png')])
        if not path:return
        try:
            w,h,f=[float(values[k].get()) for k in ('width','height','font')]
            if not (20<=w<=1000 and 20<=h<=1000 and 4<=f<=48):raise ValueError('Tamanho: 20–1000 mm; fonte: 4–48 pt.')
            fig=canvas_figure(widget.canvas,w,h,f,values['background'].get(),values['text'].get(),values['family'].get());fig.savefig(path,dpi=300);win.destroy()
        except Exception as e:messagebox.showerror('Exportar figura',str(e),parent=win)
    ttk.Button(win,text='Exportar SVG / PDF / PNG…',command=save).grid(row=6,column=0,columnspan=2,pady=8)

