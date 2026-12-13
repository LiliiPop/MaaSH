"""生成「📷拍照刷成就」的流程（photo.json）。

成就「日常点滴 → 与他留念 N（使用拍照功能 X 次）」按拍照次数算。用户定（12-12）：只为成就，拍到满为止。
做法：先看成就进度，没满就进课后出行 →「留念」→ 连拍 SHOTS 张（每张：快门 → 重新拍摄），出来再看一次进度，满了结束。
流程里不能做算术，所以按「一轮 SHOTS 张 + 回去复查」循环，最多 MAX_ROUNDS 轮。
画面坐标来自 12-12 用户录屏（recordings/test_20261212-023454）和用户的成就页截图，1280×720。
用法：python tools/newtasks/gen_photo.py
12-13：实测第一版点开菜单后就结束了（菜单节点没写成 JumpBack），已改；任务先不放进 interface.json，等再录屏核对后再上。
"""
import copy, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PIPE = os.path.join(ROOT, "assets", "resource", "pipeline")
jiaqi = json.load(open(os.path.join(PIPE, "jiaqi.json"), encoding="utf-8"))

SHOTS = 20
MAX_ROUNDS = 60
POPS = ["[JumpBack]公共_晚点再说", "[JumpBack]公共_生日弹窗等待", "[JumpBack]公共_稍后再说", "[JumpBack]公共_不再提醒",
        "[JumpBack]公共_我知道了", "[JumpBack]公共_出行邀约下次", "[JumpBack]公共_剧情我愿意"]
PW = {"time": 500, "timeout": 2000, "rate_limit": 200}
FAIL = ["公共_任务失败"]


def ocr(exp, roi):
    return {"recognition": {"type": "OCR", "param": {"expected": exp, "roi": roi}}}


d = {}
# ---------- 看成就 ----------
d["拍照"] = {
    "desc": "📷拍照刷成就入口：先看成就「与他留念」这一档满没满；满了就结束，没满去课后出行「留念」连拍，拍完再回来看",
    "next": ["拍照_看成就"],
    "focus": {"Node.Action.Starting": "[color:Dimgray]开始：拍照刷成就（拍到「与他留念」这一档满为止）[/color]"}}
d["拍照_看成就"] = {
    "desc": "回主界面 → 右下菜单开关 →「成就」→「日常点滴」→ 往下翻找「与他留念」那一行",
    "next": POPS + ["拍照_成就_找行", "[JumpBack]拍照_成就_点日常点滴", "[JumpBack]拍照_成就_点成就", "[JumpBack]拍照_成就_开菜单",
                    "[JumpBack]公共_返回主界面"],
    "timeout": 40000, "on_error": FAIL}
d["拍照_成就_开菜单"] = {
    "desc": "主界面（全景主题）右下角的花形开关：点开后右侧出现「编队 / 成就 / 笔记 / 手偶…」菜单（录屏 a_119→a_121）",
    "recognition": {"type": "And", "param": {"all_of": [
        {"recognition": {"type": "TemplateMatch", "param": {"template": "photo/主界面_菜单开关.png", "roi": [1170, 615, 100, 95], "threshold": 0.7}}},
        ocr("社交|练习", [940, 640, 260, 55])], "box_index": 0}},
    "action": {"type": "Click"}, "post_wait_freezes": PW, "max_hit": MAX_ROUNDS + 5}
d["拍照_成就_点成就"] = {
    "desc": "主界面右侧菜单里的「成就」",
    "recognition": {"type": "OCR", "param": {"expected": "^成就", "roi": [1110, 290, 140, 55]}},
    "action": {"type": "Click"}, "post_wait_freezes": PW, "max_hit": MAX_ROUNDS + 5}
d["拍照_成就_点日常点滴"] = {
    "desc": "成就房间（左上「成就」）：点墙上的「日常点滴」相框",
    "recognition": {"type": "OCR", "param": {"expected": "日常点滴", "roi": [380, 400, 220, 80]}},
    "action": {"type": "Click"}, "pre_wait_freezes": PW, "post_wait_freezes": PW, "max_hit": MAX_ROUNDS + 5}
LIST = ocr("日常点滴|记录生命中的鲜活时刻", [130, 100, 300, 140])
d["拍照_成就_找行"] = {
    "desc": "日常点滴列表：找「与他留念」那一行（标题在左，进度「67/100」在右）",
    "recognition": {"type": "And", "param": {"all_of": [LIST, ocr("^与他留念", [130, 250, 420, 420])], "box_index": 1}},
    "action": "DoNothing", "pre_wait_freezes": PW, "timeout": 5000,
    "next": ["拍照_成就_满了", "拍照_成就_没满"], "on_error": ["拍照_成就_读不出"]}
d["拍照_成就_翻页"] = {
    "desc": "日常点滴列表里还没看到「与他留念」：往上滑一屏（整个任务最多滑 200 次）",
    "recognition": LIST["recognition"],
    "action": {"type": "Swipe", "param": {"begin": [620, 560, 40, 30], "end": [620, 290, 40, 30], "duration": 600}},
    "post_wait_freezes": {"time": 600, "timeout": 3000, "rate_limit": 200}, "max_hit": 200}
d["拍照_看成就"]["next"].insert(len(POPS) + 1, "[JumpBack]拍照_成就_翻页")
PROG = "拍照_成就_找行"
d["拍照_成就_满了"] = {
    "desc": "这一行的进度两边相等（如 100/100），或者变成了「领取」：这一档满了",
    "recognition": {"type": "Or", "param": {"any_of": [
        {"recognition": {"type": "OCR", "param": {"expected": "^(\\d+)\\s*/\\s*\\1(?!\\d)", "roi": PROG, "roi_offset": [840, -20, 120, 50]}}},
        {"recognition": {"type": "OCR", "param": {"expected": "领\\s*取|已完成", "roi": PROG, "roi_offset": [840, -20, 120, 50]}}}]}},
    "action": "DoNothing", "next": ["Flag_拍照完成"]}
d["拍照_成就_没满"] = {
    "desc": "进度还没满（如 67/100）：去拍",
    "recognition": {"type": "OCR", "param": {"expected": "\\d+\\s*/\\s*\\d+", "roi": PROG, "roi_offset": [840, -20, 120, 50]}},
    "action": "DoNothing", "next": ["拍照_去拍"],
    "focus": {"Node.Action.Succeeded": "[color:Dimgray]成就「与他留念」还没满，去拍 " + str(SHOTS) + " 张[/color]"}}
d["拍照_成就_读不出"] = {
    "desc": "找到「与他留念」但读不出进度",
    "next": FAIL,
    "focus": {"Node.Action.Succeeded": "[color:Red]拍照：成就里读不出「与他留念」的进度[/color]"}}
d["Flag_拍照完成"] = {
    "desc": "成就「与他留念」这一档已满",
    "next": ["公共_返回主界面"],
    "focus": {"Node.Action.Succeeded": "[color:Limegreen]拍照：成就「与他留念」这一档已满[/color]"}}

# ---------- 去课后出行拍 ----------
d["拍照_去拍"] = {
    "desc": "回主界面 → 校园 → 出行（课后出行页）",
    "anchor": {"校园下一步": "拍照_点出行", "校园跳过": "拍照_没有出行"},
    "next": POPS + ["校园_主界面进校园", "校园_主界面进校园_默认", "[JumpBack]公共_返回主界面"],
    "timeout": 60000, "on_error": FAIL}
n = copy.deepcopy(jiaqi["佳期_点出行"])
n["desc"] = "校园右下角「出行」（同 佳期_点出行）：进课后出行页。每轮拍完都要再进一次，所以不限次数（总轮数由「拍照_退出相机」限制）"
n.pop("max_hit", None)
n["next"] = ["拍照_课后出行"]
d["拍照_点出行"] = n
d["拍照_没有出行"] = {
    "desc": "校园里没有「出行」按钮", "next": FAIL,
    "focus": {"Node.Action.Succeeded": "[color:Red]校园里找不到「出行」，拍照跑不了[/color]"}}
d["拍照_课后出行"] = {
    "desc": "课后出行页：处理邀约 / 随机对话弹窗后点底栏「留念」",
    "next": POPS + ["[JumpBack]出行_对话回复", "[JumpBack]出行_去赴约", "拍照_点留念"],
    "timeout": 20000, "on_error": FAIL}
d["拍照_点留念"] = {
    "desc": "课后出行页底栏「留念」（相机图标，字在 y≈690）",
    "recognition": {"type": "And", "param": {"all_of": [ocr("课后出行", [89, 2, 212, 76]), ocr("^留念$", [780, 668, 100, 42])], "box_index": 1}},
    "action": {"type": "Click", "param": {"target_offset": [0, -45, 0, 5]}},
    "post_wait_freezes": PW, "timeout": 15000,
    "next": ["拍照_快门_1"], "on_error": FAIL}
CAM = {"type": "And", "param": {"all_of": [ocr("普通", [1065, 25, 90, 45]), ocr("实景", [1145, 25, 100, 45])]}}
for i in range(1, SHOTS + 1):
    d[f"拍照_快门_{i}"] = {
        "desc": f"相机（右上「普通 / 实景」）：按右边快门（第 {i}/{SHOTS} 张）",
        "recognition": CAM,
        "action": {"type": "Click", "param": {"target": [1160, 330, 60, 60]}},
        "post_wait_freezes": {"time": 500, "timeout": 3000, "rate_limit": 200}, "timeout": 10000,
        "next": [f"拍照_重拍_{i}"], "on_error": FAIL}
    d[f"拍照_重拍_{i}"] = {
        "desc": "拍好后出现「重新拍摄 / 编辑照片」：点「重新拍摄」回到相机（不保存、不编辑）",
        "recognition": {"type": "OCR", "param": {"expected": "重新拍摄", "roi": [415, 598, 190, 52]}},
        "action": {"type": "Click"}, "post_wait_freezes": PW, "timeout": 10000,
        "next": [f"拍照_快门_{i + 1}" if i < SHOTS else "拍照_退出相机"], "on_error": FAIL}
d["拍照_退出相机"] = {
    "desc": f"一轮 {SHOTS} 张拍完：点左上返回退出相机，回去看成就进度（最多 {MAX_ROUNDS} 轮）",
    "recognition": CAM,
    "action": {"type": "Click", "param": {"target": [40, 20, 45, 45]}},
    "post_wait_freezes": PW, "max_hit": MAX_ROUNDS, "timeout": 10000,
    "next": ["拍照_看成就"], "on_error": FAIL,
    "focus": {"Node.Action.Succeeded": f"[color:Dimgray]拍照：这一轮 {SHOTS} 张拍完，回去看成就进度[/color]"}}

open(os.path.join(PIPE, "photo.json"), "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=4) + "\n")
print("写入 photo.json", len(d), "个节点")
