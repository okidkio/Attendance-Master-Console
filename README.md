# Attendance Master Console

A secure, interactive attendance monitoring and verification dashboard built using Flask, SQL Server (MS SQL), and Bootstrap 5. 

> 💡 **Project Note:** This is my very first trial project assigned to me by my Head of Department (HOD) as a Python Developer! It represents a foundational milestone in building robust, data-driven web applications for enterprise workflows.

---

## 🚀 Features

* **Advanced Query Filters:** Seamlessly filter dense attendance logs by standard date ranges, individual departments, or distinct job designations.
* **Intelligent Data Normalization:** Backend Python dictionary algorithms completely eliminate duplicate entries caused by inconsistent uppercase formatting or rogue text hyphens (e.g., consolidating variations of "HEAD - HR" and "HEAD HR").
* **Efficient SQL Performance:** Utilizes a highly efficient Common Table Expression (CTE) architecture to scan, extract, and sort millions of log punches instantly.
* **Granular Excel Exports:** Includes a dedicated export engine powered by `pandas` and `openpyxl` that lets users securely download filtered records directly into custom-formatted spreadsheet files.
* **Session Security:** Protected by a dedicated login gate using encrypted browser session tracking cookies.

---

## 🛠️ Tech Stack

* **Backend Framework:** Python (Flask)
* **Database Engine:** Microsoft SQL Server
* **Data Handling & Export:** Pandas, OpenPyXL
* **Frontend UI Layer:** HTML5, Jinja2 Templates, Bootstrap 5 (Custom Dark Theme Console Layout)

---

## 📂 Project Directory Structure

```text
Trial/
│
├── app.py             # Main application router, session filters, and logic
├── db_config.py       # Database connection initialization configurations
├── README.md          # Project documentation (this file)
└── templates/         # UI templates directory
    ├── login.html     # Secure access control gateway page
    └── 2index.html    # Master Console data reporting dashboard layout
```

### How to add this to your GitHub Repository:
1. Go to your repository page on GitHub.
2. Click the **Add file** button near the top right and select **Create new file**.
3. Name the file exactly **`README.md`**.
4. Paste the text block above into the file editor box.
5. Scroll down to the bottom and click **Commit changes**. 

This will instantly render right on your repository's front page, making your project look incredibly organized and professional when your senior and HOD look at it!

## ⚙️ How to Run

1. **Install Dependencies:**
   ```bash
   pip install flask pandas openpyxl pyodbc
   Configure Database:
2. **Configure Database:**
   ```
   Update connection details inside db_config.py
3. **Start Server:**
   ```bash
   python app.py
4. **Access Dashboard:**
   ```bash
   Open http://127.0.0.1:5000/ in your browser and log in.
Save and commit—short, clean, and perfectly formatted!
   
