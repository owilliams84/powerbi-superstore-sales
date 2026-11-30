"""DAX user-defined functions for the model, and the Python that calls them.

Until Power BI had functions, the formatting and SVG plumbing below was pasted into every measure
that needed it by the generator: the data-URI encoding sat in 20 measures and the short money
format in about 30. A fix meant regenerating all of them, and anyone reading one card measure had
to read the plumbing again. Each piece now lives once, in definition/functions.tmdl, and the
measures call it by name.

Functions need compatibility level 1702 (generally available since the June 2026 release).

Parameters carry no type hint on purpose. A typed parameter converts what it is given, and several
of these must see a BLANK as a BLANK: Fmt.ChangePct prints "new" for one.
"""

from __future__ import annotations

GOOD, BAD = "#1E7A4C", "#B3261E"

# name -> (parameters, body, description)
FUNCTIONS: dict[str, tuple[str, str, str]] = {
    "Svg.DataUri": (
        "svg",
        '"data:image/svg+xml;utf8," & SUBSTITUTE(SUBSTITUTE(svg, "%", "%25"), "#", "%23")',
        "Wraps SVG markup as a data URI an image visual or a table cell can draw.\n"
        "'%' is encoded before '#': the other way round, '%23' would become '%2523'."),
    "Xml.Escape": (
        "label",
        'SUBSTITUTE(SUBSTITUTE(label, "&", "&amp;"), "<", "&lt;")',
        "Makes a data value safe to place inside SVG text. A customer called 'Smith & Sons'\n"
        "would otherwise end the markup early and blank the whole card."),
    "Fmt.Money": (
        "amount",
        '"$" & FORMAT(amount, "#,0")',
        "Whole dollars with thousands separators: $1,234."),
    "Fmt.SignedMoney": (
        "amount",
        'IF(amount < 0, "&#8722;$", "+$") & FORMAT(ABS(amount), "#,0")',
        "A change in dollars with its sign: +$1,234 or a true minus sign and $1,234.\n"
        "The minus is an XML entity so the text stays ASCII inside a data URI."),
    "Fmt.ShortMoney": (
        "amount",
        'SWITCH(\n'
        '    TRUE(),\n'
        '    amount >= 1000000, "$" & FORMAT(amount / 1000000, "0.00") & "M",\n'
        '    amount >= 10000, "$" & FORMAT(amount / 1000, "0.0") & "k",\n'
        '    amount >= 1000, "$" & FORMAT(amount / 1000, "0.00") & "k",\n'
        '    "$" & FORMAT(amount, "0")\n'
        ')',
        "Money cut to three significant figures for a small space: $1.23M, $12.3k, $1.23k, $123."),
    "Fmt.ChangePct": (
        "change",
        'IF(\n'
        '    ISBLANK(change),\n'
        '    "new",\n'
        '    IF(\n'
        '        ABS(change) >= 10,\n'
        '        IF(change > 0, ">+999%", "<-999%"),\n'
        '        IF(change < 0, "&#8722;", "+") & FORMAT(ABS(change), "0.0%")\n'
        '    )\n'
        ')',
        "A percentage change as signed text. Blank reads 'new' (there was nothing to compare\n"
        "with) and anything past ten-fold is capped at >+999%, because a customer who went\n"
        "from $27 to $5,821 is not usefully described as +21,459%."),
    "Fmt.ChangeWords": (
        "change",
        'IF(change >= 0, "up ", "down ") & FORMAT(ABS(change), "0.0%")',
        "A change as words for a sentence: 'up 4.2%' or 'down 4.2%'."),
    "Svg.Tone": (
        "change",
        f'IF(change >= 0, "{GOOD}", "{BAD}")',
        "The house colour for a movement: green at or above the comparison, red below it.\n"
        "Used for nothing else. Size is never shown in green or red."),
    "Svg.ChangeTspan": (
        "change",
        '"<tspan font-weight=\'700\' fill=\'" & Svg.Tone(change) & "\'>"\n'
        '    & IF(change >= 0, "&#9650; ", "&#9660; ") & FORMAT(ABS(change), "0.0%") & "</tspan>"',
        "An up or down triangle and the percentage, coloured by Svg.Tone, as an SVG tspan."),
}


def call(name: str, arg: str) -> str:
    assert name in FUNCTIONS, name
    return f"{name}({arg})"


def tmdl(tag) -> list[str]:
    """definition/functions.tmdl. `tag` is the project's lineage-tag function."""
    lines: list[str] = []
    for i, (name, (params, body, text)) in enumerate(FUNCTIONS.items()):
        if i:
            lines.append("")
        lines += [f"/// {para}".rstrip() for para in text.split("\n")]
        # Quoted: unquoted, TMDL reads the dot as a path and names the function 'DataUri'.
        lines.append(f"function '{name}' =")
        lines.append(f"\t\t({params}) =>")
        lines += [f"\t\t\t{b}" for b in body.split("\n")]
        lines.append(f"\tlineageTag: {tag('function', name)}")
    return lines
