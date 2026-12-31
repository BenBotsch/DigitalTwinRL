# /// script
# requires-python = ">=3.12"
# dependencies = ["figurekit @ git+https://github.com/BenBotsch/FigureKit@d3040f8"]
# ///
"""Draw the README banner in a light and a dark version, in the style of FigureKit.

Run from the repository root:

    uv run docs/readme/banner.py
"""

from functools import partial
from pathlib import Path

import figkit

STEPS = (
    ("Scenario", "PV, price,\nbattery"),
    ("Observe", "same data for\nall methods"),
    ("Decide", "rule, MPC\nor RL"),
    ("Limit", "physical\nbounds"),
    ("Score", "cost at equal\nend energy"),
)

if __name__ == "__main__":
    figkit.render(
        Path(__file__).parent,
        "banner",
        partial(figkit.step_banner, STEPS),
        outputs=(figkit.SVG,),
    )
