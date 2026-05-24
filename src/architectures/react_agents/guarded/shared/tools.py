from enum import Enum
from langchain_core.tools import tool
from sqlalchemy.exc import SQLAlchemyError
from utils.db import get_engine, clone_schema, apply_sql_query, fetch_schema_metadata, metadata_to_ddl
from core.sql_generation.protocol import SQLGenerator
from core.evaluation.protocol import SQLReviewer
from architectures.react_agents.shared.responses import ToolResult
from architectures.react_agents.shared.status import ToolOutcome
from config import settings


def make_sql_generation_tool(generator: SQLGenerator):
    @tool
    def generate_sql_migration(user_request: str, database_schema: str, error_log: str = None) -> ToolResult:
        """
        Use this tool to generate the raw SQL migration query based on the user's request.
        
        WHEN TO USE:
        Call this tool after you have successfully retrieved the database schema. 
        You must also call this tool again if your previous SQL failed the sandbox test or was rejected by the Critic.
        
        Args:
            user_request: The original instruction provided by the user.
            database_schema: The current DDL schema obtained from get_database_schema.
            error_log: Provide the error message here if you are retrying a failed query. Leave as None for the first attempt.
            
        Returns:
            A text string containing ONLY the generated raw SQL query.
        """
        sql = generator.generate(
            current_schema=database_schema,
            user_input=user_request,
            error_log=error_log
        )
        return ToolResult(outcome=ToolOutcome.SUCCESS, llm_message=sql, data=sql)
    return generate_sql_migration

def make_critic_tool(critic: SQLReviewer):
    @tool
    def ask_senior_dba_critic(original_schema: str, sandbox_schema: str, proposed_sql: str, user_request: str) -> ToolResult:
        """
        Use this tool to request a mandatory peer review from a Senior Database Administrator (Critic).
        
        WHEN TO USE:
        Call this tool ONLY AFTER the SQL has successfully passed the test_sql_in_sandbox tool.
        The Critic will evaluate the SQL for structural safety (preventing data loss) and intent accuracy.
        
        Args:
            original_schema: The original DB schema before any changes.
            sandbox_schema: The resulting schema returned by the successful sandbox test.
            proposed_sql: The exact SQL query that passed the sandbox test.
            user_request: The original request from the user.
            
        Returns:
            A review text string. 
            If APPROVED, it includes a human-readable summary of the changes. You are now ready to stop and await human approval.
            If REJECTED, it includes detailed feedback. You MUST use generate_sql_migration again to fix the issues mentioned in the feedback.
        """
        review = critic.review(
            user_prompt=user_request, original_schema=original_schema, 
            sandbox_schema=sandbox_schema, generated_sql=proposed_sql
        )
        if review.status == "approved":
            summary = review.summary or review.feedback
            return ToolResult(
                outcome=ToolOutcome.SUCCESS, 
                llm_message=f"APPROVED. Summary: {summary}",
                data=summary
            )
        return ToolResult(outcome=ToolOutcome.ERROR, llm_message=f"REJECTED. Feedback: {review.feedback}")
    return ask_senior_dba_critic

@tool
def execute_production_deployment(sql_query: str) -> ToolResult:
    """
    Use this tool to apply the final, approved SQL migration directly to the production database.
    
    WHEN TO USE:
    Call this tool ONLY AFTER you have received explicit approval from the Human user. 
    Never call this tool autonomously based only on the Critic's approval.
    
    Args:
        sql_query: The strictly tested and approved SQL query.
        
    Returns:
        A text string containing a success or failure message regarding the production deployment.
    """
    engine = get_engine(settings.db_prod.url)
    try:
        apply_sql_query(engine, sql_query)
        return ToolResult(outcome=ToolOutcome.SUCCESS, llm_message="SUCCESS: Migration applied to production.")
    except SQLAlchemyError as e:
        msg = f"DATA_CONFLICT: FAILED during Production deployment. Error: {str(e)}."
        return ToolResult(outcome=ToolOutcome.DATA_CONFLICT, llm_message=msg)
    except Exception as e:
        return ToolResult(outcome=ToolOutcome.FATAL, llm_message=f"FATAL_ERROR: Critical system error: {str(e)}")
    finally:
        engine.dispose()
