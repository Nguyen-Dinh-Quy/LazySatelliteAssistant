#!/bin/bash
cd "$(dirname "$0")"
if ! command -v uv >/dev/null 2>&1; then
  echo "First run: installing uv ..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi
if [ ! -f "$HOME/.streamlit/credentials.toml" ]; then
  mkdir -p "$HOME/.streamlit"
  printf '[general]\nemail = ""\n' > "$HOME/.streamlit/credentials.toml"
fi
uv run --python 3.13 --with-requirements requirements.txt python desktop.py