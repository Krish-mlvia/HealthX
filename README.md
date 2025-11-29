# HealthX - Comprehensive Healthcare Management Platform

A Flask-based healthcare management system with medical profiles, ambulance booking, report analysis, drug checking, and community reviews.

## Features

- **User Authentication** - Registration and login system
- **Medical Profiles** - Store personal health information, allergies, medications, and emergency contacts
- **Dashboard** - View health insurance schemes, claims, and upcoming appointments
- **Ambulance Booking** - Book ambulances with real-time tracking and route calculation
- **Medical Assistant Chatbot** - AI-powered medical query assistant
- **Report Analyzer** - Upload and analyze medical reports (PDF) using AI
- **Drug Checker** - Search medicine information from database
- **Life Expectancy Predictor** - Predict life expectancy based on health parameters
- **Organ Donor Registry** - Register as donor and search for matches
- **Community Reviews** - Share and view hospital reviews
- **Predictive Response System** - Emergency response coordination
- **Multi-language Support** - Internationalization with Flask-Babel

## Prerequisites

- Python 3.8 or higher
- pip (Python package manager)

## Installation

1. Clone or navigate to the project directory:
```bash
cd /Users/krishmalvia/Desktop/HealthX
```

2. Create a virtual environment:
```bash
python3 -m venv .venv
```

3. Activate the virtual environment:
```bash
source .venv/bin/activate
```

4. Install required packages:
```bash
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root with the following variables:

```env
# Required for chatbot functionality
OPENROUTER_API_KEY=your_openrouter_api_key

# Required for report analyzer
GEMINI_API_KEY=your_gemini_api_key

# Required for ambulance booking with maps
GOOGLE_MAPS_API_KEY=your_google_maps_api_key

# Required for email notifications (ambulance booking)
EMAIL_SENDER=your_email@example.com
EMAIL_PASSWORD=your_app_password
SMTP_SERVER=smtp.example.com
SMTP_PORT=587
```

### Optional Data Files

Place these files in the project root if you want full functionality:

- `life_expectancy_model.pkl` - Machine learning model for life expectancy predictions
- `drug_data.csv` - Medicine database with columns: Medicine Name, Composition, Uses, Side Effects, etc.

## Running the Application

1. Activate the virtual environment (if not already active):
```bash
source .venv/bin/activate
```

2. Run the Flask application:
```bash
python app.py
```

3. Open your browser and navigate to:
```
http://127.0.0.1:5000
```

## Project Structure

```
HealthX/
├── app.py                      # Main Flask application
├── requirements.txt            # Python dependencies
├── .env                        # Environment variables (create this)
├── users.db                    # SQLite database (auto-created)
├── static/
│   ├── images/                 # Image assets
│   └── js/                     # JavaScript files
│       ├── ambulanceBooking.js
│       ├── ambulanceService.js
│       ├── chatbot.js
│       ├── community.js
│       ├── locationSearch.js
│       └── script.js
├── templates/                  # HTML templates
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── medical_profile.html
│   ├── ambulance_booking.html
│   ├── ambulance_tracking.html
│   ├── medical_assistant.html
│   ├── report_analyzer.html
│   ├── drug_checker.html
│   ├── predictive_response.html
│   ├── community.html
│   └── organ_donor.html
└── uploads/                    # PDF uploads (auto-created)
```

## Database

The application uses SQLite with the following models:

- **User** - Authentication credentials
- **MedicalProfile** - Patient health information
- **Donor** - Organ donor registry

The database is automatically created on first run.

## Features Status

### ✅ Fully Functional (No Configuration Required)
- User registration and login
- Medical profile management
- Dashboard with insurance schemes
- Community reviews
- Organ donor registry
- Basic ambulance booking page

### ⚠️ Requires Configuration
- **Medical Assistant Chatbot** - Needs `OPENROUTER_API_KEY`
- **Report Analyzer** - Needs `GEMINI_API_KEY`
- **Ambulance Route Calculation** - Needs `GOOGLE_MAPS_API_KEY`
- **Email Notifications** - Needs SMTP credentials
- **Life Expectancy Predictor** - Needs `life_expectancy_model.pkl`
- **Drug Checker** - Needs `drug_data.csv`

## API Keys

### OpenRouter API (Medical Assistant)
Get your API key from: https://openrouter.ai/

### Google Gemini API (Report Analyzer)
Get your API key from: https://ai.google.dev/

### Google Maps API (Ambulance Booking)
Get your API key from: https://console.cloud.google.com/

## Usage

1. **Register** - Create a new account at `/register`
2. **Login** - Sign in at `/login`
3. **Setup Profile** - Complete your medical profile (required after first login)
4. **Dashboard** - Access all features from the main dashboard at `/`

## Development

To run in debug mode (default):
```bash
python app.py
```

The server will automatically reload on code changes when debug mode is enabled.

## Security Notes

- Change the `app.secret_key` in `app.py` before deployment
- Never commit `.env` file or API keys to version control
- Use a production WSGI server (not Flask's built-in server) for deployment
- Consider using PostgreSQL instead of SQLite for production

## Troubleshooting

### Port already in use
```bash
# Kill existing Flask processes
pkill -f "python app.py"
```

### Missing dependencies
```bash
pip install -r requirements.txt --force-reinstall
```

### Database issues
```bash
# Delete and recreate database
rm users.db
python app.py
```

## License

This project is for educational purposes.

## Support

For issues or questions, please check the console logs for detailed error messages.
