# SPDX-License-Identifier: GPL-3.0-only
"""Complete snapshots and atomic restoration of the three local banks."""
import copy,json,sqlite3,zlib,uuid
from datetime import datetime,timezone
from library_store import unpack
from library_recovery import validate

def protein_snapshot(app):
    from protein_library import bank
    from core import project_data
    _,docs,folders=bank(app)
    return copy.deepcopy(project_data(docs,folders))

def restore(main,protein,oligos,data):
    """Restore available banks in one rollback-journal transaction.

    Legacy backups leave banks absent from their payload unchanged.
    """
    data=copy.deepcopy(data);docs,folders=validate(data)
    if 'proteins' in data:
        pd,pf=validate(data['proteins'])
        if any(d.record.annotations.get('molecule_type')!='protein' for d in pd):
            raise ValueError('O backup de proteínas contém outro tipo de molécula.')
    if 'oligos' in data:
        from oligos import normalize
        rows=[normalize(r) for r in data['oligos']]
        if len({r['id'] for r in rows})!=len(rows):raise ValueError('Oligos duplicados no backup.')
        data['oligos']=rows
    paths=[main.path,protein.path,oligos.path]
    if len({p.resolve() for p in paths})!=3:raise ValueError('Os três bancos precisam de arquivos distintos.')
    preserved=main.path.parent/('before_restore_'+uuid.uuid4().hex[:12]);preserved.mkdir()
    # SQLite backup includes committed contents and keeps trash/history too.
    for name,path in zip(('sequences','proteins','oligos'),paths):
        with sqlite3.connect(path) as src,sqlite3.connect(preserved/(name+'.sqlite3')) as dest:src.backup(dest)
    with sqlite3.connect(main.path,timeout=10) as db:
        db.execute('ATTACH DATABASE ? AS protein',(str(protein.path),))
        db.execute('ATTACH DATABASE ? AS oligo',(str(oligos.path),))
        for schema in ('main','protein','oligo'):
            mode=db.execute(f'PRAGMA {schema}.journal_mode').fetchone()[0]
            if mode not in ('delete','truncate','persist'):
                raise RuntimeError('Restauração requer banco com journal de rollback: '+schema)
            db.execute(f'PRAGMA {schema}.synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        def write(schema,payload):
            row=db.execute(f'SELECT revision,payload FROM {schema}.library WHERE id=1').fetchone()
            if row:db.execute(f'INSERT INTO {schema}.backups(created,revision,payload) VALUES(?,?,?)',(datetime.now(timezone.utc).isoformat(),row[0],row[1]))
            db.execute(f'INSERT OR REPLACE INTO {schema}.library VALUES(1,?,?)',((row[0] if row else 0)+1,zlib.compress(json.dumps(payload,ensure_ascii=False).encode('utf-8'))))
        if 'proteins' not in data:
            row=db.execute('SELECT payload FROM protein.library WHERE id=1').fetchone()
            if row:data['proteins']=json.loads(zlib.decompress(row[0]))
        else:write('protein',data['proteins'])
        if 'oligos' in data:
            db.execute('DELETE FROM oligo.oligos');db.execute('DELETE FROM oligo.oligo_folders')
            db.executemany('INSERT INTO oligo.oligos VALUES(?,?,?,?,?)',[tuple(r[k] for k in ('id','name','sequence','note','folder')) for r in data['oligos']])
            of=set(data.get('oligo_folders',[]))|{r['folder'] for r in data['oligos']}
            db.executemany('INSERT INTO oligo.oligo_folders VALUES(?)',[(f,) for f in sorted(of)])
            data['oligo_folders']=sorted(of)
        else:
            data['oligos']=[dict(zip(('id','name','sequence','note','folder'),r)) for r in db.execute('SELECT id,name,sequence,note,folder FROM oligo.oligos')]
            data['oligo_folders']=[r[0] for r in db.execute('SELECT name FROM oligo.oligo_folders')]
        write('main',data)
    return preserved

def apply_to_app(app,data):
    from protein_library import bank
    from oligo_library import store_for,refresh_library
    from library_store import fingerprint
    if app.busy or getattr(app,'importing',False):raise RuntimeError('Aguarde ou cancele a análise/importação antes de restaurar.')
    if not app.save_library():raise RuntimeError('Não foi possível preservar as alterações atuais.')
    protein,_,_=bank(app)
    preserved=restore(app.library_store,protein,store_for(app),data)
    app.docs,app.folders=app.library_store.load()
    pd,pf=protein.load();app.protein_bank=(protein,pd,pf)
    for w in app.sequence_windows+app.linked_windows:
        if w.winfo_exists():w.destroy()
    app.sequence_windows=[];app.linked_windows=[];app.current=None;app.active_folder=None
    app.build_folders(collapse=True);app.refresh();refresh_library(app)
    app._saved_fingerprint=fingerprint(app);app._autosave_failed=False;app.save_status.set('Salvo · bancos restaurados')
    return preserved
