import streamlit as st
import pandas as pd
import openai
from sqlalchemy import create_engine, text, inspect
import pymysql
from urllib.parse import quote_plus
import re
from typing import Optional, Dict, Any
import time

# Configure page
st.set_page_config(
    page_title="HR Analytics - Natural Language to SQL",
    page_icon="👥",
    layout="wide"
)

class AuroraMySQLManager:
    def __init__(self):
        self.engine = None
        self.connection = None
        self.db_type = "mysql"
    
    def connect_to_aurora(self, db_config: Dict[str, Any]) -> bool:
        """Connect to Amazon Aurora MySQL"""
        try:
            connection_string = (
                f"mysql+pymysql://{db_config['username']}:{quote_plus(db_config['password'])}"
                f"@{db_config['host']}:{db_config['port']}/{db_config['database']}"
                f"?charset=utf8mb4&autocommit=true"
            )
            self.engine = create_engine(
                connection_string,
                pool_pre_ping=True,
                pool_recycle=3600,
                pool_size=5,
                max_overflow=10,
                echo=False
            )
            self.connection = self.engine.connect()
            result = self.connection.execute(text("SELECT VERSION() as version"))
            version = result.fetchone()[0]
            st.success(f"✅ Connected to Aurora MySQL: {version}")
            return True
        except Exception as e:
            st.error(f"Aurora MySQL connection failed: {str(e)}")
            return False

    def get_hr_schema(self) -> str:
        """Get HR dataset schema - based on your actual data"""
        return """
Database Type: Amazon Aurora MySQL
HR Analytics Database Schema:

Table: HRDataset
  - Employee_Name (VARCHAR) - Full name of employee
  - EmpID (INT) - Employee ID
  - MarriedID (INT) - Marriage status ID
  - MaritalStatusID (INT) - Marital status identifier
  - GenderID (INT) - Gender identifier
  - EmpStatusID (INT) - Employment status ID
  - DeptID (INT) - Department ID
  - PerfScoreID (INT) - Performance score ID
  - FromDiversityJobFairID (INT) - Diversity job fair indicator
  - Salary (INT) - Employee salary
  - Termd (INT) - Termination indicator
  - PositionID (INT) - Position identifier
  - Position (VARCHAR) - Job position title
  - State (VARCHAR) - State of residence
  - Zip (INT) - ZIP code
  - DOB (DATE) - Date of birth
  - Sex (VARCHAR) - Gender
  - MaritalDesc (VARCHAR) - Marital status description
  - CitizenDesc (VARCHAR) - Citizenship description
  - HispanicLatino (VARCHAR) - Hispanic/Latino indicator
  - RaceDesc (VARCHAR) - Race description
  - DateofHire (DATE) - Date of hire
  - DateofTermination (DATE) - Date of termination
  - TermReason (VARCHAR) - Termination reason
  - EmploymentStatus (VARCHAR) - Employment status
  - Department (VARCHAR) - Department name
  - ManagerName (VARCHAR) - Manager name
  - ManagerID (INT) - Manager ID
  - RecruitmentSource (VARCHAR) - Recruitment source
  - PerformanceScore (VARCHAR) - Performance score
  - EngagementSurvey (FLOAT) - Engagement survey score
  - EmpSatisfaction (INT) - Employee satisfaction score
  - SpecialProjectsCount (INT) - Number of special projects
  - LastPerformanceReview_Date (DATE) - Last performance review date
  - DaysLateLast30 (INT) - Days late in last 30 days
  - Absences (INT) - Number of absences

All queries should reference the table name 'HRDataset'.
"""

    def get_table_names(self) -> list:
        if not self.connection:
            return ["HRDataset"]
        try:
            inspector = inspect(self.engine)
            return inspector.get_table_names()
        except Exception as e:
            st.error(f"Error getting table names: {str(e)}")
            return ["HRDataset"]

    def execute_query(self, query: str) -> Optional[pd.DataFrame]:
        if not self.connection:
            st.error("No Aurora MySQL connection")
            return None
        try:
            # Remove trailing semicolon if present
            query = query.strip().rstrip(';')

            # Add LIMIT if not present
            if not re.search(r'\bLIMIT\b', query, re.IGNORECASE):
                query += " LIMIT 1000"

            start_time = time.time()
            result = pd.read_sql_query(text(query), self.connection)
            execution_time = time.time() - start_time
            st.info(f"⚡ Query executed in {execution_time:.2f} seconds")
            return result
        except Exception as e:
            st.error(f"SQL Execution Error: {str(e)}")
            return None

def generate_sql(natural_language: str, schema: str) -> str:
    """Convert natural language to SQL using OpenAI - Updated for v1.0+ API"""
    api_key = st.secrets.get("OPENAI_API_KEY") or st.session_state.get("openai_api_key")
    if not api_key:
        st.error("OpenAI API key not found. Please add it in the sidebar.")
        return ""
    
    prompt = f"""
You are a MySQL expert specializing in HR Analytics with Amazon Aurora MySQL 8.0. Convert the following natural language query to MySQL-compatible SQL.

{schema}

CRITICAL MySQL Rules:
- Use ONLY MySQL 8.0 syntax - NO PostgreSQL or SQL Server functions
- NO PERCENTILE_CONT, WITHIN GROUP, or similar functions
- For median: Use ORDER BY ... LIMIT 1 OFFSET (COUNT(*)/2)
- For percentiles: Use subqueries with ORDER BY and LIMIT/OFFSET
- Use proper MySQL date functions: DATE_ADD, DATE_SUB, DATEDIFF
- Use MySQL string functions: CONCAT, SUBSTRING, LOCATE
- Window functions: ROW_NUMBER() OVER(), RANK() OVER() are OK in MySQL 8.0
- Always test complex queries for MySQL compatibility

Natural Language Query: "{natural_language}"

MySQL Query:
"""
    
    try:
        # Updated for OpenAI v1.0+ API
        client = openai.OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=500
        )
        sql_query = response.choices[0].message.content.strip()
        sql_query = re.sub(r'```sql\n?', '', sql_query)
        sql_query = re.sub(r'```\n?', '', sql_query)
        return sql_query
    except Exception as e:
        st.error(f"Error generating SQL: {str(e)}")
        return ""

def main():
    st.title("👥 HR Analytics - Natural Language to SQL")
    st.markdown("Connect to your Aurora MySQL HR database and analyze employee data with natural language!")

    if 'aurora_db' not in st.session_state:
        st.session_state.aurora_db = AuroraMySQLManager()
        st.session_state.connected = False

    with st.sidebar:
        st.header("🔑 Configuration")
        if "openai_api_key" not in st.session_state:
            st.session_state.openai_api_key = ""
        api_key = st.text_input(
            "OpenAI API Key",
            type="password",
            value=st.session_state.openai_api_key,
            help="Enter your OpenAI API key"
        )
        if api_key:
            st.session_state.openai_api_key = api_key
        st.markdown("---")
        if st.session_state.connected:
            st.success("✅ Connected to Aurora MySQL")
            if st.button("🔌 Disconnect"):
                st.session_state.connected = False
                st.session_state.aurora_db = AuroraMySQLManager()
                st.rerun()
        else:
            st.error("❌ Not connected")

    aurora_db = st.session_state.aurora_db

    if not st.session_state.connected:
        st.header("🔌 Connect to Amazon Aurora MySQL")
        with st.form("aurora_connection"):
            col1, col2 = st.columns(2)
            with col1:
                host = st.text_input("Aurora MySQL Endpoint", placeholder="hr-db.cluster-xxxxxx.us-east-1.rds.amazonaws.com")
                port = st.number_input("Port", value=3306)
            with col2:
                database = st.text_input("Database Name", placeholder="hr_analytics")
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
            connect_button = st.form_submit_button("🔗 Connect to Aurora MySQL", type="primary")
            if connect_button:
                if not all([host, database, username, password]):
                    st.error("Please fill in all connection fields")
                else:
                    db_config = {
                        'host': host,
                        'port': port,
                        'database': database,
                        'username': username,
                        'password': password
                    }
                    with st.spinner("Connecting to Aurora MySQL..."):
                        if aurora_db.connect_to_aurora(db_config):
                            st.session_state.connected = True
                            time.sleep(1)
                            st.rerun()
    else:
        st.header("📊 HR Analytics Dashboard")
        schema = aurora_db.get_hr_schema()
        tables = aurora_db.get_table_names()
        
        with st.sidebar:
            st.header("📊 HR Database Schema")
            with st.expander("📋 Full Schema", expanded=False):
                st.text(schema)
            st.subheader("📊 Tables")
            selected_table = st.selectbox("Select table to preview:", [""] + tables)
            if selected_table:
                sample_data = aurora_db.execute_query(f"SELECT * FROM `{selected_table}` LIMIT 5")
                if sample_data is not None and len(sample_data) > 0:
                    st.subheader(f"Sample from {selected_table}")
                    st.dataframe(sample_data, use_container_width=True)
        
        st.subheader("💬 Ask Your HR Question")
        natural_query = st.text_area(
            "Enter your HR analytics question in plain English:",
            placeholder="e.g., Show me the average salary by department for active employees",
            height=120
        )
        
        if st.button("🔄 Generate & Execute SQL", type="primary"):
            if not natural_query.strip():
                st.warning("Please enter a question first!")
            elif not st.session_state.get("openai_api_key"):
                st.error("Please enter your OpenAI API key in the sidebar!")
            else:
                with st.spinner("🤖 Generating HR Analytics SQL with AI..."):
                    sql_query = generate_sql(natural_query, schema)
                
                if sql_query:
                    st.subheader("🔍 Generated MySQL Query")
                    st.code(sql_query, language="sql")
                    
                    with st.spinner("⚡ Executing query on Aurora MySQL..."):
                        results = aurora_db.execute_query(sql_query)
                    
                    if results is not None:
                        st.subheader("📊 HR Analytics Results")
                        if len(results) > 0:
                            st.dataframe(results, use_container_width=True)
                            
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Rows Returned", f"{len(results):,}")
                            with col2:
                                st.metric("Columns", len(results.columns))
                            with col3:
                                st.metric("Data Size", f"{results.memory_usage(deep=True).sum() / 1024:.1f} KB")
                            
                            csv = results.to_csv(index=False)
                            st.download_button(
                                label="📥 Download HR Report as CSV",
                                data=csv,
                                file_name=f"hr_analytics_report_{int(time.time())}.csv",
                                mime="text/csv"
                            )
                        else:
                            st.info("✅ Query executed successfully but returned no results.")
                            st.balloons()

if __name__ == "__main__":
    main()