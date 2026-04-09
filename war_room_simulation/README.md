# PurpleMerit War Room Simulation

This project implements a multi-agent system simulating a cross-functional "war room" during a product launch. The system analyzes a mock dashboard that includes product metrics and user feedback to formulate a launch decision (Proceed / Pause / Roll Back) along with an action plan.

## Architecture

The system utilizes an orchestrator and four specialized agents to drive decision-making:
- **Data Analyst Agent**: Analyzes quantitative metrics (DAU, API latency, crash rates, conversion) over a 14-day launch window.
- **Marketing/Comms Agent**: Analyzes user feedback sentiment and highlights key themes around the customer experience.
- **Product Manager (PM) Agent**: Reviews data and comms reports to frame a go/no-go assessment and determine user impact.
- **Risk/Critic Agent**: Reviews the PM's preliminary assessment and aggressively highlights edge-case threats or ignored risks.
- **Orchestrator**: Manages the workflows, aggregates all reports, and synthesizes the final structured JSON decision containing the decision, rationale, risk register, action plan, communication plan, and confidence score.

The agents interact with the environment via programmatic tool-calling.

## Pre-requisites

- Python 3.8+
- An OpenAI API Key

## Setup & Running the Simulation

1. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Export your OpenAI API key in your terminal:
   ```bash
   export OPENAI_API_KEY="your_api_key_here"
   ```

3. Run the simulation:
   ```bash
   python src/main.py
   ```

## Output

The trace logs of the agents invoking tools, passing context, and creating incremental analysis will be printed to your console. 
At the end of the simulation, the orchestrator outputs a structured JSON to the console and saves it to `final_decision.json` in the root directory.

## Mock Dashboard Data

Input data representing the scenario is pre-loaded in the `/data` folder:
- `release_notes.txt`: Information about the "One-Click Checkout V2" feature change and known risks.
- `metrics.json`: Time-series data for 14 days representing DAU, crash rates, payment successes, API latencies, etc.
- `feedback.json`: 25 representative user feedback entries showing a variety of sentiments from early-access users.
