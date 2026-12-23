import os, tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from . import core, __version__
BG="#f4f7fb"; ACC="#3b82f6"; FG="#1f2937"
def run():
    root=tk.Tk(); root.title(f"小狗股票分析 v{__version__}"); root.geometry("920x720"); root.configure(bg=BG)
    state={"bars":None,"code":"示例数据"}
    wl=core.Watchlist(os.path.join(os.getcwd(),"watchlist.json"))
    tk.Label(root,text="小狗股票分析",font=("",18,"bold"),bg=BG,fg=FG).pack(anchor="w",padx=14,pady=8)
    tk.Label(root,text=core.DISCLAIMER,bg="#fff7ed",fg="#9a3412",wraplength=880,justify="left",
             padx=10,pady=6).pack(fill="x",padx=14)
    # 自选股
    g1=tk.LabelFrame(root,text="自选股",bg=BG,fg=FG); g1.pack(fill="x",padx=14,pady=6)
    watch=tk.Listbox(g1,height=4,bg="white",fg=FG); watch.pack(fill="x",padx=8,pady=8)
    # 回测参数
    g2=tk.LabelFrame(root,text="行情与回测参数（均线交叉，信号次日开盘成交）",bg=BG,fg=FG)
    g2.pack(fill="x",padx=14,pady=4)
    row=tk.Frame(g2,bg=BG); row.pack(fill="x",padx=8,pady=6)
    spins={}
    for label,key,default,lo,hi in [("快线","fast",5,2,120),("慢线","slow",20,3,250),
                                    ("手续费bps","fee",3,0,100),("滑点bps","slip",5,0,100),
                                    ("每手股数","lot",1,1,1000)]:
        tk.Label(row,text=label,bg=BG,fg=FG).pack(side="left",padx=(8,2))
        sp=tk.Spinbox(row,from_=lo,to=hi,width=6); sp.delete(0,"end"); sp.insert(0,str(default)); sp.pack(side="left")
        spins[key]=sp
    # 输出
    g3=tk.LabelFrame(root,text="分析结果",bg=BG,fg=FG); g3.pack(fill="both",expand=True,padx=14,pady=4)
    out=tk.Text(g3,height=14,font=("",11),bg="white",fg=FG); out.pack(fill="both",expand=True,padx=8,pady=8)
    out.insert("1.0","先「导入 CSV 行情」或「载入示例数据」，再点分析/回测。\nCSV 表头支持 date,open,high,low,close,volume 或 日期,开盘,最高,最低,收盘,成交量。")
    status=tk.Label(root,text="",bg=BG,fg="#555"); status.pack(pady=2)
    def show(text):
        out.delete("1.0","end"); out.insert("1.0",text)
    def refresh_watch():
        watch.delete(0,"end")
        for r in wl.list():
            watch.insert("end",f"[{r['group']}] {r['code']} {r['name']} {r['note']}")
        if not wl.items: watch.insert("end","（暂无自选股）")
    def guard(fn):
        def wrap():
            try: fn()
            except Exception as e: messagebox.showwarning("提示",str(e)); status.config(text=str(e)[:90])
        return wrap
    def need_bars():
        if not state["bars"]: raise ValueError("先导入 CSV 行情或载入示例数据")
        return state["bars"]
    @guard
    def add_watch():
        code=simpledialog.askstring("自选股","股票代码（如 600519 / AAPL）：")
        if not code: return
        name=simpledialog.askstring("名称","股票名称（可空）：") or ""
        wl.add(code,name); wl.save(); refresh_watch(); status.config(text=f"已添加 {code.upper()}")
    @guard
    def import_csv():
        path=filedialog.askopenfilename(filetypes=[("CSV 行情","*.csv"),("全部","*.*")])
        if not path: return
        bars,errors=core.load_ohlcv_csv(path)
        state["bars"]=bars; state["code"]=os.path.splitext(os.path.basename(path))[0]
        status.config(text=f"已导入 {len(bars)} 根K线，坏行 {len(errors)}")
        analyze()
    @guard
    def load_demo():
        state["bars"]=core.demo_bars(); state["code"]="示例数据（合成，非真实行情）"
        status.config(text="已载入合成示例数据（非真实行情）"); analyze()
    @guard
    def analyze():
        bars=need_bars(); stats=core.series_stats(bars); obs=core.latest_observations(bars)
        show(f"{state['code']}  {stats['start']} ~ {stats['end']}  {stats['bars']} 根K线\n"
             f"区间涨跌 {stats['period_return_pct']}%（{stats['first_close']} → {stats['last_close']}）\n"
             f"最高/最低 {stats['highest']}/{stats['lowest']}  平均量 {stats['avg_volume']}\n"
             f"上涨日占比 {stats['up_days_ratio']}  年化波动 {stats['annualized_volatility_pct']}%  "
             f"最大回撤 {stats['max_drawdown_pct']}%\n\n最新指标观察（{obs['date']} 收盘 {obs['close']}）：\n"
             +"\n".join("· "+o for o in obs["observations"])+"\n\n"+core.DISCLAIMER)
    @guard
    def backtest():
        bars=need_bars()
        bt=core.backtest_ma_cross(bars,fast=int(spins["fast"].get()),slow=int(spins["slow"].get()),
            fee_bps=float(spins["fee"].get()),slippage_bps=float(spins["slip"].get()),
            lot_size=int(spins["lot"].get()))
        show(f"回测 {bt['strategy']}（{state['code']}）\n"
             f"总收益 {bt['total_return_pct']}%（年化 {bt['annualized_return_pct']}%）  最大回撤 {bt['max_drawdown_pct']}%\n"
             f"交易 {bt['trade_count']} 次，完整回合 {bt['closed_trades']}，胜率 {bt['win_rate']}\n"
             f"同期买入持有基准 {bt['benchmark_buy_hold_pct']}%\n假设：{bt['assumptions']}\n\n"
             +"交易明细：\n"+"\n".join(f"{t['date']} {t['side']} {t['shares']}股 @ {t['price']}" for t in bt["trades"])
             +"\n\n"+core.DISCLAIMER)
    @guard
    def report():
        bars=need_bars()
        path=filedialog.asksaveasfilename(defaultextension=".md",filetypes=[("Markdown","*.md")])
        if not path: return
        bt=core.backtest_ma_cross(bars,fast=int(spins["fast"].get()),slow=int(spins["slow"].get()))
        with open(path,"w",encoding="utf-8") as f: f.write(core.make_report(state["code"],bars,bt))
        status.config(text=f"报告已导出 {path}")
    bar=tk.Frame(root,bg=BG); bar.pack(pady=8)
    for label,fn in [("添加自选股",add_watch),("导入 CSV 行情",import_csv),("载入示例数据",load_demo),
                     ("分析",analyze),("均线回测",backtest),("导出报告",report)]:
        tk.Button(bar,text=label,command=fn,bg=ACC,fg="white",padx=10,pady=5).pack(side="left",padx=4)
    tk.Label(root,text="无广告无会员。只分析历史数据，不承诺收益。",bg=BG,fg="#888").pack()
    refresh_watch(); root.mainloop()
