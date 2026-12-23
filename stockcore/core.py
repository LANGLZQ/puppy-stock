"""小狗股票分析核心：自选股 / CSV 行情 / 技术指标 / 均线交叉回测 / 报告。

免责：本软件只做数据分析与历史回测，不提供投资建议、不承诺收益。
历史回测结果不代表未来表现；指标信号只是对历史数据的描述性观察。
行情数据由用户以 CSV 导入（本软件不内置行情源、不抓取实时行情）。
"""
import csv, io, json, math, os, random, re, time
from datetime import date, timedelta

DISCLAIMER=("免责声明：本软件仅供数据分析与学习，不构成投资建议，不承诺任何收益。"
            "历史回测基于导入的历史数据与明示假设，不代表未来表现。投资有风险，决策请自行判断。")

# ---- 自选股 ----
class Watchlist:
    def __init__(self,path=None):
        self.path=path; self.items={}
        if path and os.path.isfile(path):
            with open(path,encoding="utf-8") as f: self.items=json.load(f).get("items",{})
    def save(self,path=None):
        p=path or self.path
        if not p: raise ValueError("未指定自选股文件路径")
        os.makedirs(os.path.dirname(os.path.abspath(p)),exist_ok=True)
        with open(p,"w",encoding="utf-8") as f: json.dump({"items":self.items},f,ensure_ascii=False,indent=2)
        self.path=p; return p
    def add(self,code,name="",group="默认",tags=None,note=""):
        code=(code or "").strip().upper()
        if not re.match(r"^[\w.\-]{1,16}$",code): raise ValueError(f"股票代码不合法: {code!r}")
        if code in self.items: raise ValueError(f"已在自选股中: {code}")
        rec={"code":code,"name":name.strip(),"group":group or "默认",
             "tags":list(tags or []),"note":note,"added_at":int(time.time())}
        self.items[code]=rec; return rec
    def remove(self,code):
        code=(code or "").strip().upper()
        if code not in self.items: raise ValueError(f"自选股中没有: {code}")
        return self.items.pop(code)
    def list(self,group=None,query=""):
        out=[]
        for rec in self.items.values():
            if group and rec["group"]!=group: continue
            if query and query.lower() not in (rec["code"]+" "+rec["name"]+" "+rec["note"]).lower(): continue
            out.append(rec)
        return sorted(out,key=lambda r:(r["group"],r["code"]))
    def groups(self):
        return sorted({r["group"] for r in self.items.values()})

# ---- CSV 行情导入 ----
_HEADER_ALIASES={
 "date":{"date","日期","时间","day","datetime"},
 "open":{"open","开盘","开盘价"},
 "high":{"high","最高","最高价"},
 "low":{"low","最低","最低价"},
 "close":{"close","收盘","收盘价","adj close","adjclose"},
 "volume":{"volume","成交量","vol","量"},
}
def _num(s):
    return float(str(s).strip().replace(",","").replace("%",""))
def parse_ohlcv_csv(content):
    """解析 OHLCV CSV（中英文表头均可）。返回 (bars, errors)。
    bars 按日期升序去重；OHLC 关系不成立的行进 errors 不静默吞。"""
    reader=csv.DictReader(io.StringIO(content))
    if not reader.fieldnames: raise ValueError("CSV 为空或无表头")
    colmap={}
    for field in reader.fieldnames:
        key=(field or "").strip().lower()
        for std,aliases in _HEADER_ALIASES.items():
            if key in aliases: colmap[std]=field
    missing=[k for k in ("date","open","high","low","close") if k not in colmap]
    if missing: raise ValueError(f"CSV 缺少必需列: {missing}（表头: {reader.fieldnames}）")
    bars_by_date={}; errors=[]
    for n,row in enumerate(reader,2):
        try:
            d=str(row[colmap["date"]]).strip()[:10].replace("/","-")
            date.fromisoformat(d)  # 校验日期合法
            o,h,l,c=(_num(row[colmap[k]]) for k in ("open","high","low","close"))
            v=_num(row[colmap["volume"]]) if "volume" in colmap and str(row[colmap["volume"]]).strip() else 0.0
            if min(o,h,l,c)<=0: raise ValueError("价格必须为正")
            if h<max(o,c) or l>min(o,c) or h<l: raise ValueError(f"OHLC 关系不成立 O={o} H={h} L={l} C={c}")
            if v<0: raise ValueError("成交量为负")
            bars_by_date[d]={"date":d,"open":o,"high":h,"low":l,"close":c,"volume":v}
        except Exception as e:
            errors.append({"line":n,"error":str(e)})
    bars=[bars_by_date[d] for d in sorted(bars_by_date)]
    if not bars: raise ValueError(f"没有解析出有效行情行（坏行 {len(errors)}）")
    return bars,errors
def load_ohlcv_csv(path):
    with open(path,encoding="utf-8-sig") as f: return parse_ohlcv_csv(f.read())

# ---- 技术指标（真计算，数据不足处为 None）----
def sma(values,period):
    out=[None]*len(values); s=0.0
    for i,v in enumerate(values):
        s+=v
        if i>=period: s-=values[i-period]
        if i>=period-1: out[i]=s/period
    return out
def ema(values,period):
    if not values: return []
    k=2/(period+1); out=[values[0]]
    for v in values[1:]: out.append(v*k+out[-1]*(1-k))
    return out
def macd(closes,fast=12,slow=26,signal=9):
    ef,es=ema(closes,fast),ema(closes,slow)
    dif=[a-b for a,b in zip(ef,es)]; dea=ema(dif,signal)
    hist=[2*(a-b) for a,b in zip(dif,dea)]  # 国内行情软件常用 2×(DIF-DEA) 柱
    return {"dif":dif,"dea":dea,"hist":hist}
def rsi(closes,period=14):
    """Wilder 平滑 RSI。"""
    out=[None]*len(closes)
    if len(closes)<=period: return out
    gains=[]; losses=[]
    for i in range(1,period+1):
        d=closes[i]-closes[i-1]; gains.append(max(d,0)); losses.append(max(-d,0))
    avg_g,avg_l=sum(gains)/period,sum(losses)/period
    out[period]=100.0 if avg_l==0 else 100-100/(1+avg_g/avg_l)
    for i in range(period+1,len(closes)):
        d=closes[i]-closes[i-1]
        avg_g=(avg_g*(period-1)+max(d,0))/period
        avg_l=(avg_l*(period-1)+max(-d,0))/period
        out[i]=100.0 if avg_l==0 else 100-100/(1+avg_g/avg_l)
    return out
def kdj(bars,n=9,m1=3,m2=3):
    """KDJ：RSV=(C-近n日最低)/(近n日最高-最低)×100，K/D 递推平滑，J=3K-2D。"""
    K=[];D=[];J=[]; k=d=50.0
    for i,bar in enumerate(bars):
        window=bars[max(0,i-n+1):i+1]
        hh=max(b["high"] for b in window); ll=min(b["low"] for b in window)
        rsv=50.0 if hh==ll else (bar["close"]-ll)/(hh-ll)*100
        k=(rsv+(m1-1)*k)/m1; d=(k+(m2-1)*d)/m2
        K.append(k); D.append(d); J.append(3*k-2*d)
    return {"k":K,"d":D,"j":J}
def bollinger(closes,period=20,k=2.0):
    """布林带：中轨 SMA(period)，上下轨 ±k×总体标准差。"""
    mid=sma(closes,period); upper=[None]*len(closes); lower=[None]*len(closes)
    for i in range(period-1,len(closes)):
        window=closes[i-period+1:i+1]; m=mid[i]
        sd=math.sqrt(sum((x-m)**2 for x in window)/period)
        upper[i]=m+k*sd; lower[i]=m-k*sd
    return {"mid":mid,"upper":upper,"lower":lower}
def atr(bars,period=14):
    out=[None]*len(bars)
    if len(bars)<=period: return out
    trs=[]
    for i in range(1,len(bars)):
        b,prev=bars[i],bars[i-1]
        trs.append(max(b["high"]-b["low"],abs(b["high"]-prev["close"]),abs(b["low"]-prev["close"])))
    val=sum(trs[:period])/period; out[period]=val
    for i in range(period+1,len(bars)):
        val=(val*(period-1)+trs[i-1])/period; out[i]=val
    return out
def compute_indicators(bars):
    closes=[b["close"] for b in bars]
    return {"close":closes,
            "ma5":sma(closes,5),"ma10":sma(closes,10),"ma20":sma(closes,20),"ma60":sma(closes,60),
            "macd":macd(closes),"rsi14":rsi(closes,14),"kdj":kdj(bars),
            "boll":bollinger(closes),"atr14":atr(bars)}

# ---- K线统计与描述性观察 ----
def max_drawdown(values):
    peak=-1e18; mdd=0.0
    for v in values:
        peak=max(peak,v)
        if peak>0: mdd=min(mdd,v/peak-1)
    return mdd
def series_stats(bars):
    closes=[b["close"] for b in bars]
    if len(closes)<2: raise ValueError("至少需要 2 根 K 线才能统计")
    rets=[closes[i]/closes[i-1]-1 for i in range(1,len(closes))]
    mean=sum(rets)/len(rets)
    var=sum((r-mean)**2 for r in rets)/len(rets); sd=math.sqrt(var)
    return {"bars":len(bars),"start":bars[0]["date"],"end":bars[-1]["date"],
            "first_close":closes[0],"last_close":closes[-1],
            "period_return_pct":round((closes[-1]/closes[0]-1)*100,2),
            "highest":max(b["high"] for b in bars),"lowest":min(b["low"] for b in bars),
            "avg_volume":round(sum(b["volume"] for b in bars)/len(bars),1),
            "up_days_ratio":round(sum(1 for r in rets if r>0)/len(rets),3),
            "daily_volatility_pct":round(sd*100,3),
            "annualized_volatility_pct":round(sd*math.sqrt(252)*100,2),
            "max_drawdown_pct":round(max_drawdown(closes)*100,2),
            "sharpe_like":round(mean/sd*math.sqrt(252),3) if sd else None,
            "sharpe_note":"日收益均值/标准差×√252，未扣无风险利率，仅作粗略比较"}
def latest_observations(bars):
    """最新一根的指标状态描述（观察性措辞，不是买卖建议）。"""
    ind=compute_indicators(bars); i=len(bars)-1; close=bars[i]["close"]; obs=[]
    for name in ("ma5","ma10","ma20","ma60"):
        v=ind[name][i]
        if v is not None: obs.append(f"收盘价{'高于' if close>v else '低于'} {name.upper()}（{v:.2f}）")
    hist=ind["macd"]["hist"][i]
    obs.append(f"MACD 柱为{'正' if hist>0 else '负'}（{hist:.3f}），DIF {ind['macd']['dif'][i]:.3f} / DEA {ind['macd']['dea'][i]:.3f}")
    r=ind["rsi14"][i]
    if r is not None:
        zone="偏高（>70）" if r>70 else "偏低（<30）" if r<30 else "中性区"
        obs.append(f"RSI14={r:.1f}，处于{zone}")
    obs.append(f"KDJ K={ind['kdj']['k'][i]:.1f} D={ind['kdj']['d'][i]:.1f} J={ind['kdj']['j'][i]:.1f}")
    up,lo=ind["boll"]["upper"][i],ind["boll"]["lower"][i]
    if up is not None and up>lo:
        obs.append(f"布林带位置 {(close-lo)/(up-lo)*100:.0f}%（0%=下轨，100%=上轨）")
    if ind["atr14"][i] is not None: obs.append(f"ATR14={ind['atr14'][i]:.3f}（近期平均真实波幅）")
    return {"date":bars[i]["date"],"close":close,"observations":obs,
            "note":"以上为指标状态描述，不是买卖建议。"+DISCLAIMER}

# ---- 均线交叉回测（信号次日开盘成交，防未来函数）----
def backtest_ma_cross(bars,fast=5,slow=20,initial_cash=100000.0,
                      fee_bps=3.0,slippage_bps=5.0,lot_size=1):
    """金叉买入/死叉卖出，全仓进出。
    假设明示：信号在 t 日收盘产生，t+1 日开盘价成交（无未来函数）；
    手续费 fee_bps 与滑点 slippage_bps 双边收取；lot_size 股一手（A股可设100）；
    不计分红/税费/涨跌停无法成交等情况。基准为同期买入持有（同样扣成本）。"""
    if fast>=slow: raise ValueError("快线周期必须小于慢线")
    if len(bars)<=slow+1: raise ValueError(f"K线太少（{len(bars)} 根），慢线 {slow} 无法形成信号")
    closes=[b["close"] for b in bars]
    ma_f,ma_s=sma(closes,fast),sma(closes,slow)
    fee=fee_bps/10000; slip=slippage_bps/10000
    cash=float(initial_cash); shares=0; trades=[]; equity=[]; pending=None
    entry_cost=None
    for i,bar in enumerate(bars):
        if pending and i>0:
            price=bar["open"]
            if pending=="buy" and shares==0:
                exec_price=price*(1+slip)
                qty=int(cash/(exec_price*(1+fee))//lot_size)*lot_size
                if qty>0:
                    cost=qty*exec_price*(1+fee); cash-=cost; shares=qty; entry_cost=cost
                    trades.append({"date":bar["date"],"side":"buy","price":round(exec_price,4),
                                   "shares":qty,"amount":round(cost,2)})
            elif pending=="sell" and shares>0:
                exec_price=price*(1-slip)
                proceeds=shares*exec_price*(1-fee); cash+=proceeds
                trades.append({"date":bar["date"],"side":"sell","price":round(exec_price,4),
                               "shares":shares,"amount":round(proceeds,2),
                               "pnl":round(proceeds-entry_cost,2) if entry_cost else None})
                shares=0; entry_cost=None
            pending=None
        equity.append({"date":bar["date"],"equity":round(cash+shares*bar["close"],2)})
        if ma_f[i] is not None and ma_s[i] is not None and i>0 \
           and ma_f[i-1] is not None and ma_s[i-1] is not None:
            if ma_f[i-1]<=ma_s[i-1] and ma_f[i]>ma_s[i] and shares==0: pending="buy"
            elif ma_f[i-1]>=ma_s[i-1] and ma_f[i]<ma_s[i] and shares>0: pending="sell"
    final_equity=cash+shares*bars[-1]["close"]
    # 买入持有基准：首日开盘买入（扣滑点+费），末日收盘估值
    bh_price=bars[0]["open"]*(1+slip)
    bh_shares=int(initial_cash/(bh_price*(1+fee))//lot_size)*lot_size
    bh_final=initial_cash-bh_shares*bh_price*(1+fee)+bh_shares*bars[-1]["close"]
    closed=[t for t in trades if t["side"]=="sell"]
    wins=sum(1 for t in closed if (t.get("pnl") or 0)>0)
    days=max(1,(date.fromisoformat(bars[-1]["date"])-date.fromisoformat(bars[0]["date"])).days)
    total_ret=final_equity/initial_cash-1
    return {"strategy":f"均线交叉 MA{fast}/MA{slow}","initial_cash":initial_cash,
            "final_equity":round(final_equity,2),"total_return_pct":round(total_ret*100,2),
            "annualized_return_pct":round(((1+total_ret)**(365/days)-1)*100,2) if total_ret>-1 else -100.0,
            "max_drawdown_pct":round(max_drawdown([e["equity"] for e in equity])*100,2),
            "trades":trades,"trade_count":len(trades),"closed_trades":len(closed),
            "win_rate":round(wins/len(closed),3) if closed else None,
            "open_position_shares":shares,
            "benchmark_buy_hold_pct":round((bh_final/initial_cash-1)*100,2),
            "equity_curve":equity,
            "assumptions":f"信号收盘产生、次日开盘成交；手续费 {fee_bps}bps + 滑点 {slippage_bps}bps 双边；"
                          f"每手 {lot_size} 股全仓进出；不计分红/印花税/涨跌停无法成交",
            "disclaimer":DISCLAIMER}

# ---- 报告导出与示例数据 ----
def indicators_csv(bars):
    ind=compute_indicators(bars)
    buf=io.StringIO(); w=csv.writer(buf)
    w.writerow(["date","open","high","low","close","volume","ma5","ma10","ma20","ma60",
                "macd_dif","macd_dea","macd_hist","rsi14","kdj_k","kdj_d","kdj_j",
                "boll_upper","boll_mid","boll_lower","atr14"])
    def fmt(v): return "" if v is None else round(v,4)
    for i,b in enumerate(bars):
        w.writerow([b["date"],b["open"],b["high"],b["low"],b["close"],b["volume"],
                    fmt(ind["ma5"][i]),fmt(ind["ma10"][i]),fmt(ind["ma20"][i]),fmt(ind["ma60"][i]),
                    fmt(ind["macd"]["dif"][i]),fmt(ind["macd"]["dea"][i]),fmt(ind["macd"]["hist"][i]),
                    fmt(ind["rsi14"][i]),fmt(ind["kdj"]["k"][i]),fmt(ind["kdj"]["d"][i]),fmt(ind["kdj"]["j"][i]),
                    fmt(ind["boll"]["upper"][i]),fmt(ind["boll"]["mid"][i]),fmt(ind["boll"]["lower"][i]),
                    fmt(ind["atr14"][i])])
    return buf.getvalue()
def make_report(code,bars,backtest=None):
    stats=series_stats(bars); obs=latest_observations(bars)
    lines=[f"# 股票分析报告：{code}","",f"> {DISCLAIMER}","",
           f"## 数据概况（{stats['start']} ~ {stats['end']}，{stats['bars']} 根K线）",
           f"- 区间涨跌：{stats['period_return_pct']}%（{stats['first_close']} → {stats['last_close']}）",
           f"- 最高/最低：{stats['highest']} / {stats['lowest']}；平均成交量：{stats['avg_volume']}",
           f"- 上涨日占比：{stats['up_days_ratio']}；年化波动率：{stats['annualized_volatility_pct']}%",
           f"- 区间最大回撤：{stats['max_drawdown_pct']}%",
           "",f"## 最新指标观察（{obs['date']}，收盘 {obs['close']}）"]
    lines+=[f"- {o}" for o in obs["observations"]]
    if backtest:
        bt=backtest
        lines+=["",f"## 回测：{bt['strategy']}",
                f"- 总收益：{bt['total_return_pct']}%（年化 {bt['annualized_return_pct']}%），最大回撤 {bt['max_drawdown_pct']}%",
                f"- 交易 {bt['trade_count']} 次，完整回合 {bt['closed_trades']}，胜率 {bt['win_rate']}",
                f"- 同期买入持有基准：{bt['benchmark_buy_hold_pct']}%",
                f"- 假设：{bt['assumptions']}"]
    lines+=["",f"> {DISCLAIMER}"]
    return "\n".join(lines)+"\n"
def demo_bars(n=180,seed=42,start_price=10.0):
    """确定性合成示例数据（随机游走+趋势段），仅供试用/测试，非真实行情。"""
    rng=random.Random(seed); bars=[]; price=start_price; d=date(2025,1,2)
    while len(bars)<n:
        if d.weekday()<5:
            drift=0.0015 if (len(bars)//45)%2==0 else -0.001
            change=rng.gauss(drift,0.018)
            o=price; c=max(0.5,price*(1+change))
            h=max(o,c)*(1+abs(rng.gauss(0,0.006))); l=min(o,c)*(1-abs(rng.gauss(0,0.006)))
            bars.append({"date":d.isoformat(),"open":round(o,2),"high":round(h,2),
                         "low":round(l,2),"close":round(c,2),
                         "volume":int(rng.uniform(5e5,3e6))})
            price=c
        d+=timedelta(days=1)
    return bars
def bars_to_csv(bars):
    buf=io.StringIO(); w=csv.writer(buf)
    w.writerow(["date","open","high","low","close","volume"])
    for b in bars: w.writerow([b["date"],b["open"],b["high"],b["low"],b["close"],b["volume"]])
    return buf.getvalue()
