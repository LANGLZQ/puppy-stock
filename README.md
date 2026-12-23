# 小狗股票分析（puppy-stock）v1.0.0

> **免责声明：本软件仅供数据分析与学习，不构成投资建议，不承诺任何收益。历史回测基于导入的历史数据与明示假设，不代表未来表现。投资有风险，决策请自行判断。**

自选股、CSV 行情导入、技术指标真计算、K线统计、均线交叉回测、报告导出。

## 功能
- 自选股：代码/名称/分组/标签/备注，增删/按组与关键词筛选，JSON 持久化
- CSV 行情导入：中英文表头（date,open,high,low,close,volume 或 日期,开盘,最高,最低,收盘,成交量），按日期升序去重，OHLC 关系不成立/坏行单独报告不静默吞
- 技术指标（真计算，数据不足为 None/空）：MA5/10/20/60、MACD（12,26,9，柱=2×(DIF-DEA)）、RSI14（Wilder 平滑）、KDJ（9,3,3）、布林带（20,2 总体标准差）、ATR14；全量指标导出 CSV
- K线数据统计：区间涨跌、最高/最低、平均成交量、上涨日占比、日/年化波动率、最大回撤、类夏普（明示未扣无风险利率）；最新指标状态描述性观察（措辞为观察，非买卖建议）
- 均线交叉回测：金叉买/死叉卖全仓进出，**信号收盘产生、次日开盘成交（防未来函数）**，手续费+滑点双边（bps 可调）、每手股数（A股可设 100）、净值曲线导出、胜率/最大回撤/年化、同期买入持有基准对比；假设在结果与报告里明示
- 报告导出 Markdown（含免责声明）；合成示例数据生成（确定性随机游走，明确标注非真实行情）

## 运行
```bash
python puppy_stock.py                 # 图形界面（顶部有免责声明）
python puppy_stock.py --version
python puppy_stock.py demo-data -o demo.csv        # 示例数据试用
python puppy_stock.py watch-add 600519 --name 贵州茅台 --group 白酒
python puppy_stock.py analyze demo.csv --code DEMO
python puppy_stock.py indicators demo.csv -o indicators.csv
python puppy_stock.py backtest demo.csv --fast 5 --slow 20 --lot-size 100 --equity-out equity.csv
python puppy_stock.py report demo.csv --code DEMO -o report.md
python -m unittest discover -s tests -v
```

纯标准库 + tkinter，无广告、无会员、无捆绑弹窗。打包：`pip install pyinstaller && python build.py`。

## 诚实说明
- **只分析、不承诺收益**：界面与报告均有免责声明；指标观察是历史数据描述，不是买卖建议。
- 不内置行情源、不抓取实时行情：数据靠用户导入 CSV，数据质量决定分析质量；复权/分红需用户在数据里处理。
- 回测简化：不计分红、印花税、涨跌停无法成交、停牌；全仓进出不做仓位管理；单一均线策略只是示例，不代表有效。
