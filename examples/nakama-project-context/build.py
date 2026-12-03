"""Build the native 4K HyperFrames composition from the timed Chinese narration."""

from pathlib import Path
import json
from html import escape

root = Path(__file__).resolve().parent
track = json.loads((root / "assets/azure-zh/timeline.json").read_text())
timing = track["scenes"]
duration = sum(shot["duration"] for shot in timing)


def window(title, body, extra=""):
    return f"""<div class="terminal {extra}"><div class="bar"><i></i><i></i><i></i><span>{title}</span></div><div class="termBody">{body}</div></div>"""


def command(cmd):
    return f'<div class="command"><b>$</b><code class="type">{cmd}</code></div>'


def group(name, suffix, rules, color):
    return f'<div class="group {color}"><div class="groupName">{name}<small>{suffix}</small></div><div class="roles">Owner　Worker　Advisor</div><div class="rule">{rules}</div></div>'


registration = window(
    "gateway　/　终端",
    command("nakama project init . ../portal")
    + """
    <div class="divider"></div><div class="stageLabel reveal early">Nakama 插件配置目录</div>
    <div class="paths reveal early"><span class="key">各仓规则</span><code>projects/&lt;标识&gt;/context.md</code></div>
    <div class="paths reveal later"><span class="key">仓库关联</span><code>projects/relations.json</code></div>""",
)
scope = window(
    "gateway　/　Herdr 建组选择",
    """
    <div class="question">加载已登记的关联仓库？ <code>[y/N]</code><span class="answer reveal early">y</span></div>
    <div class="divider"></div><div class="stageLabel">本次建组使用的工作树</div>
    <div class="paths"><span class="key">入口仓</span><code>/work/gateway</code></div>
    <div class="paths reveal early"><span class="key">关联仓</span><code>/work/portal</code></div>
    <div class="confirm reveal later">✓　核对两个目录后确认建组</div>""",
)
isolation = window(
    "Herdr　/　两个独立编组",
    """
    <div class="policy"><span class="stageLabel">项目规则已更新</span><strong>单元测试<span class="added reveal early"> ＋ 集成测试</span></strong></div>
    <div class="groups">"""
    + group("甲组", "运行中", "单元测试", "old")
    + group("乙组", "新建", "单元测试 ＋ 集成测试", "new reveal later")
    + "</div>",
)
unlink = window(
    "gateway　/　终端",
    command("nakama project unlink . ../portal")
    + """
    <div class="divider"></div><div class="stageLabel reveal early">解除这对关联后，规则文件仍在</div>
    <div class="keep reveal early"><div>gateway <span>context.md　✓</span></div><div>portal <span>context.md　✓</span></div></div>""",
)

scenes = {
    "intro": """<div class="opening"><div class="hook"><div class="introTag">项目约束与跨仓编组</div>
<h1>新组读新规则，<br>旧组照常工作。</h1><p>从一个仓库出发，给每次任务<br>选定它需要的上下文。</p></div>
<div class="reference"><img src="assets/team.png" alt="本地旧片中的 Herdr 多角色编组示意"><div class="refCaption">Herdr 编组 · 旧版使用演示画面</div></div></div>""",
    "register": "<h2>两个仓库，登记一次</h2>" + registration,
    "scope": "<h2>这次任务需要哪些仓库？</h2>" + scope,
    "snapshot": "<h2>规则更新后，旧组继续用原快照</h2>" + isolation,
    "unlink": "<h2>需要分开工作时，解除关联</h2>" + unlink,
}
foot = {
    "intro": "0.0.16　/　项目上下文",
    "register": "命令会打印实际绝对路径。再次登记会保留已编辑的正文。",
    "scope": "默认只加载入口仓。命令行也可用 nakama up --related 新建跨仓组。",
    "snapshot": "这里用测试要求作例子。每个组在建组时保存自己的上下文。",
    "unlink": "解除关联只影响后续新组，各自的项目约束仍可复用。",
}
css = """
@font-face{font-family:"PingFang SC";src:local("PingFang SC")}
@font-face{font-family:"Hiragino Sans GB";src:local("Hiragino Sans GB")}
*{box-sizing:border-box}html,body{margin:0;background:#f1ede4}
#main,.shot{width:3840px;height:2160px;position:relative;overflow:hidden}
.shot{position:absolute;inset:0;background:#f1ede4}
.plane{position:absolute;left:0;top:0;width:1920px;height:1080px;transform:scale(2);transform-origin:0 0;
 color:#18251f;font-family:"PingFang SC","Hiragino Sans GB","Arial",sans-serif}
.head{position:absolute;left:93px;right:93px;top:53px;height:64px;border-bottom:2px solid #bbc0b5;
 display:flex;align-items:flex-start;gap:22px}
.wordmark{font:italic bold 42px/1 Georgia,serif;letter-spacing:-2px}
.version{font:500 25px/47px Menlo,monospace;color:#4c675a}
.label{margin-left:auto;font-size:25px;line-height:44px;color:#54645b}
.opening{position:absolute;top:214px;left:94px;right:82px;display:flex;align-items:center;gap:48px}
.hook{width:695px;flex:none}
.introTag,.stageLabel,.key{font-weight:600;letter-spacing:.045em}
.introTag{color:#28674d;font-size:36px}
h1{font-size:85px;line-height:1.22;letter-spacing:-4px;margin:29px 0 32px}
.hook p{font-size:39px;line-height:1.55;margin:0;color:#45564b}
.reference{flex:1;min-width:0}
.reference img{width:100%;display:block;border:2px solid #b8b7ac; border-radius:12px}
.refCaption{text-align:right;font-size:25px;color:#56655b;margin-top:16px}
h2{position:absolute;left:94px;top:154px;margin:0;font-weight:750;font-size:76px;line-height:1.16;letter-spacing:-3px}
.terminal{position:absolute;left:94px;top:305px;width:1732px;height:578px;border:3px solid #35483d;border-radius:24px;
 background:#141c18;color:#f2f5ed;overflow:hidden}
.bar{height:70px;padding:0 32px;background:#25312b;display:flex;align-items:center;gap:13px}
.bar i{width:15px;height:15px;background:#e88a70;border-radius:50%}
.bar i:nth-child(2){background:#e7bf73}.bar i:nth-child(3){background:#75b994}
.bar span{margin-left:18px;color:#c1d1c5;font:500 29px/1 Menlo,"PingFang SC",sans-serif}
.termBody{padding:42px 56px}.command,.question{display:flex;align-items:center;gap:24px;font-size:52px;line-height:1.4;font-weight:600}
.command b,.answer,.confirm,.added{color:#8ee0ab}
code,.roles,.keep span{font-family:Menlo,"PingFang SC",monospace}
.command code{font-size:54px;letter-spacing:-1.8px;display:inline-block}
.divider{margin:25px 0 22px;border-top:2px solid #3b4d41}
.stageLabel{font-size:31px;color:#b3c5b8;line-height:1.4}
.paths{display:flex;gap:32px;align-items:center;margin-top:14px;line-height:1.45}
.key{font-size:33px;color:#91d6ad;min-width:157px}
.paths code{font-size:43px}.answer{padding:0 16px;background:#2c4838;border-radius:8px}
.confirm{font-size:32px;font-weight:600;margin-top:18px}
.policy{display:flex;align-items:center;gap:35px;border-bottom:2px solid #3b4d41;padding-bottom:25px}
.policy strong{font-size:43px}
.groups{display:flex;gap:25px;margin-top:30px}
.group{width:50%;height:246px;padding:22px 29px;background:#202c25;border:2px solid #496253;border-radius:15px}
.groupName{display:flex;align-items:center;gap:20px;font-size:43px;font-weight:750}
.groupName small{font-weight:550;font-size:29px;color:#e6c289}
.new .groupName small{color:#8ee0ab}.roles{color:#bccbc0;font-size:27px;margin:6px 0 21px}
.rule{font-size:39px;font-weight:650}.keep{display:flex;gap:28px;margin-top:25px}
.keep div{border:2px solid #4a6152;background:#1f2c24;border-radius:12px;padding:18px 25px;font:600 40px Menlo,monospace}
.keep span{margin-left:22px;color:#8ee0ab;font-size:33px}
.subtitle{position:absolute;top:1926px;left:0;width:100%;text-align:center;white-space:nowrap;z-index:2;color:#faf9ee;font:600 94px/1.35 "PingFang SC",sans-serif}
.subtitle span{display:inline-block;padding:3px 42px 13px;border-radius:20px;background:#19251f}
.foot{position:absolute;left:94px;right:94px;top:899px;font-size:31px;font-weight:550;line-height:1.45}
.introfoot{font:500 29px/1.3 Menlo,"PingFang SC",sans-serif;color:#47614e}
.reveal{animation:reveal .25s both}.early{animation-delay:2.40s}.later{animation-delay:4.65s}
.type{animation:type 1.5s steps(30,end) both}
@keyframes reveal{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:translateY(0)}}
@keyframes type{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
"""
parts = []
at = 0
for shot in timing:
    key = shot["id"]
    parts.append(f'''<section id="{key}" class="clip shot" data-track-index="0" data-start="{at}" data-duration="{shot["duration"]}">
    <div class="plane"><header class="head"><b class="wordmark">Nakama</b><span class="version">0.0.16</span><span class="label">Herdr · 操作示意</span></header>
    {scenes[key]}<footer class="foot {"introfoot" if key == "intro" else ""}">{foot[key]}</footer></div></section>
    <audio id="voice-{key}" class="clip" src="assets/azure-zh/{key}.wav" data-track-index="1" data-start="{at}" data-duration="{shot["duration"]}"></audio>''')
    at += shot["duration"]
for i, cue in enumerate(track["cues"]):
    start = cue["start"] / 30
    length = (cue["end"] - cue["start"]) / 30
    parts.append(
        f'''<div id="caption-{i}" class="clip subtitle" data-track-index="2" data-start="{start}" data-duration="{length}"><span>{escape(cue["text"])}</span></div>'''
    )
html = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>Nakama 0.0.16 · 项目上下文</title>
<style>{css}</style></head><body><div id="main" data-composition-id="main" data-width="3840" data-height="2160" data-fps="30" data-start="0" data-duration="{duration}" data-no-timeline>{"".join(parts)}</div></body></html>'''
(root / "index.html").write_text(html)


def stamp(frame):
    ms = round(frame / 30 * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


renders = root / "renders"
renders.mkdir(exist_ok=True)
(renders / "Nakama-0.0.16-4K-Azure.zh-CN.srt").write_text(
    "".join(
        f"{i}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}\n\n"
        for i, c in enumerate(track["cues"], 1)
    ),
    encoding="utf-8",
)
