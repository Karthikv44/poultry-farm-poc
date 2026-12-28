from typing import Literal
from pydantic import BaseModel, Field


Sign = Literal[
    "drooping_wing",
    "hunched_posture",
    "closed_or_swollen_eye",
    "swollen_face",
    "discolored_comb_or_wattle",
    "twisted_neck",
    "ruffled_feathers",
]

Status = Literal["healthy", "review", "urgent", "cant_tell"]
Confidence = Literal["low", "medium", "high"]


class BirdResult(BaseModel):
    box_2d: list[int] = Field(
        description="[ymin, xmin, ymax, xmax] scaled 0–1000",
        min_length=4,
        max_length=4,
    )
    signs: list[Sign]
    note: str = Field(description="Short plain-language note about this bird, under 30 words")
    confidence: Confidence


class ScreenResult(BaseModel):
    image_quality: Literal["good", "poor"]
    birds_visible: int = Field(ge=0)
    status: Status
    summary: str = Field(description="Short plain-language summary, under 30 words")
    flagged_birds: list[BirdResult]
    retake_tip: str = Field(description="Tip for a better photo, or empty string")


class ScanRow(BaseModel):
    id: int
    at: str
    cage: str
    status: Status
    result: ScreenResult
    verdict: str | None


class DashboardTotals(BaseModel):
    total: int
    urgent: int
    review: int
    cant_tell: int
    healthy: int
    correct: int
    wrong: int
