# BBNEXDO电眼 · 玩家数据记录

每天 23:59 (Asia/Shanghai) 自动记一行在 `stats/stats_daily.jsonl`:
当天新增玩家/对局/打开次数 + 累计。
说「调取2026年12月23号的数据」就报那一行。

计数存在 MantleDB(游戏代码里写死的 namespace),页面上不显示:
- 打开次数 `bbnexdo-dianyan-visits-3f8a1c`
- 累计玩家 `bbnexdo-dianyan-players1-7b42e9-{0..127}` 的 `players/u-` 条目(一个设备记一次)
- 累计对局 `bbnexdo-dianyan-games1-5d91a7-s{0..255}` 的 `g-` 条目(每开一局记一条)

口径是零点:任务被 GitHub 延迟到次日凌晨跑时,`stats/count_stats.py`
按条目自己的时间戳切分,只数目标日零点前的数据。打开次数没有逐次
时间戳,延迟跑时记空值加运行时总数,不冒充零点数。
