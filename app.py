from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_babel import Babel, _
import os
from google.cloud import dialogflow_v2 as dialogflow
from dotenv import load_dotenv
import time, requests, os, openai
import joblib
import numpy as np
import pandas as pd
from PyPDF2 import PdfReader
import json
from werkzeug.utils import secure_filename
import re
import googlemaps
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText




load_dotenv()

app = Flask(__name__)
app.secret_key = "your_secret_key"  # Replace with a strong secret key
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

API_KEY = os.getenv("OPENROUTER_API_KEY")

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

GMAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY")
if GMAPS_API_KEY:
    gmaps = googlemaps.Client(key=GMAPS_API_KEY)
else:
    gmaps = None
    app.logger.warning("GOOGLE_MAPS_API_KEY not set; Google Maps functionality disabled.")

EMAIL_SENDER   = 'YOUR_EMAIL'
EMAIL_PASSWORD = 'YOUR_APP_PASSWORD'  # Your Yahoo “App Password”
SMTP_SERVER    = 'SMTP_mail_server'
SMTP_PORT      = "SMTP_PORT_NUMBER"

hospitals = [
    {'id': 1, 'name': 'manipal hospital','lat': 13.0011, 'lng': 77.5639,'email': 'hospital1@gmail.com'},
    {'id': 2, 'name': 'aster cmi',  'lat': 13.0545, 'lng': 77.5916,'email': 'hospital2@gmail.com'},
    {'id': 3, 'name': 'fortis hospital','lat': 12.9882, 'lng': 77.5943,'email': 'hospital3@gmail.com'},
    {'id': 4, 'name': 'k k hospital','lat': 13.113921, 'lng': 77.575493,'email': 'hospital4gmail.com'},
]

app.config['BABEL_DEFAULT_LOCALE'] = 'en'

def get_locale():
    return session.get('language', 'en')

babel = Babel(app, locale_selector=get_locale)

@app.context_processor
def inject_get_locale():
    return dict(get_locale=get_locale)

@app.route('/set_language', methods=['POST'])
def set_language():
    language = request.json.get('language')
    if language in LANGUAGES:
        session['language'] = language
    return jsonify(success=True)


# -----------------
# Database Models
# -----------------
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    profile = db.relationship('MedicalProfile', backref='user', uselist=False)

class MedicalProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    date_of_birth = db.Column(db.String(20), nullable=False)
    blood_group = db.Column(db.String(10), nullable=False)
    allergies = db.Column(db.Text, nullable=True)
    existing_conditions = db.Column(db.Text, nullable=True)
    medications = db.Column(db.Text, nullable=True)
    emergency_contact_name = db.Column(db.String(120), nullable=False)
    emergency_contact_relationship = db.Column(db.String(50), nullable=False)
    emergency_contact_phone = db.Column(db.String(20), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class Donor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    blood_type = db.Column(db.String(10), nullable=False)
    organs = db.Column(db.String(200), nullable=False)
    contact = db.Column(db.String(200), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    hla = db.Column(db.String(100), nullable=False)

with app.app_context():
    db.create_all()

# -----------------
# Sample Data & Model Loading
# -----------------
schemes = {
    "ayushman": {
        "name": "Ayushman Bharat",
        "cardNumber": "AB-2024-1234-5678",
        "coverage": "₹5,00,000",
        "utilized": "₹75,000",
        "validTill": "31 Dec 2025",
        "status": "Active"
    },
    "state": {
        "name": "State Health Insurance",
        "cardNumber": "SHI-2024-8765-4321",
        "coverage": "₹3,00,000",
        "utilized": "₹25,000",
        "validTill": "15 Mar 2025",
        "status": "Active"
    }
}

recent_claims = [
    {"date": "15 Jan 2024", "hospital": "Apollo Hospitals", "amount": "₹45,000", "status": _("Approved")},
    {"date": "03 Dec 2023", "hospital": "Max Healthcare", "amount": "₹30,000", "status": _("Approved")},
    {"date": "28 Nov 2023", "hospital": "Fortis Hospital", "amount": "₹25,000", "status": _("Processing")}
]

upcoming_appointments = [
    {"date": "22 Feb 2024", "doctor": "Dr. Sharma", "type": _("Follow-up"), "time": "10:30 AM"},
    {"date": "28 Feb 2024", "doctor": "Dr. Patel", "type": _("Regular Checkup"), "time": "2:15 PM"}
]

# Load the trained life expectancy model
try:
    model = joblib.load("life_expectancy_model.pkl")
except Exception as e:
    model = None
    app.logger.warning(f"Could not load life_expectancy_model.pkl: {e}")


# Configuration for uploads and allowed files.
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf'}


# Make sure the uploads folder exists.
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# PDF text extraction function.
def extract_text_from_pdf(file_path):
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    return text

# Preprocess extracted text.
def preprocess_text(text):
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'Page\s+\d+\s+of\s+\d+', '', text, flags=re.IGNORECASE)
    text = re.sub(r'Scan QR code.*?authenticity', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\d{2}-[A-Za-z]{3}-\d{4}', '', text)
    text = re.sub(r'\d{2}:\d{2}', '', text)
    unwanted_phrases = [
        'This is an Electronically Authenticated Report',
        'Ref. By',
        'Barcode ID',
        'Client Name'
    ]
    for phrase in unwanted_phrases:
        text = re.sub(re.escape(phrase), '', text, flags=re.IGNORECASE)
    return text.strip()

# Function to call the Gemini API.
def call_gemini_api(processed_text):
    prompt = f"""
You are a medical report assistant. Analyze the following lab report and return structured JSON like:
{{
  "lab_values": [
    {{"parameter": "parameter name", "value": number, "range": "min-max", "status": "low/high/normal"}}
  ],
  "suggestions": ["..."],
  "risks": ["..."]
}}
Lab Report Text:
{processed_text}
"""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set in the environment variables.")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [
            {"parts": [{"text": prompt}]}
        ]
    }
    response = requests.post(url, headers=headers, json=payload)
    response.raise_for_status()

    gemini_response = response.json()
    generated_text = gemini_response["candidates"][0]["content"]["parts"][0]["text"]

    # Extract JSON from the response text.
    match = re.search(r'{[\s\S]*}', generated_text)
    if not match:
        raise ValueError("Gemini response did not contain valid JSON.")
    json_string = match.group(0)
    try:
        return json.loads(json_string)
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse Gemini JSON output: {e}")


# -----------------
# Routes
# -----------------

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get("username")
        password = request.form.get("password")
        if User.query.filter_by(username=username).first():
            flash(_("Username already exists. Please choose a different one."))
            return redirect(url_for("register"))
        new_user = User(username=username, password_hash=generate_password_hash(password))
        db.session.add(new_user)
        db.session.commit()
        flash(_("Registration successful! Please log in."))
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get("username")
        password = request.form.get("password")
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session["user_id"] = user.id
            if not user.profile:
                return redirect(url_for("medical_profile"))
            return redirect(url_for("dashboard"))
        else:
            flash(_("Invalid username or password."))
            return redirect(url_for("login"))
    return render_template("login.html")

@app.route('/logout')
def logout():
    session.pop("user_id", None)
    flash(_("Logged out successfully."))
    return redirect(url_for("login"))

@app.route('/predictor', methods=['GET'])
def predictor():
    return render_template("predictor.html")

@app.route('/predict', methods=['POST'])
def predict():
    try:
        age = float(request.form.get("Age"))
        height_cm = float(request.form.get("Height_cm"))
        weight_kg = float(request.form.get("Weight_kg"))
        bmi = weight_kg / ((height_cm / 100.0) ** 2)
        smoking = int(request.form.get("Smoking"))
        alcohol = int(request.form.get("Alcohol"))
        bp_sys = float(request.form.get("BP_Systolic"))
        bp_dia = float(request.form.get("BP_Diastolic"))
        pulse = float(request.form.get("Pulse"))
        exercise = int(request.form.get("Exercise"))
        water_intake = float(request.form.get("Water_Intake_L"))
        sleep = float(request.form.get("Sleep_Hours"))
        education = int(request.form.get("Education"))
        income = float(request.form.get("Income_INR"))
        hypertension = int(request.form.get("Hypertension"))
        diabetes = int(request.form.get("Diabetes"))
        thyroid = int(request.form.get("Thyroid"))
        mental_health = int(request.form.get("Mental_Health"))
        fatty_liver = int(request.form.get("Fatty_Liver"))

        input_data = pd.DataFrame([{
            'Age': age,
            'Height_cm': height_cm,
            'Weight_kg': weight_kg,
            'BMI': bmi,
            'Smoking': smoking,
            'Alcohol': alcohol,
            'BP_Systolic': bp_sys,
            'BP_Diastolic': bp_dia,
            'Pulse': pulse,
            'Exercise': exercise,
            'Water_Intake_L': water_intake,
            'Sleep_Hours': sleep,
            'Education': education,
            'Income_INR': income,
            'Hypertension': hypertension,
            'Diabetes': diabetes,
            'Thyroid': thyroid,
            'Mental_Health': mental_health,
            'Fatty_Liver': fatty_liver
        }])
        
        if model is None:
            raise RuntimeError("Model file 'life_expectancy_model.pkl' not found. Place the file in the project root.")
        prediction = model.predict(input_data)[0]
        prediction = np.round(prediction, 1)
        return render_template("predictor.html", prediction_text=_("Predicted Life Expectancy: %(years)s years", years=prediction))
    except Exception as e:
        return render_template("predictor.html", prediction_text=_("Error: ") + str(e))


@app.route('/medical_profile', methods=['GET', 'POST'])
def medical_profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    user = User.query.get(session["user_id"])
    profile = user.profile
    if request.method == 'POST':
        full_name = request.form.get("fullName")
        date_of_birth = request.form.get("dateOfBirth")
        blood_group = request.form.get("bloodGroup")
        allergies = request.form.get("allergies")
        existing_conditions = request.form.get("existingConditions")
        medications = request.form.get("medications")
        emergency_contact_name = request.form.get("emergencyContactName")
        emergency_contact_relationship = request.form.get("emergencyContactRelationship")
        emergency_contact_phone = request.form.get("emergencyContactPhone")
        if profile:
            profile.full_name = full_name
            profile.date_of_birth = date_of_birth
            profile.blood_group = blood_group
            profile.allergies = allergies
            profile.existing_conditions = existing_conditions
            profile.medications = medications
            profile.emergency_contact_name = emergency_contact_name
            profile.emergency_contact_relationship = emergency_contact_relationship
            profile.emergency_contact_phone = emergency_contact_phone
        else:
            profile = MedicalProfile(
                full_name=full_name,
                date_of_birth=date_of_birth,
                blood_group=blood_group,
                allergies=allergies,
                existing_conditions=existing_conditions,
                medications=medications,
                emergency_contact_name=emergency_contact_name,
                emergency_contact_relationship=emergency_contact_relationship,
                emergency_contact_phone=emergency_contact_phone,
                user_id=user.id
            )
            db.session.add(profile)
        db.session.commit()
        flash(_("Medical profile saved successfully!"))
        return redirect(url_for("dashboard"))
    return render_template("medical_profile.html", profile=profile)

@app.route('/')
def dashboard():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    user = User.query.get(session["user_id"])
    profile = user.profile
    return render_template('dashboard.html', schemes=schemes, recent_claims=recent_claims,
                           upcoming_appointments=upcoming_appointments, profile=profile)

@app.route('/verify_coverage', methods=['POST'])
def verify_coverage():
    time.sleep(1.5)
    return jsonify({
        "message": _("Coverage Verified Successfully"),
        "description": _("Your insurance coverage is active and valid.")
    })

@app.route('/submit_claim', methods=['POST'])
def submit_claim():
    hospital = request.form.get('hospital')
    amount = request.form.get('amount')
    date_of_service = request.form.get('date')
    new_claim = {"date": date_of_service, "hospital": hospital, "amount": amount, "status": _("Processing")}
    recent_claims.insert(0, new_claim)
    return jsonify({
        "message": _("Claim Submitted Successfully"),
        "description": _("Your claim has been received and is being processed.")
    })


@app.route('/book_appointment', methods=['POST'])
def book_appointment():
    doctor = request.form.get('doctor')
    appointment_date = request.form.get('appointmentDate')
    appointment_time = request.form.get('appointmentTime')
    new_appointment = {
        "date": appointment_date,
        "doctor": doctor,
        "type": _("New Appointment"),
        "time": appointment_time
    }
    upcoming_appointments.append(new_appointment)
    return jsonify({
        "message": _("Appointment Scheduled"),
        "description": _("Your appointment has been confirmed.")
    })

@app.route('/update_profile', methods=['POST'])
def update_profile():
    name = request.form.get('name')
    email = request.form.get('email')
    phone = request.form.get('phone')
    return jsonify({
        "message": _("Profile Updated"),
        "description": _("Your profile has been updated successfully.")
    })

@app.route('/ayushman_data', methods=['GET'])
def ayushman_data():
    api_url = "https://api.example.com/ayushman"  # Replace with your real API endpoint
    params = {"cardNumber": schemes["ayushman"]["cardNumber"]}
    try:
        response = requests.get(api_url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        schemes["ayushman"].update({
            "coverage": data.get("coverage", schemes["ayushman"]["coverage"]),
            "utilized": data.get("utilized", schemes["ayushman"]["utilized"]),
            "validTill": data.get("validTill", schemes["ayushman"]["validTill"]),
            "status": data.get("status", schemes["ayushman"]["status"])
        })
        return jsonify(data)
    except requests.RequestException as e:
        return jsonify({"error": _("Failed to fetch Ayushman data"), "details": str(e)}), 500

@app.route('/ambulance_tracking')
def ambulance_tracking():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template('ambulance_tracking.html')

@app.route('/predictive_response')
def predictive_response():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template('predictive_response.html')

@app.route('/community', methods=['GET'])
def community():
    # Dummy review data
    community_reviews = [
        {
            'hospital': 'Apollo Hospitals',
            'cleanliness': 4,
            'doctor': 5,
            'staff': 4,
            'pricing': 3,
            'review': 'Excellent service and friendly staff.',
            'proof': 'static/images/proof1.jpg'
        },
        {
            'hospital': 'Max Healthcare',
            'cleanliness': 3,
            'doctor': 4,
            'staff': 3,
            'pricing': 4,
            'review': 'Good experience but a bit expensive.',
            'proof': 'static/images/proof2.jpg'
        },
        {
            'hospital': 'Fortis Hospital',
            'cleanliness': 5,
            'doctor': 5,
            'staff': 5,
            'pricing': 4,
            'review': 'Outstanding care and service.',
            'proof': 'static/images/proof3.jpg'
        },
        {
            'hospital': 'Columbia Asia',
            'cleanliness': 4,
            'doctor': 4,
            'staff': 4,
            'pricing': 3,
            'review': 'Decent facility with good treatment.',
            'proof': 'static/images/proof4.jpg'
        }
    ]
    return render_template("community.html", reviews=community_reviews)

@app.route('/add_review', methods=['POST'])
def add_review():
    # Read form data (in a real app, you'd validate and save this to a database)
    hospital = request.form.get('hospital')
    cleanliness = request.form.get('cleanliness')
    doctor = request.form.get('doctor')
    staff = request.form.get('staff')
    pricing = request.form.get('pricing')
    review_text = request.form.get('review_text')
    # For the file upload, you'd normally save the file and store its path
    proof = request.files.get('proof')
    # Here, we simply simulate success
    return jsonify({'success': True, 'message': 'Review added successfully!'})

@app.route('/api/donors', methods=['GET', 'POST'])
def donors_api():
    if request.method == 'POST':
        data = request.get_json()
        # Create a new donor from JSON data
        new_donor = Donor(
            name=data.get('name'),
            age=data.get('age'),
            blood_type=data.get('blood_type'),
            organs=data.get('organs'),
            contact=data.get('contact'),
            location=data.get('location'),
            hla=data.get('hla')
        )
        db.session.add(new_donor)
        db.session.commit()
        return jsonify({"message": "Donor registered successfully!"}), 201
    else:
        # GET: Return all donors as a list of dictionaries
        donors = Donor.query.all()
        donors_list = [{
            "name": donor.name,
            "age": donor.age,
            "blood_type": donor.blood_type,
            "organs": donor.organs,
            "contact": donor.contact,
            "location": donor.location,
            "hla": donor.hla
        } for donor in donors]
        return jsonify(donors_list)

@app.route('/api/search', methods=['GET'])
def search_donors():
    location_query = request.args.get('location', '')
    hla_query = request.args.get('hla', '')
    # Simple filtering: case-insensitive match on location and HLA
    results = Donor.query.filter(
        Donor.location.ilike(f"%{location_query}%"),
        Donor.hla.ilike(f"%{hla_query}%")
    ).all()
    results_list = [{
        "name": donor.name,
        "age": donor.age,
        "blood_type": donor.blood_type,
        "organs": donor.organs,
        "contact": donor.contact,
        "location": donor.location,
        "hla": donor.hla
    } for donor in results]
    return jsonify(results_list)

# -----------------
# Route for Organ Donor Page
# -----------------
@app.route('/organ_donor')
def organ_donor():
    # Render the organ donor registration and search page.
    return render_template("organ_donor.html")

@app.route('/ambulance_booking', methods=['GET'])
def ambulance_page():
    return render_template('ambulance_booking.html', hospitals=hospitals)

# 2️⃣ POST: handle the booking API
@app.route('/ambulance_booking', methods=['POST'])
def ambulance_booking_api():
    data = request.get_json()
    hospital_id   = data.get('hospital_id')
    user_loc      = data.get('user_location')
    if hospital_id is None or user_loc is None:
        return jsonify({'error': 'hospital_id and user_location required'}), 400

    hospital = next((h for h in hospitals if h['id'] == int(hospital_id)), None)
    if not hospital:
        return jsonify({'error': 'Invalid hospital_id'}), 400

        # call Google Directions API
        if not gmaps:
                return jsonify({'error': 'Google Maps API key not configured on server.'}), 500
        res = gmaps.directions(
            (hospital['lat'], hospital['lng']),
            (user_loc['lat'], user_loc['lng']),
            mode='driving'
        )
    if not res or 'legs' not in res[0]:
        return jsonify({'error': 'Could not compute route'}), 500

    leg = res[0]['legs'][0]

    # SEND THE PROFILE EMAIL
    user_id = session.get('user_id')
    if user_id:
        profile = MedicalProfile.query.filter_by(user_id=user_id).first()
        if profile:
            try:
                send_medical_profile_email(profile, hospital['email'])
            except Exception as e:
                app.logger.error(f"Email send failed: {e}", exc_info=True)


    return jsonify({
      'message': 'Ambulance booked successfully!',
      'ETA':      leg['duration']['text'],
      'distance': leg['distance']['text']
    })


@app.route('/report_analyzer', methods=['GET', 'POST'])
def report_analyzer():
    result = None  # To store the analysis result.
    if request.method == 'POST':
        if 'report' not in request.files:
            flash("No file part")
            return redirect(request.url)
        file = request.files['report']
        if file.filename == '':
            flash("No file selected")
            return redirect(request.url)
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(file_path)
            # Extract text and preprocess it.
            raw_text = extract_text_from_pdf(file_path)
            clean_text = preprocess_text(raw_text)
            try:
                result = call_gemini_api(clean_text)
            except Exception as e:
                flash(f"Gemini API error: {e}")
                return redirect(request.url)
    return render_template("report_analyzer.html", result=result)





    # -----------------
# Drug Checker: CSV-Based Medicine Lookup
# -----------------
# Load the CSV file with correct encoding. Make optional if not present.
try:
    try:
        drug_data = pd.read_csv("drug_data.csv", encoding="utf-8")
    except UnicodeDecodeError:
        drug_data = pd.read_csv("drug_data.csv", encoding="latin1")
except FileNotFoundError:
    app.logger.warning("drug_data.csv not found; drug checker functionality will be limited.")
    drug_data = pd.DataFrame(columns=["Medicine Name"])  # empty placeholder

@app.route("/drug_checker", methods=["GET", "POST"])
def drug_checker():
    result = None
    if request.method == "POST":
        query = request.form["medicine_name"].strip().lower()
        matches = drug_data[drug_data["Medicine Name"].str.lower().str.contains(query)]
        if not matches.empty:
            result = matches.to_dict(orient="records")[0]
        else:
            result = {"error": "No data found for that medicine."}
    return render_template("drug_checker.html", result=result)

@app.route("/suggest_drug")
def suggest_drug():
    query = request.args.get("q", "").strip().lower()
    suggestions = []
    if query:
        matches = drug_data[drug_data["Medicine Name"].str.lower().str.contains(query)]
        suggestions = matches["Medicine Name"].dropna().unique().tolist()[:5]  # limit to 5
    return jsonify(suggestions)


def ask_chatbot(message):
    body = {
        "model": "qwen/qwen-2.5-72b-instruct:free",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a knowledgeable and friendly **Medical Assistant AI**. "
                    "Always give concise, accurate medical responses. "
                    "Keep replies short and easy to understand. "
                    "Highlight important medical terms or keywords using **bold**."
                )
            },
            {"role": "user", "content": message}
        ]
    }

    try:
        res = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=HEADERS, json=body)
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]
    except Exception as e:
        return f"Error: {e}"


# ✅ Route for chatbot UI (used in dashboard)
@app.route("/medical-assistant")
def medical_assistant():
    return render_template("medical_assistant.html")


# ✅ Route for AJAX chat POST requests
@app.route("/ask", methods=["POST"])
def ask():
    user_input = request.json.get("message", "")
    reply = ask_chatbot(user_input)
    return jsonify({"reply": reply})


def send_medical_profile_email(profile, to_email):
    """
    Sends the user's medical profile as plain‑text to the hospital’s email.
    """
    msg = MIMEMultipart()
    msg['Subject'] = f"Ambulance Booking – Patient Profile: {profile.full_name}"
    msg['From'] = EMAIL_SENDER
    msg['To']      = to_email

    body = f"""
    Patient Name: {profile.full_name}
    Date of Birth: {profile.date_of_birth}
    Blood Group: {profile.blood_group}

    Allergies: {profile.allergies or 'None'}
    Existing Conditions: {profile.existing_conditions or 'None'}
    Medications: {profile.medications or 'None'}

    Emergency Contact:
      • Name: {profile.emergency_contact_name}
      • Relationship: {profile.emergency_contact_relationship}
      • Phone: {profile.emergency_contact_phone}
    """
    msg.attach(MIMEText(body, 'plain'))

    # Connect via SSL
    with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT) as server:
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.send_message(msg)


if __name__ == '__main__':
    app.run(debug=True)
