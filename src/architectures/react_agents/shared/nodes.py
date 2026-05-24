from langchain_core.messages import HumanMessage
from langgraph.types import interrupt
from config import settings
from architectures.react_agents.shared.states import AgentState
from architectures.react_agents.shared.status import NodeStatus
from core.classifier.protocol import PromptClassifier
from architectures.react_agents.shared.responses import (
    ClassificationUpdate,
    HumanReviewUpdate,
    HumanInterruptResponse,
    HumanReviewPayload,
)
from utils.logging import setup_logger

logger = setup_logger(__name__)

def classify_node(state: AgentState, classifier: PromptClassifier):
    logger.info("Classifying user request...")
    result = classifier.classify(state.user_input)
    
    new_status = NodeStatus.CLASSIFIER_PROCEED if result.status == "proceed" else NodeStatus.CLASSIFIER_OFF_TOPIC
    messages = [HumanMessage(content=state.user_input)] if new_status == NodeStatus.CLASSIFIER_PROCEED else []

    update = ClassificationUpdate(
        status=new_status,
        classification_reasoning=result.reasoning,
        classification_message=result.message,
        messages=messages
    )

    return update.model_dump(exclude_none=True)

def human_review_node(state: AgentState):
    logger.info("Preparing payload for Human Review...")
    payload = HumanReviewPayload(
        sql=state.generated_sql or "",
        original_schema=state.current_schema or "",
        sandbox_schema=state.sandbox_schema or "",
        migration_summary=state.migration_summary,
        iterations_spent=state.iterations,
        is_stalemate=state.iterations >= settings.max_iterations
    )

    raw_answer = interrupt(payload.model_dump())
    answer = HumanInterruptResponse(**raw_answer)
    
    if answer.action == "approve":
        msg = HumanMessage(content="HUMAN APPROVED. You must now use the execute_production_deployment tool.")
        update = HumanReviewUpdate(
            status=NodeStatus.HUMAN_APPROVED, 
            messages=[msg]
        )
    elif answer.action == "reject":
        feedback_msg = f"HUMAN REVIEW FAILED: {answer.feedback}"
        update = HumanReviewUpdate(
            status=NodeStatus.HUMAN_REJECTED_WITH_FEEDBACK, 
            messages=[HumanMessage(content=feedback_msg)], 
            error_log=feedback_msg, 
            iterations=max(0, state.iterations - 1)
        )
    else:
        update = HumanReviewUpdate(status=NodeStatus.HUMAN_ABORT)

    return update.model_dump(exclude_none=True)