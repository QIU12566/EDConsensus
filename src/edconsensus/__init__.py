"""Small, solver-free experiments in multi-agent economic dispatch."""

from .model import Agent, Network, Optimum, benchmark, economic_dispatch
from .simulation import Frame, run_case, simulate, summaries

__all__ = ["Agent", "Network", "Optimum", "benchmark", "economic_dispatch",
           "Frame", "run_case", "simulate", "summaries"]
__version__ = "0.1.0"
