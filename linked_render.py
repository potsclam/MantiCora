# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Pixel-bounded overview drawing and reusable AB1 sample summaries."""
import math,bisect
import numpy as np
from PIL import Image,ImageDraw,ImageTk
from appearance import color,palette
from collections import OrderedDict

def bases(view,row,first,last,y,reference,ref_index,selection):
    """One cached image per visible read instead of two Tk items per base."""
    from PIL import ImageFont
    from tkinter import font as tkfont
    from pathlib import Path
    import os
    from linked_view import COLORS
    key=raster_key(view,row,first,last,('bases',ref_index,selection))
    photo=raster(view,key)
    if photo is None:
        if not hasattr(view,'_base_font'):
            font=tkfont.Font(root=view,family='Consolas',size=11,weight='bold')
            pixels=max(10,round(abs(font.actual('size'))*float(view.tk.call('tk','scaling'))))
            try:view._base_font=ImageFont.truetype(str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/consolab.ttf'),pixels)
            except OSError:view._base_font=ImageFont.load_default(size=pixels)
        image=Image.new('RGBA',(max(1,math.ceil((last-first)*view.cell)),26))
        draw=ImageDraw.Draw(image);seq=row['sequence'];span=row['span']
        for i in range(first,last):
            present=row['indices'][i] is not None
            gap=span and span[0]<i<span[1] and not present
            mismatch=seq[i]!=reference[i] and (present or gap) and (reference[i]!='-' or ref_index<0)
            active=selection is not None and selection[0]<=i<selection[1]
            x=(i-first)*view.cell
            draw.rectangle((x,2,x+view.cell,23),fill=color(view.canvas,'#356caa' if active else '#fae3b4' if mismatch else '#f4f7fa'))
            if present or gap or seq[i]!='-':
                draw.text((x+view.cell/2,12),seq[i],font=view._base_font,anchor='mm',fill=color(view.canvas,'white' if active else COLORS.get(seq[i],'#7c6795')))
        photo=raster(view,key,image)
    view.canvas.create_image(view.left+first*view.cell,y-12,image=photo,anchor='nw',tags='bases')

def raster_key(view,row,first,last,kind):
    return (kind,id(row),first,last,view.cell,palette(view)['bg'])

def raster(view,key,image=None):
    cache=getattr(view,'_raster_cache',None)
    if cache is None:view._raster_cache=cache=OrderedDict()
    if image is not None:
        cache[key]=ImageTk.PhotoImage(image,master=view)
        while len(cache)>64:cache.popitem(last=False)
    photo=cache.get(key)
    if photo is not None:cache.move_to_end(key);view._frame_images.append(photo)
    return photo

def overview(view,row,first,last,y,reference,ref_index):
    from linked_view import COLORS
    key=(id(view.state()),ref_index)
    if getattr(view,'_mismatch_key',None)!=key:
        view._mismatch_key=key;view._mismatch_cache={}
        view._raster_cache=OrderedDict()
        view._reference_array=np.frombuffer(reference.encode('ascii'),dtype=np.uint8)
    image_key=raster_key(view,row,first,last,'mismatch')
    photo=raster(view,image_key)
    if photo is not None:
        view.canvas.create_image(view.left+first*view.cell,y+8,image=photo,anchor='nw',tags='mismatches');return
    cached=view._mismatch_cache.get(id(row))
    if cached is None:
        sequence=np.frombuffer(row['sequence'].encode('ascii'),dtype=np.uint8)
        valid=np.fromiter((i is not None for i in row['indices']),dtype=bool,count=len(sequence))
        if row['span']:valid[row['span'][0]+1:row['span'][1]]=True
        mask=(sequence!=view._reference_array)&valid
        if ref_index>=0:mask&=view._reference_array!=ord('-')
        cached=np.flatnonzero(mask);view._mismatch_cache[id(row)]=cached
    visible=cached[np.searchsorted(cached,first):np.searchsorted(cached,last)]
    if not len(visible):return
    pixels=np.floor((visible-first)*view.cell).astype(np.int32)
    pixels,which=np.unique(pixels,return_index=True)
    image=Image.new('RGBA',(max(1,math.ceil((last-first)*view.cell)+1),14))
    draw=ImageDraw.Draw(image)
    for x,i in zip(pixels,visible[which]):
        draw.line((int(x),0,int(x),13),fill=color(view.canvas,COLORS.get(row['sequence'][int(i)],'#af68ad')))
    photo=raster(view,image_key,image)
    view.canvas.create_image(view.left+first*view.cell,y+8,image=photo,anchor='nw',tags='mismatches')

def trace(view,row,first,last,y):
    from linked_view import COLORS
    cache=view._trace_cache;key=id(row);d=row['doc'];signals=d.trace['channels'];peaks=d.trace['peaks']
    image_key=raster_key(view,row,first,last,'trace')
    photo=raster(view,image_key)
    if photo is not None:
        view.canvas.create_image(view.left+first*view.cell,y,image=photo,anchor='nw',tags='chromatogram');return
    if key not in cache:
        segments=[];maximum=1
        if row['span']:
            for i in range(row['span'][0],row['span'][1]+1):
                a=row['indices'][i]
                if a is None or not 0<=a<len(d.origins):continue
                origin=d.origins[a]
                if origin is None or not 0<=origin<len(peaks):continue
                peak=peaks[origin]
                lo=round((peaks[origin-1]+peak)/2) if origin else max(0,peak-(peaks[1]-peak)//2) if len(peaks)>1 else max(0,peak-1)
                hi=round((peak+peaks[origin+1])/2) if origin+1<len(peaks) else peak+max(1,(peak-peaks[origin-1])//2) if origin else peak+1
                if hi<=lo:continue
                amplitudes={b:max(s[lo:hi+1],default=0) for b,s in signals.items()}
                maximum=max(maximum,*amplitudes.values());segments.append((i,lo,hi,amplitudes))
        cache[key]=([s[0] for s in segments],segments,maximum)
    columns,segments,maximum=cache[key]
    segments=segments[bisect.bisect_left(columns,first):bisect.bisect_left(columns,last)]
    complement={'A':'T','C':'G','G':'C','T':'A'};sign=row['strand']
    image=Image.new('RGBA',(max(1,math.ceil((last-first)*view.cell)+1),47));draw=ImageDraw.Draw(image)
    for base,signal in signals.items():
        ink=COLORS.get(complement.get(base,base) if sign==-1 else base,'#777777');bins={}
        for i,lo,hi,amplitudes in segments:
            if view.cell<9:
                x=round((i-first+.5)*view.cell);bins[x]=max(bins.get(x,0),amplitudes[base]);continue
            points=[];steps=min(50,hi-lo)
            for k in range(steps+1):
                sample=round(lo+(hi-lo)*k/steps) if sign==1 else round(hi-(hi-lo)*k/steps)
                if 0<=sample<len(signal):points.append(((i-first+k/steps)*view.cell,46-34*signal[sample]/maximum))
            if len(points)>=2:draw.line(points,fill=color(view.canvas,ink),width=1)
        for x,amplitude in bins.items():draw.line((x,46,x,round(46-34*amplitude/maximum)),fill=color(view.canvas,ink))
    photo=raster(view,image_key,image)
    view.canvas.create_image(view.left+first*view.cell,y,image=photo,anchor='nw',tags='chromatogram')

