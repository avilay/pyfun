#!/usr/bin/env python3
"""Helper script to bump version in pyproject.toml, tag the release, and push to origin."""

from pathlib import Path
import re
import subprocess
import sys
import tomllib
from urllib.error import HTTPError
from urllib.request import urlopen

import fire

SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+([a-zA-Z0-9.\-]*)?$")


def run(cmd: list[str], *, capture: bool = False, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=capture, check=check)


def get_repo_root() -> Path:
    res = run(["git", "rev-parse", "--show-toplevel"], capture=True)
    return Path(res.stdout.strip())


def ensure_clean_worktree() -> None:
    res = run(["git", "status", "--porcelain"], capture=True)
    unrelated = [
        line
        for line in res.stdout.splitlines()
        if line.strip() and not line.strip().endswith(("pyproject.toml", "uv.lock"))
    ]
    if unrelated:
        print(
            "Error: Working tree has uncommitted changes outside pyproject.toml/uv.lock.\n"
            "Please commit or stash them before releasing:\n" + "\n".join(unrelated),
            file=sys.stderr,
        )
        sys.exit(1)


def update_pyproject_version(repo_root: Path, new_version: str) -> None:
    pyproject_path = repo_root / "pyproject.toml"
    pattern = re.compile(r'(name\s*=\s*"pyfun-zeromode"\s*\nversion\s*=\s*")[^"]+(")')
    updated, count = pattern.subn(rf"\g<1>{new_version}\2", pyproject_path.read_text(), count=1)
    if count == 0:
        print("Error: Could not find version field in pyproject.toml", file=sys.stderr)
        sys.exit(1)
    pyproject_path.write_text(updated)
    run(["uv", "sync"])
    print(f"Updated pyproject.toml and synced uv.lock to version {new_version}")


def read_pyproject_metadata(repo_root: Path) -> tuple[str, str]:
    pyproject_path = repo_root / "pyproject.toml"
    with pyproject_path.open("rb") as f:
        data = tomllib.load(f)
    project = data["project"]
    return project["name"], project["version"]


def tag_exists(tag: str) -> bool:
    res = run(["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"], capture=True, check=False)
    return res.returncode == 0


def pypi_release_exists(package_name: str, version: str) -> bool:
    url = f"https://pypi.org/pypi/{package_name}/{version}/json"
    try:
        with urlopen(url, timeout=10) as response:
            return response.status == 200
    except HTTPError as err:
        if err.code == 404:
            return False
        raise


def release(version: str | None = None) -> None:
    """Update pyproject.toml version (optional), create git tag v<version>, and push to origin.

    Args:
        version: New semver version to set in pyproject.toml (e.g., "1.0.0").
            If omitted, uses the current version in pyproject.toml.
    """
    repo_root = get_repo_root()
    ensure_clean_worktree()

    if version is not None:
        clean_version = str(version).lstrip("v")
        if not SEMVER_RE.match(clean_version):
            print(f"Error: Invalid version '{version}'. Expected semver like 1.0.0", file=sys.stderr)
            sys.exit(1)
        update_pyproject_version(repo_root, clean_version)

    package_name, target_version = read_pyproject_metadata(repo_root)
    tag = f"v{target_version}"

    if tag_exists(tag):
        print(f"Error: Git tag '{tag}' already exists.", file=sys.stderr)
        sys.exit(1)

    if pypi_release_exists(package_name, target_version):
        print(f"Error: Release {package_name}=={target_version} already exists on PyPI.", file=sys.stderr)
        sys.exit(1)

    diff_res = run(["git", "diff", "--quiet", "pyproject.toml", "uv.lock"], check=False)
    if diff_res.returncode != 0:
        run(["git", "add", "pyproject.toml", "uv.lock"])
        run(["git", "commit", "-m", f"Bump version to {target_version}"])
        print(f"Committed version bump to {target_version}")

    print(f"Creating git tag {tag}...")
    run(["git", "tag", "-a", tag, "-m", f"Release {tag}"])

    print(f"Pushing branch and tag {tag} to origin...")
    run(["git", "push", "origin", "HEAD"])
    run(["git", "push", "origin", tag])

    print(f"Successfully released {tag}!")


if __name__ == "__main__":
    fire.Fire(release)
