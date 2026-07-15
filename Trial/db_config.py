import pyodbc

def get_db_connection():
    # Connection string tailored exactly to your SSMS settings
    conn_str = (
        r'DRIVER={ODBC Driver 17 for SQL Server};'
        r'SERVER=localhost;'
        r'DATABASE=Training_DB;'
        r'Trusted_Connection=yes;'
    )
    
    try:
        conn = pyodbc.connect(conn_str)
        return conn
    except Exception as e:
        print(f"Database connection failed: {e}")
        return None

# Test the connection if you run this file directly
if __name__ == "__main__":
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor()
        # Test query on your exact table visible in the screenshot
        cursor.execute("SELECT COUNT(*) FROM dbo.tblTAttendanceData")
        row_count = cursor.fetchone()[0]
        print(f"Successfully connected! Total rows in attendance table: {row_count}")
        connection.close()