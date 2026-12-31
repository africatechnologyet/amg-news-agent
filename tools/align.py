import subprocess,re,json
T="""በዚህች ጠባብ የባሕር በር የሚፈጠር ችግር፣|አዲስ አበባ ገበያ ድረስ ሊሰማ ይችላል።|ለምን?|ይህ ባብ ኤል መንደብ ነው።|ቀይ ባሕርን ከኤደን ባሕረ ሰላጤ ጋር ያገናኛል።|በአንድ በኩል የመን፣|በሌላ በኩል ጅቡቲና ኤርትራ ይገኛሉ።|በጠባቡ ቦታ ስፋቱ ሃያ ዘጠኝ ኪሎ ሜትር ብቻ ነው።|ነዳጅ ጫኝ መርከቦች የሚያልፉት፣|እያንዳንዳቸው ሦስት ኪሎ ሜትር ገደማ ስፋት ባላቸው ሁለት መስመሮች ነው።|ከእስያ ወደ አውሮፓ በስዊዝ ቦይ የሚጓዙ መርከቦች በዚህ በር ማለፍ አለባቸው።|በተለመደው ጊዜ፣|ከዓለም የባሕር ንግድ አሥር በመቶ ያህሉ በዚህ ያልፋል።|በሰርጡ መካከል ፔሪም የተባለች ትንሽ ደሴት አለች።|በመስከረም ወር፣|ደሴቷ በሁቲ ኃይሎች እጅ መውደቋን የየመን መንግሥት ምንጮች ተናግረዋል።|መርከቦች ይህን በር ሲሸሹ አፍሪካን ዞረው ይሄዳሉ።|ይህም ከአሥር እስከ አሥራ አራት ቀናት ይጨምራል።|ለኢትዮጵያ ጉዳዩ ቅርብ ነው።|ባለፈው በጀት ዓመት፣|ከወጪና ገቢ ጭነቷ ዘጠና ሰባት በመቶ ገደማው ያለፈው በጅቡቲ ነው።|ከእስያ ወደ ጅቡቲ የሚመጣ ዕቃ በሰርጡ አያልፍም።|ከአውሮፓ በስዊዝ የሚመጣው ግን ያልፋል።|ሰርጡ ሲታወክ ዕቃው ይዘገያል፣|የማጓጓዣ ዋጋም ሊጨምር ይችላል።|ሃያ ዘጠኝ ኪሎ ሜትር ብቻ ስፋት ያለው በር፣|ከመቶ ሠላሳ ሚሊዮን በላይ ሕዝብ ላላት አገር ትልቅ ትርጉም አለው።|ከአፍሪካ ሚዲያ ግሩፕ።|መልካም ግዜ።""".split("|")
o=subprocess.run("ffmpeg -i w0.mp3 -af silencedetect=-36dB:d=0.09 -f null -",shell=True,capture_output=True,text=True).stderr
D=re.search(r"Duration: 0+:(\d+):([\d.]+)",o);dur=int(D[1])*60+float(D[2])
S=[(0.,0.)]+[(float(a),float(b)) for a,b in zip(re.findall(r"silence_start: ([\d.]+)",o),re.findall(r"silence_end: ([\d.]+)",o))]
if S[1][0]<.1:S=[(0,S[1][1])]+S[2:]
if S[-1][1]<dur-.12:S.append((dur,dur))
n=len(T);sil=sum(b-a for a,b in S if b-a>.2);r=(dur-sil)/sum(map(len,T));INF=1e9
C=[[INF]*len(S) for _ in range(n+1)];B=[[0]*len(S) for _ in range(n+1)];C[0][0]=0
for i in range(1,n+1):
    for j in range(1,len(S)):
        for k in range(j):
            if C[i-1][k]>=INF:continue
            d=S[j][0]-S[k][1];e=r*len(T[i-1]);c=C[i-1][k]+((d-e)/(e+.4))**2*4-min(S[j][1]-S[j][0],.6)*1.2
            if c<C[i][j]:C[i][j]=c;B[i][j]=k
j=len(S)-1;P=[]
for i in range(n,0,-1):k=B[i][j];P.append([S[k][1],S[j][0],T[i-1]]);j=k
P=P[::-1];Z=1.1;L=.35
P=[[round(a/Z+L,2),round(b/Z+L,2),s] for a,b,s in P]
json.dump(P,open("../repo/styles/amg-sat/demo/voice.json","w"),ensure_ascii=False)
print(dur,"final",dur/Z+L)
for i,p in enumerate(P):print(i,p[0],p[1],round((p[1]-p[0])/len(p[2])*100,1),p[2][:28])
subprocess.run(f"ffmpeg -y -v error -i w0.mp3 -af atempo={Z} -ar 48000 -ac 2 voice75.wav",shell=True)
