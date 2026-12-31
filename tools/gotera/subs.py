import json
from PIL import ImageFont
FN=ImageFont.truetype("fonts/AMGSub.ttf",86)
w=json.load(open('words_t.json'));off=0;W=[x for x in w if x[0]<24];ch=[]
for k in range(24):
    q=[x for x in W if x[0]==k];ch+=[q[i:i+2] for i in range(0,len(q),2)]
ts=lambda s:f"{int(s//3600)}:{int(s%3600//60):02d}:{s%60:05.2f}"
RED="&H3A3AFF&";WH="&HFFFFFF&"
def make(mode,out):
    L=["[Script Info]","ScriptType: v4.00+","PlayResX: 1080","PlayResY: 1920","WrapStyle: 2","ScaledBorderAndShadow: yes","","[V4+ Styles]","Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
    "Style: S,AMG Sub,118,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1","","[Events]","Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for i,c in enumerate(ch):
        a=c[0][2]+off-.04;e=c[-1][3]+off+.1
        if i+1<len(ch):
            n=ch[i+1][0][2]+off-.04;e=n if n-e<.45 else e
        t=" ".join(x[1] for x in c);pos="{\\an5\\pos(540,1385)"
        if mode=="red":
            w2=FN.getlength(t)/2+46;h=74;r=34;x0,x1,y0,y1=540-w2,540+w2,1385-h,1385+h
            k=.55*r;P=f"m {x0+r:.0f} {y0} l {x1-r:.0f} {y0} b {x1-r+k:.0f} {y0} {x1:.0f} {y0+r-k:.0f} {x1:.0f} {y0+r} l {x1:.0f} {y1-r} b {x1:.0f} {y1-r+k:.0f} {x1-r+k:.0f} {y1} {x1-r:.0f} {y1} l {x0+r:.0f} {y1} b {x0+r-k:.0f} {y1} {x0:.0f} {y1-r+k:.0f} {x0:.0f} {y1-r} l {x0:.0f} {y0+r} b {x0:.0f} {y0+r-k:.0f} {x0+r-k:.0f} {y0} {x0+r:.0f} {y0}"
            L.append(f"Dialogue: 0,{ts(a)},{ts(e)},S,,0,0,0,,{{\\an7\\pos(0,0)\\1c&HFFFFFF&\\1a&H38&\\bord2\\3c&HFFFFFF&\\3a&H20&\\p1}}{P}")
            L.append(f"Dialogue: 1,{ts(a)},{ts(e)},S,,0,0,0,,{pos}\\1c&H1A10D8&}}{t}")
        else:
            for z in(0,1):L.append(f"Dialogue: 0,{ts(a)},{ts(e)},S,,0,0,0,,{pos}\\1c&H1A0C00&\\1a&H10&\\bord9\\3c&H1A0C00&\\3a&H30&\\blur18}}{t}")
            for j,x in enumerate(c):
                p=a if j==0 else x[2]+off-.02;q=e if j==len(c)-1 else c[j+1][2]+off-.02
                if q>p:L.append(f"Dialogue: 1,{ts(p)},{ts(q)},S,,0,0,0,,{pos}}}"+" ".join("{\\1c"+(RED if m==j else WH)+"}"+y[1] for m,y in enumerate(c)))
    open(out,"w").write("\n".join(L)+"\n")
make("red","sub_red.ass");make("word","sub_word.ass")
