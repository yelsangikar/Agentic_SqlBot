import sqlite3
import os

db_path = 'chinook.db'

def inspect_db():
    if not os.path.exists(db_path):
        print(f"Error: {db_path} not found.")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # List tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row[0] for row in cursor.fetchall()]
    print(f"Tables in {db_path}:")
    for table in tables:
        print(f"- {table}")
        
    # Show counts for a few tables to verify data
    if tables:
        for table in tables[:3]:
            cursor.execute(f"SELECT COUNT(*) FROM \"{table}\"")
            count = cursor.fetchone()[0]
            print(f"  Row count for {table}: {count}")
            
    conn.close()

if __name__ == "__main__":
    inspect_db()
