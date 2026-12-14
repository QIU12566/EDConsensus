"""Optional, headless plotting for the four distributed dispatch experiments."""

from __future__ import annotations

from math import ceil, floor, log10
from pathlib import Path

INK, MUTED, GRID = "#122F45", "#496479", "#DCE6EC"
BLUE, TEAL, AMBER = "#2459AB", "#007E74", "#BA501A"
FLOOR = 1e-10

_CASES = {
    1: ("基准调度", "Baseline dispatch"),
    2: ("通信拓扑变化", "Reduced connectivity"),
    3: ("功率下限调整", "Tighter lower bounds"),
    4: ("负荷 29 退出与重连", "Load 29 off and on"),
}
_MODES = {
    "analytical": ("解析对照", "No base limits"),
    "reference": ("脚本边界", "Signed limits"),
    "physical": ("非负边界", "Nonnegative limits"),
}


def _series(trace, np):
    x = np.array([f.time_s for f in trace])
    target = np.array([f.target_price for f in trace])
    online = np.array([f.active for f in trace], dtype=bool)
    prices = np.where(online, [f.prices for f in trace], np.nan)
    error = prices - target[:, None]
    delta = np.abs([f.mismatch_mw for f in trace])
    return x, target, prices, error, delta


def _rule(fig, y):
    from matplotlib.lines import Line2D

    fig.add_artist(Line2D([.045, .955], [y, y], transform=fig.transFigure,
                         linewidth=.85, color=GRID))


def _canvas(title, mode, tr):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(14, 9.5), dpi=146, facecolor="white")
    FigureCanvasAgg(fig)
    fig.text(.045, .951, "EDCONSENSUS     /     29 AGENTS", color=TEAL,
             fontsize=10, weight="bold")
    fig.text(.045, .897, title, color=INK, fontsize=22, weight="bold")
    fig.text(.955, .906, tr(*_MODES.get(mode, ("自定义边界", "Custom limits"))) + "    /    " + mode,
             ha="right", fontsize=12, color=MUTED)
    _rule(fig, .871)
    return fig


def _axes(fig, rect, trace, start=0):
    """All times come from the trace, including the removal and return of D29."""
    from matplotlib.ticker import MaxNLocator, ScalarFormatter

    ax = fig.add_axes(rect)
    ax.grid(axis="y", color=GRID, lw=.75)
    ax.set_axisbelow(True)
    for side, spine in ax.spines.items():
        spine.set_visible(side == "bottom")
        spine.set_color(GRID)
    ax.tick_params(axis="both", length=0, pad=6, colors=MUTED, labelsize=9)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 2.5, 4, 5, 10]))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.yaxis.set_major_formatter(ScalarFormatter(useOffset=False))
    ax.set_xlim(trace[start].time_s, trace[-1].time_s)
    ax.margins(y=.10)
    since = None
    for f in trace:
        if not f.active[-1] and since is None:
            since = f.time_s
        elif f.active[-1] and since is not None:
            ax.axvspan(since, f.time_s, facecolor="#FFF0DC", zorder=-2)
            since = None
    if since is not None:
        ax.axvspan(since, trace[-1].time_s, facecolor="#FFF0DC", zorder=-2)
    return ax


def _log(ax, x, values, color, maximum):
    from matplotlib.ticker import NullLocator

    top = max(-8, ceil(log10(max(maximum, FLOOR))))
    bottom = -10
    step = max(1, ceil((top - bottom) / 4))
    ticks = list(range(bottom, top + 1, step))
    ax.set_yscale("log")
    ax.set_yticks([10.0 ** t for t in ticks], [f"1e{t}" for t in ticks])
    ax.set_ylim(FLOOR / 2, 10.0 ** min(308.25, top + .15))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.plot(x, values.clip(min=FLOOR), lw=1.35, color=color)


def _overview(traces, series, tr, np):
    fig = _canvas(tr("分布式经济调度的四个场景", "Distributed economic dispatch"),
                  traces[1][0].mode, tr)
    headings = (
        (.045, tr("场景与末步读数", "Case and final values")),
        (.307, tr("功率失配绝对值", "Absolute mismatch") + "  |ΔP|  (MW)"),
        (.674, tr("最大价格误差", "Max price error") + "  max |λᵢ − λ*|"),
    )
    for pos, title in headings:
        fig.text(pos, .829, title, fontsize=12, weight="bold", color=INK)
    max_power = max(float(d[-1].max()) for d in series.values())
    max_error = max(float(np.nanmax(np.abs(d[3]))) for d in series.values())
    for i in range(1, 5):
        trace = traces[i]
        x, target, _, error, delta = series[i]
        worst = np.nanmax(np.abs(error), axis=1)
        y = .664 - (i - 1) * .19
        fig.text(.045, y + .113, f"{i:02}   " + tr(*_CASES[i]),
                 fontsize=13, weight="bold", color=INK)
        for j, (label, value, color) in enumerate([
            ("λ*", f"{target[-1]:.6f}", MUTED),
            ("|ΔP|", f"{delta[-1]:.3g} MW", BLUE),
            (tr("最大误差", "Max error"), f"{worst[-1]:.3g}", TEAL),
        ]):
            fig.text(.045, y + .073 - j * .033, label, fontsize=10, color=color)
            fig.text(.225, y + .073 - j * .033, value, fontsize=10.5,
                     color=color, ha="right")
        _log(_axes(fig, [.307, y, .282, .129], trace), x, delta, BLUE, max_power)
        _log(_axes(fig, [.674, y, .281, .129], trace), x, worst, TEAL, max_error)
        _rule(fig, y - .044)
    fig.text(.045, .020, tr(
        "横轴为仿真时间 (s)，纵轴按对数显示，下限为 1e-10。λ* 为集中式解，价格单位为 USD/MW。仅统计在线节点。浅橙色表示负荷 29 离线。",
        "Time (s) · Log floor 1e-10 · Central price λ* (USD/MW) · "
        "Online agents only · Shading marks load 29 offline."
    ), fontsize=10, color=MUTED)
    return fig


def _detail(case, trace, data, tr, np):
    from matplotlib.lines import Line2D

    x, target, prices, error, delta = data
    fig = _canvas(f"{case:02}   /   " + tr(*_CASES[case]), trace[0].mode, tr)
    stats = [
        (tr("末步集中式解", "Final central price") + "  λ*", f"{target[-1]:.6f}", INK),
        (tr("总发电", "Generation") + "  (MW)", f"{trace[-1].generation_mw:.5f}", BLUE),
        (tr("总负荷", "Demand") + "  (MW)", f"{trace[-1].demand_mw:.5f}", TEAL),
        (tr("末步失配", "Final mismatch") + "  (MW)", f"{trace[-1].mismatch_mw:.5g}", AMBER),
    ]
    for j, (name, value, color) in enumerate(stats):
        pos = .045 + j * .239
        fig.text(pos, .827, name, fontsize=10, color=MUTED)
        fig.text(pos, .782, value, fontsize=17, weight="bold", color=color)
    _rule(fig, .754)
    start = min(len(trace) - 2, 3 * len(trace) // 4)
    tail = error[start:]
    mag = float(np.nanmax(np.abs(tail)))
    exponent = floor(log10(mag)) if mag else 0
    if -2 <= exponent <= 2:
        exponent = 0
    scaled = tail / 10.0 ** exponent
    titles = [
        tr("在线节点的一致性变量", "Online agent prices") + "  λ",
        tr("系统总功率", "System power") + "  (MW)",
        tr("功率失配绝对值", "Absolute mismatch") + "  |ΔP|  (MW)",
        tr("末段价格偏差", "Final quarter") + "  λᵢ − λ*" +
        (f"  (× 1e{exponent})" if exponent else ""),
    ]
    axes = []
    for j, title in enumerate(titles):
        left = .087 if j % 2 == 0 else .579
        y = .456 if j < 2 else .115
        fig.text(left, y + .239, title, fontsize=12.5, weight="bold", color=INK)
        axes.append(_axes(fig, [left, y, .376, .213], trace, start if j == 3 else 0))
    price, power, residual, zoom = axes
    for values, color in [(prices[:, :10], BLUE), (prices[:, 10:], TEAL)]:
        price.plot(x, values, lw=.95, color=color, alpha=.65)
    price.step(x, target, where="post", lw=1.6, ls="--", color=AMBER)
    power.plot(x, [f.generation_mw for f in trace], lw=2.0, color=BLUE)
    power.plot(x, [f.demand_mw for f in trace], lw=1.6, ls="--", color=TEAL)
    _log(residual, x, delta, BLUE, float(delta.max()))
    zoom.axhline(0, lw=1.1, color=AMBER, ls="--")
    zoom.fill_between(x[start:], np.nanmin(scaled, axis=1), np.nanmax(scaled, axis=1),
                      color=TEAL, alpha=.18)
    zoom.plot(x[start:], np.nanmean(scaled, axis=1), color=TEAL, lw=1.6)
    for ax, items in [
        (price, [(BLUE, "-", tr("发电机", "Generators")), (TEAL, "-", tr("负荷", "Loads")),
                 (AMBER, "--", "λ*")]),
        (power, [(BLUE, "-", tr("总发电", "Generation")), (TEAL, "--", tr("总负荷", "Demand"))]),
    ]:
        keys = [Line2D([], [], lw=2, color=c, ls=style, label=name) for c, style, name in items]
        ax.legend(handles=keys, loc="upper center", bbox_to_anchor=(.5, -.13),
                  frameon=False, ncol=len(keys), fontsize=9, labelcolor=MUTED)
    fig.text(.087, .054, tr("对数坐标，显示下限 1e-10 MW", "Log scale floored at 1e-10 MW"),
             fontsize=9, color=MUTED)
    fig.text(.579, .054, tr("实线为平均偏差，色带为在线节点的偏差范围",
                           "Mean price error and range across online agents"), fontsize=9, color=MUTED)
    note = tr("横轴为仿真时间 (s)。λ* 为集中式解，价格单位为 USD/MW。",
              "Time (s) · λ* is the central solution (USD/MW).")
    if case == 4:
        note += tr("浅橙色表示负荷 29 离线。", " Shading marks load 29 offline.")
    fig.text(.045, .014, note, fontsize=9.5, color=MUTED)
    return fig


def plot_suite(traces, out_dir):
    """Save an overview and four case figures. Import plotting libraries lazily."""
    import matplotlib as mpl
    import numpy as np
    from matplotlib import font_manager

    names = {font.name for font in font_manager.fontManager.ttflist}
    family = next((f for f in ("Microsoft YaHei", "Noto Sans CJK SC", "PingFang SC",
                               "Source Han Sans SC", "WenQuanYi Zen Hei") if f in names), None)

    def tr(zh, en):
        return zh if family else en

    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    series = {key: _series(traces[key], np) for key in _CASES}
    with mpl.rc_context({"font.family": [family or "DejaVu Sans", "DejaVu Sans"],
                         "axes.unicode_minus": False, "text.usetex": False}):
        fig = _overview(traces, series, tr, np)
        fig.savefig(dest / "overview.png")
        for key in _CASES:
            fig = _detail(key, traces[key], series[key], tr, np)
            fig.savefig(dest / f"case{key}.png")
