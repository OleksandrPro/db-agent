from config import settings, EnvironmentType
from architectures.react_agents.shared.orchestrator.protocol import OrchestratorLLM
from architectures.react_agents.shared.orchestrator.providers import MockOrchestratorLLM, get_gemini_orchestrator
from utils.logging import setup_logger


logger = setup_logger(__name__)

def get_agent_llm() -> OrchestratorLLM:
    env = settings.environment
    
    match env:
        case EnvironmentType.DEV:
            logger.info("Environment is DEV. Using MockOrchestratorLLM.")
            return MockOrchestratorLLM()
        case EnvironmentType.TEST:
            logger.info("Environment is TEST. Using Gemini Orchestrator.")
            return get_gemini_orchestrator(
                model_name=settings.models.agent, 
                api_key=settings.google_api_key.get_secret_value()
            )
        case EnvironmentType.PROD:
            logger.info("Environment is PROD. Using Gemini Orchestrator.")
            return get_gemini_orchestrator(
                model_name=settings.models.agent, 
                api_key=settings.google_api_key.get_secret_value()
            )