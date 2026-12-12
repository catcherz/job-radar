"""Build a static dashboard with a fallback snapshot and versioned live data."""
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from collect import apply_snapshot_quality

def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def build():
    source = Path("site")
    target = Path("_site")
    shutil.copytree(source, target, dirs_exist_ok=True)
    index = target / "index.html"
    template = index.read_text(encoding="utf-8")
    snapshot = (target / "jobs.js").read_text(encoding="utf-8").strip()
    prefix = "window.JOB_DATA = "
    assert snapshot.startswith(prefix) and snapshot.endswith(";"), "Invalid job data wrapper"
    data = json.loads(snapshot[len(prefix):-1])
    assert data.get("updated"), "Missing update timestamp"
    for field in ("jobs", "sources", "review", "rejected"):
        assert isinstance(data.get(field), list), f"Invalid {field}"
    data = apply_snapshot_quality(data)
    data_json = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    version = sha(data_json)
    ui = sha(template)
    filename = f"jobs-{version}.json"
    (target / filename).write_text(data_json, encoding="utf-8")
    manifest = {"updated": data["updated"], "ui": ui, "version": version, "data": filename}
    (target / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    marker = '<script src="jobs.js"></script>'
    build_marker = '<meta name="job-radar-build" content="development">'
    assert template.count(marker) == 1 and template.count(build_marker) == 1
    html = template.replace(build_marker, f'<meta name="job-radar-build" content="{ui}">')
    html = html.replace(marker, "<script>window.JOB_DATA = " + data_json + ";</script>", 1)
    index.write_text(html, encoding="utf-8")
    # Catch syntax errors before deployment; node is available on GitHub Actions runners.
    for script in re.findall(r"<script>(.*?)</script>", html, flags=re.S):
        subprocess.run(["node", "--check", "-"], input=script, text=True, check=True)
    print(f"Dashboard build OK: {len(data['jobs'])} matches, {len(data['review'])} review, {len(data['rejected'])} rejected")

if __name__ == "__main__":
    build()
