#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
mkdir -p build/v9 results/v9 logs
for target in paper audit; do
 python3 experiments/v9/build.py "$target"
 echo "$target ready"
done
