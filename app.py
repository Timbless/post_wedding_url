import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", os.urandom(24))


def get_env_value(name, *, remove_all_spaces=False):
    value = os.environ.get(name)
    if value is None:
        return None

    cleaned = value.strip()
    if remove_all_spaces:
        cleaned = cleaned.replace(" ", "")

    return cleaned or None


# ── SMTP Configuration (Gmail + App Password) ──────────────────────────
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_EMAIL = get_env_value("SMTP_EMAIL")
SMTP_PASSWORD = get_env_value("SMTP_PASSWORD", remove_all_spaces=True)
NOTIFY_EMAIL = get_env_value("NOTIFY_EMAIL") or SMTP_EMAIL

PASSCODE = "Dudu"

# ── Event Details ───────────────────────────────────────────────────────
EVENT = {
    "date": "Saturday, April 18, 2026",
    "time": "10:00 AM - 4:00 PM, Food served at 12:00 PM",
    "restaurant": "Happy Farm",
    "address": "24400 Old Hundred Road, Dickerson, MD 20842",
    "parking": "Free parking is available in the lot behind the building.",
}


def missing_email_settings():
    missing = []
    if not SMTP_EMAIL:
        missing.append("SMTP_EMAIL")
    if not SMTP_PASSWORD:
        missing.append("SMTP_PASSWORD")
    if not NOTIFY_EMAIL:
        missing.append("NOTIFY_EMAIL")
    return missing


def get_email_settings():
    missing = missing_email_settings()
    if missing:
        missing_names = ", ".join(missing)
        raise RuntimeError(
            f"Missing email configuration: {missing_names}"
        )

    assert SMTP_EMAIL is not None
    assert SMTP_PASSWORD is not None
    assert NOTIFY_EMAIL is not None

    return SMTP_EMAIL, SMTP_PASSWORD, NOTIFY_EMAIL


# ── Helpers ─────────────────────────────────────────────────────────────
def send_email(to_addr, subject, html_body):
    """Send an HTML email via Gmail SMTP."""
    smtp_email, smtp_password, _notify_email = get_email_settings()

    msg = MIMEMultipart("alternative")
    msg["From"] = smtp_email
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
        server.starttls()
        server.login(smtp_email, smtp_password)
        server.sendmail(smtp_email, to_addr, msg.as_string())


def send_guest_details(name, email):
    """Send the detailed invitation to the guest."""
    subject = "Details for Tianyang & Hungyu's Post-Wedding Party!"
    body = f"""\
        <html>
        <body
            style="font-family:Georgia,serif;color:#333;max-width:600px;margin:auto;"
        >
      <h2 style="color:#8B5E3C;">We Can't Wait to See You, {name}! 🎉</h2>
      <p>Thank you so much for RSVPing. Here are the details:</p>
      <table style="border-collapse:collapse;width:100%;">
                <tr>
                    <td style="padding:8px;font-weight:bold;">Date</td>
                    <td style="padding:8px;">{EVENT['date']}</td>
                </tr>
                <tr>
                    <td style="padding:8px;font-weight:bold;">Time</td>
                    <td style="padding:8px;">{EVENT['time']}</td>
                </tr>
                <tr>
                    <td style="padding:8px;font-weight:bold;">Restaurant</td>
                    <td style="padding:8px;">{EVENT['restaurant']}</td>
                </tr>
                <tr>
                    <td style="padding:8px;font-weight:bold;">Address</td>
                    <td style="padding:8px;">{EVENT['address']}</td>
                </tr>
                <tr>
                    <td style="padding:8px;font-weight:bold;">Parking</td>
                    <td style="padding:8px;">{EVENT['parking']}</td>
                </tr>
      </table>
            <p style="margin-top:20px;">
                We are excited to celebrate with you over a whole roasted lamb
                feast!
            </p>
      <p>Warmly,<br><strong>Tianyang &amp; Hungyu</strong></p>
        </body>
        </html>"""
    send_email(email, subject, body)


def send_notification(name, email, guests, attending):
    """Notify the hosts about a new RSVP."""
    status = "✅ Yes" if attending else "❌ No"
    subject = f"New RSVP: {name} — {status}"
    body = f"""\
        <html>
        <body
            style="font-family:Arial,sans-serif;color:#333;max-width:600px;margin:auto;"
        >
      <h3>New RSVP Received</h3>
      <table style="border-collapse:collapse;width:100%;">
                <tr>
                    <td style="padding:6px;font-weight:bold;">Name</td>
                    <td style="padding:6px;">{name}</td>
                </tr>
                <tr>
                    <td style="padding:6px;font-weight:bold;">Email</td>
                    <td style="padding:6px;">{email}</td>
                </tr>
                <tr>
                    <td style="padding:6px;font-weight:bold;">Guests</td>
                    <td style="padding:6px;">{guests}</td>
                </tr>
                <tr>
                    <td style="padding:6px;font-weight:bold;">Attending</td>
                    <td style="padding:6px;">{status}</td>
                </tr>
      </table>
        </body>
        </html>"""
    send_email(NOTIFY_EMAIL, subject, body)


# ── Routes ──────────────────────────────────────────────────────────────
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("passcode") == PASSCODE:
            session["authenticated"] = True
            return redirect(url_for("rsvp"))
        flash("Incorrect passcode. Please try again.", "danger")
    return render_template("login.html")


@app.route("/", methods=["GET", "POST"])
@app.route("/rsvp", methods=["GET", "POST"])
def rsvp():
    if not session.get("authenticated"):
        return redirect(url_for("login"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        guests = request.form.get("guests", "1")
        attending = request.form.get("attending") == "yes"

        if not name or not email:
            flash("Please fill in your name and email.", "warning")
            return redirect(url_for("rsvp"))

        missing = missing_email_settings()
        if missing:
            app.logger.error(
                "Missing email configuration: %s",
                ", ".join(missing),
            )
            flash(
                "The RSVP was submitted, but email is not configured yet. "
                "Please set the Render environment variables and try again.",
                "warning",
            )
            return render_template(
                "thankyou.html",
                name=name,
                attending=attending,
            )

        try:
            # Always notify the hosts
            send_notification(name, email, guests, attending)

            # Send venue details only if attending
            if attending:
                send_guest_details(name, email)
        except Exception as e:
            app.logger.exception("Email send failed: %s", e)
            flash(
                "Your RSVP was noted but we had trouble sending the "
                "confirmation email. We'll follow up with you directly!",
                "warning",
            )
            return render_template(
                "thankyou.html",
                name=name,
                attending=attending,
            )

        return render_template("thankyou.html", name=name, attending=attending)

    return render_template("rsvp.html", event=EVENT)


# ── Run ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
