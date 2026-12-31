import subprocess,numpy as np,torch,torchaudio,re,json,uroman as ur
T="ሌሊት ነው።|አዲስ አበባ ተኝታለች።|ግንቦት ሃያ ሰባት፣|አሥራ ዘጠኝ መቶ ሰማንያ ሦስት።|ኢሕአዴግ ከተማዋን ከተቆጣጠረ ገና ሰባት ቀኑ ነው።|ጎተራ።|በተለምዶ ስንቅና ትጥቅ በሚባለው ግቢ፣|የከተማዋ ትልቁ የጥይት ክምችት ተቀምጧል።|ምድር ተንቀጠቀጠች።|ሰማዩ በእሳት በራ።|ሮኬት፣ ጥይትና ፍንጣሪ፣|በዙሪያው ባሉ የድሆች ቤቶች ላይ ዘነበ።|ከሦስት ሰዓት ገደማ በኋላ፣|ሁለተኛው ግዙፍ ፍንዳታ።|መሐመድ አሚን እየቀረጸ ነበር።|ግራ እጁን አጣ።|የድምፅ ባለሙያው ጆን ማታይ ሕይወቱ አለፈ።|ወደ መቶ የሚጠጉ ሰዎች ሞቱ።|መቶ ሠላሳ ቆሰሉ።|ጊዜያዊው አስተዳደር፣|አሻጥረኞች ናቸው አለ።|ጎተራ ዛሬ ተለውጣለች።|ያ ሌሊት ግን፣|ባዩት ሰዎች ልብ ውስጥ አሁንም አለ።|ከአፍሪካ ሚዲያ ግሩፕ።|መልካም ግዜ።".split("|")
a=np.frombuffer(subprocess.run("ffmpeg -v error -i voice.wav -ac 1 -ar 16000 -f f32le -",shell=True,capture_output=True).stdout,np.float32).copy();a/=abs(a).max()
B=torchaudio.pipelines.MMS_FA;m=B.get_model();D=B.get_dict();U=ur.Uroman()
q=np.array([np.sqrt((a[i:i+3200]**2).mean()) for i in range(0,len(a)-3200,320)])
CUT=[(lambda c:(c+int(np.argmin(q[c:c+300])))*.02+.1)(int(x/.02)) for x in(14,28,42)]
cuts=[0]+[round(x*16000/320)*320 for x in CUT]+[len(a)]
E=[]
with torch.inference_mode():
    for i,j in zip(cuts,cuts[1:]):
        e,_=m(torch.tensor(a[i:j])[None]);n=round((j-i)/320);e=e[0];e=torch.cat([e,e[-1:].repeat(max(0,n-len(e)),1)])[:n];E.append(e)
E=torch.cat(E)[None]
W=[(k,w) for k,p in enumerate(T) for w in p.split()]
def rom(w):
    w=re.sub("[፣።?፤]","",w);s=re.sub("[^a-z']","",U.romanize_string(w,lcode="amh").lower());return s or "a"
toks=[[D[c] for c in rom(w)] for _,w in W];flat=[x for t in toks for x in t]
al,sc=torchaudio.functional.forced_align(E,torch.tensor([flat]));sp=torchaudio.functional.merge_tokens(al[0],sc[0].exp())
o=[];i=0
for (k,w),t in zip(W,toks):
    q=sp[i:i+len(t)];i+=len(t);o.append([k,w,round(q[0].start*.02,2),round(q[-1].end*.02,2),round(float(sum(x.score*len(x) for x in q)/sum(len(x) for x in q)),2)])
json.dump(o,open("words.json","w"),ensure_ascii=False)
for k in range(len(T)):
    q=[x for x in o if x[0]==k];print(k,q[0][2],q[-1][3]," ".join(f"{x[1]}:{x[4]}" for x in q))
