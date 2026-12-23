"""Can she tell the customer from the background and from her own echo? Made-up calls where the answers are known.   python -m scripts.check_noise [old]
Free, except the first time: about Rs 1 of Koyal credit for the voices (customers, and people in the room), kept in data/voices."""
import asyncio, glob, os, sys
import numpy as np
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt
from agent import config as C

D, SR, F = C.ROOT / "data" / "voices", 16000, 320
rd=lambda f:np.frombuffer(open(f,"rb").read(),"<i2").astype(float); rms=lambda x:np.sqrt(np.mean(x**2)+1e-9)
def active(x):
    n=len(x)//F; e=np.sqrt((x[:n*F].reshape(n,F)**2).mean(1)); return e>e.max()*.06
def trimmed(x): a=np.where(active(x))[0]; return x[a[0]*F:(a[-1]+1)*F]
def lev(x,r): return x*r/rms(x[np.repeat(active(x),F)] if len(x)>F else x)
def room(x,ms,wet,seed,direct=1.):
    r=np.random.default_rng(seed); n=int(SR*ms/1000*3); h=r.normal(size=n)*np.exp(-np.arange(n)/(SR*ms/1000)); h*=wet/np.linalg.norm(h); h[0]+=direct; return fftconvolve(x,h)[:len(x)]
def fan(n,r): x=r.normal(size=n); return sosfilt(butter(2,[80,900],"band",fs=SR,output="sos"),x)
def traffic(n,r):
    x=sosfilt(butter(2,[50,500],"band",fs=SR,output="sos"),r.normal(size=n)); t=np.arange(n)/SR; x*=1+.6*np.sin(2*np.pi*.13*t+1)+.3*np.sin(2*np.pi*.31*t); x/=rms(x); i=0
    while i<n:
        i+=int(SR*r.uniform(3,7)); d=int(SR*r.uniform(.2,.9)); e=min(n,i+d)
        if e>i: tt=np.arange(e-i)/SR; f=r.uniform(380,520); x[i:e]+=2.2*(np.sign(np.sin(2*np.pi*f*tt))+np.sign(np.sin(2*np.pi*f*1.26*tt)))*.5
    return x
def talkers(n,r,k,wet=.8,direct=.6):
    fs=sorted(glob.glob(str(D / "bg_*.pcm"))); out=np.zeros(n)
    for j in range(k):
        i=int(r.uniform(0,SR*3)) if k>1 else int(SR*.5)
        while i<n:
            x=room(lev(trimmed(rd(fs[r.integers(len(fs))])),1000),90,wet,int(r.integers(1e6)),direct); e=min(n,i+len(x)); out[i:e]+=x[:e-i]; i=e+int(SR*(r.uniform(.2,1.) if k>1 else r.uniform(.8,2.5)))
    return out
def clatter(n,r):
    x=np.zeros(n); i=0
    while i<n:
        i+=int(SR*r.uniform(.4,2.)); d=int(SR*.12); e=min(n,i+d)
        if e>i: x[i:e]+=r.normal(size=e-i)*np.exp(-np.arange(e-i)/(SR*.02))*r.uniform(.5,1.5)
    return x+.05*r.normal(size=n)
KINDS={"fan":fan,"traffic":traffic,"crowd":lambda n,r:talkers(n,r,6),"nearby":lambda n,r:talkers(n,r,1),"clatter":clatter}
_her=None
def her():
    global _her
    if _her is None:
        _her=[]
        for f in sorted(glob.glob(str(C.ROOT / "cache/*.neha.pcm"))):
            x=rd(f)
            if 6<len(x)/24000<11: _her.append(resample_poly(x,2,3))
            if len(_her)>=6: break
        _her.append(resample_poly(rd(max(glob.glob(str(C.ROOT / "cache/*.neha.pcm")),key=os.path.getsize)),2,3))
    return _her
def scene(noise=None,snr=10,echo=0.,who="ishaan",seed=0,loud=2000,delay=.18,jitter=0):
    """She speaks, he answers, a quiet stretch, she speaks and he cuts in, he gives two short answers."""
    r=np.random.default_rng(seed+17); c=[lev(trimmed(rd(D / f"cust_{who}_{i}.pcm")),loud) for i in range(8)]; H=her(); sec=lambda s:int(s*SR); parts=[]; t=sec(.4)
    P=[];Cq=[]
    P.append((t,H[-1][:sec(14)])); t+=len(P[-1][1])+sec(1.1); Cq.append((t,c[1])); t+=len(c[1])+sec(5)
    P.append((t,H[seed%6])); Cq.append((t+sec(3),c[4])); t+=sec(3)+len(c[4])+sec(1.5); P[-1]=(P[-1][0],P[-1][1][:sec(3.9)])     # she stops when he cuts in
    P.append((t,H[(seed+1)%6][:sec(5)])); t+=len(P[-1][1])+sec(.8); Cq.append((t,c[5])); t+=len(c[5])+sec(2.5); Cq.append((t,c[3])); t+=len(c[3])+sec(2); Cq.append((t,c[7])); t+=len(c[7])+sec(3)
    n=t//F*F; ref=np.zeros(n); cust=np.zeros(n); truth=np.zeros(n//F,bool); she=np.zeros(n//F,bool)
    for i,x in P: e=min(n,i+len(x)); ref[i:e]+=x[:e-i]; she[i//F:e//F]=1
    for i,x in Cq:
        e=min(n,i+len(x)); cust[i:e]+=x[:e-i]; a=active(x); k=i//F; truth[k:k+len(a)]|=a[:len(truth)-k]
    y=room(cust,40,.15,3)
    if noise: z=KINDS[noise](n,r); y=y+z*(loud*10**(-snr/20)/rms(z[np.abs(z)>0] if noise in("nearby",) else z))
    if echo: d=sec(delay); y=y+room(np.r_[np.zeros(d),ref[:-d]],70,.6,9)*(loud*echo/rms(ref[np.repeat(she,F)]))
    y+=r.normal(size=n)*8; return np.clip(y,-32000,32000).astype("<i2"),truth,she,[(i/SR,len(x)/SR) for i,x in Cq],ref.astype("<i2")
SCENES=[("quiet",{}),("fan 10 dB",dict(noise="fan",snr=10)),("fan 5 dB",dict(noise="fan",snr=5)),("traffic 10",dict(noise="traffic",snr=10)),("traffic 5",dict(noise="traffic",snr=5)),("crowd 15",dict(noise="crowd",snr=15)),("crowd 8",dict(noise="crowd",snr=8)),("nearby 15",dict(noise="nearby",snr=15)),("nearby 8",dict(noise="nearby",snr=8)),("clatter 5",dict(noise="clatter",snr=8)),("echo soft",dict(echo=.12)),("echo loud",dict(echo=.5)),("echo+crowd",dict(echo=.35,noise="crowd",snr=12)),("soft voice",dict(loud=700,noise="fan",snr=12))]
def run(make,kw,seed,who):
    y,truth,she,Q,ref=scene(seed=seed,who=who,**kw); g=make(); st=she.copy(); n=len(truth); on=np.zeros(n,bool); ev=[]; play=np.convolve(she,np.ones(16),"full")[:n]>0
    for k in range(n):
        s=g.step(y[k*F:(k+1)*F].tobytes(),bool(she[k]),ref[k*F:(k+1)*F].tobytes()); on[k]=s[0]
        if s[1]: ev.append((s[1],k*F/SR))
    b=int(getattr(g,'PRE',0)/.02)
    if b: raw=on.copy(); on=np.array([raw[k:k+b+1].any() for k in range(n)])      # what is sent includes a short look back
    near=np.convolve(truth,np.ones(61),"same")>0       # within .6 s of real speech
    A_=[];lat=[];miss=0
    for i,(t,d) in enumerate(Q):
        a=[x for e,x in ev if e=="start" and t-.15<=x<=t+d]; b=[x for e,x in ev if e=="stop" and x>=t+d-.35]; got=on[int(t*50):int((t+d)*50)+1][truth[int(t*50):int((t+d)*50)+1]].mean(); A_.append(got)
        if b and got>.3: lat.append(b[0]-(t+d))
        else: lat.append(9)
    false=on&~near; starts=np.sum(np.diff(np.r_[0,false.astype(int)])==1); over=on&she&~near
    return np.mean(A_),false.sum()*.02/(n*.02)*60,np.sum(np.diff(np.r_[0,over.astype(int)])==1),np.median(lat),np.mean([l>1.2 for l in lat]),A_[1]
def table(make,label,scenes=SCENES,seeds=(0,1)):
    print(f"\n{label}\n{'':12} heard%  background let in s/min  false cut-ins  end noticed s  late/never%  barge-in heard%")
    from concurrent.futures import ProcessPoolExecutor
    J=[(make,kw,s,w) for _,kw in scenes for s in seeds for w in("ishaan","meera")]
    with ProcessPoolExecutor(8) as ex: R=list(ex.map(run_,J))
    k=len(seeds)*2; T=[]
    for i,(nm,_) in enumerate(scenes): q=np.mean(R[i*k:(i+1)*k],0); T.append(q); print(f"{nm:12} {q[0]*100:6.0f} {q[1]:14.1f} {q[2]:18.1f} {q[3]:14.2f} {q[4]*100:12.0f} {q[5]*100:14.0f}")
    q=np.mean(T,0); print(f"{'ALL':12} {q[0]*100:6.0f} {q[1]:14.1f} {q[2]:18.1f} {q[3]:14.2f} {q[4]*100:12.0f} {q[5]*100:14.0f}")
def run_(a): return run(*a)
UNSEEN=[("quiet",{}),("very soft",dict(loud=450)),("shouting",dict(loud=6000)),("fan 7",dict(noise="fan",snr=7)),("traffic 7",dict(noise="traffic",snr=7)),("crowd 10",dict(noise="crowd",snr=10)),("crowd 6",dict(noise="crowd",snr=6)),("nearby 12",dict(noise="nearby",snr=12)),("nearby 6",dict(noise="nearby",snr=6)),("clatter 3",dict(noise="clatter",snr=3)),("echo late",dict(echo=.3,delay=.45)),("echo v loud",dict(echo=.9)),("echo+traffic",dict(echo=.3,noise="traffic",snr=10)),("echo+nearby",dict(echo=.25,noise="nearby",snr=12))]


def early_(a):
    """He cuts in 2 s into her opening, before she has ever heard him: "don't call me again" must get through. (seconds until he is let in, share of his words sent)"""
    make,noise,snr,echo,who,seed=a; rng=np.random.default_rng(seed); sec=lambda s:int(s*SR); ref=her()[-1][:sec(12)]; n=len(ref)//F*F; ref=ref[:n]; c=lev(np.concatenate([trimmed(rd(D/f"cust_{who}_4.pcm")),trimmed(rd(D/f"cust_{who}_7.pcm"))]),2000)
    y=np.zeros(n); y[sec(2):sec(2)+len(c)]+=c; d=sec(.25); y+=room(np.r_[np.zeros(d),ref[:-d]],70,.6,9)*echo*2000/rms(ref)+rng.normal(size=n)*8
    if noise: z=KINDS[noise](n,rng); y+=z*2000*10**(-snr/20)/rms(z[np.abs(z)>0])
    g=make(); on=[]
    for k in range(n//F): on.append(g.step(np.clip(y[k*F:(k+1)*F],-32000,32000).astype("<i2").tobytes(),True,ref[k*F:(k+1)*F].astype("<i2").tobytes())[0])
    on=np.array(on); w=on[100:100+len(c)//F]; before=on[:98].any(); return (np.argmax(w)*.02 if w.any() else 9), w.mean(), before


def early(make,label):
    from concurrent.futures import ProcessPoolExecutor
    P=[("quiet",None,0,0),("soft echo",None,0,.12),("echo",None,0,.35),("loud echo",None,0,.5),("traffic","traffic",8,0),("crowd","crowd",10,0),("nearby","nearby",12,0),("echo+crowd","crowd",12,.3)]
    J=[(make,k,s,e,w,q) for _,k,s,e in P for w in("ishaan","meera") for q in(1,2)]
    with ProcessPoolExecutor(8) as ex: R=np.array(list(ex.map(early_,J)),float).reshape(len(P),4,3)
    print(f"\n{label}: cutting in during the opening"); [print(f"{p[0]:12} let in after {np.round(r[:,0],2)} s, words sent {r[:,1].mean()*100:.0f}%, let in someone else before {r[:,2].mean()*100:.0f}%") for p,r in zip(P,R)]


class New:
    """agent/ear.py, fed the way the agent feeds it"""
    PRE=.3
    def __init__(s):
        from agent.ear import Ear
        s.p=False; s.r=None; s.g=Ear(lambda:s.p,lambda n:s.r)
    def step(s,pcm,she,ref): s.p=she; s.r=np.frombuffer(ref,"<i2").astype(float) if she else None; o,e=s.g(pcm,0.); return s.g.open,(e[0] if e else None)


class Old:
    """speech.Gate, by loudness alone"""
    def __init__(s):
        from agent.speech import Gate,Pause
        s.p=False; s.g=Gate(lambda:s.p); s.e=Pause(); s.t=0.
    def step(s,pcm,she,ref):
        s.p=she; s.g(pcm,0); s.t+=.02; o=s.g.open_for>0; return o,s.e.hear(pcm if o else bytes(len(pcm)),s.t)


async def voices():
    """People to talk to her, and people in the room"""
    import aiohttp
    from agent.speech import auth
    A={"ishaan":"nzWUWk5ShuIYGSosxESk","meera":"6uWzc4xFj31t4jNJUaED","aman":"OmziUEKO4d83QuGMo3bP","karan":"34AUgJTl9p1TLO99Mc7E","prerna":"3gVUACYdS3ibtu8qPruB"}
    say=["हाँ जी बोलिए, मैं सुन रहा हूँ।","मैं salaried हूँ, नब्बे हज़ार salary है।","Infosys में काम करता हूँ।","हाँ, HDFC का एक loan है, बाईस हज़ार EMI जाती है।","एक minute रुकिए, पहले ये बताइए कि rate कितना है?","हाँ।","नहीं।","ठीक है, भेज दीजिए।"]
    bg=["अरे सुनो, वो file कहाँ रखी है? मैंने कल यहीं table पर रखी थी, अब मिल नहीं रही। ज़रा देखना, शायद अलमारी में होगी।","नहीं यार, आज शाम को नहीं हो पाएगा। कल सुबह मिलते हैं, फिर आराम से बैठकर बात करते हैं इस बारे में।","आज के मुख्य समाचार। दिल्ली में तापमान में गिरावट दर्ज की गई है, और अगले दो दिन तक ठंड बढ़ने की संभावना है।"]
    D.mkdir(parents=True,exist_ok=True)
    async with aiohttp.ClientSession() as h:
        for v,i,t,kind in [(v,i,t,"cust") for v in("ishaan","meera") for i,t in enumerate(say)]+[(v,i,t,"bg") for v in("aman","karan","prerna") for i,t in enumerate(bg)]:
            f=D/f"{kind}_{v}_{i}.pcm"
            if f.exists(): continue
            async with h.post(f"{C.PLIVO_HTTP}/{C.PLIVO_ID}/TTS/",headers=auth(),json={"voice_id":A[v],"text":t,"output_format":{"container":"raw","encoding":"pcm_s16le","sample_rate":SR}}) as r: r.raise_for_status(); f.write_bytes(await r.read())


if __name__=="__main__":
    asyncio.run(voices())
    if "old" in sys.argv: table(Old,"BY LOUDNESS ALONE",SCENES+UNSEEN[1:])
    else: early(New,"HER EAR"); table(New,"HER EAR",SCENES); table(New,"HER EAR, scenes it was not tuned on",UNSEEN,(5,6))
