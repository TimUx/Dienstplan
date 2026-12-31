"""Behaviour of the frontend's delegated [data-action] events (executed in Node)."""

import base64
import json
import shutil
import subprocess
from pathlib import Path

import pytest

MODULE = Path(__file__).parents[2] / "wwwroot" / "js" / "modules" / "event_delegation.js"

HARNESS = """
const { initActionDelegation } = await import(process.argv[1]);
const listeners = {};
const root = { addEventListener: (type, fn) => { (listeners[type] ??= []).push(fn); } };
const calls = [];
let activations = 0;
initActionDelegation(root, { act: (el) => calls.push(el.value ?? 'run') }, () => { activations += 1; });

function element({ tag, type, role, value, action = 'act', parent = null }) {
    return {
        tagName: tag, type, value, dataset: action ? { action } : {},
        getAttribute: (name) => (name === 'role' ? role ?? null : null),
        closest() { return action ? this : parent; },
    };
}
let prevented = false;
const { type, key, repeat = false, ...spec } = JSON.parse(process.argv[2]);
const parent = spec.parent ? element(spec.parent) : null;
const target = element({ ...spec.target, parent });
for (const fn of listeners[type] ?? []) {
    fn({ target, key, repeat, preventDefault: () => { prevented = true; } });
}
console.log(JSON.stringify({ calls, prevented, activations }));
"""

SELECT = {"tag": "SELECT", "type": "select-one", "value": "2027"}
DATE = {"tag": "INPUT", "type": "date", "value": "2027-01-04"}
CHECKBOX = {"tag": "INPUT", "type": "checkbox", "value": "7"}
BUTTON = {"tag": "BUTTON", "type": "button"}
CELL = {"tag": "TD", "role": "button"}

IGNORED = {"calls": [], "prevented": False, "activations": 0}
ACTIVATED = {"calls": ["run"], "prevented": True, "activations": 1}


def dispatch(event):
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is not installed")
    source = base64.b64encode(MODULE.read_bytes()).decode()
    result = subprocess.run(
        [node, "--input-type=module", "-e", HARNESS,
         f"data:text/javascript;base64,{source}", json.dumps(event)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize("control", [SELECT, DATE, CHECKBOX])
def test_value_controls_run_on_change_only(control):
    assert dispatch({"type": "change", "target": control}) == {
        "calls": [control["value"]], "prevented": False, "activations": 0,
    }
    # Clicking only opens the picker: no reload with the old value, no preventDefault.
    assert dispatch({"type": "click", "target": control}) == IGNORED


def test_click_on_button_and_its_children_activates():
    assert dispatch({"type": "click", "target": BUTTON}) == ACTIVATED
    icon = {"tag": "SPAN", "action": None}
    assert dispatch({"type": "click", "target": icon, "parent": BUTTON}) == ACTIVATED


@pytest.mark.parametrize("key", ["Enter", " "])
def test_role_button_cells_are_keyboard_operable(key):
    assert dispatch({"type": "keydown", "key": key, "target": CELL}) == ACTIVATED
    assert dispatch({"type": "keydown", "key": key, "repeat": True, "target": CELL}) == IGNORED


def test_keydown_ignores_other_keys_and_native_buttons():
    assert dispatch({"type": "keydown", "key": "a", "target": CELL}) == IGNORED
    # Native buttons get a click from the browser; handling keydown too would run twice.
    assert dispatch({"type": "keydown", "key": "Enter", "target": BUTTON}) == IGNORED


def test_app_uses_the_delegation_module():
    app_js = (MODULE.parents[1] / "app.js").read_text(encoding="utf-8")
    assert "initActionDelegation(document, buildActionMap()" in app_js
