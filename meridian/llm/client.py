import logging
from typing import List, Optional
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from meridian.config import settings
from meridian.github.models import EngineeringEvent
from meridian.llm.prompts import PR_ANALYSIS_SYSTEM_PROMPT, build_pr_analysis_prompt

logger = logging.getLogger("meridian.llm.client")


class LLMRiskAssessmentSchema(BaseModel):
    severity_candidate: str = Field(description="Severity candidate: LOW, MEDIUM, or HIGH")
    summary: str = Field(description="Concise human-readable summary of the PR change")
    reason: str = Field(description="Engineering reason why this change matters or poses risk")
    affected_areas: List[str] = Field(default_factory=list, description="List of components or domains affected")
    recommended_action: str = Field(description="Short actionable recommendation for developers")
    confidence: float = Field(default=0.9, description="Confidence score between 0.0 and 1.0")
    signals: List[str] = Field(default_factory=list, description="Important semantic risk signals identified")


class GeminiLLMClient:
    """Client for Google Gemini LLM API."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = settings.gemini_api_key if api_key is None else api_key
        self.model = model or settings.llm_model
        self._client: Optional[genai.Client] = None

        if self.api_key:
            try:
                self._client = genai.Client(api_key=self.api_key)
            except Exception as e:
                logger.warning(f"Failed to initialize Gemini Client: {e}")

    def is_available(self) -> bool:
        return self._client is not None and bool(self.api_key)

    def analyze_pr(self, event: EngineeringEvent) -> Optional[LLMRiskAssessmentSchema]:
        """Analyze PR using Gemini structured JSON generation.

        Returns LLMRiskAssessmentSchema on success, or None on failure/unavailability.
        """
        if not self.is_available():
            logger.info("Gemini LLM client unavailable (no GEMINI_API_KEY). Using fallback.")
            return None

        file_summaries = []
        if event.file_changes:
            for f in event.file_changes:
                status_str = f"[{f.status}]" if f.status else ""
                file_summaries.append(f"{f.filename} {status_str} (+{f.additions}/-{f.deletions})")
        else:
            file_summaries = event.changed_files

        user_prompt = build_pr_analysis_prompt(event, file_summaries)

        try:
            config = types.GenerateContentConfig(
                system_instruction=PR_ANALYSIS_SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=LLMRiskAssessmentSchema,
                temperature=0.2,
            )

            response = self._client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=config,
            )

            if response and response.text:
                assessment = LLMRiskAssessmentSchema.model_validate_json(response.text)
                # Normalize severity_candidate
                if assessment.severity_candidate not in ("LOW", "MEDIUM", "HIGH"):
                    assessment.severity_candidate = "MEDIUM"
                logger.info(
                    f"Gemini Analysis Success for {event.key}: candidate={assessment.severity_candidate} "
                    f"confidence={assessment.confidence}"
                )
                return assessment
            else:
                logger.warning(f"Gemini API returned empty response for {event.key}")
                return None
        except Exception as e:
            logger.error(f"Gemini LLM analysis failed for {event.key}: {e}")
            return None
