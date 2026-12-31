"""The two HTML panels on page 01, Overview: the headline cards and the sales-as-an-area panel.
Templates, stylesheet and the measures that fill them. Installed by etl/build_model.py, placed by
etl/build_report.py, and worked out a second time in pandas by etl/html_panels_preview.py.
"""

from __future__ import annotations

from pathlib import Path

import milestone_kpi as kpi
from milestone_html import BASE_CSS, STILL, dax, fmt
from milestone_pbir import add_table_refs, measure as M, measure_table_tmdl, write_lines

ENTITY = "Panel Metrics"
CARDS_MEASURE, AREA_MEASURE = "Overview Cards HTML", "Sales Area HTML"

CARDS = [kpi.card("Sales", "Sales", "money"), kpi.card("Orders", "Orders", "count"),
         kpi.card("Average order", "Average Order Value", "money"), kpi.card("Customers", "Customers", "count")]

WIDE, HIGH = 520, 330    # the larger of the two years fills this on each side
AREA_CSS = BASE_CSS + """
.st { position: relative; height: 416px; }
.r { position: absolute; left: 70px; bottom: 38px; }
.new { background: #FF6A00; transform-origin: left bottom; animation: gr 1.6s cubic-bezier(.4,0,.2,1) .9s backwards; }
@keyframes gr { from { transform: scale(var(--sx), var(--sy)); background: #C7C7CC; } }
.old { border: 2px dashed #3A3A3C; }
.lab { position: absolute; font-size: 13px; color: #636366; } .lab b { font-size: 17px; color: #000000; }
.mid { left: 90px; bottom: 66px; font-size: 15px; line-height: 1.4; color: #000000; } .mid b { display: block; font-size: 34px; line-height: 1.2; }
.each { left: 0; width: 62px; text-align: right; }
.side { position: absolute; left: 630px; top: 40px; width: 230px; font-size: 14px; line-height: 1.5; }
.side b { display: block; font-size: 24px; line-height: 1.3; color: #000000; } .side p { margin-bottom: 18px; }
""" + STILL

T = {
    "area": "<div class='panel'><h2>{title}</h2><p class='note'>The area is sales: orders across, average order up.{dashed}</p>"
            "<div class='st'><div class='r new' style='width:{w}px;height:{h}px;--sx:{sx};--sy:{sy}'></div>{old}"
            "<div class='lab mid'><b>{sales}</b>sales in {year}{change}</div>"
            "<p class='lab' style='left:70px;bottom:8px'><b>{orders}</b> orders{orderchange}</p>"
            "<p class='lab each' style='bottom:{mid}px'><b>{each}</b><br>an order</p><div class='side'>{side}</div></div></div>",
    "old": "<div class='r old' style='width:{w}px;height:{h}px'></div>",
    "side": "<p><b>{more}</b>{o0} in {before} to {o1}</p><p><b>{worth}</b>{a0} in {before} to {a1}</p>",
    "alone": "<p>{year} is the first year in the data, so there is no year before it to draw.</p>",
    "nothing": "<p>There were no sales in {before} to compare with.</p>",
}


def area_dax() -> str:
    def change(now, was):
        return (f'IF(ISBLANK({was}), "", IF(ROUND(ABS(100 * ({now} - {was}) / {was}), 1) = 0, ", level with " & _y - 1, '
                f'", " & IF({now} > {was}, "up ", "down ") & {fmt(f"ABS(100 * ({now} - {was}) / {was})", "0.0")} & "%"))')
    money = f'IF(_s1 >= 999500, "$" & {fmt("_s1 / 1000000", "0.00")} & "m", IF(_s1 >= 9999.5, "$" & {fmt("_s1 / 1000")} & "k", "$" & {fmt("_s1", "#,0")}))'
    side = dax(T["side"],
               more=f'IF(_o1 = _o0, "The same orders", IF(_o1 > _o0, "+", "-") & {fmt("ABS(_o1 - _o0)", "#,0")} & " orders")',
               o0=fmt("_o0", "#,0"), o1=fmt("_o1", "#,0"), before="(_y - 1)",
               worth=f'IF(_r1 = _r0, "The same per order", "$" & {fmt("ABS(_r1 - _r0)", "#,0")} & IF(_r1 > _r0, " more", " less") & " per order")',
               a0=f'"$" & {fmt("_r0", "#,0")}', a1=f'"$" & {fmt("_r1", "#,0")}')
    return f"""
VAR _y = YEAR(MAX('Date'[Date]))
VAR _s1 = CALCULATE([Sales], REMOVEFILTERS('Date'), 'Date'[Year] = _y)
VAR _s0 = CALCULATE([Sales], REMOVEFILTERS('Date'), 'Date'[Year] = _y - 1)
VAR _o1 = CALCULATE([Orders], REMOVEFILTERS('Date'), 'Date'[Year] = _y)
VAR _o0 = CALCULATE([Orders], REMOVEFILTERS('Date'), 'Date'[Year] = _y - 1)
VAR _a1 = DIVIDE(_s1, _o1)
VAR _a0 = DIVIDE(_s0, _o0)
VAR _r1 = ROUND(_a1, 0)
VAR _r0 = ROUND(_a0, 0)
VAR _across = {WIDE} / MAX(_o1, _o0)
VAR _up = {HIGH} / MAX(_a1, _a0)
VAR _none = ISBLANK(_o0)
VAR _title =
    IF(_none, _y & ": " & {fmt('_o1', '#,0')} & IF(_o1 = 1, " order of $", " orders averaging $") & {fmt('_r1', '#,0')},
        _y & " sold " & IF(_o1 > _o0, "more often", IF(_o1 < _o0, "less often", "as often"))
            & SWITCH(TRUE(),
                _r1 = _r0, ", for the same amount each time",
                _o1 > _o0 && _r1 < _r0, ", not more each time",
                _o1 > _o0 || (_o1 < _o0 && _r1 < _r0), ", and " & IF(_r1 > _r0, "more", "less") & " each time",
                ", but " & IF(_r1 > _r0, "more", "less") & " each time"))
VAR _side = IF(_none, IF(_y = YEAR(CALCULATE(MIN('Date'[Date]), REMOVEFILTERS('Date'))), {dax(T['alone'], year='_y')}, {dax(T['nothing'], before='(_y - 1)')}), {side})
VAR _old = IF(_none, "", {dax(T['old'], w=fmt('_o0 * _across', '0.0'), h=fmt('_a0 * _up', '0.0'))})
RETURN
    IF(NOT ISBLANK(_o1), {dax(T['area'], title='_title', dashed='IF(_none, "", " Dashed: " & _y - 1 & ".")',
        w=fmt('_o1 * _across', '0.0'), h=fmt('_a1 * _up', '0.0'),
        sx=f'IF(_none, "0", {fmt("DIVIDE(_o0, _o1)", "0.0000")})', sy=f'IF(_none, "1", {fmt("DIVIDE(_a0, _a1)", "0.0000")})',
        old='_old', sales=money, year='_y', change=change('_s1', '_s0'), orders=fmt('_o1', '#,0'), orderchange=change('_o1', '_o0'),
        mid=fmt('20 + _a1 * _up / 2', '0.0'), each='"$" & ' + fmt('_r1', '#,0'), side='_side')})"""


def measures() -> list[dict]:
    return [
        M(CARDS_MEASURE, kpi.cards_dax(CARDS, "MAX('Date'[Date])"), None,
          "Page 01's headline cards as HTML: sales, orders, average order and customers for the latest year in "
          "view, the change on the year before, and both years by month."),
        M(AREA_MEASURE, area_dax(), None,
          "Page 01's area panel as HTML: the latest year in view as a rectangle, orders across and average order "
          "up, over a dashed outline of the year before."),
    ]


def install_model(defn: Path, tag) -> None:
    write_lines(defn / "tables" / f"{ENTITY}.tmdl", measure_table_tmdl(
        ENTITY, measures(), tag, "The HTML panels on page 01, Overview. Generated by etl/html_panels.py - edit that, not this."))
    add_table_refs(defn / "model.tmdl", [ENTITY], after="ref table Metrics")
