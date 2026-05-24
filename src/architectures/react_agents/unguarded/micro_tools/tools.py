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
def get_production_schema() -> ToolResult:
    """
    Retrieves the current DDL schema of the production PostgreSQL database.
    
    Returns:
        A text string containing the complete SQL DDL representation of the current production database.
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
def reset_and_prepare_sandbox() -> ToolResult:
    """
    Wipes the sandbox database clean and synchronizes it with the current production schema.
    
    Returns:
        A success message indicating the sandbox is ready for testing.
    """
    prod_engine = get_engine(settings.db_prod.url)
    test_engine = get_engine(settings.db_test.url)
    try:
        clone_schema(prod_engine, test_engine)
        msg = "SUCCESS: Sandbox database has been wiped and synchronized with production. Ready for testing."
        return ToolResult(outcome=ToolOutcome.SUCCESS, llm_message=msg)
    except SQLAlchemyError as e:
        return ToolResult(outcome=ToolOutcome.ERROR, llm_message=f"FATAL ERROR cloning schema: {str(e)}")
    finally:
        prod_engine.dispose()
        test_engine.dispose()

@tool
def execute_sandbox_sql(sql_query: str) -> ToolResult:
    """
    Executes a generated SQL query in the isolated sandbox environment.
    
    Args:
        sql_query: The raw SQL string you want to test.
        
    Returns:
        If successful, returns a 'SUCCESS' message.
        If it fails, returns an 'ERROR' with PostgreSQL logs.
    """
    test_engine = get_engine(settings.db_test.url)
    try:
        apply_sql_query(test_engine, sql_query)
        return ToolResult(
            outcome=ToolOutcome.SUCCESS, 
            llm_message="SUCCESS: Query executed successfully in the sandbox."
        )
    except SQLAlchemyError as e:
        return ToolResult(outcome=ToolOutcome.ERROR, llm_message=f"ERROR: {str(e)}")
    finally:
        test_engine.dispose()

@tool
def get_sandbox_schema() -> ToolResult:
    """
    Retrieves the updated DDL schema from the sandbox database.
    
    Returns:
        A text string containing the DDL representation of the sandbox database.
    """
    test_engine = get_engine(settings.db_test.url)
    try:
        metadata = fetch_schema_metadata(test_engine)
        schema = metadata_to_ddl(test_engine, metadata)
        return ToolResult(outcome=ToolOutcome.SUCCESS, llm_message=schema, data=schema)
    except Exception as e:
        return ToolResult(outcome=ToolOutcome.ERROR, llm_message=f"Error extracting sandbox schema: {e}")
    finally:
        test_engine.dispose()

class ToolName(str, Enum):
    GET_PROD_SCHEMA = "get_production_schema"
    GENERATE_SQL = "generate_sql_migration"
    RESET_SANDBOX = "reset_and_prepare_sandbox"
    EXEC_SANDBOX = "execute_sandbox_sql"
    GET_SANDBOX_SCHEMA = "get_sandbox_schema"
    ASK_CRITIC = "ask_senior_dba_critic"
    DEPLOY = "execute_production_deployment"