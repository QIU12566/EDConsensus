# Model and reproduction protocol

The benchmark maximizes the sum of quadratic load benefits less the sum of
quadratic generator costs. Each device has a linear coefficient h, a quadratic
coefficient q and an initial power. Generator q is positive and demand q is
negative. Additive constants are absent from the source table and are set to
zero, so absolute welfare comparisons require that convention.

The sign of the imbalance is demand minus generation. A communication edge
is undirected. Node i averages neighbor prices with weight 1/degree(i), with
no self loop. The row-stochastic weight matrix need not be symmetric. The
two designated leaders each add the full system mismatch times the feedback
gain. This requires a global imbalance signal at these leaders.

```text
lambda_i(0)   = h_i + 2 q_i P_i(0)
lambda_i(k+1) = mean(lambda_j(k) over active neighbors)
                + epsilon * mismatch(k) for a leader only
P_i(k+1)      = clip((lambda_i(k) - h_i) / (2 q_i), lower_i, upper_i)
```

`economic_dispatch` brackets and bisects the monotone balance curve after
clipping each local response. Its target is used only for auditing. During
an outage the active set has a separate clearing price. The default
simulator records the whole trajectory, including step zero.

## Change the network

`Network` accepts a tuple of consecutive one-based agents, a tuple of
undirected edges and two leader IDs. Choose one generator and one demand.
A custom outage in `simulate` is a triple of device ID, first offline step
and first reconnected step. The reduced graph must stay connected and both
leaders must remain. At the reconnection sample the device resumes its
initial power and marginal value.

## Repeat the cross-language check

From the repository root after installing the Python package, run

```sh
python -m edconsensus --mode all --out runs/python
```

Then in MATLAB, in the same directory, run

```matlab
addpath('matlab')
test_ed
for m = {'analytical','reference','physical'}
    run_ed(fullfile('runs','matlab',m{1}),m{1});
end
```

Compare every sample and column from the terminal.

```sh
python tools/compare_matlab.py runs/python runs/matlab
```

The verifier checks headers, lengths, indices, finite values and absolute
differences across all 63 columns. Its threshold is 1e-8. Never reuse a
populated destination. Python and MATLAB export identical column order.
The supplement from `--study` is a separate set of Python diagnostics.
