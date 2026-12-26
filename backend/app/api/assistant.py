from __future__ import annotations

import uuid
from collections import OrderedDict
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import check_database_connection, get_analytics_source, get_db
from app.schemas.assistant import (
    AssistantStatusResponse,
    ChatRequest,
    ChatResponse,
    FeedbackRequest,
    FeedbackResponse,
    SuggestionItem,
)
from app.services.ai_orchestrator import plan_user_query
from app.services.ai_providers import OpenAICompatibleProvider
from app.services.ai_tools import execute_allowlisted_tool, list_registered_tools
from app.services.answer_generator import generate_grounded_answer

router = APIRouter(prefix="/assistant", tags=["assistant"])

# Bounded non-PII conversation metadata store & feedback log
MAX_CONVERSATIONS = 200
_CONVERSATION_STATE: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_FEEDBACK_LOG: List[Dict[str, Any]] = []

SUGGESTED_QUESTIONS: List[SuggestionItem] = [
    SuggestionItem(category="Unit Economics", question="Why is Hyderabad losing money at night?"),
    SuggestionItem(category="Unit Economics", question="Compare night and day profitability."),
    SuggestionItem(category="Experimentation", question="Is free delivery generating profitable growth?"),
    SuggestionItem(category="Experimentation", question="Show the weekly novelty effect."),
    SuggestionItem(category="Customer Intelligence", question="Do night customers also purchase during the day?"),
    SuggestionItem(category="City Performance", question="Which city has the highest night demand?"),
    SuggestionItem(category="Forecasting", question="What does the four-week historical forecast show?"),
    SuggestionItem(category="What-If Scenarios", question="What happens if rider costs increase by 10%?"),
    SuggestionItem(category="Verified SQL", question="Show the SQL behind Question 8."),
    SuggestionItem(category="Night vs Day", question="Explain why night orders have lower AOV."),
]


def get_ai_provider() -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider()


@router.get("/status", response_model=AssistantStatusResponse)
def assistant_status(provider: OpenAICompatibleProvider = Depends(get_ai_provider)) -> AssistantStatusResponse:
    db_status, _ = check_database_connection()
    return AssistantStatusResponse(
        status="ok",
        analytics_source=get_analytics_source(db_status),
        database=db_status,
        provider_status=provider.get_status().model_dump(),
        available_tools=list_registered_tools(),
    )


@router.get("/suggestions", response_model=List[SuggestionItem])
def assistant_suggestions() -> List[SuggestionItem]:
    return SUGGESTED_QUESTIONS


@router.post("/feedback", response_model=FeedbackResponse)
def assistant_feedback(payload: FeedbackRequest) -> FeedbackResponse:
    if len(_FEEDBACK_LOG) >= 1000:
        _FEEDBACK_LOG.pop(0)
    _FEEDBACK_LOG.append(payload.model_dump())
    return FeedbackResponse(status="recorded", total_feedback_count=len(_FEEDBACK_LOG))


@router.post("/chat", response_model=ChatResponse)
def assistant_chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    provider: OpenAICompatibleProvider = Depends(get_ai_provider),
) -> ChatResponse:
    conv_id = (payload.conversation_id or "").strip() or uuid.uuid4().hex[:16]
    prior = _CONVERSATION_STATE.get(conv_id)

    plan, planner_source = plan_user_query(
        payload.message,
        provider=provider,
        active_filters=payload.active_filters,
        prior_turn=prior,
    )

    tool_results = []
    q_num_used = None
    if plan.intent not in {"unsupported", "clarification_needed"}:
        for tool_name in plan.selected_tools:
            raw_inp = plan.tool_inputs.get(tool_name) or plan.filters
            res = execute_allowlisted_tool(db, tool_name, raw_inp)
            tool_results.append(res)
            if tool_name == "get_business_question":
                q_num_used = res.data.get("question_number")

    generated = generate_grounded_answer(
        question=payload.message,
        plan=plan,
        tool_results=tool_results,
        provider=provider,
    )

    # Save bounded non-PII turn context for follow-ups
    if len(_CONVERSATION_STATE) >= MAX_CONVERSATIONS:
        _CONVERSATION_STATE.popitem(last=False)
    _CONVERSATION_STATE[conv_id] = {
        "last_intent": plan.intent,
        "filters": plan.filters,
        "question_number": q_num_used,
        "planner_source": planner_source,
    }
    _CONVERSATION_STATE.move_to_end(conv_id)

    return ChatResponse(
        conversation_id=conv_id,
        answer=generated["answer"],
        answer_type=generated["answer_type"],
        query_plan=plan,
        evidence=generated["evidence"],
        metrics=generated["metrics"],
        charts=generated["charts"],
        assumptions=generated["assumptions"],
        limitations=generated["limitations"],
        executed_tools=generated["executed_tools"],
        execution_status=generated["execution_status"],
        provider_mode=generated["provider_mode"],
    )
