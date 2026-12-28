#!/bin/sh
# Rebuild src/dipstick/web/vendor/three.js: only the parts of three.js the page uses, in one file.
# Needs Node. Usage: tools/vendor_three.sh [version]
set -eu
version="${1:-0.188.0}"
out="$(cd "$(dirname "$0")/.." && pwd)/src/dipstick/web/vendor"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cd "$work"
npm init -y >/dev/null
npm install --ignore-scripts --no-audit --no-fund "three@$version" esbuild@0 >/dev/null
cat > entry.js <<'JS'
export {
  ACESFilmicToneMapping, BoxGeometry, BufferGeometry, CanvasTexture, CatmullRomCurve3,
  Color, CylinderGeometry, DirectionalLight, DoubleSide, ExtrudeGeometry, Float32BufferAttribute, Group,
  InstancedMesh, LatheGeometry, MathUtils, Mesh, MeshBasicMaterial, MeshPhysicalMaterial,
  MeshStandardMaterial, Object3D, PCFShadowMap, Path, PerspectiveCamera, PlaneGeometry, PMREMGenerator,
  PointLight, Raycaster, Scene, ShadowMaterial, Shape, SphereGeometry, SRGBColorSpace, TorusGeometry,
  TubeGeometry, Vector2, Vector3, WebGLRenderer,
  // the cockpit frame
  HalfFloatType, LinearFilter, OrthographicCamera, ShaderMaterial, Vector4, WebGLRenderTarget,
} from "three";
export { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
export { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
export { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
JS
npx esbuild entry.js --bundle --minify --format=esm --legal-comments=inline \
  --banner:js="/* three.js $version, MIT licence: see three.LICENSE.txt. Built by tools/vendor_three.sh */" \
  --outfile="$out/three.js" --log-level=warning
cp node_modules/three/LICENSE "$out/three.LICENSE.txt"
