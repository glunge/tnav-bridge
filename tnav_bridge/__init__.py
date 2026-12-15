"""tnav-bridge - drive Rock Flow Dynamics tNavigator from an MCP client.

The public surface is intentionally small:

    from tnav_bridge import runner, deck, results, keywords
    runner.run("MODEL.DATA", mode="validate")
    runner.run("MODEL.DATA", max_minutes=30)
    results.summary_text(case_dir)
"""

__version__ = "0.1.0"

from . import config, deck, keywords, results, runner  # noqa: F401

__all__ = ["config", "deck", "keywords", "results", "runner", "__version__"]
