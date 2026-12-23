import argparse, json, os, sys
from . import core, __version__
def _print(obj): print(json.dumps(obj,ensure_ascii=False,indent=2))
def main(argv=None):
    ap=argparse.ArgumentParser(prog="puppy-stock",description="小狗股票分析（只分析，不承诺收益）")
    ap.add_argument("--version","-V",action="version",version=f"puppy-stock {__version__}")
    sub=ap.add_subparsers(dest="cmd",required=True)
    p=sub.add_parser("watch-add"); p.add_argument("code"); p.add_argument("--name",default="")
    p.add_argument("--group",default="默认"); p.add_argument("--tags",default=""); p.add_argument("--note",default="")
    p.add_argument("--watchlist",default="watchlist.json")
    p=sub.add_parser("watch-list"); p.add_argument("--group"); p.add_argument("--query",default="")
    p.add_argument("--watchlist",default="watchlist.json")
    p=sub.add_parser("watch-remove"); p.add_argument("code"); p.add_argument("--watchlist",default="watchlist.json")
    p=sub.add_parser("analyze",help="导入 CSV 行情并统计+指标观察"); p.add_argument("csv")
    p.add_argument("--code",default="未知代码")
    p=sub.add_parser("indicators",help="导出全量指标 CSV"); p.add_argument("csv"); p.add_argument("-o","--out",default="indicators.csv")
    p=sub.add_parser("backtest",help="均线交叉回测（假设明示）"); p.add_argument("csv")
    p.add_argument("--fast",type=int,default=5); p.add_argument("--slow",type=int,default=20)
    p.add_argument("--cash",type=float,default=100000); p.add_argument("--fee-bps",type=float,default=3)
    p.add_argument("--slippage-bps",type=float,default=5); p.add_argument("--lot-size",type=int,default=1)
    p.add_argument("--equity-out",help="净值曲线导出 CSV")
    p=sub.add_parser("report",help="生成 Markdown 分析报告"); p.add_argument("csv")
    p.add_argument("--code",default="未知代码"); p.add_argument("-o","--out",default="report.md")
    p.add_argument("--fast",type=int,default=5); p.add_argument("--slow",type=int,default=20)
    p=sub.add_parser("demo-data",help="生成合成示例行情 CSV（非真实行情）")
    p.add_argument("-o","--out",default="demo.csv"); p.add_argument("--bars",type=int,default=180)
    a=ap.parse_args(argv)
    try:
        if a.cmd=="watch-add":
            wl=core.Watchlist(a.watchlist)
            rec=wl.add(a.code,a.name,a.group,[t for t in a.tags.split(",") if t],a.note); wl.save(); _print(rec)
        elif a.cmd=="watch-list": _print(core.Watchlist(a.watchlist).list(a.group,a.query))
        elif a.cmd=="watch-remove":
            wl=core.Watchlist(a.watchlist); wl.remove(a.code); wl.save(); print("已移除",a.code)
        elif a.cmd=="analyze":
            bars,errors=core.load_ohlcv_csv(a.csv)
            _print({"code":a.code,"bad_rows":errors,"stats":core.series_stats(bars),
                    "latest":core.latest_observations(bars)})
        elif a.cmd=="indicators":
            bars,errors=core.load_ohlcv_csv(a.csv)
            with open(a.out,"w",encoding="utf-8",newline="") as f: f.write(core.indicators_csv(bars))
            print(f"指标已导出 {a.out}（{len(bars)} 行，坏行 {len(errors)}）")
        elif a.cmd=="backtest":
            bars,errors=core.load_ohlcv_csv(a.csv)
            bt=core.backtest_ma_cross(bars,a.fast,a.slow,a.cash,a.fee_bps,a.slippage_bps,a.lot_size)
            if a.equity_out:
                with open(a.equity_out,"w",encoding="utf-8",newline="") as f:
                    f.write("date,equity\n"+"\n".join(f"{e['date']},{e['equity']}" for e in bt["equity_curve"])+"\n")
            bt.pop("equity_curve"); bt["bad_rows"]=len(errors); _print(bt)
        elif a.cmd=="report":
            bars,errors=core.load_ohlcv_csv(a.csv)
            bt=core.backtest_ma_cross(bars,a.fast,a.slow)
            with open(a.out,"w",encoding="utf-8") as f: f.write(core.make_report(a.code,bars,bt))
            print(f"报告已生成 {a.out}（坏行 {len(errors)}）"); print(core.DISCLAIMER)
        elif a.cmd=="demo-data":
            bars=core.demo_bars(a.bars)
            with open(a.out,"w",encoding="utf-8",newline="") as f: f.write(core.bars_to_csv(bars))
            print(f"示例数据已生成 {a.out}（{len(bars)} 根，合成数据非真实行情）")
    except Exception as e: print("错误:",e,file=sys.stderr); return 1
    return 0
