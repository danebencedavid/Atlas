"""Printable, fixed-layout annual summary of available airport measurements."""
from datetime import date

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas


def write_yearbook(path, days, book, demo=False):
    pdf = Canvas(str(path), pagesize=A4, invariant=True, pageCompression=1)
    year = book["year"]
    pdf.setTitle(f"Atlas | Debrecen weather yearbook {year}")
    pdf.setAuthor("Atlas")
    ink, muted, blue = "#152d42", "#526776", "#0c7180"

    def label(x, y, value, size=10, color=ink, bold=False, right=False):
        pdf.setFillColor(HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        (pdf.drawRightString if right else pdf.drawString)(x, y, str(value))

    def line(y):
        pdf.setStrokeColor(HexColor("#cedbdf"))
        pdf.line(38, y, 557, y)

    def number(v):
        return "—" if v is None else str(v)

    label(38, 797, "ATLAS    /    DEBRECEN AIRPORT", 10, blue, True)
    label(557, 797, "SYNTHETIC DEMO" if demo else "OBSERVATIONS    /    64711", 9, blue, True, True)
    line(785)
    label(38, 742, f"Weather yearbook   {year}", 30, ink, True)
    label(38, 717, f'Through {book["through"]}    /    {book["count"]} of {book["expected"]} days with mean temperature', 11, muted)
    for i, (key, title, unit) in enumerate([("min", "Lowest reading", "°C"), ("max", "Highest reading", "°C"),
                                           ("rain", "Wettest day", "mm"), ("gust", "Peak gust", "m/s")]):
        x = 38 + i * 133
        v = book["extremes"][key]
        label(x, 676, title, 10, muted)
        label(x, 651, f"{v[0]:.1f} {unit}" if v else "—", 17, ink, True)
        label(x, 632, v[1] if v else "Unavailable", 10, blue)
    line(611)
    label(38, 587, "Daily mean temperature", 14, ink, True)
    palette = ["#355c91", "#719bc3", "#afd3e3", "#dce9e6", "#f7e3ab", "#f6b569", "#e57748", "#b44134"]
    for i, month in enumerate(book["months"]):
        y = 566 - i * 11
        label(38, y, month["name"], 8, muted)
        for day in range(1, month["days"] + 1):
            stamp = date(year, i + 1, day).isoformat()
            v = days.get(stamp, {}).get("mean")
            color = palette[max(0, min(7, int((v + 10) // 5)))] if v is not None else "#e8ecf1"
            pdf.setFillColor(HexColor(color))
            pdf.rect(68 + (day - 1) * 15.8, y - 1, 14.5, 9.5, fill=1, stroke=0)
    for i, name in enumerate(["< -5", "-5", "0", "5", "10", "15", "20", "25+ °C", "No data"]):
        x = 68 + i * 54
        pdf.setFillColor(HexColor((palette + ["#e8ecf1"])[i]))
        pdf.rect(x, 420, 10, 8, fill=1, stroke=0)
        label(x + 13, 420, name, 8, muted)
    label(38, 386, "Monthly observations", 14, ink, True)
    columns = [38, 169, 255, 353, 455, 556]
    for i, title in enumerate(["Month", "Mean °C", "Days", "Rain mm", "Days", "Frost / days"]):
        label(columns[i], 366, title, 9, blue, True, i > 0)
    line(360)
    for i, m in enumerate(book["months"]):
        cells = [m["name"], number(m["mean"]), f'{m["tempN"]}/{m["days"]}', number(m["rain"]),
                 f'{m["rainN"]}/{m["days"]}', f'{number(m["frost"])} / {m["lowN"]}']
        for j, value in enumerate(cells):
            label(columns[j], 346 - i * 15, value, 9, ink, j == 0, j > 0)
    line(170)
    for i, (key, heading) in enumerate([("frost", "Longest frost run"), ("dry", "Longest dry run")]):
        run = book[key]
        text = f'{run["days"]} days from {run["start"]}' if run["days"] else "No qualifying run"
        label(38 + i * 265, 150, heading, 10, muted)
        label(38 + i * 265, 133, text, 11, ink, True)
    label(38, 105, "Frost requires a reading below 0°C. Dry days have less than 1 mm. Missing days interrupt runs.", 9, muted)
    label(38, 91, "Monthly figures include available days only. Gray cells indicate missing or unpublished days.", 9, muted)
    line(76)
    label(38, 58, "Synthetic demonstration data" if demo else "Forrás: HungaroMet Nonprofit Zrt.  /  Daily aggregates and interpretation by Atlas", 9, blue, True)
    label(38, 42, "Europe/Budapest local days    /    danebencedavid.github.io/Atlas/explore.html", 9, muted)
    pdf.save()
