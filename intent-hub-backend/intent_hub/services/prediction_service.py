"""Return every Agent that reaches its routing threshold."""

import math

from intent_hub.config import Config
from intent_hub.services.fallback_service import FallbackService
from intent_hub.utils.logger import logger


def _route_score(score: float) -> float | None:
    """Allow cosine roundoff only at the upper bound of the response contract."""
    if not math.isfinite(score) or score > 1.0 + 1e-5:
        logger.warning("Skipping invalid semantic score")
        return None
    # Negative cosine similarities are valid but cannot meet a routing threshold.
    if score < 0:
        return None
    return min(score, 1.0)


class PredictionService:
    def __init__(self, component_manager):
        self.components = component_manager

    def route(self, query: str) -> dict:
        vector = self.components.encoder.encode_single(query)
        agents = {agent.id: agent for agent in self.components.agent_store.active()}
        result_limit = max(1, len(agents))
        excluded = set()
        for result in self.components.qdrant_client.search_negative_samples(
            vector, top_k=result_limit
        ):
            agent_id = result["payload"].get("route_id")
            agent = agents.get(agent_id)
            threshold = agent.negative_threshold if agent else Config.NEGATIVE_THRESHOLD
            if result["score"] >= threshold:
                excluded.add(agent_id)

        matches_by_agent = {}
        for result in self.components.qdrant_client.search(vector, top_k=result_limit):
            agent_id = result["payload"].get("route_id")
            if agent_id in excluded:
                continue
            agent = agents.get(agent_id)
            if agent is None:
                continue
            raw_score = float(result["score"])
            output_score = _route_score(raw_score)
            if output_score is None or raw_score < agent.score_threshold:
                continue
            # Keep the raw value for deduplication and ranking even when outputs tie.
            current = matches_by_agent.get(agent_id)
            if current is None or raw_score > current[0]:
                matches_by_agent[agent_id] = (
                    raw_score, {"agent": agent.details, "score": output_score}
                )

        ranked = sorted(matches_by_agent.values(), key=lambda item: item[0], reverse=True)
        matches = [candidate for _, candidate in ranked]
        if matches:
            return {
                "matched": True,
                "agents": matches,
                "text": None,
                "match_source": "semantic",
                "fallback_status": None,
            }

        return FallbackService(self.components).predict(query, vector, excluded)
