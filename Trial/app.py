from flask import Flask, render_template, request, redirect, url_for, session, send_file
from db_config import get_db_connection
from datetime import datetime
import pandas as pd
import io

app = Flask(__name__)
app.secret_key = 'super_secret_attendance_key_change_me'
#-----------------------------------------------------------------------------------------------------------------------------------------------
def process_attendance(rows):
    """
    Groups raw punch data by employee and date to calculate first 'In', 
    last 'Out', total hours worked, and status.
    """
    if not rows:
        return []
        
    # Group rows dynamically by employee number to handle multiple employees in results
    emp_groups = {}
    for row in rows:
        emp_no = row[0]
        if emp_no not in emp_groups:
            emp_groups[emp_no] = {'name': row[1], 'dept': row[2], 'desg': row[3], 'punches': []}
        
        punch_time = row[4]
        if isinstance(punch_time, str):
            clean_time = punch_time.split('.')[0]
            try:
                punch_time = datetime.strptime(clean_time, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                continue 
        if punch_time:
            emp_groups[emp_no]['punches'].append(punch_time)

    records = []
    
    for emp_no, info in emp_groups.items():
        daily_punches = {}
        for punch in info['punches']:
            date_str = punch.strftime('%Y-%m-%d')
            if date_str not in daily_punches:
                daily_punches[date_str] = []
            daily_punches[date_str].append(punch)

        for date_str, punches in daily_punches.items():
            punches.sort()
            in_time = punches[0].strftime('%H:%M:%S')
            out_time = punches[-1].strftime('%H:%M:%S') if len(punches) > 1 else "N/A"
            
            if len(punches) > 1:
                duration = punches[-1] - punches[0]
                hours, remainder = divmod(duration.seconds, 3600)
                minutes, _ = divmod(remainder, 60)
                total_time = f"{hours}h {minutes}m"
            else:
                total_time = "N/A"

            status = "P"

            records.append({
                'date': date_str, 'emp_no': emp_no, 'name': info['name'],
                'dept': info['dept'], 'desg': info['desg'], 'in_time': in_time,
                'out_time': out_time, 'total_time': total_time, 'status': status
            })
            
    # Sort final records chronologically by date
    records.sort(key=lambda x: x['date'], reverse=False)
    return records

# ----------------------------------------------------------------------------------------------------------------------------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT username FROM dbo.users WHERE username = ? AND password = ?", (username, password))
            user = cursor.fetchone()
            conn.close()
            
            if user:
                session['logged_in'] = True
                session['username'] = user[0]
                return redirect(url_for('index'))
            else:
                error = "Invalid Username or Password."
        else:
            error = "Database connection error."
            
    return render_template('login.html', error=error)

#-----------------------------------------------------------------------------------------------------------------------------------------------

from datetime import datetime
import io
import pandas as pd
from flask import render_template, request, session, redirect, url_for, send_file

@app.route('/', methods=['GET'])
def index():
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    results = None
    error_message = None
    departments = []
    designations = []

    # 1. Calculate default dates: First day of current month & Today
    today_dt = datetime.now()
    default_from = today_dt.replace(day=1).strftime('%Y-%m-%d')
    default_to = today_dt.strftime('%Y-%m-%d')

    # 2. Get values from request arguments
    from_date = request.args.get('from_date', '').strip()
    to_date = request.args.get('to_date', '').strip()
    export_action = request.args.get('export', '').strip()
    dept_id = request.args.get('department_id', '0').strip()
    desig_id = request.args.get('designation_id', '0').strip()

    if not from_date:
        from_date = default_from
    if not to_date:
        to_date = default_to

    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()
        
        # Fetch data for your Department & Designation dropdown lists
        try:
            # 1. Strip hyphens and double spaces to group 'HEAD - HR' and 'HEAD HR' as one
            cursor.execute("""
                SELECT distinct dpt.DepartmentID, CONCAT(dpt.DepartmentName, ' (',dvsn.DivisionName,')')  DepartmentName
                FROM Department dpt
                join Division dvsn on dpt.DivisionID=dvsn.DivisionID
                where dpt.IsActive=1 and dpt.IsDeleted=0
                ORDER BY DepartmentName
            """)
            departments = cursor.fetchall()
            
            # 2. Do the exact same treatment for the Designation options
            cursor.execute("""
                SELECT distinct DesignationID, DesignationName
                FROM Designation
                ORDER BY DesignationName
            """)
            designations = cursor.fetchall()
        except Exception as e:
            print(f"Dropdown normalization error: {e}")
        
        # Common Table Expression Query (Senior's design)
        sql_base = """
        ;WITH Attendance AS
        (
            SELECT
                EmployeeID,
                CAST(AttendanceDateTime AS DATE) AS AttendanceDate,
                MIN(AttendanceDateTime) AS InTime,
                MAX(AttendanceDateTime) AS OutTime
            FROM tblTAttendanceData
            GROUP BY
                EmployeeID,
                CAST(AttendanceDateTime AS DATE)
        )
        SELECT
            a.AttendanceDate,
            e.EmployeeCode,
            CONCAT_WS(' ', e.FirstName, e.MiddleName, e.LastName) AS FullName,
            dvsn.DivisionName,
            dpt.DepartmentName,
            dsgn.DesignationName,
            a.InTime,
            a.OutTime
        FROM Attendance a
        LEFT JOIN Employee e ON a.EmployeeID = e.EmployeeID
        OUTER APPLY
        (
            SELECT TOP (1) o.*
            FROM EmployeeAllocateToOrg o
            WHERE o.EmployeeID = a.EmployeeID
              AND o.EffectiveFrom <= a.InTime
            ORDER BY o.EffectiveFrom DESC
        ) org
        LEFT JOIN Department dpt ON org.DepartmentID = dpt.DepartmentID
        LEFT JOIN Designation dsgn ON org.DesignationID = dsgn.DesignationID
        LEFT JOIN Division dvsn ON org.DivisionID = dvsn.DivisionID
        WHERE a.AttendanceDate BETWEEN ? AND ?
          AND dpt.DepartmentID = case when ? = 0 then dpt.DepartmentID else ? end 
          AND dsgn.DesignationID = case when ? = 0 then dsgn.DesignationID else ? end
        """
        
        params = [
            from_date, 
            to_date, 
            int(dept_id), 
            int(dept_id), 
            int(desig_id), 
            int(desig_id)
        ]
        full_sql = sql_base + " ORDER BY a.AttendanceDate ASC, e.EmployeeCode ASC"
        
        try:
            cursor.execute(full_sql, params)
            columns = [column[0] for column in cursor.description]
            raw_rows = cursor.fetchall()
            
            processed_records = []
            for row in raw_rows:
                row_dict = dict(zip(columns, row))
                
                if row_dict.get('AttendanceDate'):
                    row_dict['AttendanceDate'] = str(row_dict['AttendanceDate'])
                
                if row_dict.get('InTime') and hasattr(row_dict['InTime'], 'strftime'):
                    row_dict['InTime'] = row_dict['InTime'].strftime('%H:%M:%S')
                else:
                    row_dict['InTime'] = str(row_dict['InTime']) if row_dict.get('InTime') else '-'

                if row_dict.get('OutTime') and hasattr(row_dict['OutTime'], 'strftime'):
                    row_dict['OutTime'] = row_dict['OutTime'].strftime('%H:%M:%S')
                else:
                    row_dict['OutTime'] = str(row_dict['OutTime']) if row_dict.get('OutTime') else '-'
                
                processed_records.append(row_dict)

            if processed_records:
                if export_action == 'excel':
                    df = pd.DataFrame(processed_records)
                    df = df[['AttendanceDate', 'EmployeeCode', 'FullName', 'DepartmentName', 'DesignationName', 'InTime', 'OutTime']]
                    df.columns = ['Date', 'Employee No', 'Name', 'Department', 'Designation', 'In Time', 'Out Time']
                    
                    output = io.BytesIO()
                    with pd.ExcelWriter(output, engine='openpyxl') as writer:
                        df.to_excel(writer, index=False, sheet_name='Attendance Report')
                    output.seek(0)
                    conn.close()
                    return send_file(output, download_name=f"Attendance_Report_{datetime.now().strftime('%Y%m%d')}.xlsx", as_attachment=True)
                
                results = processed_records
            else:
                error_message = "No records found matching the applied filter criteria."
        except Exception as e:
            error_message = f"Database error: {str(e)}"
        
        conn.close()
    else:
        error_message = "Database connection error."

    return render_template(
        'index.html', 
        results=results, 
        error_message=error_message, 
        from_date=from_date, 
        to_date=to_date,
        departments=departments,
        designations=designations,
        selected_dept=int(dept_id),
        selected_desig=int(desig_id)
    )

# @app.route('/', methods=['GET'])
# def index():
#     if not session.get('logged_in'):
#         return redirect(url_for('login'))

#     results = None
#     error_message = None

#     # 1. Calculate default dates: First day of current month & Today
#     today_dt = datetime.now()
#     default_from = today_dt.replace(day=1).strftime('%Y-%m-%d')
#     default_to = today_dt.strftime('%Y-%m-%d')

#     # 2. Get values from request arguments, fallback to calculated defaults if missing
#     from_date = request.args.get('from_date', '').strip()
#     to_date = request.args.get('to_date', '').strip()
#     export_action = request.args.get('export', '').strip()

#     if not from_date:
#         from_date = default_from
#     if not to_date:
#         to_date = default_to

#     conn = get_db_connection()
#     if conn:
#         cursor = conn.cursor()
        
#         # Structure CTE query block execution
#         sql_base = """
#         ;WITH Attendance AS
#         (
#             SELECT
#                 EmployeeID,
#                 CAST(AttendanceDateTime AS DATE) AS AttendanceDate,
#                 MIN(AttendanceDateTime) AS InTime,
#                 MAX(AttendanceDateTime) AS OutTime
#             FROM tblTAttendanceData
#             GROUP BY
#                 EmployeeID,
#                 CAST(AttendanceDateTime AS DATE)
#         )
#         SELECT
#             a.AttendanceDate,
#             e.EmployeeCode,
#             CONCAT_WS(' ', e.FirstName, e.MiddleName, e.LastName) AS FullName,
#             dpt.DepartmentName,
#             dsgn.DesignationName,
#             a.InTime,
#             a.OutTime
#         FROM Attendance a
#         LEFT JOIN Employee e ON a.EmployeeID = e.EmployeeID
#         OUTER APPLY
#         (
#             SELECT TOP (1) o.*
#             FROM EmployeeAllocateToOrg o
#             WHERE o.EmployeeID = a.EmployeeID
#               AND o.EffectiveFrom <= a.InTime
#             ORDER BY o.EffectiveFrom DESC
#         ) org
#         LEFT JOIN Department dpt ON org.DepartmentID = dpt.DepartmentID
#         LEFT JOIN Designation dsgn ON org.DesignationID = dsgn.DesignationID
#         LEFT JOIN Division dvsn ON org.DivisionID = dvsn.DivisionID
#         WHERE a.AttendanceDate BETWEEN ? AND ?
#         and dpt.DepartmentID = case when ? = 0 then dpt.DepartmentID else ? end AND
#         dsgn.DesignationID=case when ? = 0 then dsgn.DesignationID else ? end
#         """
        
#         # Since from_date and to_date are now guaranteed, we cleanly embed them directly
#         params = [from_date, to_date, 0,0,0,0]
#         full_sql = sql_base + " ORDER BY a.AttendanceDate ASC, a.EmployeeID ASC"
        
#         try:
#             cursor.execute(full_sql, params)
            
#             columns = [column[0] for column in cursor.description]
#             raw_rows = cursor.fetchall()
            
#             processed_records = []
#             for row in raw_rows:
#                 row_dict = dict(zip(columns, row))
                
#                 # Format things inside Python to protect Jinja from missing attribute errors
#                 if row_dict.get('AttendanceDate'):
#                     row_dict['AttendanceDate'] = str(row_dict['AttendanceDate'])
                
#                 if row_dict.get('InTime') and hasattr(row_dict['InTime'], 'strftime'):
#                     row_dict['InTime'] = row_dict['InTime'].strftime('%H:%M:%S')
#                 else:
#                     row_dict['InTime'] = str(row_dict['InTime']) if row_dict.get('InTime') else '-'

#                 if row_dict.get('OutTime') and hasattr(row_dict['OutTime'], 'strftime'):
#                     row_dict['OutTime'] = row_dict['OutTime'].strftime('%H:%M:%S')
#                 else:
#                     row_dict['OutTime'] = str(row_dict['OutTime']) if row_dict.get('OutTime') else '-'
                
#                 processed_records.append(row_dict)

#             if processed_records:
#                 if export_action == 'excel':
#                     df = pd.DataFrame(processed_records)
#                     df = df[['AttendanceDate', 'EmployeeCode', 'FullName', 'DepartmentName', 'DesignationName', 'InTime', 'OutTime']]
#                     df.columns = ['Date', 'Employee No', 'Name', 'Department', 'Designation', 'In Time', 'Out Time']
                    
#                     output = io.BytesIO()
#                     with pd.ExcelWriter(output, engine='openpyxl') as writer:
#                         df.to_excel(writer, index=False, sheet_name='Attendance Report')
#                     output.seek(0)
#                     conn.close()
#                     return send_file(output, download_name=f"Attendance_Report_{datetime.now().strftime('%Y%m%d')}.xlsx", as_attachment=True)
                
#                 results = processed_records
#             else:
#                 error_message = "No records found matching the applied date range."
#         except Exception as e:
#             error_message = f"Database query execution error: {str(e)}"
        
#         conn.close()
#     else:
#         error_message = "Database connection error."

#     # We return from_date and to_date so the template forms can read them back out
#     return render_template('index.html', results=results, error_message=error_message, from_date=from_date, to_date=to_date)

#----------------------------------------------------------------------------------------------------------------------------------------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)