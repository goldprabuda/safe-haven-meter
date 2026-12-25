import sys, os, json, re, glob, datetime as dt, importlib.util
from PIL import Image
R='/home/claude/safe-haven-meter/video/long'; F='/tmp/claude-0/-home-claude/4e8f8954-0259-5b72-bd07-e64b73182ce4/scratchpad/full'; P=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,R)
import kit
D='2027-01-06 2027-01-11 2027-01-16 2027-01-20 2027-01-25 2027-01-27 2027-01-30 2027-02-03 2027-02-09 2027-02-15 2027-02-20 2027-02-24 2027-02-27 2027-03-03 2027-03-06 2027-03-10 2027-03-13 2027-03-17 2027-03-20 2027-03-24 2027-03-27 2027-03-31 2027-04-17'.split()
log=open('/tmp/lt.log').read(); out=[]
for d in sorted(glob.glob(R+'/lesson-*')):
    t=os.path.basename(d)[7:]; n=int(t[:2])
    if n<2: continue
    sp=importlib.util.spec_from_file_location('l'+t,d+'/lesson.py'); L=importlib.util.module_from_spec(sp); sp.loader.exec_module(L); plan,screens,texts,CH=kit.load(d)
    sec=float(re.search(rf'{t} youtube: ([\d.]+)',log)[1])*1.17; day=dt.date.fromisoformat(D[n-2]); po=texts.posts('youtube','ta','(நேரங்கள், குரல் வந்த பிறகு)'); so=texts.posts('short','ta','')
    lines=[x for c in CH for x in c[3]]
    out.append(dict(n=n,name=L.NAME,date=day.strftime('%a %-d %b 2027'),len=f'{int(sec//60)} min {int(sec%60/10)*10} s',ch=[dict(title=c[1],lines=c[3]) for c in CH],short=plan.TRAILER['ta'],title=po['youtube-title.txt'],desc=po['youtube-description.txt'],pin=po['youtube-pinned-comment.txt'],stitle=so['short-youtube.txt'],ig=so['short-instagram.txt']))
    for k,(w,h,c,tw,th,q,N) in {'a':(640,360,3,560,315,76,len(lines)),'b':(360,640,5,330,587,76,len(plan.TRAILER['ta']))}.items():
        s=Image.open(f'{F}/t-{t}-{k}.jpg'); o=Image.new('RGB',(tw,th*N))
        for i in range(N): x,y=(i%c)*(w+8),(i//c)*(h+8); o.paste(s.crop((x,y,x+w,y+h)).resize((tw,th),Image.LANCZOS),(0,i*th))
        o.save(f'{P}/img/L{n:02d}-{"wide" if k=="a" else "tall"}.jpg',quality=q)
    Image.open(f'{F}/t-{t}/youtube-thumbnail.jpg').resize((1100,619),Image.LANCZOS).save(f'{P}/img/L{n:02d}-cover.jpg',quality=82)
    assert len(L.TITLE)+len(f' | தங்கம் பாடம் {n}')<=100,(n,len(L.TITLE))
open(P+'/lessons.json','w').write('[\n'+',\n'.join(json.dumps(x,ensure_ascii=False) for x in out)+'\n]')
print([(x['n'],x['date'],x['len'],len(x['title'])) for x in out])
