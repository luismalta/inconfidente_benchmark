"""Agent class registry.

Maps string agent names from configuration to
actual agent classes from inconfidente_agent.
"""

import importlib
import logging

logger = logging.getLogger(__name__)

_AGENT_MAP = {
    "Raw": (
        "inconfidente_agent.agents.raw_agent",
        "Raw",
    ),
    "Din": (
        "inconfidente_agent.agents.din_agent",
        "Din",
    ),
    "DinAblation": (
        "inconfidente_agent.agents.din_ablation",
        "DinAblation",
    ),
    "DinFinetuned": (
        "inconfidente_agent.agents.din_finetuned_agent",
        "DinFinetuned",
    ),
    "DinKnowledge": (
        "inconfidente_agent.agents.din_with_knowledge_agent",
        "DinKnowledge",
    ),
    "ReactAgent": (
        "inconfidente_agent.agents.react_agent",
        "ReactAgent",
    ),
}


def get_agent_class(name: str):
    """Resolve an agent name to its class.

    Uses lazy imports to avoid loading all agents
    (and their dependencies) upfront.

    Args:
        name: Agent name as string.

    Returns:
        The agent class.

    Raises:
        ValueError: If name is not registered.
    """
    if name not in _AGENT_MAP:
        available = ", ".join(_AGENT_MAP.keys())
        raise ValueError(f"Unknown agent: {name}. Available: {available}")

    module_path, class_name = _AGENT_MAP[name]
    module = importlib.import_module(module_path)
    cls = getattr(module, class_name)

    logger.info("Loaded agent class: %s", name)
    return cls


def resolve_agents(names: list[str]) -> list:
    """Resolve a list of agent names to classes."""
    return [get_agent_class(n) for n in names]
