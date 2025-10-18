#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
rm -rf build && mkdir -p build/python
# Si tuvieras requirements: pip install -r requirements.txt -t build/python
cp -r src/* build/python/
cd build/python
zip -r ../fitness_tool_lambda.zip .
echo "✅ Paquete: $(realpath ../fitness_tool_lambda.zip)"
