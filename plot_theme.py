# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Theme on-screen plots at redraw while retaining original artist colors."""
import weakref
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg as BaseCanvas
from matplotlib.colors import to_hex
from appearance import manager,palette,color

class FigureCanvasTkAgg(BaseCanvas):
    def __init__(self,*args,**kwargs):
        self._original_artists=weakref.WeakKeyDictionary()
        super().__init__(*args,**kwargs);self._tkcanvas._appearance_plot=self
    def _set(self,artist,prop,value):
        original=self._original_artists.setdefault(artist,{})
        if prop not in original:original[prop]=getattr(artist,'get_'+prop)()
        getattr(artist,'set_'+prop)(value if manager(self._tkcanvas) and manager(self._tkcanvas).dark else original[prop])
    def _style(self):
        # Scientific figures retain their original light backgrounds and colors.
        for artist,props in list(self._original_artists.items()):
            for prop,value in props.items():getattr(artist,'set_'+prop)(value)
        self.figure.set_facecolor('white')
        for ax in self.figure.axes:ax.set_facecolor('white')
    def draw(self):
        self._style();super().draw()
    def apply_theme(self):self.draw_idle()
