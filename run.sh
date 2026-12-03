#!/usr/bin/env bash
# One command: build the ApxInf decision server, prepare the Python environment,
# and start the demo page.
#
#   ./run.sh            # full local Metal + ANE 9B VLM mode
#   ./run.sh --preview  # 15-second UI preview (emulator + crops + RAM truth, no weights or Rust build)
#
# Everything it needs is documented in README.md; every value below can be
# overridden by an environment variable.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here"

PREVIEW="${MARIO_PREVIEW:-0}"
for arg in "$@"; do
    case "$arg" in
        --preview) PREVIEW=1 ;;
        -h|--help)
            echo "Usage: ./run.sh [--preview]" >&2
            echo "  (default)   Build Rust ApxInf Metal/ANE server and launch local 9B VLM Mario UI" >&2
            echo "  --preview   Skip Rust/MLX build and 9B weights; launch interactive NES + 3-crop UI" >&2
            exit 0
            ;;
        *)
            echo "Unknown option: $arg (try --help)" >&2
            exit 2
            ;;
    esac
done

MODEL="${APXINF_CLEF_MODEL:-$HOME/Models/clef-flash-4bit-b5adbe2}"
VARIANT="${APXINF_CLEF_VARIANT:-auto}"
PORT="${MARIO_PORT:-8766}"
VENV="${MARIO_VENV:-$here/.venv}"

say() { printf '\033[1m==> %s\033[0m\n' "$*" >&2; }

# 1. Python environment: the emulator, the web server, and (unless --preview)
#    the MLX C++ SDK the ApxInf Metal bridge links against.
if [ ! -x "$VENV/bin/python" ]; then
    command -v uv >/dev/null || {
        echo "run.sh wants uv (https://docs.astral.sh/uv) to build the venv." >&2
        echo "Either install it, or create $VENV yourself with Python 3.11 and" >&2
        echo "install examples/mario_demo/requirements.txt plus requirements-mlx.txt." >&2
        exit 1
    }
    say "creating $VENV (Python 3.11)"
    uv venv --python 3.11 "$VENV"
fi

if [ "$PREVIEW" = "1" ]; then
    if [ ! -f "$VENV/.mario-demo-preview-deps" ] && [ ! -f "$VENV/.mario-demo-deps" ]; then
        command -v uv >/dev/null || { echo "run.sh needs uv to install into $VENV" >&2; exit 1; }
        say "installing emulator and web UI (preview mode — no Rust build or 9B weights needed)"
        uv pip install --python "$VENV/bin/python" -r examples/mario_demo/requirements.txt
        touch "$VENV/.mario-demo-preview-deps"
    fi
    say "preview mode (try RAM truth / random / run policies; switch EN / 中文 in the top-right)"
    say "open    http://127.0.0.1:$PORT"
    exec "$VENV/bin/python" examples/mario_demo/server.py --port "$PORT"
fi

# 2. Fail fast on a missing checkpoint, and prepare the image-processor file
#    ApxInf loads. Preview mode above never reaches this; cargo does not run
#    before it, so a wrong APXINF_CLEF_MODEL costs seconds, not a full build.
[ -d "$MODEL" ] || {
    echo "no checkpoint at $MODEL" >&2
    echo "Download the Clef Flash 4-bit export first — see 'Get the Model Weights'" >&2
    echo "in README.md, or point APXINF_CLEF_MODEL at an existing export." >&2
    exit 1
}
if [ ! -f "$MODEL/preprocessor_config.json" ]; then
    if [ -f "$MODEL/processor_config.json" ]; then
        say "deriving $MODEL/preprocessor_config.json from processor_config.json"
        if ! "$VENV/bin/python" - "$MODEL" <<'PY'
import json, pathlib, sys
d = pathlib.Path(sys.argv[1])
p = json.loads((d / "processor_config.json").read_text())
(d / "preprocessor_config.json").write_text(
    json.dumps(p.get("image_processor", p), indent=2) + "\n")
PY
        then
            echo "could not write $MODEL/preprocessor_config.json" >&2
            echo "(is the checkpoint directory read-only?)" >&2
            exit 1
        fi
    else
        echo "note: $MODEL has neither preprocessor_config.json nor processor_config.json;" >&2
        echo "      the model will fail to load. See README.md 'Get the Model Weights'." >&2
    fi
fi

# 3. Command Line Tools-only Macs can ship an ld older than the active SDK:
#    the macOS 27 .tbd archives reference arm64e.x1, which ld-1267 refuses to
#    parse (nes-py and every apxinf-* build script then fail to link). Probe
#    the real link and, if it fails, fall back to the newest SDK that ld can
#    handle. An SDKROOT set by the caller always wins.
if [ -z "${SDKROOT:-}" ]; then
    devdir=$(xcode-select -p 2>/dev/null || true)
    sdk=$(xcrun --show-sdk-path 2>/dev/null || true)
    if [ -n "$devdir" ] && [ -n "$sdk" ] \
       && grep -q 'arm64e.x1' "$sdk/usr/lib/libSystem.tbd" 2>/dev/null; then
        probe=$(mktemp -t apxinf-sdk-probe)
        if printf 'int main(void){return 0;}\n' | xcrun cc -x c - -o "$probe" >/dev/null 2>&1; then
            :
        else
            # Newest SDK first, numerically (reverse lexicographic would put
            # MacOSX26.sdk ahead of MacOSX26.5.sdk and skip the better match).
            fallback=$(ls -1d "$devdir"/SDKs/MacOSX*.sdk 2>/dev/null | awk '
                { p=$0; sub(".*/MacOSX", "", p); sub(".sdk$", "", p);
                  n=split(p, v, ".");
                  printf "%03d.%03d %s\n", v[1]+0, (n>1 ? v[2]+0 : 0), $0 }' \
              | sort -rn | while read -r _key cand; do
                grep -q 'arm64e.x1' "$cand/usr/lib/libSystem.tbd" 2>/dev/null || { echo "$cand"; break; }
              done || true)
            if [ -n "$fallback" ]; then
                export SDKROOT="$fallback"
                say "ld in $(basename "$devdir") cannot link the active SDK ($sdk); using SDKROOT=$SDKROOT"
            else
                echo "warning: the installed ld cannot link the active SDK and no fallback SDK exists." >&2
                echo "Install the Command Line Tools update — see README.md Troubleshooting." >&2
            fi
        fi
        rm -f "$probe"
    fi
fi

if [ ! -f "$VENV/.mario-demo-deps" ]; then
    command -v uv >/dev/null || { echo "run.sh needs uv to install into $VENV" >&2; exit 1; }
    say "installing the emulator, the web server and the MLX C++ SDK"
    uv pip install --python "$VENV/bin/python" \
        -r examples/mario_demo/requirements.txt \
        -r requirements-mlx.txt
    touch "$VENV/.mario-demo-deps"
fi

# 4. MLX C++ SDK paths. MLX_ROOT needs include/ and lib/; the pip wheel has both.
export MLX_ROOT="${MLX_ROOT:-$VENV/lib/python3.11/site-packages/mlx}"
[ -d "$MLX_ROOT/include" ] && [ -d "$MLX_ROOT/lib" ] || {
    echo "MLX_ROOT=$MLX_ROOT has no include/ and lib/ directories." >&2
    echo "Set MLX_ROOT to an MLX 0.32.3 C++ SDK, e.g." >&2
    echo "  MLX_ROOT=\$(python3 -c 'import mlx, os; print(os.path.dirname(mlx.__file__))') ./run.sh" >&2
    exit 1
}
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"

# 5. The decision server. First build takes a few minutes (ApxInf's Metal crate).
say "building target/release/clef-decide-server"
cargo build --release --locked --bin clef-decide-server

# 6. The page spawns this command for the `clef` policy; it never touches the
#    cloud. Warm start loads the weights when the page resets, so the first step
#    is not the one that pays for it.
export APXINF_DECIDE_CMD="$here/target/release/clef-decide-server --model $MODEL --model-variant $VARIANT"
export MARIO_CLEF_WARM_START="${MARIO_CLEF_WARM_START:-1}"

say "model   $MODEL"
say "variant $VARIANT"
say "open    http://127.0.0.1:$PORT   (policy: no model / random / RAM truth / clef)"
exec "$VENV/bin/python" examples/mario_demo/server.py --port "$PORT"
