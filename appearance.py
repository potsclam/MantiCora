# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Shared, persistent light/dark appearance; no biological data is changed."""
import json
import tkinter as tk
from tkinter import ttk
import weakref
from app_paths import USER_ROOT

LIGHT=dict(bg='#edf1f5',panel='#f7f8fb',field='#ffffff',text='#253344',muted='#63758a',
           border='#c6ced8',hover='#e0ecfa',select='#d5eaf2',accent='#2468ad',glow='#56b7d6')
DARK=dict(bg='#25282e',panel='#34383f',field='#20242a',text='#e7eaf0',muted='#aab4c2',
          border='#525963',hover='#424952',select='#354e68',accent='#9990e2',glow='#6bc7e3')

def manager(widget):
    try:return getattr(widget._root(),'appearance',None)
    except (AttributeError,tk.TclError):return None

def palette(widget):
    m=manager(widget);return DARK if m and m.dark else LIGHT

def titlebar(widget,dark):
    import sys
    if sys.platform!='win32':return
    try:
        import ctypes
        from ctypes import wintypes
        user=ctypes.windll.user32;user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];user.GetAncestor.restype=wintypes.HWND
        hwnd=user.GetAncestor(widget.winfo_id(),2);value=ctypes.c_int(bool(dark))
        fn=ctypes.windll.dwmapi.DwmSetWindowAttribute;fn.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
        fn(hwnd,20,ctypes.byref(value),ctypes.sizeof(value))
    except (OSError,AttributeError,tk.TclError):pass

def color(widget,value,role='text'):
    if getattr(widget,'_appearance_light',False):return value
    m=manager(widget)
    if not m or not m.dark or not value:return value
    cache=m.colors;key=(value,role)
    if key in cache:return cache[key]
    try:r,g,b=(v//256 for v in widget.winfo_rgb(value))
    except tk.TclError:return value
    if role=='surface':
        result=(DARK['field'] if min(r,g,b)>250 else '#292f37') if min(r,g,b)>210 and max(r,g,b)-min(r,g,b)<24 else '#%02x%02x%02x'%tuple(int(v*.25+30) for v in (r,g,b)) if min(r,g,b)>145 else value
        cache[key]=result;return result
    if max(r,g,b)-min(r,g,b)<35:
        result=DARK['text'] if max(r,g,b)<155 else value;cache[key]=result;return result
    luminance=.2126*r+.7152*g+.0722*b
    if luminance<135:
        amount=(150-luminance)/(255-luminance)
        value='#%02x%02x%02x'%tuple(round(v+(255-v)*amount) for v in (r,g,b))
    cache[key]=value;return value

class Canvas(tk.Canvas):
    """Keep original item colors so switching themes is lossless, also after redraw."""
    def __init__(self,*args,**kwargs):
        self._item_colors={};super().__init__(*args,**kwargs)
    def _create(self,itemType,args,kw):
        options=dict(kw)
        if itemType in ('text','line') and 'fill' not in options:options['fill']='black'
        original={k:v for k,v in options.items() if k in ('fill','outline')}
        for key,value in original.items():options[key]=color(self,value,'surface' if key=='fill' and itemType not in ('text','line') else 'text')
        item=super()._create(itemType,args,options);self._item_colors[item]=(itemType,original)
        return item
    def itemconfigure(self,tagOrId,cnf=None,**kw):
        if cnf is None and not kw or isinstance(cnf,str):return super().itemconfigure(tagOrId,cnf,**kw)
        options=dict(cnf or {},**kw)
        for item in self.find_withtag(tagOrId):
            kind,original=self._item_colors.get(item,(self.type(item),{}))
            original.update({k:v for k,v in options.items() if k in ('fill','outline')})
            self._item_colors[item]=(kind,original)
            mapped=dict(options)
            for key in ('fill','outline'):
                if key in mapped:mapped[key]=color(self,mapped[key],'surface' if key=='fill' and kind not in ('text','line') else 'text')
            super().itemconfigure(item,**mapped)
    itemconfig=itemconfigure
    def delete(self,*args):
        if 'all' in args:self._item_colors.clear()
        else:
            for tag in args:
                for item in self.find_withtag(tag):self._item_colors.pop(item,None)
        super().delete(*args)
    def apply_theme(self):
        for item,(kind,original) in self._item_colors.items():
            super().itemconfigure(item,**{key:color(self,value,'surface' if key=='fill' and kind not in ('text','line') else 'text') for key,value in original.items()})

class Appearance:
    def __init__(self,root,slot):
        self.root=root;self.path=USER_ROOT/'appearance.json';self.dark=False;self.original=weakref.WeakKeyDictionary();self.colors={}
        try:self.dark=json.loads(self.path.read_text(encoding='utf-8')).get('theme')=='dark'
        except (OSError,ValueError,TypeError):pass
        root.appearance=self
        self.switch=tk.Canvas(slot,width=56,height=28,highlightthickness=0,takefocus=True,cursor='hand2')
        self.switch._appearance_custom=True;self.switch.pack(padx=8,pady=5)
        self.switch.bind('<Button-1>',lambda e:self.toggle());self.switch.bind('<space>',lambda e:(self.toggle(),'break')[1]);self.switch.bind('<Return>',lambda e:self.toggle())
        self.switch.bind('<Enter>',lambda e:self.draw_switch(True));self.switch.bind('<Leave>',lambda e:self.draw_switch())
        self.switch.bind('<FocusIn>',lambda e:self.draw_switch(True));self.switch.bind('<FocusOut>',lambda e:self.draw_switch())
        from tooltips import Tooltip
        Tooltip(self.switch,'Alternar modo claro / escuro')
        root.bind_all('<Map>',self.mapped,add='+');self.apply()
    def toggle(self):
        self.dark=not self.dark;self.apply()
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True);temp=self.path.with_suffix('.tmp')
            temp.write_text(json.dumps({'theme':'dark' if self.dark else 'light'}),encoding='utf-8');temp.replace(self.path)
        except OSError:
            if hasattr(self.root,'status'):self.root.status.set('Tema aplicado; não foi possível salvar a preferência.')
    def draw_switch(self,hover=False):
        import math
        c=self.switch;p=DARK if self.dark else LIGHT;c.delete('all');c.configure(bg=p['bg'])
        c.create_rectangle(1,1,55,27,outline=p['glow'] if hover else p['border'])
        c.create_oval(6,6,22,22,fill=p['select'] if not self.dark else p['bg'],outline='')
        c.create_oval(11,11,17,17,fill='#e3b757',outline='')
        for i in range(8):
            a=i*math.pi/4;c.create_line(14+5*math.cos(a),14+5*math.sin(a),14+8*math.cos(a),14+8*math.sin(a),fill='#e3b757')
        c.create_oval(33,6,49,22,fill=p['accent'],outline='');c.create_oval(39,3,52,17,fill=p['bg'],outline='')
    def mapped(self,event):
        widget=event.widget
        if isinstance(widget,(tk.Tk,tk.Toplevel)):titlebar(widget,self.dark)
        if isinstance(widget,tk.Misc) and widget not in self.original:
            try:self.apply_widget(widget)
            except tk.TclError:pass
    def apply_widget(self,w):
        if getattr(w,'_appearance_light',False):
            w.configure(background='white')
            if hasattr(w,'apply_theme'):w.apply_theme()
            return
        if getattr(w,'_appearance_custom',False):return
        if isinstance(w,(tk.Tk,tk.Toplevel)):titlebar(w,self.dark)
        p=DARK if self.dark else LIGHT
        if isinstance(w,ttk.Treeview):
            if w not in self.original:
                self.original[w]={tag:w.tag_configure(tag) for tag in w.tk.splitlist(w.tk.call(w._w,'tag','names'))}
            for tag,opts in self.original[w].items():
                values={key:color(w,opts[key],'surface' if key=='background' else 'text') for key in ('background','foreground') if opts.get(key)}
                if values:w.tag_configure(tag,**values)
            w.tag_configure('row_hover',background=p['hover'])
        elif not isinstance(w,ttk.Widget):
            if w not in self.original:
                self.original[w]={key:w.cget(key) for key in ('background','foreground','insertbackground','selectbackground','selectforeground','activebackground','activeforeground','highlightbackground','highlightcolor','disabledforeground') if key in w.keys()}
            original=self.original[w];values={}
            for key,value in original.items():
                if not self.dark:values[key]=value;continue
                if key=='background':values[key]=p['field'] if isinstance(w,(tk.Text,tk.Entry,tk.Listbox,tk.Canvas)) else p['bg']
                elif key in ('foreground','insertbackground','selectforeground','activeforeground'):values[key]=p['text']
                elif key in ('selectbackground','activebackground'):values[key]=p['select']
                elif key=='disabledforeground':values[key]=p['muted']
                else:values[key]=p['border']
            if values:w.configure(**values)
            if isinstance(w,tk.Text):
                tags=getattr(w,'_appearance_tags',None)
                if tags is None:
                    tags={t:{k:w.tag_cget(t,k) for k in ('foreground','background')} for t in w.tag_names() if t!='sel'};w._appearance_tags=tags
                for tag,opts in tags.items():
                    w.tag_configure(tag,**{k:color(w,v,'surface' if k=='background' else 'text') for k,v in opts.items() if v})
        if hasattr(w,'apply_theme'):w.apply_theme()
        if hasattr(w,'_appearance_plot'):w._appearance_plot.apply_theme()
    def apply(self):
        p=DARK if self.dark else LIGHT;s=ttk.Style(self.root)
        s.configure('.',background=p['bg'],foreground=p['text'],bordercolor=p['border'],lightcolor=p['border'],darkcolor=p['border'],focuscolor=p['glow'])
        for name in ('TButton','TMenubutton','TCheckbutton','TRadiobutton','TNotebook.Tab'):
            s.configure(name,background=p['panel'],foreground=p['text'])
            s.map(name,background=[('disabled',p['bg']),('pressed',p['select']),('active',p['hover'])],foreground=[('disabled',p['muted']),('active',p['text'])],bordercolor=[('focus',p['glow']),('active',p['glow'])])
        for name in ('TEntry','TCombobox','TSpinbox'):
            s.configure(name,fieldbackground=p['field'],foreground=p['text'],insertcolor=p['text'],arrowcolor=p['text'])
            s.map(name,fieldbackground=[('readonly',p['field']),('disabled',p['bg'])],foreground=[('disabled',p['muted']),('readonly',p['text'])])
        s.configure('Treeview',background=p['field'],fieldbackground=p['field'],foreground=p['text'])
        s.map('Treeview',background=[('selected',p['select'])],foreground=[('selected',p['text'])])
        s.configure('Treeview.Heading',background=p['panel'],foreground=p['text']);s.map('Treeview.Heading',background=[('active',p['hover'])])
        s.map('TNotebook.Tab',background=[('selected',p['select']),('active',p['hover'])])
        s.configure('Accent.TButton',background=p['accent'],foreground='white');s.map('Accent.TButton',background=[('active',p['hover'])])
        for orient in ('Vertical','Horizontal'):
            s.configure(orient+'.TScrollbar',background=p['border'],troughcolor=p['bg']);s.map(orient+'.TScrollbar',background=[('active',p['glow'])])
            s.configure(orient+'.TProgressbar',background=p['accent'],troughcolor=p['field'])
        self.root.option_add('*TCombobox*Listbox.background',p['field']);self.root.option_add('*TCombobox*Listbox.foreground',p['text']);self.root.option_add('*TCombobox*Listbox.selectBackground',p['select'])
        def walk(w):
            self.apply_widget(w)
            for child in w.winfo_children():walk(child)
        walk(self.root);self.draw_switch()

