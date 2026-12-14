"""生成「💧日常喝水打卡」「📤发布作品」的流程（drink.json、post_work.json）。

12-12 用户录屏（recordings/test_20261212-023454、test_20261212-024304）里的画面坐标，1280×720。
两个任务都从主界面底栏「社交」进手机，入口识别照搬手偶剧场的「剧场_主界面点社交_全景 / _默认」。
用法：python tools/newtasks/gen_social.py
"""
import copy, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PIPE = os.path.join(ROOT, "assets", "resource", "pipeline")
theater = json.load(open(os.path.join(PIPE, "theater.json"), encoding="utf-8"))

POPS = ["[JumpBack]公共_晚点再说", "[JumpBack]公共_生日弹窗等待", "[JumpBack]公共_稍后再说", "[JumpBack]公共_不再提醒",
        "[JumpBack]公共_我知道了", "[JumpBack]公共_出行邀约下次", "[JumpBack]公共_剧情我愿意"]
PW = {"time": 500, "timeout": 2000, "rate_limit": 200}
FAIL = ["公共_任务失败"]


def ocr(exp, roi):
    return {"recognition": {"type": "OCR", "param": {"expected": exp, "roi": roi}}}


def social_entry(prefix, after):
    d = {}
    for kind in ("全景", "默认"):
        src = theater[f"剧场_主界面点社交_{kind}"]
        n = {k: copy.deepcopy(v) for k, v in src.items() if k != "next"}
        n["desc"] = f"主界面进「社交」（照搬手偶剧场的同名节点）：{src.get('desc', '')}"
        n["next"] = [after]
        d[f"{prefix}_点社交_{kind}"] = n
    return d


# ---------------- 💧日常喝水打卡 ----------------
MEN = ["艾因", "路辰", "罗夏", "司岚", "叶瑄"]          # 「让他提醒」弹窗里从左到右的顺序（录屏 a_040）
AVATAR_X = [362, 507, 648, 797, 940]                     # 头像中心 x，y≈358

drink = {}
drink["喝水"] = {
    "desc": "💧日常喝水打卡入口：回主界面 → 社交 → 「日常喝水」页签 → 打卡。没勾男主：打一次；勾了男主：每人打一次（挨个把提醒人换成他再打卡）。今天已经打过卡就不再打",
    "next": POPS + ["喝水_点社交_全景", "喝水_点社交_默认", "[JumpBack]公共_返回主界面"],
    "timeout": 30000, "on_error": FAIL,
    "focus": {"Node.Action.Starting": "[color:Dimgray]开始：日常喝水打卡[/color]"}}
drink.update(social_entry("喝水", "喝水_社交页"))
drink["喝水_社交页"] = {
    "desc": "社交页：先切到「日常喝水」页签。勾了男主：从勾选里的第一位开始挨个换人打卡（今天已经打过、次数满了也照样打：先加次数）。没勾男主：今天打过卡就结束，没打过就打一次",
    "next": ["[JumpBack]喝水_切喝水页", "[JumpBack]公共_获得奖励", "[JumpBack]公共_点击空白继续",
             ] + [f"喝水_轮_{m}" for m in MEN] + ["Flag_喝水完成", "喝水_打卡"],
    "timeout": 15000, "on_error": FAIL}
drink["喝水_切喝水页"] = {
    "desc": "社交页停在「观影券」页签（右边是三条观影任务）：点上面的「日常喝水」页签",
    "recognition": {"type": "And", "param": {"all_of": [
        ocr("日常喝水", [320, 200, 180, 60]),
        ocr("观看一次他人的视频|点赞一次他人的视频|评论一次他人的视频", [150, 370, 500, 190])]}},
    "action": {"type": "Click", "param": {"target": [345, 210, 130, 40]}},
    "post_wait_freezes": PW, "max_hit": 3}
MAIN = ocr("今日喝水", [160, 262, 140, 42])
drink["Flag_喝水完成"] = {
    "desc": "（只在没勾男主时用到）「今日喝水 a/b ml」a=b（打满了），或者右边出现「撤回」（今天已经打过卡）：今天做过了，不再打",
    "recognition": {"type": "And", "param": {"all_of": [MAIN, {"recognition": {"type": "Or", "param": {"any_of": [
        ocr("^(\\d+)\\s*/\\s*\\1(?!\\d)", [295, 262, 140, 42]),
        ocr("^撤回$", [478, 262, 80, 42])]}}}]}},
    "pre_wait_freezes": PW,
    "next": ["[JumpBack]质检_喝水打卡完", "公共_返回主界面"],
    "focus": {"Node.Action.Succeeded": "[color:Limegreen]日常喝水今天已打卡[/color]"}}
drink["喝水_打卡"] = {
    "desc": "喝水页左下「打卡」（杯子图标，下面是「打卡」两个字）：点图标",
    "recognition": {"type": "And", "param": {"all_of": [MAIN, ocr("^打卡$", [215, 572, 80, 36])], "box_index": 1}},
    "action": {"type": "Click", "param": {"target_offset": [5, -35, -10, 0]}},
    "post_wait_freezes": {"time": 1000, "timeout": 5000, "rate_limit": 200},
    "max_hit": 1, "timeout": 10000,
    "next": ["[JumpBack]公共_获得奖励", "[JumpBack]公共_点击空白继续", "Flag_喝水完成"],
    "on_error": FAIL,
    "focus": {"Node.Action.Succeeded": "[color:Dimgray]日常喝水：打卡[/color]"}}

# 勾选的男主每人打一次卡（用户 12-13：「勾选的男主每天都要打卡一遍」）
# 每位：设置里把提醒人换成他（已经是他就不换）→ 保存（打过卡会弹「重新计算」，点确定）→ 返回 → 打卡 → 下一位。
# 顺序固定 艾因→路辰→罗夏→司岚→叶瑄，只走勾选的人（没勾的人的节点是 enabled:false，next 里会跳过）。
BTN = [455, 260, 210, 46]  # 设置页「让X 提醒」按钮
SETTING = ocr("打卡提醒|每日喝水总量", [160, 262, 260, 110])
BACK = {"type": "Click", "param": {"target": [180, 580, 45, 45]}}
for i, m in enumerate(MEN):
    later = MEN[i + 1:]
    drink[f"喝水_轮_{m}"] = {
        "enabled": False,
        "desc": f"选项里勾了{m}才启用：轮到{m}，先点右上「设置」把提醒的人换成他",
        "recognition": {"type": "And", "param": {"all_of": [MAIN, ocr("^设置$", [595, 262, 70, 42])], "box_index": 1}},
        "action": {"type": "Click"}, "pre_wait_freezes": PW, "post_wait_freezes": PW, "timeout": 10000,
        "next": [f"喝水_已是_{m}", f"喝水_换成_{m}"], "on_error": FAIL}
    drink[f"喝水_已是_{m}"] = {
        "desc": f"设置页按钮已经是「让{m} 提醒」：不用换，返回去打卡",
        "recognition": {"type": "OCR", "param": {"expected": f"让\\s*{m}", "roi": BTN}},
        "action": BACK, "post_wait_freezes": PW, "timeout": 8000,
        "next": [f"喝水_去打卡_{m}"], "on_error": FAIL}
    drink[f"喝水_换成_{m}"] = {
        "desc": "设置页「让X 提醒」按钮：点开「让他提醒」弹窗",
        "recognition": {"type": "OCR", "param": {"expected": "^让", "roi": BTN}},
        "action": {"type": "Click", "param": {"target": [470, 266, 180, 36]}},
        "post_wait_freezes": PW, "timeout": 8000,
        "next": [f"喝水_选_{m}"], "on_error": FAIL}
    drink[f"喝水_选_{m}"] = {
        "desc": f"「让他提醒」弹窗：点{m}的头像（从左数第 {i + 1} 个）",
        "recognition": {"type": "OCR", "param": {"expected": "让他提醒|负责日常喝水提醒", "roi": [430, 190, 430, 90]}},
        "action": {"type": "Click", "param": {"target": [AVATAR_X[i] - 30, 330, 60, 55]}},
        "post_wait_freezes": PW, "timeout": 8000,
        "next": [f"喝水_选好_{m}"], "on_error": FAIL}
    drink[f"喝水_选好_{m}"] = {
        "desc": "弹窗里点「确定」",
        "recognition": {"type": "OCR", "param": {"expected": "确\\s*定", "roi": [745, 460, 185, 50]}},
        "action": {"type": "Click"}, "post_wait_freezes": PW, "timeout": 8000,
        "next": [f"喝水_保存_{m}"], "on_error": FAIL}
    drink[f"喝水_保存_{m}"] = {
        "desc": f"设置页按钮已变成「让{m} 提醒」：点下面的「确定」保存",
        "recognition": {"type": "OCR", "param": {"expected": f"让\\s*{m}", "roi": BTN}},
        "action": {"type": "Click", "param": {"target": [436, 576, 205, 46]}},
        "post_wait_freezes": PW, "timeout": 8000,
        "next": ["[JumpBack]喝水_重算确定", f"喝水_设置返回_{m}", f"喝水_已回喝水页_{m}"], "on_error": FAIL,
        "focus": {"Node.Action.Succeeded": f"[color:Dimgray]日常喝水：改成让{m}提醒[/color]"}}
    drink[f"喝水_设置返回_{m}"] = {
        "desc": "保存后还停在设置页：点左下返回箭头回到喝水页",
        "recognition": SETTING["recognition"],
        "action": BACK, "pre_wait_freezes": PW, "post_wait_freezes": PW, "timeout": 8000,
        "next": [f"喝水_去打卡_{m}"], "on_error": FAIL}
    drink[f"喝水_已回喝水页_{m}"] = {
        "desc": "保存后直接回到了喝水页",
        "recognition": MAIN["recognition"], "action": "DoNothing",
        "next": [f"喝水_去打卡_{m}"]}
    drink[f"喝水_去打卡_{m}"] = {
        "desc": f"回到喝水页，给{m}打卡；今天的进度已经满了（a=b），先把「每日打卡次数」加 1 再打（12-13 用户录屏：打满后点打卡会提示「已完成今日目标，无需再打卡」，把次数调大、重新计算后就能再打）",
        "next": ["[JumpBack]公共_获得奖励", "[JumpBack]公共_点击空白继续", "[JumpBack]喝水_加一次", f"喝水_打卡_{m}"],
        "timeout": 10000, "on_error": FAIL}
    drink[f"喝水_打卡_{m}"] = {
        "desc": "喝水页左下「打卡」：点图标",
        "recognition": {"type": "And", "param": {"all_of": [MAIN, ocr("^打卡$", [215, 572, 80, 36])], "box_index": 1}},
        "action": {"type": "Click", "param": {"target_offset": [5, -35, -10, 0]}},
        "post_wait_freezes": {"time": 1000, "timeout": 5000, "rate_limit": 200}, "timeout": 10000,
        "next": ["[JumpBack]公共_获得奖励", "[JumpBack]公共_点击空白继续", f"喝水_下一位_{m}"], "on_error": FAIL,
        "focus": {"Node.Action.Succeeded": f"[color:Dimgray]日常喝水：{m}打卡[/color]"}}
    drink[f"喝水_下一位_{m}"] = {
        "desc": f"{m}打完：轮到勾选里排在后面的下一位，没有了就结束",
        "recognition": MAIN["recognition"], "action": "DoNothing", "pre_wait_freezes": PW, "timeout": 10000,
        "next": [f"喝水_轮_{o}" for o in later] + ["Flag_喝水全部打完"], "on_error": FAIL}
# 「每日打卡次数」加 1（流程里不能算数：按现在的数字 k 分别写节点，输入 k+1）
# 坐标取自 12-13 用户录屏 test_20261213-105656（设置页 / 「每日打卡次数」弹窗 / 输入法编辑条）
FULL = ocr("^(\\d+)\\s*/\\s*\\1(?!\\d)", [295, 262, 140, 42])
COUNT_LABEL = ocr("每日打卡次数", [200, 392, 190, 44])
POPUP = ocr("每日打卡次数", [500, 205, 280, 55])
IME = {"type": "And", "param": {"all_of": [ocr("^确\\s*定$", [905, 45, 160, 70]), ocr("^取\\s*消$", [1080, 45, 160, 70])]}}
MAXK = 19
drink["喝水_加一次"] = {
    "desc": "今天的进度满了（今日喝水 a/b，a=b）：点「设置」去把每日打卡次数加 1。12-14 实机：刚重新计算完时点「设置」有时没反应，还停在喝水页就再点（自己排在自己的 next 最后，max_hit 10）",
    "recognition": {"type": "And", "param": {"all_of": [MAIN, FULL, ocr("^设置$", [595, 262, 70, 42])], "box_index": 2}},
    "action": {"type": "Click"}, "pre_wait_freezes": PW, "post_wait_freezes": PW,
    "max_hit": 10, "timeout": 10000,
    "next": [f"喝水_次数是_{k}" for k in range(1, MAXK + 1)] + ["喝水_次数读不出", "喝水_加一次"], "on_error": FAIL}
for k in range(1, MAXK + 1):
    n = str(k + 1)
    drink[f"喝水_次数是_{k}"] = {
        "desc": f"设置页「每日打卡次数」现在是 {k}：点这一格，改成 {n}",
        "recognition": {"type": "And", "param": {"all_of": [COUNT_LABEL, ocr(f"^{k}$", [440, 392, 150, 42])], "box_index": 1}},
        "action": {"type": "Click"}, "pre_wait_freezes": PW, "post_wait_freezes": PW, "timeout": 8000,
        "next": [f"喝水_次数弹窗_{k}"], "on_error": FAIL}
    drink[f"喝水_次数弹窗_{k}"] = {
        "desc": "「每日打卡次数 / 请输入纯数字组合」弹窗：点输入框，弹出输入法的编辑条",
        "recognition": {"type": "And", "param": {"all_of": [POPUP, ocr(f"^{k}$", [320, 340, 200, 45])], "box_index": 1}},
        "action": {"type": "Click", "param": {"target": [330, 340, 600, 42]}},
        "post_wait_freezes": PW, "timeout": 8000,
        "next": [f"喝水_次数清空_{k}"], "on_error": FAIL}
    drink[f"喝水_次数清空_{k}"] = {
        "desc": "输入法编辑条（顶部一长条 + 确定 / 取消）：光标在数字后面，按 4 次退格把原来的数字删掉",
        "recognition": IME,
        "action": {"type": "ClickKey", "param": {"key": [67, 67, 67, 67]}},
        "post_delay": 500, "timeout": 8000,
        "next": [f"喝水_次数输入_{k}"], "on_error": FAIL}
    drink[f"喝水_次数输入_{k}"] = {
        "desc": f"编辑条里输入 {n}（手偶剧场评论也是这样输字的）",
        "recognition": IME,
        "action": {"type": "InputText", "param": {"input_text": n}},
        "post_delay": 800, "timeout": 8000,
        "next": [f"喝水_次数输好_{k}"], "on_error": FAIL}
    drink[f"喝水_次数输好_{k}"] = {
        "desc": f"编辑条里已经是 {n}：点编辑条右边的「确定」",
        "recognition": {"type": "And", "param": {"all_of": [ocr(f"^{n}$", [35, 45, 300, 70]), {"recognition": IME}]}},
        "action": {"type": "Click", "param": {"target": [910, 50, 150, 60]}},
        "post_wait_freezes": PW, "timeout": 8000,
        "next": [f"喝水_次数弹窗确定_{k}"], "on_error": FAIL}
    drink[f"喝水_次数弹窗确定_{k}"] = {
        "desc": f"回到弹窗，输入框里是 {n}：点弹窗的「确定」",
        "recognition": {"type": "And", "param": {"all_of": [POPUP, ocr(f"^{n}$", [320, 340, 200, 45]), ocr("确\\s*定", [720, 445, 185, 50])], "box_index": 2}},
        "action": {"type": "Click"}, "post_wait_freezes": PW, "timeout": 8000,
        "next": ["喝水_次数保存"], "on_error": FAIL,
        "focus": {"Node.Action.Succeeded": f"[color:Dimgray]日常喝水：今天的次数打满了，每日打卡次数 {k} → {n}[/color]"}}
drink["喝水_次数保存"] = {
    "desc": "设置页（次数已改）：点下面的「确定」保存，会弹「今日已有打卡记录……重新进行计算」，点确定后回到喝水页",
    "recognition": COUNT_LABEL["recognition"],
    "action": {"type": "Click", "param": {"target": [436, 576, 205, 46]}},
    "pre_wait_freezes": PW, "post_wait_freezes": PW, "timeout": 8000,
    "next": ["[JumpBack]喝水_重算确定", "喝水_加完次数"], "on_error": FAIL}
NOT_FULL = ocr("^(\\d+)\\s*/\\s*(?!\\1\\b)\\d+", [295, 262, 140, 42])
drink["喝水_加完次数"] = {
    "desc": "回到喝水页，等进度变成没满（a/b，a≠b）再回去打卡。12-14 实机：重新计算后喝水页先显示旧的 100/100，马上再认会以为还满着，连加了 3 次",
    "recognition": {"type": "And", "param": {"all_of": [MAIN, NOT_FULL]}}, "action": "DoNothing", "timeout": 8000,
    "on_error": FAIL}
drink["喝水_次数读不出"] = {
    "desc": f"设置页读不出每日打卡次数（不是 1~{MAXK}）",
    "recognition": COUNT_LABEL["recognition"],
    "next": FAIL,
    "focus": {"Node.Action.Succeeded": f"[color:Red]日常喝水：读不出「每日打卡次数」（只支持 1~{MAXK}），没法加次数[/color]"}}

drink["喝水_重算确定"] = {
    "desc": "「今日已有打卡记录，修改后将重新进行计算，是否确认保存修改？」点「确定」",
    "recognition": {"type": "And", "param": {"all_of": [ocr("今日已有打卡记录", [300, 330, 680, 60]),
                                                       ocr("确\\s*定", [720, 445, 185, 50])], "box_index": 1}},
    "action": {"type": "Click"}, "post_wait_freezes": PW, "max_hit": 10}
drink["质检_喝水打卡完"] = {
    "desc": "质检截图点：打完卡后的喝水页（今日喝水进度）。默认什么都不做；在「📸质检截图」勾上「喝水打卡完」后这里截一张（存 debug/screencap）",
    "recognition": MAIN["recognition"],
    "pre_wait_freezes": {"time": 800, "timeout": 3000, "rate_limit": 200}, "max_hit": 1}
drink["Flag_喝水全部打完"] = {
    "desc": "勾选的男主都打过卡了",
    "recognition": MAIN["recognition"],
    "next": ["[JumpBack]质检_喝水打卡完", "公共_返回主界面"],
    "focus": {"Node.Action.Succeeded": "[color:Limegreen]日常喝水：勾选的男主都打过卡了[/color]"}}

# ---------------- 📤发布作品 ----------------
post = {}
post["发布作品"] = {
    "desc": "📤发布作品入口：发 1 张新作品（手机「社交 → 作品」右下「+」带红点 = 有新作品没发）：点「+」→ 选第一张 →「发布」。没有新作品就提示已经全部发完",
    "next": POPS + ["发布_点社交_全景", "发布_点社交_默认", "[JumpBack]公共_返回主界面"],
    "timeout": 30000, "on_error": FAIL,
    "focus": {"Node.Action.Starting": "[color:Dimgray]开始：发布作品（清作品红点）[/color]"}}
post.update(social_entry("发布", "发布_社交页"))
post["发布_社交页"] = {
    "desc": "社交页右边四宫格：点「作品」",
    "next": ["[JumpBack]公共_获得奖励", "[JumpBack]公共_点击空白继续", "发布_点作品"],
    "timeout": 15000, "on_error": FAIL}
post["发布_点作品"] = {
    "desc": "社交页「作品」格子（字在 y≈583，点图标）",
    "recognition": {"type": "OCR", "param": {"expected": "^作品$", "roi": [770, 560, 95, 45]}},
    "action": {"type": "Click", "param": {"target": [775, 470, 80, 80]}},
    "post_wait_freezes": PW, "max_hit": 3, "timeout": 10000,
    "next": ["发布_作品页"], "on_error": FAIL}
LIST = ocr("^全部$", [220, 50, 120, 50])
post["发布_作品页"] = {
    "desc": "作品页（顶部「全部 / 发现 / 主题 / 收藏」）：右下「+」有红点就去发一张，没有就是新作品发完了",
    "recognition": LIST["recognition"],
    "action": "DoNothing", "pre_wait_freezes": PW, "timeout": 10000,
    "next": ["发布_点加号", "发布_没有红点"], "on_error": FAIL}
post["发布_点加号"] = {
    "desc": "右下「+」按钮右上角的红点（录屏 c_032：红点中心 (1203,485)）。用户 12-14：每次只发 1 张就算完成（调整张数的功能还在测试，先不放）",
    "recognition": {"type": "And", "param": {"all_of": [LIST, {"recognition": {"type": "ColorMatch", "param": {
        "roi": [1190, 472, 28, 28], "lower": [200, 60, 40], "upper": [255, 130, 110], "count": 80}}}]}},
    "action": {"type": "Click", "param": {"target": [1155, 495, 50, 45]}},
    "post_wait_freezes": PW, "max_hit": 3, "timeout": 10000,
    "next": ["发布_选作品弹窗"], "on_error": FAIL}
post["发布_没有红点"] = {
    "desc": "作品页「+」上没有红点：没有新作品可发",
    "recognition": LIST["recognition"],
    "next": ["公共_返回主界面"],
    "focus": {"Node.Action.Succeeded": "[color:Limegreen]新作品已经全部发完[/color]"}}
HAS_WORK = {"recognition": {"type": "ColorMatch", "param": {"roi": [215, 230, 230, 220], "lower": [0, 0, 0], "upper": [199, 199, 199], "count": 10000}}}
POPUP_W = [ocr("^作品", [230, 120, 110, 45]), ocr("发\\s*布", [580, 545, 205, 55])]
post["发布_选作品弹窗"] = {
    "desc": "点「+」后的选作品弹窗（「作品 / 剧场」页签 + 底部「发布」）：第一格有作品就选它；没有就等图片加载完再看一次",
    "recognition": {"type": "And", "param": {"all_of": POPUP_W}},
    "action": "DoNothing", "pre_wait_freezes": PW, "timeout": 10000,
    "next": ["发布_选第一张", "发布_列表像是空的"], "on_error": FAIL}
post["发布_选第一张"] = {
    "desc": "第一格有作品（彩色图片；空白时是浅色底，录屏 c_034 第一格深色像素约 3.8 万）：点它",
    "recognition": {"type": "And", "param": {"all_of": POPUP_W + [HAS_WORK]}},
    "action": {"type": "Click", "param": {"target": [230, 260, 200, 170]}},
    "post_wait_freezes": PW, "timeout": 10000,
    "next": ["发布_点发布"], "on_error": FAIL}
post["发布_列表像是空的"] = {
    "desc": "第一格是空的：可能图片还没加载出来，等画面静止 1.5 秒再看",
    "recognition": {"type": "And", "param": {"all_of": POPUP_W}},
    "action": "DoNothing", "post_wait_freezes": {"time": 1500, "timeout": 5000, "rate_limit": 200}, "timeout": 10000,
    "next": ["发布_选第一张", "发布_没有新作品"], "on_error": FAIL}
post["发布_没有新作品"] = {
    "desc": "用户 12-13：作品全部发完后，选作品弹窗里「作品」那一栏是空白的 → 点弹窗外面关掉，结束。待截图：还没有空白弹窗的原图",
    "recognition": {"type": "And", "param": {"all_of": POPUP_W}},
    "action": {"type": "Click", "param": {"target": [20, 360, 40, 80]}},
    "post_wait_freezes": PW, "timeout": 10000,
    "next": ["公共_返回主界面"], "on_error": FAIL,
    "focus": {"Node.Action.Succeeded": "[color:Limegreen]新作品已经全部发完[/color]"}}
post["发布_点发布"] = {
    "desc": "第一张选中（下面出现文字说明）后点「发布」",
    "recognition": {"type": "OCR", "param": {"expected": "发\\s*布", "roi": [580, 545, 205, 55]}},
    "action": {"type": "Click"}, "post_wait_freezes": {"time": 800, "timeout": 4000, "rate_limit": 200},
    "timeout": 10000, "next": ["发布_详情页", "Flag_发布作品完成"], "on_error": FAIL,
    "focus": {"Node.Action.Succeeded": "[color:Dimgray]发布作品：发了一张[/color]"}}
post["发布_详情页"] = {
    "desc": "发布后跳到这张作品的详情（左上「12/12」日期 + 点赞 / 评论 / 分享）：点左上返回回到作品页",
    "recognition": {"type": "And", "param": {"all_of": [
        {"recognition": {"type": "TemplateMatch", "param": {"template": ["common/返回按钮.png", "common/返回按钮_蝴蝶.png", "common/返回按钮_社交.png"], "roi": [20, 10, 120, 110], "threshold": 0.8}}},
        {"recognition": {"type": "OCR", "param": {"expected": "^\\d+$", "roi": [745, 370, 330, 50]}}}]}},
    "action": {"type": "Click", "param": {"target": [65, 60, 45, 45]}},
    "post_wait_freezes": PW, "max_hit": 5, "timeout": 10000,
    "next": ["Flag_发布作品完成"], "on_error": FAIL}
post["Flag_发布作品完成"] = {
    "desc": "发完一张、回到作品页：这次任务完成",
    "recognition": LIST["recognition"],
    "next": ["公共_返回主界面"],
    "focus": {"Node.Action.Succeeded": "[color:Limegreen]发布作品完成：发了 1 张[/color]"}}

for name, d in (("drink.json", drink), ("post_work.json", post)):
    open(os.path.join(PIPE, name), "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=4) + "\n")
    print("写入", name, len(d), "个节点")
