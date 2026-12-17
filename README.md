# NATALIS

**Neutral Atom Threshold Analysis of Local Iterative Search**

NATALIS audits placements returned by Iterative Diving Search (IDS) in the MQT QMAP zoned neutral-atom compiler. The implementation uses the earlier working name **BS-IDS** in scripts and output files.

For an IDS score U, the V9 auditor looks for a feasible placement with score C satisfying `21 C < 20 U`.

- **Certified** means the IDS score is within 5% of the minimum in the recorded candidate window.
- **Refuted** means the auditor found a path below the threshold.
- **Open** means the available search budget or job limit prevented a decision.

The audit fixes job order, candidate sites and movement grouping rules. It leaves the original placement unchanged. Its guarantee applies to the local score only. Native extraction has been checked on a sample.

## Run the prototype tests

Use Python 3.10 or newer from the repository root with assertions enabled.

```sh
python3 -m unittest discover -s tests
```

## Run a placement audit

The native build requires a Linux C++ development environment with CMake, Ninja and the dependencies of the pinned [MQT QMAP](https://github.com/munich-quantum-toolkit/qmap) revision. Start with a fresh upstream checkout. The baseline script applies the included test compatibility patch.

```sh
mkdir -p upstream logs results
git clone https://github.com/munich-quantum-toolkit/qmap.git upstream/qmap
git -C upstream/qmap checkout "$(head -n 1 logs/upstream-revision.txt)"
bash experiments/build_baseline.sh
bash experiments/v9/build.sh
python3 experiments/v9/certify.py benchmarks/ids-paper/graphstate-60.qasm results/first-audit
```

Choose a new output directory for each audit. The default 2 ms solver limit is soft. V9 checks root bounds for large stages and restricts deeper search to at most 16 jobs.

The research scripts under `experiments/` include historical variants. Some require generated inputs or earlier experiment outputs. The full raw archives, local environments, builds and working notes are excluded. The benchmark suite generator is `experiments/generate_ids_paper_suite.py`, with dependencies in `benchmarks/ids-paper/requirements.lock`.

QMAP-derived code retains its upstream notices. See [QMAP's MIT license](LICENSE-QMAP).
