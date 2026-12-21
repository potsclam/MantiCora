# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""MantiCora artwork shared by the desktop windows and packaged executable."""
from pathlib import Path
import tkinter as tk
import sys

ASSETS=Path(__file__).resolve().parent/'assets'
_native_icons={}

def set_app_identity():
    if sys.platform=='win32':
        import ctypes
        # Before the first Tk window. Frozen builds declare this in their manifest;
        # the fallback also covers direct Python launches. Tk 8.6 uses system DPI.
        try:
            user=ctypes.WinDLL('user32',use_last_error=True)
            user.SetProcessDpiAwarenessContext.argtypes=[ctypes.c_void_p]
            user.SetProcessDpiAwarenessContext.restype=ctypes.c_bool
            user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-2))
        except AttributeError:user.SetProcessDPIAware()
        shell=ctypes.WinDLL('shell32',use_last_error=True)
        shell.SetCurrentProcessExplicitAppUserModelID.argtypes=[ctypes.c_wchar_p]
        shell.SetCurrentProcessExplicitAppUserModelID.restype=ctypes.c_long
        shell.SetCurrentProcessExplicitAppUserModelID('MantiCora.Desktop')

def native_icon(window):
    """Give Windows a real small and large icon at the window's current DPI."""
    if sys.platform!='win32':return
    import ctypes
    from ctypes import wintypes as w
    user=ctypes.WinDLL('user32',use_last_error=True)
    user.GetAncestor.argtypes=[w.HWND,w.UINT];user.GetAncestor.restype=w.HWND
    user.GetDpiForWindow.argtypes=[w.HWND];user.GetDpiForWindow.restype=w.UINT
    user.GetSystemMetricsForDpi.argtypes=[ctypes.c_int,w.UINT];user.GetSystemMetricsForDpi.restype=ctypes.c_int
    user.LoadImageW.argtypes=[w.HINSTANCE,w.LPCWSTR,w.UINT,ctypes.c_int,ctypes.c_int,w.UINT];user.LoadImageW.restype=w.HANDLE
    user.SendMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM];user.SendMessageW.restype=ctypes.c_ssize_t
    hwnd=user.GetAncestor(window.winfo_id(),2)
    dpi=user.GetDpiForWindow(hwnd) or 96
    if getattr(window,'_manticora_icon_key',None)==(hwnd,dpi):return
    sizes=[]
    for kind,mx,my in [(0,49,50),(1,11,12)]:
        width=user.GetSystemMetricsForDpi(mx,dpi);height=user.GetSystemMetricsForDpi(my,dpi)
        key=(width,height)
        if key not in _native_icons:
            handle=user.LoadImageW(None,str(ASSETS/'manticora.ico'),1,width,height,0x10)
            if not handle:raise ctypes.WinError(ctypes.get_last_error())
            # Retain shared handles until process exit; multiple windows use them.
            _native_icons[key]=handle
        user.SendMessageW(hwnd,0x80,kind,_native_icons[key]);sizes.append(key)
    window._manticora_icon_key=(hwnd,dpi);window._manticora_icon_sizes=sizes

def apply_icon(window):
    try:
        window.iconbitmap(str(ASSETS/'manticora.ico'),default=str(ASSETS/'manticora.ico'))
    except tk.TclError:
        pass
    def mapped(event):
        if isinstance(event.widget,(tk.Tk,tk.Toplevel)):
            target=event.widget
            def refresh():
                if target.winfo_exists():native_icon(target)
            target.after_idle(refresh)
    window.bind_all('<Map>',mapped,add='+')
    window.bind_all('<Configure>',mapped,add='+')

def header_logo(parent):
    image=tk.PhotoImage(file=str(ASSETS/'manticora-32.png'))
    label=tk.Label(parent,image=image,bg=parent.cget('bg'),borderwidth=0)
    label.image=image
    label.pack(side='left',padx=(12,0))
    return label

def splash_art(parent):
    """Compact, DPI-scaled title panel; status remains live below the artwork."""
    from PIL import Image,ImageTk
    scale=max(1.0,min(parent.winfo_fpixels('1i')/96,1.75))
    scale=min(scale,(parent.winfo_screenwidth()-80)/900,(parent.winfo_screenheight()-100)/570)
    width,height=int(900*scale),int(490*scale)
    canvas=tk.Canvas(parent,width=width,height=height,bg='#ffffff',highlightthickness=0)
    canvas.pack(padx=int(16*scale),pady=(int(16*scale),0))
    art=Image.open(ASSETS/'manticora-splash.png').convert('RGBA').resize((width,height),Image.Resampling.LANCZOS)
    canvas.art=ImageTk.PhotoImage(art,master=parent)
    canvas.create_image(0,0,anchor='nw',image=canvas.art)
    # Clip the four corners visually without changing the source artwork.
    import math
    radius=12*scale
    for right,bottom in ((False,False),(True,False),(False,True),(True,True)):
        points=[0,0,radius,0]
        for i in range(13):
            angle=-math.pi/2-i*math.pi/24
            points.extend((radius+radius*math.cos(angle),radius+radius*math.sin(angle)))
        points.extend((0,0))
        coords=[(width-v if right else v) if i%2==0 else (height-v if bottom else v) for i,v in enumerate(points)]
        canvas.create_polygon(coords,fill='white',outline='white')
    canvas.create_text(int(245*scale),int(222*scale),text='MantiCora',font=('Palatino Linotype',-int(85*scale)),fill='#15131d',tags='title')
    canvas.create_text(int(245*scale),int(285*scale),text='Democratization of science',font=('Palatino Linotype',-int(27*scale)),fill='#15131d',tags='tagline')
    return canvas
