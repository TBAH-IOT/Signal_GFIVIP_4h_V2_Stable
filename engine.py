"""Frozen execution rules; pure Python, no JIT dependency."""
import heapq
import numpy as np
import pandas as pd
INITIAL,BUDGET,FEE=10000.,500.,.0005
REASONS=("time","stop","target","trailing","breakeven","cancel","open")

def plan(prices, s, atr, signal_high, entry_mode, delay, gap, wait, stop_gap, target_gap,
         activation, trail_gap, be_trigger, partial):
    o,h,l,c,count=prices[:,0],prices[:,1],prices[:,2],prices[:,3],prices[:,4]
    n=len(o)
    path=np.zeros(80)
    ref=o[s]
    first=-1
    total_notional=0.
    remaining_basis=0.
    spent=0.
    qty=0.
    proceeds=0.
    peak=0.
    first_price=0.
    entries=0
    transactions=0
    partial_done=False
    ambiguous=0
    for k in range(s,min(s+79,n)):
        opened_before = first>=0
        at_open=False
        if first>=0 and k>=first+48 and (count[k]>0 or k==n-1):
            net=proceeds+qty*o[k]-remaining_basis*FEE-spent
            return first,k,o[k],entries,transactions+1,spent,total_notional,net,0,ambiguous,path
        if first<0 and k>s+wait:
            return -1,k,0.,0,0,0.,0.,0.,5,0,path
        threshold=0.
        stop_reason=1
        if opened_before:
            if stop_gap>0:
                threshold=first_price*(1-stop_gap)
            if trail_gap>0 and peak>=first_price*(1+activation):
                trail=peak*(1-trail_gap)
                if trail>threshold:
                    threshold=trail
                    stop_reason=3
            if be_trigger>0 and peak>=first_price*(1+be_trigger):
                be=first_price*(1+.001)
                if be>threshold:
                    threshold=be
                    stop_reason=4
            if threshold>0 and o[k]<=threshold and (count[k]>0 or k==n-1):
                net=proceeds+qty*o[k]-remaining_basis*FEE-spent
                return first,k,o[k],entries,transactions+1,spent,total_notional,net,stop_reason,ambiguous,path
        if first<0 and (count[k]>0 or k==n-1):
            fill=0.
            if entry_mode in (0,4,5,6,7) and k==s:
                fill=o[k]
                at_open=True
            elif entry_mode==1 and k==s+delay:
                fill=o[k]
                at_open=True
            elif entry_mode==2 and k>s:
                level=signal_high if gap<0 else ref*(1+gap)
                if c[k-1]>=level:
                    fill=o[k]
                    at_open=True
            elif entry_mode==3:
                level=ref*(1-gap)
                if o[k]<=level:
                    fill=o[k]
                    at_open=True
                elif k<n-1 and l[k]<=level:
                    fill=level
            if fill>0:
                fraction = 1/3 if entry_mode==7 else .5 if entry_mode in (4,5,6) else 1.
                budget=BUDGET*fraction
                basis=budget/(1+FEE)
                first=k
                first_price=fill
                peak=fill
                entries=1
                transactions=1
                spent=budget
                total_notional=basis
                remaining_basis=basis
                qty=basis/fill
                if stop_gap>0:
                    threshold=first_price*(1-stop_gap)
        if first>=0:
            # This is the contribution at this candle's open. Intrabar limit fills
            # first enter the mark-to-market series at the following open.
            path[k-s]=proceeds+qty*o[k]-spent if opened_before or at_open else 0.
            if k==n-1:
                break
            if count[k]<=0:
                continue
            if entry_mode in (4,5,6,7) and entries<(2 if entry_mode==4 else 3):
                slots=2 if entry_mode==4 else 3
                for j in range(entries,slots):
                    fill=0.
                    add_at_open=False
                    if entry_mode==4 and k==first+delay:
                        fill=o[k]
                        add_at_open=True
                    elif entry_mode in (5,7):
                        level=first_price*(1-gap*j)
                        if o[k]<=level:
                            fill=o[k]
                            add_at_open=True
                        elif l[k]<=level:
                            fill=level
                    elif entry_mode==6 and k>first and c[k-1]>=first_price*(1+gap*j):
                        fill=o[k]
                        add_at_open=True
                    if fill<=0:
                        break
                    fraction=1/3 if entry_mode==7 else .5 if entry_mode==4 else .25
                    budget=BUDGET*fraction
                    basis=budget/(1+FEE)
                    qty+=basis/fill
                    spent+=budget
                    total_notional+=basis
                    remaining_basis+=basis
                    entries+=1
                    transactions+=1
                    if add_at_open:
                        path[k-s]=proceeds+qty*o[k]-spent
                if spent>BUDGET+1e-6:
                    raise ValueError("Execution budget exceeded")
            average=remaining_basis/qty
            target=average*(1+target_gap) if target_gap>0 and not partial_done else 0.
            if threshold>0 and l[k]<=threshold:
                if target>0 and h[k]>=target:
                    ambiguous+=1
                net=proceeds+qty*threshold-remaining_basis*FEE-spent
                return first,k+1,threshold,entries,transactions+1,spent,total_notional,net,stop_reason,ambiguous,path
            favorable_allowed=opened_before or at_open
            if target>0 and h[k]>=target and favorable_allowed:
                if partial:
                    proceeds+=.5*qty*target-.5*remaining_basis*FEE
                    qty*=.5
                    remaining_basis*=.5
                    transactions+=1
                    partial_done=True
                else:
                    net=proceeds+qty*target-remaining_basis*FEE-spent
                    return first,k+1,target,entries,transactions+1,spent,total_notional,net,2,ambiguous,path
            if favorable_allowed:
                peak=max(peak,h[k])
            else:
                peak=max(peak,c[k])
    return first,n-1,o[n-1],entries,transactions,spent,total_notional,np.nan,6,ambiguous,path


def simulate(cfg,ts,frames,events,until):
    n=int(np.searchsorted(ts,until,side="right"))
    realized=np.zeros(n)
    floating=np.zeros(n)
    active={}
    pending=[]
    cash=INITIAL
    mincash=INITIAL
    rows=[]
    cancelled=0
    reserved=cfg["budget"]
    scale=reserved/BUDGET
    for s,priority,coin,atr,high in events:
        if s>=n:
            break
        while pending and pending[0][0]<=s:
            ex,_,c,release=heapq.heappop(pending)
            cash+=release
            active.pop(c,None)
        if coin in active or cash<reserved-1e-8:
            continue
        unit=atr if cfg["exit_atr"] else 1.
        gap=cfg["gap"]*(atr if cfg["gap_atr"] else 1.)
        result=plan(frames[coin][:n],s,atr,high,cfg["entry"],cfg["delay"],gap,cfg["wait"],
                    cfg["stop"]*unit,cfg["target"]*unit,cfg["activate"]*unit,cfg["trail"]*unit,
                    cfg["breakeven"]*unit,cfg["partial"])
        first,ex,exit_price,fills,transactions,spent,notional,net,reason,ambiguity,path=result
        spent*=scale
        notional*=scale
        net*=scale
        if np.isfinite(net) and abs(net)<1e-9:
            net=0.
        cash-=reserved
        mincash=min(mincash,cash)
        assert cash>=-1e-7
        active[coin]=ex
        if np.isfinite(net):
            heapq.heappush(pending,(ex,priority,coin,reserved+net))
        end=min(ex,n-1)
        length=end-s+(1 if reason==6 else 0)
        floating[s:s+length]+=path[:length]*scale
        if first<0:
            cancelled+=1
            continue
        if reason!=6:
            realized[ex]+=net
        gross=net+notional*.001 if np.isfinite(net) else np.nan
        if np.isfinite(gross) and abs(gross)<1e-9:
            gross=0.
        rows.append(dict(coin=coin,signal_ms=int(ts[s]),entry_ms=int(ts[first]),exit_ms=int(ts[ex]),
                         net_pnl=float(net),gross_pnl=float(gross),spent=float(spent),reservation=reserved,fills=int(fills),
                         transactions=int(transactions),reason=REASONS[reason],ambiguous=int(ambiguity),
                         exit_price=float(exit_price)))
    equity=INITIAL+np.cumsum(realized)+floating
    assert np.isfinite(equity).all() and equity.min()>0
    ledger=pd.DataFrame(rows,columns=["coin","signal_ms","entry_ms","exit_ms","net_pnl","gross_pnl","spent","reservation",
                                     "fills","transactions","reason","ambiguous","exit_price"])
    return ledger,equity,cancelled,mincash
