"""File-backed provenance for the registered experiment's Python runtime."""

import base64
import hashlib
import importlib.metadata
import os
import platform
import stat
import subprocess
import sys
import sysconfig
from pathlib import Path


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _dpkg_owned_python_hook(path: Path, target: Path) -> str | None:
    """Recognize the Ubuntu distro hook through its exact path and package ownership."""
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    if (
        sys.platform != "linux"
        or path != Path(f"/usr/lib/{version}/sitecustomize.py")
        or target != Path(f"/etc/{version}/sitecustomize.py")
        or not path.is_symlink()
        or platform.freedesktop_os_release().get("ID") != "ubuntu"
    ):
        return None
    for owned in (path.parent, target, *target.parents):
        facts = owned.stat()
        if facts.st_uid != 0 or facts.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            return None
    result = subprocess.run(
        ["/usr/bin/dpkg-query", "-S", str(path), str(target)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    ownership = [row.split(": ", 1) for row in result.stdout.splitlines()]
    owner = f"lib{version}-minimal"
    if result.returncode or len(ownership) != 2 or any(len(pair) != 2 for pair in ownership):
        return None
    if {file for _, file in ownership} != {str(path), str(target)} or any(
        package.split(":", 1)[0] != owner for package, _ in ownership
    ):
        return None
    return ownership[0][0]


def _windows_stdlib_extension(path: Path, root: Path, modules: frozenset[str]) -> bool:
    return (
        path.parent == root / "DLLs"
        and path.suffix.lower() == ".pyd"
        and path.name.split(".", 1)[0] in modules
    )


class ExecutableInventory:
    def __init__(self, root: Path):
        self.root = root.resolve()
        result = subprocess.check_output(["git", "ls-files", "-z", "--cached"], cwd=self.root)
        self.tracked = frozenset(result.decode("utf-8").split("\0"))
        self.base = Path(sys.base_prefix).resolve()
        self.stdlib = frozenset(
            Path(sysconfig.get_path(name)).resolve() for name in ("stdlib", "platstdlib")
        )
        self.site_dirs = frozenset(
            Path(sysconfig.get_path(name)).resolve() for name in ("purelib", "platlib")
        ) | frozenset(
            path
            for item in sys.path
            if item
            and (path := Path(item).resolve()).name in {"site-packages", "dist-packages"}
            and path.is_relative_to(self.base)
        )
        self.files = {}
        self._installed = None

    def _dependency(self, path, digest):
        if self._installed is None:
            self._installed = {}
            dirs = [str(directory) for directory in sorted(self.site_dirs)]
            for distribution in importlib.metadata.distributions(path=dirs):
                name = distribution.metadata.get("Name")
                if not name:
                    continue
                for file in distribution.files or ():
                    if file.hash is not None and file.hash.mode == "sha256":
                        installed = Path(distribution.locate_file(file)).absolute()
                        self._installed.setdefault(installed, []).append(
                            (name, distribution.version, file.hash.value)
                        )
        hashed = base64.urlsafe_b64encode(bytes.fromhex(digest)).rstrip(b"=").decode("ascii")
        for name, version, expected in self._installed.get(path, ()):
            if hashed == expected:
                return {"distribution": name, "version": version, "record_sha256": digest}
        raise ValueError(f"unowned or modified installed executable experiment input: {path}")

    def add(self, supplied: Path, *, project_only=False, startup=False):
        path = Path(os.path.abspath(supplied))
        target = path.resolve()
        if str(path) in self.files and not (project_only or startup):
            return
        if not target.is_file():
            raise ValueError(f"missing executable experiment input: {path}")
        receipt = {"resolved": str(target), "sha256": _digest(target)}
        startup = startup or path.name in {"sitecustomize.py", "usercustomize.py"}
        if path.is_relative_to(self.root):
            relative = path.relative_to(self.root)
            if relative.parts[0] in {"experiments", "results"}:
                raise ValueError(f"executable input outside the source inventory: {path}")
            if relative.as_posix() not in self.tracked or target != path:
                raise ValueError(f"untracked or external executable experiment input: {path}")
            receipt["kind"] = (
                "tracked_startup_hook"
                if startup
                else "tracked_experiment_script"
                if relative.parts[0] == "scripts"
                else "project_source_or_input"
            )
        elif project_only:
            raise ValueError(f"untracked or external executable experiment input: {path}")
        elif startup:
            owner = _dpkg_owned_python_hook(path, target)
            if owner is None:
                raise ValueError(f"unauthorized external Python startup hook: {path}")
            receipt.update(kind="distribution_python_startup_hook", os_package=owner)
        elif any(path.is_relative_to(site) for site in self.site_dirs):
            if target != path:
                raise ValueError(
                    f"installed executable resolves outside its file inventory: {path}"
                )
            receipt.update(self._dependency(path, receipt["sha256"]))
            receipt["kind"] = (
                "installed_startup_hook" if path.suffix == ".pth" else "installed_dependency"
            )
        elif target == path and self._interpreter_file(path):
            receipt["kind"] = "interpreter_infrastructure"
        else:
            raise ValueError(f"untracked or external executable experiment input: {path}")
        self.files[str(path)] = receipt

    def _interpreter_file(self, path):
        if sys.platform == "win32" and _windows_stdlib_extension(
            path, self.base, sys.stdlib_module_names
        ):
            return True
        if (
            sys.platform != "win32"
            and path.parent in self.stdlib
            and path.name.startswith("_sysconfigdata_")
            and path.suffix == ".py"
            and "_PYTHON_SYSCONFIGDATA_NAME" not in os.environ
            and path.stem == sysconfig._get_sysconfigdata_name()
        ):
            return True
        for root in self.stdlib:
            if path.is_relative_to(root):
                parts = path.relative_to(root).parts
                name = (
                    parts[1]
                    if parts[0] in {"lib-dynload", "__pycache__"} and len(parts) > 1
                    else parts[0]
                )
                if name.split(".", 1)[0] in sys.stdlib_module_names:
                    return True
        return False

    def receipt(self):
        if not sys.flags.no_site:
            active = {Path(item).resolve() for item in sys.path if item}
            for directory in sorted(self.site_dirs & active):
                for hook in sorted(directory.glob("*.pth")):
                    self.add(hook)
        executable = Path(sys.executable).resolve()
        return {
            "policy": "registered-python-files-v2",
            "python": {
                "entrypoint": sys.executable,
                "resolved": str(executable),
                "sha256": _digest(executable),
                "version": sys.version.split()[0],
                "platform": sys.platform,
                "base_prefix": str(self.base),
            },
            "files": dict(sorted(self.files.items())),
        }
