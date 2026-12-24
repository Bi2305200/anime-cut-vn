"""Stage only pinned models, FFmpeg programs and license notices. No user media."""
import hashlib, importlib.metadata as meta, os, shutil, sys
from pathlib import Path
here=Path(__file__).resolve().parent
out=here.parent/'dist'/'AnimeCutVN'
assert (out/'AnimeCutVN.exe').exists()
def copy(f,d):
    d.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(f,d)
for line in (here/'models.sha256').read_text('ascii').splitlines():
    sha,name=line.split()
    path=Path(os.environ['LOCALAPPDATA'])/'AnimeCutVN'/'models'/name
    with path.open('rb') as inp:
        if hashlib.file_digest(inp,'sha256').hexdigest()!=sha:raise ValueError('Model checksum mismatch: '+name)
    copy(path,out/'models'/name)
for name in ('ffmpeg','ffprobe'):
    exe=Path(shutil.which(name))
    copy(exe,out/'ffmpeg'/exe.name)
    for notice in ['LICENSE','README.txt']:
        if (exe.parent.parent/notice).is_file():copy(exe.parent.parent/notice,out/'ffmpeg'/notice)
for pkg in meta.distributions():
    for f in pkg.files or []:
        if '.dist-info/' not in str(f) or not f.name.lower().startswith(('license','copying','notice','authors','copyright')):continue
        src=Path(pkg.locate_file(f))
        if src.is_file():copy(src,out/'licenses'/pkg.name/Path(*f.parts[1:]))
copy(Path(sys.base_prefix)/'LICENSE.txt',out/'licenses'/'Python.txt')
copy(here.parent/'THIRD_PARTY.md',out/'THIRD_PARTY.md')
print('Runtime assembled.',flush=True)
