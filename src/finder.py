"""Local film index, independent of source sound. Python 3.12."""
from pathlib import Path
from functools import lru_cache
import json, os, hashlib, re, unicodedata, subprocess as sp, shutil, math, tempfile, sys
import numpy as np, cv2, pysubs2
from rapidfuzz import fuzz
from PIL import Image,ImageOps
from scenedetect.detectors import ContentDetector

ROOT=Path(os.environ['LOCALAPPDATA'])/'AnimeCutVN'
BUNDLE=Path(sys.executable).parent if getattr(sys,'frozen',False) else None
MODELS=(BUNDLE or ROOT)/'models'
CACHE=ROOT/'index'
CACHE.mkdir(parents=True,exist_ok=True)
EXT={'.mp4','.m4v','.mkv','.mov','.avi','.ts','.webm','.mts','.m2ts'}
FLAGS=getattr(sp,'CREATE_NO_WINDOW',0)
def exe(name):
    if BUNDLE:
        path=BUNDLE/'ffmpeg'/(name+'.exe')
        if not path.is_file(): raise RuntimeError('Thiếu '+str(path))
        return str(path)
    q=shutil.which(name)
    if q:return q
    dirs=(Path(os.environ['LOCALAPPDATA'])/'Microsoft/WinGet/Packages').glob('Gyan.FFmpeg_*/ffmpeg-*/bin/'+name+'.exe')
    try:return str(next(dirs))
    except StopIteration: raise RuntimeError('Thiếu '+name+' trong PATH')
FF=exe('ffmpeg')
FP=exe('ffprobe')
def cmd(args,cwd=None):
    p=sp.run(args,capture_output=True,cwd=cwd,creationflags=FLAGS)
    if p.returncode:raise ValueError(p.stderr.decode('utf8','replace')[-1300:] or 'FFmpeg gặp lỗi')
    return p.stdout
def duration(path):
    return float(cmd([FP,'-v','error','-show_entries','format=duration','-of','csv=p=0',str(path)]))
def read(path):return json.loads(Path(path).read_text('utf-8-sig'))
def save(path,data):
    f=Path(path)
    with tempfile.NamedTemporaryFile('w',encoding='utf8',delete=False,dir=f.parent) as tmp:
        json.dump(data,tmp,ensure_ascii=False,indent=2)
    os.replace(tmp.name,f)
def norm(t):
    return re.sub(r'\s+',' ',''.join(c for c in unicodedata.normalize('NFD',t.lower().replace('đ','d')) if c.isalnum() or c.isspace())).strip()
def unit(x):return x/np.maximum(1e-8,np.linalg.norm(x,axis=-1,keepdims=True))
def signature(f):return (str(f.resolve()),f.stat().st_size,f.stat().st_mtime_ns)
@lru_cache(None)
def net(name):
    import onnxruntime as ort
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=5
    return ort.InferenceSession(str(MODELS/(name+'.onnx')),sess_options=opts,providers=['CPUExecutionProvider'])
@lru_cache(None)
def language():
    from safetensors.numpy import load_file
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(MODELS/'tokenizer.json'))
    tok.enable_truncation(128)
    return tok,load_file(MODELS/'projection.safetensors')['linear.weight']
@lru_cache(128)
def textvec(q):
    tok,w=language()
    ids=np.asarray([tok.encode(q).ids],dtype=np.int64)
    v=net('text').run(None,dict(input_ids=ids,attention_mask=np.ones_like(ids)))[0].mean(axis=1)
    return unit(v@w.T)[0]
def vision(frames):
    arr=np.stack([cv2.resize(im,(224,224),interpolation=cv2.INTER_CUBIC)[:,:,::-1] for im in frames]).astype('float32')/255
    arr-=np.array([.48145466,.4578275,.40821073],dtype='float32')
    arr/=np.array([.26862954,.26130258,.27577711],dtype='float32')
    return unit(net('vision').run(None,{'pixel_values':arr.transpose(0,3,1,2).copy()})[0])
def scan_file(src,progress,step=2.0):
    fp=signature(src)
    key=hashlib.sha256(repr((fp,step,'v4')).encode()).hexdigest()[:24]
    d=CACHE/key
    d.mkdir(exist_ok=True)
    meta=d/'shots.json'
    if meta.is_file() and (d/'vectors.npy').is_file():return key
    dur=duration(src)
    if dur<=0:raise ValueError('Phim trống')
    rate=8
    proc=sp.Popen([FF,'-loglevel','error','-nostdin','-i',str(src),'-an','-sn','-map','0:V:0','-vf',f'fps={rate},scale=384:216:force_original_aspect_ratio=decrease,pad=384:216:(ow-iw)/2:(oh-ih)/2','-pix_fmt','bgr24','-f','rawvideo','-'],stdout=sp.PIPE,creationflags=FLAGS)
    detector=ContentDetector(threshold=21,min_scene_len=3)
    n=0; beg=0; group=[]; pending=[]; rows=[]; vectors=[]
    def flush():
        if pending:
            vectors.extend(vision(pending))
            pending.clear()
    def emit(stop):
        if not group:return
        span=stop-beg
        for ix in range(math.ceil(span/(step*rate))):
            pos=min(span-1,int((ix+.5)*span/math.ceil(span/(step*rate))))
            im=group[min(len(group)-1,pos)]
            tag=f'{len(rows):06d}'
            rows.append(dict(id=key+'/'+tag,start=beg/rate,end=min(dur,stop/rate),at=round((beg+pos)/rate,3)))
            (d/(tag+'.jpg')).write_bytes(cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,87])[1].tobytes())
            pending.append(im)
            if len(pending)>=10:flush()
    try:
        while True:
            buf=proc.stdout.read(384*216*3)
            if len(buf)!=384*216*3:break
            im=np.frombuffer(buf,dtype='uint8').reshape(216,384,3)
            cut=detector.process_frame(n,cv2.resize(im,(192,108)))
            if cut or n-beg>=rate*18:
                emit(n)
                group=[];beg=n
            group.append(im)
            n+=1
            if n%(rate*20)==0:progress(f'{src.name} · {min(99,int(n*100/rate/dur))}% · {len(rows)} ảnh')
        if proc.wait() or n==0 or n/rate<dur-2:raise ValueError('Không đọc hết được phim '+src.name)
        emit(n)
        flush()
    finally:
        proc.stdout.close()
        if proc.poll() is None:proc.kill();proc.wait()
    np.save(d/'vectors.npy',np.array(vectors,dtype=np.float32))
    save(meta,{'source':str(src),'info':fp,'frames':rows})
    return key
def subtitles(src):
    files=[f for f in src.parent.iterdir() if f.is_file() and f.suffix.lower() in {'.srt','.ass','.ssa','.vtt'} and (f.stem==src.stem or f.stem.startswith(src.stem+'.'))]
    results=[]
    for f in sorted(files):
        for enc in ('utf-8-sig','utf-16','cp1258'):
            try:
                subs=pysubs2.load(str(f),encoding=enc)
                results.extend((s.start/1000,s.end/1000,s.plaintext) for s in subs if s.plaintext.strip() and not s.is_comment)
                break
            except Exception:continue
    if not files:
        try:
            tracks=json.loads(cmd([FP,'-v','error','-select_streams','s','-show_entries','stream=index,codec_name:stream_tags=language','-of','json',str(src)]))['streams']
            tracks=[s for s in tracks if s['codec_name'] in ('ass','ssa','subrip','mov_text','webvtt','text')]
            tracks.sort(key=lambda s:{'vie':0,'vi':0,'eng':1}.get(s.get('tags',{}).get('language'),2))
            for s in tracks[:2]:
                data=cmd([FF,'-v','error','-i',str(src),'-map','0:'+str(s['index']),'-f','srt','-'])
                results.extend((e.start/1000,e.end/1000,e.plaintext) for e in pysubs2.SSAFile.from_string(data.decode('utf8','replace'),format_='srt'))
        except (ValueError,KeyError):pass
    return sorted(results)
class Library:
    def __init__(self,src,progress=print,step=2.):
        if not str(src).strip() or step not in (0.5,1,2):
            raise ValueError('Kiểm tra nguồn phim và bước lấy mẫu.')
        src=Path(src).resolve()
        if src.is_file():movies=[src]
        else:movies=sorted(f for f in src.rglob('*') if f.is_file() and f.suffix.lower() in EXT)
        if not movies:raise ValueError('Chọn một tập phim hoặc thư mục có phim.')
        self.rows=[];self.byid={};vs=[]
        from bisect import bisect_left
        for i,path in enumerate(movies):
            progress(f'{i+1}/{len(movies)} · {path.name}')
            key=scan_file(path,progress,step)
            d=CACHE/key
            rows=read(d/'shots.json')['frames']
            subs=subtitles(path)
            times=[s[0] for s in subs]
            for row in rows:
                a=bisect_left(times,row['at']-6)
                b=bisect_left(times,row['at']+step/2+.25)
                lines=[s[2] for s in subs[a:b] if s[1]>row['at']-step/2-.25]
                row.update(source=str(path),line=' '.join(lines)[:260])
                self.byid[row['id']]=row
            self.rows.extend(rows)
            vs.append(np.load(d/'vectors.npy',allow_pickle=False))
        self.mat=np.vstack(vs)
    def search(self,q='',mode='text',count=9,seconds=0):
        q=q.strip()
        if mode=='image':
            im=ImageOps.exif_transpose(Image.open(q)).convert('RGB')
            scores=self.mat@vision([np.array(im)[:,:,::-1]])[0]
        elif mode=='line':
            t=norm(q)
            if not t:raise ValueError('Thiếu câu thoại cần tìm')
            scores=np.array([fuzz.partial_ratio(t,norm(r['line']))/100 if len(norm(r['line']))>=min(len(t),6) else 0 for r in self.rows])
        elif mode=='text' and q:
            scores=self.mat@textvec(q)
        else:scores=np.arange(len(self.rows),0,-1)
        found=[];seen=set()
        for i in np.argsort(-scores):
            r=self.rows[i]
            if r['end']-r['start']<seconds:continue
            if mode=='line' and scores[i]<.56:continue
            k=(r['source'],r['start'])
            if k in seen:continue
            seen.add(k)
            found.append(dict(r,score=round(float(scores[i]),4)))
            if len(found)>=count:break
        return found
def thumb(row):return CACHE/(row['id']+'.jpg')
def seek(row,dur):
    if row['end']-row['start']+.001<dur:raise ValueError(f"Cảnh {Path(row['source']).name} quá ngắn cho {dur:.2f} giây. Chọn cảnh khác hoặc chia nhỏ câu.")
    pad=min(.14,max(0,(row['end']-row['start']-dur)/2))
    return max(row['start']+pad,min(row['end']-pad-dur,row['at']-dur/2))
def sheet(rows,path):
    from PIL import ImageDraw,ImageFont
    if not rows:raise ValueError('Không có cảnh phù hợp')
    board=Image.new('RGB',(1152,math.ceil(len(rows)/3)*264),'#10141d')
    p=ImageDraw.Draw(board)
    font=ImageFont.truetype('segoeui.ttf',16)
    for j,r in enumerate(rows):
        x,y=j%3*384,j//3*264
        board.paste(Image.open(thumb(r)),(x,y))
        label=f"{j+1:02}  {Path(r['source']).name[:22]}   {r['at']:.2f}s"
        p.text((x+10,y+221),label,font=font,fill='white')
    board.save(path,quality=91)
