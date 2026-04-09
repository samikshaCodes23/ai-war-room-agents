import os
import json
import inspect
from typing import List, Dict, Any, Callable

try:
    from openai import OpenAI
except ImportError:
    raise ImportError("Please install openai: pip install openai")

# Setup paths (assuming running from src/ or project root)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')

# ----------------- TOOLS -----------------

def aggregate_metrics(start_day: int, end_day: int) -> str:
    """Aggregates metrics between start_day and end_day (inclusive) from the metrics data.
    
    Args:
        start_day: The start day (e.g. -14)
        end_day: The end day (e.g. 0)
    """
    try:
        with open(os.path.join(DATA_DIR, 'metrics.json'), 'r') as f:
            data = json.load(f)
        filtered = [d for d in data if start_day <= d['day'] <= end_day]
        print(f"[Tool Execution] aggregate_metrics called for days {start_day} to {end_day}. Retrieved {len(filtered)} records.")
        return json.dumps(filtered)
    except Exception as e:
        return f"Error loading metrics: {str(e)}"

def summarize_sentiment() -> str:
    """Summarizes the user feedback by providing raw entries and category counts."""
    try:
        with open(os.path.join(DATA_DIR, 'feedback.json'), 'r') as f:
            data = json.load(f)
        
        pos = sum(1 for d in data if d.get('type') == 'positive')
        neg = sum(1 for d in data if d.get('type') == 'negative')
        neutral = sum(1 for d in data if d.get('type') == 'neutral')
        
        summary = {
            "counts": {"positive": pos, "negative": neg, "neutral": neutral},
            "total": len(data),
            "feedback_sample": data
        }
        print(f"[Tool Execution] summarize_sentiment called. Pos: {pos}, Neg: {neg}, Neutral: {neutral}")
        return json.dumps(summary)
    except Exception as e:
        return f"Error loading feedback: {str(e)}"

def get_release_notes() -> str:
    """Retrieves the current release notes and known risks."""
    try:
        with open(os.path.join(DATA_DIR, 'release_notes.txt'), 'r') as f:
            notes = f.read()
        print(f"[Tool Execution] get_release_notes called.")
        return notes
    except Exception as e:
        return f"Error loading release notes: {str(e)}"

# Register tools mapping for dynamic execution
AVAILABLE_TOOLS: Dict[str, Callable] = {
    "aggregate_metrics": aggregate_metrics,
    "summarize_sentiment": summarize_sentiment,
    "get_release_notes": get_release_notes
}

# OpenAI structured tool definitions
OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "aggregate_metrics",
            "description": "Aggregates numerical metrics data like DAU, conversion, crash rate, latency over a given day range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_day": {"type": "integer", "description": "start day (e.g. -14)"},
                    "end_day": {"type": "integer", "description": "end day (e.g. 0)"}
                },
                "required": ["start_day", "end_day"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "summarize_sentiment",
            "description": "Retrieves and summarizes textual user feedback and sentiment.",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_release_notes",
            "description": "Retrieves feature description, rollout status, and known risks.",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    }
]

# ----------------- AGENT FRAMEWORK -----------------

class Agent:
    def __init__(self, name: str, role_description: str, model: str = "gpt-4o"):
        self.name = name
        self.role_description = role_description
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is missing. Please set it before running.")
        self.client = OpenAI(api_key=api_key)
        self.model = model

    def run(self, task: str, tools_allowed: bool = False) -> str:
        print(f"\n[{self.name}] starting task analysis...")
        messages = [
            {"role": "system", "content": self.role_description},
            {"role": "user", "content": task}
        ]
        
        while True:
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=OPENAI_TOOLS if tools_allowed else None,
                    temperature=0.2
                )
            except Exception as e:
                print(f"[{self.name}] failed to call OpenAI API: {e}")
                return "Error processing request."
            
            message = response.choices[0].message
            
            if message.tool_calls:
                messages.append(message)
                for tool_call in message.tool_calls:
                    func_name = tool_call.function.name
                    args_str = tool_call.function.arguments
                    try:
                        args = json.loads(args_str)
                    except json.JSONDecodeError:
                        args = {}
                    print(f"[{self.name}] Agent decides to call tool: {func_name}({args})")
                    
                    if func_name in AVAILABLE_TOOLS:
                        result = AVAILABLE_TOOLS[func_name](**args)
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": func_name,
                            "content": str(result)
                        })
                    else:
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": func_name,
                            "content": json.dumps({"error": "Unknown tool"})
                        })
            else:
                print(f"[{self.name}] finalized its output.\n")
                return message.content

class Orchestrator:
    def __init__(self):
        self.pm_agent = Agent("Product Manager", 
            "You are the Product Manager Agent. Your role is to define success criteria, assess user impact, and frame the go/no-go decision."
        )
        self.data_agent = Agent("Data Analyst", 
            "You are the Data Analyst Agent. Your role is to analyze quantitative metrics, trends, anomalies, and provide confidence metrics on technical stability."
        )
        self.comms_agent = Agent("Marketing/Comms", 
            "You are the Marketing/Comms Agent. Your role is to assess messaging, customer perception, and suggest communication actions based on user sentiment."
        )
        self.risk_agent = Agent("Risk/Critic", 
            "You are the Risk/Critic Agent. You challenge assumptions, highlight extreme risks, and demand mitigation strategies for the most dangerous edge cases."
        )
        self.model = "gpt-4o"
        self.shared_context = {}

    def simulate_war_room(self):
        print("====== PURPLEMERIT WAR ROOM INITIATED ======\n")
        
        # Step 1: Data Analyst investigates metrics
        da_task = ("Investigate the metrics for the launch window (last 14 days, from day -14 to day 0). "
                   "Determine if there are technical anomalies, drops in conversion, or latency issues. Provide a clear summary.")
        self.shared_context["data_analysis"] = self.data_agent.run(da_task, tools_allowed=True)
        
        # Step 2: Comms investigates sentiment
        comms_task = ("Retrieve user feedback and release notes. Analyze the prevailing sentiment and identify major customer paint points "
                      "regarding this new rollout. Summarize key messaging risks and customer perceptions.")
        self.shared_context["comms_analysis"] = self.comms_agent.run(comms_task, tools_allowed=True)
        
        # Step 3: Product Manager reviews and forms a preliminary plan
        pm_task = (f"Review the following analyses:\n\n"
                   f"Data Analyst Report:\n{self.shared_context['data_analysis']}\n\n"
                   f"Comms Report:\n{self.shared_context['comms_analysis']}\n\n"
                   f"Based on this, what is your preliminary assessment? Do we proceed, pause, or roll back? What is the user impact?")
        # Tools allowed so PM can also read release notes if they want
        self.shared_context["pm_assessment"] = self.pm_agent.run(pm_task, tools_allowed=True)
        
        # Step 4: Risk/Critic stress-tests the PM's plan
        risk_task = (f"Review the PM's preliminary assessment:\n{self.shared_context['pm_assessment']}\n\n"
                     f"Challenge their assumptions. What risks did they ignore? What is the worst-case scenario if we follow their plan? Provide a raw list of critical risks.")
        self.shared_context["risk_assessment"] = self.risk_agent.run(risk_task, tools_allowed=False)
        
        # Step 5: Orchestrator writes final JSON output
        self.produce_final_decision()
        
    def produce_final_decision(self):
        print("\n[{Orchestrator}] Synthesizing final structured decision...\n")
        decision_prompt = (
            "You are the War Room Orchestrator. Review the entire context of the simulation:\n"
            f"1. Data Analyst:\n{self.shared_context['data_analysis']}\n\n"
            f"2. Comms:\n{self.shared_context['comms_analysis']}\n\n"
            f"3. PM:\n{self.shared_context['pm_assessment']}\n\n"
            f"4. Risk/Critic:\n{self.shared_context['risk_assessment']}\n\n"
            "Produce a final decision in valid JSON format. It must strictly contain the following keys:\n"
            "- 'decision': Either 'Proceed', 'Pause', or 'Roll Back'\n"
            "- 'rationale': A summary of key drivers with metric references and feedback summary\n"
            "- 'risk_register': A list of top risks with mitigations\n"
            "- 'action_plan': List of actions and owners for the next 24-48 hours\n"
            "- 'communication_plan': Guidance for internal/external messaging\n"
            "- 'confidence_score': A score out of 100\n"
            "- 'increasing_confidence': What would increase this confidence score\n\n"
            "Return ONLY valid JSON. Do not use markdown blocks."
        )
        
        # We can use the PM agent as the synthesizer, but with a different prompt
        api_key = os.environ.get("OPENAI_API_KEY")
        client = OpenAI(api_key=api_key)
        
        response = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": decision_prompt}],
            temperature=0.1
        )
        
        raw_output = response.choices[0].message.content.strip()
        if raw_output.startswith("```json"):
            raw_output = raw_output[7:-3]
        elif raw_output.startswith("```"):
            raw_output = raw_output[3:-3]
            
        try:
            parsed_json = json.loads(raw_output)
            final_output = json.dumps(parsed_json, indent=4)
        except Exception:
            final_output = raw_output
            
        print("====== FINAL LAUNCH DECISION (JSON) ======\n")
        print(final_output)
        
        # Save to file
        output_path = os.path.join(BASE_DIR, 'final_decision.json')
        with open(output_path, 'w') as f:
            f.write(final_output)
        print(f"\n[Saved] Output saved to {output_path}")

if __name__ == "__main__":
    orchestrator = Orchestrator()
    orchestrator.simulate_war_room()
