"""Portable source provenance fixtures, independent of the host startup hooks."""

import base64
import hashlib
import subprocess
import sys

import pytest

from quantlab.reproducibility import executables, manifest


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
    return root


def test_windows_dll_allowance_is_only_for_base_standard_library(repo):
    inventory = executables.ExecutableInventory(repo)
    native = inventory.base / "DLLs" / "_ctypes.pyd"
    assert executables._windows_stdlib_extension(native, inventory.base, sys.stdlib_module_names)
    assert not executables._windows_stdlib_extension(
        native.with_suffix(".py"), inventory.base, sys.stdlib_module_names
    )
    assert not executables._windows_stdlib_extension(
        native.with_name("odd.pyd"), inventory.base, sys.stdlib_module_names
    )
    assert not executables._windows_stdlib_extension(
        repo / "DLLs" / native.name, inventory.base, sys.stdlib_module_names
    )


def test_installed_modules_and_pth_require_matching_distribution_record(repo, tmp_path):
    site = tmp_path / "site-packages"
    distro = site / "fixture-1.0.dist-info"
    distro.mkdir(parents=True)
    (distro / "METADATA").write_text("Name: fixture\nVersion: 1.0\n", encoding="utf-8")
    code = b"marker = True\n"
    checksum = base64.urlsafe_b64encode(hashlib.sha256(code).digest()).rstrip(b"=").decode()
    (distro / "RECORD").write_text(
        f"fixture.py,sha256={checksum},{len(code)}\nfixture.pth,sha256={checksum},{len(code)}\n",
        encoding="utf-8",
    )
    inventory = executables.ExecutableInventory(repo)
    inventory.site_dirs = frozenset({site})
    (site / "fixture.py").write_bytes(code)
    (site / "fixture.pth").write_bytes(code)
    for name, kind in (
        ("fixture.py", "installed_dependency"),
        ("fixture.pth", "installed_startup_hook"),
    ):
        path = site / name
        inventory.add(path)
        assert inventory.files[str(path)]["kind"] == kind
        assert inventory.files[str(path)]["distribution"] == "fixture"
    extra = site / "unowned.pth"
    extra.write_bytes(code)
    with pytest.raises(ValueError, match="unowned or modified"):
        inventory.add(extra)
    (site / "fixture.py").write_bytes(b"marker = False\n")
    check = executables.ExecutableInventory(repo)
    check.site_dirs = frozenset({site})
    with pytest.raises(ValueError, match="unowned or modified"):
        check.add(site / "fixture.py")


def test_arbitrary_python_startup_hook_is_rejected(repo, tmp_path):
    folder = tmp_path / "unregistered-clock"
    folder.mkdir()
    hook = folder / "sitecustomize.py"
    hook.write_text("value = 1\n", encoding="utf-8")
    inventory = executables.ExecutableInventory(repo)
    with pytest.raises(ValueError, match="unauthorized external Python startup hook"):
        inventory.add(hook)


def test_runtime_receipt_detects_source_change_even_when_path_stays_the_same(repo, monkeypatch):
    source = repo / "smoke.py"
    source.write_text("value = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "smoke.py"], cwd=repo, check=True)
    monkeypatch.setattr(
        manifest, "sys", type("Frames", (), {"modules": {}, "_getframe": lambda _: None})
    )
    before = manifest.require_tracked_executables(repo, source)
    assert before["files"][str(source)]["kind"] == "project_source_or_input"
    source.write_text("value = 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="runtime sources or startup hooks changed"):
        manifest.require_tracked_executables(repo, source, previous=before)
