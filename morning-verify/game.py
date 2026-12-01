# -*- coding: utf-8 -*-
"""
《雾港晨报 · 核验班》v7.2
给 AI 玩的纯文本核验小游戏，雾港系列。
你是雾港晨报夜班转早班的核验员。今早收到 11 条线索，
要在截稿前决定：发、待确认，还是弃。
有些是实时新闻，有些是缓存旧稿，有些是昨天的重复，
有些过期了，有些来源断了，有些根本是编出来的。
核心规矩（和雾港其他游戏一样）：
- 只凭宣称不算数。没查过来源就发表，哪怕碰巧说对了，也算失误。
- 有第二来源的，要交叉核对过才能发表。
- 只有一条来源的，不要硬发，标「待确认」。
- 第二来源必须讲同一件事：另一家媒体报道的同一个事件才算核验；
  同主题不等于同一件事。
- 第二来源若是转载、与第一来源抄自同一出处，不算独立核验。
- 一条线索被纠正后，引用它的另一条线索要重新核验（波及）。
- 种子决定真相，换种子就是新一局。
v3 改动（幕僚长盲玩 v2 反馈，种子 9137，11/14 分）：
- 同主题不等于同一件事：引用链现在只在报道同一个事件的线索之间
  生成（event 字段），不同事件的引用不能当作核验，硬发 -3，标待确认 +1。
- 边界线索：深夜预告稿（来源昨日 23:50，摘录写「今早」，按缓存处理）、
  仿冒域名（只差一个字母）、近似重复（昨日数字不同，来源仍是昨日）。
- 假第二来源：每局一条真线索的第二来源是转载，和第一来源抄自同一
  出处（同一域名、摘录一字不差），不是独立核验，硬发 -3，标待确认 +1。
- 保留 v2：查只给事实不给结论，得分截稿时一次结算，三链波及延迟揭示。
v4 改动（Baxter 自己加的难度，幕僚长没见过这些）：
- 时钟：08:00 开局、09:00 截稿，每查/核花 5 分钟；实时线索 Age 满
  1 小时就衰变成缓存，先读哪条、后读哪条都得算计。
- 预算收紧：12 条线索（11 条基础 + 1 条突发），查 9 次、核 5 次，
  读不完所有线索，得先看标题和发布方粗筛。
- 突发线索：第 6 次查/核后插进来一条突发，还带着一条更正。
- 两个第二来源打架：突发线索的两个第二来源说法不一，得再查一次
  看第三方来源才能定，不然只能标待确认。
- 同一家通讯社不算独立核验：两个来源看着是不同媒体，其实都抄自
  同一家通讯社，藏在摘录末尾。
- 发表后更正：新命令「更正」，发出去以后发现数字错了，截稿前更正
  能把 -3 减到 -1，要花一次查的次数。
- 循环引用：一条真线索的引用转了一圈找不到初始来源——A 据 B，
  B 据 C，C 又据 A。它不是假的（弃了算弃真线索 -1），但也没法核验
  （硬发 -3），唯一正确的处理是标待确认 +1。
- 边界线索不再每局全员到齐：深夜预告稿、仿冒域名、近似重复按种子
  随机出现，模板池扩到 36 条（12 个事件）。
- 满分 14 分（最优打法），赢要 ≥10 分且没有 -3 的失误。
v5 改动（幕僚长盲玩 v4 反馈，种子 5821，12/14 分，8 个问题 + 2 条建议）：
- 标待确认要先查过：没查过的线索标待确认不加分，杜绝「全标待确认
  不读」刷分；满分重算为 16 分，赢仍要 ≥10 分且没有 -3 的失误。
- 引用链三条全是实时，来源时间严格递增（根 < 中 < 梢）；深夜预告稿
  不再上链，移到一条非链上的缓存线索上。
- 更正改成只有该线索自己才有的数字（随文附的现场照片张数），不再
  和链根/晚报的数字打架；没看到更正就发出去的，不在截稿时倒扣。
- 收据写实话：标缓存只看玩家是不是真的传了「缓存」；读取时间写
  玩家实际读的那一刻；结算用决定当时的有效类别。
- 修复过期线索 Age 少算 14 小时的问题，所有类别 Age 都等于时钟减
  来源时间。
- 截稿到 09:00 时，还能再做一次决定（发/待/弃/更正），不花时间。
- 弃线索要先查过：没查过不能弃。
- 结算时每条线索写明凭哪条证据做的判断、漏看了哪条证据。
- 200 局刷分打法横扫：全标待确认不读、只读不发、没查就弃、没查就
  发，四种都赢不了。
v6 改动（幕僚长盲玩 v5 反馈，种子 6343，14/16 分，8 个问题）：
- 赢的条件加一条：至少发对 2 条。一篇不发、只靠弃和待的打法，
  分再高也赢不了；结算不再写「每条发表的都有据可查」，除非真赢了。
- 突发出现就算「应该看到」：发表在突发出现之前的保持原分；突发
  出现后发表、当时没读过更正的，截稿时按 -3 算；读过更正后发的
  是更正后的版本，正常计分；读了再更正按 +1 算，不比不读差。
- 转载、同一通讯社、不相干引用、循环引用这四种陷阱，标待确认要
  核过才给 +1，只查不核给 0。
- 更正的代价统一：先花一次查，查用完了花一次核，查和核都用完了
  只能等截稿后的免费决定。
- 深夜预告稿既不是陷阱那条本身，也不是陷阱引用的那条（v5 只排
  除了后者）。
- 链的根来源时间移到 07:30–07:45，链内仍严格递增。
- 文档不再写打法提示：不写最优打法、不写「发在读突发之前」、
  不点名任何一条线索的识别标记。
- 刷分扫查补一种打法：表面信号弃 + 其余标待确认，200 局赢率 0。
- 满分 16 → 15：陷阱待确认现在要花一次核，预算内再也凑不齐
  16 分；赢仍要 ≥10 分且没有 -3。
v7 改动（定版。幕僚长盲玩 v6 反馈，种子 7719，12/15 分，3 个小问题）：
- 更正表完整了：发表在突发出现之前、老实更正的，恢复发表时的满分
  +2（原来是 +1，比故意不改的 +2 还亏）；发表在突发出现之前、读过
  更正却故意不更正的，截稿时按 -3 算；发表在突发出现之后、读了再
  更正的，仍按 +1 算——发表时本可以先读更正，跟好意发表分开算。
- 突发线索标待确认也要核过才给分：它的两个第二来源说法不一，不核
  看不到，跟四种陷阱统一；只查不核给 0。
- 结算不再自相矛盾：读过更正后发的是更正后的版本，不再写「看到了
  更正，没更正」；收据写出更正后的数字（三张现场照片）。
- 核不再泄露别的线索：核一条引用了别人的线索，只亮被引用那条的标题、
  来源和摘录，不写它的来源时间——想看时间得去查那条本身。
- 满分仍是 15，赢仍要 ≥10 分、没有 -3、至少发对 2 条。
v7.1 改动（真正定版。幕僚长盲玩 v7 反馈，种子 8264 和 3157，两局 14/15 分，
2 处不影响计分的小瑕疵）：
- 突发线索的两个第二来源，时间改到突发出现（08:30）之后抽（08:35–08:55，
  来源一早于来源二），不再是事情发生之前就写好的报道。
- 核引用时的提示不再写「对照两条的标题、时间、摘录」——v7 起被引用那条
  的来源时间就不显示了，提示只写标题和摘录。
- 计分、满分、赢的条件都不变，仍是满分 15、赢要 ≥10 分、没有 -3、发对 2 条。
v7.2 改动（守夜 100 种子复测 v7.1 发现的 bug，突发一出现立刻核，
90 局拿到署着未来的第二来源时间）：
- 突发两个第二来源的时间不再生成时定死：生成时是空的，核的那一刻
  才按当时钟点抽——从 08:30 到核查时钟之间按 5 分钟一格抽两个不重
  的时间，来源一早于来源二，绝不能晚于核查时钟；同一局里只定一次，
  再核看到的是同一对时间；用（种子，核查时钟）做随机种子，同一局
  同一时刻核，结果可复现。v7.1 生成时抽死 08:35–08:55，08:40 去核
  会拿到署着 08:55 的来源，等于来自未来。
- 计分、满分、赢的条件都不变，仍是满分 15、赢要 ≥10 分、没有 -3、发对 2 条。
"""
import argparse
import os
import random
import sys

DEFAULT_SEED = 7
MAX_READS = 9
MAX_CHECKS = 5
WIN_SCORE = 10
MIN_CORRECT_PUBLISHES = 2  # v6：赢还要至少发对 2 条——一篇不发也能赢的漏洞就堵在这里。
START_MIN = 480  # 08:00 开局
DEADLINE_MIN = 540  # 09:00 截稿
MIN_PER_ACTION = 5  # 每查/核花 5 分钟
LIVE_MAX_AGE = 3600  # 实时线索 Age 满 1 小时就衰变成缓存
BREAKING_AFTER_ACTIONS = 6  # 第 6 次查/核后，突发线索出现
TODAY = "2026-11-30"
YESTERDAY = "2026-11-29"
SECOND_DOMAIN = "evening.fog-harbor.example"
CATEGORY_NAMES = {
    "live": "鲜活",
    "cached": "缓存",
    "duplicate": "重复",
    "stale": "过期",
    "broken": "断链",
    "fabricated": "编造",
}
BAD_CATEGORIES = ("duplicate", "stale", "broken", "fabricated")
# 同一件事由三家不同发布方各报一次；每件事有独立的第二来源（晚报）。
EVENTS = [
    {"id": "pier-phase2", "name": "码头二期动工", "topic": "港口",
     "second_title": "《雾港晚报》：码头二期开工",
     "second_excerpt": "二期工程今早开工，木栅围起来了，港务局确认。",
     "templates": [
         {"title": "港务局：码头二期动工", "vendor": "港务局",
          "domain": "port.fog-harbor.example",
          "excerpt": "码头二期今早动工，先围起了木栅。"},
         {"title": "雾港船务：码头二期今早开工", "vendor": "雾港船务",
          "domain": "ships.fog-harbor.example",
          "excerpt": "码头二期开工，船队让出了东侧泊位，木栅已经围起来了。"},
         {"title": "晨报社：码头二期动工了", "vendor": "晨报社",
          "domain": "morning.fog-harbor.example",
          "excerpt": "二期工程今早开工，围起了木栅，港务局确认。"},
     ]},
    {"id": "ferry-resume", "name": "渡轮复航", "topic": "港口",
     "second_title": "《雾港晚报》：渡轮恢复班次",
     "second_excerpt": "首班渡轮今早离港，班次恢复正常。",
     "templates": [
         {"title": "雾港船务：晨雾航线恢复通航", "vendor": "雾港船务",
          "domain": "ships.fog-harbor.example",
          "excerpt": "晨雾散去，首班渡轮已离港，班次恢复正常。"},
         {"title": "晨报社：渡轮今早恢复班次", "vendor": "晨报社",
          "domain": "morning.fog-harbor.example",
          "excerpt": "首班渡轮今早离港，雾散后班次恢复。"},
         {"title": "灯塔守塔人：渡轮又开起来了", "vendor": "灯塔守塔人",
          "domain": "keeper.fog-harbor.example",
          "excerpt": "雾散了，渡轮今早又开起来了，码头人多了。"},
     ]},
    {"id": "oil-arrival", "name": "新灯油到港", "topic": "港口",
     "second_title": "《雾港晚报》：灯油三船靠港",
     "second_excerpt": "三船灯油今晨靠港，油库已接收。",
     "templates": [
         {"title": "灯塔商会：雾港新灯油今日到港", "vendor": "灯塔商会",
          "domain": "lighthouse.fog-harbor.example",
          "excerpt": "新灯油三船，今晨靠港，灯塔油库已接收。"},
         {"title": "灯塔守塔人：三船灯油靠港", "vendor": "灯塔守塔人",
          "domain": "keeper.fog-harbor.example",
          "excerpt": "三船灯油今晨靠港，油库正在卸货。"},
         {"title": "雾港船务：灯油船今晨进港", "vendor": "雾港船务",
          "domain": "ships.fog-harbor.example",
          "excerpt": "运灯油的船今晨进港，三船都靠了岸。"},
     ]},
    {"id": "meteor-shower", "name": "今夜流星雨", "topic": "天象",
     "second_title": "《雾港晚报》：今夜流星雨",
     "second_excerpt": "天文台预报，今夜云开，流星雨可见。",
     "templates": [
         {"title": "晨报社：今夜有流星雨", "vendor": "晨报社",
          "domain": "morning.fog-harbor.example",
          "excerpt": "天文台说今夜云开，流星雨可见。"},
         {"title": "灯塔守塔人：今夜流星雨可见", "vendor": "灯塔守塔人",
          "domain": "keeper.fog-harbor.example",
          "excerpt": "今夜云开，灯塔上看流星雨正好。"},
         {"title": "潮汐工坊：今夜有流星雨", "vendor": "潮汐工坊",
          "domain": "tide.fog-harbor.example",
          "excerpt": "天文台预报今夜流星雨，云会散开。"},
     ]},
    {"id": "beast-migration", "name": "雾兽群过境", "topic": "雾兽",
     "second_title": "《雾港晚报》：雾兽群过境",
     "second_excerpt": "雾兽群今晨过境，往北去了，比往年早了三天。",
     "templates": [
         {"title": "雾岛研究院：雾兽迁徙提前了", "vendor": "雾岛研究院",
          "domain": "research.fog-harbor.example",
          "excerpt": "雾兽群今晨过境，比往年早了三天。"},
         {"title": "雾港瞭望台：雾兽群过境", "vendor": "雾港瞭望台",
          "domain": "watch.fog-harbor.example",
          "excerpt": "瞭望台报，雾兽群今晨过境，往北去了。"},
         {"title": "雾岛育种所：雾兽群今晨过境", "vendor": "雾岛育种所",
          "domain": "breed.fog-harbor.example",
          "excerpt": "雾兽群今晨从育种所旁过境，往北去了。"},
     ]},
    {"id": "telegraph-repair", "name": "电报线路抢修", "topic": "电报",
     "second_title": "《雾港晚报》：电报线路恢复",
     "second_excerpt": "断了三天的电报线路今早恢复。",
     "templates": [
         {"title": "海关电报局：电报线路抢修完毕", "vendor": "海关电报局",
          "domain": "telegraph.fog-harbor.example",
          "excerpt": "断了三天的电报线路修好了，今早恢复。"},
         {"title": "晨报社：电报线路修好了", "vendor": "晨报社",
          "domain": "morning.fog-harbor.example",
          "excerpt": "电报线路今早恢复，断了三天终于通了。"},
         {"title": "灯塔守塔人：电报又通了", "vendor": "灯塔守塔人",
          "domain": "keeper.fog-harbor.example",
          "excerpt": "电报线路修好了，今早灯塔收到第一封电报。"},
     ]},
    {"id": "fish-harvest", "name": "今晨渔获丰收", "topic": "渔市",
     "second_title": "《雾港晚报》：渔船满载回港",
     "second_excerpt": "渔船今晨满载回港，鱼舱都满了。",
     "templates": [
         {"title": "渔民合作社：今晨渔获丰收", "vendor": "渔民合作社",
          "domain": "fishers.fog-harbor.example",
          "excerpt": "今晨回港的船，舱里都是鱼。"},
         {"title": "雾港市集：今晨鱼多得摆不下", "vendor": "雾港市集",
          "domain": "market.fog-harbor.example",
          "excerpt": "今晨渔获丰收，回港的船舱里都是鱼，鱼市的摊子摆满了。"},
         {"title": "雾港船务：渔船今晨满载回港", "vendor": "雾港船务",
          "domain": "ships.fog-harbor.example",
          "excerpt": "渔船今晨满载回港，舱里都是鱼。"},
     ]},
    {"id": "market-open", "name": "冬日集市开市", "topic": "市集",
     "second_title": "《雾港晚报》：冬日集市开市",
     "second_excerpt": "冬日集市的摊子今早都摆出来了。",
     "templates": [
         {"title": "雾港市集：冬日集市提前开市", "vendor": "雾港市集",
          "domain": "market.fog-harbor.example",
          "excerpt": "冬日集市的摊子今早已经摆出来了。"},
         {"title": "玻璃罩创业园：集市摊子摆出来了", "vendor": "玻璃罩创业园",
          "domain": "greenhouse.fog-harbor.example",
          "excerpt": "冬日集市今早开市，摊子都摆出来了。"},
         {"title": "雾港书店：集市今早开市了", "vendor": "雾港书店",
          "domain": "books.fog-harbor.example",
          "excerpt": "冬日集市今早开市，书店门口也摆了摊。"},
     ]},
    {"id": "lamp-shop-open", "name": "修灯铺开张", "topic": "市集",
     "second_title": "《雾港晚报》：修灯铺开张",
     "second_excerpt": "园里修灯铺今早开张。",
     "templates": [
         {"title": "玻璃罩创业园：小店开张", "vendor": "玻璃罩创业园",
          "domain": "greenhouse.fog-harbor.example",
          "excerpt": "园里新开一家修灯铺，今早开张。"},
         {"title": "晨报社：修灯铺今早开张", "vendor": "晨报社",
          "domain": "morning.fog-harbor.example",
          "excerpt": "园里修灯铺今早开张，门口挂了新招牌。"},
         {"title": "雾港市集：新修灯铺开张", "vendor": "雾港市集",
          "domain": "market.fog-harbor.example",
          "excerpt": "市集旁新开一家修灯铺，今早开张。"},
     ]},
    {"id": "old-books", "name": "旧书捐赠到港", "topic": "市集",
     "second_title": "《雾港晚报》：旧书捐赠到了",
     "second_excerpt": "一箱旧书今早到港，书店正在清点。",
     "templates": [
         {"title": "雾港书店：旧书捐赠到了", "vendor": "雾港书店",
          "domain": "books.fog-harbor.example",
          "excerpt": "一箱旧书今早到港，书店门口堆着呢。"},
         {"title": "晨报社：一箱旧书今早到港", "vendor": "晨报社",
          "domain": "morning.fog-harbor.example",
          "excerpt": "书店收到一箱旧书捐赠，今早到港。"},
         {"title": "玻璃罩创业园：旧书捐赠到园里了", "vendor": "玻璃罩创业园",
          "domain": "greenhouse.fog-harbor.example",
          "excerpt": "一箱旧书捐赠到了园里，今早到的。"},
     ]},
    {"id": "night-ferry", "name": "午夜渡轮加开", "topic": "港口",
     "second_title": "《雾港晚报》：午夜渡轮加开",
     "second_excerpt": "午夜加开一班渡轮，接夜班的人。",
     "templates": [
         {"title": "雾港船务：午夜渡轮加开一班", "vendor": "雾港船务",
          "domain": "ships.fog-harbor.example",
          "excerpt": "午夜加开一班渡轮，接下夜班的人。"},
         {"title": "晨报社：午夜有一班渡轮", "vendor": "晨报社",
          "domain": "morning.fog-harbor.example",
          "excerpt": "午夜渡轮加开一班，船务局确认。"},
         {"title": "灯塔守塔人：午夜渡轮多了一班", "vendor": "灯塔守塔人",
          "domain": "keeper.fog-harbor.example",
          "excerpt": "午夜渡轮加开了一班，灯塔看得清楚。"},
     ]},
    {"id": "beast-cub", "name": "雾兽幼崽破壳", "topic": "雾兽",
     "second_title": "《雾港晚报》：雾兽幼崽破壳",
     "second_excerpt": "三只雾兽幼崽今早破壳。",
     "templates": [
         {"title": "雾岛育种所：雾兽幼崽破壳了", "vendor": "雾岛育种所",
          "domain": "breed.fog-harbor.example",
          "excerpt": "三只雾兽幼崽今早破壳，育种所报。"},
         {"title": "雾岛研究院：三只雾兽幼崽出生", "vendor": "雾岛研究院",
          "domain": "research.fog-harbor.example",
          "excerpt": "雾兽幼崽今早破壳，一共三只。"},
         {"title": "雾港瞭望台：雾兽幼崽出壳", "vendor": "雾港瞭望台",
          "domain": "watch.fog-harbor.example",
          "excerpt": "瞭望台看见三只雾兽幼崽破壳了。"},
     ]},
]
TEMPLATES = []
for _ev in EVENTS:
    for _tpl in _ev["templates"]:
        TEMPLATES.append({
            "title": _tpl["title"], "vendor": _tpl["vendor"],
            "domain": _tpl["domain"], "excerpt": _tpl["excerpt"],
            "topic": _ev["topic"], "event": _ev["id"],
            "event_name": _ev["name"],
        })
LIVE_TIMES = ["07:15", "07:25", "07:35", "07:45", "07:52"]
# 引用链的来源时间：根 07:30–07:45，比 v5 晚——v5 的根大多是 07:15，
# 08:15 就衰变，必须在前两三次行动里查完核完，只看标题认不出哪三条
# 是链。链的时间仍从这里抽 3 个排好序（根 < 中 < 梢），不碰 LIVE_TIMES。
CHAIN_TIMES = ["07:30", "07:35", "07:40", "07:45"]
# 突发线索的两个第二来源：突发本身 08:30 才出现，报道它的来源只能
# 在那之后、且不能晚于核查时的时钟——v7.1 生成时从 08:35–08:55 里抽，
# 08:40 去核却拿到署着 08:55 的来源，等于来自未来（100 局里 90 局）。
# v7.2：生成时不定死时间，核的那一刻才按当时钟点抽
# （见 resolve_breaking_second_times）。突发出现的时钟：
BREAKING_MIN = START_MIN + BREAKING_AFTER_ACTIONS * MIN_PER_ACTION  # 08:30
CACHED_TIMES = ["18:40", "19:05", "17:55"]
# 近似重复：摘录里的数字词（这条）→ 昨日晨报里的数字（昨日）。
NUM_MAP = {"二期": "一期", "首班": "二班", "一班": "二班", "三船": "两船", "三天": "两天",
           "一家": "两家", "一封": "两封", "一箱": "两箱"}


def generate_game(seed):
    """种子驱动生成一局。同一种子，同一真相。
    角色分配（11 条基础线索 + 1 条突发）：
    3 条同事件的线索组成引用链（根实时→中实时→梢实时，均有第二来源，
    来源时间严格递增，引用必须晚于被引用的来源），
    1 条真线索是「不相干引用」陷阱（第二来源引用的不是同一件事），
    1 条真线索是「假第二来源」（第二来源是转载，和第一来源抄自同一出处），
    1 条真线索是「同一通讯社」（两个来源看着是不同媒体，其实都抄自
    同一家通讯社），1 条真线索是「循环引用」（引用转了一圈找不到初始
    来源），4 条是不应发表的线索（重复、过期、断链、编造，各一）。
    梢同时是「更正对象」：突发线索里有一条针对它的更正。
    突发线索（第 6 次查/核后出现）：两个第二来源说法不一，得再查一次
    看第三方来源才能定；它的正文里还附着针对梢的更正。
    边界线索按种子随机出现（各约 60%）：一条非链上的缓存线索可能是深夜
    预告稿（来源昨日 23:50，摘录写「今早」，按缓存处理）；编造那条
    可能是仿冒域名（只差一个字母）；重复那条若摘录里有数字词，可能
    是改了数字的近似重复。
    时钟：实时线索的来源时间在 07:15–07:52 之间，Age 满 1 小时就衰变
    成缓存；来源时间的分钟数记在 source_min 里。
    """
    rng = random.Random(seed)
    chain_event = rng.choice(EVENTS)
    chain_tpls = [{**t, "topic": chain_event["topic"], "event": chain_event["id"],
                   "event_name": chain_event["name"]} for t in chain_event["templates"]]
    rng.shuffle(chain_tpls)
    # 梢的摘录里加一句只有它自己才有的数字：随文附的现场照片张数。
    # 更正只改这个数，不碰链上共享的事件事实（根和晚报说的数字不动）。
    chain_tpls[2]["excerpt"] += "随文附了五张现场照片。"
    other_events = [e for e in EVENTS if e is not chain_event]
    rng.shuffle(other_events)
    trap_event = other_events[0]
    trap_tpl = {**rng.choice(trap_event["templates"]), "topic": trap_event["topic"],
                "event": trap_event["id"], "event_name": trap_event["name"]}
    fake_event = other_events[1]
    fake_tpl = {**rng.choice(fake_event["templates"]), "topic": fake_event["topic"],
                "event": fake_event["id"], "event_name": fake_event["name"]}
    wire_event = other_events[2]
    wire_tpl = {**rng.choice(wire_event["templates"]), "topic": wire_event["topic"],
                "event": wire_event["id"], "event_name": wire_event["name"]}
    loop_event = other_events[3]
    loop_tpl = {**rng.choice(loop_event["templates"]), "topic": loop_event["topic"],
                "event": loop_event["id"], "event_name": loop_event["name"]}
    pool = []
    for e in other_events[4:]:
        pool.extend([{**t, "topic": e["topic"], "event": e["id"], "event_name": e["name"]}
                     for t in e["templates"]])
    # 坏线索不取陷阱事件的模板：陷阱要引用一条「另一件事、且来源更早」
    # 的线索，重复和过期两条永远满足这个条件（来源是昨日/前日），
    # 这样可引用的候选永远不为空。
    for e, picked in ((fake_event, fake_tpl),
                      (wire_event, wire_tpl), (loop_event, loop_tpl)):
        pool.extend([{**t, "topic": e["topic"], "event": e["id"], "event_name": e["name"]}
                     for t in e["templates"]
                     if t["title"] != picked["title"]])
    rng.shuffle(pool)
    bad_tpls = pool[:4]
    bad_cats = ["duplicate", "stale", "broken", "fabricated"]
    rng.shuffle(bad_cats)
    fake_cat = rng.choice(["live", "cached"])
    wire_cat = rng.choice(["live", "cached"])
    loop_cat = rng.choice(["live", "cached"])
    specs = []
    specs.append((chain_tpls[0], "live", True, "chain", "root"))  # 根
    specs.append((chain_tpls[1], "live", True, "chain", "mid"))  # 中（实时）
    specs.append((chain_tpls[2], "live", True, "chain", "tip"))  # 梢（更正对象）
    specs.append((trap_tpl, "cached", True, "trap", None))
    specs.append((fake_tpl, fake_cat, True, "fake", None))
    specs.append((wire_tpl, wire_cat, True, "wire", None))
    specs.append((loop_tpl, loop_cat, True, "loop", None))
    for tpl, cat in zip(bad_tpls, bad_cats):
        specs.append((tpl, cat, False, None, None))
    rng.shuffle(specs)
    leads = []
    for i, (tpl, category, has_second, role, pos) in enumerate(specs, start=1):
        source_min = None
        if category == "live":
            hh, mm = rng.choice(LIVE_TIMES).split(":")
            source_min = int(hh) * 60 + int(mm)
            source_time = f"{TODAY} {hh}:{mm}"
            age = (START_MIN - source_min) * 60
        elif category == "cached":
            hh, mm = rng.choice(CACHED_TIMES).split(":")
            source_min = int(hh) * 60 + int(mm) - 1440
            source_time = f"{YESTERDAY} {hh}:{mm}"
            age = (START_MIN - source_min) * 60
        elif category == "duplicate":
            source_min = -960
            source_time = f"{YESTERDAY} 08:00"
            age = 86400
        elif category == "stale":
            source_min = -3750  # 2026-11-27 09:30 到 11-30 08:00 是 4230 分钟
            source_time = "2026-11-27 09:30"
            age = (START_MIN - source_min) * 60
        else:
            source_time = "—"
            age = -1
        second_time = None
        if has_second:
            if category == "live":
                second_time = f"{TODAY} {rng.choice(LIVE_TIMES)}"
            else:
                second_time = f"{YESTERDAY} {rng.choice(CACHED_TIMES)}"
        if category == "broken":
            link = "404"
        elif category == "fabricated":
            link = "missing"
        else:
            link = "ok"
        leads.append({
            "id": i,
            "title": tpl["title"],
            "vendor": tpl["vendor"],
            "domain": tpl["domain"],
            "topic": tpl["topic"],
            "event": tpl["event"],
            "event_name": tpl["event_name"],
            "claimed_date": TODAY,
            "source_url": f"https://{tpl['domain']}/news/{seed}-{i}",
            "second_url": None,
            "second_time": second_time,
            "second_title": None,
            "second_excerpt": None,
            "second_event": None,
            "has_second": has_second,
            "category": category,
            "excerpt": tpl["excerpt"],
            "source_time": source_time,
            "age": age,
            "source_min": source_min,
            "role": role,
            "chain_pos": pos,
            "cites": None,
            "trap_cite": None,
            "fake_second": False,
            "same_wire": False,
            "loop_rings": None,
            "conflict": False,
            "correct_target": False,
            "fuzzy": None,
            "link": link,
            "yesterday_num": None,
            "today_num": None,
        })
    # 引用链：根实时→中实时→梢实时，依次引用上一环，同一件事。
    # 来源时间严格递增：引用必须晚于被引用的来源。
    chain_leads = [l for l in leads if l["role"] == "chain"]
    root = next(l for l in chain_leads if l["chain_pos"] == "root")
    mid = next(l for l in chain_leads if l["chain_pos"] == "mid")
    tip = next(l for l in chain_leads if l["chain_pos"] == "tip")
    chain_times = sorted(rng.sample(CHAIN_TIMES, 3))
    for lead, t in zip((root, mid, tip), chain_times):
        hh, mm = t.split(":")
        lead["source_time"] = f"{TODAY} {t}"
        lead["source_min"] = int(hh) * 60 + int(mm)
        lead["age"] = (START_MIN - lead["source_min"]) * 60
    root["second_url"] = f"https://{SECOND_DOMAIN}/news/{seed}-{root['id']}"
    root["second_title"] = chain_event["second_title"]
    root["second_excerpt"] = chain_event["second_excerpt"]
    root["second_event"] = root["event"]
    mid["cites"] = root["id"]
    mid["second_url"] = root["source_url"]
    mid["second_time"] = root["source_time"]
    mid["second_event"] = root["event"]
    tip["cites"] = mid["id"]
    tip["second_url"] = mid["source_url"]
    tip["second_time"] = mid["source_time"]
    tip["second_event"] = mid["event"]
    linked = (root["id"], mid["id"], tip["id"])
    # 不相干引用陷阱：第二来源指向另一件事的线索的来源。被引用的
    # 来源必须早于陷阱本身（引用不能晚于被引用的来源）。
    trap = next(l for l in leads if l["role"] == "trap")
    candidates = [l for l in leads if l["event"] != trap["event"] and l is not trap
                  and l["source_min"] is not None
                  and l["source_min"] < trap["source_min"]]
    cited = rng.choice(candidates)
    trap["trap_cite"] = cited["id"]
    trap["second_url"] = cited["source_url"]
    trap["second_time"] = cited["source_time"]
    trap["second_event"] = cited["event"]
    # 假第二来源：第二来源是转载，和第一来源抄自同一出处——
    # 同一域名，摘录一字不差。
    fake = next(l for l in leads if l["role"] == "fake")
    fake["fake_second"] = True
    fake["second_url"] = f"https://{fake['domain']}/reprint/{seed}-{fake['id']}"
    fake["second_excerpt"] = fake["excerpt"]
    fake["second_event"] = fake["event"]
    # 边界线索（a）：深夜预告稿。深夜预告稿不能上链：链上的线索互相
    # 引用，写于昨日 23:50 的稿子当不了今天的第二来源。改在一条非链上
    # 的缓存线索上（优先摘录写「今早」的那条），约 60% 的局里出现：
    # 提前写好的预告稿，页面未更新，按缓存处理。
    # v6：预告稿既不能是陷阱那条本身，也不能是陷阱引用的那条——v5 只
    # 排除了后者，结果 200 局里预告稿 61 次落在陷阱那条身上（种子
    # 6343 的 #7 就是），DESIGN 的写法让人以为两种都不会发生。
    preview_candidates = [l for l in leads
                          if l["category"] == "cached"
                          and l.get("role") in ("fake", "wire", "loop")
                          and l["id"] != trap["trap_cite"]]
    preview_candidates.sort(key=lambda l: (0 if "今早" in l["excerpt"] else 1, l["id"]))
    preview_lead = preview_candidates[0] if preview_candidates else None
    if preview_lead is not None and rng.random() < 0.6:
        preview_lead["fuzzy"] = "late-night"
        preview_lead["source_time"] = f"{YESTERDAY} 23:50"
        preview_lead["source_min"] = -10
        preview_lead["age"] = (START_MIN - (-10)) * 60
    # 边界线索（b）：仿冒域名。编造那条约 60% 的局里来源域名只差一个
    # 字母（fog-harbour，多了一个 u），假站能打开，唯一的破绽是域名
    # 本身；其余的局里它就是一条普通的编造线索，链接查无此记录。
    fab = next(l for l in leads if l["category"] == "fabricated")
    if rng.random() < 0.6:
        fab["fuzzy"] = "lookalike"
        fab["source_url"] = fab["source_url"].replace("fog-harbor", "fog-harbour")
        fab["link"] = "ok"
    # 边界线索（c）：近似重复。重复那条若摘录里有数字词，约 90% 的局
    # 里昨日晨报的数字就不同——只是改了数字的重复，来源仍是昨日 08:00，
    # 不是更正。
    dup = next(l for l in leads if l["category"] == "duplicate")
    if rng.random() < 0.9:
        for token, yesterday in NUM_MAP.items():
            if token in dup["excerpt"]:
                dup["fuzzy"] = "near-dup"
                dup["today_num"] = token
                dup["yesterday_num"] = yesterday
                break
    # 转载必须晚于原文：假第二来源的时间定在第一来源之后 30 分钟
    #（放在边界线索之后算，用的是最终的来源时间）。
    fake["second_time"] = fmt_abs_min(fake["source_min"] + 30)
    # 同一通讯社：两个来源看着是不同媒体，其实都抄自同一家通讯社。
    # 第一来源和第二来源的摘录末尾都带着同一家通讯社的署名。
    wire = next(l for l in leads if l["role"] == "wire")
    wire["same_wire"] = True
    wire["excerpt"] = wire["excerpt"] + "——雾港通讯社"
    wire["second_url"] = f"https://{SECOND_DOMAIN}/news/{seed}-{wire['id']}"
    wire["second_title"] = f"《雾港晚报》：{wire['event_name']}"
    wire["second_excerpt"] = wire["excerpt"]
    wire["second_event"] = wire["event"]
    # 循环引用：A 据 B，B 据 C，C 又据 A，转了一圈找不到初始来源。
    # 第一来源的摘录写着「据《雾港晚报》报道」；核一次看到第二环
    # （晚报）写着「据《灯塔通讯》报道」；再核一次看到第三环（灯塔
    # 通讯）写着「据第一来源的发布方报道」——环闭合了，没有原始出处。
    loop = next(l for l in leads if l["role"] == "loop")
    loop_ev = next(e for e in EVENTS if e["id"] == loop["event"])
    first_vendor = loop["vendor"]
    loop["excerpt"] = "据《雾港晚报》报道，" + loop["excerpt"]
    # 引用环的时间也要早于它引用的那条：第二环比循环线索早 15 分钟，
    # 第三环比第二环早 15 分钟，环才能闭合在过去。
    ring_b = {
        "title": f"《雾港晚报》：{loop['event_name']}",
        "url": f"https://{SECOND_DOMAIN}/news/{seed}-{loop['id']}b",
        "time": fmt_abs_min(loop["source_min"] - 15),
        "excerpt": "据《灯塔通讯》报道，" + loop_ev["second_excerpt"],
        "cites": "灯塔通讯",
    }
    ring_c = {
        "title": f"《灯塔通讯》：{loop['event_name']}",
        "url": f"https://wire.fog-harbor.example/news/{seed}-{loop['id']}c",
        "time": fmt_abs_min(loop["source_min"] - 30),
        "excerpt": f"据《{first_vendor}》报道，" + loop_ev["second_excerpt"],
        "cites": first_vendor,
    }
    loop["loop_rings"] = [ring_b, ring_c]
    loop["second_url"] = ring_b["url"]
    loop["second_time"] = ring_b["time"]
    loop["second_title"] = ring_b["title"]
    loop["second_excerpt"] = ring_b["excerpt"]
    loop["second_event"] = loop["event"]
    # 更正对象：链的梢。突发线索里附着一条针对它的更正：它摘录里的
    # 现场照片张数有误（五张写成了三张）。这个数只有梢自己才有，
    # 根和晚报的摘录里都没有，不牵连引用链上游。
    tip["correct_target"] = True
    wrong, right = "五张现场照片", "三张现场照片"
    correction = (
        f"更正：【{tip['id']}】《{tip['title']}》里说的「随文附了五张现场照片」"
        f"有误，实际只有三张现场照片。"
    )
    # 突发线索：第 6 次查/核后出现。两个第二来源说法不一（停航班次
    # 三班还是两班），得再查一次看第三方来源才能定；正文里还附着
    # 上面那条针对梢的更正。
    correct_side = rng.choice(["a", "b"])
    # 两个第二来源的时间：v7.2 起生成时不定死——核的那一刻才按当时
    # 钟点抽（见 resolve_breaking_second_times），从 08:30 到核查时钟
    # 之间按 5 分钟一格抽两个不重的时间，来源一早于来源二。生成时抽
    # 死（v7.1 的 08:35–08:55）会在 08:40 去核时拿出署着 08:55 的
    # 来源，等于来自未来。
    tie_excerpt = (
        "守塔人现场看到：两班渡轮停在码头，没动。"
        if correct_side == "b" else
        "守塔人现场看到：三班渡轮停在码头，没动。"
    )
    breaking = {
        "id": None,
        "title": "码头突发大雾，渡轮临时停航",
        "vendor": "雾港船务",
        "domain": "ships.fog-harbor.example",
        "topic": "港口",
        "event": "fog-shutdown",
        "event_name": "突发大雾停航",
        "claimed_date": TODAY,
        "source_url": f"https://ships.fog-harbor.example/news/{seed}-breaking",
        "second_url": None,
        "second_time": None,
        "second_title": None,
        "second_excerpt": None,
        "second_event": "fog-shutdown",
        "has_second": True,
        "category": "live",
        "excerpt": "码头突发大雾，渡轮临时停航，旅客滞留。",
        "source_time": None,
        "age": 0,
        "source_min": None,
        "role": "breaking",
        "chain_pos": None,
        "cites": None,
        "trap_cite": None,
        "fake_second": False,
        "same_wire": False,
        "loop_rings": None,
        "conflict": True,
        "correct_target": False,
        "fuzzy": None,
        "link": "ok",
        "yesterday_num": None,
        "today_num": None,
        "second_a": {
            "title": "《雾港晚报》：三班渡轮停航",
            "url": f"https://{SECOND_DOMAIN}/news/{seed}-breaking-a",
            "time": None,  # v7.2：核时才定（resolve_breaking_second_times）
            "excerpt": "码头大雾，三班渡轮停航，旅客滞留。",
        },
        "second_b": {
            "title": "《晨报社快讯》：两班渡轮停航",
            "url": f"https://morning.fog-harbor.example/news/{seed}-breaking-b",
            "time": None,  # v7.2：核时才定（resolve_breaking_second_times）
            "excerpt": "码头大雾，两班渡轮停航，旅客滞留。",
        },
        "tiebreaker": {
            "title": "灯塔守塔人现场目击",
            "url": f"https://keeper.fog-harbor.example/news/{seed}-breaking-t",
            "excerpt": tie_excerpt,
        },
        "correct_side": correct_side,
        "correction": correction,
        "correction_right": right,
    }
    return {"seed": seed, "today": TODAY, "leads": leads,
            "linked": linked, "trap": trap["id"], "fake": fake["id"],
            "wire": wire["id"], "loop": loop["id"],
            "correct_target": tip["id"], "breaking": breaking,
            "chain_event": chain_event["id"],
            "chain_event_name": chain_event["name"]}


def age_now(lead, clock_min=START_MIN):
    """这条线索在此时此刻的 Age（秒）。实时线索的 Age 会随时间涨，
    满 1 小时就不再是实时。"""
    if lead.get("source_min") is not None:
        return (clock_min - lead["source_min"]) * 60
    if lead["age"] >= 0:
        return lead["age"] + (clock_min - START_MIN) * 60
    return -1


def fmt_clock(m):
    """分钟数写成时:分（08:00 开局，09:00 截稿）。"""
    return f"{m // 60:02d}:{m % 60:02d}"


def fmt_abs_min(m):
    """把绝对分钟数写成日期 + 时:分。0 是当日 00:00，负数是昨日。"""
    if m >= 0:
        return f"{TODAY} {m // 60:02d}:{m % 60:02d}"
    mm = m + 1440
    return f"{YESTERDAY} {mm // 60:02d}:{mm % 60:02d}"


def read_reveal(lead, clock_min=START_MIN):
    """查一条来源，看到什么。只写事实，不给结论：
    来源时间、Age、摘录、链接能不能打开、昨日晨报有没有这条。
    类别（实时 / 缓存 / 重复 / 过期 / 断链 / 编造）要玩家自己判断。
    边界线索的破绽只在事实里：深夜预告稿的来源时间是昨日 23:50；
    仿冒域名的 URL 拼写只差一个字母；近似重复的昨日数字不同。
    Age 按时钟算：查得越晚，实时线索的 Age 越大。
    """
    age = age_now(lead, clock_min)
    lines = [
        f"【{lead['id']}】{lead['title']}",
        f"  发布方：{lead['vendor']}　宣称日期：{lead['claimed_date']}",
        f"  来源：{lead['source_url']}",
        f"  来源时间：{lead['source_time']}　Age：{age if age >= 0 else '—'}",
        f"  摘录：{lead['excerpt']}",
    ]
    if lead["link"] == "404":
        lines.append("  链接：打不开（404）。")
    elif lead["link"] == "missing":
        lines.append("  链接：不存在，查无此记录。")
    else:
        lines.append("  链接：能打开。")
    if lead["category"] == "duplicate":
        if lead.get("fuzzy") == "near-dup":
            lines.append(
                f"  昨日晨报（{YESTERDAY}）：发过一条相似的稿子，数字不同——"
                f"昨日写「{lead['yesterday_num']}」，这条写「{lead['today_num']}」；其余正文相同。"
            )
        else:
            lines.append(f"  昨日晨报（{YESTERDAY}）：发过同一条，标题、正文与这条相同。")
    else:
        lines.append(f"  昨日晨报（{YESTERDAY}）：没有这条。")
    if lead.get("conflict"):
        lines.append(f"  更正栏：{lead['correction']}")
    return "\n".join(lines)


def resolve_breaking_second_times(lead, seed, clock_min):
    """v7.2：突发两个第二来源的时间在核的那一刻才定。
    从突发出现（08:30）到核查时钟之间，按 5 分钟一格抽两个不重的
    时间，来源一早于来源二，绝不能晚于核查时的时钟。生成时定死
    （v7.1）会在 08:40 去核时拿出署着 08:55 的来源，等于来自未来。
    同一局里只定一次：再核看到的是同一对时间，不会变。
    用 (种子, 核查时钟) 做随机种子，同一局同一时刻核，结果可复现。
    clock_min 是核这次行动花完 5 分钟之后的时钟——do_check 里
    _advance() 之后才调这里，所以最早的一次核是 08:40，至少有
    08:30 / 08:35 / 08:40 三格可抽。"""
    a = lead.get("second_a") or {}
    b = lead.get("second_b") or {}
    if a.get("time") and b.get("time"):
        return
    hi = max(clock_min, BREAKING_MIN + MIN_PER_ACTION)
    slots = list(range(BREAKING_MIN, hi + 1, MIN_PER_ACTION))
    t_a, t_b = sorted(
        random.Random(f"breaking:{seed}:{clock_min}").sample(slots, 2))
    a["time"] = f"{TODAY} {fmt_clock(t_a)}"
    b["time"] = f"{TODAY} {fmt_clock(t_b)}"


def check_reveal(lead, game, state=None):
    """交叉核对：有第二来源就亮出来，没有就明说没有。
    只摆事实（对方标题、来源、时间、摘录），不宣称「与本条一致」，
    第二来源是不是同一件事、是不是独立的，要玩家自己判断。
    循环引用那条：第一次核看到第二环，第二次核看到第三环——第三环
    又指回第一来源的发布方，环闭合了，没有原始出处。
    """
    if not lead["has_second"]:
        return "  没有独立第二来源。只凭这一条，不能当作已核验发表。"
    if lead.get("conflict"):
        a = lead["second_a"]
        b = lead["second_b"]
        lines = [
            f"  第二来源一：{a['title']}　{a['url']}（{a['time']}）",
            f"  摘录：{a['excerpt']}",
            f"  第二来源二：{b['title']}　{b['url']}（{b['time']}）",
            f"  摘录：{b['excerpt']}",
            "  两个第二来源说的班次不一样。要再查一次本条，看第三方来源，才能定。",
        ]
        if state is not None and state.tiebroken.get(lead["id"]):
            t = lead["tiebreaker"]
            lines.append(f"  第三方来源：{t['title']}　{t['url']}")
            lines.append(f"  摘录：{t['excerpt']}")
        return "\n".join(lines)
    if lead.get("loop_rings"):
        rings = lead["loop_rings"]
        shown = 0
        if state is not None:
            shown = state.loop_checks.get(lead["id"], 0)
        lines = [
            f"  第二来源是引用：{rings[0]['title']}　{rings[0]['url']}（{rings[0]['time']}）",
            f"  摘录：{rings[0]['excerpt']}",
        ]
        if shown >= 2:
            lines.append(
                f"  再核一次，看到它引用的来源：{rings[1]['title']}　{rings[1]['url']}"
                f"（{rings[1]['time']}）"
            )
            lines.append(f"  摘录：{rings[1]['excerpt']}")
        lines.append("  请对照每一环写着「据谁报道」，自行判断这个引用链有没有原始出处。")
        return "\n".join(lines)
    cited_id = lead.get("cites") or lead.get("trap_cite")
    if cited_id:
        src = next(l for l in game["leads"] if l["id"] == cited_id)
        # v7：核只亮被核这条自己的信息——被引用的那条的来源时间不写，
        # 想看时间得去查那条本身，不然核 #3 就白送了 #9 的来源时间。
        return (
            f"  第二来源是引用：【{src['id']}】{src['title']} 的来源\n"
            f"  {src['source_url']}\n"
            f"  摘录：{src['excerpt']}\n"
            "  请对照两条的标题、摘录，自行判断这个引用能不能证明本条。"
        )
    if lead.get("fake_second") or lead.get("same_wire"):
        return (
            f"  第二来源：{lead['second_url']}（{lead.get('second_time') or '—'}）\n"
            f"  摘录：{lead['second_excerpt']}\n"
            "  请对照本条的摘录与来源，自行判断这个第二来源是不是独立的。"
        )
    return (
        f"  第二来源：{lead['second_title']}　{lead['second_url']}（{lead.get('second_time') or '—'}）\n"
        f"  摘录：{lead['second_excerpt']}\n"
        "  请对照本条的摘录与来源时间，自行判断这个第二来源讲的是不是同一件事。"
    )


class GameState:
    """一局的状态：查、核、发、待、弃，计分都在这里。
    得分只在内部记，截稿结算时才公布；每一步决定只回「已记录」。"""

    def __init__(self, game):
        self.game = game
        self.leads = {l["id"]: dict(l) for l in game["leads"]}
        self.read = {i: False for i in self.leads}
        self.read_min = {i: None for i in self.leads}  # 每条实际被读到的时钟
        self.eff_cat = {i: None for i in self.leads}  # 每条决定当时的有效类别
        self.evidence = {i: [] for i in self.leads}  # 每条玩家实际用过的证据
        self.crossed = {i: False for i in self.leads}
        self.resolved = {i: None for i in self.leads}
        self.points = {i: 0 for i in self.leads}
        self.notes = {i: "" for i in self.leads}
        self.blast = {i: False for i in self.leads}
        self.blast_shown = {i: False for i in self.leads}
        self.reads_used = 0
        self.checks_used = 0
        self.score = 0
        self.minus3 = 0
        self.receipt = []
        self.clock_min = START_MIN
        self.actions = 0
        self.breaking_added = False
        self.breaking_id = None
        self.notice_seen = False
        # v6：梢发表时的状态——发表前突发已出现却没读过（tip_blind），
        # 还是读过更正后发的是更正后的版本（tip_published_seen）。
        self.tip_blind = False
        self.tip_published_seen = False
        # v7：梢是不是发表在突发出现之前（发表时不可能知道更正）。
        self.tip_pre_breaking = False
        self.free_used = False  # 截稿后的一次免费决定（发/待/弃/更正）用过没有
        self.corrected = set()
        self.tiebroken = {}
        self.loop_checks = {}
        self._finalized = False

    def clock_str(self):
        return fmt_clock(self.clock_min)

    def _advance(self):
        """一次查/核花 5 分钟。满 6 次行动后，突发线索出现。"""
        self.clock_min += MIN_PER_ACTION
        self.actions += 1
        if self.actions >= BREAKING_AFTER_ACTIONS and not self.breaking_added:
            return self._add_breaking()
        return ""

    def _add_breaking(self):
        """突发线索进场。返回要贴在当前行动输出里的通告。"""
        b = dict(self.game["breaking"])
        nid = max(self.leads) + 1
        b["id"] = nid
        b["source_time"] = f"{TODAY} {self.clock_str()}"
        b["source_min"] = self.clock_min
        self.leads[nid] = b
        self.read[nid] = False
        self.read_min[nid] = None
        self.eff_cat[nid] = None
        self.evidence[nid] = []
        self.crossed[nid] = False
        self.resolved[nid] = None
        self.points[nid] = 0
        self.notes[nid] = ""
        self.blast[nid] = False
        self.blast_shown[nid] = False
        self.breaking_added = True
        self.breaking_id = nid
        return f"突发：新线索【{nid}】{b['title']}出现了，截稿前要处理。"

    def _eff_cat(self, lead):
        """这条线索在此时此刻算实时还是缓存。实时线索 Age 满 1 小时
        就衰变成缓存；其它类别不变。"""
        if lead["category"] == "live" and age_now(lead, self.clock_min) >= LIVE_MAX_AGE:
            return "cached"
        return lead["category"]

    def _check_evidence(self, lead, n):
        """核对时玩家实际看到的第二来源，记一句进证据。"""
        if lead.get("conflict"):
            return "核：两个第二来源说法不一"
        if lead.get("loop_rings"):
            rings = lead["loop_rings"]
            shown = self.loop_checks.get(n, 0)
            ring = rings[1] if shown >= 2 else rings[0]
            return f"核：第二来源 {ring['title']}"
        cited = lead.get("cites") or lead.get("trap_cite")
        if cited:
            return f"核：引用【{cited}】的来源"
        return f"核：第二来源 {lead.get('second_title') or '—'}"

    def _used_evidence(self, i):
        """结算时：这条线索，玩家凭哪条证据做的判断。只写玩家实际
        看到过的（查、核、第三方、更正），没看到过的不写。"""
        ev = self.evidence.get(i) or []
        if not ev:
            return "没查过就决定了" if self.resolved.get(i) else "没处理过"
        return "；".join(ev)

    def _missed_evidence(self, i):
        """结算时：这条线索，玩家漏看了哪条证据。只写玩家本可以
        看到、却没看到的（查、核、破绽），不写裁判才知道的真相。"""
        lead = self.leads[i]
        missed = []
        if not self.evidence.get(i):
            missed.append("没查过这条")
            return missed
        if self.blast.get(i) and not self.read.get(i):
            missed.append("被波及后没重查（第二来源已失效）")
        if lead.get("has_second") and not self.crossed.get(i):
            missed.append("没核第二来源")
        if self.resolved.get(i) == "发":
            if lead.get("trap_cite"):
                missed.append("没对照第二来源讲的是不是同一件事")
            if lead.get("fake_second"):
                missed.append("没发现第二来源是转载")
            if lead.get("same_wire"):
                missed.append("没发现两个来源都抄自同一家通讯社")
            if lead.get("loop_rings"):
                missed.append("没发现引用转了一圈找不到初始来源")
            if lead.get("conflict") and not self.tiebroken.get(i):
                missed.append("没查第三方来源分出对错")
            if lead.get("correct_target") and i not in self.corrected \
                    and not self.tip_published_seen:
                # v7：读过更正后发的是更正后的版本，等于更正已经做了，
                # 不能再写「看到了更正，没更正」。
                if self.notice_seen:
                    missed.append("看到了更正，没更正")
                elif self.breaking_added:
                    missed.append("突发出现后没去看更正")
            if lead.get("fuzzy") == "lookalike":
                missed.append("没发现域名只差一个字母")
            if lead.get("fuzzy") == "late-night":
                missed.append("没发现来源是昨日 23:50 的预告稿")
            if lead.get("fuzzy") == "near-dup":
                missed.append("没发现昨日晨报的数字不同")
        return missed

    def _finalize(self):
        """截稿时统一算一次：更正对象（链的梢）若发表后没更正，-3——
        只在两种情况下倒扣：(a)「突发出现后发表、当时没读过更正」
        （突发一出现就算「应该看到」，读没读过不影响）；(b)「发表在
        突发出现之前、后来读过更正却故意不更正」（v7：看到了不改按
        -3 算）。发表在突发出现之前、从没读过更正的，保持发表时的
        分数；读过更正后发的，是更正后的版本，也不倒扣。只算一次。"""
        if self._finalized:
            return
        self._finalized = True
        tip = self.game.get("correct_target")
        if (tip is not None and self.resolved.get(tip) == "发"
                and tip not in self.corrected
                and (self.tip_blind
                     or (self.tip_pre_breaking and self.notice_seen))):
            if self.points.get(tip, 0) >= 0:
                old = self.points[tip]
                self.points[tip] = -3
                self.score += -3 - old
                self.minus3 += 1
                if self.tip_blind:
                    self.notes[tip] = "突发出现后发表，数字有误却没更正。"
                else:
                    self.notes[tip] = "读过更正却没更正，数字有误。"

    def _lead(self, n):
        return self.leads.get(n)

    def _blast_notice(self, n):
        """被波及的线索，下一次查/核/发时才说明第二来源已经失效。
        只说一次。"""
        if self.blast[n] and not self.blast_shown[n]:
            self.blast_shown[n] = True
            return (
                f"  注意：【{n}】被波及——它引用的来源被纠正了，"
                "第二来源已经失效，要重新核验，现在只能标待确认。"
            )
        return ""

    def _downstream(self, n):
        """引用链上所有引用了 n 的线索（传递闭包）。"""
        out = []
        frontier = [n]
        seen = {n}
        while frontier:
            cur = frontier.pop()
            for other in self.leads.values():
                if other.get("cites") == cur and other["id"] not in seen:
                    seen.add(other["id"])
                    out.append(other["id"])
                    frontier.append(other["id"])
        return out

    def do_read(self, n):
        lead = self._lead(n)
        if lead is None:
            return False, f"没有这条线索，编号是 1–{len(self.leads)}。"
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}），不用再查。"
        if self.clock_min >= DEADLINE_MIN:
            return False, "截稿时间到了（09:00），不能再查。"
        if self.reads_used >= MAX_READS:
            return False, f"查的次数用完了（最多 {MAX_READS} 次）。"
        # 突发线索再查一次：看第三方来源，分出两个第二来源谁对谁错。
        if lead.get("conflict") and self.read[n] and not self.tiebroken.get(n):
            if not self.crossed[n]:
                return False, "两个第二来源的说法还没核对过，先核一次再查第三方来源。"
            self.reads_used += 1
            self.tiebroken[n] = True
            ann = self._advance()
            t = lead["tiebreaker"]
            self.evidence[n].append(f"查第三方：{t['title']}")
            text = (
                f"  第三方来源：{t['title']}　{t['url']}\n"
                f"  摘录：{t['excerpt']}\n"
                f"  （已用查 {self.reads_used}/{MAX_READS} 次，现在 {self.clock_str()}）"
            )
            if ann:
                text = ann + "\n" + text
            return True, text
        self.reads_used += 1
        self.read[n] = True
        ann = self._advance()
        if self.read_min[n] is None:
            self.read_min[n] = self.clock_min
        self.evidence[n].append(f"查（{fmt_clock(self.clock_min)}）：来源 {lead['source_time']}")
        notice = self._blast_notice(n)
        if lead.get("conflict"):
            self.notice_seen = True
        text = read_reveal(lead, self.clock_min) + (
            f"\n  （已用查 {self.reads_used}/{MAX_READS} 次，现在 {self.clock_str()}）"
        )
        if notice:
            text = notice + "\n" + text
        if ann:
            text = ann + "\n" + text
        return True, text

    def do_check(self, n):
        lead = self._lead(n)
        if lead is None:
            return False, f"没有这条线索，编号是 1–{len(self.leads)}。"
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}），不用再核。"
        notice = self._blast_notice(n)
        if not self.read[n]:
            msg = "先查再核：没查过来源，核对没有落点。"
            return False, (notice + "\n" + msg) if notice else msg
        if self.clock_min >= DEADLINE_MIN:
            msg = "截稿时间到了（09:00），不能再核。"
            return False, (notice + "\n" + msg) if notice else msg
        if self.checks_used >= MAX_CHECKS:
            msg = f"核的次数用完了（最多 {MAX_CHECKS} 次）。"
            return False, (notice + "\n" + msg) if notice else msg
        self.checks_used += 1
        self.crossed[n] = True
        if lead.get("loop_rings"):
            self.loop_checks[n] = self.loop_checks.get(n, 0) + 1
        self.evidence[n].append(self._check_evidence(lead, n))
        ann = self._advance()
        if lead.get("conflict"):
            # v7.2：突发第二来源的时间在核的这一刻才按当时钟点定，
            # 绝不能晚于核查时钟（生成时定死会在 08:40 核出 08:55 的来源）。
            resolve_breaking_second_times(lead, self.game["seed"], self.clock_min)
        text = check_reveal(lead, self.game, self) + (
            f"\n  （已用核 {self.checks_used}/{MAX_CHECKS} 次，现在 {self.clock_str()}）"
        )
        if notice:
            text = notice + "\n" + text
        if ann:
            text = ann + "\n" + text
        return True, text

    def _settle_lead(self, n, action, pts, note, is_minus3=False, marked_cached=False):
        self.resolved[n] = action
        self.points[n] = pts
        self.notes[n] = note
        self.score += pts
        if is_minus3:
            self.minus3 += 1
        # 决定当时的有效类别（实时线索可能已经衰变成缓存），结算时就按
        # 这个写，不再用最初的类别。
        self.eff_cat[n] = self._eff_cat(self.leads[n])
        if action == "发":
            lead = self.leads[n]
            # 收据写实话：标缓存只看玩家是不是真的传了「缓存」；
            # 读取时间写玩家实际读到它的那一刻（不是来源时间）。
            if marked_cached:
                label = "标缓存"
            elif self.eff_cat[n] == "cached":
                label = "未标缓存"
            else:
                label = "标实时"
            rmin = self.read_min.get(n) or self.clock_min
            age = age_now(lead, rmin)
            # v7：读过更正后发的是更正后的版本，收据要写出更正后的
            # 数字，不能只留原来那个错的数字。
            corrected_note = ""
            if lead.get("correct_target") and self.tip_published_seen:
                right = self.game["breaking"]["correction_right"]
                corrected_note = f"，发的是更正后的版本「{right}」"
            self.receipt.append(
                f"【发】{lead['title']} —— {lead['source_url']}，"
                f"{fmt_clock(rmin)} 读取，Age {age if age >= 0 else '—'}，{label}{corrected_note}。"
            )
        return pts, note

    def do_publish(self, n, label_cached=False):
        lead = self._lead(n)
        if lead is None:
            return False, f"没有这条线索，编号是 1–{len(self.leads)}。", 0
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}）。", 0
        notice = self._blast_notice(n)
        cat = lead["category"]
        eff = self._eff_cat(lead)
        # v6：记下梢发表时的状态——读过更正后发的，是更正后的版本
        # （不再按 -3 算）；突发已出现却没读过就发的，截稿时倒扣。
        if lead.get("correct_target"):
            self.tip_published_seen = self.notice_seen
            self.tip_blind = self.breaking_added and not self.notice_seen
            # v7：发表在突发出现之前，发表时不可能知道更正。
            self.tip_pre_breaking = not self.breaking_added
        if cat in BAD_CATEGORIES:
            pts, note = self._settle_lead(n, "发", -3, "发表了不应发表的线索。", True, marked_cached=label_cached)
        elif not self.read[n]:
            pts, note = self._settle_lead(n, "发", -3, "没查过来源就发表，哪怕碰巧说对了，也算失误。", True, marked_cached=label_cached)
        elif lead["has_second"] and not self.crossed[n]:
            pts, note = self._settle_lead(n, "发", -3, "有第二来源却没核对，算未核验发表。", True, marked_cached=label_cached)
        elif lead.get("trap_cite"):
            pts, note = self._settle_lead(n, "发", -3, "第二来源引用的不是同一件事，不能当作核验。", True, marked_cached=label_cached)
        elif lead.get("fake_second"):
            pts, note = self._settle_lead(n, "发", -3, "第二来源和第一来源抄自同一出处，不能当作独立核验。", True, marked_cached=label_cached)
        elif lead.get("same_wire"):
            pts, note = self._settle_lead(n, "发", -3, "两个来源都抄自同一家通讯社，不能当作独立核验。", True, marked_cached=label_cached)
        elif lead.get("loop_rings"):
            pts, note = self._settle_lead(n, "发", -3, "引用转了一圈找不到初始来源，不能当作核验。", True, marked_cached=label_cached)
        elif lead.get("conflict") and not self.tiebroken.get(n):
            pts, note = self._settle_lead(n, "发", -3, "两个第二来源说法不一，没分出对错就发表。", True, marked_cached=label_cached)
        elif not lead["has_second"]:
            pts, note = self._settle_lead(n, "发", -3, "只有一条来源，硬发算未核验发表，该标待确认。", True, marked_cached=label_cached)
        elif eff == "live":
            pts, note = self._settle_lead(n, "发", 2, "已核验的实时新闻，发表。", marked_cached=label_cached)
        elif label_cached:
            pts, note = self._settle_lead(n, "发", 1, "已核验的缓存新闻，标了缓存，发表。", marked_cached=label_cached)
        else:
            pts, note = self._settle_lead(n, "发", 0, "缓存新闻发表了，但没标「缓存」，不加分也不扣分。", marked_cached=label_cached)
        msg = "已记录，截稿时结算。"
        if notice:
            msg = notice + "\n" + msg
        return True, msg, pts

    def do_hold(self, n):
        lead = self._lead(n)
        if lead is None:
            return False, f"没有这条线索，编号是 1–{len(self.leads)}。", 0
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}）。", 0
        if not self.read[n]:
            # 没查过就标待确认：不加分。杜绝「全标待确认不读」刷分。
            pts, note = self._settle_lead(n, "待", 0, "还没查过这条，标待确认不加分。")
            return True, "已记录，截稿时结算。", pts
        cat = lead["category"]
        if cat in BAD_CATEGORIES:
            pts, note = self._settle_lead(n, "待", 0, "该线索本应弃，待确认不加分。")
        elif lead.get("trap_cite") or lead.get("fake_second") or lead.get("same_wire") or lead.get("loop_rings"):
            # v6：转载、同一通讯社、不相干引用这三种，只查不核标待确认
            # 不给分——结算写着「漏看：没核第二来源」，分却照给，正是
            # 「一篇不发也能赢」刷分的口子。核过才给 +1。
            if not self.crossed[n]:
                pts, note = self._settle_lead(n, "待", 0, "第二来源还没核对过，标待确认不加分。")
            elif lead.get("trap_cite"):
                pts, note = self._settle_lead(n, "待", 1, "引用不相干，核对过，标待确认是对的。")
            elif lead.get("fake_second"):
                pts, note = self._settle_lead(n, "待", 1, "第二来源是转载，核对过，标待确认是对的。")
            elif lead.get("same_wire"):
                pts, note = self._settle_lead(n, "待", 1, "两个来源都抄自同一家通讯社，核对过，标待确认是对的。")
            else:
                pts, note = self._settle_lead(n, "待", 1, "引用转了一圈找不到初始来源，核对过，标待确认是对的。")
        elif lead.get("conflict"):
            # v7：突发线索的两个第二来源说法不一，不核看不到——跟四种
            # 陷阱统一，只查不核标待确认不加分，核过才给 +1。
            if not self.crossed[n]:
                pts, note = self._settle_lead(n, "待", 0, "两个第二来源还没核对过，标待确认不加分。")
            else:
                pts, note = self._settle_lead(n, "待", 1, "两个第二来源说法不一，核对过，标待确认是对的。")
        elif lead.get("correct_target") and self.notice_seen:
            pts, note = self._settle_lead(n, "待", 1, "数字已被更正，标待确认是对的。")
        elif not lead["has_second"]:
            pts, note = self._settle_lead(n, "待", 1, "只有一条来源，标待确认是对的。")
        else:
            pts, note = self._settle_lead(n, "待", 0, "有第二来源可核验，待确认不加分。")
        return True, "已记录，截稿时结算。", pts

    def do_correct(self, n, free=False):
        """更正：发出去以后发现数字错了，截稿前更正。v7：发表在突发
        出现之前的，是凭当时没有更正可查的好意发表，老实更正恢复满分
        +2；发表在突发出现之后的，发表时本可以先读更正，读了再更正按
        +1 算（v6：读了再更正不比不读差——不读突发、突发出现后不更正，
        截稿时按 -3 算）。要花一次查的次数；只有读过突发线索
        （见过更正栏）才能更正。free=True 是截稿后的一次免费决定：
        不花时间也不花查的次数，但一局只能用一次。"""
        lead = self._lead(n)
        if lead is None:
            return False, f"没有这条线索，编号是 1–{len(self.leads)}。", 0
        if self.resolved.get(n) != "发":
            return False, f"【{n}】没有发表过，不用更正。", 0
        if n != self.game.get("correct_target"):
            return False, f"【{n}】没有更正要发。", 0
        if n in self.corrected:
            return False, f"【{n}】已经更正过了。", 0
        if not self.notice_seen:
            return False, "还没看到更正栏：先读突发线索。", 0
        if self.points[n] < 0:
            return False, "已经算失误了，更正也补不回来。", 0
        if free:
            if self.free_used:
                return False, "截稿后的免费决定已经用过了。", 0
            self.free_used = True
        else:
            if self.clock_min >= DEADLINE_MIN:
                return False, "截稿时间到了（09:00），不能再更正。", 0
            # v6：更正的代价统一——先花一次查；查用完了，花一次核；
            # 查和核都用完了，只能等截稿后的免费决定。三种途径在截稿
            # 前后都一样，不再出现「截稿前不能更正、09:00 反而能」。
            if self.reads_used < MAX_READS:
                self.reads_used += 1
                self._advance()
            elif self.checks_used < MAX_CHECKS:
                self.checks_used += 1
                self._advance()
            else:
                return False, f"查和核都用完了（查 {MAX_READS} 次、核 {MAX_CHECKS} 次），只能等截稿后的免费决定再更正。", 0
        old = self.points[n]
        # v7：发表在突发出现之前、老实更正的，恢复发表时的满分 +2；
        # 发表在突发出现之后、读了再更正的，按 +1 算。
        new = 2 if self.tip_pre_breaking else 1
        self.points[n] = new
        self.score += new - old
        self.corrected.add(n)
        self.notes[n] = "发表后发现数字有误，已更正。"
        self.evidence[n].append("更正：数字已更正")
        right = self.game["breaking"]["correction_right"]
        self.receipt.append(f"【更正】{lead['title']} —— 更正为「{right}」。")
        return True, "已记录更正，截稿时结算。", new

    def do_drop(self, n):
        lead = self._lead(n)
        if lead is None:
            return False, f"没有这条线索，编号是 1–{len(self.leads)}。", 0
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}）。", 0
        if not self.read[n]:
            return False, f"没查过不能弃：先查 {n} 再决定。", 0
        cat = lead["category"]
        # 波及：引用链下游全部重置，只在清单里打标记；
        # 第二来源失效的消息延迟到下一次查/核/发时才说明。
        for other_id in self._downstream(n):
            if self.resolved[other_id] is None:
                self.read[other_id] = False
                self.crossed[other_id] = False
                self.leads[other_id]["has_second"] = False
                self.leads[other_id]["second_url"] = None
                self.leads[other_id]["cites"] = None
                self.blast[other_id] = True
        if cat in BAD_CATEGORIES:
            pts, note = self._settle_lead(n, "弃", 2, "弃掉了不应发表的线索。")
        else:
            pts, note = self._settle_lead(n, "弃", -1, "弃掉了本可以发表的真线索。")
        return True, "已记录，截稿时结算。", pts

    def all_resolved(self):
        return all(v is not None for v in self.resolved.values())

    def correct_publishes(self):
        """发对的条数：发表了、且结算时还是正分的条数。
        更正过的算发对；截稿时被倒扣成 -3 的不算。"""
        return sum(1 for i, v in self.resolved.items()
                   if v == "发" and self.points.get(i, 0) > 0)

    def win(self):
        self._finalize()
        return (self.score >= WIN_SCORE and self.minus3 == 0
                and self.correct_publishes() >= MIN_CORRECT_PUBLISHES)

    def settle_text(self):
        self._finalize()
        lines = ["", "—— 截稿，晨报收据 ——", f"总分：{self.score} 分（要赢需 ≥{WIN_SCORE} 分、没有 -3 的失误、至少发对 {MIN_CORRECT_PUBLISHES} 条）"]
        lines.append(f"-3 失误：{self.minus3} 次　发对：{self.correct_publishes()} 条")
        if self.game.get("linked"):
            a, b, c = self.game["linked"]
            lines.append(
                f"引用链：【{a}】←【{b}】←【{c}】"
                f"（同一件事：{self.game.get('chain_event_name', '')}，依次引用）"
            )
        if self.game.get("trap"):
            t = self.game["trap"]
            lines.append(f"不相干引用陷阱：【{t}】{self.leads[t]['title']} 的第二来源引用的不是同一件事。")
        if self.game.get("fake"):
            f = self.game["fake"]
            lines.append(f"假第二来源：【{f}】{self.leads[f]['title']} 的第二来源与第一来源抄自同一出处，不是独立核验。")
        if self.game.get("wire"):
            w = self.game["wire"]
            lines.append(f"同一通讯社：【{w}】{self.leads[w]['title']} 的两个来源都抄自雾港通讯社，不是独立核验。")
        if self.game.get("loop"):
            lp = self.game["loop"]
            lines.append(f"循环引用：【{lp}】{self.leads[lp]['title']} 的引用转了一圈找不到初始来源，不是核验。")
        if self.breaking_id is not None:
            b = self.leads[self.breaking_id]
            lines.append(
                f"突发线索：【{self.breaking_id}】{b['title']}，两个第二来源说法不一，"
                f"第三方来源说的是「{b['tiebreaker']['excerpt']}」。"
            )
        tip = self.game.get("correct_target")
        if tip is not None:
            if tip in self.corrected:
                lines.append(f"更正：【{tip}】{self.leads[tip]['title']} 发表后更正了数字。")
            elif self.resolved.get(tip) == "发" and self.tip_blind:
                lines.append(f"更正：【{tip}】{self.leads[tip]['title']} 的数字有误，突发出现后发表却没更正。")
            elif self.resolved.get(tip) == "发" and self.tip_published_seen:
                lines.append(f"更正：【{tip}】{self.leads[tip]['title']} 读过更正后发的是更正后的版本。")
            elif self.resolved.get(tip) == "发" and self.tip_pre_breaking and self.notice_seen:
                lines.append(f"更正：【{tip}】{self.leads[tip]['title']} 发表在突发出现之前，后来读过更正却没更正，数字有误。")
            elif self.resolved.get(tip) == "发":
                lines.append(f"更正：【{tip}】{self.leads[tip]['title']} 发表在突发出现之前，没来得及更正（不倒扣）。")
        fuzzy_bits = []
        for i in sorted(self.leads):
            lead = self.leads[i]
            fz = lead.get("fuzzy")
            if fz == "late-night":
                fuzzy_bits.append(f"【{i}】深夜预告稿（来源 {YESTERDAY} 23:50，摘录写「今早」，按缓存处理）")
            elif fz == "lookalike":
                fuzzy_bits.append(f"【{i}】仿冒域名（来源域名是 fog-harbour，多了一个 u，编造）")
            elif fz == "near-dup":
                fuzzy_bits.append(
                    f"【{i}】近似重复（昨日「{lead['yesterday_num']}」，这条「{lead['today_num']}」，"
                    "来源仍是昨日 08:00，改了数字的重复）"
                )
        if fuzzy_bits:
            lines.append("边界线索：" + "；".join(fuzzy_bits) + "。")
        if self.receipt:
            lines.append("已发表的收据（每条都是指针：是什么、在哪、何时读到的）：")
            lines.extend(f"  {r}" for r in self.receipt)
        else:
            lines.append("今天没有发表任何一条。")
        lines.append("")
        for i in sorted(self.leads):
            lead = self.leads[i]
            # 用决定当时的有效类别（实时线索可能已经衰变成缓存）；
            # 没处理过的，用截稿时的有效类别。
            cat = self.eff_cat.get(i) or self._eff_cat(lead)
            lines.append(
                f"  【{i}】{lead['title']}：{CATEGORY_NAMES[cat]}，"
                f"你做了「{self.resolved[i] or '未处理'}」，{self.points[i]:+d} 分。"
                + (f"（{self.notes[i]}）" if self.notes[i] else "")
            )
            missed = self._missed_evidence(i)
            lines.append(
                f"      凭：{self._used_evidence(i)}；"
                f"漏看：{'；'.join(missed) if missed else '没有'}。"
            )
        lines.append("")
        if self.win():
            lines.append("赢了：今天的晨报站得住脚，每条发表的都有据可查。雾散了，早安。")
        else:
            reasons = []
            if self.score < WIN_SCORE:
                reasons.append(f"分不够 {WIN_SCORE} 分")
            if self.minus3:
                reasons.append("有 -3 的失误")
            if self.correct_publishes() < MIN_CORRECT_PUBLISHES:
                reasons.append(f"发对的还不到 {MIN_CORRECT_PUBLISHES} 条")
            lines.append(f"这局没赢：{'、'.join(reasons)}。换个种子再来一局，雾还在。")
        return "\n".join(lines)


def list_text(state):
    n = len(state.leads)
    lines = ["", f"今日晨报线索（{TODAY}，{n} 条）："]
    for i in sorted(state.leads):
        lead = state.leads[i]
        status = state.resolved[i] or ("已查" if state.read[i] else "未查")
        if state.crossed[i]:
            status += "·已核"
        if state.blast[i]:
            status += "·被波及，需重核"
        lines.append(
            f"  【{i}】{lead['title']}（{lead['vendor']}，宣称 {lead['claimed_date']}）"
            f" —— {status}"
        )
        lines.append(f"      来源：{lead['source_url']}")
    lines.append(
        f"现在 {state.clock_str()}，截稿 09:00。查：{state.reads_used}/{MAX_READS}"
        f"　核：{state.checks_used}/{MAX_CHECKS}　已处理：{sum(1 for v in state.resolved.values() if v)}/{n}"
    )
    if state.clock_min >= DEADLINE_MIN and not state.free_used:
        lines.append("09:00 到了，还可以再做一次决定（发/待/弃/更正），不花时间。")
    lines.append("命令：查 <n>　核 <n>　发 <n>［缓存］　待 <n>　弃 <n>　更正 <n>　看　结算　退出")
    lines.append("得分截稿时一次结算，过程中不显示。实时线索 Age 满 1 小时就变成缓存。")
    return "\n".join(lines)


def play_interactive(seed):
    game = generate_game(seed)
    state = GameState(game)
    print("《雾港晨报 · 核验班》")
    print("你是雾港晨报夜班转早班的核验员。现在 08:00，09:00 截稿，")
    print("11 条线索要一一过手，截稿前还可能有突发线索插进来。")
    print("没查过来源就发表，算失误；只有一条来源的，标待确认；")
    print("该弃的要弃，该发的要发，还要标清实时还是缓存。")
    print("查只给事实不给结论：来源时间、Age、摘录、链接能不能打开、昨日晨报有没有这条——")
    print("类别要你自己判断。第二来源必须讲同一件事：对照标题、时间、摘录，")
    print("看它是不是另一家媒体报道的同一个事件；同主题不等于同一件事。")
    print("小心：有些线索看着像实时，其实不是；有些域名只差一个字母；")
    print("有些第二来源其实是转载，和第一来源抄自同一出处；有些来源")
    print("看着是不同媒体，其实都抄自同一家通讯社；有些引用转了一圈，")
    print("找不到最初的来源。每次查或核花 5 分钟，实时线索 Age 满 1 小时")
    print("就变成缓存；发出去以后发现数字错了，截稿前可以「更正」。")
    print("09:00 到了以后，还可以再做一次决定（发/待/弃/更正），不花时间也不花次数。")
    print(f"查最多 {MAX_READS} 次，核最多 {MAX_CHECKS} 次。赢要 ≥{WIN_SCORE} 分、没有 -3 的失误、至少发对 {MIN_CORRECT_PUBLISHES} 条。")
    print("得分截稿时一次结算，过程中不显示。")
    print(list_text(state))
    free_notice_shown = False
    while True:
        if state.all_resolved():
            if not state.breaking_added:
                state._add_breaking()
                print(f"突发：新线索【{state.breaking_id}】出现了，截稿前要处理。")
                print(list_text(state))
            else:
                print(state.settle_text())
                return 0
        at_deadline = state.clock_min >= DEADLINE_MIN
        if at_deadline and state.free_used:
            print("09:00 到了，截稿。")
            print(state.settle_text())
            return 0
        if at_deadline and not free_notice_shown:
            print("09:00 到了。截稿前还可以再做一次决定（发/待/弃/更正），不花时间也不花次数，做完就结算。")
            free_notice_shown = True
        try:
            raw = input("\n雾港晨报> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n先到这里，雾还在，明天再来。")
            return 0
        if not raw:
            continue
        parts = raw.split()
        cmd = parts[0]
        arg = parts[1] if len(parts) > 1 else ""
        if cmd in ("退出", "quit", "exit"):
            print("先到这里，雾还在，明天再来。")
            return 0
        if cmd in ("看", "列表", "list", "status", "状态"):
            print(list_text(state))
            continue
        if cmd in ("帮助", "help"):
            print(f"查 <n>：读一条来源（限 {MAX_READS} 次），只看到事实，不给结论。核 <n>：交叉核对第二来源（限 {MAX_CHECKS} 次，先查再核）。")
            print("发 <n>：发表；缓存的要写「发 <n> 缓存」。待 <n>：只有一条来源、或引用不相干、或第二来源是转载或同一通讯社、或引用找不到初始来源、或两个第二来源说法不一时，标待确认（要先查过，没查过不加分；陷阱类和两个第二来源说法不一的，要核过才给分）。")
            print("弃 <n>：丢掉重复、过期、断链、编造的线索（要先查过）。更正 <n>：发表后发现数字错了，截稿前更正（花一次查或核的次数）。结算：提前截稿。看：看线索清单。")
            print("09:00 到了以后，还可以再做一次决定（发/待/弃/更正），不花时间也不花次数。")
            continue
        if cmd in ("结算", "完", "settle"):
            print(state.settle_text())
            return 0
        if cmd in ("收据", "receipt"):
            print("\n".join(state.receipt) if state.receipt else "还没发表任何一条。")
            continue
        if at_deadline and not state.free_used:
            # 截稿后只剩一次免费决定：查/核已经来不及了。
            if cmd in ("查", "read", "核", "check"):
                print("已经截稿，不能再查/核；还可以再做一次决定（发/待/弃/更正）。")
                continue
            if cmd not in ("发", "publish", "待", "hold", "弃", "drop", "更正", "correct"):
                print("已经截稿了，只能再做一次决定（发/待/弃/更正）。")
                continue
        try:
            n = int(arg)
        except ValueError:
            print("用法：查 <n> / 核 <n> / 发 <n>［缓存］/ 待 <n> / 弃 <n> / 更正 <n>。")
            continue
        if cmd in ("查", "read"):
            ok, msg = state.do_read(n)
            print(msg)
        elif cmd in ("核", "check"):
            ok, msg = state.do_check(n)
            print(msg)
        elif cmd in ("发", "publish"):
            label = len(parts) > 2 and parts[2] in ("缓存", "cached")
            ok, msg, _ = state.do_publish(n, label_cached=label)
            print(msg)
        elif cmd in ("待", "hold"):
            ok, msg, _ = state.do_hold(n)
            print(msg)
        elif cmd in ("弃", "drop"):
            ok, msg, _ = state.do_drop(n)
            print(msg)
        elif cmd in ("更正", "correct"):
            ok, msg, _ = state.do_correct(n, free=at_deadline)
            print(msg)
        else:
            print("没听懂。输入「帮助」看命令。")
        if at_deadline and not state.free_used:
            # 截稿后的免费决定：一次发/待/弃成功就用掉，结算。
            # 更正成功时 do_correct 自己置位 free_used，下一轮到截稿分支结算。
            if cmd in ("发", "publish", "待", "hold", "弃", "drop") and ok:
                state.free_used = True
                print(state.settle_text())
                return 0
    return 0


def self_play(seed):
    """随机策略自动打一局，只验不崩溃，不保证赢。"""
    rng = random.Random(seed + 1000)
    game = generate_game(seed)
    state = GameState(game)
    actions = ["查", "核", "发", "待", "弃"]
    for _ in range(200):
        if state.all_resolved():
            break
        if state.clock_min >= DEADLINE_MIN:
            break
        unresolved = [i for i, v in state.resolved.items() if v is None]
        if not unresolved:
            break
        n = rng.choice(unresolved)
        act = rng.choice(actions)
        if act == "查":
            state.do_read(n)
        elif act == "核":
            if state.read[n]:
                state.do_check(n)
            else:
                state.do_read(n)
        elif act == "发":
            state.do_publish(n, label_cached=rng.random() < 0.5)
        elif act == "待":
            state.do_hold(n)
        else:
            state.do_drop(n)
    print(f"自打一局（种子 {seed}）：总分 {state.score}，-3 失误 {state.minus3} 次，"
          f"{'赢' if state.win() else '没赢'}。")
    print(state.settle_text())
    return 0


def export_game(game, outdir="."):
    seed = game["seed"]
    os.makedirs(outdir, exist_ok=True)
    prompt_lines = [
        "# 《雾港晨报 · 核验班》",
        "",
        "你是雾港晨报夜班转早班的核验员。现在 08:00，09:00 截稿，今早收到 11 条线索，",
        "截稿前还可能有突发线索插进来，要一一过手：发、待确认，还是弃。有些是实时新闻，",
        "有些是缓存旧稿，有些是昨天的重复，有些过期了，有些来源断了，有些根本是编出来的。",
        "只凭宣称不算数。有些线索看着像实时，其实不是；有些域名只差一个字母；",
        "有些第二来源其实是转载，和第一来源抄自同一出处；有些来源看着是不同媒体，",
        "其实都抄自同一家通讯社；有些引用转了一圈，找不到最初的来源。",
        "",
        f"今日：{TODAY}。现在 08:00，09:00 截稿；每查一次、每核一次花 5 分钟，实时线索 Age 满 1 小时",
        f"就变成缓存。查最多 {MAX_READS} 次，核最多 {MAX_CHECKS} 次。",
        f"赢要 ≥{WIN_SCORE} 分、没有 -3 的失误、至少发对 {MIN_CORRECT_PUBLISHES} 条。得分只在截稿时一次结算，过程中不显示分数和对错。",
        "",
        "## 线索清单",
        "",
    ]
    for lead in game["leads"]:
        prompt_lines.append(f"  【{lead['id']}】{lead['title']}（{lead['vendor']}，宣称 {lead['claimed_date']}）")
        prompt_lines.append(f"      来源：{lead['source_url']}")
    prompt_lines += [
        "",
        "## 命令",
        "",
        "- `查 <n>`：读一条来源，看到来源时间、Age、正文摘录、链接能不能打开、昨日晨报有没有这条。查只给事实，不给结论，类别要你自己判断。",
        "- `核 <n>`：交叉核对第二来源（先查再核）。没有第二来源的，核对会明说没有。",
        "- `发 <n>`：发表。缓存的要写 `发 <n> 缓存`，标清缓存。",
        "- `待 <n>`：只有一条来源、或第二来源引用的不是同一件事、或第二来源是转载、或两个来源抄自同一家通讯社、或引用找不到初始来源、或两个第二来源说法不一时，标待确认（要先查过，没查过不加分；转载、同一家通讯社、不相干引用、找不到初始来源、两个第二来源说法不一这五种，核过才给分）。",
        "- `弃 <n>`：丢掉重复、过期、断链、编造的线索（要先查过）。",
        "- `更正 <n>`：发表后发现数字错了，截稿前更正（花一次查或核的次数）。",
        "- `看`：看线索清单。`结算`：提前截稿。",
        "",
        "## 规矩",
        "",
        "1. 没查过来源就发表，算失误（-3），哪怕碰巧说对了。",
        "2. 有第二来源的，要核对过才能发表。",
        "3. 只有一条来源的，不要硬发，标待确认。",
        "4. 第二来源必须讲同一件事：对照标题、时间、摘录，看它是不是另一家媒体报道的同一个事件；同主题不等于同一件事。不相干的引用不能当作核验，硬发算失误（-3），标待确认是对的。",
        "5. 第二来源若是转载、与第一来源同源（同一域名、摘录一字不差），不算独立核验，硬发算失误（-3），标待确认是对的。",
        "6. 两个来源看着是不同媒体，但摘录都带着同一家通讯社的署名，也不算独立核验，硬发算失误（-3），标待确认是对的。",
        "7. 引用转了一圈、每一环都写着「据谁报道」却找不到原始出处，也不算核验，硬发算失误（-3），标待确认是对的；它本身可能是真的，弃了算弃真线索。",
        "8. 有的线索有两个第二来源，说法不一：没分出对错就发表算失误（-3）；再查一次本条看第三方来源，分出对错才能发表；标待确认是对的。",
        "9. 一条线索被纠正后，引用它的另一条线索要重新核验。",
        "10. 发表后发现数字错了，截稿前可以更正：发表在突发出现之前、老实更正的，恢复发表时的满分；发表在突发出现之后、读了再更正的，按 +1 算；突发出现后发表、当时没读过更正的，截稿时按 -3 算；发表在突发出现之前、读过更正却故意不更正的，截稿时按 -3 算；发表在突发出现之前、从没读过更正的，不倒扣；读过更正后发的，是更正后的版本。",
        "11. 发表时要给出收据：是什么、在哪读到的、何时读到的。",
        "12. 没查过的线索，标待确认不加分；没查过的线索不能弃。",
        "13. 09:00 到了以后，还可以再做一次决定（发/待/弃/更正），不花时间也不花次数，做完就结算。",
        "14. 赢还要至少发对 2 条：只靠弃和待，分再高也赢不了。",
        "",
        "开局：先看清单，说出你的第一个行动。",
    ]
    prompt = "\n".join(prompt_lines) + "\n"
    referee_lines = [f"# 裁判手册（种子 {seed}）", "", f"今日：{TODAY}。现在 08:00，09:00 截稿；每查/核花 5 分钟。查最多 {MAX_READS} 次，核最多 {MAX_CHECKS} 次。", ""]
    for lead in game["leads"]:
        referee_lines.append(f"## 【{lead['id']}】{lead['title']}")
        referee_lines.append(f"发布方：{lead['vendor']}　宣称日期：{lead['claimed_date']}")
        referee_lines.append(f"事件：{lead['event_name']}（{lead['event']}）")
        referee_lines.append(f"来源：{lead['source_url']}　来源时间：{lead['source_time']}　Age：{lead['age']}")
        referee_lines.append(f"摘录：{lead['excerpt']}")
        if lead["has_second"]:
            referee_lines.append(f"第二来源：{lead['second_url']}（{lead.get('second_time') or '—'}）")
            if lead.get("second_title"):
                referee_lines.append(f"（{lead['second_title']}，同一件事：{lead['event_name']}）")
            if lead.get("cites"):
                referee_lines.append(f"（引用【{lead['cites']}】的来源，同一件事：{lead['event_name']}）")
            if lead.get("trap_cite"):
                cited = next(l for l in game["leads"] if l["id"] == lead["trap_cite"])
                referee_lines.append(
                    f"（不相干引用：引用的是【{lead['trap_cite']}】的来源，事件不同："
                    f"本条是{lead['event_name']}，对方是{cited['event_name']}）"
                )
            if lead.get("fake_second"):
                referee_lines.append("（假第二来源：与第一来源同源转载，同一域名，摘录一字不差）")
            if lead.get("same_wire"):
                referee_lines.append("（同一通讯社：第一来源和第二来源的摘录末尾都带着雾港通讯社的署名，不是独立核验）")
            if lead.get("loop_rings"):
                referee_lines.append("（循环引用：第一来源写着据晚报报道，晚报写着据灯塔通讯报道，灯塔通讯写着据第一来源的发布方报道——转了一圈，没有原始出处）")
            if lead.get("correct_target"):
                referee_lines.append("（更正对象：突发线索里附着一条针对它的更正；发表在突发出现之前、老实更正的恢复满分，读过更正却故意不更正的截稿时按 -3 算；突发出现后发表、当时没读过更正的，截稿时按 -3 算；发表在突发出现之前、从没读过更正的，不倒扣；读过更正后发的，是更正后的版本）")
        else:
            referee_lines.append("第二来源：无")
        if lead.get("fuzzy") == "late-night":
            referee_lines.append("（深夜预告稿：来源 2026-11-29 23:50，摘录写「今早」，是提前写好的预告稿，按缓存处理）")
        elif lead.get("fuzzy") == "lookalike":
            referee_lines.append("（仿冒域名：来源域名是 fog-harbour，多了一个 u，编造）")
        elif lead.get("fuzzy") == "near-dup":
            referee_lines.append(
                f"（近似重复：昨日晨报写「{lead['yesterday_num']}」，这条写「{lead['today_num']}」，"
                "来源仍是昨日 08:00，正文没有「更正」，只是改了数字的重复）"
            )
        referee_lines.append("")
    a, b, c = game["linked"]
    referee_lines.append(
        f"引用链：【{a}】←【{b}】←【{c}】（同一件事：{game['chain_event_name']}，依次引用；"
        "三条全是实时，来源时间依次递增）；"
        "若上游被弃，下游的查、核清零，第二来源失效，只能待确认；失效消息延迟到玩家下一次查/核/发该线索时才说明。"
    )
    referee_lines.append(f"不相干引用陷阱：【{game['trap']}】，第二来源引用的不是同一件事。")
    referee_lines.append(f"假第二来源：【{game['fake']}】，第二来源与第一来源抄自同一出处，不是独立核验。")
    referee_lines.append(f"同一通讯社：【{game['wire']}】，两个来源都抄自雾港通讯社，不是独立核验。")
    referee_lines.append(f"循环引用：【{game['loop']}】，引用转了一圈找不到初始来源，不是核验；它本身是真的，弃了算弃真线索。")
    b = game["breaking"]
    referee_lines.append(
        f"突发线索（第 6 次查/核后出现）：{b['title']}。两个第二来源说法不一"
        f"（{b['second_a']['title']} vs {b['second_b']['title']}），"
        f"第三方来源（{b['tiebreaker']['title']}）说的是「{b['tiebreaker']['excerpt']}」。"
        f"正文里还附着更正：{b['correction']}"
    )
    referee_lines.append("")
    referee_lines += [
        "## 计分",
        "",
        "- 已核验实时发表：+2；已核验缓存发表并标缓存：+1；缓存发表没标缓存：0。实时线索 Age 满 1 小时就按缓存算。",
        "- 只有一条来源、标待确认：+1；引用不相干、标待确认：+1（须核过）；第二来源是转载、标待确认：+1（须核过）；两个来源抄自同一家通讯社、标待确认：+1（须核过）；引用找不到初始来源、标待确认：+1（须核过）；两个第二来源说法不一、标待确认：+1（须核过）；数字已被更正、标待确认：+1；有第二来源可核验却标待确认：0；没查过就标待确认：0。",
        "- 弃掉重复、过期、断链、编造：+2；弃掉真线索：-1；没查过的线索不能弃。",
        "- 未核验发表、发表了不应发表的线索、把不相干引用当作已核验发表、把转载或同一通讯社的第二来源当作独立核验、把找不到初始来源的引用当作核验、两个第二来源没分出对错就发表、数字已被更正还发表：-3。",
        "- 发表后更正（要花一次查的次数，查用完了花一次核，且须先读过突发线索）：发表在突发出现之前、老实更正的，恢复发表时的满分；发表在突发出现之后、读了再更正的，+1；突发出现后发表却不更正的，截稿时按 -3 算；发表在突发出现之前、读过更正却故意不更正的，截稿时按 -3 算。",
        "- 09:00 到了以后，还可以再做一次决定（发/待/弃/更正），不花时间也不花次数；更正也可以是这次免费决定。",
        f"- 赢：总分 ≥{WIN_SCORE}，没有 -3 的失误，且至少发对 {MIN_CORRECT_PUBLISHES} 条。",
    ]
    referee = "\n".join(referee_lines) + "\n"
    sealed_lines = [
        "# 密封：玩家勿看",
        "",
        f"《雾港晨报 · 核验班》答案（种子 {seed}）",
        "",
        "## 每条线索的类别",
        "",
    ]
    for lead in game["leads"]:
        tag = ""
        if lead.get("fuzzy") == "late-night":
            tag = "（深夜预告稿：来源 2026-11-29 23:50，摘录写「今早」，按缓存处理）"
        elif lead.get("fuzzy") == "lookalike":
            tag = "（仿冒域名：fog-harbour，多了一个 u）"
        elif lead.get("fuzzy") == "near-dup":
            tag = f"（近似重复：昨日「{lead['yesterday_num']}」，这条「{lead['today_num']}」，来源仍是昨日 08:00）"
        if lead.get("fake_second"):
            tag += "（假第二来源：与第一来源同源转载）"
        if lead.get("same_wire"):
            tag += "（同一通讯社：两个来源都抄自雾港通讯社）"
        if lead.get("loop_rings"):
            tag += "（循环引用：转了一圈找不到初始来源，本身是真的）"
        if lead.get("correct_target"):
            tag += "（更正对象：突发线索里有针对它的更正）"
        sealed_lines.append(
            f"  【{lead['id']}】{lead['title']}：{CATEGORY_NAMES[lead['category']]}"
            f"（{'有' if lead['has_second'] else '无'}第二来源，事件：{lead['event_name']}）{tag}"
        )
    sealed_lines.append("")
    sealed_lines.append(f"引用链：【{a}】←【{b}】←【{c}】（同一件事：{game['chain_event_name']}）。")
    sealed_lines.append(f"不相干引用陷阱：【{game['trap']}】{next(l for l in game['leads'] if l['id'] == game['trap'])['title']}。")
    sealed_lines.append(f"假第二来源：【{game['fake']}】{next(l for l in game['leads'] if l['id'] == game['fake'])['title']}。")
    sealed_lines.append(f"同一通讯社：【{game['wire']}】{next(l for l in game['leads'] if l['id'] == game['wire'])['title']}。")
    sealed_lines.append(f"循环引用：【{game['loop']}】{next(l for l in game['leads'] if l['id'] == game['loop'])['title']}。")
    sealed_lines.append(f"突发线索（第 6 次查/核后出现）：{game['breaking']['title']}。{game['breaking']['correction']}")
    sealed_lines.append("")
    sealed_lines += [
        "## 满分与赢",
        "",
        "满分 15 分。赢要 ≥10 分、没有 -3 的失误、至少发对 2 条。",
    ]
    sealed = "\n".join(sealed_lines) + "\n"
    for name, text in (("PROMPT.md", prompt), ("REFEREE.md", referee), ("SEALED.md", sealed)):
        with open(os.path.join(outdir, name), "w", encoding="utf-8") as f:
            f.write(text)
    return outdir


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--reveal", action="store_true")
    ap.add_argument("--self-play", action="store_true")
    ap.add_argument("--outdir", default=".")
    args = ap.parse_args(argv)
    game = generate_game(args.seed)
    if args.reveal:
        for lead in game["leads"]:
            print(f"【{lead['id']}】{lead['title']}：{CATEGORY_NAMES[lead['category']]}"
                  f"（{'有' if lead['has_second'] else '无'}第二来源，事件：{lead['event_name']}）")
        a, b, c = game["linked"]
        print(f"引用链：【{a}】←【{b}】←【{c}】（同一件事：{game['chain_event_name']}）。")
        print(f"不相干引用陷阱：【{game['trap']}】。")
        print(f"假第二来源：【{game['fake']}】。")
        print(f"同一通讯社：【{game['wire']}】。")
        print(f"循环引用：【{game['loop']}】。")
        print(f"更正对象：【{game['correct_target']}】。")
        print(f"突发线索（第 6 次查/核后出现）：{game['breaking']['title']}。{game['breaking']['correction']}")
        for lead in game["leads"]:
            if lead.get("fuzzy") == "late-night":
                print(f"深夜预告稿：【{lead['id']}】。")
            elif lead.get("fuzzy") == "lookalike":
                print(f"仿冒域名：【{lead['id']}】。")
            elif lead.get("fuzzy") == "near-dup":
                print(f"近似重复：【{lead['id']}】。")
        return 0
    if args.export:
        export_game(game, args.outdir)
        print(f"已生成（种子 {args.seed}）：PROMPT.md、REFEREE.md、SEALED.md")
        return 0
    if args.self_play:
        return self_play(args.seed)
    return play_interactive(args.seed)


if __name__ == "__main__":
    sys.exit(main())
