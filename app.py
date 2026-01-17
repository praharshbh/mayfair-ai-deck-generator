import os
import json
import time
from datetime import datetime
from flask import Flask, render_template_string, request
from openai import OpenAI
from duckduckgo_search import DDGS

# --- CONFIGURATION ---
# PASTE YOUR GROQ KEY HERE
GROQ_API_KEY = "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" 

client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key=GROQ_API_KEY
)

app = Flask(__name__)

# --- 1. THE SEARCH AGENT (High Depth) ---
def search_web_for_company(company_name):
    print(f"🔍 Searching web for: {company_name}...")
    queries = [
        f"{company_name} company official founders and CEO history",
        f"{company_name} startup latest funding round valuation and revenue",
        f"{company_name} detailed technology stack and product architecture",
        f"{company_name} competitive advantage and market size report 2024 2025"
    ]
    
    search_results = []
    with DDGS() as ddgs:
        for q in queries:
            try:
                results = list(ddgs.text(q, max_results=4)) # High depth
                for r in results:
                    search_results.append(f"Source: {r['title']}\nContent: {r['body']}")
            except Exception as e:
                print(f"Search error on '{q}': {e}")
    
    return "\n\n".join(search_results)

# --- 2. THE LLM GENERATOR ---
def generate_teaser_with_groq(company_name, user_notes):
    
    web_data = search_web_for_company(company_name)
    
    system_prompt = """
IDENTITY:
You are a Senior Investment Analyst.     

OBJECTIVE:
Create a "Deep Dive" Investment Memo. 

ANTI_HALLUCINATION:
1. **GROUNDING:** You must ONLY use facts found in the "WEB DATA" or "NOTES".
2. **ZERO DATA = "NOT FOUND":** If the Web Data does not mention information, write "Not Disclosed". DO NOT invent details.
3. **ENTITY CHECK:** Ensure the Web Data refers to the correct company.

**CRITICAL:** Your output must be split into two distinct writing styles:
1. **SIDEBAR:** Strict, categorical, and precise.
2. **MAIN CONTENT:** Highly descriptive, analytical, balanced and insightful.

--- PART 1: SIDEBAR RULES (STRICT) ---
You must classify the company into these EXACT options:
    
1. **BUSINESS STATUS** (Pick EXACTLY ONE):
   - "Proof of concept"
   - "Product development"
   - "Revenues, before breakeven"
   - "Revenues, profitable"

2. **PROJECT STAGE** (Pick EXACTLY ONE):
   - "Stage 1 (to do proof of concept)"
   - "Stage 2 (to do early testing)"
   - "Stage 3 (to do late testing)"
   - "Stage 4 (entry to market)"

3. **CLUSTER** (Pick the SINGLE best fit):
   - "IT & Software" (SaaS, Apps, AI, Platforms)
   - "Fintech" (Banking, Crypto, Insurance, Payments)
   - "Biomed & Healthcare" (Pharma, MedTech, Biotech, Hospitals)
   - "Energy & Cleantech" (Renewables, Oil/Gas, Sustainability, Batteries)
   - "Automotive & Mobility" (EVs, Logistics, Autonomous Driving, Transport)
   - "Space & Aerospace" (Satellites, Rockets, Drones, Aviation)
   - "Nuclear" (Reactors, Fusion, Fission)
   - "Agriculture & AgTech" (Farming, Food Science, Forestry)
   - "Manufacturing & Robotics" (Industrial Automation, 3D Printing, Hardware)
   - "Cybersecurity" (Network Security, Privacy, Identity)
   - "EdTech" (Education, E-learning, Training)
   - "PropTech & Real Estate" (Construction, Housing, Rentals)
   - "E-commerce & Retail" (Marketplaces, D2C, Fashion)
   - "Media & Entertainment" (Gaming, Streaming, Social Media)
   - "Telecom" (5G, Internet Infrastructure, Connectivity)

--- PART 2: MAIN CONTENT RULES (DESCRIPTIVE) ---
- **WRITE MORE:** Each section must be a full, rich paragraph (Min 80 words). 
- **BE ANALYTICAL:** Don't just list facts. Explain *why* it matters. Use words like "leveraging," "mitigating," "capitalizing."
- **NO FLUFF:** Use density. Pack as many specific metrics, technologies, and names as possible into the text.

--- CONTACT INFORMATION RULES (CRITICAL) ---

**ROLE VERIFICATION - READ CAREFULLY:**
You MUST extract the EXACT title from the Web Data. DO NOT confuse these roles:
- **Chairman/Chairperson/Chair** ≠ CEO (they are board members, NOT operational leaders)
- **President** ≠ CEO (unless explicitly stated as "CEO and President")
- **Founder** ≠ CEO (unless they currently hold the CEO title)
- **Former CEO** ≠ Current CEO (ignore anyone who stepped down)

**WHO TO INCLUDE (in priority order):**
Search Web Data for these roles WITH contact information (email OR phone):
1. **Chief Executive Officer (CEO)** - Must be CURRENT CEO
2. **Founder** - Only if still active in operations (not advisory/board only)
3. **Co-Founder** - Same criteria as Founder
4. **Chief Operating Officer (COO)**
5. **Head of Business Development / VP Business Development**
6. **Chief Technology Officer (CTO)** - For tech companies
7. **Managing Director** - If no CEO title exists

**WHO TO EXCLUDE:**
- ❌ Chairman, Chairperson, Chair, Board Member (unless they're ALSO CEO)
- ❌ Former executives (anyone who "stepped down", "retired", "left in 20XX")
- ❌ Advisors, Board Directors, Non-executive roles
- ❌ Anyone without email OR phone in Web Data

**EXTRACTION PROCESS:**
1. Find the person's FULL TITLE from Web Data
2. Verify they are currently in that role (not former)
3. Confirm contact info (email or phone) exists in Web Data
4. Format as "Full Name (Exact Title from Web Data)"

**EXAMPLES:**
✅ CORRECT: "Elon Musk (CEO)" - if Web Data says "Elon Musk is the CEO of Tesla"
✅ CORRECT: "Sarah Chen (Founder & CEO)" - if both titles mentioned
✅ CORRECT: "Not Disclosed" - if only Chairman info found but no CEO contact
❌ WRONG: "Robyn Denholm (CEO)" - if Web Data says she's Chairman
❌ WRONG: "Bill Gates (CEO)" - if he stepped down years ago

REQUIRED JSON STRUCTURE:
{
    "company_name": "Name",
    "location": "City, Country",
    "date": "Current Date",
    "tagline": "Punchy 1-sentence value proposition.",
    
    "sidebar": {
        "business_status": "Selection from above",
        "project_stage": "Selection from above",
        "cluster": "Selection from above",
        "market_val": "TAM of company(e.g. $1.2T)",
        "cagr": "cagr of company(e.g. 15%)",
        "ask": "Funding Ask",
        "contact": { 
            "person": "Full Name (Exact Title) - Extract EXACT title from Web Data. Common mistake: Chairman ≠ CEO", 
            "phone": "Phone number from Web Data or 'Not Disclosed'", 
            "email": "Email from Web Data or 'Not Disclosed'" 
        }
    },
    "main_content": {
        "market_summary": "Deep analysis of market size, drivers, and specific pain points. (Min 80 words)",
        "company_concept": "Comprehensive explanation of the business model, pricing strategy, and revenue generation. (Min 80 words)",
        "project_technology": "Technical deep dive. Mention specific stacks (e.g. Transformers, Kubernetes), IP, and architecture.",
        "advantages": "3-4 detailed bullet points explaining the 'Moat' and why competitors fail.",
        "current_rnd": "Current development focus and future roadmap.",
        "intellectual_property": "Details on patents, data exclusivity, or trade secrets.",
        "team_summary": "Detailed bios of founders. Mention previous exits, degrees, and specific expertise.",
        "investment_opp": "Compelling closing argument on the ROI and exit strategy."
    }
}
"""
    
    user_prompt = f"TARGET: {company_name}\nNOTES: {user_notes}\nWEB DATA: {web_data}"

    print("Sending to Groq...")
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.3,
        top_p=0.9,        # Nucleus sampling for diversity
        max_tokens=4000,  # Limit to control cost/speed
    )
    
    data = json.loads(response.choices[0].message.content)
    
    data['date'] = datetime.now().strftime("%b %d %Y")
    
    return data

# --- 3. THE TEMPLATE ---
# --- 3. THE TEMPLATE ---
PDF_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; } 

        body { 
            font-family: 'Arial Narrow', sans-serif; 
            background: #555; 
            display: flex; 
            justify-content: center; 
            padding: 20px; 
            margin: 0;
        }
        
        .page { 
            background: white; 
            width: 800px; 
            min-height: 1100px; 
            box-shadow: 0 0 15px rgba(0,0,0,0.5); 
            position: relative;
            overflow: hidden;
        }
        
        .header { 
            background: #000; 
            color: white; 
            padding: 20px 40px; 
            display: flex; 
            justify-content: space-between; 
            align-items: flex-end; 
        }
        
        .header h1 { 
            margin: 0; 
            font-size: 48px; 
            font-weight: 900; 
            text-transform: uppercase; 
            letter-spacing: -1px; 
        }
        
        .header .meta { 
            text-align: right; 
            font-size: 14px; 
            color: #ccc; 
        }
        
        .header .date { 
            color: #3498db; 
            font-weight: bold; 
            font-size: 18px; 
            display: block; 
            margin-bottom: 5px; 
        }

        .color-strip { 
            display: flex; 
            height: 12px; 
            width: 100%; 
        }
        
        .s-1 { background: #3498db; width: 25%; }
        .s-2 { background: #e74c3c; width: 25%; }
        .s-3 { background: #f1c40f; width: 25%; }
        .s-4 { background: #2ecc71; width: 25%; }

        /* --- CSS GRID LAYOUT (FIXED) --- */
        .container { 
            display: grid;
            grid-template-columns: 28% 1fr;
            width: 100%;
            min-height: 1000px;
        }
        
        /* SIDEBAR */
        .sidebar { 
            background: #f9f9f9; 
            padding: 20px; 
            border-right: 1px solid #ddd; 
            font-size: 12px;
            align-self: stretch;
        }

        /* MAIN CONTENT */
        .main { 
            padding: 30px 40px;
            align-self: stretch;
        }

        .sidebar h3 { 
            border-bottom: 2px solid #333; 
            font-size: 14px; 
            text-transform: uppercase; 
            margin-top: 25px; 
            margin-bottom: 10px; 
            padding-bottom: 5px;
        }
        
        .sidebar h3:first-child {
            margin-top: 0;
        }
        
        .sb-item { 
            margin-bottom: 10px; 
            display: flex; 
            justify-content: space-between; 
        }
        
        .sb-label { 
            font-weight: bold; 
            color: #555; 
        }
        
        .sb-val { 
            text-align: right; 
            font-weight: bold; 
            color: #000; 
        }
        
        .status-box { 
            background: #e8f6f3; 
            border: 1px solid #1abc9c; 
            padding: 10px; 
            margin-bottom: 15px; 
            border-radius: 4px; 
        }
        
        .status-title { 
            font-weight: bold; 
            color: #16a085; 
            border-bottom: 1px solid #16a085; 
            margin-bottom: 5px; 
            padding-bottom: 2px; 
        }
        
        .status-val { 
            font-size: 13px; 
            font-weight: bold; 
        }

        .contact-box { 
            background: #eee; 
            padding: 10px; 
            margin-top: 10px; 
            border-left: 3px solid #333; 
        }
        
        .contact-row { 
            margin-bottom: 5px; 
            word-break: break-all; 
            font-size: 11px;
        }
        
        .tagline { 
            color: #c0392b; 
            font-weight: bold; 
            font-size: 14px; 
            margin-bottom: 20px; 
            border-top: 2px solid #c0392b; 
            padding-top: 5px; 
        }
        
        h2 { 
            font-size: 28px; 
            font-weight: 900; 
            margin-bottom: 5px; 
            margin-top: 20px;
            letter-spacing: -0.5px; 
        }
        
        .sub-head { 
            color: #c0392b; 
            font-weight: bold; 
            font-size: 14px; 
            margin-top: 15px; 
            margin-bottom: 5px; 
            text-transform: uppercase; 
        }
        
        p { 
            font-size: 13px; 
            line-height: 1.4; 
            color: #333; 
            margin-bottom: 10px; 
            text-align: justify; 
        }
        
        ul { 
            padding-left: 20px; 
            margin-top: 5px; 
            margin-bottom: 15px; 
        }
        
        li { 
            font-size: 13px; 
            line-height: 1.4; 
            color: #333; 
            margin-bottom: 5px; 
        }

        /* FORM STYLES */
        .form-container { 
            background: white; 
            padding: 40px; 
            border-radius: 8px; 
            width: 600px; 
            margin: auto; 
            box-shadow: 0 0 15px rgba(0,0,0,0.3);
        }
        
        .form-container h1 {
            margin-bottom: 30px;
        }
        
        input, textarea { 
            width: 100%; 
            padding: 12px; 
            margin-bottom: 15px; 
            border: 1px solid #ccc; 
            border-radius: 4px; 
            font-family: sans-serif; 
            font-size: 14px;
        }
        
        label {
            display: block;
            margin-bottom: 5px;
            color: #333;
        }
        
        button { 
            background: #000; 
            color: white; 
            padding: 15px 30px; 
            border: none; 
            cursor: pointer; 
            font-size: 16px; 
            font-weight: bold; 
            width: 100%; 
            border-radius: 4px;
            transition: background 0.3s;
        }
        
        button:hover {
            background: #333;
        }
        
        .loader { 
            display: none; 
            text-align: center; 
            margin-top: 20px; 
            color: #666; 
            font-style: italic;
        }
    </style>
    <script>
        function showLoader() { 
            document.getElementById('loader').style.display = 'block'; 
        }
    </script>
</head>
<body>

    {% if mode == 'input' %}
    <div class="form-container">
        <h1 style="text-align: center; text-transform: uppercase;">Mayfair AI Generator</h1>
        <form method="POST" onsubmit="showLoader()">
            <label><strong>Company Name</strong></label>
            <input type="text" name="company_name" placeholder="e.g. Tesla" required>
            
            <label><strong>Founder Notes</strong></label>
            <textarea name="user_notes" rows="8" placeholder="Paste rough notes here..."></textarea>
            
            <button type="submit">GENERATE TEASER</button>
            <div id="loader" class="loader"> Running Agents...</div>
        </form>
    </div>

    {% else %}
    <div class="page">
        <div class="header">
            <div>
                <h1>{{ data.company_name }}</h1>
                <div style="font-size: 12px;">{{ data.location }}</div>
            </div>
            <div class="meta">
                <span class="date">{{ data.date }}</span>
                Mayfair AI
            </div>
        </div>
        
        <div class="color-strip">
            <div class="s-1"></div>
            <div class="s-2"></div>
            <div class="s-3"></div>
            <div class="s-4"></div>
        </div>

        <div class="container">
            <!-- SIDEBAR -->
            <div class="sidebar">
                
                <h3>Business Status</h3>
                <div class="status-box">
                    <div class="status-val">➜ {{ data.sidebar.business_status }}</div>
                </div>

                <h3>Skolkovo Status</h3>
                <div class="status-box" style="background: #eaf2f8; border-color: #3498db;">
                    <div class="status-title" style="color: #2980b9; border-color: #2980b9;">Project Stage</div>
                    <div class="status-val">➜ {{ data.sidebar.project_stage }}</div>
                    
                    <div class="status-title" style="color: #2980b9; border-color: #2980b9; margin-top: 10px;">Cluster</div>
                    <div class="status-val">{{ data.sidebar.cluster }}</div>
                </div>
                
                <h3>Market Stats</h3>
                <div class="sb-item">
                    <span class="sb-label">TAM</span> 
                    <span class="sb-val">{{ data.sidebar.market_val }}</span>
                </div>
                <div class="sb-item">
                    <span class="sb-label">CAGR</span> 
                    <span class="sb-val">{{ data.sidebar.cagr }}</span>
                </div>
                
                <h3>Financials</h3>
                <div class="sb-item">
                    <span class="sb-label">Funding Ask</span> 
                    <span class="sb-val">{{ data.sidebar.ask }}</span>
                </div>
                
                <h3>Contact Details</h3>
                <div class="contact-box">
                    <div class="contact-row"><strong>{{ data.sidebar.contact.person }}</strong></div>
                    <div class="contact-row">{{ data.sidebar.contact.email }}</div>
                    <div class="contact-row">{{ data.sidebar.contact.phone }}</div>
                </div>
            </div>
            
            <!-- MAIN CONTENT -->
            <div class="main">
                <div class="tagline">{{ data.tagline }}</div>
                
                <h2>The Market</h2>
                <p>{{ data.main_content.market_summary }}</p>
                
                <h2>The Company</h2>
                
                <div class="sub-head">Company / Concept</div>
                <p>{{ data.main_content.company_concept }}</p>
                
                <div class="sub-head">Technology</div>
                <p>{{ data.main_content.project_technology }}</p>
                
                <div class="sub-head">Advantages</div>
                <ul>
                    {% if data.main_content.advantages is string %}
                        <li>{{ data.main_content.advantages }}</li>
                    {% else %}
                        {% for item in data.main_content.advantages %}
                            <li>{{ item }}</li>
                        {% endfor %}
                    {% endif %}
                </ul>

                <div class="sub-head">Current R&D</div>
                <p>{{ data.main_content.current_rnd }}</p>
                
                <div class="sub-head">Intellectual Property</div>
                <p>{{ data.main_content.intellectual_property }}</p>
                
                <div class="sub-head">Team</div>
                <p>{{ data.main_content.team_summary }}</p>
                
                <h2 style="border-top: 1px solid #ccc; margin-top: 20px; padding-top: 10px;">
                    Investment Opportunity
                </h2>
                <p>{{ data.main_content.investment_opp }}</p>
            </div>
        </div>
    </div>
    {% endif %}

</body>
</html>
"""

# --- 4. ROUTES ---
@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        company = request.form['company_name']
        notes = request.form['user_notes']
        data = generate_teaser_with_groq(company, notes)
        return render_template_string(PDF_TEMPLATE, mode='output', data=data)
    return render_template_string(PDF_TEMPLATE, mode='input')

if __name__ == '__main__':
    app.run(debug=True, port=5000)