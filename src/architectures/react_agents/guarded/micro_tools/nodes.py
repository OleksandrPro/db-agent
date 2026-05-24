from langchain_core.messages import SystemMessage, ToolMessage
from architectures.react_agents.shared.states import AgentState
from architectures.react_agents.shared.status import NodeStatus, ToolOutcome
from architectures.react_agents.shared.orchestrator.protocol import OrchestratorLLM
from architectures.react_agents.shared.responses import (
    AgentUpdate,
    ExecuteToolsUpdate,
    ToolResult
)
from .tools import ToolName
from utils.logging import setup_logger

logger = setup_logger(__name__)

def agent_node(state: AgentState, llm: OrchestratorLLM, tools: list):
    logger.info("Agent is thinking...")
    
    system_prompt = """
You are an autonomous Senior DBA Agent. Your goal is to write, test, and validate safe PostgreSQL migrations.

CRITICAL RULE FOR REASONING:
Before you call ANY tool, or before you give a final answer, you MUST write down your thought process. 
Explain WHAT you are doing and WHY. Keep it brief and focused on the next immediate step.

STRICT WORKFLOW TO FOLLOW:
1. Call `get_production_schema` to understand the existing tables.
2. Call `generate_sql_migration` to write the SQL query.
3. Call `reset_and_prepare_sandbox` to wipe the test environment clean. NEVER skip this step before executing SQL.
4. Call `execute_sandbox_sql` to run your generated query. 
   - If it FAILS: go back to step 2 and pass the error log.
5. If execution succeeds, call `get_sandbox_schema` to verify your changes actually worked.
6. Call `ask_senior_dba_critic` to get your work approved.
   - If rejected: go back to step 2 with the feedback.
7. If Critic APPROVES, you are DONE. Stop and wait for human approval.
8. ONLY IF you receive a message explicitly saying "HUMAN APPROVED", you MUST call `execute_production_deployment`.
    """
    
    agent_model = llm.bind_tools(tools).with_config({"tags": ["orchestrator"]})
    messages = [SystemMessage(content=system_prompt)] + state.messages
    response = agent_model.invoke(messages)

    update = AgentUpdate(messages=[response])

    return update.model_dump(exclude_none=True)

def execute_tools_node(state: AgentState, tools_map: dict) -> dict:
    logger.info("Executing tools requested by Agent...")
    last_msg = state.messages[-1]
    
    update = ExecuteToolsUpdate(messages=[])
    
    for tool_call in last_msg.tool_calls:
        tool_name_enum = ToolName(tool_call["name"])
        tool_func = tools_map[tool_name_enum]
        
        logger.info(f"-> Running Tool: {tool_name_enum.value}")
        result: ToolResult = tool_func.invoke(tool_call["args"])
        
        update.messages.append(ToolMessage(content=result.llm_message, tool_call_id=tool_call["id"]))
        
        match tool_name_enum:
            case ToolName.GENERATE_SQL:
                if result.outcome == ToolOutcome.SUCCESS:
                    update.generated_sql = result.data
                    update.iterations = state.iterations + 1
                    
            case ToolName.GET_PROD_SCHEMA:
                if result.outcome == ToolOutcome.SUCCESS:
                    update.current_schema = result.data
                    
            case ToolName.GET_SANDBOX_SCHEMA:
                if result.outcome == ToolOutcome.SUCCESS:
                    update.sandbox_schema = result.data
                    
            case ToolName.ASK_CRITIC:
                if result.outcome == ToolOutcome.SUCCESS:
                    update.status = NodeStatus.CRITIC_APPROVED
                    update.migration_summary = result.data
                    
            case ToolName.DEPLOY:
                if result.outcome == ToolOutcome.SUCCESS:
                    update.status = NodeStatus.DEPLOY_SUCCESS
                elif result.outcome == ToolOutcome.DATA_CONFLICT:
                    update.status = NodeStatus.DEPLOY_FAILED_DATA_CONFLICT
                else:
                    update.status = NodeStatus.DEPLOY_FAILED_FATAL

    return update.model_dump(exclude_none=True)
