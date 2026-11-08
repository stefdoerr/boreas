#!/usr/bin/env python3
"""
Regression guard for the MOD pedal face (plugins/Boreas/modgui/).

The face can be restyled freely, but mod-ui and script-boreas.js find every
control by its mod-role / mod-port-symbol / data-port attributes, and mod-ui's
own CSS has traps a restyle walks into (forced fonts, unscoped stylesheets that
outlive their plugin version, a z-index-20 footswitch, a shadow on the first
child div). This pins all of that.

Run: python3 tests/test_modgui_hooks.py   (also part of `make -C tests test`)
"""

import os
import re
import sys

ROOT   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODGUI = os.path.join(ROOT, "plugins", "Boreas", "modgui")
read   = lambda f: open(os.path.join(MODGUI, f), encoding="utf-8").read()
html   = read("icon-boreas.html")
js     = read("script-boreas.js")
# The stylesheet is a Mustache template: swap {{{cns}}}/{{{ns}}} out so their
# braces don't confuse the rule parser.
css    = re.sub(r"/\*.*?\*/", "", read("stylesheet-boreas.css"), flags=re.DOTALL) \
           .replace("{{{cns}}}", "__CNS__").replace("{{{ns}}}", "")
SCOPE  = ".boreas-pedal__CNS__"

KNOB_PORTS = {"speed", "layer", "gliss", "tone", "move_rate", "move_depth", "dry_vol", "effect_vol"}
KEY_PORTS  = ["footswitch", "hold", "clear"]
ROLES      = {"drag-handle", "bypass", "bypass-light", "input-audio-port", "output-audio-port"}
OLD_CLASSES = {"boreas-btn", "boreas-controls", "boreas-extra", "boreas-knob", "boreas-freeze",
               "boreas-hold", "boreas-clear", "boreas-mode"}


def tags(attr_re):
    return [t for t in re.findall(r"<[a-zA-Z][^>]*>", html) if re.search(attr_re, t)]


def attr(tag, name):
    m = re.search(r"\b" + name + r'="([^"]*)"', tag)
    return m.group(1) if m else None


def css_rules():
    """(selector, body) of every plain rule (inside @media too; @font-face/@keyframes skipped)."""
    flat = re.sub(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)
    return [(sel.strip(), body) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", flat)
            if not sel.strip().startswith("@")]


def test_knob_ports():
    ports = {attr(t, "mod-port-symbol") for t in tags(r'mod-role="input-control-port"')}
    assert ports == KNOB_PORTS, f"missing {KNOB_PORTS - ports}, extra {ports - KNOB_PORTS}"


def test_roles():
    roles = {attr(t, "mod-role") for t in tags(r"mod-role=")}
    assert ROLES <= roles, f"missing roles {ROLES - roles}"


def test_keys_carry_their_ports():
    keys = [attr(t, "data-port") for t in tags(r'class="[^"]*\bice-key\b')]
    assert keys == KEY_PORTS, keys


def test_root_scoped_and_no_shadow():
    # pedals.css: #pedalboard-dashboard > .mod-pedal > div:first-child:not(.mod-no-shadow)
    # -- ".mod-pedal" there is mod-ui's own wrapper, so its first child is OUR root.
    root = re.search(r'<div class="([^"]*)"', html).group(1).split()
    assert "boreas-pedal{{{cns}}}" in root and "boreas-pedal" not in root, root
    assert "mod-no-shadow" in root, f"root div needs mod-no-shadow: {root}"


def test_no_old_class_names():
    used = set(" ".join(re.findall(r'class="([^"]*)"', html)).split())
    assert not used & OLD_CLASSES, used & OLD_CLASSES


def test_styles_scoped_to_this_plugin_version():
    for sel, _ in css_rules():
        for part in sel.split(","):
            assert part.strip().startswith(SCOPE), f"unscoped selector: {part.strip()!r}"
    for name in re.findall(r"@(?:keyframes|property)\s+([\w-]+)", css):
        assert name.lstrip("-").startswith("boreas") and "__CNS__" in name, \
            f"global name must be boreas-prefixed and carry {{{{{{cns}}}}}}: {name}"


def test_fonts_beat_modui_important():
    decls = [(sel, d) for sel, body in css_rules() for d in re.findall(r"font-family:[^;]*", body)]
    assert decls, "no font-family declarations"
    for sel, d in decls:
        assert d.rstrip().endswith("!important"), f"{sel}: {d}"


def test_footswitch_z_index_pinned():
    zs = [body for sel, body in css_rules() if ".mod-footswitch" in sel and "z-index" in body]
    assert zs and "!important" in zs[-1], "set .mod-footswitch z-index with !important"


def test_animations_compositor_only():
    # Only transform and opacity animate: the compositor runs those without
    # touching the main thread, so a board full of Boreas pedals stays cheap.
    blocks = re.findall(r"@keyframes\s+[\w-]+\s*\{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}", css)
    assert blocks, "no keyframes found"
    for b in blocks:
        props = set(re.findall(r"([\w-]+)\s*:", re.sub(r"[\d.,%\s]+\{", "{", b)))
        assert props <= {"transform", "opacity"}, f"animates {props - {'transform', 'opacity'}}"


def test_knob_defaults_inline():
    # Defaults written into the HTML so knobs read right where no plugin JS runs
    # (mod-ui's drag-from-plugin-bar dummy icon); the script overrides them.
    defaults = {"speed": .2, "layer": 1, "gliss": 0, "tone": .4, "move_rate": .3, "move_depth": 0,
                "dry_vol": .5, "effect_vol": .5}
    knobs = tags(r'class="(?:[^"]*\s)?ice-knob(?:\s[^"]*)?"')
    assert len(knobs) == len(defaults), len(knobs)
    for t in knobs:
        m = re.search(r'--v:\s*([\d.]+)', attr(t, "style") or "")
        assert m and float(m.group(1)) == defaults[attr(t, "data-knob")], t


def test_knob_image_has_strip():
    # Without a background-image strip mod-ui's film widget never initialises:
    # knobs can't be dragged and clicks report "blocked by addressing".
    bodies = [body for sel, body in css_rules() if sel.endswith(".mod-knob-image")]
    assert any(re.search(r"background-image:\s*url\(", b) for b in bodies)


def test_screenshot_has_alpha():
    # RGBA, so the jagged outline sits on MOD's dark dialogs without a white frame.
    png = open(os.path.join(MODGUI, "screenshot-boreas.png"), "rb").read(32)
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and png[25] == 6, f"PNG colour type {png[25]} (want 6 = RGBA)"


def test_script_follows_ports():
    for p in KEY_PORTS:
        assert f"'{p}'" in js, f"script must handle the {p} port"
    assert "event.type === 'change'" in js and "--v" in js, "script must set --v from change events"
    assert "event.ports" in js, "script must read start-event port values"


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("ok  ", name)
            except AssertionError as e:
                failed += 1
                print("FAIL", name, "-", e)
    if failed:
        sys.exit(f"modgui hooks: {failed} failed")
    print("modgui hooks: all passed")
