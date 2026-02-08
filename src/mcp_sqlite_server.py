import sqlite3
import os
import uuid
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP server
mcp = FastMCP("SQLite Explorer")

# Get the directory of the current script
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "chinook.db")

def get_db_connection():
    """Create a read-only database connection."""
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn

@mcp.tool()
def list_tables() -> str:
    """List all available tables in the database."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        tables = [row["name"] for row in cursor.fetchall()]
        return f"Available Tables: {', '.join(tables)}"

@mcp.tool()
def get_table_schema(table_names: list[str]) -> str:
    """
    Get the schema (columns, types, and primary keys) for the specified tables.
    Args:
        table_names: A list of table names to retrieve schemas for.
    """
    schemas = []
    with get_db_connection() as conn:
        cursor = conn.cursor()
        for table in table_names:
            cursor.execute(f"PRAGMA table_info(\"{table}\");")
            columns = cursor.fetchall()
            schema_str = f"Table: {table}\n"
            schema_str += "Columns:\n"
            for col in columns:
                schema_str += f"  - {col['name']} ({col['type']})"
                if col['pk']:
                    schema_str += " [PRIMARY KEY]"
                schema_str += "\n"
            schemas.append(schema_str)
    return "\n".join(schemas)

@mcp.tool()
def get_related_tables(table_name: str) -> str:
    """
    Get the tables related to a specific table via foreign keys.
    Useful for discovering join paths.
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"PRAGMA foreign_key_list(\"{table_name}\");")
        fks = cursor.fetchall()
        if not fks:
            return f"No foreign key relationships found for table: {table_name}"
        
        related = []
        for fk in fks:
            related.append(f"Table: {table_name} -> Column: {fk['from']} references Table: {fk['table']} (Column: {fk['to']})")
        return "\n".join(related)

@mcp.tool()
def execute_sql(query: str) -> str:
    """
    Execute a SQL SELECT query and return the results.
    Only SELECT queries are allowed for safety.
    """
    query_upper = query.strip().upper()
    if not query_upper.startswith("SELECT"):
        return "Error: Only SELECT queries are allowed."
    
    # Basic protection against common dangerous keywords even in SELECT (like calling functions)
    dangerous_keywords = ["DELETE", "UPDATE", "INSERT", "DROP", "ALTER", "CREATE", "TRUNCATE"]
    for kw in dangerous_keywords:
        if kw in query_upper:
            # Check if it's a standalone keyword to avoid false positives (like 'created_at')
            import re
            if re.search(rf"\b{kw}\b", query_upper):
                return f"Error: Dangerous keyword '{kw}' detected."

    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query)
            # Limit results to 50 rows
            rows = cursor.fetchmany(50)
            if not rows:
                return "Query returned no results."
            
            # Format results
            columns = [column[0] for column in cursor.description]
            output = [", ".join(columns)]
            for row in rows:
                output.append(", ".join(str(val) for val in row))
            
            result = "\n".join(output)
            if len(rows) == 50:
                result += "\n\n(Note: Results limited to 50 rows)"
            return result
    except Exception as e:
        return f"Error executing query: {str(e)}"

def _infer_chart_type(df: pd.DataFrame, query_type: str | None, chart_type: str | None) -> str | None:
    if chart_type:
        return chart_type

    if query_type:
        query_type = query_type.strip().lower()
        mapping = {
            "ranking": "bar",
            "trend": "line",
            "distribution": "histogram",
            "correlation": "scatter",
            "comparison": "bar"
        }
        if query_type in mapping:
            return mapping[query_type]

    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    if not numeric_cols:
        return None

    if len(df) > 1 and any(col.lower() in ["date", "time", "year", "month", "day"] for col in df.columns):
        return "line"
    if len(df) <= 10:
        return "bar"
    return "line"


def _build_matplotlib_chart(df: pd.DataFrame, chart_type: str, title: str) -> str:
    text_main = "#e0e0e6"
    text_dim = "#9494a3"
    accent_primary = "#930df2"
    accent_secondary = "#4d11f2"
    bg_dark = "#0a0b16"
    bg_panel = "#15162a"

    def _style_axes(ax):
        ax.set_facecolor(bg_panel)
        ax.tick_params(axis="both", colors=text_dim, labelsize=9)
        for spine in ax.spines.values():
            spine.set_color("#2b2d44")
        ax.grid(True, axis="y", color="#2b2d44", alpha=0.35, linewidth=0.8)

    x_col = df.columns[0]
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()

    if x_col in numeric_cols and len(numeric_cols) > 1:
        numeric_cols.remove(x_col)

    if chart_type == "scatter":
        if len(numeric_cols) < 2:
            raise ValueError("Scatter requires at least two numeric columns.")
        x = df[numeric_cols[0]]
        y = df[numeric_cols[1]]
        fig, ax = plt.subplots(figsize=(8, 4.5), facecolor=bg_dark)
        ax.scatter(x, y, alpha=0.85, color=accent_primary, edgecolors="none")
        _style_axes(ax)
        ax.set_xlabel(numeric_cols[0], color=text_main)
        ax.set_ylabel(numeric_cols[1], color=text_main)
    elif chart_type == "histogram":
        if not numeric_cols:
            raise ValueError("Histogram requires a numeric column.")
        values = df[numeric_cols[0]].dropna().astype(float)
        fig, ax = plt.subplots(figsize=(8, 4.5), facecolor=bg_dark)
        ax.hist(values, bins=10, color=accent_secondary, alpha=0.85, edgecolor=bg_dark)
        _style_axes(ax)
        ax.set_xlabel(numeric_cols[0], color=text_main)
        ax.set_ylabel("Count", color=text_main)
    else:
        if not numeric_cols:
            raise ValueError("No numeric columns available for visualization.")
        x = df[x_col].astype(str).tolist()
        y = df[numeric_cols[0]].tolist()
        fig, ax = plt.subplots(figsize=(8, 4.5), facecolor=bg_dark)
        if chart_type == "line":
            ax.plot(x, y, marker="o", color=accent_primary, linewidth=2)
        else:
            ax.bar(x, y, color=accent_primary, alpha=0.9)
        _style_axes(ax)
        ax.set_xlabel(x_col, color=text_main)
        ax.set_ylabel(numeric_cols[0], color=text_main)
        ax.tick_params(axis="x", labelrotation=30)

    ax.set_title(title, color=text_main, fontsize=11, pad=10)
    fig.tight_layout()

    charts_dir = os.path.join(BASE_DIR, "src", "static", "charts")
    os.makedirs(charts_dir, exist_ok=True)
    filename = f"chart_{uuid.uuid4().hex[:8]}.png"
    filepath = os.path.join(charts_dir, filename)
    fig.savefig(filepath, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return filename


@mcp.tool()
def visualize_result(
    data_string: str,
    title: str = "Query Result",
    chart_type: str | None = None,
    query_type: str | None = None,
    engine: str = "matplotlib"
) -> str:
    """
    Generate a simple matplotlib chart image from tabular query results.
    MANDATORY for queries involving rankings (top N), trends, distributions, or comparisons.
    Args:
        data_string: EXACT string output from the execute_sql tool. DO NOT edit or format this string before passing.
        title: Descriptive title for the chart.
        chart_type: Optional chart type ('bar', 'line', 'histogram', 'scatter'). Inferred if not provided.
        query_type: Optional intent hint ('ranking', 'trend', 'distribution', 'correlation', 'comparison').
        engine: Deprecated. Kept for compatibility; matplotlib is always used.
    """
    try:
        from io import StringIO

        data_string = data_string.split("\n\n(Note:")[0]
        df = pd.read_csv(StringIO(data_string), skipinitialspace=True)

        if df.empty:
            return "Error: No data to visualize."

        df = df.head(200)

        resolved_chart_type = _infer_chart_type(df, query_type, chart_type)
        if not resolved_chart_type:
            return "Error: No numeric columns found for visualization."

        filename = _build_matplotlib_chart(df, resolved_chart_type, title)
        return f"![{title}]({filename})"
    except Exception as e:
        return f"Error generating visualization: {str(e)}"

if __name__ == "__main__":
    mcp.run()
