import sys,json, numpy as np
import scipy.stats as st
import optuna, xgboost, vectorbt, backtrader, QuantLib
def advanced(a,samples):
    import pandas as pd
    import datetime
    # Backtrader independently compounds the net return stream using a synthetic NAV feed.
    nav=np.r_[100.,100.*np.cumprod(1+a)]
    idx=pd.date_range("2020-01-01",periods=len(nav),freq="15min")
    df=pd.DataFrame({k:nav for k in ("open","high","low","close")},index=idx)
    df["volume"]=0.
    class Replay(backtrader.Strategy):
        def next(self):
            if len(self)==1: self.buy(size=1)
    c=backtrader.Cerebro(stdstats=False)
    c.broker.setcash(1000.)
    c.broker.set_coc(True)
    c.adddata(backtrader.feeds.PandasData(dataname=df))
    c.addstrategy(Replay)
    c.run()
    bt=float(c.broker.getvalue()-1000.)/100.
    # QuantLib annualization convention on synthetic observation clock, not actual market dates.
    start=QuantLib.Date(1,1,2020)
    end=start+max(1,int(np.ceil(len(a)/96)))
    yf=QuantLib.Actual365Fixed().yearFraction(start,end)
    # Predict next net positive observation from strictly lagged returns.
    x=np.array([a[i-5:i] for i in range(5,len(a))])
    y=(a[5:]>0).astype(int)
    cut=int(len(a)*.7)-5
    ml={"status":"insufficient_data"}
    if cut>=30 and len(y)-cut>=10 and len(set(y[:cut]))==2:
        model=xgboost.XGBClassifier(n_estimators=30,max_depth=2,n_jobs=1,random_state=42,eval_metric="logloss")
        model.fit(x[:cut],y[:cut])
        pred=model.predict(x[cut:])
        ml={"status":"ready","accuracy":float(np.mean(pred==y[cut:])),"baseline_accuracy":float(np.mean(y[cut:]==int(np.mean(y[:cut])>=.5))),"test_count":len(pred),"target":"next positive net observation, including flat bars"}
    return {"backtrader_nav_replay_return":bt,"quantlib_synthetic_year_fraction":yf,"xgboost":ml}

def run(data):
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    out={}
    for key, samples in data.items():
        a=np.array([0 if x is None else x[1] for x in samples],dtype=float)
        trades=np.array([x[1] for x in samples if x is not None])
        split=int(len(a)*.7)
        train=a[:split]; test=a[split:]
        ci=None
        if len(trades)>1 and np.std(trades)>0:
            ci=list(map(float,st.t.interval(.95,len(trades)-1,loc=np.mean(trades),scale=st.sem(trades))))
        study=optuna.create_study(direction="maximize",sampler=optuna.samplers.GridSampler({"exposure":[0.,.25,.5,.75,1.]}))
        study.optimize(lambda t: float(np.log1p(train*t.suggest_float("exposure",0,1)).sum()),n_trials=5)
        exposure=study.best_params["exposure"]
        out[key]={"mean_trade":float(trades.mean()) if len(trades) else None,"mean_trade_ci95_iid":ci,"exposure_train_only":exposure,"validation_scaled_return":float(np.prod(1+test*exposure)-1),"vectorbt_compounded_return":float(__import__("pandas").Series(a).vbt.returns.total())}
        out[key].update(advanced(a,samples))
    return {"status":"ready","mode":"research_only","strategies":out,"libraries":{m.__name__:getattr(m,"__version__","unknown") for m in (st,optuna,xgboost,vectorbt,backtrader,QuantLib)},"limitations":"Backtrader replays synthetic net NAV, not original OHLC orders; QuantLib uses synthetic observation dates; XGBoost predicts net-positive observations, not price direction. Exposure optimization is not strategy parameter optimization. IID confidence interval ignores serial dependence."}
if __name__=="__main__":
    print(json.dumps(run(json.load(sys.stdin)),allow_nan=False))
