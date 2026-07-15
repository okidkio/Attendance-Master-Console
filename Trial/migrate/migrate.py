from db_config import get_db_connection

def main():
    conn = get_db_connection()
    if not conn:
        return
        
    cursor = conn.cursor()
    
    # Ready to write your migration logic here!
    # For example, fetching the top 5 rows like your SSMS query:
    cursor.execute("SELECT TOP 5 Name, Department FROM dbo.tblTAttendanceData")
    for row in cursor.fetchall():
        print(f"Name: {row.Name}, Dept: {row.Department}")
        
    conn.close()

if __name__ == "__main__":
    main()