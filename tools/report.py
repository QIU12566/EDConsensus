"""Build a local Chinese results index from a full default --plots --study run."""

import argparse
import json
from pathlib import Path

LABELS = {"analytical": "解析对照", "reference": "脚本限幅", "physical": "非负限幅"}
CASES = ["基准调度", "稀疏拓扑", "功率下限", "负荷退出与重连"]
STYLE = """
body{margin:0;background:#f4f7f9;color:#17344c;font:16px/1.7 system-ui,'Microsoft Yahei',sans-serif}
main{max-width:1080px;padding:28px 4vw;margin:auto}h1{font-size:clamp(24px,4vw,39px);line-height:1.25;margin:12px 0}
header{background:#112f45;padding:32px;border-radius:16px;color:white}header p{margin:8px 0}
small{letter-spacing:2px;color:#88ddd0;font-weight:bold}nav{display:flex;gap:18px;flex-wrap:wrap;margin-top:16px}
header a{color:#b8ebef}a{color:#155879;text-underline-offset:4px}
h2{margin:30px 0 8px}section{background:white;border:1px solid #d8e3eb;border-radius:14px;margin:20px 0;padding:14px 20px}
section h2{margin-top:4px}img{width:100%;height:auto;display:block}summary{cursor:pointer;color:#115b69;font-weight:600}
details{padding:10px 0;border-top:1px solid #e2ebef}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
th,td{padding:8px;text-align:right;border-bottom:1px solid #d8e3eb;white-space:nowrap}th{background:#e7f1f4}td:first-child,th:first-child{text-align:left}
.warn{color:#a13e1a;font-weight:bold}p{margin:12px 0}.note{padding:12px 18px;background:#fff3df;border-left:4px solid #c26825}
@media print{body{background:white}main{padding:0}section{break-before:page}header{color:#17344c;background:white}nav{display:none}}
"""


def main(root):
    data = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    rows = data["segments"]
    if len(rows) != 18 or any(r["epsilon"] != 0.005 for r in rows):
        raise ValueError("Expected --mode all --plots --study with default gain and horizons")
    parts = [f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EDConsensus · 分布式经济调度</title><style>{STYLE}</style></head><body><main>
<header><small>EDCONSENSUS &nbsp; / &nbsp; 29 AGENTS</small>
<h1>多智能体一致性与分布式经济调度</h1>
<p>10 台机组与 19 个柔性负荷 · 4 个场景 · 3 种功率边界</p>
<nav><a href="#analytical">解析对照</a><a href="#reference">脚本限幅</a>
<a href="#physical">非负限幅</a><a href="summary.csv">下载汇总表</a>
<a href="study.csv">增益与长时仿真</a></nav></header>
<h2>同一组系数为什么会得到不同的价格？</h2>
<p>功率边界改变了每个智能体对边际值的响应。解析对照能得到论文的初始价格 9.62，但也允许负出力。
脚本限幅保留初值的正负 2.5 倍，非负限幅额外禁止功率小于零。</p>
<p class="note">负荷 29 离线时，解析对照的集中式解为 9.604152，与论文所载 9.66 不同。
图中的 λ* 均由当前在线节点计算，未按论文目标调参。</p>
<p>表中 ΔP 为总用电减总发电。标为“未达标”表示本段末尾不足 10 个连续采样点同时满足
|ΔP| ≤ 0.01 MW、边际值极差和最大价格误差均 ≤ 0.001。每步 0.02 s。</p>"""]
    for mode, label in LABELS.items():
        folder = root / mode
        for name in ["overview.png"] + [f"case{i}.{ext}" for i in range(1, 5) for ext in ("png", "csv")]:
            if not (folder / name).is_file():
                raise FileNotFoundError(folder / name)
        parts.append(f'<section id="{mode}"><h2>{label}</h2><div class="scroll"><table><thead><tr>'
                     '<th>场景</th><th>步号</th><th>在线节点</th><th>集中式 λ*</th><th>末步均值</th>'
                     '<th>末步 ΔP / MW</th><th>持续达标起始步</th></tr></thead><tbody>')
        for r in rows:
            if r["mode"] != mode:
                continue
            case = int(r["case"])
            start = r["settled_from_step"]
            value = '<span class="warn">未达标</span>' if start is None else str(int(start))
            parts.append(f'<tr><td>{case} · {CASES[case-1]}</td>'
                         f'<td>{int(r["first_step"])}–{int(r["last_step"])}</td><td>{int(r["active"])}</td>'
                         f'<td>{r["central_price"]:.6f}</td><td>{r["mean_price"]:.6f}</td>'
                         f'<td>{r["mismatch_mw"]:+.5g}</td><td>{value}</td></tr>')
        parts.append(f'</tbody></table></div><img src="{mode}/overview.png" alt="{label}总览">')
        for case, name in enumerate(CASES, 1):
            parts.append(f'<details><summary>展开场景 {case} · {name}</summary>'
                         f'<img loading="lazy" src="{mode}/case{case}.png" alt="{name}详细轨迹">'
                         f'<a href="{mode}/case{case}.csv">查看本场景的 63 列原始轨迹</a></details>')
        parts.append("</section>")
    parts.append("<p>数值算例来源为谢俊等（2016），电力自动化设备，36(2)，112–117。"
                 "本项目没有执行完整的电网潮流计算。</p></main></body></html>")
    with (root / "index.html").open("x", encoding="utf-8") as out:
        out.write("".join(parts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
