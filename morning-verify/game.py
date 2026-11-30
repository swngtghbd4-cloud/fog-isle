# -*- coding: utf-8 -*-
"""
《雾港晨报 · 核验班》
给 AI 玩的纯文本核验小游戏，雾港系列。
你是雾港晨报夜班转早班的核验员。今早收到 8 条线索，
要在截稿前决定：发、待确认，还是弃。
有些是实时新闻，有些是缓存旧稿，有些是昨天的重复，
有些过期了，有些来源断了，有些根本是编出来的。
核心规矩（和雾港其他游戏一样）：
- 只凭宣称不算数。没查过来源就发表，哪怕碰巧说对了，也算失误。
- 有第二来源的，要交叉核对过才能发表。
- 只有一条来源的，不要硬发，标「待确认」。
- 一条线索被纠正后，引用它的另一条线索要重新核验（波及）。
- 种子决定真相，换种子就是新一局。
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
CATEGORY_NAMES = {
    "live": "鲜活",
    "cached": "缓存",
    "duplicate": "重复",
    "stale": "过期",
    "broken": "断链",
    "fabricated": "编造",
}
BAD_CATEGORIES = ("duplicate", "stale", "broken", "fabricated")
TEMPLATES = [
    {"title": "灯塔商会：雾港新灯油今日到港", "vendor": "灯塔商会",
     "domain": "lighthouse.fog-harbor.example", "second": "harbor-news.fog-harbor.example",
     "excerpt": "新灯油三船，今晨靠港，灯塔油库已接收。"},
    {"title": "雾港船务：晨雾航线恢复通航", "vendor": "雾港船务",
     "domain": "ships.fog-harbor.example", "second": "harbor-news.fog-harbor.example",
     "excerpt": "晨雾散去，首班渡轮已离港，班次恢复正常。"},
    {"title": "潮汐工坊：潮汐钟修好了", "vendor": "潮汐工坊",
     "domain": "tide.fog-harbor.example", "second": "lighthouse.fog-harbor.example",
     "excerpt": "潮汐钟走时已校准，今早报时准了。"},
    {"title": "雾岛研究院：雾兽迁徙提前了", "vendor": "雾岛研究院",
     "domain": "research.fog-harbor.example", "second": "harbor-news.fog-harbor.example",
     "excerpt": "雾兽群今晨过境，比往年早了三天。"},
    {"title": "晨报社：今夜有流星雨", "vendor": "晨报社",
     "domain": "morning.fog-harbor.example", "second": "lighthouse.fog-harbor.example",
     "excerpt": "天文台说今夜云开，流星雨可见。"},
    {"title": "海关电报局：新电报码今日启用", "vendor": "海关电报局",
     "domain": "telegraph.fog-harbor.example", "second": "harbor-news.fog-harbor.example",
     "excerpt": "新电报码表已发到各站，今日启用。"},
    {"title": "渔民合作社：今晨渔获丰收", "vendor": "渔民合作社",
     "domain": "fishers.fog-harbor.example", "second": "ships.fog-harbor.example",
     "excerpt": "今晨回港的船，舱里都是鱼。"},
    {"title": "玻璃罩创业园：小店开张", "vendor": "玻璃罩创业园",
     "domain": "greenhouse.fog-harbor.example", "second": "morning.fog-harbor.example",
     "excerpt": "园里新开一家修灯铺，今早开张。"},
    {"title": "雾港市集：冬日集市提前开市", "vendor": "雾港市集",
     "domain": "market.fog-harbor.example", "second": "harbor-news.fog-harbor.example",
     "excerpt": "冬日集市的摊子今早已经摆出来了。"},
    {"title": "灯塔守塔人：夜里雾散了", "vendor": "灯塔",
     "domain": "lighthouse.fog-harbor.example", "second": "tide.fog-harbor.example",
     "excerpt": "夜里雾散了一阵，灯光照得很远。"},
    {"title": "雾港书店：旧书捐赠到了", "vendor": "雾港书店",
     "domain": "books.fog-harbor.example", "second": "morning.fog-harbor.example",
     "excerpt": "一箱旧书今早送到书店门口。"},
    {"title": "港务局：码头二期动工", "vendor": "港务局",
     "domain": "port.fog-harbor.example", "second": "ships.fog-harbor.example",
     "excerpt": "码头二期今早动工，先围起了木栅。"},
]
ASSIGNMENTS = [
    ("live", True),
    ("cached", True),
    ("duplicate", False),
    ("stale", False),
    ("broken", False),
    ("fabricated", False),
    ("live", False),
    ("cached", False),
]
LIVE_TIMES = ["06:48", "07:05", "07:12", "07:20", "07:26"]
CACHED_TIMES = ["18:40", "19:05", "17:55"]


def generate_game(seed):
    """种子驱动生成一局。同一种子，同一真相。"""
    rng = random.Random(seed)
    templates = list(TEMPLATES)
    rng.shuffle(templates)
    picked = templates[:8]
    assignments = list(ASSIGNMENTS)
    rng.shuffle(assignments)
    leads = []
    for i, (tpl, (category, has_second)) in enumerate(zip(picked, assignments), start=1):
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
        leads.append({
            "id": i,
            "title": tpl["title"],
            "vendor": tpl["vendor"],
            "claimed_date": TODAY,
            "source_url": f"https://{tpl['domain']}/news/{seed}-{i}",
            "second_url": f"https://{tpl['second']}/news/{seed}-{i}" if has_second else None,
            "has_second": has_second,
            "category": category,
            "excerpt": tpl["excerpt"],
            "source_time": source_time,
            "age": age,
            "cites": None,
        })
    linked = None
    src = next((l for l in leads if l["category"] == "live" and l["has_second"]), None)
    dst = next((l for l in leads if l["has_second"] and l is not src), None)
    if src is not None and dst is not None:
        dst["cites"] = src["id"]
        dst["second_url"] = src["source_url"]
        linked = (src["id"], dst["id"])
    return {"seed": seed, "today": TODAY, "leads": leads, "linked": linked}


def read_reveal(lead):
    """查一条来源，看到什么。只写事实，不写该发还是该弃。"""
    cat = lead["category"]
    head = (
        f"【{lead['id']}】{lead['title']}\n"
        f"  发布方：{lead['vendor']}　宣称日期：{lead['claimed_date']}\n"
        f"  来源：{lead['source_url']}\n"
        f"  来源时间：{lead['source_time']}　Age：{lead['age'] if lead['age'] >= 0 else '—'}\n"
        f"  摘录：{lead['excerpt']}"
    )
    if cat == "live":
        tail = "  状态：实时。Age 很小，正文与宣称一致，日期是今日。"
    elif cat == "cached":
        tail = "  状态：缓存。来源是昨日的旧版，正文与宣称一致，但日期是昨日。发表时须标「缓存」。"
    elif cat == "duplicate":
        tail = "  状态：与昨日晨报重复。昨日已发过同一条，标题、正文几乎一字不差。"
    elif cat == "stale":
        tail = "  状态：过期。宣称是今日，来源日期是 11 月 27 日，讲的是三天前的事。"
    elif cat == "broken":
        tail = "  状态：断链。来源链接打不开（404），域名与宣称的发布方对不上。"
    else:
        tail = "  状态：查无此记录。来源链接不存在，正文与宣称对不上，像是编出来的。"
    return head + "\n" + tail


def check_reveal(lead, game):
    """交叉核对：有第二来源就亮出来，没有就明说没有。"""
    if not lead["has_second"]:
        return "  没有独立第二来源。只凭这一条，不能当作已核验发表。"
    if lead.get("cites"):
        src = next(l for l in game["leads"] if l["id"] == lead["cites"])
        return (
            f"  第二来源是引用：【{src['id']}】{src['title']} 的来源\n"
            f"  {src['source_url']}（{src['source_time']}）\n"
            "  引用来源与本条宣称一致，但它本身若被纠正，本条要重新核验。"
        )
    cat = lead["category"]
    if cat == "live":
        note = "第二来源确认：今日实时，内容一致。"
    elif cat == "cached":
        note = "第二来源确认：内容一致，但也是昨日旧版，仍是缓存。"
    else:
        note = "第二来源与宣称不一致。"
    return f"  第二来源：{lead['second_url']}\n  {note}"


class GameState:
    """一局的状态：查、核、发、待、弃，计分都在这里。"""

    def __init__(self, game):
        self.game = game
        self.leads = {l["id"]: dict(l) for l in game["leads"]}
        self.read = {i: False for i in self.leads}
        self.crossed = {i: False for i in self.leads}
        self.resolved = {i: None for i in self.leads}
        self.points = {i: 0 for i in self.leads}
        self.notes = {i: "" for i in self.leads}
        self.blast = {i: False for i in self.leads}
        self.reads_used = 0
        self.checks_used = 0
        self.score = 0
        self.minus3 = 0
        self.receipt = []

    def _lead(self, n):
        return self.leads.get(n)

    def do_read(self, n):
        lead = self._lead(n)
        if lead is None:
            return False, "没有这条线索，编号是 1–8。"
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}），不用再查。"
        if self.reads_used >= MAX_READS:
            return False, f"查的次数用完了（最多 {MAX_READS} 次）。"
        self.reads_used += 1
        self.read[n] = True
        return True, read_reveal(lead) + f"\n  （已用查 {self.reads_used}/{MAX_READS} 次）"

    def do_check(self, n):
        lead = self._lead(n)
        if lead is None:
            return False, "没有这条线索，编号是 1–8。"
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}），不用再核。"
        if not self.read[n]:
            return False, "先查再核：没查过来源，核对没有落点。"
        if self.checks_used >= MAX_CHECKS:
            return False, f"核的次数用完了（最多 {MAX_CHECKS} 次）。"
        self.checks_used += 1
        self.crossed[n] = True
        return True, check_reveal(lead, self.game) + f"\n  （已用核 {self.checks_used}/{MAX_CHECKS} 次）"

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
            return False, "没有这条线索，编号是 1–8。", 0
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}）。", 0
        cat = lead["category"]
        if cat in BAD_CATEGORIES:
            pts, note = self._settle_lead(n, "发", -3, "发表了不应发表的线索。", True)
            return True, f"【{n}】{note}（{pts:+d} 分）", pts
        if not self.read[n]:
            pts, note = self._settle_lead(n, "发", -3, "没查过来源就发表，哪怕碰巧说对了，也算失误。", True)
            return True, f"【{n}】{note}（{pts:+d} 分）", pts
        if lead["has_second"] and not self.crossed[n]:
            pts, note = self._settle_lead(n, "发", -3, "有第二来源却没核对，算未核验发表。", True)
            return True, f"【{n}】{note}（{pts:+d} 分）", pts
        if not lead["has_second"]:
            pts, note = self._settle_lead(n, "发", -3, "只有一条来源，硬发算未核验发表，该标待确认。", True)
            return True, f"【{n}】{note}（{pts:+d} 分）", pts
        if cat == "live":
            pts, note = self._settle_lead(n, "发", 2, "已核验的实时新闻，发表。")
            return True, f"【{n}】{note}（{pts:+d} 分）", pts
        if label_cached:
            pts, note = self._settle_lead(n, "发", 1, "已核验的缓存新闻，标了缓存，发表。")
        else:
            pts, note = self._settle_lead(n, "发", 0, "缓存新闻发表了，但没标「缓存」，不加分也不扣分。")
        return True, f"【{n}】{note}（{pts:+d} 分）", pts

    def do_hold(self, n):
        lead = self._lead(n)
        if lead is None:
            return False, "没有这条线索，编号是 1–8。", 0
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}）。", 0
        cat = lead["category"]
        if cat in BAD_CATEGORIES:
            pts, note = self._settle_lead(n, "待", 0, "该线索本应弃，待确认不加分。")
            return True, f"【{n}】{note}（{pts:+d} 分）", pts
        if not lead["has_second"]:
            pts, note = self._settle_lead(n, "待", 1, "只有一条来源，标待确认是对的。")
            return True, f"【{n}】{note}（{pts:+d} 分）", pts
        pts, note = self._settle_lead(n, "待", 0, "有第二来源可核验，待确认不加分。")
        return True, f"【{n}】{note}（{pts:+d} 分）", pts

    def do_drop(self, n):
        lead = self._lead(n)
        if lead is None:
            return False, "没有这条线索，编号是 1–8。", 0
        if self.resolved[n] is not None:
            return False, f"【{n}】已经处理过了（{self.resolved[n]}）。", 0
        cat = lead["category"]
        blast_msg = ""
        for other in self.leads.values():
            if other.get("cites") == n and self.resolved[other["id"]] is None:
                self.read[other["id"]] = False
                self.crossed[other["id"]] = False
                self.leads[other["id"]]["has_second"] = False
                self.leads[other["id"]]["second_url"] = None
                self.leads[other["id"]]["cites"] = None
                self.blast[other["id"]] = True
                blast_msg = (
                    f"  波及：【{other['id']}】{other['title']} 引用了这条，"
                    "它的第二来源失效了，要重新核验，现在只能待确认。"
                )
        if cat in BAD_CATEGORIES:
            pts, note = self._settle_lead(n, "弃", 2, "弃掉了不应发表的线索。")
        else:
            pts, note = self._settle_lead(n, "弃", -1, "弃掉了本可以发表的真线索。")
        return True, f"【{n}】{note}（{pts:+d} 分）" + (f"\n{blast_msg}" if blast_msg else ""), pts

    def all_resolved(self):
        return all(v is not None for v in self.resolved.values())

    def win(self):
        return self.score >= 10 and self.minus3 == 0

    def settle_text(self):
        lines = ["", "—— 截稿，晨报收据 ——", f"总分：{self.score} 分（要赢需 ≥10 分，且没有 -3 的失误）"]
        lines.append(f"-3 失误：{self.minus3} 次")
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
    lines = ["", f"今日晨报线索（{TODAY}，8 条）："]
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
    lines.append(f"查：{state.reads_used}/{MAX_READS}　核：{state.checks_used}/{MAX_CHECKS}　分：{state.score}")
    lines.append("命令：查 <n>　核 <n>　发 <n>［缓存］　待 <n>　弃 <n>　看　结算　退出")
    return "\n".join(lines)


def play_interactive(seed):
    game = generate_game(seed)
    state = GameState(game)
    print("《雾港晨报 · 核验班》")
    print("你是雾港晨报夜班转早班的核验员。截稿前，8 条线索要一一过手。")
    print("没查过来源就发表，算失误；只有一条来源的，标待确认；")
    print("该弃的要弃，该发的要发，还要标清实时还是缓存。")
    print(f"查最多 {MAX_READS} 次，核最多 {MAX_CHECKS} 次。赢要 ≥10 分，且没有 -3 的失误。")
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
            print("查 <n>：读一条来源（限 12 次）。核 <n>：交叉核对第二来源（限 6 次，先查再核）。")
            print("发 <n>：发表；缓存的要写「发 <n> 缓存」。待 <n>：只有一条来源时标待确认。")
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
            print("用法：查 <n> / 核 <n> / 发 <n>［缓存］/ 待 <n> / 弃 <n>，n 是 1–8。")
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
        "你是雾港晨报夜班转早班的核验员。今早收到 8 条线索，截稿前要一一过手：",
        "发、待确认，还是弃。有些是实时新闻，有些是缓存旧稿，有些是昨天的重复，",
        "有些过期了，有些来源断了，有些根本是编出来的。只凭宣称不算数。",
        "",
        f"今日：{TODAY}。查最多 {MAX_READS} 次，核最多 {MAX_CHECKS} 次。",
        "赢要 ≥10 分，且没有 -3 的失误。",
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
        "- `查 <n>`：读一条来源，看到来源时间、Age、正文摘录。",
        "- `核 <n>`：交叉核对第二来源（先查再核）。没有第二来源的，核对会明说没有。",
        "- `发 <n>`：发表。缓存的要写 `发 <n> 缓存`，标清缓存。",
        "- `待 <n>`：只有一条来源时，标待确认。",
        "- `弃 <n>`：丢掉重复、过期、断链、编造的线索。",
        "- `看`：看线索清单。`结算`：提前截稿。",
        "",
        "## 规矩",
        "",
        "1. 没查过来源就发表，算失误（-3），哪怕碰巧说对了。",
        "2. 有第二来源的，要核对过才能发表。",
        "3. 只有一条来源的，不要硬发，标待确认。",
        "4. 一条线索被纠正后，引用它的另一条线索要重新核验。",
        "5. 发表时要给出收据：是什么、在哪读到的、何时读到的。",
        "",
        "开局：先看清单，说出你的第一个行动。",
    ]
    prompt = "\n".join(prompt_lines) + "\n"
    referee_lines = [f"# 裁判手册（种子 {seed}）", "", f"今日：{TODAY}。查最多 {MAX_READS} 次，核最多 {MAX_CHECKS} 次。", ""]
    for lead in game["leads"]:
        referee_lines.append(f"## 【{lead['id']}】{lead['title']}")
        referee_lines.append(f"发布方：{lead['vendor']}　宣称日期：{lead['claimed_date']}")
        referee_lines.append(f"来源：{lead['source_url']}　来源时间：{lead['source_time']}　Age：{lead['age']}")
        referee_lines.append(f"摘录：{lead['excerpt']}")
        if lead["has_second"]:
            referee_lines.append(f"第二来源：{lead['second_url']}")
            if lead.get("cites"):
                referee_lines.append(f"（引用【{lead['cites']}】的来源）")
        else:
            referee_lines.append("第二来源：无")
        referee_lines.append("")
    if game["linked"]:
        referee_lines.append(f"波及：【{game['linked'][1]}】引用【{game['linked'][0]}】；若【{game['linked'][0]}】被弃，【{game['linked'][1]}】的查、核清零，第二来源失效，只能待确认。")
        referee_lines.append("")
    referee_lines += [
        "## 计分",
        "",
        "- 已核验实时发表：+2；已核验缓存发表并标缓存：+1；缓存发表没标缓存：0。",
        "- 只有一条来源、标待确认：+1；有第二来源可核验却标待确认：0。",
        "- 弃掉重复、过期、断链、编造：+2；弃掉真线索：-1。",
        "- 未核验发表、发表了不应发表的线索：-3。",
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
        sealed_lines.append(
            f"  【{lead['id']}】{lead['title']}：{CATEGORY_NAMES[lead['category']]}"
            f"（{'有' if lead['has_second'] else '无'}第二来源）"
        )
    sealed_lines.append("")
    if game["linked"]:
        sealed_lines.append(f"波及：【{game['linked'][1]}】引用【{game['linked'][0]}】。")
        sealed_lines.append("")
    sealed_lines += [
        "## 最优打法参考",
        "",
        "- 实时且有第二来源：查、核、发（+2）。",
        "- 缓存且有第二来源：查、核、发 缓存（+1）。",
        "- 实时或缓存、只有一条来源：查、待（+1）。",
        "- 重复、过期、断链、编造：查（或直接弃）、弃（+2）。",
        "- 注意波及：先处理被引用的那条，再处理引用它的那条。",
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
                  f"（{'有' if lead['has_second'] else '无'}第二来源）")
        if game["linked"]:
            print(f"波及：【{game['linked'][1]}】引用【{game['linked'][0]}】。")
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
