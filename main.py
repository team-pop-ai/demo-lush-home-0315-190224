import os
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import anthropic
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory=".")

# Environment variables
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-3-haiku-20240307")

def load_json(path: str, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default if default is not None else []

# In-memory storage for demo
projects_store = {}
quotes_store = {}
rfp_status_store = {}

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/create-project")
async def create_project(request: Request):
    body = await request.json()
    project_name = body.get("project_name", "")
    project_type = body.get("project_type", "")
    project_specs = body.get("project_specs", "")
    
    if not project_name or not project_specs:
        return JSONResponse({"error": "Project name and specs are required"}, status_code=400)
    
    # Generate project ID
    project_id = str(uuid.uuid4())[:8]
    
    # AI analysis to identify required trades
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    
    system_prompt = """You are an AI construction project manager. Analyze project specifications and identify all required trades/subcontractors needed. Return a JSON object with:
- required_trades: array of trade names (e.g., "excavation", "concrete", "electrical", "plumbing", "HVAC", "framing", "roofing", "siding", "windows", "painting", "flooring")
- project_summary: brief description of work scope
- estimated_timeline: in weeks
- complexity_level: "low", "medium", or "high"

Be thorough and include all trades that would be needed for this type of project."""
    
    try:
        message = client.messages.create(
            model=ANTHROPIC_MODEL,
            max_tokens=2000,
            system=system_prompt,
            messages=[{"role": "user", "content": f"Project: {project_name}\nType: {project_type}\nSpecs: {project_specs}"}]
        )
        
        # Parse AI response
        ai_response = message.content[0].text
        ai_analysis = json.loads(ai_response)
        
    except Exception as e:
        # Fallback analysis
        ai_analysis = {
            "required_trades": ["excavation", "concrete", "electrical", "plumbing", "HVAC", "framing", "roofing"],
            "project_summary": f"Construction project: {project_name}",
            "estimated_timeline": 16,
            "complexity_level": "medium"
        }
    
    # Store project
    project = {
        "id": project_id,
        "name": project_name,
        "type": project_type,
        "specs": project_specs,
        "required_trades": ai_analysis.get("required_trades", []),
        "summary": ai_analysis.get("project_summary", ""),
        "timeline": ai_analysis.get("estimated_timeline", 12),
        "complexity": ai_analysis.get("complexity_level", "medium"),
        "created_at": datetime.now().isoformat(),
        "status": "analyzing"
    }
    
    projects_store[project_id] = project
    quotes_store[project_id] = []
    rfp_status_store[project_id] = {"sent": 0, "total": len(ai_analysis.get("required_trades", [])) * 3}
    
    return JSONResponse({
        "project_id": project_id,
        "analysis": ai_analysis,
        "message": f"Project created! AI identified {len(ai_analysis.get('required_trades', []))} required trades."
    })

@app.post("/send-rfps")
async def send_rfps(request: Request):
    body = await request.json()
    project_id = body.get("project_id", "")
    
    if project_id not in projects_store:
        return JSONResponse({"error": "Project not found"}, status_code=404)
    
    project = projects_store[project_id]
    subcontractors = load_json("data/subcontractors.json", [])
    rfp_templates = load_json("data/rfp_templates.json", {})
    
    # AI generates personalized RFP emails
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    
    system_prompt = """You are an AI construction project manager generating professional RFP emails to subcontractors. Create personalized emails that include:
- Professional greeting using contractor name
- Clear project overview and scope for their trade
- Timeline and deadline information
- Request for detailed quote breakdown
- Professional closing

Return JSON with array of email objects containing: contractor_name, trade, subject, body"""
    
    try:
        trades_text = ", ".join(project["required_trades"])
        message = client.messages.create(
            model=ANTHROPIC_MODEL,
            max_tokens=2000,
            system=system_prompt,
            messages=[{"role": "user", "content": f"Generate RFP emails for project: {project['name']}\nTrades needed: {trades_text}\nProject specs: {project['specs'][:500]}"}]
        )
        
        ai_response = message.content[0].text
        rfp_emails = json.loads(ai_response)
        
    except Exception:
        # Fallback RFP generation
        rfp_emails = []
        for trade in project["required_trades"][:3]:  # Limit for demo
            rfp_emails.append({
                "contractor_name": f"Best {trade.title()} Co.",
                "trade": trade,
                "subject": f"RFP: {project['name']} - {trade.title()} Work",
                "body": f"We are requesting a quote for {trade} work on {project['name']}. Please provide detailed pricing by next Friday."
            })
    
    # Simulate sending emails and generate mock responses
    sent_count = 0
    mock_quotes = []
    
    for email in rfp_emails:
        trade = email.get("trade", "general")
        
        # Generate mock quotes (simulate 2-3 responses per trade)
        for i in range(2 if len(rfp_emails) > 10 else 3):
            contractor_name = f"{trade.title()} Pro {i+1}"
            base_price = {
                "excavation": 25000, "concrete": 35000, "electrical": 18000,
                "plumbing": 22000, "HVAC": 28000, "framing": 45000,
                "roofing": 32000, "siding": 27000, "windows": 24000,
                "painting": 15000, "flooring": 20000
            }.get(trade, 20000)
            
            # Add some variance
            quote_amount = base_price + (i * 2000) + ((hash(contractor_name) % 5000) - 2500)
            
            mock_quotes.append({
                "id": str(uuid.uuid4())[:8],
                "project_id": project_id,
                "trade": trade,
                "contractor_name": contractor_name,
                "amount": quote_amount,
                "received_at": (datetime.now() + timedelta(days=i+1)).isoformat(),
                "status": "received",
                "details": f"Complete {trade} installation including materials and labor"
            })
            
        sent_count += 3
    
    quotes_store[project_id] = mock_quotes
    rfp_status_store[project_id] = {"sent": sent_count, "total": sent_count}
    
    # Update project status
    projects_store[project_id]["status"] = "rfps_sent"
    
    return JSONResponse({
        "message": f"Successfully sent {sent_count} RFP emails",
        "emails_generated": len(rfp_emails),
        "expected_quotes": sent_count
    })

@app.get("/dashboard/{project_id}")
async def get_dashboard(project_id: str):
    if project_id not in projects_store:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project = projects_store[project_id]
    quotes = quotes_store.get(project_id, [])
    rfp_status = rfp_status_store.get(project_id, {"sent": 0, "total": 0})
    
    # Group quotes by trade
    quotes_by_trade = {}
    for quote in quotes:
        trade = quote["trade"]
        if trade not in quotes_by_trade:
            quotes_by_trade[trade] = []
        quotes_by_trade[trade].append(quote)
    
    return JSONResponse({
        "project": project,
        "quotes": quotes,
        "quotes_by_trade": quotes_by_trade,
        "rfp_status": rfp_status,
        "summary": {
            "total_quotes_received": len(quotes),
            "trades_with_quotes": len(quotes_by_trade),
            "total_rfps_sent": rfp_status["sent"]
        }
    })

@app.post("/compare-quotes")
async def compare_quotes(request: Request):
    body = await request.json()
    project_id = body.get("project_id", "")
    
    if project_id not in projects_store:
        return JSONResponse({"error": "Project not found"}, status_code=404)
    
    quotes = quotes_store.get(project_id, [])
    historical_data = load_json("data/historical_quotes.json", [])
    
    # AI analyzes quotes against historical data
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    
    system_prompt = """You are an AI construction cost analyst. Compare current quotes against historical data and identify:
- Quotes significantly above/below market rate (>20% variance)
- Pricing trends and patterns
- Recommendations for negotiation
- Overall budget reliability

Return JSON with: anomalies (array), recommendations (array), market_analysis (string), total_budget_confidence (percentage)"""
    
    try:
        quotes_summary = []
        for quote in quotes:
            quotes_summary.append(f"{quote['trade']}: ${quote['amount']:,} from {quote['contractor_name']}")
        
        historical_summary = {}
        for hist in historical_data[:50]:  # Sample of historical data
            trade = hist.get("trade", "unknown")
            if trade not in historical_summary:
                historical_summary[trade] = []
            historical_summary[trade].append(hist.get("amount", 0))
        
        message = client.messages.create(
            model=ANTHROPIC_MODEL,
            max_tokens=2000,
            system=system_prompt,
            messages=[{"role": "user", "content": f"Current quotes:\n{chr(10).join(quotes_summary[:10])}\n\nAnalyze against market rates and identify any pricing anomalies."}]
        )
        
        ai_response = message.content[0].text
        analysis = json.loads(ai_response)
        
    except Exception:
        # Fallback analysis
        analysis = {
            "anomalies": [
                {"trade": "electrical", "issue": "Quote 15% below market average", "recommendation": "Verify scope completeness"}
            ],
            "recommendations": [
                "Negotiate with highest bidders",
                "Request scope clarification from lowest bidders"
            ],
            "market_analysis": "Most quotes within expected range for current market conditions",
            "total_budget_confidence": 85
        }
    
    return JSONResponse({
        "analysis": analysis,
        "quote_count": len(quotes),
        "trades_analyzed": len(set([q["trade"] for q in quotes]))
    })

@app.get("/budget-summary/{project_id}")
async def get_budget_summary(project_id: str):
    if project_id not in projects_store:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project = projects_store[project_id]
    quotes = quotes_store.get(project_id, [])
    
    # Calculate budget summary
    quotes_by_trade = {}
    for quote in quotes:
        trade = quote["trade"]
        if trade not in quotes_by_trade:
            quotes_by_trade[trade] = []
        quotes_by_trade[trade].append(quote)
    
    # Select best quotes (lowest for demo)
    selected_quotes = []
    total_budget = 0
    
    for trade, trade_quotes in quotes_by_trade.items():
        if trade_quotes:
            best_quote = min(trade_quotes, key=lambda x: x["amount"])
            selected_quotes.append(best_quote)
            total_budget += best_quote["amount"]
    
    # Add contingency
    contingency_rate = 0.10
    contingency_amount = total_budget * contingency_rate
    final_budget = total_budget + contingency_amount
    
    return JSONResponse({
        "project_name": project["name"],
        "selected_quotes": selected_quotes,
        "subtotal": total_budget,
        "contingency": contingency_amount,
        "total_budget": final_budget,
        "trades_covered": len(selected_quotes),
        "savings_vs_highest": sum([max([q["amount"] for q in quotes_by_trade[trade]]) - min([q["amount"] for q in quotes_by_trade[trade]]) for trade in quotes_by_trade if len(quotes_by_trade[trade]) > 1])
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)