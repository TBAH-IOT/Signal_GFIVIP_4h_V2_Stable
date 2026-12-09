"""Offline V2 stable replay. Run beside engine.py, valuation.py and data/."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import pandas as pd

from engine import simulate
from valuation import daily_book

HERE=Path(__file__).resolve().parent
BAR=900000
STEP=300000
INITIAL=10000.
STRATEGY_SHA256='2c0d9ede50ee9768f7544e17e7a4bf81bee08220240aae13f0ba49722f29ec83'


def features(d):
    mom=d.close.pct_change(16,fill_method=None)
    q03=mom.rolling(672,min_periods=168).quantile(.03)
    q99=mom.rolling(672,min_periods=168).quantile(.99)
    active=(mom<=q03)&(q99>q03)&mom.notna()&d.basis.notna()&(d.basis<=-.001)
    return active&~active.shift(1,fill_value=False)


def load_market():
    m=json.loads((HERE/"manifest.json").read_text(encoding="utf-8"))
    spec=json.loads((HERE/"strategy.json").read_text(encoding="utf-8"))
    digest=sha256(json.dumps(spec,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if digest!=STRATEGY_SHA256:
        raise ValueError("This release locks the V2 stable strategy; create a new audited reference for parameter changes.")
    ts=np.arange(m["start_ms"],m["end_ms"]+STEP,STEP)
    frames,history={},{}
    for item in m["datasets"]:
        loaded={}
        for interval,record in item["files"].items():
            p=HERE/record["file"]
            if sha256(p.read_bytes()).hexdigest()!=record["sha256"]:
                raise ValueError("Data checksum mismatch: "+str(p))
            with np.load(p) as z:
                loaded[interval]=pd.DataFrame({c:z[c] for c in z.files})
        d=loaded["5m"]
        begin=int(d.time.iloc[0])
        assert np.array_equal(d.time,np.arange(begin,m["end_ms"]+STEP,STEP))
        p=np.full((len(ts),5),np.nan);p[:,4]=0
        p[int((begin-m["start_ms"])//STEP):]=d[["open","high","low","close","count"]].to_numpy()
        frames[item["coin"]]=p
        history[item["coin"]]=loaded["15m"]
    return m,spec,ts,frames,history


def signal_events(m,history):
    events=[]
    for priority,coin in enumerate(m["coins"]):
        d=history[coin].reset_index(drop=True).iloc[:-1]
        onset=features(d)
        tr=pd.concat([d.high-d.low,(d.high-d.close.shift()).abs(),(d.low-d.close.shift()).abs()],axis=1).max(axis=1)
        atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()/d.close
        for i in np.flatnonzero(onset.to_numpy()):
            when=int(d.timestamp_ms.iloc[i])+BAR
            if when>=m["start_ms"]:
                events.append((int((when-m["start_ms"])//STEP),priority,coin,float(atr.iloc[i]),float(d.high.iloc[i])))
    return sorted(events)


def format_table(s):
    rows=[("Period",s["start_date"]+" -> "+s["data_asof_local"]),
        ("Initial capital (USDT)",f"{INITIAL:,.2f}"),("Budget per trade (USDT)","500.00"),
        ("Closed trades through snapshot",str(s["n_closed"])),("Open positions now",str(s["n_open"])),
        ("Winrate BEFORE costs (%)",f"{s['winrate_before_cost_pct']:.2f}"),
        ("PnL AFTER costs (%)",f"{s['pnl_after_cost_pct']:+.2f}"),
        ("Net PnL (USDT)",f"{s['net_pnl_usdt']:+,.2f}"),
        ("Max Draw Down AFTER costs - EOD (%)",f"{s['max_dd_eod_pct']:.2f}"),
        ("Profit factor",f"{s['profit_factor']:.4f}"),
        ("Final EOD capital (USDT)",f"{s['ending_equity_usdt']:,.2f}"),
        ("DD and EOD capital through",s["last_complete_date"]),
        ("Current marked equity (USDT)",f"{s['equity_asof_usdt']:,.2f}"),
        ("DD peak date",s["dd_peak_date"]),("DD trough date",s["dd_trough_date"]),
        ("Peak -> trough (days)",str(s["dd_days"])),
        ("Peak recovered on",s["recovery_date"] or "Not yet recovered")]
    return pd.DataFrame(rows,columns=["Metric","Value"]).to_string(index=False)


def chart(d,s,output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.ticker import FuncFormatter
    def vn(v,sign=False):
        return format(v,("+" if sign else "")+",.2f").replace(",","_").replace(".",",").replace("_",".")
    clock=pd.to_datetime(d.time_ms,unit="ms",utc=True).dt.tz_convert("Asia/Bangkok")
    j=int(d.drawdown_pct.argmin());i=int(d.equity.iloc[:j+1].argmax())
    a,b=clock.iloc[i],clock.iloc[j]
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"svg.fonttype":"none",
        "axes.spines.top":False,"axes.spines.right":False})
    fig=plt.figure(figsize=(15,10),dpi=140);fig.patch.set_facecolor("#F7F9FC")
    ax=fig.add_axes([.09,.34,.79,.40]);dd=fig.add_axes([.09,.18,.79,.105],sharex=ax)
    fig.text(.09,.946,"V2 ổn định · Đường vốn và drawdown cuối ngày",fontsize=22,weight="bold",color="#142138")
    final=pd.Timestamp(s["last_complete_date"]).strftime("%d/%m/%Y")
    fig.text(.09,.905,f"Từ 01/05/2026  ·  ATR trailing  ·  Vốn 10.000 USDT  ·  500 USDT/lệnh",fontsize=11,color="#586779")
    fig.text(.09,.885,f"WR/PNL đến {s['data_asof_local']}  ·  NAV ngày và Max DD chốt đến {final}",fontsize=9,color="#748195")
    metrics=[("PNL ĐÃ CHỐT SAU PHÍ",vn(s["pnl_after_cost_pct"],True)+"%","#2864D7"),
        ("MAX DRAW DOWN SAU PHÍ",vn(s["max_dd_eod_pct"])+"%","#B94E34"),
        ("WINRATE TRƯỚC PHÍ",vn(s["winrate_before_cost_pct"])+"%","#142138")]
    for left,(label,value,color) in zip((.09,.37,.65),metrics):
        fig.text(left,.866,label,fontsize=9,color="#748195")
        fig.text(left,.831,value,fontsize=20,weight="bold",color=color)
    fig.text(.09,.778,f"Đỉnh → đáy của max DD cuối ngày: {a:%d/%m/%Y} → {b:%d/%m/%Y}  ·  {s['dd_days']} ngày",fontsize=12,weight="bold",color="#9B3E29")
    for axis in (ax,dd):
        axis.set_facecolor("white");axis.grid(axis="y",color="#E3E9F0",lw=.7)
        axis.spines[["left","bottom"]].set_color("#DCE3EC")
        axis.tick_params(length=0,pad=7,labelcolor="#586779")
        axis.axvspan(a,b,color="#EDD8CC",alpha=.28,zorder=0)
        for point in (a,b):
            axis.axvline(point,color="#B85E48",lw=.9,ls=(0,(4,3)),alpha=.8)
    ax.plot(clock,d.equity,color="#2864D7",lw=1.7,zorder=3)
    ax.axhline(INITIAL,color="#8793A3",ls=(0,(5,4)),lw=.8)
    ax.set_ylabel("Vốn cuối ngày (USDT)",color="#43536A",labelpad=12)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f"{v:,.0f}".replace(",",".")))
    ax.set_ylim(d.equity.min()-180,d.equity.max()+350)
    sec=ax.secondary_yaxis("right",functions=(lambda v:(v/INITIAL-1)*100,lambda v:INITIAL*(1+v/100)))
    sec.set_ylabel("Thay đổi so với vốn ban đầu",color="#586779",labelpad=10)
    sec.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f"{v:g}%"))
    sec.tick_params(length=0,labelcolor="#586779",pad=6);sec.spines["right"].set_visible(False)
    ax.plot([a,b],[d.equity.iloc[i],d.equity.iloc[j]],"o",color="#B94E34",ms=6,zorder=5)
    ax.annotate(vn(d.equity.iloc[-1])+" USDT",xy=(clock.iloc[-1],d.equity.iloc[-1]),xytext=(-8,12),
        textcoords="offset points",ha="right",fontsize=10.5,weight="bold",color="#2864D7",
        bbox=dict(facecolor="white",edgecolor="none",alpha=.9,pad=3))
    plt.setp(ax.get_xticklabels(),visible=False)
    dd.fill_between(clock,d.drawdown_pct,0,color="#D67459",alpha=.7,lw=0)
    dd.plot(clock,d.drawdown_pct,color="#B85E48",lw=.7)
    dd.plot(b,s["max_dd_eod_pct"],"o",color="#9B3E29",ms=4)
    dd.annotate(vn(s["max_dd_eod_pct"])+"%",xy=(b,s["max_dd_eod_pct"]),xytext=(8,-2),
        textcoords="offset points",color="#9B3E29",weight="bold",fontsize=10)
    dd.set_ylabel("Max Draw Down",color="#43536A",labelpad=12)
    dd.set_ylim(min(-1,s["max_dd_eod_pct"]*1.25),.15)
    dd.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f"{v:.0f}%"))
    dd.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    dd.xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y",tz=clock.dt.tz))
    dd.set_xlim(pd.Timestamp(s["start_date"],tz="Asia/Bangkok"),clock.iloc[-1])
    recovery="Chưa hồi đỉnh cuối ngày." if not s["recovery_date"] else "Hồi lại đỉnh cuối ngày vào "+pd.Timestamp(s["recovery_date"]).strftime("%d/%m/%Y")+"."
    fig.text(.09,.126,"Cả đường vốn và vùng đỏ dùng NAV tại giá đóng ngày UTC+7. "+recovery,fontsize=10,color="#586779")
    fig.text(.09,.088,"SL ban đầu 4 ATR; kích hoạt trailing khi tăng 1 ATR; khoảng trailing 0,75 ATR; giữ tối đa 4 giờ.",fontsize=9.7,color="#586779")
    fig.text(.09,.053,"Winrate trước phí; PnL và DD sau tổng chi phí mô phỏng hai chiều 0,10%; chưa gồm funding.",fontsize=9.5,color="#748195")
    fig.text(.09,.023,"Tài khoản mới từ 01/05/2026; 20 coin; warmup chỉ tính factor. Ngày chưa kết thúc được loại khỏi chuỗi chốt ngày.",fontsize=9.5,color="#748195")
    for ext in ("png","svg"):
        fig.savefig(output/f"v2_stable_eod.{ext}",dpi=140,facecolor=fig.get_facecolor())
    plt.close(fig)


def calculate():
    m,spec,ts,frames,history=load_market();cfg=spec["execution"]
    signals=signal_events(m,history)
    info={(coin,int(ts[i])):(atr,high) for i,_,coin,atr,high in signals}
    t,eq,_,mincash=simulate(cfg,ts,frames,signals,m["end_ms"])
    assert mincash>=-1e-7
    assert int(m["start_ms"])==int(pd.Timestamp("2026-05-01",tz="UTC").timestamp()*1000)
    assert t.entry_ms.ge(m["start_ms"]).all()
    for _,g in t.groupby("coin"):
        assert (g.entry_ms.to_numpy()[1:]>=g.exit_ms.to_numpy()[:-1]).all()
    cutoff=((m["start_ms"]+m["end_ms"])//2)//STEP*STEP
    pt,pe,_,_=simulate(cfg,ts,frames,signals,cutoff)
    assert np.allclose(pe,eq[:len(pe)],rtol=0,atol=1e-8)
    early=t[(t.reason!="open")&(t.exit_ms<=cutoff)]
    prefix=pt[pt.reason!="open"]
    assert list(zip(early.coin,early.entry_ms,early.exit_ms))==list(zip(prefix.coin,prefix.entry_ms,prefix.exit_ms))
    assert np.allclose(early.net_pnl,prefix.net_pnl,rtol=0,atol=1e-8)
    daily,t=daily_book(t,eq,cfg,ts,frames,info)
    t["entry_price"]=[float(frames[r.coin][int((r.entry_ms-ts[0])//STEP),0]) for r in t.itertuples()]
    t["atr_ratio"]=[info[(r.coin,int(r.signal_ms))][0] for r in t.itertuples()]
    t["initial_stop"]=t.entry_price*(1-4*t.atr_ratio)
    t["activation_price"]=t.entry_price*(1+t.atr_ratio)
    final=int(daily.time_ms.iloc[-1]);done=t[t.reason!="open"]
    held=t[t.reason=="open"]
    eod_done=t[(t.reason!="open")&(t.effective_exit_ms<=final)]
    eod_held=t[(t.entry_ms<=final)&(t.effective_exit_ms>final)]
    j=int(daily.drawdown_pct.argmin());i=int(daily.equity.iloc[:j+1].argmax())
    recovery=daily.iloc[j+1:];recovery=recovery[recovery.equity>=daily.equity.iloc[i]]
    wins=done.loc[done.net_pnl>0,"net_pnl"].sum();loss=-done.loc[done.net_pnl<0,"net_pnl"].sum()
    result=dict(start_date="2026-05-01",data_asof_ms=int(m["end_ms"]),
        data_asof_local=pd.to_datetime(m["end_ms"],unit="ms",utc=True).tz_convert("Asia/Bangkok").strftime("%d/%m/%Y %H:%M UTC+7"),
        last_complete_date=daily.local_date.iloc[-1],
        n_closed=len(done),n_open=len(held),gross_wins=int(done.gross_pnl.gt(0).sum()),
        winrate_before_cost_pct=float(done.gross_pnl.gt(0).mean()*100),
        net_pnl_usdt=float(done.net_pnl.sum()),pnl_after_cost_pct=float(done.net_pnl.sum()/100),
        max_dd_eod_pct=float(daily.drawdown_pct.min()),profit_factor=float(wins/loss),
        ending_equity_usdt=float(daily.equity.iloc[-1]),dd_peak_date=daily.local_date.iloc[i],
        equity_asof_usdt=float(eq[-1]),n_closed_eod=len(eod_done),n_open_eod=len(eod_held),
        net_pnl_eod_usdt=float(eod_done.net_pnl.sum()),
        dd_trough_date=daily.local_date.iloc[j],
        dd_days=int((pd.Timestamp(daily.local_date.iloc[j])-pd.Timestamp(daily.local_date.iloc[i])).days),
        recovery_date=None if recovery.empty else recovery.local_date.iloc[0])
    basis=500/(1+.0005)
    independent_gross=basis*(done.exit_price/done.entry_price-1)
    assert np.allclose(independent_gross,done.gross_pnl,rtol=0,atol=1e-8)
    assert np.allclose(independent_gross-basis*.001,done.net_pnl,rtol=0,atol=1e-8)
    assert abs(result["ending_equity_usdt"]-INITIAL-result["net_pnl_eod_usdt"]-float(daily.floating_pnl.iloc[-1]))<1e-8
    return result,daily,t


def main():
    parser=argparse.ArgumentParser(description="Replay V2 stable from May1 to the verified snapshot; print gross WR, net PNL and EOD drawdown.")
    parser.add_argument("--no-plot",action="store_true",help="Replay and print metrics without drawing.")
    parser.add_argument("--output",type=Path,default=HERE/"results")
    args=parser.parse_args();output=args.output.resolve();output.mkdir(parents=True,exist_ok=True)
    result,daily,t=calculate()
    expected=json.loads((HERE/"expected_summary.json").read_text(encoding="utf-8"))
    for key,value in expected.items():
        if isinstance(value,(float,int)):
            assert abs(result[key]-value)<1e-8,(key,result[key],value)
        else:
            assert result[key]==value,(key,result[key],value)
    annual=[];prior=INITIAL
    for year,g in daily.groupby(pd.to_datetime(daily.local_date).dt.year):
        gain=float(g.equity.iloc[-1]-prior);prior=float(g.equity.iloc[-1])
        annual.append(dict(year=int(year),pnl_eod_delta_usdt=gain,pnl_on_initial_pct=gain/100))
    shown=t.copy()
    for col in ("entry","exit"):
        shown[col+"_bangkok"]=pd.to_datetime(shown[col+"_ms"],unit="ms",utc=True).dt.tz_convert("Asia/Bangkok")
    shown.to_csv(output/"trades.csv",index=False)
    daily.to_csv(output/"equity_eod.csv",index=False)
    pd.DataFrame(annual).to_csv(output/"annual.csv",index=False)
    pd.DataFrame([result]).to_csv(output/"summary.csv",index=False)
    (output/"summary.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    text="V2 STABLE - ATR TRAILING - EOD UTC+7\n\n"+format_table(result)+"\n\nYEAR CONTRIBUTION / INITIAL CAPITAL\n"+pd.DataFrame(annual).round(4).to_string(index=False)
    (output/"metrics_table.txt").write_text(text+"\n",encoding="utf-8")
    print(text)
    print("\nChecks passed: data hashes, all fills/costs/NAV, cash, overlap, causal prefix and frozen reference.")
    print("Output:",output)
    if not args.no_plot:
        chart(daily,result,output)
        print("Chart:",output/"v2_stable_eod.png")


if __name__=="__main__":
    main()
