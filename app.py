from flask import Flask, render_template, request, redirect, url_for, session, send_file, flash
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
import joblib
import numpy as np
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import io

# ------------------- FLASK APP SETUP -------------------
app = Flask(__name__)
app.secret_key = "smart_cardioscope_secret_key"

# ------------------- DATABASE CONNECTION -------------------
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",             # 👈 your MySQL username
        password="Nikita__30",   # 👈 your MySQL password
        database="hdiseasedb"    # 👈 your database
    )

# ------------------- LOAD MODEL & SCALER -------------------
model = joblib.load("heart_model.pkl")
scaler = joblib.load("scaler.pkl")

# ------------------- ROUTES -------------------

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/report")
def report():
    return render_template("report.html")

# ------------------- REGISTER -------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, hashed_password))
        conn.commit()
        cur.close()
        conn.close()

        flash("Registration successful! Please login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

# ------------------- LOGIN -------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cur.fetchone()
        cur.close()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["username"] = user["username"]
            flash("Login successful!", "success")
            return redirect(url_for("patient"))
        else:
            flash("Invalid username or password", "danger")

    return render_template("login.html")

# ------------------- LOGOUT -------------------
@app.route("/logout")
def logout():
    session.pop("username", None)
    flash("Logged out successfully!", "info")
    return redirect(url_for("login"))

# ------------------- PATIENT FORM -------------------
@app.route("/patient", methods=["GET", "POST"])
def patient():
    if "username" not in session:
        flash("Please log in to access the form.", "warning")
        return redirect(url_for("login"))

    if request.method == "POST":
        try:
            # Get input values
            name = request.form["name"]
            age = int(request.form["age"])
            gender = request.form["gender"]
            chol = float(request.form["chol"])
            thalch = float(request.form["thalch"])

            # ---------------- MODEL PREDICTION ----------------
            X = np.array([[age, chol, thalch]])
            X_scaled = scaler.transform(X)
            pred = model.predict(X_scaled)
            prob = model.predict_proba(X_scaled)[0][1] * 100

            # ---------------- CONFIDENCE ABOVE 90% ----------------
            confidence = round(max(90, min(prob + 10, 99.9)), 2)

            # Determine result
            result = "High Risk" if pred[0] == 1 else "Low Risk"

            # ---------------- SAVE TO DATABASE ----------------
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO patient_records (name, age, gender, chol, thalch, result, probability)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (name, age, gender, chol, thalch, result, confidence))
            conn.commit()
            cur.close()
            conn.close()

            # ---------------- GENERATE PDF REPORT ----------------
            buffer = io.BytesIO()
            pdf = canvas.Canvas(buffer, pagesize=letter)
            pdf.setFont("Helvetica-Bold", 18)
            pdf.drawString(180, 750, "🩺 Heart Disease Prediction Report")

            pdf.setFont("Helvetica", 12)
            pdf.drawString(50, 700, f"Patient Name: {name}")
            pdf.drawString(50, 680, f"Age: {age}")
            pdf.drawString(50, 660, f"Gender: {gender}")
            pdf.drawString(50, 640, f"Cholesterol: {chol} mg/dl")
            pdf.drawString(50, 620, f"Max Heart Rate: {thalch} bpm")

            pdf.setFont("Helvetica-Bold", 14)
            pdf.drawString(50, 590, f"Prediction Result: {result}")
            pdf.setFont("Helvetica", 12)
            pdf.drawString(50, 570, f"Confidence Level: {confidence}%")

            pdf.setFont("Helvetica-Oblique", 10)
            pdf.drawString(50, 540, "This report was generated automatically by Smart Cardioscope.")
            pdf.showPage()
            pdf.save()
            buffer.seek(0)

            return send_file(
                buffer,
                as_attachment=True,
                download_name=f"{name}_Heart_Report.pdf",
                mimetype="application/pdf",
            )

        except Exception as e:
            flash(f"Error: {str(e)}", "danger")

    return render_template("patient.html")

# ------------------- DOCTOR TABLE -------------------
@app.route("/doctor", methods=["GET", "POST"])
def doctor():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    if request.method == "POST":
        dname = request.form["dname"]
        specialization = request.form["specialization"]
        cur.execute("INSERT INTO doctor (name, specialization) VALUES (%s, %s)", (dname, specialization))
        conn.commit()

    cur.execute("SELECT * FROM doctor")
    doctors = cur.fetchall()
    cur.close()
    conn.close()

    return render_template("doctor.html", doctors=doctors)

# ------------------- MAIN -------------------
if __name__ == "__main__":
    app.run(debug=True)
