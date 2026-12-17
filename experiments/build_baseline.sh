#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
expected=$(head -n 1 logs/upstream-revision.txt)
test "$(git -C upstream/qmap rev-parse HEAD)" = "$expected"
# Only the recorded test-only compatibility patch is permitted.
if git -C upstream/qmap diff --quiet HEAD --; then
  git -C upstream/qmap apply ../../experiments/baseline-gtest-compat.patch
fi
git -C upstream/qmap diff HEAD -- | cmp - experiments/baseline-gtest-compat.patch
mkdir -p logs
cmake -S upstream/qmap -B build/baseline -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_MQT_QMAP_TESTS=ON -DBUILD_MQT_QMAP_BINDINGS=OFF 2>&1 | tee logs/baseline-configure.log
cmake --build build/baseline --target mqt-qmap-na-zoned-test --parallel "${JOBS:-2}" 2>&1 | tee logs/baseline-build.log
build/baseline/test/na/zoned/mqt-qmap-na-zoned-test --gtest_list_tests 2>&1 | tee logs/baseline-test-list.log
build/baseline/test/na/zoned/mqt-qmap-na-zoned-test --gtest_filter='*HeuristicPlacer*:*AStarPlacerPlaceTest*' 2>&1 | tee logs/baseline-test.log
