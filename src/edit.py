from finder import *
import difflib
from PIL import ImageDraw,ImageFont
import tempfile
from datetime import datetime
def transcribe(voice,progress=print):
    sf=signature(Path(voice))
    target=CACHE/('voice-'+hashlib.sha256(repr(sf).encode()).hexdigest()[:16]+'.json')
    if target.exists():return read(target)
    from faster_whisper import WhisperModel
    progress('Nhận diện giọng đọc tiếng Việt trên máy…')
    model=WhisperModel(str(MODELS/'whisper'),device='cpu',compute_type='int8',cpu_threads=5,local_files_only=True)
    pcm=cmd([FF,'-v','error','-nostdin','-i',str(voice),'-map','0:a:0','-vn','-ac','1','-ar','16000','-f','f32le','-'])
    segs,_=model.transcribe(np.frombuffer(pcm,dtype='<f4').copy(),language='vi',word_timestamps=True,vad_filter=True,beam_size=4,condition_on_previous_text=False)
    result=[(w.word,w.start,w.end) for s in segs for w in (s.words or []) if norm(w.word)]
    if not result:raise ValueError('Không nghe rõ lời. Hãy kiểm tra tệp giọng đọc riêng.')
    save(target,result)
    return result
def align(lines,voice,progress=print):
    words=transcribe(voice,progress)
    ref=[];beg=[]
    for line in lines:
        beg.append(len(ref))
        ref.extend(norm(line).split())
    hyp=[];times=[]
    for w,a,b in words:
        parts=norm(w).split()
        for i,t in enumerate(parts):
            times.append(a+(b-a)*i/len(parts))
            hyp.append(t)
    match=difflib.SequenceMatcher(None,ref,hyp,autojunk=False)
    if not ref or match.ratio()<.48:raise ValueError('Giọng và kịch bản khớp quá ít. Kiểm tra lại văn bản hoặc đặt giây thủ công.')
    pairs={i+k:times[j+k] for i,j,n in match.get_matching_blocks() for k in range(n)}
    end=duration(voice)
    pairs.setdefault(0,0.)
    pairs[len(ref)]=end
    keys=sorted(pairs)
    t=np.interp(beg,keys,[pairs[k] for k in keys]);t[0]=0
    cuts=np.rint(np.array(list(t)+[end])*30).astype(int)
    if min(np.diff(cuts))<9:raise ValueError('Có câu quá sát nhau, hãy gộp câu ngắn hoặc căn tay.')
    return dict(seconds=[round(float(x)/30,3) for x in np.diff(cuts)],match=round(100*match.ratio()),words=words)
def wrap(s,width=880):
    font=ImageFont.truetype('segoeuib.ttf',42)
    words=s.split()
    lines=[]
    while words:
        k=1
        while k<len(words) and font.getlength(' '.join(words[:k+1]))<width:k+=1
        lines.append(' '.join(words[:k]))
        words=words[k:]
    if len(lines)==2:
        w=s.split()
        best=min(range(1,len(w)),key=lambda i:max(font.getlength(' '.join(u)) for u in [w[:i],w[i:]]))
        lines=[' '.join(w[:best]),' '.join(w[best:])]
    if len(lines)>2 or any(font.getlength(l)>width for l in lines):raise ValueError('Phụ đề quá dài. Tách thành hai dòng kịch bản hoặc dùng dấu | để đổi chữ trong cùng cảnh.')
    return r'\N'.join(lines)
def captions(clips,folder,style):
    cap=pysubs2.SSAFile()
    cap.info.update(PlayResX='1080',PlayResY='1920',WrapStyle='2')
    st=pysubs2.SSAStyle(fontname="Segoe UI",fontsize=48 if style=='large' else 43,bold=True,alignment=pysubs2.Alignment.TOP_CENTER,outline=0.9,shadow=1.1,marginl=55,marginr=55,marginv=1376 if style=='large' else 1335)
    st.primarycolor=pysubs2.Color(249,247,242)
    st.outlinecolor=pysubs2.Color(11,14,20,86);st.backcolor=pysubs2.Color(0,0,0,90)
    cap.styles['Default']=st
    clean=pysubs2.SSAFile()
    for x in clips:
        parts=[v.strip() for v in x['text'].split('|') if v.strip()]
        weights=[max(2,len(v.split())) for v in parts]
        for i,s in enumerate(parts):
            start=x['frame']+round(sum(weights[:i])*x['frames']/sum(weights))
            end=x['frame']+round(sum(weights[:i+1])*x['frames']/sum(weights))
            markers=x.get('caption_ranges',[])
            if len(markers)==len(parts) and x.get('timed_text')==x['text'] and x.get('timed_frames')==x['frames']:
                left,right=markers[i]
                if 0<=left<right<=x['frames']:
                    start=x['frame']+left
                    end=x['frame']+right
            start=round(start/30*1000);end=round(end/30*1000)
            text=wrap(s.replace('{','(').replace('}',')').replace('\\',' '))
            cap.append(pysubs2.SSAEvent(start=start,end=end,text=r'{\fad(90,95)}'+text))
            clean.append(pysubs2.SSAEvent(start=start,end=end,text=text))
    cap.save(str(folder/'cap.ass'))
    clean.save(str(folder/'captions.srt'))
def layout(style,folder):
    w,h,y,r=(1080,952,380,175) if style=='large' else (956,690,614,197)
    mask=Image.new('L',(w*3,h*3))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w*3-1,h*3-1),r*3,fill=255)
    mask.resize((w,h),Image.Resampling.LANCZOS).save(folder/'mask.png')
    return w,h,y
def encode(args,out,cwd):
    for opts in (['-c:v','h264_nvenc','-preset','p5','-rc','vbr','-cq','16','-b:v','0','-g','60'],['-c:v','libx264','-preset','fast','-crf','17','-g','60']):
        try:
            cmd([FF,'-v','error','-y','-nostdin']+args+opts+['-pix_fmt','yuv420p','-an',out],cwd)
            return
        except ValueError:
            if 'libx264' in opts:raise
def mix(project,seconds,folder):
    args=[];g=[];tracks=[]
    has_voice=bool(project.get('voice'))
    for k,level in [('voice',-16),('music',-22 if has_voice else -17),('sfx',-29 if has_voice else -25)]:
        file=project.get(k)
        if not file:continue
        if not Path(file).is_file():raise ValueError('Thiếu âm thanh '+str(file))
        offset=float(project.get('sfx_at',0)) if k=='sfx' else 0
        if not 0<=offset<seconds:raise ValueError('Mốc hiệu ứng nằm ngoài video')
        vol=float(project.get(k+'_db',0))
        if not -50<=vol<=16:raise ValueError('Âm lượng ngoài giới hạn')
        args+=['-i',str(Path(file).resolve())]
        t=min(duration(file),seconds-offset)
        if k=='voice' and duration(file)>seconds+.12:raise ValueError('Bản thu dài hơn hình. Bấm Căn giọng hoặc tăng thời lượng.')
        extra='highpass=f=68,' if k=='voice' else ''
        fade=min(t/3,.05 if k=='voice' else .65)
        g.append(f'[{len(tracks)}:a]atrim=0:{t},asetpts=PTS-STARTPTS,{extra}loudnorm=I={level}:TP=-2:LRA=9,aresample=48000,aformat=channel_layouts=stereo,volume={vol}dB,afade=t=in:d=0.018,afade=t=out:st={t-fade}:d={fade},adelay={round(offset*1000)}:all=1,apad=whole_dur={seconds},atrim=end={seconds}[{k}]')
        tracks.append(k)
    if not tracks:return False
    if 'voice' in tracks and 'music' in tracks:
        g.extend(['[voice]asplit=2[speech][sc]','[music][sc]sidechaincompress=threshold=0.023:ratio=4:attack=22:release=380:makeup=1[duck]'])
        tracks=['speech' if x=='voice' else 'duck' if x=='music' else x for x in tracks]
    g.append(''.join('['+k+']' for k in tracks)+f'amix=inputs={len(tracks)}:duration=longest:normalize=0,alimiter=limit=0.86:level=false:latency=1,aresample=48000[a]')
    cmd([FF,'-v','error','-y']+args+['-filter_complex',';'.join(g),'-map','[a]','-t',str(seconds),'-c:a','pcm_s24le','mix.wav'],folder)
    return True
def render(project,lib,out,progress=print):
    clips=[];frame=0;time=0.
    if not project.get('clips'):raise ValueError('Thêm ít nhất một câu.')
    for i,x in enumerate(project['clips']):
        r=lib.byid.get(x.get('id'))
        if not r or x.get('pending'):raise ValueError(f'Dòng {i+1} chưa khóa cảnh. Xem và khóa cảnh rồi thử lại.')
        path=Path(r['source'])
        if list(signature(path))!=read(CACHE/r['id'].split('/')[0]/'shots.json')['info']:raise ValueError('Phim đã thay đổi. Quét lại nguồn.')
        time+=float(x['seconds'])
        n=round(time*30)-frame
        if n<6:raise ValueError('Mỗi đoạn cần ít nhất 0,2 giây')
        start=seek(r,n/30) if x.get('in') in (None,'') else float(x['in'])
        if start<r['start']-.001 or start+n/30>r['end']+.001:raise ValueError(f"Dòng {i+1} vượt ranh giới cảnh {r['start']:.2f}–{r['end']:.2f}s. Chia nhỏ câu hoặc đổi cảnh.")
        clips.append(dict(x,source=str(path),src_in=round(start,5),frames=n,frame=frame))
        frame+=n
    out=Path(out).resolve()
    out.mkdir(exist_ok=True,parents=True)
    style=project.get('style','large')
    seconds=frame/30
    dest=out/('AnimeCut-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    with tempfile.TemporaryDirectory(prefix='cut-',dir=ROOT) as tmp:
        d=Path(tmp)
        w,h,y=layout(style,d)
        captions(clips,d,style)
        progress('Phối giọng, nhạc và hiệu ứng…')
        tracks=mix(project,seconds,d)
        parts=[]
        for i,x in enumerate(clips):
            progress(f"Dựng cảnh {i+1}/{len(clips)} · {Path(x['source']).name}")
            n=x['frames']; offset=max(0,min(1,float(x.get('focus',.5))))
            filt=(f'[0:v:0]fps=30,setsar=1,split[fore][back];[fore]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-ow)*{offset}:(ih-oh)/2,format=yuv420p[scene];'
                f'[back]scale=72:128,gblur=sigma=7,eq=brightness=-0.025:contrast=0.10:saturation=0.5,lutyuv=y=val*0.29,scale=1080:1920,setsar=1[bg];'
                f'[1:v]format=gray[mask];[scene][mask]alphamerge[fg];[bg][fg]overlay=x=(W-w)/2:y={y},tpad=stop_mode=clone:stop_duration=0.15,format=yuv420p[v]')
            f=f'c{i:04d}.mp4'
            encode(['-ss',str(x['src_in']),'-t',str(n/30),'-i',x['source'],'-i','mask.png','-filter_complex',filt,'-map','[v]','-frames:v',str(n)],f,d)
            if abs(duration(d/f)-n/30)>.035:raise ValueError('Độ dài hình sai tại đoạn '+str(i+1))
            parts.append("file '"+f+"'")
        (d/'files.txt').write_text('\n'.join(parts),encoding='ascii')
        progress('Ghép phim và phụ đề…')
        encode(['-f','concat','-safe','1','-i','files.txt','-vf',f"ass=cap.ass,fade=in:0:6,fade=out:{max(0,frame-10)}:10",'-frames:v',str(frame)],'video.mp4',d)
        args=['-i','mix.wav','-c:a','aac','-ar','48000','-b:a','256k'] if tracks else []
        cmd([FF,'-v','error','-i','video.mp4']+args+['-c:v','copy','-movflags','+faststart','final.mp4'],d)
        if abs(duration(d/'final.mp4')-seconds)>.07:raise ValueError('Sai thời lượng xuất')
        dest.mkdir()
        shutil.copyfile(d/'captions.srt',dest/'Phu-de.srt')
        save(dest/'Du-an.json',dict(project,clips=clips))
        shutil.copyfile(d/'final.mp4',dest/'Video.mp4')
    return str(dest/'Video.mp4')
