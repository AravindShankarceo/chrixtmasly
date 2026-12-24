"""Self-hosts the OFL fonts from the npm @fontsource packages. Already run; re-run only to update."""
import re, subprocess, tarfile, tempfile
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "static/fonts"
PKGS = ["great-vibes", "dancing-script", "playfair-display", "cormorant-garamond", "lora", "im-fell-english",
        "jost", "josefin-sans", "caveat", "kalam", "fredoka", "baloo-2", "noto-sans-malayalam"]
OUT.mkdir(parents=True, exist_ok=True)
css = ["/* Fonts under the SIL Open Font License 1.1 (via @fontsource). See LICENSE files. */"]
with tempfile.TemporaryDirectory() as tmp:
    for pkg in PKGS:
        name = subprocess.check_output(["npm", "pack", f"@fontsource/{pkg}", "--silent"], cwd=tmp, text=True).strip()
        with tarfile.open(Path(tmp) / name) as tar:
            members = {m.name: m for m in tar.getmembers()}
            lic = members.get("package/LICENSE")
            if lic:
                (OUT / f"LICENSE-{pkg}.txt").write_bytes(tar.extractfile(lic).read())
            for weight in (["400", "600"] if pkg in ("cormorant-garamond", "jost") else ["400"]):
                text = tar.extractfile(members[f"package/{weight}.css"]).read().decode()
                for block in re.findall(r"@font-face\s*{[^}]+}", text):
                    f = re.search(r"url\(\./files/([^)]+\.woff2)\)", block).group(1)
                    subset = f[len(pkg) + 1:].rsplit(f"-{weight}-", 1)[0]
                    if subset not in ("latin", "latin-ext", "malayalam"):
                        continue
                    (OUT / f).write_bytes(tar.extractfile(members[f"package/files/{f}"]).read())
                    css.append(re.sub(r"src:[^;]+;", f"src: url(/static/fonts/{f}) format('woff2');", block))
(OUT / "fonts.css").write_text("\n".join(css))
print(len(css) - 1, "faces")
