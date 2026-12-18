"""End-to-end isolated cold-cache integration on one verified page; no changes to source."""
from pipeline12 import *
import tempfile
def test():
 import pair10,pipeline12
 parent=Path.cwd();key='anayasa';orig=pair10.chapters
 before=hashlib.sha256((parent/'anayasa.pdf').read_bytes()).hexdigest()
 with tempfile.TemporaryDirectory(dir=parent) as tmp:
    try:
        os.chdir(tmp)
        shutil.copyfile(parent/'anayasa.pdf','anayasa.pdf')
        shutil.copytree(parent/'fast','fast')
        def single(k,b):return [(22,22,orig(k,b)[0][2],b['category'])]
        pair10.chapters=pipeline12.chapters=single
        rows=cold(key)
        assert len(rows)==2 and [x['number'] for x in rows]==[22,23]
        assert not any(x.get('row',{}).get('active') for x in rows)
        print('PASS fresh',[(x['number'],x.get('answer'),x['audit']['status']) for x in rows])
    finally:
        for f in [doc(key)]:f.close()
        doc.cache_clear();pair10.chapters=pipeline12.chapters=orig
        os.chdir(parent)
 assert before==hashlib.sha256(Path('anayasa.pdf').read_bytes()).hexdigest()
if __name__=='__main__':test()