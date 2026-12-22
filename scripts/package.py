"""Build a Windows ZIP using verified native dependencies from the v0.0.1 distribution."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop"
BASE_SHA256 = "4152627647d98cb39e9c13645b853281f83278bdf2245c69f11b3c4edddbd5b5"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def stage(archive, work):
    # Never copy a running installation, user data, the checkout or a local .env.
    if digest(archive) != BASE_SHA256:
        raise ValueError("Expected the original JobOrbit v0.0.1 Windows x64 ZIP")
    with zipfile.ZipFile(archive) as base:
        for item in base.infolist():
            if not item.filename.startswith(("resources/desktop-runtime/app/", "resources/app.asar")):
                base.extract(item, work)

    resources = work / "resources"
    runtime = resources / "desktop-runtime"
    app = runtime / "app"
    manifest_path = runtime / "runtime-manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    inventory = runtime / "provenance/application-files.json"
    # Retain the release allowlist. Add future modules here explicitly.
    names = {n for n in json.loads(inventory.read_bytes()) if not n.startswith("apps/web/resume-studio/")}
    names.discard("pyproject.toml")
    names.add("apps/__init__.py")
    web = ROOT / "frontend/workbench"
    resume = web / "resume-studio"
    if not (resume / "index.html").is_file():
        raise FileNotFoundError("Build frontend/resume first")
    for pattern in ["index.html", "assets/*.js", "assets/*.css"]:
        names.update("apps/web/" + p.relative_to(web).as_posix() for p in resume.glob(pattern))
    hashes = manifest["files"]
    for name in list(hashes):
        if name.startswith("app/"):
            del hashes[name]
    for name in sorted(names):
        source = ROOT / "backend" / name
        if name == "LICENSE":
            source = ROOT / name
        elif name.startswith("apps/web/"):
            source = web / name.removeprefix("apps/web/")
        dest = app / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source, dest)
        hashes["app/" + name] = digest(dest)
    save(inventory, sorted(names))
    hashes["provenance/application-files.json"] = digest(inventory)
    manifest["components"]["application"].update(
        source="https://github.com/agzncu/JobOrbit", version="0.0.1")
    save(manifest_path, manifest)

    for component in ["browser", "filler"]:
        folder = resources / ("desktop-" + component)
        for file in folder.rglob("*"):
            if file.is_file() and file.name != "manifest.json":
                shutil.copyfile(DESKTOP / component / file.relative_to(folder), file)
    filler = resources / "desktop-filler"
    save(filler / "manifest.json", {"schema": 1, "files": {
        name: digest(filler / name) for name in ("index.cjs", "index.d.cts", "NOTICE")}})
    for name in ["README-PORTABLE.txt", "先读我.txt", "使用说明.txt"]:
        shutil.copyfile(DESKTOP / "packaging" / name, work / name)
    bootstrap = resources / "desktop-bootstrap.py"
    shutil.copyfile(DESKTOP / "packaging" / bootstrap.name, bootstrap)
    subprocess.run(["node", "packaging/bundle.cjs", resources / "app.asar"], cwd=DESKTOP, check=True)
    # Preflight verifies all runtime files without starting the application.
    subprocess.run([runtime / "python/python.exe", "-I", "-B", bootstrap,
                    "--resources", runtime], cwd=work, check=True, timeout=240)
    if (work / ".data").exists():
        raise ValueError("Unexpected state directory in output")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    target = args.output.resolve()
    target.parent.mkdir(exist_ok=True, parents=True)
    checksum = target.with_suffix(target.suffix + ".sha256.txt")
    if target.exists() or checksum.exists() or target.suffix.lower() != ".zip":
        raise ValueError("Select an unused .zip destination")
    with tempfile.TemporaryDirectory(dir=target.parent, prefix="jo-") as temp:
        work = Path(temp)
        stage(args.base.resolve(), work)
        with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED, compresslevel=5) as result:
            for f in sorted(work.rglob("*")):
                if f.is_file():
                    result.write(f, f.relative_to(work))
    with zipfile.ZipFile(target) as result:
        bad = result.testzip()
        if bad:
            raise ValueError("ZIP verification failed for " + bad)
    checksum.write_text(f"{digest(target).upper()}  {target.name}\n", encoding="ascii")
    print("Verified", target)


if __name__ == "__main__":
    main()
