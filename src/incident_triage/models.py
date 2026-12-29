"""Pydantic data contracts for incident triage."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Severity(str, Enum):
    SEV1 = "SEV1"
    SEV2 = "SEV2"
    SEV3 = "SEV3"
    SEV4 = "SEV4"


class Impact(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RunbookStatus(str, Enum):
    CURRENT = "current"
    OUTDATED = "outdated"


class Alert(StrictModel):
    id: str = Field(min_length=1)
    service: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    symptoms: List[str] = Field(min_length=1)
    started_at: datetime
    impact: Impact
    metrics: Dict[str, float] = Field(default_factory=dict)

    @field_validator("started_at")
    @classmethod
    def timestamp_must_include_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("started_at must include a timezone")
        return value


class Incident(StrictModel):
    id: str = Field(min_length=1)
    service: str = Field(min_length=1)
    title: str = Field(min_length=1)
    occurred_at: datetime
    severity: Severity
    symptoms: List[str] = Field(min_length=1)
    root_cause: str = Field(min_length=1)
    resolution_steps: List[str] = Field(min_length=1)

    @field_validator("occurred_at")
    @classmethod
    def timestamp_must_include_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")
        return value


class Runbook(StrictModel):
    id: str = Field(min_length=1)
    service: str = Field(min_length=1)
    title: str = Field(min_length=1)
    status: RunbookStatus
    updated_at: datetime
    symptoms: List[str] = Field(min_length=1)
    steps: List[str] = Field(min_length=1)

    @field_validator("updated_at")
    @classmethod
    def timestamp_must_include_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("updated_at must include a timezone")
        return value


class TriageResult(StrictModel):
    severity: Optional[Severity] = None
    suspected_cause: Optional[str] = None
    steps: List[str]
    cited_doc_ids: List[str]
    confidence: float = Field(ge=0.0, le=1.0)
    is_unknown: bool
    unknown_reason: Optional[str] = None

    @model_validator(mode="after")
    def unknown_result_must_explain_abstention(self) -> "TriageResult":
        if self.is_unknown:
            if not self.unknown_reason:
                raise ValueError("unknown results must include an unknown_reason")
        elif self.severity is None or not self.suspected_cause:
            raise ValueError("answered results must include severity and suspected_cause")
        return self


class EvalCase(StrictModel):
    id: str = Field(min_length=1)
    alert: Alert
    expected_severity: Optional[Severity] = None
    expected_root_cause: Optional[str] = None
    relevant_doc_ids: List[str]
    should_warn_doc_ids: List[str] = Field(default_factory=list)
    is_unanswerable: bool
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def labels_must_match_answerability(self) -> "EvalCase":
        if set(self.relevant_doc_ids) & set(self.should_warn_doc_ids):
            raise ValueError("a document cannot be both relevant and warning-only")
        if self.is_unanswerable:
            if self.expected_severity is not None:
                raise ValueError("unanswerable cases must not have expected_severity")
            if self.expected_root_cause is not None:
                raise ValueError("unanswerable cases must not have expected_root_cause")
            if self.relevant_doc_ids:
                raise ValueError("unanswerable cases must not cite relevant documents")
        elif (
            self.expected_severity is None
            or not self.expected_root_cause
            or not self.relevant_doc_ids
        ):
            raise ValueError(
                "answerable cases need severity, root cause, and relevant documents"
            )
        return self
