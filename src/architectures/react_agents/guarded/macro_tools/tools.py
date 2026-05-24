from enum import Enum
from langchain_core.tools import tool
from sqlalchemy.exc import SQLAlchemyError
from utils.db import get_engine, clone_schema, apply_sql_query, fetch_schema_metadata, metadata_to_ddl
from core.sql_generation.protocol import SQLGenerator
from core.evaluation.protocol import SQLReviewer
from architectures.react_agents.shared.responses import ToolResult
from architectures.react_agents.shared.status import ToolOutcome
from config import settings


@tool
def get_database_schema() -> ToolResult:
    """
    Use this tool FIRST to retrieve the current DDL schema of the production PostgreSQL database.
    
    WHEN TO USE:
    Always call this tool at the very beginning of the process before attempting to generate any SQL.
    You must know the exact table structures, column names, and constraints to fulfill the user's request.
    
    Returns:
        A text string containing the complete SQL DDL representation of the current database schema.
    """
    engine = get_engine(settings.db_prod.url)
    try:
        metadata = fetch_schema_metadata(engine)
        schema = metadata_to_ddl(engine, metadata)
        return ToolResult(outcome=ToolOutcome.SUCCESS, llm_message=schema, data=schema)
    except Exception as e:
        return ToolResult(outcome=ToolOutcome.FATAL, llm_message=f"Error extracting schema: {e}")
    finally:
        engine.dispose()

@tool
def test_sql_in_sandbox(sql_query: str) -> ToolResult:
    """
    Use this tool to safely execute and validate your generated SQL migration query in an isolated sandbox environment.
    
    WHEN TO USE:
    Call this tool IMMEDIATELY after generating an SQL query. NEVER skip this step. 
    Do not ask the Critic for review until this tool returns a SUCCESS message.
    
    Args:
        sql_query: The raw SQL string you want to test.
        
    Returns:
        If successful, returns a string starting with 'SUCCESS' followed by the new database schema.
        If it fails, returns a string starting with 'ERROR' followed by detailed PostgreSQL error logs. 
        If you receive an ERROR, you MUST use generate_sql_migration again and pass this error log.
    """
    prod_engine = get_engine(settings.db_prod.url)
    test_engine = get_engine(settings.db_test.url)
    try:
        clone_schema(prod_engine, test_engine)
        apply_sql_query(test_engine, sql_query)
        metadata = fetch_schema_metadata(test_engine)
        schema = metadata_to_ddl(test_engine, metadata)
        
        return ToolResult(
            outcome=ToolOutcome.SUCCESS, 
            llm_message=f"SUCCESS. Resulting Schema:\n{schema}", 
            data=schema
        )
    except SQLAlchemyError as e:
        return ToolResult(outcome=ToolOutcome.ERROR, llm_message=f"ERROR: {str(e)}")
    finally:
        prod_engine.dispose()
        test_engine.dispose()

class ToolName(str, Enum):
    GET_SCHEMA = "get_database_schema"
    GENERATE_SQL = "generate_sql_migration"
    TEST_SQL = "test_sql_in_sandbox"
    ASK_CRITIC = "ask_senior_dba_critic"
    DEPLOY = "execute_production_deployment"