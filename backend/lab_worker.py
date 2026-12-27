"""Processus de calcul persistant (.research-venv). Une requete JSON par ligne sur stdin, une reponse par ligne."""
import json,math,sys
import numpy as np
from scipy import stats as st
from quant import stats as S, finance as F, risk as R, portfolio as P
def tidy(v):
    if isinstance(v,dict): return {str(k):tidy(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)): return [tidy(x) for x in v]
    if isinstance(v,np.ndarray): return tidy(v.tolist())
    if isinstance(v,(bool,np.bool_)): return bool(v)
    if isinstance(v,(int,np.integer)): return int(v)
    if isinstance(v,(float,np.floating)): return float(v) if math.isfinite(v) else None
    return v
def thin(v,n=240):
    v=np.asarray(v,float); return v if len(v)<=n else v[np.unique(np.linspace(0,len(v)-1,n).astype(int))]
def periods(t):
    """Bougies par an observees : tient compte des nuits, week-ends et marches ouverts 24/7."""
    span=(t[-1]-t[0])/(365.25*86400)
    if span<=0: raise ValueError("Horodatages invalides")
    return (len(t)-1)/span
def attempt(f):
    try: return f()
    except (ValueError,np.linalg.LinAlgError) as e: return dict(error=str(e))
def analytics(q):
    t,o,h,l,c=(np.asarray(q[k],float) for k in "tohlc"); r=S.simple_returns(c); g=np.diff(np.log(c)); ny=periods(t)
    d=S.describe(r); dd=R.drawdown(r); ew=R.ewma(r); gm=attempt(lambda:R.garch(r)); edges=np.histogram_bin_edges(r,bins=41); n,_=np.histogram(r,edges)
    if "conditional" in gm: gm["conditional"]=thin(gm["conditional"])
    cone=[]
    for w in (5,10,20,40,60,120):
        if len(g)<w*3: continue
        k=np.lib.stride_tricks.sliding_window_view(g,w).std(axis=1,ddof=1)*math.sqrt(ny); cone.append(dict(window=w,now=k[-1],low=k.min(),q25=np.quantile(k,.25),median=np.median(k),q75=np.quantile(k,.75),high=k.max()))
    mid=(edges[1:]+edges[:-1])/2
    return dict(periods_per_year=ny,span_days=(t[-1]-t[0])/86400,describe=d,performance=R.performance(r,ny),var95=R.var_es(r,.95),var99=R.var_es(r,.99),
        acf=S.autocorrelation(r,20),acf_squared=S.autocorrelation(r**2,20),ljung_box=S.ljung_box(r),ljung_box_squared=S.ljung_box(r**2),adf_price=attempt(lambda:S.adf(np.log(c))),adf_returns=attempt(lambda:S.adf(r)),
        mean_bootstrap=S.block_bootstrap(r,np.mean,draws=600),garch=gm,ewma=dict(series=thin(ew),next=ew[-1]),realised=dict(close=g.std(ddof=1)*math.sqrt(ny),parkinson=R.parkinson(h,l)*math.sqrt(ny),garman_klass=R.garman_klass(o,h,l,c)*math.sqrt(ny)),
        cone=cone,drawdown=dict(maximum=dd["maximum"],current=dd["current"],longest=dd["longest"],series=-thin(dd["series"])*100),monte_carlo=R.monte_carlo(r,q.get("horizon",96)),
        histogram=dict(x=mid,n=n,normal=len(r)*(edges[1]-edges[0])*st.norm.pdf(mid,d["mean"],d["stdev"])))
def pair(q):
    a,b=np.asarray(q["a"],float),np.asarray(q["b"],float); x,y=S.log_returns(a),S.log_returns(b); w=min(60,len(x)//4); f=S.ols(x,y,["beta"]); f.pop("residuals")
    return dict(correlations=[S.correlation(x,y,m) for m in ("pearson","spearman","kendall")],rolling=thin([v if v is not None else np.nan for v in S.rolling_correlation(x,y,w)]),window=w,regression=f,cointegration=attempt(lambda:S.cointegration(np.log(a),np.log(b))))
def portfolio(q):
    c=np.asarray(q["prices"],float); r=c[1:]/c[:-1]-1; return P.analyse(r,q["names"],periods(q["t"]),q.get("rf",0.),q.get("cap",1.))
def significance(q):
    """Test unilateral de l'esperance > 0 par strategie, corrige des comparaisons multiples (Holm)."""
    p=[]
    for r in q["samples"]:
        a=np.asarray(r,float); p.append(float(st.ttest_1samp(a,0,alternative="greater").pvalue) if len(a)>=20 and a.std()>0 else None)
    order=sorted((v,i) for i,v in enumerate(p) if v is not None); adj=[None]*len(p); run=0.
    for k,(v,i) in enumerate(order): run=max(run,min(1.,v*(len(order)-k))); adj[i]=run
    return dict(p=p,holm=adj)
def calc(q):
    k,a=q["kind"],q["args"]; f=dict(option=F.black_scholes,implied=lambda **z:dict(volatility=F.implied_volatility(**z)),bond=F.bond,bond_yield=lambda **z:dict(yield_=F.bond_yield(**z)),
        fv=lambda **z:dict(value=F.future_value(**z)),pv=lambda **z:dict(value=F.present_value(**z)),irr=lambda **z:dict(irr=F.irr(**z)),forward=lambda **z:dict(forward=F.forward_rate(**z)),kelly=R.trade_math).get(k)
    if f is None: raise ValueError("Calcul inconnu")
    return f(**a)
OPS=dict(analytics=analytics,pair=pair,portfolio=portfolio,significance=significance,calc=calc,ping=lambda q:dict(numpy=np.__version__,scipy=__import__("scipy").__version__,python=sys.version.split()[0]))
if __name__=="__main__":
    out=sys.stdout; sys.stdout=sys.stderr
    for line in sys.stdin:
        try:
            q=json.loads(line); res=dict(ok=True,result=tidy(OPS[q["op"]](q)))
        except (ValueError,TypeError,KeyError,ZeroDivisionError,OverflowError,np.linalg.LinAlgError) as e: res=dict(ok=False,error=str(e) or type(e).__name__)
        out.write(json.dumps(res,allow_nan=False)+"\n"); out.flush()
