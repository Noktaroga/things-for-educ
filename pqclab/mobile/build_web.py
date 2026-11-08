import argparse
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "pqclab" / "ui"
LAB_FILES = ["__init__.py", "primitives.py", "lab.py", "webapi.py", "knowledge.py", "learning.py"]
WANT = ["cryptography", "hashlib"]


def resolve(lock, names):
    pk = {k.lower(): v for k, v in lock["packages"].items()}
    seen, todo = [], [n for n in names if n in pk]
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.append(n)
        todo += [d.lower() for d in pk[n].get("depends", []) if d.lower() in pk]
    return seen, [pk[n]["file_name"] for n in seen]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pyodide", required=True)
    ap.add_argument("--purepy", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out, pyd, pure = Path(a.out), Path(a.pyodide), Path(a.purepy)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(UI, out, ignore=shutil.ignore_patterns("index.html"))
    shutil.copy(ROOT / "mobile" / "mobile.js", out / "mobile.js")
    html = (UI / "index.html").read_text(encoding="utf-8")
    html = html.replace('<script src="app.js"></script>', '<script src="pyodide/pyodide.js"></script>\n<script src="mobile.js"></script>\n<script src="app.js"></script>')
    html = html.replace('<div class="nc-stage app-stage">', '<div class="app-loading" id="loading"><div class="nc-win"><div class="nc-win-bar"><span class="nc-led"></span><span class="nc-label">PQCLAB.APK</span></div><div class="nc-win-body"><p class="nc-label" id="loading-msg">INICIANDO...</p><p class="app-muted">La primera carga tarda unos segundos.</p></div></div></div>\n<div class="nc-stage app-stage">')
    (out / "index.html").write_text(html, encoding="utf-8")
    dst = out / "pyodide"
    dst.mkdir()
    lock = json.loads((pyd / "pyodide-lock.json").read_text())
    for f in pyd.iterdir():
        if f.is_file() and (f.name.startswith("pyodide") or f.name == "python_stdlib.zip"):
            shutil.copy(f, dst / f.name)
    names, files = resolve(lock, WANT)
    for fn in files:
        shutil.copy(pyd / fn, dst / Path(fn).name)
    (out / "pkgs.json").write_text(json.dumps([n for n in names if n in [w.lower() for w in WANT]] or names))
    with zipfile.ZipFile(out / "app.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for fn in LAB_FILES:
            z.write(ROOT / "pqclab" / fn, f"pqclab/{fn}")
        for pkg in ("kyber_py", "dilithium_py"):
            for f in (pure / pkg).rglob("*.py"):
                z.write(f, str(f.relative_to(pure)))
    total = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(json.dumps({"paquetes": names, "archivos": files, "mb": round(total / 1e6, 1)}))


if __name__ == "__main__":
    main()
