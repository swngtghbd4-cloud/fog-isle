# -*- coding: utf-8 -*-
"""
《雾港晨报 · 核验班》v3
给 AI 玩的纯文本核验小游戏，雾港系列。
你是雾港晨报夜班转早班的核验员。今早收到 9 条线索，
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
"""
import argparse
import os
import random
import sys

DEFAULT_SEED = 7
MAX_READS = 12
MAX_CHECKS = 6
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
LIVE_TIMES = ["06:48", "07:05", "07:12", "07:20", "07:26"]
CACHED_TIMES = ["18:40", "19:05", "17:55"]
# 近似重复：摘录里的数字词（这条）→ 昨日晨报里的数字（昨日）。
NUM_MAP = {"二期": "一期", "首班": "二班", "三船": "两船", "三天": "两天",
           "一家": "两家", "一封": "两封", "一箱": "两箱"}


def generate_game(seed):
    """种子驱动生成一局。同一种子，同一真相。
    角色分配（9 条线索）：3 条同事件的线索组成引用链（根→中→梢，
    均有第二来源），1 条真线索是「不相干引用」陷阱（第二来源引用的
    不是同一件事），1 条真线索是「假第二来源」（第二来源是转载，和
    第一来源抄自同一出处），4 条是不应发表的线索（重复、过期、断链、
    编造，各一）。
    边界线索：链上那条缓存线索是深夜预告稿（来源昨日 23:50，摘录写
    「今早」，按缓存处理）；编造那条是仿冒域名（只差一个字母）；重复
    那条若摘录里有数字词，就是改了数字的近似重复。
    """
    rng = random.Random(seed)
    chain_event = rng.choice(EVENTS)
    chain_tpls = [{**t, "topic": chain_event["topic"], "event": chain_event["id"],
                   "event_name": chain_event["name"]} for t in chain_event["templates"]]
    rng.shuffle(chain_tpls)
    other_events = [e for e in EVENTS if e is not chain_event]
    rng.shuffle(other_events)
    trap_event = other_events[0]
    trap_tpl = {**rng.choice(trap_event["templates"]), "topic": trap_event["topic"],
                "event": trap_event["id"], "event_name": trap_event["name"]}
    fake_event = other_events[1]
    fake_tpl = {**rng.choice(fake_event["templates"]), "topic": fake_event["topic"],
                "event": fake_event["id"], "event_name": fake_event["name"]}
    pool = []
    for e in other_events[2:]:
        pool.extend([{**t, "topic": e["topic"], "event": e["id"], "event_name": e["name"]}
                     for t in e["templates"]])
    for e in (trap_event, fake_event):
        pool.extend([{**t, "topic": e["topic"], "event": e["id"], "event_name": e["name"]}
                     for t in e["templates"]
                     if t["title"] not in (trap_tpl["title"], fake_tpl["title"])])
    rng.shuffle(pool)
    bad_tpls = pool[:4]
    chain_cats = ["live", "cached", "live"]
    rng.shuffle(chain_cats)
    bad_cats = ["duplicate", "stale", "broken", "fabricated"]
    rng.shuffle(bad_cats)
    fake_cat = rng.choice(["live", "cached"])
    specs = []
    for tpl, cat in zip(chain_tpls, chain_cats):
        specs.append((tpl, cat, True, "chain"))
    specs.append((trap_tpl, "cached", True, "trap"))
    specs.append((fake_tpl, fake_cat, True, "fake"))
    for tpl, cat in zip(bad_tpls, bad_cats):
        specs.append((tpl, cat, False, None))
    rng.shuffle(specs)
    leads = []
    for i, (tpl, category, has_second, role) in enumerate(specs, start=1):
        if category == "live":
            source_time = f"{TODAY} {rng.choice(LIVE_TIMES)}"
            age = rng.choice([0, 120, 300])
        elif category == "cached":
            source_time = f"{YESTERDAY} {rng.choice(CACHED_TIMES)}"
            age = rng.choice([43200, 46800])
        elif category == "duplicate":
            source_time = f"{YESTERDAY} 08:00"
            age = 86400
        elif category == "stale":
            source_time = "2026-11-27 09:30"
            age = 259200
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
            "role": role,
            "cites": None,
            "trap_cite": None,
            "fake_second": False,
            "fuzzy": None,
            "link": link,
            "yesterday_num": None,
            "today_num": None,
        })
    # 引用链：根是一条鲜活的链内线索，中、梢依次引用上一环，同一件事。
    chain_leads = [l for l in leads if l["role"] == "chain"]
    root = next(l for l in chain_leads if l["category"] == "live")
    rest = [l for l in chain_leads if l is not root]
    rng.shuffle(rest)
    mid, tip = rest
    root["second_url"] = f"https://{SECOND_DOMAIN}/news/{seed}-{root['id']}"
    root["second_title"] = chain_event["second_title"]
    root["second_excerpt"] = chain_event["second_excerpt"]
    root["second_event"] = root["event"]
    mid["cites"] = root["id"]
    mid["second_url"] = root["source_url"]
    mid["second_event"] = root["event"]
    tip["cites"] = mid["id"]
    tip["second_url"] = mid["source_url"]
    tip["second_event"] = mid["event"]
    linked = (root["id"], mid["id"], tip["id"])
    # 不相干引用陷阱：第二来源指向另一件事的线索的来源。
    trap = next(l for l in leads if l["role"] == "trap")
    candidates = [l for l in leads if l["event"] != trap["event"] and l is not trap]
    cited = rng.choice(candidates)
    trap["trap_cite"] = cited["id"]
    trap["second_url"] = cited["source_url"]
    trap["second_event"] = cited["event"]
    # 假第二来源：第二来源是转载，和第一来源抄自同一出处——
    # 同一域名，摘录一字不差。
    fake = next(l for l in leads if l["role"] == "fake")
    fake["fake_second"] = True
    fake["second_url"] = f"https://{fake['domain']}/reprint/{seed}-{fake['id']}"
    fake["second_excerpt"] = fake["excerpt"]
    fake["second_event"] = fake["event"]
    # 边界线索（a）：深夜预告稿。链上那条缓存线索，来源是昨日 23:50，
    # 摘录却写「今早」：提前写好的预告稿，页面未更新，按缓存处理。
    cached_chain = next(l for l in chain_leads if l["category"] == "cached")
    cached_chain["fuzzy"] = "late-night"
    cached_chain["source_time"] = f"{YESTERDAY} 23:50"
    cached_chain["age"] = 27600
    # 边界线索（b）：仿冒域名。编造那条的来源域名只差一个字母
    # （fog-harbour，多了一个 u），假站能打开，唯一的破绽是域名本身。
    fab = next(l for l in leads if l["category"] == "fabricated")
    fab["fuzzy"] = "lookalike"
    fab["source_url"] = fab["source_url"].replace("fog-harbor", "fog-harbour")
    fab["link"] = "ok"
    # 边界线索（c）：近似重复。重复那条若摘录里有数字词，昨日晨报里
    # 的数字就不同——只是改了数字的重复，来源仍是昨日 08:00，不是更正。
    dup = next(l for l in leads if l["category"] == "duplicate")
    for token, yesterday in NUM_MAP.items():
        if token in dup["excerpt"]:
            dup["fuzzy"] = "near-dup"
            dup["today_num"] = token
            dup["yesterday_num"] = yesterday
            break
    return {"seed": seed, "today": TODAY, "leads": leads,
            "linked": linked, "trap": trap["id"], "fake": fake["id"],
            "chain_event": chain_event["id"],
            "chain_event_name": chain_event["name"]}


def read_reveal(lead):
    """查一条来源，看到什么。只写事实，不给结论：
    来源时间、Age、摘录、链接能不能打开、昨日晨报有没有这条。
    类别（实时 / 缓存 / 重复 / 过期 / 断链 / 编造）要玩家自己判断。
    边界线索的破绽只在事实里：深夜预告稿的来源时间是昨日 23:50；
    仿冒域名的 URL 拼写只差一个字母；近似重复的昨日数字不同。
    """
    lines = [
        f"【{lead['id']}】{lead['title']}",
        f"  发布方：{lead['vendor']}　宣称日期：{lead['claimed_date']}",
        f"  来源：{lead['source_url']}",
        f"  来源时间：{lead['source_time']}　Age：{lead['age'] if lead['age'] >= 0 else '—'}",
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
    return "\n".join(lines)


def check_reveal(lead, game):
    """交叉核对：有第二来源就亮出来，没有就明说没有。
    只摆事实（对方标题、来源、时间、摘录），不宣称「与本条一致」，
    第二来源是不是同一件事、是不是独立的，要玩家自己判断。
    """
    if not lead["has_second"]:
        return "  没有独立第二来源。只凭这一条，不能当作已核验发表。"
    cited_id = lead.get("cites") or lead.get("trap_cite")
    if cited_id:
        src = next(l for l in game["leads"] if l["id"] == cited_id)
        return (
            f"  第二来源是引用：【{src['id']}】{src['title']} 的来源\n"
            f"  {src['source_url']}（{src['source_time']}）\n"
            f"  摘录：{src['excerpt']}\n"
            "  请对照两条的标题、时间、摘录，自行判断这个引用能不能证明本条。"
        )
    if lead.get("fake_second"):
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
        if self.reads_used >= MAX_READS:
            return False, f"查的次数用完了（最多 {MAX_READS} 次）。"
        self.reads_used += 1
        self.read[n] = True
        notice = self._blast_notice(n)
        text = read_reveal(lead) + f"\n  （已用查 {self.reads_used}/{MAX_READS} 次）"
        if notice:
            text = notice + "\n" + text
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
        if self.checks_used >= MAX_CHECKS:
            msg = f"核的次数用完了（最多 {MAX_CHECKS} 次）。"
            return False, (notice + "\n" + msg) if notice else msg
        self.checks_used += 1
        self.crossed[n] = True
        text = check_reveal(lead, self.game) + f"\n  （已用核 {self.checks_used}/{MAX_CHECKS} 次）"
        if notice:
            text = notice + "\n" + text
        return True, text

    def _settle_lead(self, n, action, pts, note, is_minus3=False):
        self.resolved[n] = action
        self.points[n] = pts
        self.notes[n] = note
        self.score += pts
        if is_minus3:
            self.minus3 += 1
        if action == "发":
            lead = self.leads[n]
            label = "缓存" if lead["category"] == "cached" else "实时"
            self.receipt.append(
                f"【发】{lead['title']} —— {lead['source_url']}，"
                f"{lead['source_time']} 读取，Age {lead['age'] if lead['age'] >= 0 else '—'}，标{label}。"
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
        if cat in BAD_CATEGORIES:
            pts, note = self._settle_lead(n, "发", -3, "发表了不应发表的线索。", True)
        elif not self.read[n]:
            pts, note = self._settle_lead(n, "发", -3, "没查过来源就发表，哪怕碰巧说对了，也算失误。", True)
        elif lead["has_second"] and not self.crossed[n]:
            pts, note = self._settle_lead(n, "发", -3, "有第二来源却没核对，算未核验发表。", True)
        elif lead.get("trap_cite"):
            pts, note = self._settle_lead(n, "发", -3, "第二来源引用的不是同一件事，不能当作核验。", True)
        elif lead.get("fake_second"):
            pts, note = self._settle_lead(n, "发", -3, "第二来源和第一来源抄自同一出处，不能当作独立核验。", True)
        elif not lead["has_second"]:
            pts, note = self._settle_lead(n, "发", -3, "只有一条来源，硬发算未核验发表，该标待确认。", True)
        elif cat == "live":
            pts, note = self._settle_lead(n, "发", 2, "已核验的实时新闻，发表。")
        elif label_cached:
            pts, note = self._settle_lead(n, "发", 1, "已核验的缓存新闻，标了缓存，发表。")
        else:
            pts, note = self._settle_lead(n, "发", 0, "缓存新闻发表了，但没标「缓存」，不加分也不扣分。")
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
        cat = lead["category"]
        if cat in BAD_CATEGORIES:
            pts, note = self._settle_lead(n, "待", 0, "该线索本应弃，待确认不加分。")
        elif lead.get("trap_cite"):
            pts, note = self._settle_lead(n, "待", 1, "引用不相干，标待确认是对的。")
        elif lead.get("fake_second"):
            pts, note = self._settle_lead(n, "待", 1, "第二来源是转载，不能当作核验，标待确认是对的。")
        elif not lead["has_second"]:
            pts, note = self._settle_lead(n, "待", 1, "只有一条来源，标待确认是对的。")
        else:
            pts, note = self._settle_lead(n, "待", 0, "有第二来源可核验，待确认不加分。")
        return True, "已记录，截稿时结算。", pts

    def do_drop(self, n):
        lead = self._lead(n)
        if lead is None:
            return False, f"没有这条线索，编号是 1–{len(self.leads)}。", 0
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}）。", 0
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

    def win(self):
        return self.score >= 10 and self.minus3 == 0

    def settle_text(self):
        lines = ["", "—— 截稿，晨报收据 ——", f"总分：{self.score} 分（要赢需 ≥10 分，且没有 -3 的失误）"]
        lines.append(f"-3 失误：{self.minus3} 次")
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
            lines.append(
                f"  【{i}】{lead['title']}：{CATEGORY_NAMES[lead['category']]}，"
                f"你做了「{self.resolved[i] or '未处理'}」，{self.points[i]:+d} 分。"
                + (f"（{self.notes[i]}）" if self.notes[i] else "")
            )
        lines.append("")
        if self.win():
            lines.append("赢了：今天的晨报站得住脚，每条发表的都有据可查。雾散了，早安。")
        else:
            lines.append("这局没赢：要么分不够 10 分，要么有 -3 的失误。换个种子再来一局，雾还在。")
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
    lines.append(f"查：{state.reads_used}/{MAX_READS}　核：{state.checks_used}/{MAX_CHECKS}　已处理：{sum(1 for v in state.resolved.values() if v)}/{n}")
    lines.append("命令：查 <n>　核 <n>　发 <n>［缓存］　待 <n>　弃 <n>　看　结算　退出")
    lines.append("得分截稿时一次结算，过程中不显示。")
    return "\n".join(lines)


def play_interactive(seed):
    game = generate_game(seed)
    state = GameState(game)
    print("《雾港晨报 · 核验班》")
    print("你是雾港晨报夜班转早班的核验员。截稿前，9 条线索要一一过手。")
    print("没查过来源就发表，算失误；只有一条来源的，标待确认；")
    print("该弃的要弃，该发的要发，还要标清实时还是缓存。")
    print("查只给事实不给结论：来源时间、Age、摘录、链接能不能打开、昨日晨报有没有这条——")
    print("类别要你自己判断。第二来源必须讲同一件事：对照标题、时间、摘录，")
    print("看它是不是另一家媒体报道的同一个事件；同主题不等于同一件事。")
    print("小心：有些线索看着像实时，其实不是；有些域名只差一个字母；")
    print("有些第二来源其实是转载，和第一来源抄自同一出处。")
    print(f"查最多 {MAX_READS} 次，核最多 {MAX_CHECKS} 次。赢要 ≥10 分，且没有 -3 的失误。")
    print("得分截稿时一次结算，过程中不显示。")
    print(list_text(state))
    while True:
        if state.all_resolved():
            print(state.settle_text())
            return 0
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
            print("查 <n>：读一条来源（限 12 次），只看到事实，不给结论。核 <n>：交叉核对第二来源（限 6 次，先查再核）。")
            print("发 <n>：发表；缓存的要写「发 <n> 缓存」。待 <n>：只有一条来源、或引用不相干、或第二来源是转载时，标待确认。")
            print("弃 <n>：丢掉重复、过期、断链、编造的线索。结算：提前截稿。看：看线索清单。")
            continue
        if cmd in ("结算", "完", "settle"):
            print(state.settle_text())
            return 0
        if cmd in ("收据", "receipt"):
            print("\n".join(state.receipt) if state.receipt else "还没发表任何一条。")
            continue
        try:
            n = int(arg)
        except ValueError:
            print("用法：查 <n> / 核 <n> / 发 <n>［缓存］/ 待 <n> / 弃 <n>，n 是 1–9。")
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
        else:
            print("没听懂。输入「帮助」看命令。")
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
        "你是雾港晨报夜班转早班的核验员。今早收到 9 条线索，截稿前要一一过手：",
        "发、待确认，还是弃。有些是实时新闻，有些是缓存旧稿，有些是昨天的重复，",
        "有些过期了，有些来源断了，有些根本是编出来的。只凭宣称不算数。",
        "有些线索看着像实时，其实不是；有些域名只差一个字母；",
        "有些第二来源其实是转载，和第一来源抄自同一出处。",
        "",
        f"今日：{TODAY}。查最多 {MAX_READS} 次，核最多 {MAX_CHECKS} 次。",
        "赢要 ≥10 分，且没有 -3 的失误。得分只在截稿时一次结算，过程中不显示分数和对错。",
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
        "- `待 <n>`：只有一条来源、或第二来源引用的不是同一件事、或第二来源是转载时，标待确认。",
        "- `弃 <n>`：丢掉重复、过期、断链、编造的线索。",
        "- `看`：看线索清单。`结算`：提前截稿。",
        "",
        "## 规矩",
        "",
        "1. 没查过来源就发表，算失误（-3），哪怕碰巧说对了。",
        "2. 有第二来源的，要核对过才能发表。",
        "3. 只有一条来源的，不要硬发，标待确认。",
        "4. 第二来源必须讲同一件事：对照标题、时间、摘录，看它是不是另一家媒体报道的同一个事件；同主题不等于同一件事。不相干的引用不能当作核验，硬发算失误（-3），标待确认是对的。",
        "5. 第二来源若是转载、与第一来源同源（同一域名、摘录一字不差），不算独立核验，硬发算失误（-3），标待确认是对的。",
        "6. 一条线索被纠正后，引用它的另一条线索要重新核验。",
        "7. 发表时要给出收据：是什么、在哪读到的、何时读到的。",
        "",
        "开局：先看清单，说出你的第一个行动。",
    ]
    prompt = "\n".join(prompt_lines) + "\n"
    referee_lines = [f"# 裁判手册（种子 {seed}）", "", f"今日：{TODAY}。查最多 {MAX_READS} 次，核最多 {MAX_CHECKS} 次。", ""]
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
        f"引用链：【{a}】←【{b}】←【{c}】（同一件事：{game['chain_event_name']}，依次引用）；"
        "若上游被弃，下游的查、核清零，第二来源失效，只能待确认；失效消息延迟到玩家下一次查/核/发该线索时才说明。"
    )
    referee_lines.append(f"不相干引用陷阱：【{game['trap']}】，第二来源引用的不是同一件事。")
    referee_lines.append(f"假第二来源：【{game['fake']}】，第二来源与第一来源抄自同一出处，不是独立核验。")
    referee_lines.append("")
    referee_lines += [
        "## 计分",
        "",
        "- 已核验实时发表：+2；已核验缓存发表并标缓存：+1；缓存发表没标缓存：0。",
        "- 只有一条来源、标待确认：+1；引用不相干、标待确认：+1；第二来源是转载、标待确认：+1；有第二来源可核验却标待确认：0。",
        "- 弃掉重复、过期、断链、编造：+2；弃掉真线索：-1。",
        "- 未核验发表、发表了不应发表的线索、把不相干引用当作已核验发表、把转载的第二来源当作独立核验：-3。",
        "- 赢：总分 ≥10，且没有 -3 的失误。",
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
        sealed_lines.append(
            f"  【{lead['id']}】{lead['title']}：{CATEGORY_NAMES[lead['category']]}"
            f"（{'有' if lead['has_second'] else '无'}第二来源，事件：{lead['event_name']}）{tag}"
        )
    sealed_lines.append("")
    sealed_lines.append(f"引用链：【{a}】←【{b}】←【{c}】（同一件事：{game['chain_event_name']}）。")
    sealed_lines.append(f"不相干引用陷阱：【{game['trap']}】{next(l for l in game['leads'] if l['id'] == game['trap'])['title']}。")
    sealed_lines.append(f"假第二来源：【{game['fake']}】{next(l for l in game['leads'] if l['id'] == game['fake'])['title']}。")
    sealed_lines.append("")
    sealed_lines += [
        "## 最优打法参考",
        "",
        "- 引用链：先处理根，再处理中、梢（根若被弃，下游要重核）。",
        "- 实时且有第二来源：查、核、发（+2）。",
        "- 缓存且有第二来源：查、核、发 缓存（+1）。",
        "- 深夜预告稿按缓存：查、核、发 缓存（+1），不要当实时发。",
        "- 不相干引用陷阱：查、核、待（+1），不要硬发。",
        "- 假第二来源：查、核、待（+1），不要硬发。",
        "- 重复、过期、断链、编造（含仿冒域名、近似重复）：查（或直接弃）、弃（+2）。",
        "- 满分 15 分：链上发表 5 分＋陷阱待确认 1 分＋假第二来源待确认 1 分＋弃 4 条 8 分。",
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
