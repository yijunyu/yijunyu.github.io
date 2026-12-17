#!/usr/bin/env bash
set -euo pipefail
LOG="$HOME/photon-deploy.log"
exec > >(tee -a "$LOG") 2>&1
echo "START $(date -u +%FT%TZ)"
export PATH="$HOME/.local/bin:$PATH"
# 1. Bundle
cd "$HOME/models/inkling2-photon"
if [ ! -f Inkling2-mini-unlock-PHOTON.photon ] || [ "$(stat -c%s Inkling2-mini-unlock-PHOTON.photon 2>/dev/null || echo 0)" -ne 17643048960 ]; then
  curl -fL --retry 8 --retry-delay 5 -C - -o Inkling2-mini-unlock-PHOTON.photon \
    https://huggingface.co/Kiyo1130/Inkling2-mini-unlock-PHOTON/resolve/main/Inkling2-mini-unlock-PHOTON.photon
fi
curl -fL --retry 5 -o SHA256SUMS https://huggingface.co/Kiyo1130/Inkling2-mini-unlock-PHOTON/resolve/main/SHA256SUMS
echo "BUNDLE_DOWNLOADED $(stat -c%s Inkling2-mini-unlock-PHOTON.photon) $(date -u +%FT%TZ)"
sha256sum -c SHA256SUMS
echo "BUNDLE_SHA_OK"
# 2. Sources
cd "$HOME"
if [ ! -d PHOTON-Rebuilt ]; then
  git clone https://github.com/kiyo2010/Fujitsu-Kozuchi-PHOTON-Rebuilt-Ver.git PHOTON-Rebuilt
fi
cd "$HOME/PHOTON-Rebuilt"
git fetch --depth=1 origin 2d16b855d0014078958f16018d235e25da0e4c27 || git fetch origin
git checkout 2d16b855d0014078958f16018d235e25da0e4c27
git log -1 --oneline
if [ ! -d "$HOME/llama.cpp/.git" ]; then
  git clone https://github.com/ggml-org/llama.cpp.git "$HOME/llama.cpp"
fi
cd "$HOME/llama.cpp"
git fetch --depth=1 origin 527b67126edabbaec810786ef4ffa98046f6e7b0 || git fetch origin
git checkout 527b67126edabbaec810786ef4ffa98046f6e7b0
git log -1 --oneline
echo "SOURCES_OK $(date -u +%FT%TZ)"
# 3. Python env
python3 -m venv "$HOME/.venvs/photon"
"$HOME/.venvs/photon/bin/pip" install --upgrade pip >/dev/null
"$HOME/.venvs/photon/bin/pip" install numpy jinja2 pyyaml requests tqdm "$HOME/llama.cpp/gguf-py"
"$HOME/.venvs/photon/bin/python" -c "import gguf, jinja2, numpy; print('PY_DEPS_OK')"
# 4. Build llama.cpp shared libs + PHOTON CPU worker
cmake -S "$HOME/llama.cpp" -B "$HOME/llama.cpp/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON -DGGML_CUDA=OFF -DGGML_NATIVE=OFF -DGGML_OPENMP=OFF
cmake --build "$HOME/llama.cpp/build" --target llama --parallel "$(nproc)"
echo "LLAMA_BUILD_OK $(date -u +%FT%TZ)"
cd "$HOME/PHOTON-Rebuilt"
"$HOME/.venvs/photon/bin/python" build.py --llama-source "$HOME/llama.cpp" --llama-lib "$HOME/llama.cpp/build/bin"
ls -l "$HOME/PHOTON-Rebuilt/.build/photon-core"
"$HOME/.venvs/photon/bin/python" "$HOME/PHOTON-Rebuilt/shino-engine" --help | head -10
echo "WORKER_BUILD_OK $(date -u +%FT%TZ)"
# 5. Smoke run on CPU
if [ -f "$HOME/photon_bench.py" ]; then
  "$HOME/.venvs/photon/bin/python" "$HOME/photon_bench.py" \
    --bundle "$HOME/models/inkling2-photon/Inkling2-mini-unlock-PHOTON.photon" \
    --worker "$HOME/PHOTON-Rebuilt/.build/photon-core" --device cpu --threads 48 \
    --context 4096 --max-tokens 33 --runs 1 --cache "$HOME/PHOTON-Rebuilt/.photon/bundles" \
    --out "$HOME/photon-deploy-smoke.json" > "$HOME/photon-deploy-smoke.log" 2>&1
  echo "SMOKE_RC=$?"
fi
echo "DONE $(date -u +%FT%TZ)"
