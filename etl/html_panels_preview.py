"""Draw page 01's HTML panels without Power BI, check them against HTML Content Secure's published
rules, and write the DAX that checks the live model.

    python etl/html_panels_preview.py [out.html] [year]

The figures are worked out in pandas from data/, for every year choice and some cross-filters, then
put through the templates the measures use. etl/checks/verify_html_panels.dax asks the model whether
its measures return exactly that text, so nothing in the check comes from DAX.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

import milestone_html as mh
import milestone_kpi as kpi
from milestone_html import fill, rounded
from html_panels import AREA_CSS, AREA_MEASURE, CARDS, CARDS_MEASURE, HIGH, T, WIDE

ROOT = Path(__file__).resolve().parents[1]


def load() -> pd.DataFrame:
    f = pd.read_csv(ROOT / "data" / "fact_sales.csv", parse_dates=["OrderDate"])
    f = f.merge(pd.read_csv(ROOT / "data" / "dim_product.csv")[["ProductKey", "Category"]], validate="m:1")
    return f.merge(pd.read_csv(ROOT / "data" / "dim_geography.csv")[["GeographyKey", "State"]], validate="m:1")


def cards(f: pd.DataFrame, year: int) -> str:
    def value(measure, a, b):
        d = f[(f.OrderDate >= a) & (f.OrderDate < b)]
        orders = d.OrderID.nunique()
        return {"Sales": d.Sales.sum(), "Orders": orders, "Customers": d.CustomerID.nunique(),
                "Average Order Value": d.Sales.sum() / orders if orders else 0}[measure]
    return kpi.cards_html(CARDS, pd.Timestamp(year, 12, 31), pd.Timestamp(2021, 1, 1), value)


def area(f: pd.DataFrame, y: int) -> str:
    (s1, o1), (s0, o0) = ((d.Sales.sum(), d.OrderID.nunique()) for d in (f[f.OrderDate.dt.year == n] for n in (y, y - 1)))
    if not o1:
        return ""
    a1, a0 = s1 / o1, s0 / o0 if o0 else 0
    r1, r0 = int(rounded(a1)), int(rounded(a0))
    across, up = WIDE / max(o1, o0), HIGH / max(a1, a0)

    def change(now, was):
        if not o0:
            return ""
        p = 100 * (now - was) / was
        return f", level with {y - 1}" if rounded(abs(p), 1) == "0.0" else f", {'up' if p > 0 else 'down'} {rounded(abs(p), 1)}%"
    if o0:
        each = "more" if r1 > r0 else "less"
        title = f"{y} sold {'more' if o1 > o0 else 'less' if o1 < o0 else 'as'} often" + (
            ", for the same amount each time" if r1 == r0 else ", not more each time" if o1 > o0 and r1 < r0
            else f", and {each} each time" if o1 > o0 or (o1 < o0 and r1 < r0) else f", but {each} each time")
        side = fill(T["side"], more="The same orders" if o1 == o0 else f"{'+' if o1 > o0 else '-'}{abs(o1 - o0):,} orders",
                    o0=f"{o0:,}", o1=f"{o1:,}", before=y - 1,
                    worth="The same per order" if r1 == r0 else f"${abs(r1 - r0):,} {each} per order", a0=f"${r0:,}", a1=f"${r1:,}")
    else:
        title = f"{y}: {o1:,} order{' of' if o1 == 1 else 's averaging'} ${r1:,}"
        side = fill(T["alone"], year=y) if y == 2021 else fill(T["nothing"], before=y - 1)
    return fill(T["area"], title=title, dashed=f" Dashed: {y - 1}." if o0 else "", w=rounded(o1 * across, 1), h=rounded(a1 * up, 1),
                sx=rounded(o0 / o1, 4) if o0 else "0", sy=rounded(a0 / a1, 4) if o0 else "1",
                old=fill(T["old"], w=rounded(o0 * across, 1), h=rounded(a0 * up, 1)) if o0 else "",
                sales=kpi.show(s1, "money", "$"), year=y, change=change(s1, s0), orders=f"{o1:,}", orderchange=change(o1, o0),
                mid=rounded(20 + a1 * up / 2, 1), each=f"${r1:,}", side=side)


def main() -> None:
    f = load()
    mh.check_css(kpi.CSS), mh.check_css(AREA_CSS)
    rows, shown = [], {}
    states = [("No year picked", 2024, f, "")] + [(str(y), y, f, f"'Date'[Year] = {y}") for y in range(2021, 2025)]
    states += [(f"{y}, {c}", y, f[f.Category == c], f"'Date'[Year] = {y}, 'Product'[Category] = \"{c}\"")
               for y in range(2021, 2025) for c in ("Furniture", "Technology")]
    states += [(f"{y}, {s}", y, f[f.State == s], f"'Date'[Year] = {y}, 'Geography'[State] = \"{s}\"")
               for y in range(2021, 2025) for s in ("Vermont", "Wyoming", "Maine")]
    for label, y, d, where in states:
        for name, text in ((CARDS_MEASURE, cards(d, y)), (AREA_MEASURE, area(d, y))):
            mh.check(text)
            shown[label, name] = text
            asked = f"CALCULATE([{name}]{', ' + where if where else ''})"
            rows.append((f"{label}: {name}", asked if text else f'IF(ISBLANK({asked}), "")', text))
    (ROOT / "etl" / "checks").mkdir(exist_ok=True)
    (ROOT / "etl" / "checks" / "verify_html_panels.dax").write_text(mh.checks_query(
        "// Page 01, Overview: run in Power BI Desktop's DAX query view, after a refresh.\n"
        f"// {len(rows)} checks. Each compares a measure with the text worked out in pandas by etl/html_panels_preview.py,\n"
        "// which wrote this file. Every row should say True.\n", rows), encoding="utf-8", newline="\n")
    print(f"HTML and stylesheets pass the visual's published rules; {len(rows)} checks written")
    if len(sys.argv) > 1:
        import build_report
        label = sys.argv[2] if len(sys.argv) > 2 else "No year picked"
        Path(sys.argv[1]).write_text(mh.preview(build_report.page_overview()[1],
                                     {n: t for (s, n), t in shown.items() if s == label}), encoding="utf-8")


if __name__ == "__main__":
    main()
