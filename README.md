# EDConsensus

**Reproduce a multi-agent economic dispatch experiment in Python and MATLAB.**
Ten generators and nineteen price-responsive loads negotiate a common
marginal value over a communication graph. Two leaders receive the system
power mismatch. Each participant updates its power locally.

[中文使用指南](README.zh-CN.md) · [数值复核与论文差异](docs/replication.zh-CN.md) · [Contributing](CONTRIBUTING.md)

The same benchmark data drives two independently written implementations.
The Python core needs only the standard library. The MATLAB implementation uses
base MATLAB. A separate scalar optimizer checks the distributed trajectories.

![Power mismatch and maximum price error for all four analytical cases](docs/benchmark/overview.png)

[Segment results](docs/benchmark/summary.csv) · [Gain study](docs/benchmark/study.csv) · [Python and MATLAB comparison](docs/benchmark/matlab-check.txt)

## Quick start

Use Python 3.10 or later. In a source checkout, run

```sh
python -m pip install .
python -m edconsensus --case 1
python -m edconsensus --mode all --study --out runs/first
```

To run offline from source with just Python, build the portable CLI and run case 4.

```sh
python tools/build_zipapp.py
python dist/edconsensus.pyz --case 4
```

For new plots, install the optional dependencies with
`python -m pip install ".[plots]"` and run
`python -m edconsensus --mode all --plots --study --out runs/figures`.
Then run `python tools/report.py runs/figures` and open `runs/figures/index.html`.
Use a new directory for each export.

From the repository root in MATLAB, use

```matlab
addpath('matlab')
T = run_ed();
plot(T{4}.time_s, T{4}.p_29)
xlabel('Time (s)')
ylabel('Load 29 (MW)')
test_ed
```

## Offline distribution

Download the [release bundle](https://github.com/QIU12566/EDConsensus/releases) named
`EDConsensus-0.1.0-offline.zip` and its SHA-256 file. Extract the archive and open
`results/index.html` to inspect all 15 figures and the CSV traces offline.
The bundle includes a Python wheel and the portable CLI under `dist/`.
The automatic source archives contain the code for regenerating these outputs.
The [build workflow](.github/workflows/offline.yml) checks the numerical tables
and the dimensions of all 12 trajectories before packaging them.

## Experiments

| Case | Change from the base case | Steps | Duration |
| --- | --- | ---: | ---: |
| 1 | 43 undirected communication links | 300 | 6 s |
| 2 | 10 links removed, 33 remain | 800 | 16 s |
| 3 | G2 ≥ 100 MW and load 11 ≥ 50 MW | 300 | 6 s |
| 4 | Load 29 leaves at 6 s and returns at 12 s | 1000 | 20 s |

The sampling interval is 0.02 s. The reference scripts and article use different
observation windows for cases 2 and 3. These runs keep the script lengths.
The communication graph describes 29 agents in a 39-bus example. The simulator
does not solve network power flow, losses, line limits or unit commitment.

## One data set, three different questions

| Mode | Base bounds on each power | Online price | Without load 29 |
| --- | --- | ---: | ---: |
| `analytical` (default) | No base limits | 9.622936 | 9.604152 |
| `reference` | ±2.5 times initial power | 11.640657 | 11.623397 |
| `physical` | Zero to 2.5 times initial power | 10.241916 | 10.159074 |

All modes apply the two extra lower bounds in case 3. The table reports independent
central benchmarks. The default setting recovers the paper's rounded initial
price 9.62 and load 29 demand of 19.7 MW, but allows negative generation.
It does **not** reproduce the reported offline price 9.66. Removing a positive
demand at the initial clearing price moves the root down under these fixed curves.
Use `physical` to explore nonnegative power limits. None of these modes certifies
a feasible operating point of the full electrical network.

## Python API

```python
from edconsensus import benchmark, economic_dispatch, run_case, summaries

network = benchmark(1, "physical")
optimum = economic_dispatch(network.agents)
print(optimum.price, optimum.mismatch_mw)
trace = run_case(4, "analytical")
for stage in summaries(trace):
    print(stage["active"], stage["central_price"], stage["mismatch_mw"])
```

Use `Agent` and `Network` to supply different cost curves and graph edges.
IDs start at one. Vectors in each returned `Frame` follow ID order.

```python
from edconsensus import Agent, Network, simulate

agents = (Agent(1, "G", 2, 0.5, 1, 0, 10),
          Agent(2, "D", 10, -0.5, 1, 0, 10),
          Agent(3, "D", 8, -1, 1, 0, 10))
grid = Network(agents, ((1, 2), (2, 3), (1, 3)), leaders=(1, 2))
trace = simulate(grid, steps=1000, epsilon=0.02)
assert abs(trace[-1].mismatch_mw) < 1e-6
```

A run can complete without settling. The default terminal test requires
an absolute power mismatch ≤ 0.01 MW, online price spread ≤ 0.001,
and maximum absolute distance from the independent price ≤ 0.001 for
at least the last ten samples of each fixed-membership segment.
`not_met` means the finite window failed that test. It does not establish
asymptotic divergence.

## Reproducibility

- [Algorithm, input format and comparison instructions](docs/method.md)
- [Agent coefficients](src/edconsensus/data/agents.csv) and [undirected links](src/edconsensus/data/edges.csv)
- [MATLAB entry point](matlab/run_ed.m) and [cross-language comparison](tools/compare_matlab.py)
- [MIT license for original code](LICENSE) and [source attribution](NOTICE.md)

The benchmark follows Xie et al. (2016), *Electric Power Automation Equipment*,
36(2), 112–117. [DOI 10.16081/j.issn.1006-6047.2016.02.018](https://doi.org/10.16081/j.issn.1006-6047.2016.02.018).
