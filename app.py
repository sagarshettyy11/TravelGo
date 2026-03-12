"""
TravelGo — Flask + SQLite
=========================
A complete travel booking platform built with Flask + SQLite.
No AWS. No DynamoDB. No cloud account needed.
Everything runs locally — just Python.

Setup:
    pip install flask werkzeug

Run:
    python app.py

Open in browser:
    → http://127.0.0.1:5000

Demo login: demo@travelgo.in / demo123
"""

import os
import sqlite3
import uuid
import datetime
from functools import wraps
from contextlib import contextmanager

from flask import (Flask, render_template, request,
                   redirect, session, url_for)
from werkzeug.security import generate_password_hash, check_password_hash

# ─────────────────────────────────────────────────────────────
# APP CONFIG
# ─────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "travelgo-dev-secret-change-in-prod")

DB_PATH = os.path.join(os.path.dirname(__file__), "travelgo.db")

# ─────────────────────────────────────────────────────────────
# DATABASE SETUP
# ─────────────────────────────────────────────────────────────
@contextmanager
def get_db():
    """Context manager for database connections."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    """Initialize database with required tables (auto-runs on startup)."""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # CREATE users TABLE
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                email           TEXT PRIMARY KEY,
                name            TEXT NOT NULL,
                password        TEXT NOT NULL,
                created_at      TEXT NOT NULL,
                logins          INTEGER DEFAULT 0
            )
        """)
        
        # CREATE bookings TABLE
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                booking_id      TEXT PRIMARY KEY,
                email           TEXT NOT NULL,
                type            TEXT NOT NULL,
                name            TEXT NOT NULL,
                source          TEXT NOT NULL,
                dest            TEXT NOT NULL,
                dep             TEXT NOT NULL,
                arr             TEXT NOT NULL,
                duration        TEXT NOT NULL,
                seats           TEXT NOT NULL,
                seat_count      INTEGER NOT NULL,
                price_per       REAL NOT NULL,
                base            REAL NOT NULL,
                gst             REAL NOT NULL,
                convenience     REAL NOT NULL,
                total           REAL NOT NULL,
                pay_method      TEXT NOT NULL,
                reference       TEXT NOT NULL,
                pax_name        TEXT NOT NULL,
                booked_at       TEXT NOT NULL,
                date            TEXT NOT NULL,
                status          TEXT DEFAULT 'confirmed',
                FOREIGN KEY(email) REFERENCES users(email)
            )
        """)
        
        conn.commit()

        # Insert demo user if not exists
        cursor.execute("SELECT email FROM users WHERE email = ?", ("demo@travelgo.in",))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO users (email, name, password, created_at, logins)
                VALUES (?, ?, ?, ?, ?)
            """, (
                "demo@travelgo.in",
                "Demo User",
                generate_password_hash("demo123"),
                datetime.datetime.now().isoformat(),
                0
            ))
            conn.commit()
            print("[Init] Demo user created: demo@travelgo.in / demo123")


# Initialize DB on startup
init_db()

# ─────────────────────────────────────────────────────────────
# STATIC TRAVEL CATALOGUE
# ─────────────────────────────────────────────────────────────
BUS_DATA = [
    {"id":"B1","name":"Super Luxury Volvo",  "operator":"Orange Travels", "source":"Hyderabad","dest":"Bangalore","dep":"10:00 PM","arr":"06:30 AM","duration":"8h 30m","price":850, "total_seats":32,"booked":[3,7,14,20],    "type":"AC Sleeper",    "badge":"popular","amenities":["WiFi","AC","Charging","Meals"]},
    {"id":"B2","name":"Express Sleeper",      "operator":"VRL Travels",   "source":"Chennai",  "dest":"Hyderabad","dep":"09:00 PM","arr":"05:30 AM","duration":"8h 30m","price":700, "total_seats":32,"booked":[1,5,10,18,22],"type":"Non-AC Sleeper","badge":"deal",   "amenities":["AC","Charging"]},
    {"id":"B3","name":"Night Rider AC",       "operator":"SRS Travels",   "source":"Hyderabad","dest":"Chennai",  "dep":"08:30 PM","arr":"05:00 AM","duration":"8h 30m","price":780, "total_seats":40,"booked":[2,8,15],      "type":"AC Seater",     "badge":"fast",   "amenities":["AC","WiFi","Meals"]},
    {"id":"B4","name":"Platinum Sleeper",     "operator":"Parveen Travels","source":"Mumbai",  "dest":"Hyderabad","dep":"07:00 PM","arr":"07:00 AM","duration":"12h",   "price":1200,"total_seats":28,"booked":[4,9,16,23],  "type":"AC Sleeper",    "badge":"popular","amenities":["WiFi","AC","Charging","Meals","Blanket"]},
]
TRAIN_DATA = [
    {"id":"T1","name":"Rajdhani Express", "number":"12051","source":"Hyderabad","dest":"Delhi",    "dep":"06:15 AM","arr":"10:50 AM+1","duration":"28h 35m","price":1550,"total_seats":64,"booked":[2,6,13,28,44],    "classes":["1A","2A","3A"],"badge":"fast",   "amenities":["Meals","Bedroll","WiFi","Charging"]},
    {"id":"T2","name":"Shatabdi Express", "number":"12001","source":"Chennai",  "dest":"Bangalore","dep":"07:00 AM","arr":"11:55 AM",  "duration":"4h 55m", "price":950, "total_seats":78,"booked":[4,9,15,19,33,56],"classes":["CC","EC"],    "badge":"fast",   "amenities":["Meals","WiFi"]},
    {"id":"T3","name":"Duronto Express",  "number":"12285","source":"Mumbai",   "dest":"Delhi",    "dep":"11:00 PM","arr":"10:10 AM+1","duration":"11h 10m","price":1800,"total_seats":50,"booked":[1,7,22,38],       "classes":["1A","2A","3A"],"badge":"popular","amenities":["Meals","Bedroll","Charging","WiFi"]},
    {"id":"T4","name":"Garib Rath Express","number":"12909","source":"Delhi",   "dest":"Hyderabad","dep":"04:00 PM","arr":"08:30 AM+1","duration":"16h 30m","price":650, "total_seats":90,"booked":[3,11,25,40,68],   "classes":["3A","SL"],    "badge":"deal",   "amenities":["Charging"]},
]
FLIGHT_DATA = [
    {"id":"F1","name":"IndiGo 6E 203",   "airline":"IndiGo",   "source":"Hyderabad","src_code":"HYD","dest":"Dubai",    "dst_code":"DXB","dep":"02:00 AM","arr":"04:30 AM",  "duration":"3h 30m","price":8500, "total_seats":180,"booked":[1,8,12,44,77,100],"stop":"Non-Stop","badge":"fast",   "amenities":["USB","Snacks"]},
    {"id":"F2","name":"Air India AI 102","airline":"Air India","source":"Delhi",    "src_code":"DEL","dest":"Singapore","dst_code":"SIN","dep":"11:30 PM","arr":"07:15 AM+1","duration":"5h 45m","price":9500, "total_seats":200,"booked":[3,11,16,20,88,144],"stop":"Non-Stop","badge":"popular","amenities":["Meals","WiFi","Blanket","USB"]},
    {"id":"F3","name":"Emirates EK 510", "airline":"Emirates", "source":"Mumbai",   "src_code":"BOM","dest":"London",   "dst_code":"LHR","dep":"03:15 AM","arr":"08:55 AM",  "duration":"9h 40m","price":42000,"total_seats":350,"booked":[5,22,66,110,200],  "stop":"Non-Stop","badge":"popular","amenities":["Meals","WiFi","Blanket","Lounge"]},
    {"id":"F4","name":"SpiceJet SG 8765","airline":"SpiceJet", "source":"Chennai",  "src_code":"MAA","dest":"Bangkok",  "dst_code":"BKK","dep":"09:45 AM","arr":"02:30 PM",  "duration":"3h 45m","price":7200, "total_seats":150,"booked":[2,18,45,90],        "stop":"Non-Stop","badge":"deal",   "amenities":["USB","Snacks"]},
]
HOTEL_DATA = [
    {"id":"H1","name":"Grand Palace Hotel",    "city":"Chennai",  "source":"Chennai",  "dest":"Chennai",  "type":"Luxury",  "stars":5,"price":4200,"rating":4.8,"booked":[],"total_seats":20,"dep":"12:00 PM","arr":"11:00 AM","duration":"1 Night","amenities":["Pool","Spa","WiFi","Restaurant","Gym","Parking"],    "img":"https://images.unsplash.com/photo-1568084680786-a84f91d1153c?q=80&w=800&auto=format&fit=crop"},
    {"id":"H2","name":"Budget Inn Express",    "city":"Hyderabad","source":"Hyderabad","dest":"Hyderabad","type":"Budget",  "stars":3,"price":1500,"rating":4.1,"booked":[],"total_seats":30,"dep":"02:00 PM","arr":"12:00 PM","duration":"1 Night","amenities":["WiFi","Parking","AC"],                                  "img":"https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?q=80&w=800&auto=format&fit=crop"},
    {"id":"H3","name":"Beachside Resort & Spa","city":"Goa",      "source":"Goa",      "dest":"Goa",      "type":"Resort",  "stars":5,"price":8500,"rating":4.9,"booked":[],"total_seats":15,"dep":"02:00 PM","arr":"11:00 AM","duration":"1 Night","amenities":["Beach Access","Pool","Spa","WiFi","Bar","Restaurant"],  "img":"https://images.unsplash.com/photo-1602002418082-a4443e081dd1?q=80&w=800&auto=format&fit=crop"},
    {"id":"H4","name":"Metro Business Hotel",  "city":"Mumbai",   "source":"Mumbai",   "dest":"Mumbai",   "type":"Business","stars":4,"price":3200,"rating":4.5,"booked":[],"total_seats":40,"dep":"12:00 PM","arr":"12:00 PM","duration":"1 Night","amenities":["WiFi","Conference Room","Gym","Restaurant","Laundry"],  "img":"https://images.unsplash.com/photo-1578683010236-d716f9a3f461?q=80&w=800&auto=format&fit=crop"},
]
ALL_SERVICES = {s["id"]: s for s in BUS_DATA + TRAIN_DATA + FLIGHT_DATA + HOTEL_DATA}


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────
def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def calc_total(price, seat_count):
    base = price * seat_count
    gst  = round(base * 0.05)
    return {"base": base, "gst": gst, "convenience": 50, "total": base + gst + 50}


def gen_booking_id():
    return "TG" + uuid.uuid4().hex[:5].upper()


def _stype(sid):
    return {"B": "bus", "T": "train", "F": "flight", "H": "hotel"}.get(sid[0], "bus")





@app.template_filter("inr")
def inr_filter(value):
    try:
        return "₹{:,.0f}".format(float(value))
    except Exception:
        return f"₹{value}"


# ─────────────────────────────────────────────────────────────
# AUTH ROUTES
# ─────────────────────────────────────────────────────────────
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name  = request.form.get("name",  "").strip()
        email = request.form.get("email", "").strip().lower()
        pwd   = request.form.get("password", "")
        pwd2  = request.form.get("password2", "")

        if not name or not email or not pwd:
            return render_template("register.html", error="All fields are required.")
        if pwd != pwd2:
            return render_template("register.html", error="Passwords do not match.")
        if len(pwd) < 6:
            return render_template("register.html", error="Password must be at least 6 characters.")

        with get_db() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("SELECT email FROM users WHERE email = ?", (email,))
                if cursor.fetchone():
                    return render_template("register.html", error="Email already registered.")

                cursor.execute("""
                    INSERT INTO users (email, name, password, created_at, logins)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    email,
                    name,
                    generate_password_hash(pwd),
                    datetime.datetime.now().isoformat(),
                    0
                ))
                conn.commit()
            except Exception as e:
                return render_template("register.html", error=f"Database error: {str(e)}")

        session["user"] = email
        session["name"] = name
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pwd   = request.form.get("password", "")

        with get_db() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
                user = cursor.fetchone()
            except Exception as e:
                return render_template("login.html", error=f"Database error: {str(e)}")

        if not user:
            return render_template("login.html", error="Invalid email or password.")

        stored = user["password"]
        # Support hashed (new) AND plain-text (legacy) passwords
        if stored.startswith("pbkdf2:") or stored.startswith("scrypt:"):
            valid = check_password_hash(stored, pwd)
        else:
            valid = (stored == pwd)
            if valid:
                # Auto-upgrade plain-text to hashed
                with get_db() as conn:
                    try:
                        cursor = conn.cursor()
                        cursor.execute(
                            "UPDATE users SET password = ? WHERE email = ?",
                            (generate_password_hash(pwd), email)
                        )
                        conn.commit()
                    except Exception:
                        pass

        if not valid:
            return render_template("login.html", error="Invalid email or password.")

        # Update login count
        with get_db() as conn:
            try:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE users SET logins = logins + 1 WHERE email = ?",
                    (email,)
                )
                conn.commit()
            except Exception:
                pass

        session["user"] = email
        session["name"] = user["name"]
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# ─────────────────────────────────────────────────────────────
# TRAVEL LISTING
# ─────────────────────────────────────────────────────────────
@app.route("/bus")
def bus():    return render_template("bus.html",    buses=BUS_DATA)

@app.route("/train")
def train():  return render_template("train.html",  trains=TRAIN_DATA)

@app.route("/flight")
def flight(): return render_template("flight.html", flights=FLIGHT_DATA)

@app.route("/hotel")
def hotel():  return render_template("hotel.html",  hotels=HOTEL_DATA)


# ─────────────────────────────────────────────────────────────
# BOOKING FLOW
# ─────────────────────────────────────────────────────────────
@app.route("/seat/<service_id>")
@login_required
def seat(service_id):
    svc = ALL_SERVICES.get(service_id)
    if not svc:
        return redirect(url_for("home"))
    return render_template("seat.html", svc=svc)


@app.route("/book", methods=["POST"])
@login_required
def book():
    service_id = request.form.get("service_id", "")
    seats_raw  = request.form.get("seats", "")
    svc = ALL_SERVICES.get(service_id)
    if not svc or not seats_raw:
        return redirect(url_for("home"))

    seats   = [int(s) for s in seats_raw.split(",") if s.strip().isdigit()]
    pricing = calc_total(svc["price"], len(seats))

    session["booking_flow"] = {
        "service_id":   service_id,
        "service_name": svc["name"],
        "stype":        _stype(service_id),
        "source":       svc.get("source") or svc.get("city"),
        "dest":         svc.get("dest")   or svc.get("city"),
        "dep":          svc["dep"],
        "arr":          svc["arr"],
        "duration":     svc["duration"],
        "seats":        seats,
        "price_per":    svc["price"],
        **pricing,
    }
    return redirect(url_for("payment"))


@app.route("/payment", methods=["GET", "POST"])
@login_required
def payment():
    bf = session.get("booking_flow")
    if not bf:
        return redirect(url_for("home"))

    if request.method == "POST":
        method    = request.form.get("method", "UPI")
        reference = request.form.get("reference", "").strip()
        pax_name  = request.form.get("pax_name", session.get("name","")).strip()

        if not reference or not pax_name:
            return render_template("payment.html", bf=bf,
                                   error="Please fill in all required fields.")

        now        = datetime.datetime.now()
        booking_id = gen_booking_id()

        booking = {
            "booking_id":  booking_id,
            "email":       session["user"],
            "type":        bf["stype"].capitalize(),
            "name":        bf["service_name"],
            "source":      bf["source"],
            "dest":        bf["dest"],
            "dep":         bf["dep"],
            "arr":         bf["arr"],
            "duration":    bf["duration"],
            "seats":       ", ".join(str(s) for s in bf["seats"]),
            "seat_count":  len(bf["seats"]),
            "price_per":   bf["price_per"],
            "base":        bf["base"],
            "gst":         bf["gst"],
            "convenience": bf["convenience"],
            "total":       bf["total"],
            "pay_method":  method,
            "reference":   reference,
            "pax_name":    pax_name,
            "booked_at":   now.isoformat(),
            "date":        now.strftime("%d %b %Y"),
            "status":      "confirmed",
        }

        with get_db() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("""
                    INSERT INTO bookings (
                        booking_id, email, type, name, source, dest,
                        dep, arr, duration, seats, seat_count, price_per,
                        base, gst, convenience, total, pay_method, reference,
                        pax_name, booked_at, date, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    booking["booking_id"],
                    booking["email"],
                    booking["type"],
                    booking["name"],
                    booking["source"],
                    booking["dest"],
                    booking["dep"],
                    booking["arr"],
                    booking["duration"],
                    booking["seats"],
                    booking["seat_count"],
                    booking["price_per"],
                    booking["base"],
                    booking["gst"],
                    booking["convenience"],
                    booking["total"],
                    booking["pay_method"],
                    booking["reference"],
                    booking["pax_name"],
                    booking["booked_at"],
                    booking["date"],
                    booking["status"],
                ))
                conn.commit()
            except Exception as e:
                return render_template("payment.html", bf=bf,
                                       error=f"Booking failed: {str(e)}")

        session["last_booking"] = booking
        session.pop("booking_flow", None)
        return redirect(url_for("ticket"))

    return render_template("payment.html", bf=bf)


@app.route("/ticket")
@login_required
def ticket():
    bk = session.get("last_booking")
    if not bk:
        return redirect(url_for("dashboard"))
    return render_template("ticket.html", bk=bk)


# ─────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────
@app.route("/dashboard")
@login_required
def dashboard():
    with get_db() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                "SELECT * FROM bookings WHERE email = ? AND status != 'cancelled' ORDER BY booked_at DESC",
                (session["user"],)
            )
            rows = cursor.fetchall()
            bookings = [dict(row) for row in rows]
        except Exception as e:
            print(f"[Dashboard] Error: {e}")
            bookings = []

    total_spent = sum(b.get("total", 0) for b in bookings)
    cities      = len({c for b in bookings for c in [b.get("source",""), b.get("dest","")]})

    return render_template("dashboard.html",
        name=session.get("name", "Traveler"),
        bookings=bookings,
        total_spent=total_spent,
        cities=cities,
    )


@app.route("/cancel/<booking_id>", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    with get_db() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                "UPDATE bookings SET status = 'cancelled' WHERE booking_id = ? AND email = ?",
                (booking_id, session["user"])
            )
            conn.commit()
        except Exception as e:
            print(f"[Cancel] {e}")
    
    return redirect(url_for("dashboard") + "?cancelled=1")


# ─────────────────────────────────────────────────────────────
# RUN
# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  TravelGo — Flask + SQLite")
    print(f"  Database   : {DB_PATH}")
    print(f"  Users      : SQLite table 'users'")
    print(f"  Bookings   : SQLite table 'bookings'")
    print(f"  URL        : http://127.0.0.1:5000")
    print("=" * 60 + "\n")
    app.run(host="127.0.0.1", port=5000, debug=False)
