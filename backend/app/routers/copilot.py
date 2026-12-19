from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services import ai_copilot

router = APIRouter(prefix="/api/copilot", tags=["copilot"])


class CopilotAskRequest(BaseModel):
    mode: Literal["new_project", "debug_error", "replace_part"] = "new_project"
    board_id: str = "esp32_devkit_v1_30p"
    prompt: str = ""
    selected_item_ids: list[int] = Field(default_factory=list)
    candidate_part: str | None = None


@router.get("/status")
def copilot_status():
    return ai_copilot.get_copilot_status()


@router.post("/ask")
async def ask_copilot(payload: CopilotAskRequest, db: Session = Depends(get_db)):
    try:
        return await ai_copilot.run_copilot(
            db=db,
            mode=payload.mode,
            board_id=payload.board_id,
            user_prompt=payload.prompt,
            selected_item_ids=payload.selected_item_ids,
            candidate_part=payload.candidate_part,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
