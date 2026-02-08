import os
import asyncio
import sys
import json
import logging
from typing import List, Dict, Any
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import AsyncOpenAI
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

import datetime

# Set up OpenAI client
client = AsyncOpenAI()

logger = logging.getLogger(__name__)

class SQLAgentMCP:
    def __init__(self, db_path: str):
        # Use the current python executable to ensure we use the same environment
        python_executable = sys.executable
        server_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_sqlite_server.py")
        
        self.server_params = StdioServerParameters(
            command=python_executable,
            args=[server_script],
            env=os.environ.copy()
        )
        self.model = "gpt-4o-mini"
        self.log_file = "observations.jsonl"

    def _calculate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """
        Calculate cost for gpt-4o-mini.
        Input: $0.15 / 1M tokens
        Output: $0.60 / 1M tokens
        """
        input_cost = (prompt_tokens / 1_000_000) * 0.15
        output_cost = (completion_tokens / 1_000_000) * 0.60
        return input_cost + output_cost

    def _log_observation(self, question: str, answer: str, metrics: Dict[str, Any]):
        entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "question": question,
            "answer": answer,
            "metrics": metrics
        }
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def _extract_chart_markdown(self, tool_output: str) -> str | None:
        if not tool_output:
            return None
        if tool_output.strip().startswith("![") and "](" in tool_output:
            return tool_output.strip()
        return None

    async def run_sales_dashboard(self) -> str:
        dashboard_items = [
            {
                "title": "Revenue by Month",
                "query_type": "trend",
                "sql": (
                    "SELECT strftime('%Y-%m', InvoiceDate) AS Month, "
                    "ROUND(SUM(Total), 2) AS Revenue "
                    "FROM invoices "
                    "GROUP BY Month "
                    "ORDER BY Month"
                )
            },
            {
                "title": "Top Customers by Revenue",
                "query_type": "ranking",
                "sql": (
                    "SELECT c.FirstName || ' ' || c.LastName AS Customer, "
                    "ROUND(SUM(i.Total), 2) AS Revenue "
                    "FROM invoices i "
                    "JOIN customers c ON i.CustomerId = c.CustomerId "
                    "GROUP BY c.CustomerId "
                    "ORDER BY Revenue DESC "
                    "LIMIT 10"
                )
            },
            {
                "title": "Revenue by Country",
                "query_type": "distribution",
                "sql": (
                    "SELECT BillingCountry AS Country, "
                    "ROUND(SUM(Total), 2) AS Revenue "
                    "FROM invoices "
                    "GROUP BY BillingCountry "
                    "ORDER BY Revenue DESC "
                    "LIMIT 10"
                )
            },
            {
                "title": "Revenue by Genre",
                "query_type": "comparison",
                "sql": (
                    "SELECT g.Name AS Genre, "
                    "ROUND(SUM(ii.UnitPrice * ii.Quantity), 2) AS Revenue "
                    "FROM invoice_items ii "
                    "JOIN tracks t ON ii.TrackId = t.TrackId "
                    "JOIN genres g ON t.GenreId = g.GenreId "
                    "GROUP BY g.GenreId "
                    "ORDER BY Revenue DESC "
                    "LIMIT 10"
                )
            }
        ]

        generated_charts: List[str] = []
        async with stdio_client(self.server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                for item in dashboard_items:
                    try:
                        sql_result = await session.call_tool("execute_sql", arguments={"query": item["sql"]})
                        data_string = sql_result.content[0].text
                        if "Error" in data_string or "no results" in data_string.lower():
                            continue

                        viz_result = await session.call_tool(
                            "visualize_result",
                            arguments={
                                "data_string": data_string,
                                "title": item["title"],
                                "query_type": item["query_type"],
                                "engine": "matplotlib"
                            }
                        )
                        chart_markdown = self._extract_chart_markdown(viz_result.content[0].text)
                        if chart_markdown:
                            generated_charts.append(chart_markdown)
                    except Exception as e:
                        logger.error(f"Dashboard item failed: {item['title']} -> {str(e)}")

        summary = "Sales dashboard generated with key revenue breakdowns."
        bullets = [
            "Monthly revenue trend to spot seasonality.",
            "Top 10 customers by total spend.",
            "Revenue distribution across top countries.",
            "Top genres by sales volume."
        ]

        response = summary + "\n" + "\n".join([f"- {b}" for b in bullets])
        if generated_charts:
            response += "\n\n" + "\n\n".join(generated_charts)
        return response

    async def run_query(self, user_question: str) -> Dict[str, Any]:
        start_time = datetime.datetime.now()
        prompt_tokens = 0
        completion_tokens = 0

        question_lower = user_question.lower()
        if "dashboard" in question_lower and ("sales" in question_lower or "revenue" in question_lower):
            # Dashboard logic (simplified for now, assumes fixed cost/tokens or minimal tracking)
            # For accurate tracking, we'd need to track tokens in run_sales_dashboard too.
            # Here we just track latency.
            answer = await self.run_sales_dashboard()
            end_time = datetime.datetime.now()
            latency = (end_time - start_time).total_seconds()
            
            # Estimate tokens for dashboard (placeholders)
            # A real implementation would track every call within run_sales_dashboard
            prompt_tokens = 500  
            completion_tokens = 1000
            cost = self._calculate_cost(prompt_tokens, completion_tokens)

            metrics = {
                "latency_seconds": latency,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
                "total_cost": cost
            }

            self._log_observation(user_question, answer, metrics)
            return {"answer": answer, "metrics": metrics}

        async with stdio_client(self.server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                
                # Get tools from MCP server
                mcp_tools = await session.list_tools()
                openai_tools = []
                for tool in mcp_tools.tools:
                    # Basic conversion of MCP tool schema to OpenAI tool schema
                    openai_tools.append({
                        "type": "function",
                        "function": {
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": tool.inputSchema
                        }
                    })

                messages = [
                    {"role": "system", "content": """You are a professional SQL expert. Your goal is to answer user questions by generating and executing SQL queries against a SQLite database.
                    
                    CRITICAL RULES:
                    1. ALWAYS use `list_tables` first. DO NOT assume the schema exists.
                    2. After identifying relevant tables, use `get_table_schema` to understand their columns.
                    3. If you need to join tables, use `get_related_tables` to find the foreign key relationships.
                    4. Only use the `execute_sql` tool for data retrieval.
                    5. If a query for a specific entity (like a track or artist) returns no results in one table, ALWAYS check other likely tables (e.g., if it's not in 'albums', check 'tracks').
                    6. Be diligent: use `LIKE` with case-insensitive searches if an exact match fails.
                    7. FORMATTING: 
                       - Use **bullet points** for each item in a list.
                       - Use a **NEW LINE** for every bullet point.
                       - Keep explanations concise.
                    8. VISUALIZATION MANDATE: You MUST call `visualize_result` for any data involving rankings, trends, distributions, comparisons, or correlations.
                    9. CHART INTELLIGENCE: When calling `visualize_result`, set `query_type` to one of:
                       - ranking, trend, distribution, correlation, comparison
                       The tool maps these to the correct chart type.
                    10. DASHBOARD MODE: If the user asks for a dashboard, generate 3-4 charts by running multiple queries.
                    11. FINAL RESPONSE:
                       - Provide a short summary.
                       - Provide bullet points."""}
                ]
                messages.append({"role": "user", "content": user_question})
                
                logger.info(f"Question: {user_question}")
                
                # Track generated charts
                generated_charts: List[str] = []
                
                # Iterative reasoning loop (Max 10 steps)
                for i in range(10):
                    response = await client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        # Add Temperature to allow for slightly more diverse reasoning if needed
                        temperature=0,
                        tools=openai_tools,
                        tool_choice="auto"
                    )
                    
                    if response.usage:
                        prompt_tokens += response.usage.prompt_tokens
                        completion_tokens += response.usage.completion_tokens
                    
                    assistant_message = response.choices[0].message
                    messages.append(assistant_message)

                    if not assistant_message.tool_calls:
                        final_response = assistant_message.content or ""

                        is_dashboard = "dashboard" in question_lower
                        if generated_charts:
                            for chart_markdown in generated_charts:
                                if chart_markdown not in final_response:
                                    final_response += "\n\n" + chart_markdown

                        return self._finalize_response(user_question, final_response, generated_charts, start_time, prompt_tokens, completion_tokens)

                    # Execute tool calls
                    for tool_call in assistant_message.tool_calls:
                        tool_name = tool_call.function.name
                        tool_args = json.loads(tool_call.function.arguments)
                        
                        logger.info(f"Step {i+1} -> Calling Tool: {tool_name} with {tool_args}")
                        
                        try:
                            result = await session.call_tool(tool_name, arguments=tool_args)
                            tool_output = result.content[0].text
                            
                            # Track visualization results
                            if tool_name == "visualize_result":
                                chart_markdown = self._extract_chart_markdown(tool_output)
                                if chart_markdown:
                                    generated_charts.append(chart_markdown)
                                    logger.info("Chart tracked")
                        except Exception as e:
                            tool_output = f"Error calling tool: {str(e)}"
                            logger.error(f"Tool Error: {str(e)}")
                        
                        logger.info(f"Step {i+1} <- Tool Result: {tool_output[:200]}...")
                        
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": tool_name,
                            "content": tool_output
                        })

                # If we reach max iterations, still append charts if any were generated
                final_response = "Error: Maximum iteration limit reached."
                for chart_markdown in generated_charts:
                    final_response += "\n\n" + chart_markdown
                
                return self._finalize_response(user_question, final_response, generated_charts, start_time, prompt_tokens, completion_tokens)

    def _finalize_response(self, question: str, answer: str, charts: List[str], start_time: datetime.datetime, prompt_tokens: int, completion_tokens: int) -> Dict[str, Any]:
        # Ensure charts are in the answer
        for chart in charts:
             if chart not in answer:
                 answer += "\n\n" + chart
        
        end_time = datetime.datetime.now()
        latency = (end_time - start_time).total_seconds()
        cost = self._calculate_cost(prompt_tokens, completion_tokens)
        
        metrics = {
            "latency_seconds": latency,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "total_cost": cost
        }
        
        self._log_observation(question, answer, metrics)
        return {"answer": answer, "metrics": metrics}

async def main():
    agent = SQLAgentMCP("chinook.db")
    
    questions = [
        "How many tracks are there in the database?",
        "Who are the top 5 customers by revenue?",
        "Visualize the distribution of tracks across genres using a bar chart.",
        "Show the trend of invoice totals by month for the year 2012."
    ]
    
    for q in questions:
        print("\n" + "="*50)
        result = await agent.run_query(q)
        print(f"\nFinal Answer: {result['answer']}")
        print(f"Metrics: {result['metrics']}")

if __name__ == "__main__":
    import sys
    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY environment variable not set.")
        sys.exit(1)
    asyncio.run(main())
