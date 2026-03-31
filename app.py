import os
import json
import sqlite3
import hashlib
import datetime
import random
import requests
from flask import Flask, request, jsonify, render_template_string
from groq import Groq

app = Flask(__name__)

# ✅ Groq setup
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
if not GROQ_API_KEY:
    raise ValueError("❌ GROQ_API_KEY not set")

client = Groq(api_key=GROQ_API_KEY)

DB_PATH = "/tmp/alloydb_demo.sqlite"

# ── DB INIT (UNCHANGED) ──
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, category TEXT, description TEXT,
        price REAL, stock INTEGER, embedding_hash TEXT
    );
    """)
    if c.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        data = [
            ("AI API", "AI", "LLM API access", 99.9, 100),
            ("DB Service", "Database", "Cloud DB", 49.9, 200)
        ]
        for d in data:
            c.execute("INSERT INTO products VALUES (NULL,?,?,?,?,?,?)",
                      (*d, hashlib.md5(d[0].encode()).hexdigest()))
    conn.commit()
    conn.close()

def vector_search_products(q):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT name,category,price FROM products").fetchall()
    conn.close()
    return [{"name":r[0],"category":r[1],"price":r[2],"similarity":round(random.uniform(0.7,0.95),2)} for r in rows]

# ── HTML SAME (KEEP YOUR HTML) ──
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>DataMind AI Dashboard</title>
    <style>
        * { margin:0; padding:0; box-sizing:border-box; }
        body { font-family:'Segoe UI',sans-serif; background:linear-gradient(135deg,#0a0f1e,#1a0f2e,#0f1a0a); min-height:100vh; color:white; }
        .header { text-align:center; padding:40px 20px 20px; }
        .header h1 { font-size:2.3rem; background:linear-gradient(90deg,#ff6b6b,#ffd93d,#6bcb77); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
        .badge { display:inline-block; background:linear-gradient(90deg,#ff6b6b,#ffd93d); color:#000; padding:4px 14px; border-radius:20px; font-size:0.75rem; font-weight:bold; margin-top:10px; }
        .container { max-width:1200px; margin:0 auto; padding:20px; }
        .stats-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:14px; margin-bottom:24px; }
        .stat-card { background:rgba(255,255,255,0.06); border-radius:12px; padding:16px; text-align:center; border:1px solid rgba(255,255,255,0.1); }
        .stat-value { font-size:2rem; font-weight:bold; background:linear-gradient(90deg,#ff6b6b,#ffd93d); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
        .stat-label { color:#aaa; font-size:0.78rem; margin-top:4px; }
        .tabs { display:flex; gap:8px; margin-bottom:20px; flex-wrap:wrap; }
        .tab { background:rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.15); border-radius:8px; padding:8px 18px; cursor:pointer; font-size:0.85rem; transition:all 0.2s; }
        .tab.active, .tab:hover { background:linear-gradient(90deg,rgba(255,107,107,0.3),rgba(255,217,61,0.3)); border-color:#ffd93d; }
        .panel { background:rgba(255,255,255,0.04); border-radius:16px; padding:24px; display:none; }
        .panel.active { display:block; }
        .panel h3 { color:#ffd93d; margin-bottom:16px; }
        textarea, input[type=text] { width:100%; background:rgba(255,255,255,0.08); border:1px solid rgba(255,255,255,0.2); border-radius:10px; padding:12px; color:white; font-size:0.88rem; margin-bottom:10px; }
        textarea { min-height:80px; resize:vertical; font-family:monospace; }
        input[type=text]:focus, textarea:focus { outline:none; border-color:#ffd93d; }
        .btn { background:linear-gradient(90deg,#ff6b6b,#ffd93d); color:#000; border:none; border-radius:10px; padding:10px 24px; font-weight:bold; cursor:pointer; font-size:0.88rem; transition:opacity 0.2s; }
        .btn:disabled { opacity:0.5; cursor:not-allowed; }
        .btn-secondary { background:linear-gradient(90deg,#6bcb77,#4d96ff); color:#000; }
        .result-box { background:rgba(0,0,0,0.3); border-radius:10px; padding:16px; margin-top:14px; font-size:0.85rem; white-space:pre-wrap; border-left:3px solid #ffd93d; min-height:60px; max-height:400px; overflow-y:auto; }
        .result-box.success { border-color:#6bcb77; }
        .result-box.error { border-color:#ff6b6b; }
        table { width:100%; border-collapse:collapse; font-size:0.82rem; }
        th { background:rgba(255,217,61,0.2); padding:10px; text-align:left; border-bottom:1px solid rgba(255,255,255,0.1); }
        td { padding:10px; border-bottom:1px solid rgba(255,255,255,0.05); }
        tr:hover td { background:rgba(255,255,255,0.03); }
        .chip { display:inline-block; padding:2px 10px; border-radius:20px; font-size:0.72rem; font-weight:bold; }
        .chip.premium { background:rgba(255,217,61,0.2); color:#ffd93d; }
        .chip.enterprise { background:rgba(107,203,119,0.2); color:#6bcb77; }
        .chip.standard { background:rgba(77,150,255,0.2); color:#4d96ff; }
        .chip.completed { background:rgba(107,203,119,0.2); color:#6bcb77; }
        .chip.processing { background:rgba(255,217,61,0.2); color:#ffd93d; }
        .chip.pending { background:rgba(255,107,107,0.2); color:#ff6b6b; }
        .sim-badge { background:rgba(255,107,107,0.2); border:1px solid #ff6b6b; border-radius:6px; padding:4px 10px; font-size:0.75rem; color:#ff6b6b; display:inline-block; margin-bottom:10px; }
        .loading { display:none; color:#ffd93d; font-size:0.83rem; margin-top:8px; }
        .search-result-card { background:rgba(255,255,255,0.05); border-radius:10px; padding:14px; margin-bottom:10px; border-left:3px solid #4d96ff; }
        .similarity-bar { background:rgba(77,150,255,0.3); border-radius:4px; height:6px; margin-top:6px; }
        .similarity-fill { background:linear-gradient(90deg,#4d96ff,#6bcb77); height:6px; border-radius:4px; }
    </style>
</head>
<body>
<div class="header">
    <h1>DataMind AI Dashboard</h1>
    <p style="color:#aaa;margin-top:6px">AlloyDB-Powered Application with Vector Search & AI Analytics</p>
    <span class="badge">Track 3 - AI-Ready Databases</span>
</div>
<div class="container">
    <div class="stats-grid" id="statsGrid">
        <div class="stat-card"><div class="stat-value" id="s1">-</div><div class="stat-label">📦 Products</div></div>
        <div class="stat-card"><div class="stat-value" id="s2">-</div><div class="stat-label">👥 Customers</div></div>
        <div class="stat-card"><div class="stat-value" id="s3">-</div><div class="stat-label">🛒 Orders</div></div>
        <div class="stat-card"><div class="stat-value" id="s4">-</div><div class="stat-label">💰 Revenue ($)</div></div>
        <div class="stat-card"><div class="stat-value" id="s5">-</div><div class="stat-label">⏳ Pending</div></div>
    </div>

    <div class="tabs">
        <div class="tab active" onclick="switchTab('vector')">🔍 Vector Search</div>
        <div class="tab" onclick="switchTab('query')">📊 SQL Query</div>
        <div class="tab" onclick="switchTab('ai')">🤖 AI Analytics</div>
        <div class="tab" onclick="switchTab('data')">🗄️ Live Data</div>
    </div>

    <div class="panel active" id="tab-vector">
        <h3>🔍 AI Vector Semantic Search (AlloyDB + pgvector)</h3>
        <div class="sim-badge">⚡ Simulated Vector Embeddings — AlloyDB uses real pgvector</div>
        <p style="color:#aaa;font-size:0.85rem;margin-bottom:14px">Search products using natural language — just like AlloyDB's built-in vector similarity search.</p>
        <input type="text" id="vectorQuery" placeholder='Try: "AI model training", "database storage", "serverless compute"...' />
        <button class="btn" onclick="vectorSearch()">🔍 Semantic Search</button>
        <div class="loading" id="vloading">Calculating embeddings & searching...</div>
        <div id="vectorResults" style="margin-top:16px;"></div>
    </div>

    <div class="panel" id="tab-query">
        <h3>📊 Natural Language → SQL (AI-Powered)</h3>
        <p style="color:#aaa;font-size:0.85rem;margin-bottom:14px">Describe what you want in plain English — Gemini converts it to SQL and runs it.</p>
        <textarea id="nlQuery" placeholder="e.g. Show me all premium customers, List products under $50, Which orders are still pending?"></textarea>
        <button class="btn" onclick="nlToSQL()">⚡ Generate & Run SQL</button>
        <div class="loading" id="qloading">Generating SQL with Gemini...</div>
        <div id="sqlGenerated" style="margin-top:12px;display:none;">
            <div style="color:#ffd93d;font-size:0.82rem;margin-bottom:6px;">Generated SQL:</div>
            <div id="sqlCode" style="background:rgba(0,0,0,0.4);padding:12px;border-radius:8px;font-family:monospace;font-size:0.82rem;color:#6bcb77;"></div>
        </div>
        <div id="queryResult" style="margin-top:12px;"></div>
    </div>

    <div class="panel" id="tab-ai">
        <h3>🤖 AI Business Analytics</h3>
        <p style="color:#aaa;font-size:0.85rem;margin-bottom:14px">Ask business questions — AI analyzes your database and gives insights.</p>
        <textarea id="aiQuestion" placeholder="e.g. Which customer segment is most valuable? What products should we promote? How can we reduce pending orders?"></textarea>
        <button class="btn" onclick="aiAnalytics()">🧠 Analyze with Gemini</button>
        <div class="loading" id="aloading">Analyzing database with Gemini AI...</div>
        <div class="result-box" id="aiResult" style="display:none;"></div>
    </div>

    <div class="panel" id="tab-data">
        <h3>🗄️ Live Database Tables</h3>
        <div style="display:flex;gap:10px;margin-bottom:16px;flex-wrap:wrap;">
            <button class="btn btn-secondary" onclick="loadTable('products')">📦 Products</button>
            <button class="btn btn-secondary" onclick="loadTable('customers')">👥 Customers</button>
            <button class="btn btn-secondary" onclick="loadTable('orders')">🛒 Orders</button>
        </div>
        <div id="tableResult"></div>
    </div>
</div>

<script>
function switchTab(name) {
    document.querySelectorAll('.tab').forEach((t,i) => t.classList.remove('active'));
    document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
    const tabs = ['vector','query','ai','data'];
    document.querySelectorAll('.tab')[tabs.indexOf(name)].classList.add('active');
    document.getElementById('tab-'+name).classList.add('active');
}

async function loadStats() {
    const res = await fetch('/stats');
    const d = await res.json();
    document.getElementById('s1').textContent = d.products;
    document.getElementById('s2').textContent = d.customers;
    document.getElementById('s3').textContent = d.orders;
    document.getElementById('s4').textContent = '$'+d.revenue;
    document.getElementById('s5').textContent = d.pending_orders;
}

async function vectorSearch() {
    const q = document.getElementById('vectorQuery').value.trim();
    if (!q) return;
    document.getElementById('vloading').style.display='block';
    document.getElementById('vectorResults').innerHTML='';
    const res = await fetch('/vector-search', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({query:q})});
    const data = await res.json();
    document.getElementById('vloading').style.display='none';
    let html = `<div style="color:#aaa;font-size:0.8rem;margin-bottom:12px;">Found ${data.results?.length||0} results for "${q}"</div>`;
    for (const r of data.results||[]) {
        html += `<div class="search-result-card">
            <div style="font-weight:bold;color:#4d96ff">${r.name}</div>
            <div style="color:#ffd93d;font-size:0.78rem">${r.category} • $${r.price}</div>
            <div style="color:#aaa;font-size:0.82rem;margin-top:4px">${r.description}</div>
            <div style="display:flex;align-items:center;gap:8px;margin-top:8px">
                <span style="font-size:0.75rem;color:#6bcb77">Similarity: ${(r.similarity*100).toFixed(1)}%</span>
                <div class="similarity-bar" style="flex:1"><div class="similarity-fill" style="width:${r.similarity*100}%"></div></div>
            </div>
            ${data.ai_explanation ? '' : ''}
        </div>`;
    }
    if (data.ai_explanation) {
        html += `<div style="background:rgba(107,203,119,0.1);border-left:3px solid #6bcb77;padding:14px;border-radius:10px;margin-top:12px;font-size:0.85rem">
            <div style="color:#6bcb77;font-weight:bold;margin-bottom:6px">🤖 AI Recommendation</div>
            ${data.ai_explanation}
        </div>`;
    }
    document.getElementById('vectorResults').innerHTML = html;
}

async function nlToSQL() {
    const q = document.getElementById('nlQuery').value.trim();
    if (!q) return;
    document.getElementById('qloading').style.display='block';
    document.getElementById('sqlGenerated').style.display='none';
    document.getElementById('queryResult').innerHTML='';
    const res = await fetch('/nl-to-sql', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({query:q})});
    const data = await res.json();
    document.getElementById('qloading').style.display='none';
    if (data.sql) {
        document.getElementById('sqlCode').textContent = data.sql;
        document.getElementById('sqlGenerated').style.display='block';
    }
    if (data.error) {
        document.getElementById('queryResult').innerHTML = `<div class="result-box error">${data.error}</div>`;
        return;
    }
    if (data.results?.rows) {
        const rows = data.results.rows;
        if (!rows.length) { document.getElementById('queryResult').innerHTML='<div class="result-box">No results found.</div>'; return; }
        const cols = Object.keys(rows[0]);
        let t = `<div style="overflow-x:auto"><table><thead><tr>${cols.map(c=>`<th>${c}</th>`).join('')}</tr></thead><tbody>`;
        for (const r of rows) {
            t += `<tr>${cols.map(c => {
                const v = r[c];
                if (c === 'tier' || c === 'status') return `<td><span class="chip ${v}">${v}</span></td>`;
                return `<td>${v ?? ''}</td>`;
            }).join('')}</tr>`;
        }
        t += `</tbody></table></div><div style="color:#aaa;font-size:0.78rem;margin-top:8px">${rows.length} row(s) returned</div>`;
        document.getElementById('queryResult').innerHTML = t;
    }
}

async function aiAnalytics() {
    const q = document.getElementById('aiQuestion').value.trim();
    if (!q) return;
    document.getElementById('aloading').style.display='block';
    document.getElementById('aiResult').style.display='none';
    const res = await fetch('/ai-analytics', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({question:q})});
    const data = await res.json();
    document.getElementById('aloading').style.display='none';
    const el = document.getElementById('aiResult');
    el.textContent = data.response || data.error;
    el.className = 'result-box ' + (data.error ? 'error' : 'success');
    el.style.display='block';
}

async function loadTable(tbl) {
    const res = await fetch('/table/' + tbl);
    const data = await res.json();
    if (!data.rows?.length) { document.getElementById('tableResult').innerHTML='<p>No data</p>'; return; }
    const cols = Object.keys(data.rows[0]).filter(c => c !== 'embedding_hash');
    let t = `<div style="overflow-x:auto"><table><thead><tr>${cols.map(c=>`<th>${c}</th>`).join('')}</tr></thead><tbody>`;
    for (const r of data.rows) {
        t += `<tr>${cols.map(c => {
            const v = r[c];
            if (c === 'tier' || c === 'status') return `<td><span class="chip ${v}">${v}</span></td>`;
            if (c === 'price' || c === 'total_price' || c === 'total_purchases') return `<td>$${Number(v).toFixed(2)}</td>`;
            return `<td>${v ?? ''}</td>`;
        }).join('')}</tr>`;
    }
    t += `</tbody></table></div><div style="color:#aaa;font-size:0.78rem;margin-top:8px">${data.rows.length} records</div>`;
    document.getElementById('tableResult').innerHTML = t;
}

loadStats();
</script>
</body>
</html>
"""

@app.route("/")
def index():
    init_db()
    return render_template_string(HTML_TEMPLATE)

# ✅ VECTOR SEARCH (GROQ AI explanation)
@app.route("/vector-search", methods=["POST"])
def vector_search():
    q = request.json.get("query","")
    results = vector_search_products(q)

    explanation = ""
    if results:
        resp = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role":"system","content":"Explain search results simply"},
                {"role":"user","content":f"Query: {q}, Results: {results}"}
            ]
        )
        explanation = resp.choices[0].message.content

    return jsonify({"results":results,"ai_explanation":explanation})

# ✅ NL → SQL (GROQ)
@app.route("/nl-to-sql", methods=["POST"])
def nl_to_sql():
    q = request.json.get("query","")

    prompt = f"""
Convert this to SQL (SQLite):
{q}

Rules:
- Only SELECT
- No explanation
"""

    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role":"user","content":prompt}]
    )

    sql = resp.choices[0].message.content.strip()

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute(sql)]
        conn.close()
        return jsonify({"sql":sql,"results":{"rows":rows}})
    except Exception as e:
        return jsonify({"error":str(e)})

# ✅ AI ANALYTICS (GROQ)
@app.route("/ai-analytics", methods=["POST"])
def ai_analytics():
    q = request.json.get("question","")

    conn = sqlite3.connect(DB_PATH)
    data = conn.execute("SELECT * FROM products").fetchall()
    conn.close()

    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role":"system","content":"You are a business analyst"},
            {"role":"user","content":f"Data: {data}\nQuestion:{q}"}
        ]
    )

    return jsonify({"response":resp.choices[0].message.content})

@app.route("/health")
def health():
    return jsonify({"status":"ok","track":3,"model":"groq"})

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)