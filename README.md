# 🏛️ TaxEase AI — Municipal Property Tax Chatbot

An intelligent, full-stack **Property Tax Management Portal** with an integrated **AI Chatbot Assistant** built using Django, Django REST Framework, and vanilla JavaScript.

---

## ✨ Features

- **🔍 Property Search Portal** — Search by Property ID or Owner Name to view tax records, invoices, and payment history.
- **🧮 Interactive Tax Calculator** — Estimate annual property tax with live sliders for area, zone, category, and construction year.
- **💳 Payment Gateway Simulator** — Simulate tax payments via Credit Card, UPI (QR Code), or Net Banking with real-time status updates.
- **🤖 AI Chatbot Assistant** — Conversational AI powered by Google Gemini (with intelligent rule-based fallback) that can retrieve property data, calculate taxes, and guide users.
- **🔐 User Authentication** — Register, login, and view your owned properties and payment receipts.
- **📱 Responsive Design** — Modern glassmorphism UI with dark theme, micro-animations, and mobile-friendly layout.

---

## 🛠️ Key Engineering & Architecture Highlights

This project was built to demonstrate robust production-grade engineering principles:
*   **AI Failover & Reliability**: Integrates Google Gemini 1.5 Flash API with a custom local rule-based regex fallback parser, ensuring the chatbot remains fully functional offline or during external API key failures.
*   **Atomic Database Transactions**: Employs Django's `transaction.atomic()` context with `select_for_update` row locks during payment simulation to prevent double-payment race conditions under concurrent client requests.
*   **Performance & CLS Mitigation**: Mitigates Cumulative Layout Shift (CLS) by rendering CSS keyframe-animated shimmer skeletons (`@keyframes`) during asynchronous REST API profile and database loading states.
*   **Cross-Site Request Forgery (CSRF) Guard**: Protects REST API endpoints against CSRF exploits by decorating page entry routes with `@ensure_csrf_cookie` to guarantee token cookie distribution on initial page load.
*   **Client-Side Markdown Parser**: Incorporates a custom vanilla JS parser that handles list items (`*`, `-`, `•`), inline code blocks, headers, and triple-backtick (```) multi-line blocks dynamically.

---

## 🏗️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python 3.10+, Django 5.2, Django REST Framework |
| **Frontend** | HTML5, Vanilla CSS3, Vanilla JavaScript (ES6+) |
| **Database** | SQLite (default) / MySQL (optional) |
| **AI Engine** | Google Gemini 1.5 Flash API (optional) |
| **Icons** | Lucide Icons |
| **Fonts** | Google Fonts (Inter, Outfit) |

---

## 📁 Project Structure

```
Property-Tax-Chatbot/
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── seed_data.py              # Pre-populates demo data
│   ├── .env                      # Environment configuration
│   ├── property_tax_project/     # Django project settings
│   │   ├── settings.py
│   │   ├── urls.py
│   │   └── wsgi.py
│   └── chatbot_app/              # Main application
│       ├── models.py             # 5 models (Property, TaxRecord, etc.)
│       ├── views.py              # 11 API views
│       ├── services.py           # Chatbot logic + tax calculation
│       ├── serializers.py        # DRF serializers
│       ├── urls.py               # 13 API routes
│       ├── admin.py              # Django admin registrations
│       └── tests.py              # 8 test cases
├── frontend/
│   ├── index.html                # Single-page application
│   └── static/
│       ├── css/index.css         # Design system (24KB)
│       └── js/index.js           # All frontend logic (38KB)
└── .gitignore
```

---

## 🚀 Setup & Installation

### Prerequisites
- Python 3.10 or higher
- pip (Python package manager)
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/Property-Tax-Chatbot.git
cd Property-Tax-Chatbot
```

### 2. Create Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
# Copy the example env file
cp .env.example .env
```

Edit `.env` and optionally add your Gemini API key:
```env
GEMINI_API_KEY=your_api_key_here
```

### 5. Run Migrations

```bash
python manage.py migrate
```

### 6. Seed Demo Data

```bash
python seed_data.py
```

### 7. Start the Server

```bash
python manage.py runserver
```

Visit: **http://127.0.0.1:8000/**

---

## 🔑 Demo Credentials

| Role | Username | Password |
|------|----------|----------|
| Admin | `admin` | `admin123` |
| Test User | `johndoe` | `password123` |

Access Django Admin: **http://127.0.0.1:8000/admin/**

---

## 📊 Sample Property Data

| Property ID | Owner | Type | Zone | 2026 Tax Status |
|------------|-------|------|------|----------------|
| PROP001 | John Doe | Residential | Zone A | Unpaid ($2,700) |
| PROP002 | Sarah Jenkins | Commercial | Zone B | Partially Paid ($2,000 due) |
| PROP003 | David Chen | Industrial | Zone C | Unpaid ($8,800) |
| PROP004 | Alice Cooper | Residential | Zone C | Fully Paid |

---

## 🧮 Tax Calculation Formula

```
Annual Tax = Area (sqft) × Base Rate × Type Multiplier × Age Factor
```

| Parameter | Values |
|-----------|--------|
| **Base Rate** | Zone A: $2.00/sqft, Zone B: $1.50/sqft, Zone C: $1.00/sqft |
| **Type Multiplier** | Residential: 1.0x, Commercial: 1.8x, Industrial: 2.2x |
| **Age Factor** | < 5 years: 1.0, 5–15 years: 0.9, > 15 years: 0.8 |

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register/` | User registration |
| POST | `/api/auth/login/` | User login |
| POST | `/api/auth/logout/` | User logout |
| GET | `/api/auth/profile/` | Get user profile & properties |
| GET | `/api/properties/?q=` | Search properties |
| GET | `/api/properties/<id>/tax-records/` | Get tax records |
| GET | `/api/properties/<id>/payment-history/` | Get payment history |
| POST | `/api/properties/calculate-tax/` | Calculate estimated tax |
| POST | `/api/payments/pay/` | Process payment |
| GET | `/api/payments/trends/` | Get user payment trends (for analytics) |
| GET | `/api/payments/receipt/<txn_id>/download/` | Stream backend transaction receipt |
| POST | `/api/chatbot/chat/` | Chat with AI assistant |

---

## 🧪 Running Tests

```bash
cd backend
python manage.py test chatbot_app
```

---

## 🤖 AI Chatbot Modes

1. **Gemini AI Mode** — Set `GEMINI_API_KEY` in `.env` for full conversational AI with context-aware responses.
2. **Offline Fallback Mode** — When no API key is set, the chatbot uses an intelligent rule-based engine that can:
   - Retrieve property tax records by ID
   - Calculate tax estimates from natural language
   - Guide users through payment procedures
   - Respond to greetings and general queries

---

## 📄 License

This project is for educational purposes.
