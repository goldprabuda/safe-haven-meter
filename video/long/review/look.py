import json,subprocess,sys,os,shutil
from PIL import Image
run,name,mode,out=sys.argv[1:5]; d=f'{run}/{name}'; t=json.load(open(d+'/timeline.json')); s=[x['t0'] for x in t['sections']]+[t['dur']-1]
tall=name!='youtube'; fr={'end':[1],'mid':[.45],'both':[.45,1]}[mode]; ids=[int(x) for x in sys.argv[5].split(',')] if len(sys.argv)>5 else range(len(s)-1)
T=[round(s[i]+(s[i+1]-s[i])*f-(.35 if f==1 else 0),2) for i in ids for f in fr]
shutil.rmtree(d+'/stills',ignore_errors=True)
subprocess.run(['node','video/v2/capture2.cjs',d,'still',*map(str,T)],check=True,stdout=subprocess.DEVNULL,env=dict(os.environ,PAGE='long',VW='1080' if tall else '1920',VH='1920' if tall else '1080',THEME=''))
w,h,c=(360,640,5) if tall else (640,360,3); r=-(-len(T)//c); im=Image.new('RGB',(c*(w+8),r*(h+8)),'white')
for k,x in enumerate(T): im.paste(Image.open(f'{d}/stills/t{x:g}.jpg').resize((w,h),Image.LANCZOS),((k%c)*(w+8),(k//c)*(h+8)))
im.save(out,quality=86); print(im.size)
