#!/bin/bash
# One-time install of Inaya TTS (Indus-Pocket-TTS) into ~/indus-tts
set -e
D="$HOME/indus-tts"; mkdir -p "$D"; cd "$D"
command -v python3 >/dev/null
if [ ! -x venv/bin/python ]; then
  python3 -m venv venv || { sudo -n apt-get install -y python3-venv && python3 -m venv venv; }
fi
./venv/bin/pip install -q --upgrade pip
./venv/bin/python -c "import torch" 2>/dev/null || ./venv/bin/pip install -q torch --index-url https://download.pytorch.org/whl/cpu
./venv/bin/python -c "import pocket_tts" 2>/dev/null || ./venv/bin/pip install -q "pocket-tts @ git+https://github.com/kyutai-labs/pocket-tts@0c2db3b" huggingface_hub
[ -f model/voices/inaya.safetensors ] || ./venv/bin/hf download Indus-Labs/indus-pocket-tts --local-dir model --exclude "samples/*"
if [ ! -x cloudflared ]; then
  case "$(uname -m)" in aarch64|arm64) A=arm64;; *) A=amd64;; esac
  curl -sL -o cloudflared "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-$A" && chmod +x cloudflared
fi
echo SETUP_OK
