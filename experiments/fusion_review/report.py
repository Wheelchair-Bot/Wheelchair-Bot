"""Render the offline review with its diagnostic scripts and results embedded."""

import html
import json
from pathlib import Path
from textwrap import dedent

import markdown
from bs4 import BeautifulSoup


def build():
    read = Path("docs/autonomous-driving-review.md").read_text()
    doc = BeautifulSoup(
        markdown.markdown(read, extensions=["tables", "fenced_code", "toc"]), "html.parser"
    )
    doc.h1.decompose()
    for t in doc.find_all("table"):
        w = doc.new_tag(
            "div",
            attrs={
                "class": "scroll",
                "tabindex": "0",
                "role": "region",
                "aria-label": "Comparison table",
            },
        )
        t.wrap(w)
    refs = {}
    for a in doc.find_all("a"):
        path = a["href"]
        if path.startswith("../"):
            name = Path(path).name
            if "fusion_review" in path:
                a["href"] = "#" + name.replace(".", "-")
            else:
                refs[path] = a.text
                a["href"] = "#sources"
                a["title"] = path
    heads = doc.find_all("h2")
    nav = (
        '<nav aria-label="In this report">'
        + "".join(
            '<a href="#' + h["id"] + '">' + label + "</a>"
            for h, label in zip(
                heads,
                [
                    "Comparison",
                    "Code review",
                    "Benchmark",
                    "Indoor results",
                    "Recommendations",
                    "Reproduce",
                ],
                strict=True,
            )
        )
        + "</nav>"
    )

    def insert(h, block):
        h.insert_after(BeautifulSoup(dedent(block), "html.parser"))

    insert(
        heads[2],
        """
    <figure>
    <figcaption>Same box center, different distance to the nearest face</figcaption>
    <div class="plot" role="img" aria-label="True extent is 0.4 to 4.4 m.
    Predicted extent is 1.9 to 2.9 m. Both centers are at 2.4 m.">
    <span>True extent</span><div class="axis"><div class="true"></div></div>
    <span>Predicted</span><div class="axis"><div class="pred"></div></div>
    <span></span><div class="marks"><b>0 m</b><b>2.4 m</b><b>4.8 m</b></div>
    </div>
    <p>The predicted face is 1.5 m too far away.
    Center-based AP still scores 1.0 in this synthetic example.</p>
    </figure>""",
    )
    h = next(h for h in doc.find_all("h3") if h.text.startswith("How often"))
    insert(
        h,
        """
    <figure>
    <figcaption>Did the speaker start a close warning?</figcaption>
    <label for="cut">Minimum time the measured surface stayed close</label>
    <select id="cut">
    <option value="500">Half a second</option>
    <option value="1000" selected>One second</option>
    <option value="2000">Two seconds</option></select>
    <p aria-live="polite" id="tot"></p>
    <div id="bar" aria-hidden="true"></div><div id="legend"></div>
    <small>Same 36 recordings at each setting.
    These intervals can include repeated views of one surface.</small>
    </figure>""",
    )
    root = Path("experiments/fusion_review")
    data = json.loads((root / "indoor.json").read_text())["continuous_close_intervals_min_ms"]
    append = (
        '<h2 id="sources">Local evidence</h2><p>Paths below refer to the Wheelchair-Bot '
        "checkout at e27188c. The review scripts and results are embedded here.</p><ul>"
    )
    for path, name in refs.items():
        append += f"<li>{html.escape(name)} · <code>{html.escape(path[3:])}</code></li>"
    append += "</ul>"
    for name in ("indoor.json", "probe.json", "indoor.py", "probe.py"):
        append += (
            f'<details id="{name.replace(".","-")}"><summary>{name}</summary>'
            f"<pre>{html.escape((root / name).read_text())}</pre></details>"
        )

    template = (root / "template.html").read_text()
    page = template.replace("__INTERVALS__", json.dumps(data)).replace(
        "<!--REPORT-->", nav + str(doc) + append
    )
    Path("media/stereo-comparison.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    build()
