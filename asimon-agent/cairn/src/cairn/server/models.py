from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

OodaPhase = Literal["observe", "orient", "decide", "act", "reflect"]


class Settings(BaseModel):
    intent_timeout: int = Field(ge=5)
    reason_timeout: int = Field(ge=5)


class Fact(BaseModel):
    id: str
    description: str
    ooda_phase: OodaPhase | None = None
    ooda_cycle: int | None = Field(default=None, ge=1)


class Intent(BaseModel):
    id: str
    from_: list[str] = Field(alias="from")
    to: str | None = None
    description: str
    creator: str
    worker: str | None = None
    ooda_phase: OodaPhase | None = None
    ooda_cycle: int | None = Field(default=None, ge=1)
    last_heartbeat_at: str | None = None
    created_at: str
    concluded_at: str | None = None

    model_config = {"populate_by_name": True}


class Hint(BaseModel):
    id: str
    content: str
    creator: str
    created_at: str


class ProjectReason(BaseModel):
    worker: str
    trigger: str
    started_at: str
    last_heartbeat_at: str


class ProjectMeta(BaseModel):
    id: str
    title: str
    status: Literal["active", "stopped", "completed"]
    created_at: str
    reason: ProjectReason | None = None


class ProjectSummary(ProjectMeta):
    fact_count: int
    intent_count: int
    working_intent_count: int
    unclaimed_intent_count: int
    hint_count: int


class ProjectDetail(BaseModel):
    project: ProjectMeta
    facts: list[Fact]
    intents: list[Intent]
    hints: list[Hint]


class CreateHintInline(BaseModel):
    content: str
    creator: str

    @field_validator("content", "creator")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class CreateProjectRequest(BaseModel):
    title: str
    origin: str
    goal: str
    hints: list[CreateHintInline] | None = None

    @field_validator("title", "origin", "goal")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class CreateHintRequest(BaseModel):
    content: str
    creator: str

    @field_validator("content", "creator")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class CreateIntentRequest(BaseModel):
    from_: list[str] = Field(alias="from", min_length=1)
    description: str
    creator: str
    worker: str | None = None
    ooda_phase: OodaPhase | None = None
    ooda_cycle: int | None = Field(default=None, ge=1)

    model_config = {"populate_by_name": True}

    @field_validator("description", "creator", "worker")
    @classmethod
    def validate_non_empty_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text

    @field_validator("from_")
    @classmethod
    def validate_fact_ids(cls, value: list[str]) -> list[str]:
        cleaned = []
        for item in value:
            text = item.strip()
            if not text:
                raise ValueError("fact ids must not be empty")
            cleaned.append(text)
        return cleaned


class HeartbeatRequest(BaseModel):
    worker: str

    @field_validator("worker")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class ReasonClaimRequest(BaseModel):
    worker: str
    trigger: str

    @field_validator("worker", "trigger")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class ConcludeRequest(BaseModel):
    worker: str
    description: str
    ooda_phase: OodaPhase | None = None
    ooda_cycle: int | None = Field(default=None, ge=1)

    @field_validator("worker", "description")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class CompleteRequest(BaseModel):
    from_: list[str] = Field(alias="from", min_length=1)
    description: str
    worker: str
    ooda_phase: OodaPhase | None = None
    ooda_cycle: int | None = Field(default=None, ge=1)

    model_config = {"populate_by_name": True}

    @field_validator("description", "worker")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text

    @field_validator("from_")
    @classmethod
    def validate_fact_ids(cls, value: list[str]) -> list[str]:
        cleaned = []
        for item in value:
            text = item.strip()
            if not text:
                raise ValueError("fact ids must not be empty")
            cleaned.append(text)
        return cleaned


class ConcludeResponse(BaseModel):
    fact: Fact
    intent: Intent


class UpdateProjectStatusRequest(BaseModel):
    status: Literal["active", "stopped"]


class UpdateProjectTitleRequest(BaseModel):
    title: str

    @field_validator("title")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class ReopenRequest(BaseModel):
    description: str
    creator: str

    @field_validator("description", "creator")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class ReopenResponse(BaseModel):
    project: ProjectMeta
    fact: Fact
    intent: Intent


class ChallengeBudgetModel(BaseModel):
    max_rounds: int = Field(default=8, gt=0)
    max_tool_calls: int = Field(default=40, gt=0)
    max_seconds: int = Field(default=120, gt=0)


class ChallengeRun(BaseModel):
    id: str
    project_id: str
    target_url: str
    goal: str
    flag_pattern: str
    allowed_hosts: list[str]
    budget: ChallengeBudgetModel
    status: Literal["active", "completed", "failed"]
    created_at: str
    completed_at: str | None = None


class CreateChallengeRunRequest(BaseModel):
    target_url: str
    goal: str
    flag_pattern: str = r"FLAG\{[^}\s]{1,256}\}|flag\{[^}\s]{1,256}\}"
    allowed_hosts: list[str] | None = None
    budget: ChallengeBudgetModel = Field(default_factory=ChallengeBudgetModel)

    @field_validator("target_url", "goal", "flag_pattern")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text

    @field_validator("allowed_hosts")
    @classmethod
    def validate_allowed_hosts(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = []
        for item in value:
            text = item.strip().lower()
            if not text:
                raise ValueError("allowed hosts must not be empty")
            if text not in cleaned:
                cleaned.append(text)
        return cleaned


class RunChallengeRequest(BaseModel):
    strategy: Literal["simple", "xbow-005"] = "simple"


class ToolCall(BaseModel):
    id: str
    project_id: str
    challenge_id: str
    intent_id: str | None = None
    phase: Literal["observe", "orient", "decide", "act", "reflect"]
    tool_name: str
    target: str
    allowed: bool
    status: Literal["planned", "blocked", "success", "failed"]
    summary: str
    created_at: str


class CreateToolCallRequest(BaseModel):
    intent_id: str | None = None
    phase: Literal["observe", "orient", "decide", "act", "reflect"]
    tool_name: str
    target: str
    status: Literal["planned", "blocked", "success", "failed"]
    summary: str

    @field_validator("intent_id", "tool_name", "target", "summary")
    @classmethod
    def validate_non_empty_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class FlagResult(BaseModel):
    id: str
    project_id: str
    challenge_id: str
    accepted: bool
    flag: str | None = None
    pattern: str
    source: str | None = None
    evidence_excerpt: str | None = None
    start_offset: int | None = None
    end_offset: int | None = None
    created_at: str


class CreateFlagResultRequest(BaseModel):
    content: str
    source: str | None = None
    pattern: str | None = None

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if value == "":
            raise ValueError("content must not be empty")
        return value

    @field_validator("source", "pattern")
    @classmethod
    def validate_optional_non_empty_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        if not text:
            raise ValueError("must not be empty")
        return text


class ChallengeRunDetail(BaseModel):
    challenge: ChallengeRun
    tool_calls: list[ToolCall]
    flag_results: list[FlagResult]
