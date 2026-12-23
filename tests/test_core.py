import os, sys, tempfile, unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),".."))
from stockcore import core
def bars_from_closes(closes,start="2025-01-02"):
    from datetime import date,timedelta
    d=date.fromisoformat(start); out=[]
    for c in closes:
        while d.weekday()>=5: d+=timedelta(days=1)
        out.append({"date":d.isoformat(),"open":c,"high":c*1.01,"low":c*0.99,"close":c,"volume":1000})
        d+=timedelta(days=1)
    return out
class T(unittest.TestCase):
    def test_watchlist_crud(self):
        with tempfile.TemporaryDirectory() as d:
            wl=core.Watchlist(os.path.join(d,"w.json"))
            wl.add("600519","贵州茅台",group="白酒"); wl.add("aapl","Apple")
            self.assertEqual({r["code"] for r in wl.list()},{"600519","AAPL"})
            self.assertEqual(len(wl.list(group="白酒")),1); wl.save()
            wl2=core.Watchlist(os.path.join(d,"w.json")); self.assertEqual(len(wl2.items),2)
            self.assertRaises(ValueError,lambda:wl2.add("600519"))
            wl2.remove("600519"); self.assertEqual(len(wl2.items),1)
    def test_parse_csv_en_and_cn_headers(self):
        bars,err=core.parse_ohlcv_csv("date,open,high,low,close,volume\n2025-01-02,10,11,9,10.5,1000\n2025-01-03,10.5,11,10,11,2000\n")
        self.assertEqual(len(bars),2); self.assertEqual(err,[])
        bars2,_=core.parse_ohlcv_csv("日期,开盘,最高,最低,收盘,成交量\n2025/01/02,10,11,9,10,100\n")
        self.assertEqual(bars2[0]["date"],"2025-01-02")
    def test_parse_csv_bad_rows_and_sort_dedup(self):
        content=("date,open,high,low,close,volume\n"
                 "2025-01-03,10,11,9,10,100\n"
                 "2025-01-02,10,9,11,10,100\n"   # OHLC 不成立
                 "2025-01-03,10,12,9,11,300\n"   # 同日覆盖
                 "bad,10,11,9,10,100\n")
        bars,err=core.parse_ohlcv_csv(content)
        self.assertEqual(len(bars),1); self.assertEqual(bars[0]["close"],11); self.assertEqual(len(err),2)
        self.assertRaises(ValueError,lambda:core.parse_ohlcv_csv("a,b\n1,2\n"))
    def test_sma_ema(self):
        self.assertEqual(core.sma([1,2,3,4,5],3),[None,None,2.0,3.0,4.0])
        e=core.ema([10,10,10],5); self.assertEqual(e,[10,10,10])
        self.assertGreater(core.ema([1,2,3,4,5],3)[-1],core.ema([1,2,3,4,5],3)[0])
    def test_macd_sign_on_uptrend(self):
        closes=[10+i*0.2 for i in range(60)]
        m=core.macd(closes)
        self.assertGreater(m["dif"][-1],0); self.assertEqual(len(m["hist"]),60)
        flat=core.macd([10]*40); self.assertAlmostEqual(flat["dif"][-1],0,places=6)
    def test_rsi_extremes(self):
        up=[10+i for i in range(30)]; self.assertEqual(core.rsi(up)[-1],100.0)
        down=[40-i for i in range(30)]; self.assertLess(core.rsi(down)[-1],1)
        self.assertIsNone(core.rsi([1,2,3])[0])
    def test_kdj_bollinger_atr(self):
        bars=bars_from_closes([10+ (i%7) for i in range(40)])
        k=core.kdj(bars); self.assertEqual(len(k["k"]),40)
        self.assertTrue(all(0<=x<=100 for x in k["k"]))
        b=core.bollinger([10]*30)
        self.assertEqual((b["mid"][-1],b["upper"][-1],b["lower"][-1]),(10.0,10.0,10.0))
        self.assertIsNone(b["mid"][0])
        a=core.atr(bars); self.assertIsNotNone(a[-1]); self.assertGreater(a[-1],0)
    def test_stats_and_observations(self):
        bars=core.demo_bars(120)
        s=core.series_stats(bars)
        self.assertEqual(s["bars"],120); self.assertLessEqual(s["max_drawdown_pct"],0)
        self.assertTrue(0<=s["up_days_ratio"]<=1)
        obs=core.latest_observations(bars)
        self.assertTrue(any("MACD" in o for o in obs["observations"]))
        self.assertIn("不构成投资建议",obs["note"])
    def test_backtest_uptrend_and_costs(self):
        # 先横盘后持续上涨：金叉买入应盈利，且扣成本后低于无成本
        closes=[10]*25+[10+i*0.3 for i in range(40)]
        bars=bars_from_closes(closes)
        bt=core.backtest_ma_cross(bars,fast=5,slow=20,fee_bps=3,slippage_bps=5)
        self.assertGreater(bt["total_return_pct"],0)
        self.assertGreaterEqual(bt["trade_count"],1)
        self.assertIn("次日开盘",bt["assumptions"]); self.assertIn("不承诺",bt["disclaimer"])
        free=core.backtest_ma_cross(bars,fast=5,slow=20,fee_bps=0,slippage_bps=0)
        self.assertGreaterEqual(free["final_equity"],bt["final_equity"])
    def test_backtest_no_lookahead_next_open(self):
        # 构造金叉日次日跳空：成交价应为次日开盘*(1+滑点)，不是信号日收盘
        closes=[10]*25+[10+i*0.5 for i in range(30)]
        bars=bars_from_closes(closes)
        for b in bars: b["open"]=b["close"]*1.1; b["high"]=max(b["high"],b["open"]*1.01); b["low"]=min(b["low"],b["open"]*0.99)
        bt=core.backtest_ma_cross(bars,fast=5,slow=20,fee_bps=0,slippage_bps=0)
        buy=[t for t in bt["trades"] if t["side"]=="buy"][0]
        bar=next(b for b in bars if b["date"]==buy["date"])
        self.assertAlmostEqual(buy["price"],bar["open"],places=3)
    def test_backtest_validation_and_lot(self):
        bars=core.demo_bars(80)
        self.assertRaises(ValueError,lambda:core.backtest_ma_cross(bars,fast=20,slow=5))
        self.assertRaises(ValueError,lambda:core.backtest_ma_cross(bars[:10],fast=5,slow=20))
        bt=core.backtest_ma_cross(bars,fast=5,slow=20,lot_size=100)
        for t in bt["trades"]: self.assertEqual(t["shares"]%100,0)
    def test_report_and_indicators_csv(self):
        bars=core.demo_bars(90)
        bt=core.backtest_ma_cross(bars)
        report=core.make_report("DEMO",bars,bt)
        self.assertIn("免责声明",report); self.assertIn("回测",report); self.assertIn("买入持有",report)
        csv_text=core.indicators_csv(bars)
        lines=csv_text.strip().splitlines()
        self.assertEqual(len(lines),91); self.assertIn("rsi14",lines[0]); self.assertIn("kdj_k",lines[0])
    def test_demo_deterministic_and_roundtrip(self):
        a,b=core.demo_bars(50),core.demo_bars(50)
        self.assertEqual(a,b)
        bars,err=core.parse_ohlcv_csv(core.bars_to_csv(a))
        self.assertEqual(len(bars),50); self.assertEqual(err,[])
    def test_version(self):
        from stockcore import __version__; self.assertEqual(__version__,"1.0.0")
        from stockcore.cli import main
        with self.assertRaises(SystemExit) as cm: main(["--version"])
        self.assertEqual(cm.exception.code,0)
if __name__=="__main__": unittest.main()
