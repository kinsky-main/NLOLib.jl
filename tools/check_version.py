#!/usr/bin/env python3
"""Print the Julia package version, check a tag against it, or gate a release.

``Project.toml`` is the source of truth for the package version, which is
released independently of the core library (``CORE_REF`` pins the core
revision CI builds against). A release is a registration in the General
registry; TagBot then tags the registered commit ``v<version>``.

    python tools/check_version.py                  # prints the version
    python tools/check_version.py --tag v0.1.0     # the tag must be v<version>
    python tools/check_version.py --release NOTES  # registration gate

``--release`` prints ``register`` or ``skip`` and, for ``register``, writes the
version's ``CHANGELOG.md`` entry to NOTES as Registrator release notes. It
fails, rather than registering something that would have to be undone, when:

* the version is not above every version General already holds for the
  package, yanked ones included. A registered version can be yanked but never
  removed or reused, and installers pick the highest version, so a release
  below an existing one would never be the one users get (the same trap as
  File Exchange ordering and yanked PyPI versions);
* the version skips one: only the next patch, minor or major of the highest
  registered version (``0.0.1``, ``0.1.0`` or ``1.0.0`` for the first) is
  merged automatically;
* a tag for the version already exists: tags are created by TagBot after
  registration, never before;
* ``CHANGELOG.md`` has no ``## <version>`` entry, or a breaking release's
  entry does not say "breaking", which AutoMerge requires.
"""

import argparse
import pathlib
import re
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
GENERAL = "https://raw.githubusercontent.com/JuliaRegistries/General/master"
FIRST_VERSIONS = {(0, 0, 1), (0, 1, 0), (1, 0, 0)}


def fail(message: str) -> int:
    print(f"::error::{message}", file=sys.stderr)
    return 1


def parse(version: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)", version)
    if not match:
        raise ValueError(f"not a plain X.Y.Z version: {version}")
    return tuple(int(part) for part in match.groups())


def fetch(path: str) -> str | None:
    try:
        with urllib.request.urlopen(f"{GENERAL}/{path}", timeout=60) as response:
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def registered_versions(name: str, uuid: str) -> set[tuple[int, int, int]]:
    """Every version General holds for the package, yanked ones included."""
    registry = tomllib.loads(fetch("Registry.toml"))["packages"]
    entry = registry.get(uuid)
    if entry is None:
        clash = [u for u, p in registry.items() if p["name"] == name]
        if clash:
            raise ValueError(f"General already has a package named {name} "
                             f"with another UUID ({clash[0]})")
        return set()
    versions = tomllib.loads(fetch(f"{entry['path']}/Versions.toml"))
    return {parse(v) for v in versions}


def successors(version: tuple[int, int, int]) -> set[tuple[int, int, int]]:
    major, minor, patch = version
    return {(major + 1, 0, 0), (major, minor + 1, 0), (major, minor, patch + 1)}


def is_breaking(previous: tuple[int, int, int], version: tuple[int, int, int]) -> bool:
    if version[0] != previous[0]:
        return True
    return version[0] == 0 and version[1] != previous[1]


def changelog_entry(version: str) -> str | None:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(rf"(?ms)^## \[?{re.escape(version)}\]?[^\n]*\n(.*?)(?=^## |\Z)", text)
    return match.group(1).strip() if match else None


def release(project: dict, notes_path: pathlib.Path) -> int:
    name, uuid, version = project["name"], project["uuid"], project["version"]
    current = parse(version)
    try:
        registered = registered_versions(name, uuid)
    except ValueError as error:
        return fail(str(error))

    if current in registered:
        print(f"{name} {version} is already registered", file=sys.stderr)
        print("skip")
        return 0
    if registered:
        highest = max(registered)
        if current < highest:
            return fail(f"{version} is below {'.'.join(map(str, highest))}, the highest "
                        f"registered {name} version (yanked ones count too)")
        if current not in successors(highest):
            return fail(f"{version} skips a version: after "
                        f"{'.'.join(map(str, highest))} only "
                        + ", ".join(sorted('.'.join(map(str, v)) for v in successors(highest)))
                        + " merge automatically")
    elif current not in FIRST_VERSIONS:
        return fail(f"a first registration must be 0.0.1, 0.1.0 or 1.0.0, not {version}")

    tags = subprocess.run(["git", "tag", "--list", version, f"v{version}"], cwd=ROOT,
                          check=True, capture_output=True, text=True).stdout.split()
    if tags:
        return fail(f"tag {tags[0]} already exists; TagBot creates the tag after "
                    "registration, so delete it first")

    notes = changelog_entry(version)
    if not notes:
        return fail(f"CHANGELOG.md has no '## {version}' entry")
    if registered and is_breaking(max(registered), current) and "breaking" not in notes.lower():
        return fail(f"{version} is a breaking release; its CHANGELOG.md entry must say "
                    "'breaking' for AutoMerge")

    notes_path.write_text(notes + "\n", encoding="utf-8")
    print("register")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--tag", help="tag to compare against, e.g. v0.1.0")
    group.add_argument("--release", type=pathlib.Path, metavar="NOTES",
                       help="decide whether to register; write the release notes to NOTES")
    args = parser.parse_args()

    project = tomllib.loads((ROOT / "Project.toml").read_text(encoding="utf-8"))
    version = project.get("version", "")
    try:
        parse(version)
    except ValueError as error:
        return fail(f"Project.toml: {error}")
    if args.release:
        return release(project, args.release)
    if args.tag and args.tag != f"v{version}":
        return fail(f"tag {args.tag} does not match v{version} from Project.toml")
    print(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
