"""loadEmployees() must work before the management view was opened (executed in Node)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

MODULES = Path(__file__).parents[2] / "wwwroot" / "js" / "modules"

HARNESS = """
const { listLoaded, status } = JSON.parse(process.argv[2]);
const makeElement = () => ({
    innerHTML: '', set textContent(text) { this.innerHTML = text; }, className: '', style: {}, dataset: {},
    classList: { add() {}, remove() {} },
    setAttribute() {}, addEventListener() {}, append() {}, remove() {},
    appendChild(child) { return child; }, querySelector: () => makeElement(),
});
const list = makeElement();
globalThis.window = globalThis;
globalThis.location = { origin: 'http://test' };
globalThis.sessionStorage = { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.requestAnimationFrame = () => {};
globalThis.document = {
    body: makeElement(), createElement: makeElement, querySelector: () => null,
    getElementById: (id) => (id === 'employees-content' && listLoaded ? list : null),
};
globalThis.fetch = async () => ({
    ok: status === 200, status,
    json: async () => (status === 200
        ? [{ id: 7, vorname: 'Anna', name: 'Test', personalnummer: 'P7' }]
        : { error: 'nope' }),
});
const employees = await import(process.argv[1]);
await employees.loadEmployees();
console.log(JSON.stringify({ ids: employees.cachedEmployees.map((e) => e.id), html: list.innerHTML }));
process.exit(0);
"""


@pytest.fixture
def load_employees(tmp_path):
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is not installed")
    shutil.copytree(MODULES, tmp_path / "modules")
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    module_url = (tmp_path / "modules" / "employees.js").as_uri()

    def run(**scenario):
        result = subprocess.run(
            [node, "--input-type=module", "-e", HARNESS, module_url, json.dumps(scenario)],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    return run


def test_fills_cache_without_management_view(load_employees):
    assert load_employees(listLoaded=False, status=200) == {"ids": [7], "html": ""}


def test_renders_list_when_management_view_is_loaded(load_employees):
    result = load_employees(listLoaded=True, status=200)
    assert result["ids"] == [7]
    assert "Anna Test" in result["html"]


@pytest.mark.parametrize("list_loaded", [False, True])
def test_failed_request_keeps_cache_usable(load_employees, list_loaded):
    result = load_employees(listLoaded=list_loaded, status=500)
    assert result["ids"] == []
    assert ("HTTP 500" in result["html"]) is list_loaded
