from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from data.seed import state
import agents.game_loop as game_loop_agent
import agents.scoring as scoring_agent

router = APIRouter(prefix="/game", tags=["game-loop"])


def _ts() -> str:
    return datetime.utcnow().isoformat() + "Z"


class LoopRequest(BaseModel):
    rounds: int
    speed: str


@router.post("/loop/run")
async def run_game_loop(body: LoopRequest):
    if body.rounds < 1 or body.rounds > 20:
        raise HTTPException(status_code=400, detail="rounds must be between 1 and 20")
    if body.speed not in ("fast", "slow"):
        raise HTTPException(status_code=400, detail="speed must be 'fast' or 'slow'")
    if state.acquirer is None or state.network is None or state.issuer is None:
        raise HTTPException(status_code=503, detail="Game state not seeded — call /game/start first")

    result = await game_loop_agent.run_loop(body.rounds, body.speed, state)

    return {
        **result,
        "score": result.get("final_score", state.score),
        "rank": result.get("final_rank", scoring_agent.get_rank(state.score)),
        "message": f"Loop complete: {body.rounds} round(s) simulated",
        "timestamp": _ts(),
    }
