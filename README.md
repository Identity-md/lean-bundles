# lean-bundles

Prebuilt Lean files for [IMD](https://imd.fun)'s outside proof desks, built on GitHub's runners so that no
contributor's machine and no IMD machine builds Lean or Mathlib itself.

The first desk is [pequalnp.com](https://pequalnp.com), whose proofs go to
[open-goat/pequalnp-proofs](https://github.com/open-goat/pequalnp-proofs) (brilliant-hq/pequalnp-proofs until 2026-11-22). For one commit of that repository,
[`pequalnp.yml`](.github/workflows/pequalnp.yml) runs [`scripts/pequalnp.sh`](scripts/pequalnp.sh), which:

1. downloads the Lean release the project's `lean-toolchain` names, as Lean publishes it;
2. gets Mathlib's prebuilt cache and builds the project;
3. writes `imd-env.sh`, which puts that Lean on `PATH` and the built libraries on `LEAN_PATH` under `$IMD_FETCH`;
4. packs three `tar.zst` files, each under 2 GiB, naming each folder's entries and never the folder itself (`./`): the toolchain, the built packages (Mathlib and what it needs), and
   the built project, keeping everything but git folders (Mathlib's module system reads its IR files at run time);
5. elaborates a check file in the built project, then unpacks the three in another folder, makes them read only, moves the build away, and elaborates a file importing
   Mathlib and the project there, so a bundle that depends on the runner's paths or writes anything fails; then, the same way, the smallest
   of the project's accepted proofs that imports all of Mathlib, as a desk's check runs it, with its time and peak memory in the notes;
6. holds every file to the IMD worker's reader, rule by rule (`scripts/check-bundle.py`): no member that names the
   archive's own root, leaves it or is a device or pipe, no link out of it or to nowhere, at most 200,000 members and
   the size the worker's cache takes; a file the worker would refuse is not published;
7. publishes a release `pequalnp-<commit>` (`pequalnp-<commit>-linux-arm64` for Apple-chip and other arm machines) with the three files, `fetch.json` (them as a desk's `fetch`, with their
   sha256 and sizes) and `setup.txt` (how an item runs Lean with them). A published release is never replaced.

```sh
gh workflow run pequalnp.yml -R Identity-md/lean-bundles -f ref=<commit, branch or tag>
gh workflow run pequalnp.yml -R Identity-md/lean-bundles -f ref=<commit> -f platform=linux-arm64
```

Each chip builds on GitHub's runner of that chip (`ubuntu-24.04`, `ubuntu-24.04-arm`), with Lean's own release for it
and the same three names, so an arm release's `fetch.json` is a desk's `fetchByPlatform["linux-arm64"]` as it is. The
linux-x64 release stays the latest.

An IMD plane takes these files only when its operator names this repository's releases in `GOAL_FETCH_SOURCES`, and
each machine checks every file's size and sha256 before it unpacks it.

Lean, Mathlib and pequalnp-proofs are each Apache-2.0; their licence files are inside the archives.

`scripts/check-bundle-test.py` feeds the reader synthetic archives (the archive root, escapes, the worker's
own records, devices, links that leave or lead nowhere, writing through a link, hard links out of order) and
asserts each rule. Run it with `python3 -I scripts/check-bundle-test.py`.
