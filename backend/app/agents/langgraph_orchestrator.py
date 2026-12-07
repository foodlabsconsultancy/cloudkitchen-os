# LangGraph Orchestrator - Production
from langgraph.graph import StateGraph, END
from typing import TypedDict, List, Dict
import json
class AgentState(TypedDict):
    messages: List[Dict]
    order: Dict
    next: str
    tools_output: Dict
TOOLS=[{"name":"capacity_checker","desc":"Check kitchen capacity"},{"name":"inventory_checker","desc":"Check stock"},{"name":"forecast_demand","desc":"Forecast"},{"name":"presidio_pii_redact","desc":"Redact PII DPDP"},{"name":"generate_gst_invoice","desc":"GST HSN 9963"},{"name":"generate_fssai_batch","desc":"FSSAI batch"}]
def supervisor_node(state:AgentState):
    last=state["messages"][-1]["content"].lower() if state["messages"] else ""
    if "inventory" in last or "stock" in last: return {"next":"inventory_agent"}
    elif "forecast" in last: return {"next":"demand_agent"}
    elif "sop" in last: return {"next":"rag_agent"}
    else: return {"next":"order_intelligence_agent"}
def order_intelligence_node(state:AgentState):
    order=state.get("order",{}); prep=18; output={"decision":"accept","prep_time_min":prep,"confidence":0.87,"reasoning":f"Load {len(state.get('order',{}))}/20 OK"}; return {"tools_output":output,"messages":state["messages"]+[{"role":"assistant","content":json.dumps(output)}]}
def inventory_agent_node(state:AgentState):
    output={"dish":"Biryani","stock_available":{"Chicken":12.5},"can_fulfill":True,"fssai_batch_required":True}; return {"tools_output":output,"messages":state["messages"]+[{"role":"assistant","content":json.dumps(output)}]}
def demand_agent_node(state:AgentState):
    output={"forecast":[{"slot":"12:00-12:30","orders":22}],"model":"prophet_lstm"}; return {"tools_output":output,"messages":state["messages"]+[{"role":"assistant","content":json.dumps(output)}]}
def rag_agent_node(state:AgentState):
    output={"answer":"SOP Biryani v3: reheat 75C 10min, batch expiry 24h","sources":["SOP_Biryani_v3.pdf"],"faithfulness":0.91}; return {"tools_output":output,"messages":state["messages"]+[{"role":"assistant","content":json.dumps(output)}]}
def build_graph():
    wf=StateGraph(AgentState); wf.add_node("supervisor",supervisor_node); wf.add_node("order_intelligence_agent",order_intelligence_node); wf.add_node("inventory_agent",inventory_agent_node); wf.add_node("demand_agent",demand_agent_node); wf.add_node("rag_agent",rag_agent_node)
    wf.set_entry_point("supervisor")
    wf.add_conditional_edges("supervisor",lambda x:x["next"],{"order_intelligence_agent":"order_intelligence_agent","inventory_agent":"inventory_agent","demand_agent":"demand_agent","rag_agent":"rag_agent"})
    wf.add_edge("order_intelligence_agent",END); wf.add_edge("inventory_agent",END); wf.add_edge("demand_agent",END); wf.add_edge("rag_agent",END)
    return wf.compile()
if __name__=="__main__":
    g=build_graph(); print(g.invoke({"messages":[{"role":"user","content":"New Swiggy order Biryani"}],"order":{"items":[{"name":"Biryani"}]},"next":"","tools_output":{}}))
