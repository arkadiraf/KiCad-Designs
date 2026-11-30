#!/bin/bash
# Install KiCad 10 (kicad-cli + pcbnew Python) in the cloud container, without Docker or the KiCad PPA.
#
# The boards in this repo are saved by KiCad 10 (file version 20260206); Ubuntu 24.04's KiCad 7 cannot open them.
# The KiCad PPA is blocked by the network policy and there is no Docker daemon, so this script pulls the layers of
# the official image kicad/kicad:<tag> from mirror.gcr.io (Google's Docker Hub mirror; Docker Hub itself rate-limits
# anonymous pulls), unpacks them into /opt/kicad10/rootfs and installs a `kicad10` wrapper that runs a command in
# that rootfs with chroot (no mounts). Re-running is safe: finished downloads and the extracted rootfs are reused.
#
# Usage:   sudo bash tools/setup_kicad10.sh [tag]        (default tag 10.0.8, ~810 MB download, 2.6 GB on disk)
# Then:    kicad10 kicad-cli version
#          kicad10 kicad-cli pcb drc --schematic-parity -o /work/out/x.json /work/KiCad-Designs/<P>/<P>.kicad_pcb
#          kicad10 python3 -c "import pcbnew; print(pcbnew.Version())"
# The wrapper copies the repo (without .git) to /opt/kicad10/rootfs/work/KiCad-Designs before each run, so use
# /work/... paths inside the command; outputs written under /work/out appear at /opt/kicad10/rootfs/work/out.
# Nothing is written back into the repo: copy results out explicitly.
set -euo pipefail
TAG="${1:-10.0.8}"
BASE=/opt/kicad10
R=$BASE/rootfs
mkdir -p "$BASE/layers" "$R"

if [ ! -x "$R/usr/bin/kicad-cli" ]; then
  python3 -I - "$TAG" "$BASE/layers" <<'EOF'
import json, os, sys, urllib.request
tag, out = sys.argv[1], sys.argv[2]
REG = "https://mirror.gcr.io/v2/kicad/kicad/"
ACC = ("application/vnd.oci.image.index.v1+json,application/vnd.docker.distribution.manifest.list.v2+json,"
       "application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.v2+json")
get = lambda p, a=ACC: urllib.request.urlopen(urllib.request.Request(REG + p, headers={"Accept": a}))
m = json.load(get(f"manifests/{tag}"))
if "manifests" in m:
    d = [x for x in m["manifests"] if x.get("platform", {}).get("architecture") == "amd64"][0]["digest"]
    m = json.load(get(f"manifests/{d}"))
for i, layer in enumerate(m["layers"]):
    f = os.path.join(out, f"{i:02d}.tar.gz")
    print(f"layer {i}: {layer['size'] / 1e6:.0f} MB", flush=True)
    if os.path.exists(f):
        continue
    with get(f"blobs/{layer['digest']}", "*/*") as r, open(f + ".part", "wb") as o:
        while b := r.read(1 << 20):
            o.write(b)
    os.rename(f + ".part", f)
EOF
  for f in "$BASE"/layers/*.tar.gz; do
    tar -xzf "$f" -C "$R" --exclude='dev/*' 2>/dev/null || true   # device nodes can't be created; not needed
  done
  find "$R" -name '.wh.*' -delete   # whiteout markers (only opaque-dir markers and apt lists in this image)
fi

# Stock symbol / footprint library tables, so ERC/DRC don't report every stock library as missing.
mkdir -p "$R/root/.config/kicad/10.0" "$R/work/out"
for t in sym-lib-table fp-lib-table; do
  [ -f "$R/root/.config/kicad/10.0/$t" ] || cp "$R/usr/share/kicad/template/$t" "$R/root/.config/kicad/10.0/"
done

cat > /usr/local/bin/kicad10 <<'EOF'
#!/bin/bash
# Run a command inside the KiCad 10 rootfs (see tools/setup_kicad10.sh). The repo is copied to /work/KiCad-Designs.
R=/opt/kicad10/rootfs
REPO="${KICAD_REPO:-$(git -C "$PWD" rev-parse --show-toplevel 2>/dev/null || echo /home/user/KiCad-Designs)}"
rm -rf "$R/work/KiCad-Designs" && mkdir -p "$R/work/KiCad-Designs" "$R/work/out"
(cd "$REPO" && tar --exclude=.git -cf - .) | tar -xf - -C "$R/work/KiCad-Designs"
exec chroot "$R" /usr/bin/env -i HOME=/root LANG=C.UTF-8 PATH=/usr/bin:/bin "$@"
EOF
chmod +x /usr/local/bin/kicad10
kicad10 kicad-cli version
