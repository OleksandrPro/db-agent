from functools import partial 
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from architectures.react_agents.shared.states import AgentState
from architectures.react_agents.shared.status import NodeStatus, GraphNode
from architectures.react_agents.shared.nodes import (
    classify_node,
    human_review_node
)
from .nodes import (
    agent_node,
    execute_tools_node,
)
from core.llm import (
    get_classifier_llm, 
    get_sql_generation_llm, 
    get_critic_llm
)
from architectures.react_agents.shared.llm import get_agent_llm
from architectures.react_agents.unguarded.shared.tools import (
    make_sql_generation_tool,
    make_critic_tool,
    execute_production_deployment
)
from .tools import (
    ToolName,
    get_production_schema,
    reset_and_prepare_sandbox,
    execute_sandbox_sql,
    get_sandbox_schema,
)
from config import settings
from utils.logging import setup_logger

logger = setup_logger(__name__)

classifier_impl = get_classifier_llm()
orchestrator_impl = get_agent_llm()
generator_impl = get_sql_generation_llm()
critic_impl = get_critic_llm()

generate_sql_tool = make_sql_generation_tool(generator_impl)
critic_tool = make_critic_tool(critic_impl)

tools_list = [
    get_production_schema, 
    generate_sql_tool, 
    reset_and_prepare_sandbox,
    execute_sandbox_sql,
    get_sandbox_schema, 
    critic_tool,
    execute_production_deployment
]

tools_map = {
    ToolName.GET_PROD_SCHEMA: get_production_schema,
    ToolName.GENERATE_SQL: generate_sql_tool,
    ToolName.RESET_SANDBOX: reset_and_prepare_sandbox,
    ToolName.EXEC_SANDBOX: execute_sandbox_sql,
    ToolName.GET_SANDBOX_SCHEMA: get_sandbox_schema,
    ToolName.ASK_CRITIC: critic_tool,
    ToolName.DEPLOY: execute_production_deployment
}

bound_classify_node = partial(classify_node, classifier=classifier_impl)
bound_agent_node = partial(agent_node, llm=orchestrator_impl, tools=tools_list)
bound_execute_tools_node = partial(execute_tools_node, tools_map=tools_map)

workflow = StateGraph(AgentState)

workflow.add_node(GraphNode.CLASSIFY, bound_classify_node)
workflow.add_node(GraphNode.AGENT, bound_agent_node)
workflow.add_node(GraphNode.TOOLS, bound_execute_tools_node)
workflow.add_node(GraphNode.HUMAN_REVIEW, human_review_node)

workflow.add_edge(START, GraphNode.CLASSIFY)

def route_after_classification(state: AgentState):
    return GraphNode.AGENT if state.status == NodeStatus.CLASSIFIER_PROCEED else END

workflow.add_conditional_edges(
    GraphNode.CLASSIFY,
    route_after_classification,
    {
        GraphNode.AGENT: GraphNode.AGENT,
        END: END
    }
)

def route_after_agent(state: AgentState):
    logger.debug("="*40)
    logger.debug(f"[ROUTER DEBUG] Current state status is: '{state.status}' (type: {type(state.status)})")
    logger.debug("="*40)

    last_message = state.messages[-1]
    
    if hasattr(last_message, "tool_calls") and len(last_message.tool_calls) > 0:
        return GraphNode.TOOLS
    
    if state.status in [NodeStatus.DEPLOY_SUCCESS, NodeStatus.DEPLOY_FAILED_FATAL]:
        return END
        
    if state.status == NodeStatus.CRITIC_APPROVED:
        return GraphNode.HUMAN_REVIEW
        
    if state.iterations >= settings.max_iterations:
        logger.warning("Max iterations reached. Forcing Human Review.")
        return GraphNode.HUMAN_REVIEW

    logger.info("Agent stopped autonomously without reaching a designated goal.")
    return END

workflow.add_conditional_edges(
    GraphNode.AGENT,
    route_after_agent, {
        GraphNode.TOOLS: GraphNode.TOOLS,
        GraphNode.HUMAN_REVIEW: GraphNode.HUMAN_REVIEW,
        GraphNode.AGENT: GraphNode.AGENT,
        END: END
    }
)

workflow.add_edge(GraphNode.TOOLS, GraphNode.AGENT)

def route_after_human(state: AgentState):
    if state.status in [NodeStatus.HUMAN_APPROVED, NodeStatus.HUMAN_REJECTED_WITH_FEEDBACK]:
        return GraphNode.AGENT
    return END

workflow.add_conditional_edges(
    GraphNode.HUMAN_REVIEW,
    route_after_human, {
        GraphNode.AGENT: GraphNode.AGENT,
        END: END
    }
)

memory = MemorySaver()
app = workflow.compile(checkpointer=memory)