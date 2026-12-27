"""Noyau apprenant : quatre modeles reentraines, plus un temoin sans modele, departages par leurs erreurs passees.

- Cible : le rendement des 16 prochaines bougies M15 (4 h de marche) est-il positif ?
- Marche en avant : chaque bloc est predit par des modeles qui n'ont vu que le passe (purge de l'horizon).
- Melange a poids exponentiels avec partage fixe (Herbster-Warmuth) : chaque jour evalue, un modele qui se trompe perd du poids,
  au profit du temoin si aucun modele n'est utile. Un jour n'influence les poids qu'une fois son resultat connu.
- « Avantage prouve » seulement si les bornes basses a 99 % du gain contre le temoin ET du gain net par signal sont positives.
Aucune fonction d'ordre. Les modeles sont stockes en JSON, jamais en pickle.
"""
import json,math,sqlite3,sys,time,hashlib,shutil
from contextlib import closing
from pathlib import Path
import numpy as np, pandas as pd, xgboost as xgb
from sklearn.linear_model import LogisticRegression
FRAME="M15"; BAR=900; H=16; EVERY=4; FOLDS=8; FIRST=.35; SHARE=.02; PRIOR=500
EXPERTS=("temoin","lineaire_prix","lineaire_complet","arbres_prix","arbres_complet")
FIAT=("EUR","USD","GBP","JPY","AUD","CAD","CHF","NZD")
def legs(s):
    if s[:3] in FIAT+("XAU","XAG","BTC") and s[3:6] in FIAT: return s[:3],s[3:6]
    return {"US500.cash":"US500","US100.cash":"US100","USOIL.cash":"USOIL","GER40.cash":"EU_EQ"}.get(s,s),{"GER40.cash":"EUR"}.get(s,"USD")
def price_features(d):
    c,h,l=d.close,d.high,d.low; r=np.log(c).diff(); vol=r.ewm(span=192,adjust=False,min_periods=150).std(); v=vol.replace(0,np.nan); f={}
    for k,n in ((1,"15min"),(4,"1h"),(16,"4h"),(48,"12h"),(96,"1j"),(480,"5j")): f["rendement_"+n]=np.log(c/c.shift(k))/(v*math.sqrt(k))
    for a,b in ((20,80),(80,320)): f[f"tendance_{a}_{b}"]=(np.log(c.ewm(span=a,adjust=False).mean()/c.ewm(span=b,adjust=False).mean()))/(v*math.sqrt(b))
    up=r.clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); dn=(-r).clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); f["rsi"]=(up/(up+dn).replace(0,np.nan)-.5)*4
    hi,lo=h.rolling(192).max(),l.rolling(192).min(); f["position_canal"]=(c-lo)/(hi-lo).replace(0,np.nan)*2-1
    f["volatilite_relative"]=np.log(r.ewm(span=24,adjust=False).std()/v); f["asymetrie"]=r.rolling(192).skew().clip(-3,3)
    tv=np.log1p(d.tick_volume.astype(float)); f["volume_relatif"]=tv-tv.rolling(192).mean()
    x=pd.DataFrame(f,index=d.index); hr=(d.time%86400)/86400*2*math.pi; x["heure_sin"],x["heure_cos"]=np.sin(hr),np.cos(hr)
    return x.clip(-8,8),vol
def macro_frame(path):
    """Series alignees sur leur date de disponibilite, jamais sur leur date d'observation."""
    if not Path(path).is_file(): return None
    with closing(sqlite3.connect(path)) as c: s=pd.read_sql("SELECT name,available,value FROM series ORDER BY available,day",c)
    if s.empty: return None
    t=s.pivot_table(index="available",columns="name",values="value",aggfunc="last"); t.index=pd.to_datetime(t.index)
    t=t.reindex(pd.date_range(t.index.min(),t.index.max()+pd.Timedelta(days=30))).ffill(limit=21); o={}
    g=lambda k:t[k] if k in t else pd.Series(np.nan,index=t.index)
    o["vix"]=np.log(g("VIXCLS")/18); o["vix_5j"]=np.log(g("VIXCLS")/g("VIXCLS").shift(7)); o["dollar_1m"]=np.log(g("DTWEXBGS")/g("DTWEXBGS").shift(30))*50
    o["courbe_us"]=g("DGS10")-g("DGS2"); o["taux_us_2ans_1m"]=g("DGS2")-g("DGS2").shift(30); o["inflation_1m"]=(g("T10YIE")-g("T10YIE").shift(30))*3
    o["ecart_us_eu"]=(g("DGS2")-g("EU2Y"))-(g("DGS2")-g("EU2Y")).rolling(120,min_periods=60).mean(); o["petrole_1m"]=np.log(g("DCOILWTICO")/g("DCOILWTICO").shift(30))*3; o["peur_crypto"]=(g("FNG")-50)/25
    for k in t.columns:
        if k.startswith("COT_"): m=t[k].rolling(365,min_periods=180); o[k]=((t[k]-m.mean())/m.std().replace(0,np.nan)).clip(-4,4)
    return pd.DataFrame(o,index=t.index)
def night(t):
    """22 h a 2 h, heure du courtier : le spread s'elargit au changement de jour. Les bougies etant en Bid, le prix
    y plonge puis remonte sans que personne puisse le trader. Constate sur donnees reelles le 27/12/2026 : tout
    l'avantage apparent venait de la. Aucune entree ni sortie n'y est apprise, jugee ou predite."""
    return (((t%86400)//3600).isin([22,23,0,1])).to_numpy()
def usable(x): return x[(x.fwd.notna()&(x.fwd!=0)).to_numpy()&~night(x.time+BAR)&~night(x.end.fillna(0)+BAR)].reset_index(drop=True)
def dataset(db,symbols,macro,tail=1000000,thin=2):
    out=[]
    with closing(sqlite3.connect(db)) as c:
        for i,(s,last) in enumerate(sorted(symbols.items())):
            d=pd.read_sql("SELECT time,open,high,low,close,tick_volume FROM candles WHERE symbol=? AND timeframe='M15' AND time<=? ORDER BY time DESC LIMIT ?",c,params=(s,last,tail)).iloc[::-1].reset_index(drop=True)
            if len(d)<900: continue
            x,vol=price_features(d); base,quote=legs(s); usd=1. if quote=="USD" else -1. if base=="USD" else 0.; x=x.add_prefix("p_")
            if macro is not None:
                m=macro.reindex(pd.to_datetime(d.time,unit="s").dt.floor("D")); m.index=d.index
                cot=lambda k:m["COT_"+k] if "COT_"+k in m else pd.Series(0. if k=="USD" else np.nan,index=d.index)
                x["m_positions_speculateurs"]=cot(base).fillna(0)-cot(quote).fillna(0)
                for k in ("vix","vix_5j","courbe_us","taux_us_2ans_1m","inflation_1m","petrole_1m"): x["m_"+k]=m[k]
                for k in ("dollar_1m","taux_us_2ans_1m","ecart_us_eu","vix_5j"): x["m_usd_"+k]=m[k]*usd
                x["m_peur_crypto"]=m["peur_crypto"] if base=="BTC" else 0.
            x["symbol"]=s; x["time"]=d.time; x["close"]=d.close; x["fwd"]=np.log(d.close.shift(-H)/d.close); x["end"]=d.time.shift(-H); x=x.iloc[600:]; f64=x.select_dtypes("float64").columns.difference(["close","end"]); x[f64]=x[f64].astype("float32")
            # Une bougie sur deux suffit pour juger ; la derniere est toujours gardee pour predire.
            keep=((x.time//BAR)%thin==0).to_numpy().copy(); keep[-1]=True; out.append(x[keep])
    if not out: raise ValueError("Historique M15 insuffisant")
    return pd.concat(out,ignore_index=True)
def columns(x,kind): return [c for c in x.columns if c.startswith("p_") or kind=="complet" and c.startswith("m_")]
class Linear:
    def fit(self,x,y):
        self.med=np.nan_to_num(np.nanmedian(x,0)); z=np.where(np.isfinite(x),x,self.med); self.mu,self.sd=z.mean(0),np.maximum(z.std(0),1e-6)
        m=LogisticRegression(C=.002,max_iter=500).fit((z-self.mu)/self.sd,y); self.w,self.b=m.coef_[0],float(m.intercept_[0]); return self
    def margin(self,x): return (np.where(np.isfinite(x),x,self.med)-self.mu)/self.sd@self.w+self.b
    def dump(self): return {k:np.asarray(getattr(self,k)).tolist() for k in ("med","mu","sd","w","b")}
    @classmethod
    def load(cls,d):
        o=cls()
        for k,v in d.items(): setattr(o,k,np.asarray(v) if k!="b" else v)
        return o
PARAMS=dict(objective="binary:logistic",max_depth=3,eta=.03,subsample=.5,colsample_bytree=.5,min_child_weight=400,reg_lambda=50,tree_method="hist",nthread=2,seed=7)
def fit_all(x,y):
    out={}
    for kind in ("prix","complet"):
        c=columns(x,kind); a=x[c].to_numpy(np.float32); out["lineaire_"+kind]=(c,Linear().fit(a,y)); out["arbres_"+kind]=(c,xgb.train(PARAMS,xgb.DMatrix(a,label=y,feature_names=c),120))
    return out
def rates(x,y):
    g=pd.Series(y).groupby(x.symbol.to_numpy()).agg(["sum","count"]); k=EVERY/H; return ((g["sum"]*k+PRIOR/2)/(g["count"]*k+PRIOR)).to_dict() # exemples chevauchants : effectif reel = EVERY/H
def predict_all(models,base,x):
    b=x.symbol.map(base).fillna(.5).to_numpy(float); o={"temoin":b}
    for k,(c,m) in models.items():
        a=x[c].to_numpy(np.float32); p=1/(1+np.exp(-m.margin(a))) if isinstance(m,Linear) else m.predict(xgb.DMatrix(a,feature_names=c))
        o[k]=np.clip(p,.02,.98)
    return np.column_stack([o[k] for k in EXPERTS])
def loss(p,y): return -np.where(y[:,None]==1,np.log(p),np.log(1-p))
def train_mask(x,start):
    """Purge : seulement les exemples dont le resultat etait connu avant le debut du bloc."""
    return (x.end<start).to_numpy()&(((x.time//BAR)%EVERY)==0).to_numpy()
def hedge(losses,days,w=None):
    """losses : pertes quotidiennes (jours, experts). Rend les poids AVANT chaque jour puis les poids finaux."""
    n=losses.shape[1]; w=np.full(n,1/n) if w is None else np.asarray(w,float); path=[]; pending=[]
    for i,d in enumerate(days):
        # Le resultat du jour j n'est connu que plus tard (16 bougies, week-end compris) : attente de 4 jours civils.
        while pending and days[pending[0]]+4*86400<=d:
            q=losses[pending.pop(0)]; w=w*np.exp(-(q-q.min())); w/=w.sum(); w=(1-SHARE)*w+SHARE/n
        path.append(w.copy()); pending.append(i)
    return np.array(path),w
def bootstrap_low(v,level,block=5,draws=4000,seed=3):
    rng=np.random.default_rng(seed); n=len(v); k=math.ceil(n/block); e=np.r_[v,v[:block]]
    s=rng.integers(0,n,(draws,k)); m=e[s[:,:,None]+np.arange(block)].reshape(draws,-1)[:,:n].mean(1); return float(np.quantile(m,1-level))
def net_low(v,level,block=5,draws=4000,seed=3):
    """Gain moyen PAR SIGNAL (et non par jour), incertitude estimee par blocs de jours."""
    rng=np.random.default_rng(seed); n=len(v); k=math.ceil(n/block); e=np.r_[v,v[:block]]
    m=e[rng.integers(0,n,(draws,k))[:,:,None]+np.arange(block)].reshape(draws,-1,2).sum(1); return float(np.quantile(m[:,0]/m[:,1],1-level))
def walk_forward(x,costs):
    lab=usable(x); y=(lab.fwd>0).to_numpy(int); t0,t1=lab.time.min(),lab.time.max(); edges=np.linspace(t0+FIRST*(t1-t0),t1+1,FOLDS+1); P,idx=[],[]
    for a,b in zip(edges,edges[1:]):
        tr=train_mask(lab,a); te=((lab.time>=a)&(lab.time<b)).to_numpy()
        if tr.sum()<3000 or te.sum()<100: continue
        P.append(predict_all(fit_all(lab[tr],y[tr]),rates(lab[tr],y[tr]),lab[te])); idx.append(np.flatnonzero(te))
    if not P: raise ValueError("Historique trop court pour une validation")
    P=np.vstack(P); idx=np.concatenate(idx); s=lab.iloc[idx].reset_index(drop=True); yy=y[idx]; day=(s.time//86400*86400).to_numpy(); L=pd.DataFrame(loss(P,yy)).groupby(day).mean(); path,w=hedge(L.to_numpy(),L.index.to_numpy())
    W=path[np.searchsorted(L.index.to_numpy(),day)]; mix=(P*W).sum(1); lm=loss(mix[:,None],yy)[:,0]; gain=pd.Series(loss(P[:,:1],yy)[:,0]-lm).groupby(day).mean(); g=gain.to_numpy()
    edge=mix-P[:,0]; act=np.abs(mix-.5)>=.03; net=np.sign(mix-.5)*s.fwd.to_numpy()-s.symbol.map(costs).fillna(.0003).to_numpy(); nd=pd.Series(net[act]).groupby(day[act]).agg(["sum","count"]).to_numpy() if act.any() else np.zeros((0,2)); low=net_low(nd,.99) if len(nd)>=30 else None
    q=lambda p:float(np.mean((p>.5)==(yy==1)))
    return dict(days=len(g),predictions=len(yy),start=int(day.min()),end=int(day.max()),gain=float(g.mean()),gain_low99=bootstrap_low(g,.99),proven=bool(bootstrap_low(g,.99)>0 and low is not None and low>0),hit_mix=q(mix),hit_base=q(P[:,0]),
        signals=int(act.sum()),signal_days=len(nd),net_bps=float(nd[:,0].sum()/nd[:,1].sum()*1e4) if len(nd)>=30 else None,net_bps_low99=low*1e4 if low is not None else None,
        experts={k:float(L.iloc[:,i].mean()) for i,k in enumerate(EXPERTS)},weights=dict(zip(EXPERTS,w.tolist())),
        curve=[[int(d),float(v)] for d,v in zip(gain.index,np.cumsum(g))][::max(1,len(g)//240)],weight_path=[[int(d)]+[float(v) for v in p] for d,p in zip(L.index,path)][::max(1,len(path)//120)])
def train(q):
    t=time.time(); x=dataset(q["db"],q["symbols"],macro_frame(q["sources"])); wf=walk_forward(x,q.get("costs",{})); lab=usable(x); y=(lab.fwd>0).to_numpy(int); tr=((lab.time//BAR)%EVERY==0).to_numpy(); models=fit_all(lab[tr],y[tr]); base=rates(lab[tr],y[tr])
    out=Path(q["out"]); out.mkdir(parents=True,exist_ok=True); tmp=out/"nouveau"; shutil.rmtree(tmp,ignore_errors=True); tmp.mkdir(); meta=dict(rules=2,experts={},base=base,weights=wf["weights"],proven=wf["proven"],trained=time.time(),last=int(x.time.max()),examples=int(tr.sum()),bars=len(x),symbols=sorted(x.symbol.unique().tolist()))
    imp={}
    for k,(c,m) in models.items():
        meta["experts"][k]=dict(columns=c)
        if isinstance(m,Linear): meta["experts"][k]["linear"]=m.dump(); v=np.abs(m.w); v=dict(zip(c,(v/v.sum()).tolist()))
        else: m.save_model(tmp/(k+".json")); v=m.get_score(importance_type="total_gain"); z=sum(v.values()) or 1; v={a:b/z for a,b in v.items()}
        for a,b in v.items(): imp[a]=imp.get(a,0)+b*wf["weights"][k]
    z=sum(imp.values()) or 1; meta["importance"]=[[a[2:],b/z,"marché" if a[0]=="p" else "macro"] for a,b in sorted(imp.items(),key=lambda v:-v[1])[:10]]; meta["validation"]=wf
    text=json.dumps(meta,allow_nan=False); meta["id"]=hashlib.sha256(text.encode()).hexdigest()[:10]; (tmp/"meta.json").write_text(json.dumps(meta,allow_nan=False),encoding="utf-8")
    name=time.strftime("%Y%m%d-%H%M%S-",time.gmtime())+meta["id"]; tmp.rename(out/name); (out/"actuel.tmp").write_text(name,encoding="utf-8"); (out/"actuel.tmp").replace(out/"actuel.txt")
    for old in sorted(p for p in out.iterdir() if p.is_dir())[:-6]: shutil.rmtree(old,ignore_errors=True)
    return dict(id=meta["id"],version=name,seconds=time.time()-t)
def predict(q):
    out=Path(q["out"]); d=out/(out/"actuel.txt").read_text(encoding="utf-8").strip(); meta=json.loads((d/"meta.json").read_text(encoding="utf-8")); models={}
    for k,e in meta["experts"].items():
        if "linear" in e: m=Linear.load(e["linear"])
        else: m=xgb.Booster(); m.load_model(d/(k+".json"))
        models[k]=(e["columns"],m)
    x=dataset(q["db"],q["symbols"],macro_frame(q["sources"]),tail=3500); x=x.loc[x.groupby("symbol").time.idxmax()]
    for k,(c,_) in models.items():
        for z in c:
            if z not in x: x[z]=np.nan
    P=predict_all(models,meta["base"],x); w=np.array([meta["weights"][k] for k in EXPERTS]); mix=P@w
    off=night(x.time+BAR)|night(x.time+BAR*(H+1)); return dict(id=meta["id"],predictions=[dict(night=bool(o),symbol=s,bar=int(t),close=float(c),p=float(m),base=float(p[0]),experts=dict(zip(EXPERTS,map(float,p)))) for s,t,c,m,p,o in zip(x.symbol,x.time,x.close,mix,P,off)])
if __name__=="__main__":
    try: r=dict(ok=True,**{"train":train,"predict":predict}[sys.argv[1]](json.load(sys.stdin)))
    except Exception as e: r=dict(ok=False,error=f"{type(e).__name__}: {e}")
    print(json.dumps(r,allow_nan=False))
