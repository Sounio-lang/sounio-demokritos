# sounio-demokritos

The intake funnel for running **your** data through [Sounio](https://github.com/Sounio-lang/sounio):
put a few CSV files in a folder, run one command, get a result with its uncertainty band
and a receipt (which binary, which inputs, which command, how long).

Three commands:

```sh
bin/doctor                         # is the compiler here, does hello run, which engines work
tools/csv2sio hydrogen/examples/brine_calcite_toy  # CSVs -> generated/brine_calcite_toy.sio
bin/run generated/brine_calcite_toy.sio --tag brine_calcite_toy   # run + receipt in runs/
```

Everything the run printed, plus `receipt.json`, lands in `runs/<timestamp>_<tag>/`.

## What goes in the folder

A model is three CSV files. Templates with comments are in `hydrogen/templates/`.

| file | columns | meaning |
|---|---|---|
| `species.csv` | `name,init,init_sigma,unit,note` | one row per species; initial amount and its 1σ |
| `reactions.csv` | `id,equation,k,k_sigma,unit,source` | mass-action reactions, `A + 2 B -> C`; rate constant and its 1σ |
| `run.csv` | `key,value` | `title`, `dt`, `steps`, `temperature_C`, free `note` rows |

Limits of the general epistemic engine used here (`chemistry::kinetics::simulate_general_epistemic`):
at most **8 species** and **8 reactions**, mass action with integer orders, fixed-step RK4.
Values are propagated exactly; the 1σ band is first-order (GUM, delta method, per step).
Bigger mechanisms (GRI-Mech size) use the dedicated modules in `stdlib/chemistry/gri30_*.sio`
and are not generated from CSV.

## Bringing PHREEQC input

```sh
tools/phreeqc2csv path/to/model.pqi hydrogen/intake/<name>
```

writes `solution.csv`, `phases.csv` (name, reaction, log_k, delta_h), `kinetics.csv`
(name, m0, parms, steps) and `rates.txt` (the BASIC rate bodies, verbatim). The rate
bodies are **not** translated automatically: a PHREEQC rate law is a program, not a constant.
Transcribe each into `reactions.csv` as mass-action steps, or keep it as a named slot.

## Comparing trajectories

```sh
tools/parity runs/<run>/trajectory.csv path/to/comsol_or_phreeqc_output.csv
```

Both files: header `t,<species>,…`; the tool aligns on time, prints max and RMS relative
deviation per species, and exits non-zero above a threshold (`--tol 1e-3`).

## Where things live

```
bin/            run, doctor
tools/          csv2sio, phreeqc2csv, parity (C++23, `make`)
hydrogen/       templates, examples, intake/ (your data, gitignored)
hpc/            same funnel for any kinetic / ODE network
ai/             ontology and knowledge-graph intake (EL+ closure)
llm/            LLM.md: running an open-weights model in Sounio, measured probes
generated/      .sio files written by csv2sio (regenerate, do not edit)
runs/           receipts (gitignored)
```

## Requirements

Linux x86-64, a checkout of `Sounio-lang/sounio` next to this repo (or `SOUNIO_ROOT` set),
`g++ ≥ 13` for the tools. `bin/doctor` tells you what is missing.

## Simulation-based calibration (SBC)

For the standalone C++ sampler with a shared interval update, build a separate
SBC executable in a new private directory outside this checkout. The generator
records **code 1** whenever a noisy measurement falls below the detection
limit DL, including negative measurements. The SBC update samples DL − Y,
where Y is normal with mean DL − μ and the original conditional standard
deviation, truncated to positive values. **Code 2** keeps the interval [0, DL].

```sh
python3 tools/build_sbc.py /path/to/sampler.cpp /private/work/new-sbc
```

Use the resulting `/private/work/new-sbc/left` only as the sampler for that
simulation protocol. Keep the existing executable for empirical fits. The
builder requires Python 3 and a C++23 compiler with OpenMP (default g++).
It creates a private directory containing a copy of the source and the binary.
Keep both local. It stops if the directory exists or if the expected update
does not occur exactly once. Review any source changes before adapting the
matcher. A successful match alone cannot verify the generator's convention.

Run `python3 tests/test_sbc.py -v` with Python 3.10+ to check the synthetic
one-cell fixture against the analytic truncated normal and the original path.
