# Julia Release Guide

`NonlinearOptics` is a registered Julia package with no binaries of its own:
the native library comes from
[`nlolib_jll`](https://github.com/JuliaBinaryWrappers/nlolib_jll.jl), which
[Yggdrasil](https://github.com/JuliaPackaging/Yggdrasil/tree/master/N/nlolib)
builds from a tagged core release for every platform its dependencies cover.

## Installing

```julia
using Pkg
Pkg.add("NonlinearOptics")
```

`Pkg` installs `nlolib_jll` and its dependencies (FFTW, SQLite and the Vulkan
loader) for the host platform. Without a Vulkan driver the CPU backend runs
unchanged. On a platform `nlolib_jll` has no build for, or to use a build of
your own, set the `libnlolib_path` preference of `nlolib_jll` and restart Julia:

```julia
using Preferences, NonlinearOptics
set_preferences!(NonlinearOptics.nlolib_jll, "libnlolib_path" => "/path/to/libnlolib.so")
```

## Releasing

A release is a registration, and there is exactly one way to make one: merge a
version change to `main`. [`Register.yml`](../.github/workflows/Register.yml)
asks Registrator to register it, and [`TagBot.yml`](../.github/workflows/TagBot.yml)
tags it once General has merged it. **Nobody pushes version tags, comments
`@JuliaRegistrator` or uploads release assets by hand.**

### 1. Prepare the version

In a pull request:

- set the new version in `Project.toml`;
- add its `## <version>` entry to [`CHANGELOG.md`](../CHANGELOG.md). That entry
  becomes the release notes. A breaking release (a new major version, or a new
  minor version below 1.0) must say "breaking" in it;
- if the release needs a newer core, move `CORE_REF`, and move the
  `nlolib_jll` compat bound to the JLL version Yggdrasil built from it.

### 2. Register (automatic)

When `ci` passes on the merge commit, `Register.yml` runs
`tools/check_version.py --release`. It does nothing when the version is
already registered, so merges that do not change the version release nothing.
Otherwise it refuses, before anything reaches the registry, a version that:

- is not above every version General holds for the package, **yanked ones
  included**. A registered version can be yanked but never deleted or reused,
  and `Pkg` installs the highest compatible version, so a release below an
  existing one would never be the one users get. (This is the trap the MATLAB
  toolbox hit with File Exchange ordering and the Python package with its
  yanked PyPI versions; for Julia there is no taking a registration back.)
- skips a version. Only the next patch, minor or major of the highest
  registered version (`0.0.1`, `0.1.0` or `1.0.0` for the first) merges
  automatically;
- already has a tag;
- has no `CHANGELOG.md` entry, or is breaking without saying so.

It then checks that the package resolves from General (so `nlolib_jll` must be
registered at a version inside the compat bound) and comments on the commit:

```
@JuliaRegistrator register

Release notes:

<the CHANGELOG.md entry>
```

Registrator opens a pull request against `JuliaRegistries/General`. Watch its
AutoMerge checks. Any comment there blocks the auto-merge unless it contains
`[noblock]`. If Registrator was down, rerun `Register.yml` from the Actions tab.

### 3. Tag (automatic)

TagBot runs when JuliaTagBot comments after the registry pull request merges.
It tags the registered commit `v<version>` and creates the GitHub release from
the release notes, a link to `CHANGELOG.md`, and the pull requests and issues
since the previous release. It pushes the tag with the `DOCUMENTER_KEY` deploy
key, which triggers the documentation build for that version.

A tag ruleset on the repository restricts creating and updating version tags
(`v*`) to deploy keys, so only TagBot can make one.

#### What AutoMerge will say

- Every dependency needs a compat entry, with an upper bound on each
  non-standard-library one; `nlolib_jll = "~0.2.1"` is bounded.
- A new package waits three days before it is merged.
- The repository URL must end in `/NonlinearOptics.jl.git`.
- AutoMerge installs and imports the package. `NonlinearOptics` does not open
  the library while precompiling (`load()` is explicit), so the import succeeds
  on platforms `nlolib_jll` does not cover.

## Continuous integration

| Workflow | Runs | Does |
| --- | --- | --- |
| `ci.yml` `test` | pushes to `main`, pull requests | builds the core at `CORE_REF`, runs the CTest cases, then the package tests through a stand-in `nlolib_jll` wrapping that build (`tools/mock_nlolib_jll.jl`), and uploads coverage |
| `ci.yml` `test-jll` | same | the package tests against the registered `nlolib_jll` on Linux, macOS and Windows and Julia 1.10, 1 and pre; skipped with a notice until `nlolib_jll` is registered |
| `Documentation.yml` | pushes, tags, pull requests | builds the Documenter site (with the stand-in while `nlolib_jll` is unregistered) and deploys it to `gh-pages` |
| `Register.yml` | `ci` passing on `main` | the release gate above |
| `TagBot.yml` | JuliaTagBot comments | tags registered versions |

Coverage is held at 100% of `src/` (`codecov.yml`). A line that only runs on a
platform without an `nlolib_jll` build, or that guards a Julia internal, is
marked `COV_EXCL_LINE` with its reason.

## Files

- `.github/workflows/Register.yml`: the release gate and Registrator trigger
- `.github/workflows/TagBot.yml`: tags and releases registered versions
- `.github/actions/nlolib-jll`: the stand-in `nlolib_jll` for CI
- `tools/check_version.py`: the version checks
- `CHANGELOG.md`: one entry per release
- `CORE_REF`: the core commit CI builds against
