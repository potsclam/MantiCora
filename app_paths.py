# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Installation resources are read-only; user data survives upgrades/uninstall."""
import os,sys
from pathlib import Path

def resource_root(executable=None,frozen=None):
    frozen=getattr(sys,'frozen',False) if frozen is None else frozen
    if not frozen:return Path(__file__).resolve().parent
    folder=Path(executable or sys.executable).resolve().parent
    # Flat installer/portable package; retain the historical developer layout.
    if (folder/'manticora-install.json').is_file():return folder
    return folder.parents[1]

ROOT=resource_root()
USER_ROOT=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'MantiCora'
DATA_ROOT=Path(os.environ['MANTICORA_DATA_DIR']).resolve() if os.environ.get('MANTICORA_DATA_DIR') else USER_ROOT if getattr(sys,'frozen',False) else ROOT

def engine_settings():
    return DATA_ROOT/'engines.json'
