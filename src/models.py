from pathlib import Path
import urllib.request as req, hashlib, json, os, time, concurrent.futures
root=Path(os.environ["LOCALAPPDATA"])/'AnimeCutVN'/'models'
root.mkdir(exist_ok=True,parents=True)
jobs=[
 ('Xenova/clip-vit-base-patch32','6b7c523703ae26e39be4b03774966f8571c7f523',{'onnx/vision_model.onnx':'vision.onnx'}),
 ('sentence-transformers/clip-ViT-B-32-multilingual-v1','58edf8cada9e398793dca955574a48cbb7f18be2',{'onnx/model_quint8_avx2.onnx':'text.onnx','tokenizer.json':'tokenizer.json','2_Dense/model.safetensors':'projection.safetensors','1_Pooling/config.json':'pooling.json','2_Dense/config.json':'dense.json'}),
 ('Systran/faster-whisper-small','536b0662742c02347bc0e980a01041f333bce120',{f:'whisper/'+f for f in ['config.json','model.bin','tokenizer.json','vocabulary.txt']})]
def get(job):
 name,rev,files=job
 meta=json.load(req.urlopen('https://huggingface.co/api/models/'+name+'/revision/'+rev+'?blobs=true',timeout=30))
 desc={f['rfilename']:f for f in meta['siblings']}
 for src,dest in files.items():
  out=root/dest
  out.parent.mkdir(exist_ok=True)
  d=desc[src]
  def check(f):
   if not f.is_file() or f.stat().st_size!=d['size']:return False
   if d.get('lfs'):
    with f.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()==d['lfs']['sha256']
   return hashlib.sha1(('blob %s\0'%d['size']).encode()+f.read_bytes()).hexdigest()==d['blobId']
  if check(out): continue
  for n in range(3):
   try:
    print('fetch',dest,d['size'],flush=True)
    tmp=out.with_suffix(out.suffix+'.tmp')
    with req.urlopen('https://huggingface.co/'+name+'/resolve/'+rev+'/'+src+'?download=true',timeout=90) as r,tmp.open('wb') as fo:
     while chunk:=r.read(2**20):fo.write(chunk)
    if not check(tmp):raise ValueError('incomplete or hash mismatch')
    tmp.replace(out)
    print('verified',dest,flush=True)
    break
   except Exception as e:
    print(type(e).__name__,str(e)[:90],flush=True)
    if n==2: raise
    time.sleep(n+2)
with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(get,jobs))
