"""Research-only learning from temporally separated, net-cost backtest samples."""
import math

VERSION = "portfolio-v1"
def metrics(series):
    equity=peak=1.0; drawdown=0.; active=0; wins=0
    for v in series:
        if v is None: continue
        active+=1; wins+=v>0
        equity=max(0.,equity*(1+v)); peak=max(peak,equity)
        drawdown=max(drawdown,1-equity/peak)
    return dict(active_bars=active, wins=wins, losses=active-wins,
                net_pct=100*(equity-1), drawdown_pct=100*drawdown)

def portfolio(results, weights, start, end):
    return metrics([sum(weights[k]*results[k][i][1] for k in weights
                        if results[k][i] is not None)
                    if any(results[k][i] is not None for k in weights) else None
                    for i in range(start,end)])

def learn(results, times, cost):
    keys=sorted(k for k in results if k!="Q06")
    n=len(times); a=n//2; b=3*n//4
    if not keys or n<80:
        return dict(version=VERSION,status="insufficient_history",opportunities=n)
    if any(len(results[k])!=n for k in keys):
        raise ValueError("Learning: unaligned samples")
    train={k:metrics([x[1] if x is not None else None for x in results[k][:a]]) for k in keys}
    baseline={k:1/len(keys) for k in keys}
    # Candidate selected on training only. No fit or tuning on validation or holdout.
    eligible=[k for k in keys if train[k]["active_bars"]>=12 and train[k]["net_pct"]>0]
    weights={k:1/len(eligible) for k in eligible} if eligible else {}
    windows={"train":[0,a],"validation":[a,b],"holdout":[b,n]}
    comparison={name:{"baseline":portfolio(results,baseline,start,end),
                      "candidate":portfolio(results,weights,start,end) if weights else None,
                      "first":times[start],"last":times[end-1]}
                for name,(start,end) in windows.items()}
    def passes(name):
        x=comparison[name]; c=x["candidate"]; base=x["baseline"]
        return bool(c and c["active_bars"]>=8 and c["net_pct"]>0 and
                    c["net_pct"]>base["net_pct"] and c["drawdown_pct"]<=base["drawdown_pct"]+1e-9)
    status=("candidate_for_review" if passes("validation") and passes("holdout") else
            "candidate_rejected" if weights else "no_positive_training_candidate")
    return dict(version=VERSION,status=status,opportunities=n,cost_bps=cost*10000,
                training=train,candidate_weights=weights,baseline_weights=baseline,
                comparison=comparison,automatic_weight_changes=False,
                method="Equal exposure strategy portfolio; 50/25/25 chronological; candidate learned on first block, no tuning on holdout. Hypothetical net returns, not consensus or live execution.")
