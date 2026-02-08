from src.mcp_sqlite_server import list_tables, get_table_schema, get_related_tables, execute_sql

def test_tools():
    print("--- Testing list_tables ---")
    tables = list_tables()
    print(f"Tables: {tables}")
    
    print("\n--- Testing get_table_schema ---")
    schema = get_table_schema(["albums", "tracks"])
    print(schema)
    
    print("\n--- Testing get_related_tables ---")
    related = get_related_tables("tracks")
    print(related)
    
    print("\n--- Testing execute_sql ---")
    result = execute_sql("SELECT Title FROM albums LIMIT 3")
    print(result)
    
    print("\n--- Testing execute_sql (Safety Check) ---")
    safety = execute_sql("DELETE FROM albums")
    print(safety)

if __name__ == "__main__":
    test_tools()
