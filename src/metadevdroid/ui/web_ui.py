"""Web UI components for MetaDevDroid.

This module provides web-based user interface components using FastAPI
and HTML/JavaScript for interactive agent interactions.
"""

from typing import Dict, Any, Optional
import json
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

from metadevdroid.agents.code_agent import CodeAgent
from metadevdroid.agents.dev_assistant_agent import DevAssistantAgent
from metadevdroid.core.logging import get_logger

logger = get_logger(__name__)


def create_web_app() -> FastAPI:
    """Create the web application with UI components.
    
    Returns:
        FastAPI application instance
    """
    app = FastAPI(title="MetaDevDroid Web UI", version="0.1.0")
    
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Initialize agents
    code_agent = CodeAgent()
    dev_agent = DevAssistantAgent()
    
    @app.get("/", response_class=HTMLResponse)
    async def home() -> HTMLResponse:
        """Serve the main web interface."""
        html_content = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MetaDevDroid - AI Development Assistant</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 0;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }
        .header {
            text-align: center;
            color: white;
            margin-bottom: 40px;
        }
        .header h1 {
            font-size: 3em;
            margin: 0;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        }
        .header p {
            font-size: 1.2em;
            opacity: 0.9;
        }
        .agent-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
            gap: 30px;
            margin-bottom: 40px;
        }
        .agent-card {
            background: rgba(255, 255, 255, 0.95);
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            backdrop-filter: blur(10px);
            transition: transform 0.3s ease, box-shadow 0.3s ease;
        }
        .agent-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 15px 40px rgba(0,0,0,0.3);
        }
        .agent-card h3 {
            color: #333;
            margin-top: 0;
            font-size: 1.5em;
        }
        .agent-card p {
            color: #666;
            line-height: 1.6;
        }
        .agent-card .icon {
            font-size: 3em;
            margin-bottom: 15px;
            display: block;
        }
        .code-input {
            width: 100%;
            min-height: 150px;
            padding: 15px;
            border: 2px solid #ddd;
            border-radius: 10px;
            font-family: 'Courier New', monospace;
            font-size: 14px;
            resize: vertical;
            margin: 15px 0;
            box-sizing: border-box;
        }
        .query-input {
            width: 100%;
            padding: 15px;
            border: 2px solid #ddd;
            border-radius: 10px;
            font-size: 16px;
            margin: 15px 0;
            box-sizing: border-box;
        }
        .btn {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 12px 30px;
            border: none;
            border-radius: 25px;
            cursor: pointer;
            font-size: 16px;
            font-weight: 600;
            transition: all 0.3s ease;
            box-shadow: 0 4px 15px rgba(0,0,0,0.2);
        }
        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(0,0,0,0.3);
        }
        .response {
            background: #f8f9fa;
            border-left: 4px solid #667eea;
            padding: 20px;
            margin-top: 20px;
            border-radius: 0 10px 10px 0;
            white-space: pre-wrap;
            font-family: 'Courier New', monospace;
            font-size: 14px;
            line-height: 1.5;
        }
        .loading {
            display: none;
            text-align: center;
            padding: 20px;
        }
        .spinner {
            border: 4px solid #f3f3f3;
            border-top: 4px solid #667eea;
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 1s linear infinite;
            margin: 0 auto;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .hidden { display: none; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🤖 MetaDevDroid</h1>
            <p>Your AI-Powered Development Assistant</p>
        </div>
        
        <div class="agent-grid">
            <div class="agent-card">
                <span class="icon">👨‍💻</span>
                <h3>Code Analysis Agent</h3>
                <p>Analyze code for syntax errors, suggest improvements, and generate documentation for your projects.</p>
                
                <textarea class="code-input" id="codeInput" placeholder="Paste your code here for analysis..."></textarea>
                <button class="btn" onclick="analyzeCode()">Analyze Code</button>
                
                <div class="loading" id="codeLoading">
                    <div class="spinner"></div>
                    <p>Analyzing code...</p>
                </div>
                
                <div class="response hidden" id="codeResponse"></div>
            </div>
            
            <div class="agent-card">
                <span class="icon">🛠️</span>
                <h3>Development Assistant</h3>
                <p>Get help with project setup, best practices, technology recommendations, and development workflows.</p>
                
                <input type="text" class="query-input" id="devQuery" placeholder="Ask about project setup, best practices, or technology choices...">
                <button class="btn" onclick="askDevAssistant()">Ask Assistant</button>
                
                <div class="loading" id="devLoading">
                    <div class="spinner"></div>
                    <p>Processing your request...</p>
                </div>
                
                <div class="response hidden" id="devResponse"></div>
            </div>
        </div>
    </div>
    
    <script>
        async function analyzeCode() {
            const code = document.getElementById('codeInput').value.trim();
            const responseDiv = document.getElementById('codeResponse');
            const loadingDiv = document.getElementById('codeLoading');
            
            if (!code) {
                alert('Please enter some code to analyze');
                return;
            }
            
            responseDiv.classList.add('hidden');
            loadingDiv.style.display = 'block';
            
            try {
                const response = await fetch('/api/agent/code/analyze', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ code: code })
                });
                
                const data = await response.json();
                
                loadingDiv.style.display = 'none';
                responseDiv.textContent = data.response || 'No response received';
                responseDiv.classList.remove('hidden');
                
            } catch (error) {
                loadingDiv.style.display = 'none';
                responseDiv.textContent = 'Error: ' + error.message;
                responseDiv.classList.remove('hidden');
            }
        }
        
        async function askDevAssistant() {
            const query = document.getElementById('devQuery').value.trim();
            const responseDiv = document.getElementById('devResponse');
            const loadingDiv = document.getElementById('devLoading');
            
            if (!query) {
                alert('Please enter a question');
                return;
            }
            
            responseDiv.classList.add('hidden');
            loadingDiv.style.display = 'block';
            
            try {
                const response = await fetch('/api/agent/dev-assistant/query', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ query: query })
                });
                
                const data = await response.json();
                
                loadingDiv.style.display = 'none';
                responseDiv.textContent = data.response || 'No response received';
                responseDiv.classList.remove('hidden');
                
            } catch (error) {
                loadingDiv.style.display = 'none';
                responseDiv.textContent = 'Error: ' + error.message;
                responseDiv.classList.remove('hidden');
            }
        }
        
        // Allow Enter key to submit in query input
        document.getElementById('devQuery').addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                askDevAssistant();
            }
        });
    </script>
</body>
</html>
        """
        return HTMLResponse(content=html_content)

    @app.post("/api/agent/code/analyze")
    async def analyze_code_endpoint(request: Request) -> JSONResponse:
        """API endpoint for code analysis."""
        try:
            data = await request.json()
            code = data.get("code", "")
            
            if not code:
                raise HTTPException(status_code=400, detail="Code is required")
            
            result = await code_agent.execute(code)
            return JSONResponse(content=result)
            
        except Exception as e:
            logger.error(f"Error in code analysis endpoint: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/agent/dev-assistant/query")
    async def dev_assistant_endpoint(request: Request) -> JSONResponse:
        """API endpoint for development assistant queries."""
        try:
            data = await request.json()
            query = data.get("query", "")
            
            if not query:
                raise HTTPException(status_code=400, detail="Query is required")
            
            result = await dev_agent.execute(query)
            return JSONResponse(content=result)
            
        except Exception as e:
            logger.error(f"Error in dev assistant endpoint: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/agents")
    async def list_agents() -> JSONResponse:
        """Get information about available agents."""
        return JSONResponse(content={
            "agents": [
                code_agent.get_info(),
                dev_agent.get_info()
            ]
        })

    return app