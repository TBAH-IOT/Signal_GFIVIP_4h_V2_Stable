"""Independent fill/cost/NAV reconciliation and true daily closing valuation."""
import numpy as np
import pandas as pd
INITIAL,FEE,STEP=10000.,.0005,300000

def execution_audit(t,cfg,ts,frames,signal_info):
    """Replay lots and stop timing independently of the accelerated engine."""
    assert cfg["entry"] in (0,2,5) and not cfg["target"] and not cfg["breakeven"] and not cfg["partial"]
    p=frames[t.coin]
    first=int((t.entry_ms-ts[0])//STEP)
    signal=int((t.signal_ms-ts[0])//STEP)
    atr,signal_high=signal_info[(t.coin,t.signal_ms)]
    price=float(p[first,0]);unit=atr if cfg["exit_atr"] else 1.
    if cfg["entry"] in (0,5):
        assert first==signal
    else:
        level=signal_high if cfg["gap"]<0 else p[signal,0]*(1+cfg["gap"])
        assert first>signal and p[first-1,3]>=level
    fraction=.5 if cfg["entry"]==5 else 1.
    spent=cfg["budget"]*fraction
    basis=spent/(1+FEE)
    qty=basis/price
    lots=[dict(time_ms=int(ts[first]),open_index=first,qty=qty,spent=spent)]
    peak=price
    expected=None
    for k in range(first,len(ts)):
        if k>=first+48 and (p[k,4]>0 or k==len(ts)-1):
            expected=(k,p[k,0],"time",False)
            break
        stop=price*(1-cfg["stop"]*unit) if cfg["stop"] else 0.
        why="stop"
        if k>first and cfg["trail"] and peak>=price*(1+cfg["activate"]*unit):
            trail=peak*(1-cfg["trail"]*unit)
            if trail>stop:
                stop,why=trail,"trailing"
        if k>first and stop>0 and p[k,0]<=stop and (p[k,4]>0 or k==len(ts)-1):
            expected=(k,p[k,0],why,False)
            break
        if k==len(ts)-1:
            expected=(k,p[k,0],"open",False)
            break
        if p[k,4]<=0:
            continue
        if cfg["entry"]==5:
            gap=cfg["gap"]*(atr if cfg["gap_atr"] else 1.)
            while len(lots)<3:
                level=price*(1-gap*len(lots))
                if p[k,0]<=level:
                    fill,when,open_index=p[k,0],int(ts[k]),k
                elif p[k,2]<=level:
                    fill,when,open_index=level,int(ts[k])+STEP-1,k+1
                else:
                    break
                budget=cfg["budget"]*.25
                b=budget/(1+FEE)
                q=b/fill
                lots.append(dict(time_ms=when,open_index=open_index,qty=q,spent=budget))
                spent+=budget;basis+=b;qty+=q
        if stop>0 and p[k,2]<=stop:
            expected=(k+1,stop,why,True)
            break
        peak=max(peak,p[k,1])
    assert expected is not None
    ex,exit_price,reason,intrabar=expected
    assert reason==t.reason and ts[ex]==t.exit_ms and abs(exit_price-t.exit_price)<1e-9
    assert len(lots)==t.fills and abs(spent-t.spent)<1e-8
    if reason!="open":
        net=qty*exit_price-basis*FEE-spent
        assert abs(net-t.net_pnl)<1e-8
        assert abs(t.gross_pnl-t.net_pnl-basis*2*FEE)<1e-8
    return lots,(int(t.exit_ms)-int(intrabar) if reason!="open" else 2**63-1)


def daily_book(t,eq,cfg,ts,frames,signal_info):
    local=pd.to_datetime(ts,unit="ms",utc=True).tz_convert("Asia/Bangkok")
    boundaries=pd.date_range(local[0].normalize()+pd.Timedelta(days=1),local[-1].normalize(),freq="D")
    ends=(boundaries.tz_convert("UTC").asi8//1000000-1).to_numpy() if hasattr(boundaries.asi8,"to_numpy") else boundaries.tz_convert("UTC").asi8//1000000-1
    ends=np.asarray(ends,dtype=np.int64)
    realized=np.zeros(len(ends));floating=np.zeros(len(ends))
    r5=np.zeros(len(ts));f5=np.zeros(len(ts));effective=[]
    for tr in t.itertuples():
        lots,when=execution_audit(tr,cfg,ts,frames,signal_info)
        effective.append(when)
        right=int(np.searchsorted(ends,when,side="left"))
        exit_index=int((tr.exit_ms-ts[0])//STEP)
        last=exit_index+1 if tr.reason=="open" else exit_index
        for lot in lots:
            left=lot["open_index"]
            f5[left:last]+=lot["qty"]*frames[tr.coin][left:last,0]-lot["spent"]
        if tr.reason!="open":
            r5[exit_index]+=tr.net_pnl
            if right<len(ends):
                realized[right]+=tr.net_pnl
        left=int(np.searchsorted(ends,tr.entry_ms,side="left"))
        for j in range(left,min(right,len(ends))):
            owned=[lot for lot in lots if lot["time_ms"]<=ends[j]]
            qty=sum(lot["qty"] for lot in owned)
            spent=sum(lot["spent"] for lot in owned)
            k=int((ends[j]-ts[0])//STEP)
            close=frames[tr.coin][k,3]
            assert np.isfinite(close) and close>0
            floating[j]+=qty*close-spent
    assert np.allclose(INITIAL+np.cumsum(r5)+f5,eq,rtol=0,atol=1e-8)
    nav=INITIAL+np.cumsum(realized)+floating
    peak=np.maximum.accumulate(np.r_[INITIAL,nav])[1:]
    dd=(nav/peak-1)*100
    daily=pd.DataFrame(dict(time_ms=ends,local_date=(boundaries-pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
        equity=nav,drawdown_pct=dd,realized_pnl=np.cumsum(realized),floating_pnl=floating))
    t=t.assign(effective_exit_ms=effective)
    return daily,t
