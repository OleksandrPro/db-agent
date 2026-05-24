# DB-Agent: Agent-Oriented Database Schema Evolution Framework

An AI-driven agent designed to autonomously manage, generate, and safely test database migrations using LangGraph and Large Language Models (Google Gemini). 

**Academic Context:**
This project is being developed as part of a university diploma thesis focused on **Agent-Oriented Automation of Database Schema Evolution in Complex Information Systems**.

The research investigates:

* autonomous database migration generation,
* agent orchestration strategies,
* tool granularity,
* planning-based migration synthesis,
* controllability of autonomous agents via guardrails,
* and safety mechanisms for production database evolution.

# Current Architecture

The project has evolved from a deterministic migration pipeline into a multi-architecture experimental platform for evaluating different Agentic AI orchestration strategies.

The framework evaluates two primary architectural dimensions:

* **Micro-Tools vs Macro-Tools**

  * **Micro-Tools** expose fine-grained atomic operations (e.g. schema extraction, SQL generation, sandbox testing).
  * **Macro-Tools** expose higher-level composite operations that internally encapsulate multiple migration steps.

* **Guarded vs Unguarded Agents**

  * **Guarded** architectures use explicit orchestration constraints, structured tool instructions, and behavioral guardrails.
  * **Unguarded** architectures minimize orchestration constraints to study autonomous agent behavior under reduced control.

The framework currently contains **5 distinct architectures**:

| Architecture                             | Description                                                                                     |
| ---------------------------------------- | ----------------------------------------------------------------------------------------------- |
| **Agentic Workflow**                     | Deterministic LangGraph workflow with fixed execution paths and explicit node transitions.      |
| **ReAct Agent (Micro-Tools, Guarded)**   | Autonomous ReAct agent using fine-grained tools with explicit orchestration guardrails.         |
| **ReAct Agent (Macro-Tools, Guarded)**   | Autonomous ReAct agent using high-level composite tools with explicit orchestration guardrails. |
| **ReAct Agent (Micro-Tools, Unguarded)** | Autonomous ReAct agent using fine-grained tools with minimal orchestration constraints.         |
| **ReAct Agent (Macro-Tools, Unguarded)** | Autonomous ReAct agent using high-level composite tools with minimal orchestration constraints. |

---

# Core System Capabilities

All architectures share the same semantic migration infrastructure:

1. **Intent Classification**

   * Determines whether the user request represents a valid database migration task.

2. **Schema Introspection**

   * Extracts the current Production Database schema using SQLAlchemy.

3. **SQL Migration Generation**

   * Generates context-aware SQL migrations using Gemini models.

4. **Sandbox Validation**

   * Clones the production schema into an isolated sandbox database and executes the generated migration safely.

5. **Self-Healing Retry Loop**

   * Failed migrations are automatically regenerated using database error logs as feedback.

6. **LLM Critic Layer**

   * A secondary LLM validates:

     * migration correctness,
     * intent alignment,
     * and structural safety.

7. **Human-in-the-Loop (HITL)**

   * Human approval checkpoint before Production deployment.

8. **Production Deployment**

   * Applies validated migrations to the Production Database.


# Research Focus

The project experimentally evaluates:

* deterministic workflows vs autonomous agents,
* micro-tools vs macro-tools,
* guarded vs unguarded orchestration,
* soft vs hard behavioral constraints,
* and the impact of planning on autonomous schema evolution.

The primary goal is not merely SQL generation, but the study of:

* controllability,
* interpretability,
* and governance of autonomous engineering agents.

---

## Setup for Local Development

1. **Clone the repository**
   ```
   git clone https://github.com/OleksandrPro/db-agent.git
   ```
   ```
   cd db-agent
   ```

2. **Configure Environment Variables**
    Create a `.env` file (you can look at example `.env.example`):

    ```
    # --- APP CONFIG ---
    ENVIRONMENT=TEST
    MAX_ITERATIONS=3

    # --- PROD DB CREDENTIALS ---
    DB_PROD__USER=postgres
    DB_PROD__PASSWORD=mysecretpassword
    DB_PROD__NAME=prod_db
    DB_PROD__PORT=5432
    DB_PROD__HOST=localhost
    EXTERNAL_PROD_PORT=5440

    # --- TEST DB (SANDBOX) CREDENTIALS ---
    DB_TEST__USER=user
    DB_TEST__PASSWORD=pass
    DB_TEST__NAME=sandbox_db
    DB_TEST__PORT=5432
    DB_TEST__HOST=localhost
    EXTERNAL_TEST_PORT=5441

    # --- AI AGENT (GEMINI) ---
    GOOGLE_API_KEY=your_api_key_here
    MODELS__GENERATOR=gemini-2.5-flash
    MODELS__CRITIC=gemini-2.5-flash
    ```

3. **Build the Docker Containers**
    The project is fully containerized. The agent service uses uv internally to manage dependencies and virtual environments.
    ```
    docker compose build
    ```
## Running the Agent

1. **Seed the Databases**

    Before running the agent, populate the Production and Test databases with the initial tables (users, orders, etc.):

    ```
    docker compose run --rm agent python src/scripts/seed_db.py
    ```

2. **Run the Agent Pipeline**
    Start the interactive agent script:

    ```
    docker compose run --rm agent
    ```

    Note: In the current stub version, the agent will ask for your prompt in the terminal and execute the pipeline.


# Roadmap

## Planned Features

### Migration Planning Layer

Introduce a semantic Migration Planner that converts raw user intent into structured migration plans before SQL synthesis.

Example:

```json
{
  "goal": "support multiple delivery addresses",
  "operations": [
    {
      "type": "create_entity",
      "entity": "DeliveryAddress"
    },
    {
      "type": "create_relation",
      "source": "Customer",
      "target": "DeliveryAddress",
      "cardinality": "one-to-many"
    }
  ]
}
```

The planner will enable:

* explainable migration reasoning,
* explicit operation planning,
* improved controllability,
* and deeper analysis of autonomous agent behavior.

### Hard Runtime Guardrails

Introduce architecture-level execution restrictions beyond prompt-based constraints.


### Full System Evolution

Long-term vision:
extending autonomous evolution beyond databases toward coordinated backend/frontend/application-level modifications.
