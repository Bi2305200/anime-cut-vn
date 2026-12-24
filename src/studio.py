"""Anime Cut VN. Run without arguments for a local, single-user editor."""
from edit import *
import argparse, webbrowser, threading, secrets, time, sys, traceback, queue
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from uuid import uuid4

HERE=Path(__file__).resolve().parent
HOME=Path(os.environ['USERPROFILE'])/'Videos'/'Anime Cut VN'
def log(line):
    if sys.stdout:print(line,flush=True)

def choose_path(kind):
    import tkinter as tk
    from tkinter import filedialog as fd
    root=tk.Tk()
    root.withdraw()
    root.attributes('-topmost',True)
    try:
        if kind=='folder':return fd.askdirectory(parent=root,title='Chọn thư mục phim')
        return fd.askopenfilename(parent=root,title='Anime Cut VN · Chọn tệp')
    finally:root.destroy()

def open_window(url):
    if BUNDLE:
        for key in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
            if not os.environ.get(key): continue
            exe=Path(os.environ[key])/'Microsoft/Edge/Application/msedge.exe'
            if exe.is_file():
                try:
                    sp.Popen([str(exe),'--app='+url,'--window-size=1380,900','--no-first-run',
                              '--user-data-dir='+str(ROOT/'window')],creationflags=FLAGS)
                    return
                except OSError:pass
    if not webbrowser.open(url):raise RuntimeError('Không mở được trình duyệt.')
def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['app','scan','search','render','align','pick'],default='app',nargs='?')
    p.add_argument('--source');p.add_argument('--out');p.add_argument('--project')
    p.add_argument('--query',default='');p.add_argument('--kind',default='text')
    p.add_argument('--seconds',type=float,default=0)
    p.add_argument('--step',type=float,choices=[.5,1.,2.],default=2.)
    p.add_argument('--no-open',action='store_true')
    a=p.parse_args()
    if a.mode=='app':return server(a.no_open)
    if a.mode=='pick':return log(choose_path(a.kind))
    if a.mode in ('search','scan'):
        if not a.source:p.error('--source required')
        lib=Library(a.source,log,a.step)
        if a.mode=='search':
            results=lib.search(a.query,a.kind,12,a.seconds)
            out=Path(a.out or 'matches');out.mkdir(exist_ok=True,parents=True)
            save(out/'results.json',results)
            if results:sheet(results,out/'preview.jpg')
            log(str(len(results))+' kết quả trong '+str(out))
        else:log(f'{len(lib.rows)} khung hình')
        return
    if not a.project:p.error('--project required')
    data=read(a.project)
    if a.mode=='align':
        res=align([c['text'].replace('|',' ') for c in data['clips']],data['voice'],log)
        for c,t in zip(data['clips'],res['seconds']):c['seconds']=t
        log(str(res['match'])+'%');save(a.out or 'aligned.json',data)
    else:log(render(data,Library(data['source'],log,data.get('step',2.)),a.out or HOME,log))

def server(hidden):
    HOME.mkdir(exist_ok=True,parents=True)
    dialogs=queue.Queue()
    demo=next((f for f in (ROOT/'demo'/'VoDai'/'Du-an.json',ROOT/'demo'/'Du-an.json') if f.is_file()),None)
    key=secrets.token_urlsafe(26)
    session=tempfile.TemporaryDirectory(dir=ROOT)
    class App:
        lib=None
        active=False
        updated=time.monotonic()
        status='Sẵn sàng'
        files={}
        def message(self,s):self.status=s
        def file(self,f):
            ident=uuid4().hex
            self.files[ident]=Path(f)
            return 'file/'+ident
        def run(self,op,j):
            if op=='pick':
                result=queue.Queue()
                dialogs.put((j['kind'],result))
                value=result.get()
                if isinstance(value,Exception):raise value
                return dict(path=value)
            if op=='load':
                f=demo if j.get('demo') else Path(j['path'])
                if not f:raise ValueError('Chưa có dự án mẫu trên máy.')
                if f.suffix.lower()!='.json':raise ValueError('Cần chọn tệp Du-an.json')
                pr=read(f)
                return dict(project=pr)
            if op=='scan':
                self.lib=Library(j['source'],self.message,float(j.get('step',2)))
                return dict(count=len(self.lib.rows),valid=[i for i in j.get('ids',[]) if i in self.lib.byid])
            if op=='save':
                d=HOME/('Du-an-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.json')
                save(d,j)
                return dict(path=str(d))
            if op=='open':
                os.startfile(str(HOME))
                return {}
            if op=='align':
                a=align([c['text'].replace('|',' ') for c in j['clips']],j['voice'],self.message)
                return {'seconds':a['seconds'],'match':a['match']}
            if self.lib is None:raise ValueError('Cần quét phim trước.')
            if op=='search':
                return dict(list=self.lib.search(j['q'],j['kind'],12,float(j['seconds'])))
            if op=='preview':
                r=self.lib.byid[j['id']]
                t=float(j['seconds'])
                start=seek(r,t) if j.get('in') in ('',None) else float(j['in'])
                if start<r['start'] or start+t>r['end']+.001:raise ValueError('Hãy đặt lại giây vào trong phạm vi cảnh')
                d=Path(session.name)/(uuid4().hex+'.mp4')
                encode(['-ss',str(start),'-t',str(t),'-i',r['source'],'-vf','scale=768:-2,fps=30'],str(d),session.name)
                return dict(url=self.file(d),start=round(start,3),end=r['end'],begin=r['start'],name=Path(r['source']).name)
            if op=='render':
                target=render(j,self.lib,HOME,self.message)
                return dict(path=target,url=self.file(target))
            raise ValueError('Lệnh chưa được hỗ trợ.')
    app=App()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def route(self):
            if self.headers.get('Host')!=address or not self.path.startswith('/'+key+'/'):return None
            app.updated=time.monotonic()
            return self.path.split('?',1)[0][len(key)+2:]
        def reply(self,data,kind='application/json',code=200):
            if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header('Content-Type',kind)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers();self.wfile.write(data)
        def do_GET(self):
            path=self.route()
            if path=='':self.reply((HERE/'editor.html').read_bytes(),'text/html; charset=utf-8')
            elif path=='status':self.reply(dict(status=app.status,demo=bool(demo)))
            elif path and path.startswith('pic/') and app.lib and path[4:] in app.lib.byid:
                self.reply(thumb(app.lib.byid[path[4:]]).read_bytes(),'image/jpeg')
            elif path and path.startswith('file/') and path[5:] in app.files:
                f=app.files[path[5:]]
                n=f.stat().st_size
                m=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
                a=int(m[1]) if m else 0;b=min(n-1,int(m[2])) if m and m[2] else n-1
                if not 0<=a<=b:return self.send_error(416)
                self.send_response(206 if m else 200)
                self.send_header('Content-Type','video/mp4');self.send_header('Accept-Ranges','bytes')
                if m:self.send_header('Content-Range',f'bytes {a}-{b}/{n}')
                self.send_header('Content-Length',str(b-a+1));self.end_headers()
                with f.open('rb') as fp:
                    fp.seek(a);remaining=b-a+1
                    while remaining>0:
                        block=fp.read(min(remaining,256*1024))
                        if not block:break
                        self.wfile.write(block);remaining-=len(block)
            else:self.send_error(404)
        def do_POST(self):
            op=self.route()
            if not op or self.headers.get('Origin')!='http://'+address or self.headers.get('X-Editor')!='local':return self.send_error(403)
            if not lock.acquire(False):return self.reply(dict(error='Đang xử lý, vui lòng đợi.'),code=409)
            app.active=True;app.status='Đang xử lý…'
            try:
                n=int(self.headers['Content-Length'])
                if n>2000000:raise ValueError('Dữ liệu quá lớn')
                j=json.loads(self.rfile.read(n))
                self.reply(app.run(op,j))
            except Exception as e:
                self.reply(dict(error=str(e)),code=400)
            finally:
                app.active=False;app.updated=time.monotonic();lock.release()
    lock=threading.Lock()
    srv=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    srv.timeout=0.25
    address='127.0.0.1:'+str(srv.server_port)
    url='http://'+address+'/'+key+'/'
    marker=ROOT/('test-'+str(os.getpid())+'.txt')
    if hidden:
        if BUNDLE:marker.write_text(url,encoding='utf8')
        else:log(url)
    else:open_window(url)
    try:
        while app.active or time.monotonic()-app.updated<120:
            srv.handle_request()
            try:kind,result=dialogs.get_nowait()
            except queue.Empty:continue
            try:result.put(choose_path(kind))
            except Exception as e:result.put(e)
    finally:
        srv.server_close();session.cleanup()
        if hidden and BUNDLE:marker.unlink(missing_ok=True)
if __name__=='__main__':
    try:main()
    except Exception:
        if sys.stderr:raise
        import tkinter.messagebox as box
        box.showerror('Anime Cut VN',traceback.format_exc()[-1200:])
