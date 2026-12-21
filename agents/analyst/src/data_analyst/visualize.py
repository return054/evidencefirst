from __future__ import annotations
from pathlib import Path

def bar_chart(labels, values, output_path, title="Grouped summary", x_label="Category", y_label="Value"):
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("Chart generation requires matplotlib. Install requirements-charts.txt") from exc
    out=Path(output_path); out.parent.mkdir(parents=True,exist_ok=True)
    fig,ax=plt.subplots(figsize=(9,5))
    ax.bar(labels,values)
    ax.set_title(title); ax.set_xlabel(x_label); ax.set_ylabel(y_label)
    ax.tick_params(axis="x",rotation=30)
    fig.tight_layout(); fig.savefig(out,dpi=150); plt.close(fig)
    return out
