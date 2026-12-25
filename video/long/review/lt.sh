# build lessons silently and make one sheet each: lt.sh 03-cpi 04-ppi ...
cd /home/claude/safe-haven-meter; S=/tmp/claude-0/-home-claude/4e8f8954-0259-5b72-bd07-e64b73182ce4/scratchpad/full
one() { t=$1; o=$S/t-$t; python3 video/long/make_long.py $o --topic=lesson-$t --fake-voice --no-video > $o.log 2>&1 || { echo "FAILED $t"; tail -4 $o.log; return; }
 grep -E "^(youtube|short):" $o.log | sed "s/^/$t /"; python3 $S/look.py $o youtube end $o-a.jpg >/dev/null; python3 $S/look.py $o short end $o-b.jpg > /dev/null
 python3 - $o <<'PY'
import sys; from PIL import Image; o=sys.argv[1]
a,b=Image.open(o+'-a.jpg'),Image.open(o+'-b.jpg'); c=Image.open(o+'/youtube-thumbnail.jpg').resize((640,360)); d=Image.open(o+'/short-thumbnail.jpg').resize((203,360)); s=Image.new('RGB',(1944,a.height+366),'white'); s.paste(a,(0,0)); b=b.crop((0,0,b.width,648)); s.paste(b.resize((int(b.width*360/b.height),360)),(860,a.height+3)); s.paste(c,(0,a.height+3)); s.paste(d,(648,a.height+3)); s=s.resize((1360,int(s.height*.7))); s.save(o+'.jpg',quality=84)
PY
}
export -f one; export S; printf '%s\n' "$@" | xargs -P 2 -I{} bash -c 'one {}'
