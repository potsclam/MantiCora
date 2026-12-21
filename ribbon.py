# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageDraw, ImageFilter, ImageTk
from tooltips import Tooltip
from appearance import palette,manager

BLUE='#2468ad'
class Ribbon(ttk.Frame):
    """Compact vector icons with a shared beveled surface and hover glow."""
    def __init__(self,parent):
        super().__init__(parent)
        self.buttons={};self._surfaces={};self.selected=None
        self.canvas=tk.Canvas(self,height=66,highlightthickness=0)
        self.canvas._appearance_custom=True
        self.canvas.pack(fill='x');self.body=tk.Frame(self.canvas);self.body._appearance_custom=True
        self.canvas.create_window(0,0,window=self.body,anchor='nw')
        self.scroll=ttk.Scrollbar(self,orient='horizontal',command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=self.scroll.set)
        self.body.bind('<Configure>',self.layout);self.canvas.bind('<Configure>',self.layout)
        self.apply_theme()
    def layout(self,event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))
        if self.body.winfo_reqwidth()>self.canvas.winfo_width():self.scroll.pack(fill='x')
        else:self.scroll.pack_forget();self.canvas.xview_moveto(0)
    def surface(self,w,h,on):
        p=palette(self);dark=bool(manager(self) and manager(self).dark);key=(w,h,on,dark)
        if key in self._surfaces:return self._surfaces[key]
        scale=3;im=Image.new('RGBA',(w*scale,h*scale),p['bg']);layer=Image.new('RGBA',im.size)
        d=ImageDraw.Draw(layer)
        if on:
            d.rounded_rectangle((3*scale,3*scale,(w-3)*scale,(h-3)*scale),radius=4*scale,outline=p['glow'],width=2*scale)
            im=Image.alpha_composite(im,layer.filter(ImageFilter.GaussianBlur(2*scale)))
        d=ImageDraw.Draw(im);rect=(5*scale,5*scale,(w-5)*scale,(h-5)*scale)
        if dark or on:
            d.rounded_rectangle(rect,radius=2*scale,fill=p['hover'] if on else p['panel'],outline=p['glow'] if on else p['border'],width=scale)
            d.line((7*scale,7*scale,(w-7)*scale,7*scale),fill='#68707b' if dark else '#ffffff',width=scale)
            d.line((7*scale,(h-7)*scale,(w-7)*scale,(h-7)*scale),fill='#191c22' if dark else '#b9c9da',width=scale)
        photo=ImageTk.PhotoImage(im.resize((w,h),Image.Resampling.LANCZOS),master=self)
        self._surfaces[key]=photo;return photo
    def paint(self,label):
        b,kind,popup,active=self.buttons[label];p=palette(self);b.delete('all')
        on=active[0] or label==self.selected;w=int(b.cget('width'));h=int(b.cget('height'))
        b.configure(bg=p['bg']);b.create_image(0,0,image=self.surface(w,h,on),anchor='nw')
        before=set(b.find_all());draw_icon(b,kind,p['accent']);items=[i for i in b.find_all() if i not in before]
        if manager(self) and manager(self).dark:
            for item in items:
                typ=b.type(item);coords=[v+1.0 for v in b.coords(item)];opts={}
                for key in ('fill','outline','width','arrow'):
                    try:
                        v=b.itemcget(item,key)
                        if v:opts[key]='#24262d' if key in ('fill','outline') else v
                    except tk.TclError:pass
                shadow=b._create(typ,coords,opts);b.addtag_withtag('glyph',shadow);b.tag_lower(shadow,items[0])
        for item in items:b.addtag_withtag('glyph',item)
        b.move('glyph',(w-64)/2,6)
        b.create_text(w/2,48,text=label+(' ▾' if popup else ''),fill=p['text'],font=('Segoe UI',9))
    def add(self,label,kind,command=None,menu=False):
        from tkinter.font import Font
        width=max(76,Font(self,font=('Segoe UI',9)).measure(label+(' ▾' if menu else ''))+22)
        b=tk.Canvas(self.body,width=width,height=62,highlightthickness=0,takefocus=True,cursor='hand2');b._appearance_custom=True
        b.pack(side='left',padx=0,pady=1)
        popup=tk.Menu(b,tearoff=False) if menu else None;active=[False]
        self.buttons[label]=(b,kind,popup,active)
        def invoke(event=None):
            if popup:
                try:popup.tk_popup(b.winfo_rootx(),b.winfo_rooty()+b.winfo_height())
                finally:popup.grab_release()
            elif command:command()
            return 'break'
        def hover(on):active[0]=on;self.paint(label)
        b.bind('<Button-1>',invoke);b.bind('<Return>',invoke);b.bind('<space>',invoke)
        b.bind('<Enter>',lambda e:hover(True));b.bind('<Leave>',lambda e:hover(False));b.bind('<FocusIn>',lambda e:hover(True));b.bind('<FocusOut>',lambda e:hover(False))
        Tooltip(b,label);self.paint(label);return popup or b
    def select(self,label):
        self.selected=label
        for name in self.buttons:self.paint(name)
    def apply_theme(self):
        p=palette(self);self.canvas.configure(bg=p['bg']);self.body.configure(bg=p['bg'])
        for label in self.buttons:self.paint(label)

def draw_icon(c,kind,ink=BLUE):
    def line(*p,**kw):c.create_line(*p,fill=ink,width=2,**kw)
    def box(*p,**kw):c.create_rectangle(*p,outline=ink,width=2,**kw)
    if kind=='map':
        c.create_oval(21,5,43,27,outline=ink,width=2);c.create_oval(25,9,39,23,outline=ink,width=2)
    elif kind=='cut':
        for y in (9,24):c.create_oval(19,y-4,27,y+4,outline=ink,width=2)
        line(26,11,44,26);line(26,22,44,6)
    elif kind=='seq':
        for y in (7,15,23):
            for x in (23,31,39):box(x,y,x+5,y+5)
    elif kind=='gel':
        box(22,4,43,29)
        for x in (26,32,38):
            line(x,8,x+2,8);line(x,14+x%3,x+2,14+x%3);line(x,24-x%4,x+2,24-x%4)
    elif kind=='orf':c.create_polygon(23,5,44,17,23,29,fill=ink)
    elif kind=='open':
        box(19,10,43,27);c.create_polygon(18,15,25,15,28,12,47,12,42,27,18,27,fill=ink)
    elif kind=='save':
        box(21,4,43,28);box(25,5,38,13);box(26,20,38,28)
    elif kind=='reverse':line(21,11,44,11,arrow='last');line(44,23,21,23,arrow='last')
    elif kind=='tree':line(23,5,23,26,44,26);line(23,15,44,15);line(23,5,44,5)
    elif kind=='search':c.create_oval(25,5,42,22,outline=ink,width=2);line(26,21,19,29)
    elif kind=='plot':line(19,4,19,28,46,28);line(22,23,28,13,34,20,40,7,45,12)
    elif kind=='align':
        for y,x in ((7,19),(15,24),(23,19)):line(x,y,x+23,y);line(x+5,y-2,x+5,y+2)
    elif kind=='oligo':
        line(22,4,40,28);line(40,4,22,28)
        for y in (7,13,19,25):line(24,y,38,y)
    else:box(22,5,42,28);line(26,11,38,11);line(26,17,38,17);line(26,23,34,23)
