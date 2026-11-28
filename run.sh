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

if [ ! -f "$VENV/.mario-demo-deps" ]; then
    command -v uv >/dev/null || { echo "run.sh needs uv to install into $VENV" >&2; exit 1; }
    say "installing the emulator, the web server and the MLX C++ SDK"
    uv pip install --python "$VENV/bin/python" \
        -r examples/mario_demo/requirements.txt \
        -r requirements-mlx.txt
    touch "$VENV/.mario-demo-deps"
fi

# 2. MLX C++ SDK paths. MLX_ROOT needs include/ and lib/; the pip wheel has both.
export MLX_ROOT="${MLX_ROOT:-$VENV/lib/python3.11/site-packages/mlx}"
[ -d "$MLX_ROOT/include" ] && [ -d "$MLX_ROOT/lib" ] || {
    echo "MLX_ROOT=$MLX_ROOT has no include/ and lib/ directories." >&2
    echo "Set MLX_ROOT to an MLX 0.32.3 C++ SDK, e.g." >&2
    echo "  MLX_ROOT=\$(python3 -c 'import mlx, os; print(os.path.dirname(mlx.__file__))') ./run.sh" >&2
    exit 1
}
export DYLD_LIBRARY_PATH="$MLX_ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"

# 3. The decision server. First build takes a few minutes (ApxInf's Metal crate).
say "building target/release/clef-decide-server"
cargo build --release --locked --bin clef-decide-server

[ -d "$MODEL" ] || {
    echo "no checkpoint at $MODEL" >&2
    echo "Point APXINF_CLEF_MODEL at a Clef Flash 4-bit export (see README.md)." >&2
    exit 1
}

# 4. The page spawns this command for the `clef` policy; it never touches the
#    cloud. Warm start loads the weights when the page resets, so the first step
#    is not the one that pays for it.
export APXINF_DECIDE_CMD="$here/target/release/clef-decide-server --model $MODEL --model-variant $VARIANT"
export MARIO_CLEF_WARM_START="${MARIO_CLEF_WARM_START:-1}"

say "model   $MODEL"
say "variant $VARIANT"
say "open    http://127.0.0.1:$PORT   (policy: no model / random / RAM truth / clef)"
exec "$VENV/bin/python" examples/mario_demo/server.py --port "$PORT"
