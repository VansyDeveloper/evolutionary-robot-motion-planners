"""Verify the frozen research records from a clean checkout or distribution."""
from pathlib import Path
import hashlib,sys,zipfile,subprocess
root=Path(__file__).resolve().parent
base=root/'experiment'
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def verify_media():
    import json,gzip
    def load(f): return json.loads((root/f).read_bytes())
    totals=0
    for p in (root/'film').glob('*.blend'):
        qa=load('film/qa/'+p.stem+'-transforms.json')
        assert qa['source_sha256']==digest(root/'film/raw'/qa['source'])
        assert qa['blend_sha256']==digest(p)
        assert qa['tracks']==13 and qa['hz']==20
        assert qa['samples']==13*(qa['last_tick']+1)
        totals+=qa['samples']
    assert totals==5681,totals
    locked=load('experiment/locked.json')
    records=load('lab/history.json')
    with zipfile.ZipFile(base/'evidence.zip') as archive:
        def batch(name):
            return json.loads(gzip.decompress(archive.read('runs/'+name+'.json.gz')))
        for t in ('peg','tool','poke'):
            for i,run in enumerate(records[t]):
                key=f'{t}-{i:02}'
                assert len(run['history'])==8
                for j,y in enumerate(run['history']):
                    r=batch(f'{key}-g{j}')['methods']['calibrated']
                    assert sum(row['success'] for row in r['val'])==y['score']
                    assert r['winner']==y['winner']
                    for p,row,origin,rec in zip(r['pop'],r['rows'],r['parents'],y['pop'],strict=True):
                        assert dict(**p,train=sum(z['success'] for z in row),origin=origin)==rec
                selection=locked[key]['chosen']['calibrated']
                assert run['selected']==selection['gen']
                test=batch(key+'-test')
                assert run['passed']==sum(z['success'] for z in test['rows']['calibrated'])
        idx=load('film/raw/index.json')
        assert len(idx)==12
        for record in idx:
            stem=record['name']
            task,kind,arm=stem.split('-')
            clip=load('film/raw/'+stem+'.json')
            trial=record['trial']
            result=batch(f'{task}-{trial:02}-test')
            rows=[z for z in result['rows'][arm] if z['seed']==clip['row']['seed']]
            assert rows==[clip['row']] and result['programs'][arm]==clip['program']
            assert len(clip['series'])==clip['row']['steps']+1
            assert (root/'film/raw'/(stem+'.mp4')).is_file()
    print('Verified 576 generations, 12 motion traces and',totals,'recorded body poses.',flush=True)

def restore_protocols():
    """Restore the two immutable text inputs used by the original run IDs."""
    sources = (
        ('experiment/registration.zip', 'PROTOCOL.md', 'experiment/PROTOCOL.md',
         'f8a8c76802fe76d3deb523d3230451d1ec37e9bffe75f6187df095fdcf3c135a'),
        ('evidence/protocols.zip', 'matched/PROTOCOL.md', 'matched/PROTOCOL.md',
         '31198e8129c00aba99a5dcb79015dfaa381d99d0d364b4613cb17bdcd0f8b1f3'),
    )
    for source, member, target, sha in sources:
        with zipfile.ZipFile(root / source) as archive:
            data = archive.read(member)
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f'Unexpected registration in {source}')
        path = root / target
        if not path.exists():
            with path.open('xb') as out:
                out.write(data)
        if path.read_bytes() != data:
            raise ValueError(f'{target} differs from the registered input')
    print('Verified both original protocol inputs for the run identifiers.', flush=True)


def main():
    if not __debug__: raise RuntimeError('Assertions must be enabled')
    inv=root/'SHA256SUMS'
    if not inv.exists():raise FileNotFoundError(inv)
    if inv.exists():
        entries=inv.read_text(encoding='utf-8').splitlines()
        for row in entries:
            sha,f=row.split('  ',1)
            assert digest(root/f)==sha, f
        print(len(entries),'files match SHA256SUMS',flush=True)
    for f,sha in [('evidence.zip','86cf25b6f55dcc7cf3be90ec118e547d06e64b0545237b24706c1e9eafaf4ab1'),
                  ('repeat_search.zip','33a775cfb9e151cddb4bc285713caafd8247394a3212d0806a7de8a4ec245089'),
                  ('locked.json','596de23a0c45c9575d90582954ba90c264930794b3d1136a470dd9fe9aaeb790')]:
        assert digest(base/f)==sha, f
    restore_protocols()
    if sys.argv[1:] == ['--prepare']:
        return
    verify_media()
    subprocess.run([sys.executable,'-B','check_study.py'],cwd=root,check=True)
    for cmd in [['-m','unittest','-q','test_contact'],['verify.py']]:
        subprocess.run([sys.executable,'-B',*cmd],cwd=base,check=True)
    for test in ['test_methods.py','verify.py']:
        subprocess.run([sys.executable,'-B',test],cwd=root/'matched',check=True)
    subprocess.run([sys.executable,'-B','verify_transfer.py'],cwd=root/'transfer',check=True)
if __name__=='__main__':main()
