# Contributing

Use Python 3.10+ in a fresh virtual environment. Install with
`python -m pip install -e .` and run `python -m unittest discover -s tests -v`.
The core and tests require no numerical solver. Install `.[plots]` to regenerate figures.

For a numerical change, include the case, mode, number of steps, gain and
a minimal example. Explain the mismatch sign and the first differing time
index. Include one independently calculated expected value. Changes to
event timing or data tables need a [MATLAB comparison](docs/method.md).

Report inputs that you have the right to share. Keep third-party articles,
proprietary scripts, personal paths and commercial data out of the repository.
Before release, regenerate both examples and results, check the source
attribution and inspect the contents of the wheel.
