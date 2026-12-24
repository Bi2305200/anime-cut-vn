"""Test a staged or single-file build on Windows. All caches and renders go to a temporary profile."""
from pathlib import Path
import argparse, json, os, subprocess, tempfile, time, urllib.request as req, urllib.error, shutil
p=argparse.ArgumentParser()
p.add_argument('exe',type=Path)
p.add_argument('movie',type=Path)
p.add_argument('--voice',type=Path)
p.add_argument('--music',type=Path)
p.add_argument('--sfx',type=Path)
p.add_argument('--script',default='Hồi mới tập đấm bốc, mình hỏi thầy,|Bao giờ con mới hết run ạ?|Thầy cười bảo, tay run thì cứ để nó run.|Nhưng nhớ giơ lên để còn đỡ đòn.')
p.add_argument('--wait',type=int,default=80)
a=p.parse_args()
exe=a.exe.resolve()
with tempfile.TemporaryDirectory(prefix='Test an toàn ',dir=Path.cwd()) as t:
    d=Path(t)
    env=dict(os.environ,LOCALAPPDATA=t,USERPROFILE=t,PATH=os.environ['WINDIR']+r'\System32;'+os.environ['WINDIR'])
    movie=d/('Tập một'+a.movie.suffix)
    shutil.copyfile(a.movie,movie)
    child=subprocess.Popen([exe,'--no-open'],cwd=t,env=env,creationflags=subprocess.CREATE_NO_WINDOW)
    pid=child.pid
    try:
        for _ in range(a.wait*4):
            paths=list((d/'AnimeCutVN').glob('test-*.txt'))
            if paths and paths[0].stat().st_size:break
            if child.poll() not in (None,0):raise RuntimeError('Startup failed '+str(child.returncode))
            time.sleep(.25)
        else:raise RuntimeError('App startup timeout')
        pid=int(paths[0].stem.split('-')[-1])
        url=paths[0].read_text('utf8')
        origin=url.rsplit('/',2)[0]
        def api(action,**payload):
            r=req.Request(url+action,data=json.dumps(payload).encode('utf8'),headers={'Origin':origin,'Content-Type':'application/json','X-Editor':'local'})
            try:
                with req.urlopen(r,timeout=90) as fp:return json.load(fp)
            except urllib.error.HTTPError as e:raise RuntimeError(e.read().decode()) from None
        assert 'Phòng dựng' in req.urlopen(url).read().decode()
        print('UI ready',flush=True)
        print('scan',api('scan',source=str(movie)),flush=True)
        results=api('search',q='võ sĩ trên sàn đấu',kind='text',seconds=1)['list']
        assert results
        r=results[0]
        assert req.urlopen(url+'pic/'+r['id']).read(2)==b'\xff\xd8'
        print('clip',r['score'],flush=True)
        entry=dict(text='Tiến lên!',seconds=1,id=r['id'])
        preview=api('preview',**entry)
        assert req.urlopen(url+preview['url']).read(8)[4:]==b'ftyp'
        if a.voice:
            lines=[dict(text=s) for s in a.script.split('|')]
            aligned=api('align',voice=str(a.voice.resolve()),clips=lines)
            print('speech',aligned,flush=True)
        project={'source':str(movie),'clips':[entry],'style':'compact'}
        for k in ('music','sfx'):
            f=getattr(a,k)
            if f:project[k]=str(f.resolve())
        saved=api('save',**project)
        assert api('load',path=saved['path'])['project']==project
        target=api('render',**project)
        assert Path(target['path']).stat().st_size>2048
        assert (Path(target['path']).parent/'Phu-de.srt').is_file()
        print('OK: save, reload, preview, render',flush=True)
    finally:
        if pid==child.pid:
            if child.poll() is None:child.terminate()
        else:
            import ctypes
            h=ctypes.windll.kernel32.OpenProcess(1,False,pid)
            if h:
                ctypes.windll.kernel32.TerminateProcess(h,0)
                ctypes.windll.kernel32.CloseHandle(h)
        child.wait(timeout=15)
        time.sleep(1)
