#!/usr/bin/env python3
"""publish.py: publish an ICOR for Life plugin to its public, listed repository, the same way every time.

    python3 release/publish.py audit   <plugin>|all          is the public repository in order? exit 1 if not
    python3 release/publish.py release <plugin> <version>    publish a version tagged in the private -src repository
    python3 release/publish.py init    <plugin> <version> --intro <file>
                                                             the first public release of a plugin (one orphan commit)

<plugin> is the short name (planner, chat, objects …) or the full id (icor-for-life-planner).

THE SHAPE (2026-11-30): every plugin has two repositories.
  myICOR/<id>-src  private: the source, its full history, branches, pull requests, work in progress. Development
                   happens here; a version is a tag on its main.
  myICOR/<id>      public, listed in the Obsidian Community directory: one commit per released version (the source as
                   it shipped, without tests and workflows) and one GitHub release per version with main.js,
                   manifest.json and styles.css. Nothing else lands on its main.

WHY: the directory reads manifest.json on the public default branch and installs the release whose tag equals that
version. A version bump on main without a published release hides the plugin ("No release matches your manifest
version"). So the public main changes only together with its release, and only through this script.

`release` does, in order, and stops at the first thing that is wrong:
  1. finds the tag <version> on the -src repository and checks that manifest.json there says <version>;
  2. builds it in a temporary worktree (npm run build when there is a build script), checks that a committed main.js or
     styles.css is the same as the build, and runs the tests (--skip-tests to skip);
  3. makes the snapshot: `git archive <version>` without .github/, tests and test builds (dist-test/), plus this
     scaffold's .github/workflows/attest.yml (release/public/attest.yml), release notes only for published
     versions, versions.json with only versions that have a public release, the public CHANGELOG.md with this
     version's section added at the top, and CONTRIBUTING.md saying development is private;
     then builds that snapshot from a clean copy the way the directory verifies a build (no main.js, `npm ci`,
     the first of build / build:plugin / compile) and stops unless main.js comes out byte for byte the same;
     a release's assets are main.js, manifest.json and styles.css, nothing else;
  4. lands it on the public main through a pull request that is squash-merged (no bypass of branch protection);
  5. publishes the GitHub release <version> (tag without "v", never a draft) with the built assets and this version's
     changelog section as notes, then checks that the public manifest, the tag and the assets agree;
  6. waits for attest.yml's run on the public repository (GitHub Actions, GitHub's own actions only; public
     repositories pay no minutes): it builds the tag, checks every asset is what the source gives, and attests them,
     so the directory's "artifact attestations" check passes. A failed run is told, not fatal.
It prints the two steps that stay manual: "Check for new releases" on the listing, and `align.py pin` + rollout.

What it never does: force-push (except `init` on an empty new repository), delete a release, touch the listing, pin,
or roll out. `audit` only reads.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

sys.dont_write_bytecode = True
OWNER = "myICOR"
HOME = Path.home()
WORK = HOME / ".cache" / "icor-publish"
# Who the public snapshot commits name: the publisher, Paperless Movement S.L., never a person (ICOR_PUBLISH_NAME and
# ICOR_PUBLISH_EMAIL change it for one run, for example to a bot account's noreply address).
PUBLISHER = os.environ.get("ICOR_PUBLISH_NAME", "Paperless Movement S.L.")
PUBLISHER_EMAIL = os.environ.get("ICOR_PUBLISH_EMAIL", "noreply@myicor.com")
IDENTITY = ["-c", f"user.name={PUBLISHER}", "-c", f"user.email={PUBLISHER_EMAIL}"]
ASSETS = ["main.js", "manifest.json", "styles.css"]
# Never in the public snapshot: the private repository's workflows, its tests, and build or test output that is not the
# release (ICOR Agents keeps its test builds in dist-test/; the directory's scan read all 18 of them as source).
DROP = [".github", "test", "tests", "dist-test"]
# Written into the public snapshot from this scaffold, never from -src: the workflow that attests each release's assets.
PUBLIC_FILES = {".github/workflows/attest.yml": Path(__file__).resolve().parent / "public" / "attest.yml"}
ATTEST_WORKFLOW = "attest.yml"
INTRO = ("This repository holds each release of {name} as published: the source as it ships, one snapshot per "
         "release. The plugin is developed in a private repository, so a pull request here is read as a suggestion "
         "and, if taken, carried over by us with credit. Bugs and ideas are welcome as issues.")
UNPUBLISHED = set()       # in the lock, not published yet: audit says so instead of failing
NAME_FORBIDDEN = re.compile(r"obsidian|obsi-|-sidian|\bplugin\b", re.I)


def die(msg):
    print(f"FAIL {msg}")
    sys.exit(1)


def run(cmd, cwd=None, check=True, quiet=False):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, shell=isinstance(cmd, str))
    if check and r.returncode:
        die(f"{cmd if isinstance(cmd, str) else ' '.join(cmd)}\n{(r.stderr or r.stdout)[-1500:]}")
    return r.stdout.strip()


def gh_json(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


def repo_info(repo):
    """The repository itself, never the one a rename redirects to (a renamed repo answers under its old name)."""
    info = gh_json(f"repos/{repo}")
    return info if info and info.get("full_name", "").lower() == repo.lower() else None


def plugin_id(name):
    return name if name.startswith("icor-for-life-") else f"icor-for-life-{name}"


def checkout_of(pid, given=None):
    for d in ([Path(given)] if given else []) + [HOME / "projects" / "_w" / pid, HOME / "projects" / pid]:
        if (d / ".git").exists():
            return d
    die(f"no local checkout of {pid} (pass --checkout)")


def vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def public_releases(repo):
    out = run(["gh", "release", "list", "-R", repo, "--limit", "300", "--json", "tagName,isDraft,isPrerelease"])
    return {r["tagName"] for r in json.loads(out or "[]") if not r["isDraft"]}


def changelog_section(text, version):
    """The body of '## [version]' or '## version' up to the next '## ' heading, or None."""
    m = re.search(rf"^## \[?{re.escape(version)}\]?[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() + "\n" if m else None


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------- audit

def audit(pid):
    repo, src = f"{OWNER}/{pid}", f"{OWNER}/{pid}-src"
    problems, notes = [], []
    info = repo_info(repo)
    if not info:
        return [f"{repo} not found (or only a redirect to a renamed repository)"], notes
    if info["private"]:
        problems.append(f"{repo} is private: the directory cannot read it")
    s = repo_info(src)
    if not s:
        notes.append(f"no {src}: development is not split off yet")
    elif not s["private"]:
        problems.append(f"{src} is public")
    raw = gh_json(f"repos/{repo}/contents/manifest.json")
    if not raw:
        return problems + ["no manifest.json on the default branch"], notes
    import base64
    m = json.loads(base64.b64decode(raw["content"]))
    v = m.get("version", "")
    rel = public_releases(repo)
    if v not in rel:
        problems.append(f"manifest says {v} but there is no published release {v}: the directory hides the plugin")
    else:
        assets = json.loads(run(["gh", "release", "view", v, "-R", repo, "--json", "assets"]))["assets"]
        names = {a["name"] for a in assets}
        for a in ["main.js", "manifest.json"]:
            if a not in names:
                problems.append(f"release {v} has no {a}")
    if any(t.startswith("v") for t in rel):
        problems.append("a release tag starts with 'v'")
    vj = gh_json(f"repos/{repo}/contents/versions.json")
    if vj:
        versions = json.loads(base64.b64decode(vj["content"]))
        missing = sorted((k for k in versions if k not in rel), key=vkey)
        older = [k for k in missing if vkey(versions[k]) < vkey(m.get("minAppVersion", "0"))]
        if older:
            problems.append(f"versions.json sends users of an older Obsidian to {', '.join(older)}, which has no release")
        elif missing:
            notes.append(f"versions.json lists {len(missing)} versions without a release (harmless: same minAppVersion)")
    if not re.fullmatch(r"[a-z0-9-]+", m.get("id", "")) or "obsidian" in m.get("id", "") or m.get("id", "").endswith("plugin"):
        problems.append(f"id '{m.get('id')}' breaks the id rules")
    if m.get("id") != pid:
        problems.append(f"manifest id {m.get('id')} is not {pid}")
    if NAME_FORBIDDEN.search(m.get("name", "")):
        problems.append(f"name '{m.get('name')}' uses Obsidian or Plugin")
    d = m.get("description", "")
    if len(d) > 250:
        problems.append(f"description is {len(d)} characters (250 at most)")
    if not d.endswith("."):
        problems.append("description does not end with a period")
    for f in ["LICENSE", "README.md"]:
        if not gh_json(f"repos/{repo}/contents/{f}"):
            problems.append(f"no {f}")
    if not gh_json(f"repos/{repo}/contents/.github/workflows/{ATTEST_WORKFLOW}"):
        notes.append(f"no .github/workflows/{ATTEST_WORKFLOW} yet: the next release brings it (artifact attestations)")
    if gh_json(f"repos/{repo}/contents/dist-test"):
        notes.append("dist-test/ is on the public main: the next release leaves it out")
    return problems, notes


# ---------------------------------------------------------------- build

def build(pid, version, checkout, skip_tests):
    WORK.mkdir(parents=True, exist_ok=True)
    wt = WORK / f"{pid}-{version}-src"
    run(["git", "worktree", "remove", "--force", str(wt)], cwd=checkout, check=False)
    if wt.exists():
        shutil.rmtree(wt)
    run(["git", "fetch", "-q", "origin", "--tags", "--force"], cwd=checkout)
    origin = run(["git", "remote", "get-url", "origin"], cwd=checkout)
    if not origin.rstrip("/").removesuffix(".git").endswith(f"{pid}-src"):
        die(f"origin of {checkout} is {origin}, not the private {pid}-src")
    if not run(["git", "tag", "-l", version], cwd=checkout):
        die(f"no tag {version} on {pid}-src: merge, bump and tag there first")
    run(["git", "worktree", "add", "-q", "--detach", str(wt), version], cwd=checkout)
    m = json.loads((wt / "manifest.json").read_text())
    if m["version"] != version:
        die(f"manifest.json at tag {version} says {m['version']}")
    pkg = json.loads((wt / "package.json").read_text()) if (wt / "package.json").exists() else {}
    scripts = pkg.get("scripts", {})
    if scripts:
        nm = next((d / "node_modules" for d in [checkout, HOME / "projects" / pid, HOME / "projects" / "_w" / pid]
                   if (d / "node_modules").is_dir()), None)
        if nm:
            os.symlink(nm, wt / "node_modules")
        elif (wt / "package-lock.json").exists():
            run("npm ci --no-audit --no-fund --ignore-scripts", cwd=wt)
    if "build" in scripts:
        run("npm run build", cwd=wt)
        changed = run(["git", "status", "--porcelain", "--", *ASSETS], cwd=wt)
        if changed:
            die(f"the build differs from the committed files at {version}:\n{changed}")
    for a in ["main.js", "manifest.json"]:
        if not (wt / a).is_file():
            die(f"no {a} after the build")
    if "test" in scripts and not skip_tests:
        r = subprocess.run("npm test", cwd=wt, shell=True, capture_output=True, text=True)
        tail = [l for l in (r.stdout + r.stderr).splitlines() if re.match(r"^ℹ (pass|fail) ", l)]
        if r.returncode:
            die(f"tests fail at {version}: {' '.join(tail)}")
        print(f"   tests: {' '.join(tail)}")
    return wt, m


def snapshot(wt, version, name, published, public_dir, intro=None):
    snap = WORK / f"{wt.name.removesuffix('-src')}-snap"
    if snap.exists():
        shutil.rmtree(snap)
    snap.mkdir()
    run(f"git archive {version} | tar -x -C '{snap}'", cwd=wt)
    for d in DROP:
        shutil.rmtree(snap / d, ignore_errors=True)
    for rel, src in PUBLIC_FILES.items():
        (snap / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, snap / rel)
    keep = published | {version}
    rel_dir = snap / "docs" / "releases"
    if rel_dir.is_dir():
        for f in rel_dir.glob("*.md"):
            if f.stem not in keep:
                f.unlink()
    vj = snap / "versions.json"
    if vj.exists():
        v = json.loads(vj.read_text())
        vj.write_text(json.dumps({k: x for k, x in v.items() if k in keep}, indent=2) + "\n")
    src_log = (snap / "CHANGELOG.md").read_text() if (snap / "CHANGELOG.md").exists() else ""
    section = changelog_section(src_log, version)
    if not section and (rel_dir / f"{version}.md").exists():
        section = re.sub(r"^# [^\n]*\n+", "", (rel_dir / f"{version}.md").read_text())
    if not section:
        die(f"no changelog section and no docs/releases/{version}.md for {version}")
    head = f"## [{version}] - {time.strftime('%Y-%m-%d')}\n\n"
    if intro is not None:
        log = (f"# Changelog\n\nAll notable changes to {name}. Versions follow "
               f"[Semantic Versioning](https://semver.org/).\n\n{head}{intro.strip()}\n")
        if src_log or True:
            (snap / "CHANGELOG.md").write_text(log)
    else:
        pub_log_path = public_dir / "CHANGELOG.md"
        if pub_log_path.exists():
            pub = pub_log_path.read_text()
            if re.search(rf"^## \[?{re.escape(version)}\]", pub, re.M):
                die(f"the public CHANGELOG.md already has {version}")
            i = pub.find("\n## ")
            pub = (pub[:i + 1] + head + section + "\n" + pub[i + 1:]) if i >= 0 else pub + "\n" + head + section
            (snap / "CHANGELOG.md").write_text(pub)
        elif src_log:
            (snap / "CHANGELOG.md").unlink()
    c = snap / "CONTRIBUTING.md"
    if c.exists():
        t = c.read_text()
        if "Pull requests are welcome." in t:
            c.write_text(t.replace("Pull requests are welcome.", INTRO.format(name=name), 1))
    return snap, section


def publish_assets(wt):
    # a release is main.js, manifest.json and styles.css only: the directory flags any other file
    return [str(wt / a) for a in ASSETS if (wt / a).is_file()]


BUILD_SCRIPTS = ["build", "build:plugin", "compile"]   # the directory runs the first one a package has


def clean_build(snap, wt):
    """Build the public snapshot the way the directory's build verification does: a fresh copy without
    main.js, `npm ci` from the committed lockfile, the first build script, and main.js must come out
    byte for byte the same as the release's."""
    pkg = json.loads((snap / "package.json").read_text()) if (snap / "package.json").exists() else {}
    script = next((s for s in BUILD_SCRIPTS if s in pkg.get("scripts", {})), None)
    if not script:
        return
    if not (snap / "package-lock.json").exists():
        die("the public repository has a build script but no package-lock.json: the directory cannot verify the build")
    tmp = WORK / f"{snap.name}-cleanbuild"
    if tmp.exists():
        shutil.rmtree(tmp)
    shutil.copytree(snap, tmp)
    (tmp / "main.js").unlink(missing_ok=True)
    r = subprocess.run(f"npm ci --no-audit --no-fund && npm run {script}", cwd=tmp, shell=True,
                       capture_output=True, text=True)
    if r.returncode or not (tmp / "main.js").is_file():
        die(f"the public snapshot does not build from a clean folder (npm ci, npm run {script}):\n"
            + "\n".join((r.stdout + r.stderr).splitlines()[-15:]))
    if (tmp / "main.js").read_bytes() != (wt / "main.js").read_bytes():
        die("a clean build of the public snapshot makes a different main.js than the release's")
    shutil.rmtree(tmp)
    print(f"   clean build: npm ci + npm run {script} gives the same main.js")


# ---------------------------------------------------------------- release / init

def release(pid, version, checkout, skip_tests):
    repo = f"{OWNER}/{pid}"
    published = public_releases(repo)
    if version in published:
        die(f"{repo} already has a release {version}")
    if any(vkey(p) >= vkey(version) for p in published):
        die(f"{version} is not newer than the published {max(published, key=vkey)}")
    print(f"== {pid} {version}")
    wt, m = build(pid, version, checkout, skip_tests)
    actions_for_attestations(repo)
    pub = WORK / f"{pid}-public"
    if pub.exists():
        shutil.rmtree(pub)
    run(["git", "clone", "-q", "--depth", "1", f"https://github.com/{repo}.git", str(pub)])
    snap, notes = snapshot(wt, version, m["name"], published, pub)
    clean_build(snap, wt)
    for p in pub.iterdir():
        if p.name != ".git":
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    for p in snap.iterdir():
        (shutil.copytree if p.is_dir() else shutil.copy2)(p, pub / p.name)
    run(["git", "add", "-A"], cwd=pub)
    if not run(["git", "status", "--porcelain"], cwd=pub):
        die("the snapshot is the same as the public main")
    branch = f"release-{version}"
    run(["git", "checkout", "-q", "-b", branch], cwd=pub)
    run(["git", *IDENTITY, "commit", "-q", "-s", "-m", f"{m['name']} {version}"], cwd=pub)
    run(["git", "push", "-q", "origin", branch], cwd=pub)
    body = f"{m['name']} {version}, published from the private source repository with release/publish.py."
    run(["gh", "pr", "create", "-R", repo, "--base", "main", "--head", branch, "--title", f"{m['name']} {version}",
         "--body", body])
    merge(repo, branch, f"{m['name']} {version}")
    finish(repo, version, m, wt, notes)


def merge(repo, branch, subject):
    """Squash-merge the release pull request. GitHub needs a moment to work out mergeability, so try a few times."""
    for attempt in range(6):
        r = subprocess.run(["gh", "pr", "merge", branch, "-R", repo, "--squash", "--delete-branch", "--subject", subject,
                            "--body", f"Signed-off-by: {PUBLISHER} <{PUBLISHER_EMAIL}>"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            return
        time.sleep(5 * (attempt + 1))
    die(f"could not merge the release pull request {branch} on {repo}: {r.stderr[-500:]}")


def init(pid, version, checkout, skip_tests, intro_file):
    repo, src = f"{OWNER}/{pid}", f"{OWNER}/{pid}-src"
    intro = Path(intro_file).read_text()
    if repo_info(repo) and public_releases(repo):
        die(f"{repo} already has releases: use `release`")
    if not repo_info(src):
        die(f"no {src}: move the private repository there first (rename or mirror)")
    print(f"== {pid} {version} (first public release)")
    wt, m = build(pid, version, checkout, skip_tests)
    if not repo_info(repo):
        run(["gh", "repo", "create", repo, "--public", "--description", m["description"][:350]])
    actions_for_attestations(repo)
    pub = WORK / f"{pid}-public"
    if pub.exists():
        shutil.rmtree(pub)
    pub.mkdir()
    snap, notes = snapshot(wt, version, m["name"], set(), pub, intro=intro)
    for p in snap.iterdir():
        (shutil.copytree if p.is_dir() else shutil.copy2)(p, pub / p.name)
    run(["git", "init", "-q", "-b", "main"], cwd=pub)
    run(["git", "add", "-A"], cwd=pub)
    run(["git", *IDENTITY, "commit", "-q", "-s", "-m", f"{m['name']} {version}"], cwd=pub)
    run(["git", "remote", "add", "origin", f"https://github.com/{repo}.git"], cwd=pub)
    remote_main = run(["git", "ls-remote", "origin", "refs/heads/main"], cwd=pub)
    if remote_main:
        die(f"{repo} already has a main: init only fills an empty repository")
    run(["git", "push", "-q", "origin", "main"], cwd=pub)
    finish(repo, version, m, wt, intro)


def actions_for_attestations(repo):
    """GitHub Actions on the public repository only for the attestation workflow: GitHub's own actions only, a read-only
    token by default (the workflow asks for id-token and attestations itself). Public repositories pay no minutes."""
    run(["gh", "api", "-X", "PUT", f"repos/{repo}/actions/permissions", "-F", "enabled=true", "-f", "allowed_actions=selected"])
    run(["gh", "api", "-X", "PUT", f"repos/{repo}/actions/permissions/selected-actions", "-F", "github_owned_allowed=true",
         "-F", "verified_allowed=false"])
    run(["gh", "api", "-X", "PUT", f"repos/{repo}/actions/permissions/workflow", "-f", "default_workflow_permissions=read",
         "-F", "can_approve_pull_request_reviews=false"])


def wait_attested(repo, version, wt, timeout=900):
    """Waits for the attestation workflow's run for this release and checks main.js's attestation. A failure is told,
    never fatal: the release stands, and `gh workflow run attest.yml -R <repo> -f tag=<version>` tries again."""
    deadline = time.time() + timeout
    run_id = None
    while time.time() < deadline:
        runs = json.loads(run(["gh", "run", "list", "-R", repo, "--workflow", ATTEST_WORKFLOW, "--limit", "20", "--json",
                               "databaseId,status,conclusion,headBranch,event,displayTitle"], check=False) or "[]")
        mine = [r for r in runs if r["headBranch"] == version or version in r.get("displayTitle", "")]
        if mine:
            r = mine[0]
            run_id = r["databaseId"]
            if r["status"] == "completed":
                if r["conclusion"] != "success":
                    print(f"!! the attestation run {run_id} ended {r['conclusion']}: gh run view {run_id} -R {repo} --log-failed")
                    return False
                break
        time.sleep(15)
    else:
        print(f"!! no finished attestation run for {version} after {timeout // 60} minutes (run {run_id}): look later")
        return False
    v = subprocess.run(["gh", "attestation", "verify", str(wt / "main.js"), "-R", repo], capture_output=True, text=True)
    if v.returncode:
        print(f"!! main.js has no verified attestation yet: {v.stderr.strip()[-300:]}")
        return False
    print(f"OK attested: main.js (and the other assets) of {repo} {version}")
    return True


def finish(repo, version, m, wt, notes):
    nf = WORK / f"{m['id']}-{version}-notes.md"
    nf.write_text(notes)
    run(["gh", "release", "create", version, "-R", repo, "--target", "main", "--title", f"{m['name']} {version}",
         "--notes-file", str(nf), *publish_assets(wt)])
    import base64
    pm = json.loads(base64.b64decode(gh_json(f"repos/{repo}/contents/manifest.json")["content"]))
    assets = json.loads(run(["gh", "release", "view", version, "-R", repo, "--json", "assets,isDraft"]))
    if pm["version"] != version or assets["isDraft"]:
        die(f"after publishing: public manifest {pm['version']}, draft={assets['isDraft']}")
    dl = WORK / f"{m['id']}-{version}-dl"
    shutil.rmtree(dl, ignore_errors=True)
    run(["gh", "release", "download", version, "-R", repo, "-D", str(dl), "-p", "main.js"])
    if sha(dl / "main.js") != sha(wt / "main.js"):
        die("the released main.js is not the built one")
    print(f"OK {repo} {version}: main is {version}, release {version} has "
          f"{', '.join(a['name'] for a in assets['assets'])}")
    wait_attested(repo, version, wt)
    print(f"   next: https://community.obsidian.md/account/plugins/{m['id']}/check-release  (queue the scan)")
    print(f"   next: python3 release/align.py pin {wt}   then commit, rollout, check")
    print(f"   then: git -C <checkout> worktree remove {wt}")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = a.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("audit"); p.add_argument("plugin")
    for name in ["release", "init"]:
        p = sub.add_parser(name)
        p.add_argument("plugin"); p.add_argument("version")
        p.add_argument("--checkout"); p.add_argument("--skip-tests", action="store_true")
        if name == "init":
            p.add_argument("--intro", required=True, help="markdown for the first changelog section and release notes")
    args = a.parse_args()
    if args.cmd == "audit":
        lock = json.loads((Path(__file__).resolve().parent / "plugins.lock.json").read_text())
        ids = [p["id"] for p in lock["plugins"]] if args.plugin == "all" else [plugin_id(args.plugin)]
        bad = 0
        for pid in ids:
            if args.plugin == "all" and pid in UNPUBLISHED:
                print(f"-- {pid}: not published yet (UNPUBLISHED in publish.py)")
                continue
            problems, notes = audit(pid)
            print(("FAIL " if problems else "OK ") + pid)
            for x in problems:
                print(f"   ✖ {x}")
            for x in notes:
                print(f"   · {x}")
            bad += bool(problems)
        sys.exit(1 if bad else 0)
    pid = plugin_id(args.plugin)
    co = checkout_of(pid, args.checkout)
    if args.cmd == "release":
        release(pid, args.version, co, args.skip_tests)
    else:
        init(pid, args.version, co, args.skip_tests, args.intro)


if __name__ == "__main__":
    main()
