import cv2
import numpy as np
import face_recognition
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, session, send_file
import pandas as pd
from fpdf import FPDF
import sys
import os

def resource_path(relative_path):
    try:
        # Check if running as bundled executable (PyInstaller)
        if getattr(sys, 'frozen', False):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.abspath(".")
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# Initialize Flask with correct template folder path
template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
app = Flask(__name__, template_folder=template_dir)
app.secret_key = "your_secret_key"

# Connect to SQLite Database
conn = sqlite3.connect("expressions.db", check_same_thread=False)
cursor = conn.cursor()

# Create Expressions Table if not exists
cursor.execute('''CREATE TABLE IF NOT EXISTS expressions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    expression TEXT,
                    date TEXT,
                    time TEXT)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE,
                    password TEXT)''')
conn.commit()

# Dummy user for login
cursor.execute("INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)", ("admin", "admin123"))
conn.commit()

@app.route('/')
def login():
    return render_template("login.html")

@app.route('/login', methods=['POST'])
def do_login():
    username = request.form['username']
    password = request.form['password']
    cursor.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
    user = cursor.fetchone()
    if user:
        session['user'] = username
        return redirect('/dashboard')
    else:
        return "Invalid credentials! Try again."

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/')
    
    # Get all table names that start with 'expressions_'
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'expressions_%' ORDER BY name DESC")
    tables = [table[0] for table in cursor.fetchall()]
    
    # Get records from the main expressions table as default
    selected_table = request.args.get('table', 'expressions')
    
    # Get records from the selected table
    cursor.execute(f"SELECT * FROM {selected_table}")
    records = cursor.fetchall()
    
    return render_template("dashboard.html", records=records, tables=tables, selected_table=selected_table)

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/')

@app.route('/export')
def export():
    selected_table = request.args.get('table', 'expressions')
    cursor.execute(f"SELECT * FROM {selected_table}")
    records = cursor.fetchall()
    df = pd.DataFrame(records, columns=['ID', 'Name', 'Expression', 'Date', 'Time'])
    df.to_excel("expressions.xlsx", index=False)
    return send_file("expressions.xlsx", as_attachment=True)

@app.route('/export_pdf', methods=['GET', 'POST'])
def export_pdf():
    try:
        # Get table and date filter if provided
        selected_table = request.args.get('table', 'expressions')
        filter_date = request.args.get('date', None)

        if filter_date:
            cursor.execute(f"SELECT * FROM {selected_table} WHERE date=?", (filter_date,))
            title_suffix = f" for {filter_date} from {selected_table}"
        else:
            cursor.execute(f"SELECT * FROM {selected_table}")
            title_suffix = f" from {selected_table}"

        records = cursor.fetchall()

        # Create PDF with improved formatting
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        # Add title with current date
        pdf.set_font("Arial", "B", 16)
        pdf.cell(200, 10, f"Facial Expression Report{title_suffix}", ln=True, align='C')
        pdf.set_font("Arial", "", 10)
        pdf.cell(200, 10, f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ln=True, align='C')
        pdf.ln(5)

        # Table header
        pdf.set_font("Arial", "B", 12)
        pdf.set_fill_color(200, 220, 255)
        pdf.cell(20, 10, "ID", 1, 0, 'C', True)
        pdf.cell(50, 10, "Name", 1, 0, 'C', True)
        pdf.cell(40, 10, "Expression", 1, 0, 'C', True)
        pdf.cell(40, 10, "Date", 1, 0, 'C', True)
        pdf.cell(30, 10, "Time", 1, 1, 'C', True)

        # Table data with alternating colors
        pdf.set_font("Arial", "", 12)
        for i, record in enumerate(records):
            # Alternate row colors
            fill = i % 2 == 0
            fill_color = (240, 240, 240) if fill else (255, 255, 255)
            pdf.set_fill_color(*fill_color)

            pdf.cell(20, 10, str(record[0]), 1, 0, 'C', fill)
            pdf.cell(50, 10, record[1], 1, 0, 'L', fill)
            pdf.cell(40, 10, record[2], 1, 0, 'C', fill)
            pdf.cell(40, 10, record[3], 1, 0, 'C', fill)
            pdf.cell(30, 10, record[4], 1, 1, 'C', fill)

        # Add summary information
        pdf.ln(5)
        pdf.set_font("Arial", "B", 12)
        pdf.cell(200, 10, f"Total Records: {len(records)}", ln=True)

        # Save PDF to a location that's guaranteed to be writable
        pdf_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "expressions.pdf")
        
        # Make sure the directory exists
        os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
        
        pdf.output(pdf_path)

        return send_file(pdf_path, as_attachment=True, download_name=f"expressions_report{title_suffix.replace(' ', '_')}.pdf")

    except Exception as e:
        return f"Error generating PDF: {str(e)}"

if __name__ == "__main__":
    app.run(debug=True)

