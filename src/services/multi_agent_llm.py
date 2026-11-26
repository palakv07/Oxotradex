"""Multi‑Agent LLM Decision System

This module provides a lightweight, async multi‑agent architecture that replaces the
previous single‑shot LLM call in :class:`src.llm_decision.LLMDecisionEngine`.

The design is intentionally simple:

* An abstract :class:`BaseAgent` defines the common async call interface.
* Three concrete agents – ``MarketAnalystAgent``, ``RiskManagerAgent`` and
  ``PortfolioOptimizerAgent`` – implement ``analyze`` / ``assess_risk`` /
  ``optimize`` stubs that return placeholder data.  The stubs can later be wired to
  real services (e.g., the advanced analysis and dynamic risk modules already in
  the code‑base).
* :class:`MultiAgentLLMSystem` orchestrates the agents with ``asyncio.gather``
  and merges the individual results via a deterministic majority‑vote consensus.
  In case of a tie, the Market Analyst’s suggestion wins.

The ``make_decision`` method returns a dictionary compatible with the existing
``LLMDecision`` model – callers can simply pass the dict to
``LLMDecision(**result)``.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

# ---------------------------------------------------------------------------
# Base agent definition
# ---------------------------------------------------------------------------


class BaseAgent:
    """Common base for all agents.

    Sub‑classes should implement an async method that accepts a ``market_data``
    dictionary and returns a result dictionary containing at least a ``decision``
    key (string) and optionally a ``confidence`` key (float).
    """

    def __init__(self, role: str):
        self.role = role

    async def __call__(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError("Agent must implement async __call__")


# ---------------------------------------------------------------------------
# Concrete agents (stubs)
# ---------------------------------------------------------------------------


class MarketAnalystAgent(BaseAgent):
    """Analyzes market conditions.

    Currently returns a placeholder decision based on the supplied ``regime``
    field; real logic can later incorporate :mod:`src.services.advanced_analysis`.
    """

    def __init__(self):
        super().__init__(role="Market Analyst")

    async def __call__(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        # Simple heuristic: echo the regime as part of the decision.
        regime = market_data.get("regime", "NEUTRAL")
        decision = f"Enter {regime} stance"
        return {"decision": decision, "confidence": 0.85}


class RiskManagerAgent(BaseAgent):
    """Performs risk checks.

    The stub always approves the trade and returns a generic risk‑aware decision.
    Future implementations may call :class:`src.services.dynamic_risk.DynamicRiskEngine`.
    """

    def __init__(self):
        super().__init__(role="Risk Manager")

    async def __call__(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        # Placeholder logic – always "SAFE".
        decision = "SAFE"
        return {"decision": decision, "confidence": 0.90}


class PortfolioOptimizerAgent(BaseAgent):
    """Suggests an optimal portfolio action.

    Returns a dummy ``OPEN_TRADE`` recommendation; later this can be replaced with
    a sophisticated optimizer that consumes greeks, Kelly sizing, etc.
    """

    def __init__(self):
        super().__init__(role="Portfolio Optimizer")

    async def __call__(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        decision = "OPEN_TRADE"
        return {"decision": decision, "confidence": 0.80}


# ---------------------------------------------------------------------------
# Consensus helper
# ---------------------------------------------------------------------------


def _majority_vote(decisions: List[Tuple[str, float]]) -> Tuple[str, float]:
    """Return the majority decision and its average confidence.

    * ``decisions`` – a list of ``(decision, confidence)`` tuples from the agents.
    * If there is a tie, the first element (Market Analyst) wins.
    """
    # Count occurrences of each decision.
    counter = Counter([d for d, _ in decisions])
    most_common = counter.most_common()
    if not most_common:
        return ("PASS", 0.0)
    # Detect tie – two or more decisions share the highest count.
    top_count = most_common[0][1]
    tied = [d for d, c in most_common if c == top_count]
    if len(tied) == 1:
        chosen = tied[0]
    else:
        # Tie – fallback to Market Analyst (first entry in the original list).
        chosen = decisions[0][0]
    # Average confidence of agents that voted for the chosen decision.
    confidence_vals = [conf for dec, conf in decisions if dec == chosen]
    avg_conf = sum(confidence_vals) / len(confidence_vals) if confidence_vals else 0.0
    return (chosen, avg_conf)


# ---------------------------------------------------------------------------
# Multi‑Agent system
# ---------------------------------------------------------------------------


class MultiAgentLLMSystem:
    """Orchestrates the three agents and produces a final decision.

    Usage example::

        system = MultiAgentLLMSystem()
        result = await system.make_decision(market_data)
        # ``result`` is a mapping suitable for ``LLMDecision(**result)``
    """

    def __init__(self):
        self.market_analyst = MarketAnalystAgent()
        self.risk_manager = RiskManagerAgent()
        self.portfolio_optimizer = PortfolioOptimizerAgent()

    async def _run_agents(self, market_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Execute all agents concurrently and collect their raw output dicts."""
        return await asyncio.gather(
            self.market_analyst(market_data),
            self.risk_manager(market_data),
            self.portfolio_optimizer(market_data),
        )

    def _build_consensus(self, agent_outputs: List[Dict[str, Any]], market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Merge agent outputs into a single decision dictionary.

        The resulting mapping contains the keys expected by ``LLMDecision``:
        ``market_analysis``, ``recommended_actions`` and ``risk_assessment``.
        ``recommended_actions`` is a list with a single :class:`TradeActionProposal`
       ‑compatible dict – callers can wrap it with the Pydantic model if desired.
        """
        # Extract decisions & confidences.
        decisions = [(out["decision"], out.get("confidence", 0.0)) for out in agent_outputs]
        final_decision, confidence = _majority_vote(decisions)

        # Compose a minimal but structured payload.
        result: Dict[str, Any] = {
            "market_analysis": f"Market analyst suggests: {decisions[0][0]}",
            "recommended_actions": [
                {
                    "action_type": final_decision,
                    "candidate_id": None,
                    "symbol": market_data.get("symbol"),
                    "strategy_type": None,
                    "confidence_score": confidence,
                    "trade_rationale": "Aggregated multi‑agent decision",
                    "proposed_contracts": 1,
                }
            ],
            "risk_assessment": f"Risk manager status: {decisions[1][0]}",
        }
        return result

    async def make_decision(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Public entry point – runs agents and returns the consensus payload.

        ``market_data`` should contain any fields required by the individual agents.
        The method is deliberately async so it can be awaited directly from the
        FastAPI route or the existing ``LLMDecisionEngine.decide`` implementation.
        """
        agent_outputs = await self._run_agents(market_data)
        return self._build_consensus(agent_outputs, market_data)

# End of file
