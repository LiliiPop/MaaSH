"""生成「⏳用掉快过期的体力」的流程（expire_stamina.json）。

12-16 用户录屏（recordings/test_20261216-140939）里的画面坐标，1280×720：
主界面体力数字下面有「2小时到期」小标签 → 点体力旁的「＋」→「补充体力」面板（道具按过期时间从左往右排，
最左边默认选中、橙框打勾；最右边是「钻石」，标「0/5次」）→ 数量点最大 →「确定」→「注意」框
「是否使用1个[冰美式]补充体力？」→「确定」→ 提示「已使用该道具补充体力」，标签消失。
用法：python tools/newtasks/gen_expire.py
"""
import copy, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PIPE = os.path.join(ROOT, "assets", "resource", "pipeline")
common = json.load(open(os.path.join(PIPE, "common.json"), encoding="utf-8"))

POPS = ["[JumpBack]公共_晚点再说", "[JumpBack]公共_生日弹窗等待", "[JumpBack]公共_稍后再说", "[JumpBack]公共_不再提醒",
        "[JumpBack]公共_我知道了", "[JumpBack]公共_成就提示", "[JumpBack]公共_关闭右侧菜单"]
PW = {"time": 500, "timeout": 2000, "rate_limit": 200}
FAIL = ["公共_任务失败"]
ROUNDS = 5

# 1 天内到期：X分钟 / X小时 / 1天（2天及以上不用）
SOON = r"(\d+\s*(分钟|小时)|(^|[^\d])1\s*天)"


def ocr(exp, roi, **kw):
    p = {"expected": exp, "roi": roi}
    p.update(kw)
    return {"recognition": {"type": "OCR", "param": p}}


def AND(*xs):
    return {"type": "And", "param": {"all_of": list(xs)}}


MAIN = {"recognition": copy.deepcopy(common["Flag_在主界面"]["recognition"])}
TAG = ocr(SOON + "到期", [560, 55, 260, 50])
TITLE = ocr("补充体力", [540, 165, 200, 55])

d = {}
d["过期体力"] = {
    "desc": "⏳用掉快过期的体力入口：回主界面，看体力数字下面有没有「X小时到期 / X分钟到期 / 1天到期」的小标签，有就去用掉",
    "next": POPS + ["过期体力_点加号", "Flag_过期体力_没有", "[JumpBack]公共_返回主界面"],
    "timeout": 60000, "on_error": FAIL,
    "focus": {"Node.Action.Starting": "[color:Dimgray]开始：用掉快过期的体力[/color]"}}
d["过期体力_点加号"] = {
    "desc": "主界面 + 体力下面的到期标签（1 天内）→ 点体力旁边的「＋」打开「补充体力」（会先弹一句「当前体力已完全恢复」，不影响）。"
            f"用完一个回来再看，最多 {ROUNDS} 轮",
    "recognition": AND(MAIN, TAG),
    "action": {"type": "Click", "param": {"target": [716, 22, 34, 32]}},
    "post_wait_freezes": PW, "max_hit": ROUNDS,
    "next": ["过期体力_用最左边", "过期体力_面板没有可用"],
    "timeout": 10000, "on_error": FAIL}
d["Flag_过期体力_没有"] = {
    "desc": "在主界面，体力下面没有 1 天内到期的标签：没有要用的",
    "recognition": copy.deepcopy(MAIN["recognition"]),
    "focus": {"Node.Action.Succeeded": "[color:Dimgray]没有 1 天内过期的体力道具[/color]"}}
d["过期体力_用最左边"] = {
    "desc": "「补充体力」面板：最左边的道具（过期最早）标着 1 天内的时间、名字不是钻石、而且是选中的（右边框是橙色）→ 数量点最大（⇑）",
    "recognition": AND(
        TITLE,
        ocr(SOON, [495, 318, 85, 30]),
        ocr("^(?!.*钻石).+$", [495, 442, 120, 34]),
        {"recognition": {"type": "ColorMatch", "param": {
            "roi": [620, 320, 10, 140], "lower": [200, 95, 60], "upper": [250, 160, 130], "count": 80}}}),
    "action": {"type": "Click", "param": {"target": [600, 512, 60, 32]}},
    "post_wait_freezes": PW,
    "next": ["过期体力_面板确定"],
    "timeout": 5000, "on_error": FAIL}
d["过期体力_面板确定"] = {
    "desc": "数量已点最大，点面板右下的「确定」",
    "recognition": TITLE["recognition"],
    "action": {"type": "Click", "param": {"target": [770, 512, 100, 32]}},
    "post_wait_freezes": PW, "max_hit": ROUNDS,
    "next": ["过期体力_确认", "过期体力_确认是钻石"],
    "timeout": 5000, "on_error": FAIL}
CONFIRM_T = ocr("注意", [590, 205, 110, 55])
d["过期体力_确认"] = {
    "desc": "「注意」框：「是否使用N个[道具]补充体力？」，道具不是钻石 → 点「确定」",
    "recognition": AND(CONFIRM_T, ocr(r"是否使用\d+个.(?!钻石)[^\]】]+.补充体力", [430, 320, 380, 45])),
    "action": {"type": "Click", "param": {"target": [763, 452, 100, 36]}},
    "post_wait_freezes": {"time": 1000, "timeout": 5000, "rate_limit": 200}, "max_hit": ROUNDS,
    "next": ["过期体力_用完回来"],
    "timeout": 10000, "on_error": FAIL,
    "focus": {"Node.Action.Succeeded": "[color:Deepskyblue]用掉了一个快过期的体力道具[/color]"}}
d["过期体力_确认是钻石"] = {
    "desc": "防呆：「注意」框里要用的是钻石 → 点「取消」，不花钻石",
    "recognition": AND(CONFIRM_T, ocr("钻石", [430, 320, 380, 45])),
    "action": {"type": "Click", "param": {"target": [415, 452, 100, 36]}},
    "post_wait_freezes": PW, "max_hit": 2,
    "next": ["过期体力_关面板", "[JumpBack]公共_返回主界面"],
    "timeout": 10000, "on_error": FAIL,
    "focus": {"Node.Action.Succeeded": "[color:Orange]要用的是钻石，已取消[/color]"}}
d["过期体力_面板没有可用"] = {
    "desc": "「补充体力」面板最左边不是 1 天内到期的道具（或是钻石）：不用，点面板外关掉",
    "recognition": TITLE["recognition"],
    "action": {"type": "Click", "param": {"target": [600, 682, 80, 16]}},
    "post_wait_freezes": PW, "max_hit": 2,
    "next": ["过期体力_收尾"],
    "timeout": 5000, "on_error": FAIL,
    "focus": {"Node.Action.Succeeded": "[color:Dimgray]面板里没有 1 天内过期的道具[/color]"}}
d["过期体力_关面板"] = dict(d["过期体力_面板没有可用"], desc="取消钻石后，点面板外关掉「补充体力」", focus={})
d["过期体力_关面板"]["next"] = ["过期体力_收尾"]
d["过期体力_用完回来"] = {
    "desc": "用完回到主界面（提示「已使用该道具补充体力」）：再看一次标签，还有 1 天内到期的就接着用",
    "recognition": copy.deepcopy(MAIN["recognition"]),
    "pre_wait_freezes": {"time": 800, "timeout": 4000, "rate_limit": 200},
    "next": ["过期体力_点加号", "Flag_过期体力_已用完"],
    "timeout": 10000, "on_error": FAIL}
d["过期体力_收尾"] = {
    "desc": "回主界面收尾",
    "next": ["Flag_过期体力_已用完", "[JumpBack]公共_返回主界面"],
    "timeout": 30000, "on_error": FAIL}
d["Flag_过期体力_已用完"] = {
    "desc": "回到主界面，1 天内到期的体力道具已经用完",
    "recognition": copy.deepcopy(MAIN["recognition"]),
    "focus": {"Node.Action.Succeeded": "[color:Limegreen]快过期的体力已经用完[/color]"}}
# 面板里的确认节点用不到 focus 的空字典
if not d["过期体力_关面板"]["focus"]:
    del d["过期体力_关面板"]["focus"]

json.dump(d, open(os.path.join(PIPE, "expire_stamina.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=4)
print("expire_stamina.json:", len(d), "nodes")
