# AI Trading Bot Pipeline

This project is a multi-agent AI trading pipeline that assists with investment decisions.

## Refactored Architecture

The project has been refactored to use a more robust and modular architecture. Key features include:

- **Unified CLI (`run.py`):** A central entry point to run the pipeline with various options.
- **Results Collector:** A central class that gathers and stores results from each agent.
- **Standardized Agents:** All agents inherit from a `BaseAgent` class for consistency.
- **Comparison Module:** A script to compare the results of different pipeline runs.
- **Structured Logging:** Replaced `print` statements with a proper logging setup.

## How to Run the Pipeline

1.  **Install Dependencies:**

    ```bash
    pip install -r requirements.txt
    ```

2.  **Run the Pipeline:**

    Use the `run.py` script to execute the pipeline. You must provide a user query.

    ```bash
    python run.py "<your investment query>"
    ```

    **Optional Arguments:**

    - `--run-name <name>`: Assign a name to the run (e.g., `my_test_run`).
    - `--skip-agents <agent_name>`: Skip specific agents (e.g., `sentiment`).
    - `--output-formats <format>`: Specify output formats (`json`, `md`).

    **Example:**

    ```bash
    python run.py "I want to invest $10,000 in renewable energy with a medium risk tolerance." --run-name "renewable_investment" --output-formats json md
    ```

3.  **Compare Runs:**

    Use the `compare_runs.py` script to compare the JSON reports from two or more runs.

    ```bash
    python compare_runs.py reports/run1.json reports/run2.json
    ```

## Project Structure

```
.env
README.md
requirements.txt
run.py
compare_runs.py
test_db_connection.py
src
├── orchestrator.py (legacy)
├── agents
│   ├── base_agent.py
│   └── ... (agent folders)
├── database
│   └── database_manager.py
└── utils
    ├── config.py
    └── result_collector.py
reports
└── ... (output reports)
tests
└── ... (pytest tests)
```