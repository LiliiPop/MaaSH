"""Verify the four requested integrations without input to the game."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


class FeatureIntegrationTests(unittest.TestCase):
    def test_startup_keeps_name_and_sketch_opt_in(self):
        interface = load('assets/interface.json')
        startup_task = load('assets/tasks/StartUp.json')['task'][0]
        self.assertEqual(startup_task['name'], '✈️启动绘旅人')  # 任务名不变，已存配置和管家预设按名字对应
        self.assertEqual(startup_task['label'], '✈️启动游戏')
        # 速写（12-10 起随仓库发布）：认不出的题目按图鉴猜、猜不出连全部气泡（A），工具用完的弹窗会关掉，不再只能重开游戏。
        # 但仍是可选功能：默认不勾，也不放进任何预设
        self.assertIn('tasks/Sketch.json', interface['import'])
        sketch = load('assets/tasks/Sketch.json')['task'][0]
        self.assertFalse(sketch.get('default_check', False))
        for preset in interface['preset']:
            names = [t['name'] for t in preset['task']]
            self.assertIn('✈️启动绘旅人', names)
            self.assertNotIn('✏️速写', names)
        tasks = [task for path in interface['import'] for task in load('assets/' + path).get('task', [])]
        self.assertFalse(any(task['name'].startswith('HLR_') for task in tasks))

    def test_schedule_priority_options_cannot_repeat_a_man(self):
        task = load('assets/tasks/Schedule.json')
        self.assertEqual(task['task'][0]['option'], ['日程第1顺位'])
        options = task['option']
        men = {'罗夏', '司岚', '叶瑄', '艾因', '路辰'}

        def walk(name, chosen):
            opt = options[name]
            self.assertEqual(opt['default_case'], '不指定')
            names = [c['name'] for c in opt['cases']]
            self.assertEqual(set(names[1:]), men - set(chosen))  # 已选过的男主不会再出现
            for case in opt['cases'][1:]:
                for sub in case.get('option', []):
                    walk(sub, chosen + [case['name']])
        walk('日程第1顺位', [])
        pri = load('assets/resource/pipeline/schedule_priority.json')
        self.assertFalse(any(k.startswith('日程_指定_') for k in pri))
        self.assertNotIn('日程_一页_刷新', pri)  # 第一页不刷新
        for i in range(1, 6):
            self.assertEqual(pri[f'日程_选人_{i}']['next'], ['日程_顺位确定'])
        flow = load('assets/resource/pipeline/schedule.json')['日程_流程']['next']
        self.assertLess(flow.index('[JumpBack]日程_一页_顺位'), flow.index('[JumpBack]日程_二页_选人'))
        campus = load('assets/tasks/Campus.json')['task'][0]
        self.assertIn('日程第1顺位', campus['option'])
        self.assertEqual(campus['pipeline_override']['Flag_日程完成']['next'], ['校园_日程做完'])

    def test_theater_has_three_switches(self):
        definition = load('assets/tasks/Theater.json')
        task = definition['task'][0]
        self.assertEqual(task['name'], '🎭手偶剧场三合一')  # 内部名不变（已存配置、管家按名字对应）
        self.assertEqual(task['entry'], '剧场三合一')
        self.assertEqual(task['option'], ['剧场点赞', '剧场评论', '领取观影券进度奖励'])
        # 任务自带的默认 = 不看视频只进社交页；点赞 / 评论开了任意一个才改成看视频
        self.assertEqual(task['pipeline_override']['剧场_流程']['next'][0], '剧场_仅领券')
        self.assertEqual(task['pipeline_override']['剧场_等播放']['next'], ['剧场_不点赞_返回'])
        like = {c['name']: c for c in definition['option']['剧场点赞']['cases']}
        self.assertEqual(like['Yes']['pipeline_override']['剧场_流程']['next'][0], '剧场_点作品')
        self.assertEqual(like['Yes']['pipeline_override']['剧场_等播放']['next'], ['剧场_点赞', '剧场_先取消赞'])
        comment = {c['name']: c for c in definition['option']['剧场评论']['cases']}
        self.assertEqual(comment['Yes']['pipeline_override']['剧场_点第一部']['next'], ['剧场_评论_唤出'])
        self.assertEqual(comment['Yes']['pipeline_override']['剧场_流程']['next'][0], '剧场_点作品')
        self.assertEqual(comment['Yes']['option'], ['评论内容'])
        option = definition['option']['领取观影券进度奖励']
        self.assertEqual(option['cases'][0]['pipeline_override']['剧场_完成']['next'], ['[JumpBack]剧场_切观影券', '剧场_领券_完成', '剧场_领券_没有可领'])  # 11-15：社交页停在「日常喝水」先切回观影券
        self.assertEqual(option['cases'][1]['pipeline_override']['剧场_完成']['next'], [])
        interface = load('assets/interface.json')
        self.assertNotIn('tasks/TheaterLike.json', interface['import'])
        tickets = load('assets/resource/pipeline/theater_tickets.json')
        self.assertFalse(any(n.get('action') == 'InputText' for n in tickets.values()))

    def test_bilibili_covers_every_lifecycle_node_and_gates_account_matching(self):
        overlay = load('assets/resource_bilibili/pipeline/server.json')
        for path in (ROOT / 'assets/resource/pipeline').glob('*.json'):
            for name, node in json.loads(path.read_text(encoding='utf-8')).items():
                action = node.get('action')
                kind = action.get('type') if isinstance(action, dict) else action
                if kind in ('StartApp', 'StopApp'):
                    self.assertEqual(overlay[name]['action']['param']['package'], 'com.netease.skzdhlr.bilibili')
        startup = load('assets/tasks/StartUp.json')['option']
        self.assertEqual(startup['使用指定账号登录']['resource'], ['官服'])
        self.assertEqual(startup['B服登录记录核对']['resource'], ['B服'])
        self.assertEqual(startup['B服登录记录核对']['default_case'], '关闭')
        handlers = load('assets/resource/pipeline/bilibili.json')
        self.assertFalse(handlers['B服_账号选择等待登录记录']['enabled'])
        self.assertEqual(handlers['B服_sub_登录账号']['all_of'][0], 'B服_登录记录标识')
        enabled = startup['B服登录记录核对']['cases'][1]['pipeline_override']
        self.assertFalse(enabled['B服_sub_登录账号']['enabled'])
        self.assertTrue(enabled['B服_账号选择等待登录记录']['enabled'])


    def test_new_optional_tasks_off_by_default(self):
        # 12-12 新加的可选功能：默认不勾、不进预设
        interface = load('assets/interface.json')
        preset_tasks = json.dumps(interface.get('preset', []), ensure_ascii=False)
        for f, name in (('Drink', '💧日常喝水打卡'), ('PostWork', '📤发布作品')):
            self.assertIn(f'tasks/{f}.json', interface['import'])
            task = load(f'assets/tasks/{f}.json')['task'][0]
            self.assertEqual(task['name'], name)
            self.assertFalse(task.get('default_check', False))
            self.assertNotIn(name, preset_tasks)
        # 拍照刷成就 12-13 实测不行，先不放进界面（流程文件保留）
        self.assertNotIn('tasks/Photo.json', interface['import'])


if __name__ == '__main__':
    unittest.main()
