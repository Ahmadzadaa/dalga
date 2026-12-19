"""Build the HackProp hand-in: <TEAM>.zip with the app and <TEAM>.txt with the endpoint.

    python make_submission.py --team T07 --name "Komanda adı" --url https://t07.example.org/chat
    python make_submission.py --team T07 --name "Komanda adı" --url https://... --check

Only listed paths go into the archive. Runtime state, caches, .env and logs never do.
Timestamps are fixed, so the same files always give the same SHA-256 (useful on Wednesday).
"""
import argparse
import hashlib
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"
INCLUDE = ["dalga", "web", "kit", "tests", "run.py", "audit.py", "verify.py", "make_submission.py",
           "requirements.txt", "Dockerfile", ".dockerignore", ".env.example", ".gitignore",
           "start-windows.bat", "README.md", "Dalga-Arxitektura.md", "CHANGELOG.md", "HYBRID.md"]
SKIP_DIRS = {"__pycache__", ".runtime", "dist", ".git", ".venv", "node_modules"}
SKIP_FILES = re.compile(r"^(?:\.DS_Store|\.env|.*\.py[cod]|.*\.sqlite3.*|.*\.db|.*\.log|Thumbs\.db|trace\.jsonl)$")
SECRET = re.compile(rb"sk-[A-Za-z0-9_-]{16,}|BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|"
                    rb"Bearer [A-Za-z0-9_\-]{24,}|(?:api[_-]?key|secret|password)\s*[:=]\s*['\"][^'\"\s]{8,}", re.I)
STAMP = (2026, 12, 19, 22, 0, 0)


def files():
    for name in INCLUDE:
        path = ROOT / name
        if not path.exists():
            raise SystemExit(f"Missing {name}")
        items = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
        for p in items:
            rel = p.relative_to(ROOT)
            if SKIP_DIRS & set(rel.parts[:-1]) or SKIP_FILES.match(p.name):
                continue
            yield p, rel


def build(team):
    OUT.mkdir(exist_ok=True)
    target = OUT / f"{team}.zip"
    found = []
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path, rel in files():
            data = path.read_bytes()
            if SECRET.search(data):
                found.append(str(rel))
            info = zipfile.ZipInfo(f"Dalga/{rel.as_posix()}", STAMP)
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    if found:
        target.unlink()
        raise SystemExit("Possible secret in: " + ", ".join(found))
    return target


def endpoint(team, name, url, build_id):
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.query or u.fragment or u.username:
        raise SystemExit("url must be a full HTTPS address with no parameters, e.g. https://t07.example.org/chat")
    if not u.path.rstrip("/").endswith("/chat"):
        print("Warning: the url does not end with /chat", file=sys.stderr)
    if any("\n" in v or "=" in v for v in (name, build_id)):
        raise SystemExit("name and build must be single-line values without '='")
    target = OUT / f"{team}.txt"
    target.write_text(f"team={team}\nname={name}\nurl={url}\nbuild={build_id}\n", encoding="utf-8")
    return target


def check(archive):
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        return subprocess.run([sys.executable, "-X", "utf8", "verify.py"], cwd=Path(tmp) / "Dalga").returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--team", required=True, help="team code from the organizers, e.g. T07")
    ap.add_argument("--name", help="team name")
    ap.add_argument("--url", help="public HTTPS POST /chat address")
    ap.add_argument("--build", help="build id if the organizers host your app, e.g. hosted:deploy-271")
    ap.add_argument("--check", action="store_true", help="unpack the archive and run verify.py in it")
    args = ap.parse_args()
    if not re.fullmatch(r"T\d{2,3}", args.team):
        raise SystemExit("--team must look like T07")
    archive = build(args.team)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    with zipfile.ZipFile(archive) as z:
        count = len(z.namelist())
    print(f"{archive.relative_to(ROOT)}  {count} files  {archive.stat().st_size // 1024} KB  sha256 {digest}")
    if args.name and args.url:
        txt = endpoint(args.team, args.name, args.url, args.build or archive.name)
        print(f"{txt.relative_to(ROOT)}\n" + txt.read_text(encoding="utf-8"), end="")
    else:
        print(f"No {args.team}.txt yet: pass --name and --url once the HTTPS endpoint is live.")
    if args.check and check(archive):
        raise SystemExit("verify.py failed inside the archive")


if __name__ == "__main__":
    main()
