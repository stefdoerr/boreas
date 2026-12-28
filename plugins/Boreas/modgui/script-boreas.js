function (event, funcs) {

    // Knobs: each face draws its value ring and pointer from --v (0..1), set here
    // from the port value. The start event carries every input port's current
    // value; a change event fires for every later change (mouse, presets, MIDI,
    // host). All eight knob ports range 0..1, so the value is --v as-is.
    //
    // Keys: lit while held with the mouse OR while their port is on, so a press
    // from a Dwarf footswitch / MIDI / the HMI lights the on-screen key too. Both
    // sources are tracked: FREEZE and CLEAR are trigger ports that mod-ui resets
    // ~100 ms after a press, which must not darken a key the mouse still holds.
    var KEYS = ['footswitch', 'hold', 'clear'];

    function setKnob(icon, sym, value) {
        var k = icon.find('.ice-knob[data-knob="' + sym + '"]');
        if (k.length) k[0].style.setProperty('--v', Math.max(0, Math.min(1, value)));
    }
    function paintKey(icon, sym) {
        var held = icon.data('ice-held') || {}, on = icon.data('ice-port') || {};
        icon.find('.ice-key[data-port="' + sym + '"]').toggleClass('on', !!(held[sym] || on[sym]));
    }

    if (event.type === 'start') {
        var icon = event.icon;
        icon.data('ice-held', {});
        icon.data('ice-port', {});
        (event.ports || []).forEach(function (p) {
            setKnob(icon, p.symbol, p.value);
            if (KEYS.indexOf(p.symbol) >= 0) {
                icon.data('ice-port')[p.symbol] = p.value > 0.5;
                paintKey(icon, p.symbol);
            }
        });

        // Momentary keys: port = 1 while pressed, 0 on release. MOD reads control
        // ports once per audio block, so a fast tap can collapse to just "0" and the
        // rising edge is missed -- enforce a 90 ms minimum hold. Only HOLD depends on
        // how long it is held (the freeze sustains while held); FREEZE and CLEAR are
        // triggers: each press adds / removes one layer.
        var MIN_HOLD = 90;  // ms
        KEYS.forEach(function (sym) {
            var el = icon.find('.ice-key[data-port="' + sym + '"]'), downAt = 0, down = false;
            // mod-ui fires no change event for values the script writes itself, so
            // record them as the port state too -- otherwise a HOLD latched from
            // MIDI and then clicked off here would stay lit.
            function send(v) {
                icon.data('ice-port')[sym] = v > 0.5;
                paintKey(icon, sym);
                funcs.set_port_value(sym, v);
            }
            function release() {
                if (!down) return;
                down = false;
                icon.data('ice-held')[sym] = false;
                paintKey(icon, sym);
                var held = Date.now() - downAt;
                if (held < MIN_HOLD) setTimeout(function () { send(0); }, MIN_HOLD - held);
                else send(0);
            }
            el.on('mousedown touchstart', function (e) {
                if (e.button) return; // a right-click opens a menu, it is not a press
                e.preventDefault();
                downAt = Date.now();
                down = true;
                icon.data('ice-held')[sym] = true;
                send(1);
            });
            el.on('mouseup mouseleave touchend touchcancel', release);
        });
        return;
    }

    if (event.type === 'change' && event.symbol) {
        var icon = event.icon;
        setKnob(icon, event.symbol, event.value);
        if (KEYS.indexOf(event.symbol) >= 0) {
            var on = icon.data('ice-port') || {};
            on[event.symbol] = event.value > 0.5;
            icon.data('ice-port', on);
            paintKey(icon, event.symbol);
        }
    }
}
