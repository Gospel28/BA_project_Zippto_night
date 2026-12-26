"""Simulator control checks. Run: uv run python verify_simulator.py [start | redraw | saved]   (default: all)

A second click during a slow run makes Streamlit drop the undelivered screen but keep the stored settings. The
browser then draws the controls again from the starting value the page sends, and returns those values on the next click.
start   every Simulator control starts at the value the results use.
redraw  returning those starting values changes no result, saved plan or downloaded scenario.
saved   the same after a saved plan or a screened plan is opened, and for a fee without study data.
"""
import sys

import streamlit as st
from streamlit.testing.v1 import AppTest

from nightowl.model import CITIES, PRESETS
from nightowl.scenario import CASES, RECOMMENDED_PLAN, same
from nightowl.views.planning import VIEWS
from nightowl.views.simulator import PERIODS, SHORT

SIM = 'Interactive Decision Simulator'
REC = RECOMMENDED_PLAN['preset']
CHOICES = {'sim_preset': PRESETS, 'sim_outlook': CASES, 'sim_period': PERIODS, 'sim_view': VIEWS}
KINDS = ('slider', 'checkbox', 'number_input', 'radio', 'selectbox')
passed = 0
files = {}                                 # last content of each download offered


def ok(condition, what):
    global passed
    assert condition, what
    passed += 1


def _record(label, data=None, file_name=None, *args, _original=st.download_button, **kwargs):
    files[file_name] = data
    return _original(label, data, file_name, *args, **kwargs)


st.download_button = _record


def run(step):
    """Run the page, or change one control and run it."""
    at = step.run()
    ok(not at.exception and not at.error, f'page error: {[e.value for e in at.exception]}')
    return at


def opened():
    at = run(AppTest.from_file('streamlit_app.py', default_timeout=60))
    return run(at.sidebar.radio(key='nav').set_value(SIM))


def controls(at):
    """The settings that belong to the plan, the outlook and the view."""
    keys = tuple(PRESETS) + ('sim_',)
    return [(kind, w) for kind in KINDS for w in getattr(at, kind) if w.key and w.key.startswith(keys)]


def starting(kind, w):
    """The value a browser gives this control when it draws it for the first time."""
    p = w.proto
    if kind in ('radio', 'selectbox'):
        return p.raw_value if p.set_value else p.options[p.default]
    if kind == 'slider':
        return (p.value if p.set_value else p.default)[0]
    if kind == 'number_input':
        field = 'value' if p.set_value else 'default'
        return getattr(p, field) if p.HasField(field) else None
    return p.value if p.set_value else p.default


def in_use(kind, w):
    return w.format_func(w.value) if kind in ('radio', 'selectbox') else w.value


def check_start(at, what):
    """Repeat the run, as after an interrupted one, then compare every control with the value in use."""
    run(at)
    found = controls(at)
    ok(len(found) >= 14, f'{what}: controls found')
    for kind, w in found:
        ok(starting(kind, w) == in_use(kind, w), f'{what}: {w.key} starts at {starting(kind, w)}, results use {in_use(kind, w)}')


def results(at):
    return [(m.label, m.value) for m in at.metric], files.get('scenario.csv')


def check_redraw(at, what):
    """The browser draws all controls again and returns their starting values with the next click."""
    run(at)
    before = results(at)
    ok(before[0] and before[1], f'{what}: result and download present')
    for kind, w in controls(at):
        value = starting(kind, w)
        if kind in ('radio', 'selectbox'):
            w.set_value(next(x for x in CHOICES[w.key] if w.format_func(x) == value))
        elif value is not None:
            w.set_value(type(w.value)(value) if w.value is not None else value)
    run(at)
    ok(results(at) == before, f'{what}: result or download changed after the controls were drawn again')


def start():
    at = opened()
    check_start(at, 'first opening')
    ok(at.radio(key='sim_outlook').value == 'Expected', 'the Simulator opens on the Expected outlook')
    for preset, (stores, fee) in PRESETS.items():
        run(at.selectbox(key='sim_preset').set_value(preset))
        ok([at.slider(key=preset + c).value for c in CITIES] == [int(n) for n in stores], f'{preset}: stores')
        ok(at.checkbox(key=preset + 'fee').value == (fee is None), f'{preset}: today’s fees')
        ok(fee is None or at.slider(key=preset + 'flat').value == fee, f'{preset}: fee')
        for outlook in CASES:
            run(at.radio(key='sim_outlook').set_value(outlook))
            check_start(at, f'{preset}, {outlook}')
    run(at.radio(key='sim_period').set_value(PERIODS[1]))
    for view in VIEWS:
        run(at.radio(key='sim_view').set_value(view))
        check_start(at, f'recorded period, {view}')


def redraw():
    at = opened()
    check_redraw(at, 'today’s plan')
    run(at.selectbox(key='sim_preset').set_value(REC))
    for outlook in CASES:
        run(at.radio(key='sim_outlook').set_value(outlook))
        check_redraw(at, f'recommended plan, {outlook}')
    run(at.button(key='sim_save_btn').click())
    ok(not at.session_state[SHORT], 'the recommended plan is recognised, not saved as a new plan')
    for key, value in (('Mumbai', 4), ('rider', 5), ('basket', 10), ('disc', 5), ('hours', 3)):
        run(at.slider(key=REC + key).set_value(value))
        ok(at.slider(key=REC + key).value == value, f'{key} keeps the user’s setting')
    check_redraw(at, 'changed plan')
    run(at.button(key='sim_save_btn').click())
    p = at.session_state[SHORT][0]
    ok((p['sites'][list(CITIES).index('Mumbai')], p['rider'], p['discount'], p['hours'], p['fee']) == (4, 5, 5, 3, 35)
       and abs(p['basket'] - 1.1) < 1e-9, 'the saved plan holds the settings shown')


def saved():
    at = opened()
    run(at.selectbox(key='sim_preset').set_value(REC))
    run(at.slider(key=REC + 'flat').set_value(40))
    check_start(at, '₹40 fee, no share entered')
    ok(at.number_input(key=REC + 'resp40').value is None and not at.metric, 'an untested fee waits for the user’s share')
    run(at.number_input(key=REC + 'resp40').set_value(80))
    run(at.slider(key=REC + 'rider').set_value(5))
    check_start(at, '₹40 fee, 80% entered')
    check_redraw(at, '₹40 fee, 80% entered')
    run(at.button(key='sim_save_btn').click())
    plan = dict(at.session_state[SHORT][0])
    before = results(at)
    run(at.sidebar.radio(key='nav').set_value('Executive Overview'))
    run(at.button(key='open_Plan A').click())
    ok(at.selectbox(key='sim_preset').value == REC and results(at) == before, 'a saved plan reopens with the same result')
    check_start(at, 'saved plan opened')
    check_redraw(at, 'saved plan opened')
    run(at.button(key='sim_save_btn').click())
    ok(len(at.session_state[SHORT]) == 1 and same(at.session_state[SHORT][0], plan), 'the reopened plan is still the saved plan')
    run(at.radio(key='sim_view').set_value(VIEWS[3]))
    run(at.selectbox(key='screen_pick').set_value(1))
    run(at.button(key='screen_open').click())
    check_start(at, 'screened plan opened')
    check_redraw(at, 'screened plan opened')


if __name__ == '__main__':
    PARTS = {'start': start, 'redraw': redraw, 'saved': saved}
    part = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if part not in ('all', *PARTS):
        sys.exit(f'Unknown part: {part}')
    for name, check in PARTS.items():
        if part in ('all', name):
            check()
    print(f'PASS · {part} · {passed} simulator control checks')
