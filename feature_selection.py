# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Geometric selection including both clicked annotation/primer intervals."""
def between_features(app,document,parts,extend=False):
    signature=(document.uid,str(document.record.seq));anchor=getattr(app,'_feature_selection_anchor',None)
    if extend and anchor and anchor[0]==signature:
        combined=anchor[1]+list(parts)
        return [(min(a for a,b in combined),max(b for a,b in combined))]
    app._feature_selection_anchor=(signature,list(parts))
    return list(parts)
