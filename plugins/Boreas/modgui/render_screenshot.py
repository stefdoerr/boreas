#!/usr/bin/env python3
"""
Render screenshot-boreas.png via headless Chromium so it matches MOD-UI's
actual rendering of the pedal (bundled fonts, baked ice, real CSS).

Pipeline: resolve the Mustache tokens MOD-UI fills at runtime, point every
/resources/ URL (fonts, ice, knob strip) at the local file, drop the
audio/MIDI/CV port loops (the jacks sit outside the frame and are cropped
away), then screenshot at WIDTH x HEIGHT. The page mirrors what mod-ui imposes
(border-box, Cooper Hewitt forced with !important) so the shot shows what MOD
shows. No plugin JS runs here, so the knob values are set to the port defaults
by hand, and the light's animation is paused at its start for a stable shot.

Run inside any Python env that has Playwright + Chromium:
    pip install playwright && playwright install chromium
    python3 render_screenshot.py
"""

import os
import re
import shutil
import tempfile

from playwright.sync_api import sync_playwright

HERE   = os.path.dirname(os.path.abspath(__file__))
ICON   = os.path.join(HERE, "icon-boreas.html")
STYLE  = os.path.join(HERE, "stylesheet-boreas.css")
OUT    = os.path.join(HERE, "screenshot-boreas.png")

WIDTH  = 520
HEIGHT = 356
# Device pixel ratio for the render. 2x keeps the same 520x356 CSS layout but
# outputs 1040x712 — crisper on HiDPI screens and in the printed manual.
SCALE  = 2

# Same values you put in modgui.ttl.
SUBSTITUTIONS = {
    "{{brand}}":   "Stefan",
    "{{label}}":   "Boreas",
    "{{color}}":   "metal2",
    "{{knob}}":    "gold",
    "{{{cns}}}":   "",   # cache-bust class suffix; harmless to drop
    "{{{ns}}}":    "",   # cache-bust query string; not needed for local files
    "{{instancename}}": "boreas-render",
}

# Knob port defaults (BoreasPlugin.cpp), shown as each knob's --v.
KNOB_DEFAULTS = {"speed": .2, "layer": 1, "gliss": 0, "tone": .4,
                 "move_rate": .3, "move_depth": 0, "dry_vol": .5, "effect_vol": .5}


def local(text: str) -> str:
    """MOD serves this folder as /resources/ — point it at the local files."""
    return (text.replace("url(/resources/", "url(file://" + HERE + "/")
                .replace('src="/resources/', 'src="file://' + HERE + "/"))


def render_template(html: str) -> str:
    for k, v in SUBSTITUTIONS.items():
        html = html.replace(k, v)
    html = local(html)
    # Drop the audio/midi/cv port iteration blocks. The jacks are positioned
    # outside the pedal frame and cropped by overflow:hidden, so the screenshot
    # doesn't need them (and their Mustache loops can't render statically).
    for kind in ("audio", "midi", "cv"):
        for direction in ("input", "output"):
            html = re.sub(
                r"\{\{#effect\.ports\." + kind + r"\." + direction + r"\}\}.*?\{\{/effect\.ports\." + kind + r"\." + direction + r"\}\}",
                "", html, flags=re.DOTALL,
            )
    return html


def render_stylesheet(css: str) -> str:
    for k, v in SUBSTITUTIONS.items():
        css = css.replace(k, v)
    return local(css)


def main():
    with open(ICON,  "r", encoding="utf-8") as f: icon_html = f.read()
    with open(STYLE, "r", encoding="utf-8") as f: css       = f.read()

    css        = render_stylesheet(css)
    knobs      = "".join(f'.ice-knob[data-knob="{k}"] {{ --v: {v}; }}' for k, v in KNOB_DEFAULTS.items())
    pedal_html = render_template(icon_html)

    page = f"""<!doctype html>
<html><head>
<meta charset="utf-8">
<style>
  html, body {{
    margin: 0; padding: 0;
    width: {WIDTH}px; height: {HEIGHT}px;
    overflow: hidden;
    background: transparent;
  }}
  .pedal-host {{ position: relative; width: {WIDTH}px; height: {HEIGHT}px; }}
  /* mirror mod-ui: border-box page-wide, Cooper Hewitt forced on everything */
  * {{ box-sizing: border-box; font-family: "cooper hewitt", sans-serif !important; }}
{css}
  /* render only: knob values the plugin JS would set, light paused at its start */
  {knobs}
  *, *::before, *::after {{ animation-play-state: paused !important; transition: none !important; }}
</style></head>
<body><div class="pedal-host">{pedal_html}</div></body></html>"""

    with tempfile.TemporaryDirectory(prefix="boreas-render-") as tmp:
        page_path = os.path.join(tmp, "render.html")
        with open(page_path, "w", encoding="utf-8") as f:
            f.write(page)

        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(
                viewport={"width": WIDTH, "height": HEIGHT},
                device_scale_factor=SCALE,
            )
            tab = context.new_page()
            tab.goto("file://" + page_path)
            tab.wait_for_load_state("networkidle")
            tab.evaluate("() => document.fonts.ready.then(() => true)")

            tmp_out = os.path.join(tmp, "screenshot.png")
            tab.screenshot(path=tmp_out, omit_background=False, full_page=False)
            browser.close()

        shutil.copyfile(tmp_out, OUT)
        print(f"Wrote {OUT} ({WIDTH*SCALE}x{HEIGHT*SCALE} @ {SCALE}x, rendered by headless Chromium)")


if __name__ == "__main__":
    main()
