# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Fetch exact PyPI source distributions and verify published SHA256; never execute."""
import argparse,hashlib,json,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def fetch(destination,names=None):
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    inventory=json.loads((ROOT/'DEPENDENCIAS.json').read_text(encoding='utf-8'));results=[]
    for item in inventory['packages']:
        if names and item['name'] not in names:continue
        entry={'name':item['name'],'version':item.get('version')}
        try:
            url='https://pypi.org/pypi/'+entry['name']+'/'+entry['version']+'/json'
            with urllib.request.urlopen(url,timeout=30) as r:meta=json.load(r)
            source=next(f for f in meta['urls'] if f['packagetype']=='sdist')
            with urllib.request.urlopen(source['url'],timeout=60) as r:data=r.read()
            digest=hashlib.sha256(data).hexdigest()
            if digest!=source['digests']['sha256']:raise ValueError('SHA256 divergente')
            filename=Path(source['filename']).name;(destination/filename).write_bytes(data)
            entry.update(status='downloaded_verified',file=filename,url=source['url'],sha256=digest,metadata_url=url)
        except Exception as e:entry.update(status='pending',reason=str(e))
        results.append(entry);print(entry['name']+': '+entry['status'],flush=True)
    (destination/'sources.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('destination');p.add_argument('--names',nargs='*');a=p.parse_args();fetch(a.destination,a.names)
