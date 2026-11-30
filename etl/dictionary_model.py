"""The model behind the Metric definitions page: a data dictionary the model writes about itself.

Three calculated tables read the model's own metadata at refresh with INFO.VIEW.MEASURES(), so
the page cannot drift from the model. Nothing on it is typed by hand: add a measure, refresh,
and it is listed with its description, its formula, what it is built from and what calls it.

The functions are the one exception. The engine refuses INFO.USERDEFINEDFUNCTIONS() inside a
calculated table ("cannot be used in the expression of a measure, calculated column, or
calculated table") and there is no INFO.VIEW equivalent yet, so the build writes the function
rows into the table expression from model_functions.FUNCTIONS - the same source functions.tmdl
is generated from.

* Model Dictionary - one row per measure or function: name, kind, folder, description.
* Model Code       - one row per line of each formula, so a matrix can show the DAX as code and
                     scroll it. A formula in one cell cannot scroll: a tall row is simply cut off.
* Model Lineage    - one row per (item, item it calls), found by searching each formula for
                     "[Measure name]" or "Function.Name(".

The dictionary carries no data type or format string. INFO.VIEW.MEASURES() returns both to a
query, but inside a calculated table [FormatString] comes back empty and reading [DataType] or
[FormatStringDefinition] fails the refresh with an internal engine error
(XMStringStore::StringByIndex, Desktop 2.160). Name, folder, description, formula and data
category are safe.

DESCRIPTIONS fills the gap for measures the other modules left undocumented. A dictionary with
blank definitions is worse than none, so build_model.py fails on a measure with neither.
"""

from __future__ import annotations

import model_functions

FOLDER = "Definitions page"
DEFAULT_ITEM = "Sales Comparison"
DICT, CODE, LINEAGE = "Model Dictionary", "Model Code", "Model Lineage"
NBSP4 = "REPT(UNICHAR(160), 4)"
# Stands in for a real '|' while PATHITEM splits on '|'. UNICHAR(7) would be the obvious choice
# and the engine refuses it: "Function 'UNICHAR' does not return invalid XML characters."
HOLD = "UNICHAR(8214)"

# Fallback descriptions, keyed by measure name. A doc string on the measure itself wins.
DESCRIPTIONS = {
    "Sales": "Total sales value in dollars. The only amount in the data: there is no profit, quantity or discount.",
    "Order Lines": "Rows of the fact table. One order line is one product on one order.",
    "Products Sold": "Distinct products with at least one sale in the period.",
    "Average Order Value": "Sales divided by distinct orders.",
    "Average Line Value": "Sales divided by order lines: the typical value of one product on one order.",
    "Sales per Customer": "Sales divided by the customers who ordered in the period.",
    "Orders per Customer": "Distinct orders divided by the customers who ordered in the period.",
    "Lines per Order": "Order lines divided by distinct orders: how many different products a typical order carries.",
    "Orders PY": "Distinct orders in the same period a year earlier.",
    "Orders YoY %": "Change in orders on the same period a year earlier. Blank in 2021, the first year.",
    "Customers PY": "Customers who ordered in the same period a year earlier.",
    "Customers YoY %": "Change in active customers on the same period a year earlier. Blank in 2021, the first year.",
    "Sales YTD": "Sales from 1 January to the last date in the period.",
    "Product Rank": "Position by sales among the products on the visual, 1 for the largest. Ties share a rank.",
    "Customer Rank": "Position by sales among the customers on the visual, 1 for the largest. Ties share a rank.",
    "State Rank": "Position by sales among the states on the visual, 1 for the largest. Ties share a rank.",
    "New Customer Share": "New customers as a share of all customers who ordered in the period.",
    "Sales from New Customers": "Sales to customers whose first ever order falls in the period.",
    "Sales from Returning Customers": "Sales to customers whose first order was before the period.",
    "Returning Sales Share": "Share of sales that came from customers who had ordered before the period.",
    "Period End Label": "The month and year the period ends in, as text for a title.",
    "Latest Order Date": "The most recent order date in the data under the current filters.",
    "Comparison Year": "The year the Revenue page compares with: the selected year less one or two.",
    "Sales vs Comparison": "Sales less sales in the comparison year, in dollars. Blank when the comparison year is before the data starts.",
    "Sales vs Comparison %": "The change in sales on the comparison year as a percentage of the comparison year.",
    "Orders Comparison": "Distinct orders in the same dates of the comparison year.",
    "Orders vs Comparison %": "Change in orders on the comparison year.",
    "Average Order Value Comparison": "Average order value in the comparison year.",
    "Average Order Value vs Comparison %": "Change in average order value on the comparison year.",
    "Line View Selected": "Month or Cumulative, as chosen on the Revenue page line chart buttons. Month when nothing is chosen.",
    "Comparison Line": "The comparison year on the Revenue page line chart: each month, or the running total to that month.",
    "Sub-categories In Play": "Sub-categories that sold in the selected year, the comparison year, or both.",
    "Sub-categories Above Comparison": "Sub-categories whose sales beat the comparison year.",
    "Title Variance Chart": "Title of the monthly variance chart on the Revenue page, naming the comparison year.",
    "Title Line Chart": "Title of the Revenue page line chart, naming both years and the view.",
    "Subtitle Line Chart": "The finding under the line chart title: months above the comparison year, or the gap at the year end.",
    "Subtitle Variance Chart": "The finding under the variance chart title: the month that added most and the month that lost most.",
    "Title Customer Table": "Title of the customer table on the Revenue page, following its Top or Bottom button.",
    "Subtitle Customer Table": "Says what the bars in the customer table are scaled to.",
    "Title Sub-category Table": "Title of the sub-category table on the Revenue page, following its Top or Bottom button.",
    "Subtitle Sub-category Table": "How many sub-categories were below the comparison year.",
    "Cal Month Label": "The month and year on the Calendar page, as text.",
}


def M(name, dax, fmt=None, doc=None):
    return {"name": name, "dax": dax.strip("\n"), "fmt": fmt, "doc": doc,
            "category": None, "folder": FOLDER}


def occurrences(text: str, token: str) -> str:
    return f"DIVIDE(LEN({text}) - LEN(SUBSTITUTE({text}, {token}, \"\")), LEN({token}))"


# Every measure and every function in one shape. Repeated in each table: a calculated table
# cannot read another one's variable, and reading the metadata three times costs nothing.
ITEMS_TEMPLATE = """
UNION(
    SELECTCOLUMNS(
        INFO.VIEW.MEASURES(),
        "@Item", [Name],
        "@Kind", "Measure",
        "@Folder", IF(LEN([DisplayFolder]) = 0, "Core measures", [DisplayFolder]),
        "@Description", [Description],
        "@Formula", [Expression],
        "@Category", [DataCategory],
        "@Token", "[" & [Name] & "]"
    ),
    SELECTCOLUMNS(
        {
/*FUNCTION_ROWS*/
        },
        "@Item", [Value1],
        "@Kind", "Function",
        "@Folder", "Functions",
        "@Description", [Value2],
        "@Formula", [Value3],
        "@Category", "",
        "@Token", [Value1] & "("
    )
)"""


def indent(text: str, n: int = 1) -> str:
    return "\n".join(("    " * n + line) if line else line for line in text.strip("\n").split("\n"))


def dax_text(text: str) -> str:
    """A DAX string literal for multi-line text: quotes doubled, line breaks as UNICHAR(10) so
    the literal never spans lines inside TMDL."""
    return " & UNICHAR(10) & ".join('"' + line.replace('"', '""') + '"' for line in text.split("\n"))


def function_rows() -> str:
    rows = []
    for name, (params, body, text) in model_functions.FUNCTIONS.items():
        formula = f"({params}) =>\n" + indent(body)
        rows.append(f'            ("{name}", {dax_text(text)}, {dax_text(formula)})')
    return ",\n".join(rows)


ITEMS = ITEMS_TEMPLATE.replace("/*FUNCTION_ROWS*/", function_rows())


# --------------------------------------------------------------------------------------------
# Calculated tables: name -> (doc, [(column, dtype, hidden, format)], dax)
# --------------------------------------------------------------------------------------------
TABLES = {
    DICT: (
        "One row per measure and per function, read from the model's own metadata at refresh.\n"
        "Nothing is typed in: a measure added to the model is listed here the next time the\n"
        "model refreshes.",
        [("Item", "string", False, None),
         ("Kind", "string", False, None),
         ("Folder", "string", False, None),
         ("Description", "string", False, None),
         ("Returns", "string", False, None),
         ("Lines", "int64", True, "0")],
        f"""
VAR Items =
{indent(ITEMS)}
RETURN
    SELECTCOLUMNS(
        Items,
        "Item", [@Item],
        "Kind", [@Kind],
        "Folder", [@Folder],
        "Description", [@Description],
        "Returns",
            SWITCH(
                TRUE(),
                [@Kind] = "Function", "a value to whatever calls it",
                [@Category] = "ImageUrl", "an SVG image",
                "a value"
            ),
        "Lines", LEN([@Formula]) - LEN(SUBSTITUTE([@Formula], UNICHAR(10), "")) + 1
    )"""),
    CODE: (
        "One row per line of every formula. Splitting the formula into rows is what lets a matrix\n"
        "show it as code and scroll through it. Leading indents are swapped for non-breaking\n"
        "spaces, which a visual would otherwise collapse.",
        [("Item", "string", True, None),
         ("Line", "int64", False, "0"),
         ("Code", "string", False, None)],
        f"""
VAR Items =
{indent(ITEMS)}
VAR Paths =
    SELECTCOLUMNS(
        Items,
        "@Item", [@Item],
        "@Path",
            VAR Raw = SUBSTITUTE(SUBSTITUTE([@Formula], UNICHAR(13), ""), UNICHAR(9), "    ")
            VAR Body = IF(LEFT(Raw, 1) = UNICHAR(10), MID(Raw, 2, LEN(Raw)), Raw)
            RETURN
                SUBSTITUTE(SUBSTITUTE(Body, "|", {HOLD}), UNICHAR(10), "|")
    )
RETURN
    SELECTCOLUMNS(
        GENERATE(Paths, GENERATESERIES(1, PATHLENGTH([@Path]))),
        "Item", [@Item],
        "Line", [Value],
        "Code", SUBSTITUTE(SUBSTITUTE(PATHITEM([@Path], [Value]), {HOLD}, "|"), "    ", {NBSP4})
    )"""),
    LINEAGE: (
        "One row per (item, item it calls). Found by searching each formula for the other item:\n"
        "'[Name]' for a measure, 'Name(' for a function. A measure's count is reduced by the\n"
        "times that text is really a column of the same name: SUM(Sales[Sales]) contains\n"
        "'[Sales]' and is not a call to the Sales measure.",
        [("Item", "string", False, None),
         ("Uses", "string", False, None),
         ("Uses Kind", "string", False, None)],
        f"""
VAR Items =
{indent(ITEMS)}
VAR Callers = SELECTCOLUMNS(Items, "@Caller", [@Item], "@Body", [@Formula])
VAR Called = SELECTCOLUMNS(Items, "@Uses", [@Item], "@UsesKind", [@Kind], "@Find", [@Token])
VAR MeasureNames = SELECTCOLUMNS(INFO.VIEW.MEASURES(), "@M", [Name])
VAR SameNameColumns =
    SELECTCOLUMNS(
        FILTER(INFO.VIEW.COLUMNS(), [Name] IN MeasureNames),
        "@Table", [Table],
        "@Column", [Name]
    )
VAR Calls =
    FILTER(
        CROSSJOIN(Callers, Called),
        VAR Body = [@Body]
        VAR Used = [@Uses]
        VAR Find = [@Find]
        VAR Mentions = {occurrences("Body", "Find")}
        VAR AsColumn =
            IF(
                [@UsesKind] = "Measure",
                SUMX(
                    FILTER(SameNameColumns, [@Column] = Used),
                    VAR Bare = [@Table] & Find
                    VAR Quoted = "'" & [@Table] & "'" & Find
                    RETURN
                        {occurrences("Body", "Bare")} + {occurrences("Body", "Quoted")}
                )
            )
        RETURN
            [@Caller] <> Used && Mentions - AsColumn > 0
    )
RETURN
    SELECTCOLUMNS(Calls, "Item", [@Caller], "Uses", [@Uses], "Uses Kind", [@UsesKind])"""),
}

RELATIONSHIPS = [
    ("Model Dictionary to Model Code", f"'{CODE}'.Item", f"'{DICT}'.Item"),
]


def measures() -> list[dict]:
    one = f"HASONEVALUE('{DICT}'[Item])"
    sel = lambda c: f"SELECTEDVALUE('{DICT}'[{c}])"
    return [
        M("Dictionary Item", sel("Item"), None,
          "The one measure or function picked on the Metric definitions page, or blank when the\n"
          "list is filtered to none or many."),
        M("Dictionary Title", f"""
IF({one}, [Dictionary Item], "Pick a measure from the list")""", None,
          "Heading of the definition panel: the name of the measure or function."),
        M("Dictionary Meta", f"""
VAR Lines = {sel("Lines")}
RETURN
    IF(
        {one},
        {sel("Kind")} & " in " & {sel("Folder")}
            & IF({sel("Returns")} = "an SVG image", "  |  draws an SVG image")
            & "  |  " & Lines & IF(Lines = 1, " line", " lines") & " of DAX"
    )""", None, "The line under the heading: kind, folder and the length of the formula."),
        M("Dictionary Description", f"""
VAR Words = {sel("Description")}
RETURN
    IF({one}, IF(LEN(Words) = 0, "No description has been written for this one.", Words))""", None,
          "The description stored in the model, exactly as a developer sees it there."),
        M("Dictionary Built From", f"""
VAR Picked = [Dictionary Item]
VAR Calls = FILTER(ALL('{LINEAGE}'), '{LINEAGE}'[Item] = Picked)
VAR N = COUNTROWS(Calls)
RETURN
    IF(
        {one},
        IF(
            N = 0,
            "Built straight from the data. It calls no other measure or function.",
            "Built from " & N & ": "
                & CONCATENATEX(Calls, '{LINEAGE}'[Uses], ", ", '{LINEAGE}'[Uses Kind], DESC, '{LINEAGE}'[Uses], ASC)
        )
    )""", None, "The measures and functions this one calls directly."),
        M("Dictionary Used By", f"""
VAR Picked = [Dictionary Item]
VAR Callers = FILTER(ALL('{LINEAGE}'), '{LINEAGE}'[Uses] = Picked)
VAR N = COUNTROWS(Callers)
VAR Shown = TOPN(9, Callers, '{LINEAGE}'[Item], ASC)
RETURN
    IF(
        {one},
        IF(
            N = 0,
            "Nothing else calls it. A change here changes this one number.",
            "Called by " & N & ": "
                & CONCATENATEX(Shown, '{LINEAGE}'[Item], ", ", '{LINEAGE}'[Item], ASC)
                & IF(N > 9, " and " & N - 9 & " more", "")
                & ". A change here moves " & IF(N = 1, "that too.", "all of them.")
        )
    )""", None, "What calls this one directly: everything a change to it would touch."),
        M("Dictionary Code Line", f"""
IF({one}, SELECTEDVALUE('{CODE}'[Code]))""", None,
          "One line of the picked formula, for the code matrix."),
        M("Dictionary Code Title", f"""
IF({one}, "The formula, as stored in the model", "The formula appears here")""", None,
          "Title of the code panel."),
        M("Dictionary Summary", f"""
VAR Every = ALL('{DICT}')
VAR Measures = COUNTROWS(FILTER(Every, '{DICT}'[Kind] = "Measure"))
VAR Functions = COUNTROWS(FILTER(Every, '{DICT}'[Kind] = "Function"))
VAR Described = COUNTROWS(FILTER(Every, LEN('{DICT}'[Description]) > 0))
RETURN
    Measures & " measures  |  " & Functions & " functions  |  " & Described & " of " & COUNTROWS(Every) & " described  |  "
        & COUNTROWS(ALL('{LINEAGE}')) & " calls between them"
""", None, "The count line at the top of the Metric definitions page."),
    ]


def tables_tmdl(tag, q) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for name, (text, columns, dax) in TABLES.items():
        lines = [f"/// {para}".rstrip() for para in text.split("\n")]
        lines.append(f"table {q(name)}")
        lines.append(f"\tlineageTag: {tag('table', name)}")
        for col, dtype, hidden, fmt in columns:
            lines.append("")
            lines.append(f"\tcolumn {q(col)}")
            lines.append(f"\t\tdataType: {dtype}")
            if hidden:
                lines.append("\t\tisHidden")
            if fmt:
                lines.append(f"\t\tformatString: {fmt}")
            lines.append(f"\t\tlineageTag: {tag('column', name, col)}")
            lines.append("\t\tsummarizeBy: none")
            lines.append("\t\tisNameInferred")
            lines.append(f"\t\tsourceColumn: [{col}]")
        lines.append("")
        lines.append(f"\tpartition {q(name)} = calculated")
        lines.append("\t\tmode: import")
        lines.append("\t\tsource =")
        lines += [f"\t\t\t\t{b}" for b in dax.strip("\n").split("\n")]
        lines.append("")
        lines.append("\tannotation PBI_Id = " + tag("pbi_id", name).replace("-", ""))
        out[name] = lines
    return out
