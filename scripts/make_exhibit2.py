"""Draw Exhibit 2 ("A year over the target is less likely than other years to be followed by another")
as a horizontal bar chart, output/exhibit2_repeat.svg, from output/exhibit2_repeat.csv. Standard library only."""
import csv
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "output"
rows = list(csv.DictReader(open(OUT / "exhibit2_repeat.csv")))
W, X0, BW = 640, 190, 380
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="230" font-family="Helvetica, Arial, sans-serif" font-size="13">',
       '<rect width="100%" height="100%" fill="white"/>',
       '<text x="16" y="26" font-size="15" font-weight="bold">A year over the target is less likely than other years to be followed by another</text>',
       '<text x="16" y="46" fill="#555">Share of years followed by a year over the target; 1,947 consecutive-year pairs, 295 hospitals, FY2017-18 to FY2024-25</text>']
for i, (r, col) in enumerate(zip(rows, ("#d08a1e", "#7a8a99"))):
    y, s = 70 + i * 60, float(r["Share followed by a year over the target"])
    svg += [f'<text x="16" y="{y + 22}">{r["This year"]} ({int(r["Years"]):,} years)</text>',
            f'<rect x="{X0}" y="{y}" width="{BW * s:.1f}" height="34" fill="{col}"/>',
            f'<text x="{X0 + BW * s + 8:.1f}" y="{y + 22}" font-weight="bold">{round(s * 100)}%</text>']
xs = [round(float(r["Share, pandemic years excluded"]) * 100) for r in rows]
svg += [f'<text x="16" y="205" fill="#555">Pandemic years excluded: {xs[0]}% vs {xs[1]}%. Raw growth against the target (3.5%; 1.8% for Stanford Health Care).</text>',
        '<text x="16" y="222" fill="#555">Source: author\'s analysis of HCAI annual hospital disclosure data.</text>', "</svg>"]
(OUT / "exhibit2_repeat.svg").write_text("\n".join(svg) + "\n")
print("wrote", OUT / "exhibit2_repeat.svg")
