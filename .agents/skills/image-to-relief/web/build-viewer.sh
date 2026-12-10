#!/usr/bin/env bash
# Rebuild the local WebGPU module from committed mz-3d-viewer sources.
set -euo pipefail
checkout="$(cd "$1" && pwd)"; esbuild="$2"; out="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
rev="$(git -C "$checkout" rev-parse "${3:-HEAD}^{commit}")"
git -C "$checkout" archive "$rev" | tar -xf - -C "$work"
ln -s "$checkout/node_modules" "$work/node_modules"
cd "$work"
node node_modules/vite/bin/vite.js build --config vite.lib.config.ts
cp "$out/relief-display.mjs" ./relief-display.mjs
cat > relief-viewer.mjs <<'JS'
export {createModelViewer} from './dist-lib/index.js';
export {prepareReliefInspection,reliefMode,setReliefHeightScale,releaseReliefInspection} from './relief-display.mjs';
JS
"$esbuild" relief-viewer.mjs --bundle --minify --format=esm --target=chrome115 --legal-comments=eof --outfile="$out/viewer.js"
mkdir -p "$out/assets"
for f in dist-lib/assets/*.worker-*.js; do
  sed '/^\/\/# sourceMappingURL=/d' "$f" >"$out/assets/${f##*/}"
done
cp LICENSE "$out/LICENSE.mz-3d-viewer.txt"
cp node_modules/three/LICENSE "$out/LICENSE.three.txt"
printf 'mz-3d-viewer source: https://github.com/mizy/mz-3d-viewer/tree/%s\n' "$rev" > "$out/viewer-source.txt"
