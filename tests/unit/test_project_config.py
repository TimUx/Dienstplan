"""Guards for test selection, CI and packaging configuration."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]


@pytest.mark.parametrize("marker, selected", [
    ("unit", "tests/unit/test_entities.py"),
    ("api", "tests/api/test_auth.py"),
    ("integration", "tests/integration/test_db_init.py"),
])
def test_category_marker_selects_its_directory(marker, selected):
    files = ["tests/unit/test_entities.py", "tests/api/test_auth.py", "tests/integration/test_db_init.py"]
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-o", "addopts=", "-m", marker, *files],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    collected = {line.split("::")[0] for line in result.stdout.splitlines() if "::" in line}
    assert collected == {selected}


def test_manual_and_pr_validation_runs_use_separate_concurrency_groups():
    workflow = (ROOT / ".github/workflows/pull-request-validation.yml").read_text(encoding="utf-8")
    group = re.search(r"^  group: (.+)$", workflow, re.MULTILINE).group(1)
    assert "${{ github.event_name }}" in group


def test_installer_paths_follow_the_install_mode():
    script = (ROOT / "installer/Dienstplan.iss").read_text(encoding="utf-8-sig")
    assert "PrivilegesRequiredOverridesAllowed=dialog" in script
    assert r"DefaultDirName={autopf}" in script
    icons = script.split("[Icons]")[1].split("[Run]")[0]
    assert r'Name: "{autodesktop}' in icons
    assert "{userdesktop}" not in icons and "{commondesktop}" not in icons


@pytest.mark.parametrize("script", [
    "build_windows.bat", "build_windows_both.bat", "build_executable.sh", "build_executable_both.sh",
])
def test_build_scripts_require_the_python_version_of_the_dependencies(script):
    # fastapi, uvicorn, python-multipart, python-dateutil and numexpr need Python >= 3.11.
    text = (ROOT / script).read_text(encoding="utf-8")
    assert "sys.version_info >= (3, 11)" in text
    assert "3.9" not in text
