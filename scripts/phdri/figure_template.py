"""Reproducible figure script written by PhD Research Intelligence. Run it again to rebuild the figure.

Needs: matplotlib, numpy, pandas (scipy for 95% confidence intervals; openpyxl for .xlsx data).
"""
import hashlib
import json
import math
import sys
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch

CONFIG = {}

PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID, AXIS, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
SEQ = LinearSegmentedColormap.from_list("seq", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
DIV = LinearSegmentedColormap.from_list("div", ["#ec4647", "#efefef", "#257de0"])
MARKS = ["o", "s", "^", "D", "v", "P", "X", "h"]
INFO = {"n": None, "notes": []}


def stop(message):
    print("FIGURE_ERROR " + message, file=sys.stderr)
    raise SystemExit(3)


def load():
    c = CONFIG
    if c.get("data_path"):
        p = Path(c["data_path"])
        if not p.is_absolute():
            p = Path(__file__).resolve().parent / p
        if not p.exists():
            stop(f"The data file {p} was not found.")
        if hashlib.sha256(p.read_bytes()).hexdigest() != c["data_sha256"]:
            print("Warning: the data file has changed since this script was written.", file=sys.stderr)
            INFO["notes"].append("data file changed since the script was written")
        if p.suffix.lower() == ".xlsx":
            df = pd.read_excel(p, sheet_name=c.get("sheet") or 0)
        else:
            try:
                df = pd.read_csv(p, sep=None, engine="python", encoding="utf-8-sig")
            except UnicodeDecodeError:
                df = pd.read_csv(p, sep=None, engine="python", encoding="cp1252")
        df.columns = [str(x).strip() for x in df.columns]
        return df
    return pd.DataFrame(c.get("data") or {})


def take(df, *names):
    names = [n for n in names if n]
    missing = [n for n in names if n not in df.columns]
    if missing:
        stop(f"No such column(s): {missing}. Columns: {list(df.columns)}")
    d = df[list(dict.fromkeys(names))].dropna()
    if len(d) < len(df):
        INFO["notes"].append(f"{len(df) - len(d)} row(s) with missing values left out")
    if d.empty:
        stop("No complete rows for these columns.")
    INFO["n"] = len(d)
    return d


def numeric(d, *names):
    for n in names:
        if n and not pd.api.types.is_numeric_dtype(d[n]):
            stop(f"'{n}' must be numeric for this figure.")


def groups(d, g):
    if not g:
        return [None]
    levels = list(d[g].unique())
    levels = sorted(levels) if all(isinstance(v, (int, float, np.number)) for v in levels) else sorted(levels, key=str)
    if len(levels) > 8:
        stop(f"'{g}' has {len(levels)} groups; the limit is 8. Merge groups or draw separate panels.")
    return levels


def categories(d, x):
    if isinstance(d[x].iloc[0], str):
        return list(dict.fromkeys(d[x]))
    return sorted(d[x].unique())


def spread(v, kind):
    v = np.asarray(v, float)
    if kind == "none" or len(v) < 2:
        return 0.0
    sd = v.std(ddof=1)
    if kind == "sd":
        return sd
    se = sd / math.sqrt(len(v))
    if kind == "se":
        return se
    from scipy import stats

    return se * stats.t.ppf(0.975, len(v) - 1)


def wrap(s, width):
    return "\n".join(textwrap.wrap(str(s), width)) or str(s)


def axes(width_scale=1.0):
    fig, ax = plt.subplots(figsize=(CONFIG["width_mm"] / 25.4 * width_scale, CONFIG["height_mm"] / 25.4), layout="constrained")
    return fig, ax


def tidy(ax, grid="y"):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(AXIS)
        ax.spines[s].set_linewidth(0.8)
    ax.tick_params(colors=INK2, length=3, width=0.8)
    ax.set_axisbelow(True)
    if grid:
        ax.grid(axis=grid, color=GRID, linewidth=0.7)


def ticks(ax, cats):
    longest = max(len(str(c)) for c in cats)
    ax.set_xticks(range(len(cats)))
    room = max(6, int(CONFIG["width_mm"] / 2.2 / len(cats)))
    if len(cats) > 12 or max(len(w) for c in cats for w in str(c).split() or [""]) > room:
        ax.set_xticklabels([wrap(c, 22) for c in cats], rotation=40, ha="right", rotation_mode="anchor")
    else:
        ax.set_xticklabels([wrap(c, room) if longest > room else str(c) for c in cats])


def legend(ax, title=None):
    h, l = ax.get_legend_handles_labels()
    if len(l) > 1:
        ax.legend(h, l, title=title, frameon=False, loc="upper left", bbox_to_anchor=(1.01, 1), borderaxespad=0, labelcolor=INK2)
        ax.get_legend().get_title().set_color(INK2)


def draw_bar(df):
    c = CONFIG
    if not c.get("y"):
        d = take(df, c["x"], c.get("group"))
    else:
        d = take(df, c["x"], c["y"], c.get("group"))
        numeric(d, c["y"])
    cats, gs = categories(d, c["x"]), groups(d, c.get("group"))
    fig, ax = axes()
    slot = min(0.8, 24 / 72 * 25.4 / (c["width_mm"] * 0.8 / len(cats)) * len(gs))
    w = slot / len(gs)
    singles = 0
    for i, g in enumerate(gs):
        part = d if g is None else d[d[c["group"]] == g]
        xs = [j - slot / 2 + w * (i + 0.5) for j in range(len(cats))]
        if c.get("y"):
            vals = [part.loc[part[c["x"]] == k, c["y"]] for k in cats]
            singles += sum(len(v) == 1 for v in vals)
            hs = [v.mean() if len(v) else np.nan for v in vals]
            es = [spread(v, c["error"]) for v in vals]
        else:
            hs, es = [int((part[c["x"]] == k).sum()) for k in cats], None
        ax.bar(xs, hs, w * 0.92, color=PALETTE[i], label=None if g is None else str(g), zorder=2)
        if es and any(es):
            ax.errorbar(xs, hs, yerr=es, fmt="none", ecolor=INK, elinewidth=1, capsize=2.5, zorder=3)
    if singles and c["error"] != "none":
        INFO["notes"].append(f"{singles} bar(s) rest on one value and have no error bar")
    ticks(ax, cats)
    tidy(ax)
    ax.axhline(0, color=AXIS, linewidth=0.8, zorder=2.5)
    legend(ax, c.get("group"))
    return fig, ax, c.get("xlabel") or c["x"], c.get("ylabel") or (f"Mean {c['y']}" if c.get("y") else "Count")


def draw_line(df):
    c = CONFIG
    d = take(df, c["x"], c["y"], c.get("group"))
    numeric(d, c["x"], c["y"])
    fig, ax = axes()
    for i, g in enumerate(groups(d, c.get("group"))):
        part = d if g is None else d[d[c["group"]] == g]
        by = part.groupby(c["x"])[c["y"]]
        m = by.mean()
        e = by.apply(lambda v: spread(v, c["error"])).to_numpy(float)
        if e.any():
            ax.fill_between(m.index, m - e, m + e, color=PALETTE[i], alpha=0.12, linewidth=0)
        ax.plot(m.index, m, color=PALETTE[i], linewidth=2, solid_capstyle="round", marker=MARKS[i] if len(m) <= 15 else None, markersize=6,
                markeredgecolor=SURFACE, markeredgewidth=1, label=None if g is None else str(g))
    tidy(ax)
    legend(ax, c.get("group"))
    return fig, ax, c.get("xlabel") or c["x"], c.get("ylabel") or c["y"]


def draw_scatter(df):
    c = CONFIG
    d = take(df, c["x"], c["y"], c.get("group"))
    numeric(d, c["x"], c["y"])
    fig, ax = axes()
    for i, g in enumerate(groups(d, c.get("group"))):
        part = d if g is None else d[d[c["group"]] == g]
        ax.scatter(part[c["x"]], part[c["y"]], s=34, color=PALETTE[i], marker=MARKS[i], alpha=0.85, edgecolors=SURFACE, linewidths=0.8, label=None if g is None else str(g), zorder=2)
        if c.get("fit") and len(part) > 2 and part[c["x"]].nunique() > 1:
            b, a = np.polyfit(part[c["x"]], part[c["y"]], 1)
            xs = np.array([part[c["x"]].min(), part[c["x"]].max()])
            ax.plot(xs, a + b * xs, color=PALETTE[i], linewidth=1.6, zorder=3)
    if c.get("fit"):
        INFO["notes"].append("lines are least-squares fits" + (" for each group" if c.get("group") else ""))
    tidy(ax, "both")
    legend(ax, c.get("group"))
    return fig, ax, c.get("xlabel") or c["x"], c.get("ylabel") or c["y"]


def _distribution(df, violin):
    c = CONFIG
    d = take(df, c["y"], c.get("x"), c.get("group"))
    numeric(d, c["y"])
    cats = categories(d, c["x"]) if c.get("x") else [None]
    gs = groups(d, c.get("group"))
    fig, ax = axes()
    slot = min(0.8, 0.45 * len(gs))
    w = slot / len(gs)
    rng = np.random.default_rng(0)
    for i, g in enumerate(gs):
        for j, k in enumerate(cats):
            m = pd.Series(True, index=d.index)
            if k is not None:
                m &= d[c["x"]] == k
            if g is not None:
                m &= d[c["group"]] == g
            v = d.loc[m, c["y"]].to_numpy(float)
            if not len(v):
                continue
            pos = j - slot / 2 + w * (i + 0.5)
            if violin and len(v) > 2 and np.ptp(v) > 0:
                for b in ax.violinplot(v, [pos], widths=w * 0.9, showextrema=False)["bodies"]:
                    b.set(facecolor=PALETTE[i], alpha=0.35, edgecolor=PALETTE[i], linewidth=1)
                q = np.percentile(v, [25, 50, 75])
                ax.plot([pos, pos], [q[0], q[2]], color=INK, linewidth=2.5, solid_capstyle="round")
                ax.scatter([pos], [q[1]], s=20, color=SURFACE, edgecolors=INK, linewidths=1, zorder=4)
            else:
                ax.boxplot(v, positions=[pos], widths=w * 0.7, patch_artist=True, showfliers=len(v) > 40, manage_ticks=False,
                           boxprops={"facecolor": PALETTE[i] + "40", "edgecolor": PALETTE[i], "linewidth": 1.2}, medianprops={"color": INK, "linewidth": 1.8},
                           whiskerprops={"color": PALETTE[i], "linewidth": 1.2}, capprops={"color": PALETTE[i], "linewidth": 1.2}, flierprops={"marker": "o", "markersize": 3, "markeredgecolor": PALETTE[i]})
                if len(v) <= 40:
                    ax.scatter(pos + rng.uniform(-w * 0.18, w * 0.18, len(v)), v, s=12, color=PALETTE[i], edgecolors=SURFACE, linewidths=0.4, zorder=3)
        if g is not None:
            ax.scatter([], [], marker="s", s=50, color=PALETTE[i], label=str(g))
    if cats == [None]:
        ax.set_xticks([])
        ax.set_xlim(-0.6, 0.6)
    else:
        ticks(ax, cats)
        ax.set_xlim(-0.6, len(cats) - 0.4)
    INFO["notes"].append("violins show density; bars span the interquartile range and dots mark medians" if violin else
                         "boxes span the interquartile range, lines mark medians, and whiskers reach 1.5 times that range")
    if not violin and d.groupby([x for x in (c.get("x"), c.get("group")) if x]).size().min() <= 40 if (c.get("x") or c.get("group")) else len(d) <= 40:
        INFO["notes"].append("points are individual values")
    tidy(ax)
    legend(ax, c.get("group"))
    return fig, ax, c.get("xlabel") or c.get("x") or "", c.get("ylabel") or c["y"]


def draw_box(df):
    return _distribution(df, False)


def draw_violin(df):
    return _distribution(df, True)


def draw_histogram(df):
    c = CONFIG
    col = c.get("x") or c.get("y")
    d = take(df, col, c.get("group"))
    numeric(d, col)
    gs = groups(d, c.get("group"))
    edges = np.histogram_bin_edges(d[col], bins=c.get("bins") or "auto")
    fig, ax = axes()
    for i, g in enumerate(gs):
        v = d[col] if g is None else d.loc[d[c["group"]] == g, col]
        if len(gs) == 1:
            ax.hist(v, edges, color=PALETTE[i], edgecolor=SURFACE, linewidth=1.2)
        else:
            ax.hist(v, edges, histtype="step", color=PALETTE[i], linewidth=1.8, label=str(g))
    tidy(ax)
    legend(ax, c.get("group"))
    return fig, ax, c.get("xlabel") or col, c.get("ylabel") or "Count"


def _cells(ax, M, texts, colours):
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            r, g, b, _ = colours(M[i, j])
            dark = 0.299 * r + 0.587 * g + 0.114 * b < 0.55
            ax.text(j, i, texts[i][j], ha="center", va="center", color=SURFACE if dark else INK, fontsize=8)


def draw_heatmap(df):
    c = CONFIG
    cols = c.get("columns") or list(df.select_dtypes("number").columns)
    if len(cols) < 2:
        stop("A correlation heatmap needs at least two numeric columns.")
    if len(cols) > 20:
        stop("Choose at most 20 columns for a heatmap.")
    d = take(df, *cols)
    numeric(d, *cols)
    if (d.nunique() < 2).any():
        stop("Some columns do not vary, so they have no correlation.")
    M = d.corr().to_numpy()
    fig, ax = axes()
    im = ax.imshow(M, cmap=DIV, vmin=-1, vmax=1)
    if len(cols) <= 12:
        _cells(ax, M, [[f"{v:.2f}".replace("-0.00", "0.00") for v in r] for r in M], lambda v: DIV((v + 1) / 2))
    ax.set_xticks(range(len(cols)), [wrap(x, 18) for x in cols], rotation=40, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(len(cols)), [wrap(x, 22) for x in cols])
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=INK2)
    ax.set_xticks(np.arange(-0.5, len(cols)), minor=True)
    ax.set_yticks(np.arange(-0.5, len(cols)), minor=True)
    ax.grid(which="minor", color=SURFACE, linewidth=2)
    ax.tick_params(which="minor", length=0)
    b = fig.colorbar(im, ax=ax, shrink=0.8)
    b.set_label("Pearson r", color=INK2)
    b.outline.set_visible(False)
    b.ax.tick_params(colors=INK2)
    INFO["notes"].append("cells show Pearson correlations on complete rows")
    return fig, ax, c.get("xlabel") or "", c.get("ylabel") or ""


def draw_forest(df):
    c = CONFIG
    lab, est, lo, hi = c["label"], c["estimate"], c["low"], c["high"]
    d = take(df, lab, est, lo, hi)
    numeric(d, est, lo, hi)
    if ((d[lo] > d[est]) | (d[est] > d[hi])).any():
        stop("Every estimate must lie between its low and high limits.")
    if c.get("log_scale") and (d[[est, lo, hi]] <= 0).any().any():
        stop("A log scale needs positive values.")
    fig, ax = axes()
    ys = np.arange(len(d))[::-1]
    ax.axvline(c["null_value"], color=INK2, linewidth=1.2, linestyle=(0, (6, 4)), zorder=1)
    ax.hlines(ys, d[lo], d[hi], color=PALETTE[0], linewidth=2)
    ax.scatter(d[est], ys, s=44, marker="s", color=PALETTE[0], edgecolors=SURFACE, linewidths=1, zorder=3)
    ax.set_yticks(ys, [wrap(x, 28) for x in d[lab]])
    for y, a, b, e in zip(ys, d[lo], d[hi], d[est]):
        ax.annotate(f"{e:.2f} [{a:.2f}, {b:.2f}]", (1.02, y), xycoords=("axes fraction", "data"), va="center", fontsize=8, color=INK2)
    if c.get("log_scale"):
        ax.set_xscale("log")
        lims = d[lo].min(), d[hi].max()
        marks = [m * 10.0 ** k for k in range(-6, 7) for m in (1, 2, 5)]
        marks = [m for m in marks if lims[0] * 0.8 <= m <= lims[1] * 1.2] or [c["null_value"]]
        if len(marks) > 8:
            marks = [m for m in marks if f"{m:e}".startswith("1.0")]
        ax.set_xticks(marks, [f"{m:g}" for m in marks])
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_ylim(-0.6, len(d) - 0.4)
    tidy(ax, "x")
    INFO["n"] = None
    INFO["notes"].append(f"{len(d)} estimates with intervals as supplied; the dashed line marks {c['null_value']:g}")
    return fig, ax, c.get("xlabel") or est, c.get("ylabel") or ""


def draw_confusion(df):
    c = CONFIG
    d = take(df, c["y_true"], c["y_pred"]).astype(str)
    t, p = d[c["y_true"]], d[c["y_pred"]]
    labels = sorted(set(t) | set(p))
    if len(labels) > 15:
        stop("A confusion matrix can show at most 15 classes.")
    M = pd.crosstab(t, p).reindex(index=labels, columns=labels, fill_value=0).to_numpy()
    R = M / np.maximum(M.sum(axis=1, keepdims=True), 1)
    fig, ax = axes()
    im = ax.imshow(R, cmap=SEQ, vmin=0, vmax=1)
    _cells(ax, R, [[f"{M[i, j]}\n{R[i, j]:.0%}" if len(labels) <= 8 else str(M[i, j]) for j in range(len(labels))] for i in range(len(labels))], SEQ)
    ax.set_xticks(range(len(labels)), [wrap(x, 14) for x in labels], rotation=40 if max(map(len, labels)) > 8 else 0, ha="right" if max(map(len, labels)) > 8 else "center")
    ax.set_yticks(range(len(labels)), [wrap(x, 18) for x in labels])
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=INK2)
    b = fig.colorbar(im, ax=ax, shrink=0.8)
    b.set_label("Share of true class", color=INK2)
    b.outline.set_visible(False)
    INFO["notes"].append("cells show counts" + (" and row percentages" if len(labels) <= 8 else ""))
    return fig, ax, c.get("xlabel") or "Predicted class", c.get("ylabel") or "True class"


def _box(ax, x, y, w, h, text, face="#f4f8fd", edge=PALETTE[0], size=8.5):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=1.5", facecolor=face, edgecolor=edge, linewidth=1.1, zorder=2))
    ax.text(x, y, text, ha="center", va="center", fontsize=size, color=INK, zorder=3)


def _arrow(ax, a, b, style="solid"):
    ax.annotate("", b, a, arrowprops={"arrowstyle": "-|>", "color": INK2, "linewidth": 1.1, "linestyle": style, "shrinkA": 0, "shrinkB": 0, "mutation_scale": 9}, zorder=1)


def _canvas(w, h):
    """Axes in millimetres, so that box sizes can be computed from text length."""
    fig = plt.figure(figsize=(w / 25.4, h / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, w), ylim=(0, h))
    ax.axis("off")
    return fig, ax


def draw_framework(_):
    c = CONFIG
    nodes, layers = {n["id"]: n for n in c["nodes"]}, {}
    for n in c["nodes"]:
        layers.setdefault(n["layer"], []).append(n["id"])
    order = sorted(layers)
    W, top = c["width_mm"], 12 if c.get("title") else 4
    gap = max(16, max((len(wrap(e.get("label") or "", 14).split("\n")[0]) for e in c["edges"]), default=0) * 1.7 + 8)
    bw = (W - 8 - gap * (len(order) - 1)) / len(order)
    if bw < 18:
        stop("The diagram is too wide. Use fewer layers, a larger width_mm, or kind 'workflow'.")
    chars = max(8, int(bw / 1.75))
    text = {i: wrap(n["label"], chars) for i, n in nodes.items()}
    size = {i: 7 + 3.9 * len(t.split("\n")) for i, t in text.items()}
    col = {i: k for k, l in enumerate(order) for i in layers[l]}
    row = {i: j for l in order for j, i in enumerate(layers[l])}
    # edges that skip a layer, run backwards or pass a neighbour use a lane outside the boxes
    detour = [e for e in c["edges"] if (col[e["to"]] - col[e["from"]] not in (0, 1)) or (col[e["to"]] == col[e["from"]] and abs(row[e["to"]] - row[e["from"]]) != 1)]
    def upper(e):
        return row[e["from"]] < len(layers[order[col[e["from"]]]]) / 2 and col[e["to"]] >= col[e["from"]]
    up, down = [e for e in detour if upper(e)], [e for e in detour if not upper(e)]
    pad_top, pad_low = 7 * len(up), 7 * len(down)
    H = max(sum(size[i] + 9 for i in ids) for ids in layers.values()) + top + 4 + pad_top + pad_low
    fig, ax = _canvas(W, H)
    pos = {}
    for k, l in enumerate(order):
        room = H - top - pad_top - pad_low
        free = (room - sum(size[i] for i in layers[l])) / (len(layers[l]) + 1)
        y = H - top - pad_top - free
        for i in layers[l]:
            pos[i] = (4 + bw / 2 + k * (bw + gap), y - size[i] / 2)
            y -= size[i] + free
    for i, (x, y) in pos.items():
        _box(ax, x, y, bw, size[i], text[i])
    for e in c["edges"]:
        (x1, y1), (x2, y2) = pos[e["from"]], pos[e["to"]]
        style = e.get("style", "solid")
        if e in detour:
            above = e in up
            k = (up if above else down).index(e)
            lane = H - top - 7 * k - 3 if above else 7 * k + 4
            shift = 3 + 2.2 * detour.index(e)
            y1 += (1 if above else -1) * size[e["from"]] / 4
            y2 += (1 if above else -1) * size[e["to"]] / 4
            xs, xe = x1 + bw / 2, x2 - bw / 2
            if col[e["from"]] == len(order) - 1:
                xs = x1 - bw / 2
                gx1 = xs - shift
            else:
                gx1 = xs + shift
            if col[e["to"]] == 0:
                xe = x2 + bw / 2
                gx2 = xe + shift
            else:
                gx2 = xe - shift
            ax.plot([xs, gx1, gx1, gx2, gx2], [y1, y1, lane, lane, y2], color=INK2, linewidth=1.1, linestyle=style, zorder=1)
            _arrow(ax, (gx2, y2), (xe, y2), "solid")
            if e.get("label"):
                ax.text((gx1 + gx2) / 2, lane, e["label"], fontsize=7.5, color=INK2, ha="center", va="center", bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 1}, zorder=4)
            continue
        if x1 == x2:
            s = 1 if y2 < y1 else -1
            a, b = (x1, y1 - s * size[e["from"]] / 2), (x2, y2 + s * size[e["to"]] / 2)
        else:
            a, b = (x1 + bw / 2, y1), (x2 - bw / 2, y2)
        _arrow(ax, a, b, style)
        if e.get("label"):
            f = 0.4 if y1 != y2 and x1 != x2 else 0.5
            lx, ly = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
            flat = x1 != x2 and abs(y1 - y2) < 1
            ax.text(lx + (2 if x1 == x2 else 0), ly + (1 if flat else 0), wrap(e["label"], 14), fontsize=7.5, color=INK2, ha="left" if x1 == x2 else "center",
                    va="bottom" if flat else "center", bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 1}, zorder=4)
    if any(e.get("style") == "dashed" for e in c["edges"]):
        INFO["notes"].append("dashed arrows: [state their meaning]")
    return fig, ax, None, None


def draw_workflow(_):
    c = CONFIG
    W, top = c["width_mm"], 12 if c.get("title") else 4
    ids = [n["id"] for n in c["nodes"]]
    bw = min(100, W * 0.6)
    text = {n["id"]: wrap(n["label"], int(bw / 1.75)) for n in c["nodes"]}
    size = {i: 7 + 3.9 * len(t.split("\n")) for i, t in text.items()}
    H = sum(size.values()) + 9 * (len(ids) - 1) + top + 4
    fig, ax = _canvas(W, H)
    pos, y = {}, H - top
    for i in ids:
        pos[i] = (W / 2, y - size[i] / 2)
        y -= size[i] + 9
        _box(ax, *pos[i], bw, size[i], text[i])
    edges = c["edges"] or [{"from": a, "to": b} for a, b in zip(ids, ids[1:])]
    side = {1: 0, -1: 0}
    for e in edges:
        i, j = ids.index(e["from"]), ids.index(e["to"])
        (x1, y1), (x2, y2) = pos[e["from"]], pos[e["to"]]
        if j == i + 1:
            _arrow(ax, (x1, y1 - size[e["from"]] / 2), (x2, y2 + size[e["to"]] / 2), e.get("style", "solid"))
            if e.get("label"):
                ax.text(x1 + 2, (y1 - size[e["from"]] / 2 + y2 + size[e["to"]] / 2) / 2, e["label"], fontsize=7.5, color=INK2, va="center")
        else:  # skips go right, loops go left
            s = 1 if j > i else -1
            side[s] += 1
            xe = W / 2 + s * bw / 2
            xo = xe + s * min(5 + 5 * side[s], (W - bw) / 2 - 2)
            ax.plot([xe, xo, xo], [y1, y1, y2], color=INK2, linewidth=1.1, linestyle=e.get("style", "solid"), zorder=1)
            _arrow(ax, (xo, y2), (xe, y2), e.get("style", "solid"))
            if e.get("label"):
                ax.text(xo + s * 1.2, (y1 + y2) / 2, wrap(e["label"], 12), fontsize=7.5, color=INK2, va="center", ha="left" if s > 0 else "right")
    return fig, ax, None, None


def draw_prisma(_):
    c, n = CONFIG, CONFIG["counts"]
    def parts(v, name):
        return "".join(f"\n{wrap(k, 34)} (n = {x})" for k, x in v.items()) if isinstance(v, dict) else ""
    tot = lambda v: sum(v.values()) if isinstance(v, dict) else (v or 0)
    main = [f"Records identified (n = {tot(n['identified'])})" + parts(n["identified"], "")]
    if tot(n.get("other_sources")):
        main[0] += f"\nOther sources (n = {tot(n['other_sources'])})"
    main += [f"Records screened (n = {n['screened']})", f"Reports sought for retrieval (n = {n['sought']})", f"Reports assessed for eligibility (n = {n['assessed']})", f"Studies included in review (n = {n['included_studies']})"]
    rem = f"Records removed before screening\nDuplicates (n = {tot(n.get('duplicates'))})" + (f"\nAutomation tools (n = {n['automation_excluded']})" if n.get("automation_excluded") else "")
    side = [rem, f"Records excluded (n = {tot(n['excluded_screening'])})", f"Reports not retrieved (n = {tot(n.get('not_retrieved'))})", f"Reports excluded (n = {tot(n['excluded_fulltext'])})" + parts(n["excluded_fulltext"], ""), None]
    W, top = c["width_mm"], 12 if c.get("title") else 4
    bw = (W - 8 - 14) / 2
    hs = [max(6 + 3.9 * len(a.split("\n")), 6 + 3.9 * len(b.split("\n")) if b else 0, 11) for a, b in zip(main, side)]
    H = sum(hs) + 8 * 4 + top + 4
    fig, ax = _canvas(W, H)
    y, xl, xr, prev = H - top, 4 + bw / 2, W - 4 - bw / 2, None
    for a, b, h in zip(main, side, hs):
        cy = y - h / 2
        _box(ax, xl, cy, bw, h, a, size=8)
        if prev is not None:
            _arrow(ax, (xl, prev), (xl, y))
        if b:
            _box(ax, xr, cy, bw, h, b, face="#f9f9f9", edge=AXIS, size=8)
            _arrow(ax, (xl + bw / 2, cy), (xr - bw / 2, cy))
        prev, y = y - h, y - h - 8
    return fig, ax, None, None


def main():
    c = CONFIG
    plt.rcdefaults()  # ignore personal matplotlib settings, so that every computer draws the same figure
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"], "font.size": 9, "axes.labelcolor": INK2, "text.color": INK,
                         "axes.titlesize": 10, "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none", "figure.facecolor": SURFACE, "savefig.facecolor": SURFACE})
    diagram = c["kind"] in ("framework", "workflow", "prisma")
    fig, ax, xl, yl = globals()["draw_" + c["kind"]](None if diagram else load())
    if not diagram:
        ax.set_xlabel(xl)
        ax.set_ylabel(yl)
    title = " ".join(filter(None, ["[ILLUSTRATIVE DATA]" if c.get("illustrative") else "[SIMULATED DATA]" if c.get("simulated") else "", c.get("title") or ""]))
    if title and diagram:
        ax.text(4, ax.get_ylim()[1] - 5, title, fontsize=10, weight="bold", va="center")
    elif title:
        ax.set_title(wrap(title, int(c["width_mm"] / 2)), loc="left", color=INK, weight="bold")
    out = Path(__file__).resolve().parent
    files = []
    for ext in c["formats"]:
        f = out / f"{c['name']}.{ext}"
        meta = {"png": {"Software": None}, "pdf": {"CreationDate": None}, "svg": {"Date": None}}.get(ext)
        fig.savefig(f, dpi=c["dpi"], metadata=meta)
        files.append(str(f))
    print("FIGURE_INFO " + json.dumps({"files": files, **INFO}))


if __name__ == "__main__":
    main()
