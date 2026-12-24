"""Zip the clean runtime with stable file ordering, then bind it to the desktop launcher."""
import sys,zipfile,hashlib,shutil,subprocess,os,struct
from pathlib import Path
root=Path(__file__).resolve().parents[1]
dist=root/'dist'
app=dist/'AnimeCutVN'
data=root/'build'/'runtime.zip'
target=dist/'Anime-Cut-VN.exe'
if '--reuse' not in sys.argv:
    with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for p in sorted(app.rglob('*')):
            if not p.is_file():continue
            if p.suffix.lower() in ('.mp4','.mov','.mkv','.webm','.wav','.mp3','.dat','.env'):
                raise ValueError('Unexpected file '+p.name)
            z.write(p,p.relative_to(app))
    print('Packed',data.stat().st_size,flush=True)
if '--zip-only' in sys.argv:sys.exit(0)
with data.open('rb') as f:
    digest=hashlib.file_digest(f,'sha256').hexdigest()
cs=(root/'packaging'/'Launcher.cs').read_text('utf-8').replace('__SHA256__',digest)
src=root/'build'/'Entry.cs'
src.write_text(cs,'utf-8-sig')
stub=root/'build'/'Launcher.exe'
compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
subprocess.run([str(compiler),'/nologo','/optimize+','/target:winexe','/platform:x64','/r:System.IO.Compression.dll','/r:System.Windows.Forms.dll','/r:System.Drawing.dll','/win32icon:'+str(root/'packaging'/'studio.ico'),'/out:'+str(stub),str(src)],check=True)
with target.open('wb') as dest:
    for p in [stub,data]:
        with p.open('rb') as f:shutil.copyfileobj(f,dest,1024*1024)
    dest.write(struct.pack('<Q',data.stat().st_size))
with target.open('rb') as f:
    checksum=hashlib.file_digest(f,'sha256').hexdigest()
(target.with_suffix('.exe.sha256')).write_text(checksum+'  '+target.name+'\n','ascii')
print(target, target.stat().st_size,checksum)
