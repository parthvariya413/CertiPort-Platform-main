from flask import Flask, render_template, request, redirect, url_for, flash, send_file, session, make_response
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from datetime import datetime
import os
import uuid
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from PIL import Image
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from PyPDF2 import PdfReader, PdfWriter

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///interns.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Email Config (suggestion: move to environment variables later)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'pvariya807@gmail.com'
app.config['MAIL_PASSWORD'] = 'vrso zdmg hkci xlhb'
app.config['MAIL_DEFAULT_SENDER'] = 'pvariya807@gmail.com'

db = SQLAlchemy(app)

# Initialize Flask-Mail
mail = Mail()
mail.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Helpers for password reset tokens
def _get_serializer():
    return URLSafeTimedSerializer(app.config['SECRET_KEY'])

# OTP generation function
def generate_otp():
    import random
    return str(random.randint(100000, 999999))

# Helper function to add cache control headers
def add_cache_headers(response):
    # If response is a string (from render_template), convert to Response object
    if isinstance(response, str):
        response = make_response(response)
    
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

# Store OTPs temporarily (in production, use Redis or database)
otp_store = {}

# Database Models
class Admin(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)

class Intern(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    subject = db.Column(db.String(100), nullable=False)
    gender = db.Column(db.String(10), default='Male')
    joining_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default='pending')
    certificate_sent = db.Column(db.Boolean, default=False)
    verification_id = db.Column(db.String(50), unique=True)

class Trainee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    course = db.Column(db.String(140), nullable=False)
    gender = db.Column(db.String(10), nullable=False)  # 'Male' or 'Female'
    joining_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default='pending')
    certificate_sent = db.Column(db.Boolean, default=False)
    verification_id = db.Column(db.String(50), unique=True)

@login_manager.user_loader
def load_user(user_id):
    return Admin.query.get(int(user_id))


def generate_certificate(intern):
    """
    Generate a certificate PDF by drawing the intern's name and details
    onto the certificate template image.
    """
    # Determine certificate type and select appropriate template
    is_trainee = hasattr(intern, 'course') and not hasattr(intern, 'subject')
    if is_trainee:
        # Prefer correct trainee template name, then legacy misspelling, then older name, then default
        candidate_templates = ['trainee.png', 'tarinee.png', 'training.png', 'demoooooo.png']
    else:
        # Try to detect any intern certificate PDF inside static regardless of (1) or spaces
        detected_pdf = None
        static_dir = 'static'
        try:
            for fname in os.listdir(static_dir):
                lower = fname.lower()
                if lower.endswith('.pdf') and 'intern' in lower and 'cert' in lower:
                    detected_pdf = fname
                    break
        except Exception:
            detected_pdf = None
        # Prefer detected PDF template, then common names, then fallback image template
        candidate_templates = ([detected_pdf] if detected_pdf else []) + [
            'intern_certificate (1).pdf',
            'intern_certificate.pdf (1)',
            'intern_certificate.pdf',
            'demoooooo.png',
        ]

    # Pick the first existing template from the candidates
    template_path = None
    for fname in candidate_templates:
        path = os.path.join('static', fname)
        if os.path.exists(path):
            template_path = path
            break
    if template_path is None:
        # As an ultimate fallback, use demoooooo.png path even if missing
        template_path = os.path.join('static', 'demoooooo.png')

    # If the template is a PDF, use overlay merge; otherwise use image-based rendering
    is_pdf_template = template_path.lower().endswith('.pdf')

    # Prepare output PDF buffer
    output = BytesIO()

    if is_pdf_template:
        # Read PDF template to get page size
        pdf_reader = PdfReader(template_path)
        base_page = pdf_reader.pages[0]
        img_width = float(base_page.mediabox.width)
        img_height = float(base_page.mediabox.height)

        # Create an overlay for drawing (we'll draw only the name for intern PDFs)
        overlay_buffer = BytesIO()
        pdf = canvas.Canvas(overlay_buffer, pagesize=(img_width, img_height))
    else:
        # Load template image and draw as background
        template_image = Image.open(template_path).convert("RGB")
        img_width, img_height = template_image.size
        pdf = canvas.Canvas(output, pagesize=(img_width, img_height))
        pdf.drawImage(ImageReader(template_image), 0, 0, width=img_width, height=img_height)

    # Helper: ordinal date like 29th June 2024
    def to_ordinal(n):
        if 10 <= n % 100 <= 20:
            return f"{n}th"
        return f"{n}{['th','st','nd','rd','th','th','th','th','th','th'][n % 10]}"

    def format_date_with_ordinal(d):
        return f"{to_ordinal(d.day)} {d.strftime('%B %Y')}"

    # Build content strings
    subject_text = getattr(intern, 'subject', None) or getattr(intern, 'course', '')
    start_text = format_date_with_ordinal(intern.joining_date)
    end_text = format_date_with_ordinal(intern.end_date)
    date_range_text = f"{start_text} to {end_text}"
    # is_trainee already determined above
    if is_trainee:
        # Trainee wording: gender-aware paragraph with program topic and date range
        gender_pronoun = "his" if getattr(intern, 'gender', 'Male').lower() == 'male' else "her"
        trainee_paragraph_text = (
            f"In recognition of {gender_pronoun} successful completion of the "
            f"{subject_text} Training Program conducted from {date_range_text}. "
            "This achievement acknowledges the participant’s dedication to continuous learning, "
            "active engagement in the training sessions, and the acquisition of essential knowledge and skills "
            "that will serve as a foundation for future academic and professional endeavors."
        )
    else:
        # Intern certificate wording (image template)
        line1 = "for successfully completing the"
        line2 = f"BroaderAi Internship Program for credits with {subject_text} hosted from"
        line3 = date_range_text

    # Text styling
    name_font = "Helvetica-Bold"
    name_size = 60
    body_font = "Helvetica"
    base_body_size = 30
    # Set text color: for intern PDF template, match the purple hue of 'OF APPRECIATION'
    # Approximate hex #3F348F -> RGB(63,52,143) -> normalized to reportlab's 0-1 range
    if is_pdf_template and not is_trainee:
        text_color_rgb = (63/255.0, 52/255.0, 143/255.0)
    else:
        text_color_rgb = (0, 0, 0)

    pdf.setFillColorRGB(*text_color_rgb)

    # Horizontal centering: keep centered for PDF template; slight right shift for image intern template
    center_x = (img_width / 2) + (0 if is_pdf_template or is_trainee else 130)

    # Center helper
    def draw_centered(text: str, y: float, font_name: str, font_size: int):
        pdf.setFont(font_name, font_size)
        pdf.drawCentredString(center_x, y, text)

    # Fit helper: reduce font size until line fits max width
    def fit_font_size_for_line(text: str, font_name: str, starting_size: int, max_width: float, min_size: int = 16) -> int:
        size = starting_size
        while size > min_size and pdf.stringWidth(text, font_name, size) > max_width:
            size -= 1
        return size

    # Fit helper: ensure all lines share the same size and fit the width
    def fit_font_size_for_all(lines, font_name: str, starting_size: int, max_width: float, min_size: int = 16) -> int:
        size = starting_size
        while size > min_size:
            if all(pdf.stringWidth(line, font_name, size) <= max_width for line in lines):
                break
            size -= 1
        return size

    # Positions (relative to page height)
    # For PDF template, adjust positions and draw custom paragraph beneath the name
    if is_pdf_template:
        name_size = 44
        # Place name just above the printed underline on the template
        name_y = img_height * 0.46
        # Paragraph settings just below underline
        body_font = "Helvetica"
        body_para_size = 16
        para_top_y = img_height * 0.395
        max_text_width = img_width * 0.78
    else:
        name_y = img_height * 0.56
        body_y_start = img_height * 0.48
        max_text_width = img_width * 0.80
    max_text_width = img_width * 0.80

    # Draw intern name
    name_size = fit_font_size_for_line(intern.name, name_font, name_size, max_text_width)
    draw_centered(intern.name, name_y, name_font, name_size)

    # Draw underline for image templates only (PDF has printed line)
    if not is_pdf_template:
        name_text_width = pdf.stringWidth(intern.name, name_font, name_size)
        underline_length = min(name_text_width + 40, max_text_width)
        underline_y = name_y - name_size * 0.25
        pdf.setStrokeColorRGB(*text_color_rgb)
        pdf.setLineWidth(2)
        pdf.line(center_x - underline_length / 2, underline_y, center_x + underline_length / 2, underline_y)

    # Draw body text depending on template type
    if is_pdf_template:
        # For intern PDF template, draw centered paragraph under the underline
        pronoun = "his" if getattr(intern, 'gender', 'Male').lower() == 'male' else "her"
        paragraph_text = (
            f"In recognition of {pronoun} successful completion of the "
            f"{subject_text} Internship Program conducted from {date_range_text}. "
            "This achievement reflects the intern’s commitment to learning, "
            "active participation in assigned tasks, and the development of essential professional skills. "
            "The knowledge and practical experience gained during this internship will serve as a valuable foundation "
            "for future academic growth and career opportunities."
        )

        def wrap_text(text: str, font_name: str, font_size: int, max_width: float):
            words = text.split()
            lines = []
            current = []
            for word in words:
                candidate = (" ".join(current + [word])).strip()
                if pdf.stringWidth(candidate, font_name, font_size) <= max_width:
                    current.append(word)
                else:
                    if current:
                        lines.append(" ".join(current))
                    current = [word]
            if current:
                lines.append(" ".join(current))
            return lines

        # Match the lighter slate/grey-blue color of 'THIS CERTIFICATE IS PROUDLY PRESENTED TO'
        # Approximate RGB ~ (90, 98, 130)
        paragraph_color_rgb = (90/255.0, 98/255.0, 130/255.0)
        pdf.setFillColorRGB(*paragraph_color_rgb)
        pdf.setFont(body_font, body_para_size)
        para_lines = wrap_text(paragraph_text, body_font, body_para_size, max_text_width)
        line_spacing = body_para_size * 1.35
        current_y = para_top_y
        for line in para_lines:
            pdf.drawCentredString(center_x, current_y, line)
            current_y -= line_spacing
        # Draw verification ID at bottom-left if available
        if getattr(intern, 'verification_id', None):
            id_text = f"Verification ID: {intern.verification_id}"
            id_font_size = 12
            left_margin = img_width * 0.05
            id_y = img_height * 0.07
            # Use the same paragraph color for subtlety
            pdf.setFillColorRGB(*paragraph_color_rgb)
            pdf.setFont(body_font, id_font_size)
            pdf.drawString(left_margin, id_y, id_text)
    else:
        if is_trainee:
            # Draw wrapped trainee paragraph on image template
            trainee_font_size = base_body_size
            pdf.setFont(body_font, trainee_font_size)

            def wrap_text_local(text: str, font_name: str, font_size: int, max_width: float):
                words = text.split()
                lines = []
                current = []
                for word in words:
                    candidate = (" ".join(current + [word])).strip()
                    if pdf.stringWidth(candidate, font_name, font_size) <= max_width:
                        current.append(word)
                    else:
                        if current:
                            lines.append(" ".join(current))
                        current = [word]
                if current:
                    lines.append(" ".join(current))
                return lines

            # Reduce font size if needed to fit typical 4-6 lines nicely
            while trainee_font_size > 14 and any(
                pdf.stringWidth(line, body_font, trainee_font_size) > max_text_width
                for line in wrap_text_local(trainee_paragraph_text, body_font, trainee_font_size, max_text_width)
            ):
                trainee_font_size -= 1
                pdf.setFont(body_font, trainee_font_size)

            para_lines = wrap_text_local(trainee_paragraph_text, body_font, trainee_font_size, max_text_width)
            line_spacing = trainee_font_size * 1.35
            current_y = body_y_start
            for line in para_lines:
                pdf.drawCentredString(center_x, current_y, line)
                current_y -= line_spacing
        else:
            uniform_body_size = fit_font_size_for_all([line1, line2, line3], body_font, base_body_size, max_text_width)
            line_spacing = uniform_body_size * 1.35
            current_y = body_y_start
            draw_centered(line1, current_y, body_font, uniform_body_size)
            current_y -= line_spacing
            draw_centered(line2, current_y, body_font, uniform_body_size)
            current_y -= line_spacing
            draw_centered(line3, current_y, body_font, uniform_body_size)

    # Add a goodwill message line below with a small gap (skip for PDF template to keep it clean)
    if not is_pdf_template and not is_trainee:
        current_y -= line_spacing * 1.2
        wish_text = "We wish you good luck for all your future endeavours"
        wish_size = fit_font_size_for_line(wish_text, body_font, uniform_body_size, max_text_width)
        draw_centered(wish_text, current_y, body_font, wish_size)

    # Optionally add verification id if present (small footer text)
    # Add clickable verification URL above founder area (only for interns)
    if not is_trainee and not is_pdf_template:
        try:
            verify_url = url_for('index', _external=True)
        except Exception:
            verify_url = '/'
        url_center_x = img_width / 2
        link_text = f"Verify at: {verify_url}"
        link_font_size = min(
            uniform_body_size,
            fit_font_size_for_line(link_text, body_font, uniform_body_size, max_text_width)
        )
        url_y = img_height * 0.10
        pdf.setFont(body_font, link_font_size)
        pdf.drawCentredString(url_center_x, url_y, link_text)
        text_width = pdf.stringWidth(link_text, body_font, link_font_size)
        pdf.linkURL(
            verify_url,
            (
                url_center_x - text_width / 2,
                url_y - 2,
                url_center_x + text_width / 2,
                url_y + link_font_size + 2,
            ),
            relative=0,
        )

    # Draw Verification ID (intern: top-right; trainee: bottom-left)
    if intern.verification_id and not is_pdf_template:
        id_text = f"Verification ID: {intern.verification_id}"
        # Use appropriate base size depending on template (avoid undefined variable)
        base_size_for_id = (
            trainee_font_size if 'trainee_font_size' in locals() and is_trainee else uniform_body_size
        )
        id_font_size = min(
            base_size_for_id,
            fit_font_size_for_line(id_text, body_font, base_size_for_id, max_text_width)
        )
        pdf.setFont(body_font, id_font_size)
        id_text_width = pdf.stringWidth(id_text, body_font, id_font_size)
        if is_trainee:
            left_margin = img_width * 0.04
            id_y = img_height * 0.08
            pdf.drawString(left_margin, id_y, id_text)
        else:
            right_margin = img_width * 0.04
            id_y = img_height * 0.92
            pdf.drawString(img_width - right_margin - id_text_width, id_y, id_text)

    # Finalize output depending on template type
    if is_pdf_template:
        pdf.showPage()
        pdf.save()
        overlay_buffer.seek(0)
        overlay_pdf = PdfReader(overlay_buffer)
        overlay_page = overlay_pdf.pages[0]

        # Merge overlay onto base PDF template
        base_page.merge_page(overlay_page)
        writer = PdfWriter()
        writer.add_page(base_page)
        writer.write(output)
        output.seek(0)
        return output
    else:
        pdf.showPage()
        pdf.save()
        output.seek(0)
        return output
# ----------------------------------------------------------

def send_certificate_email(intern, certificate_buffer):
    try:
        msg = Message(
            subject='BROADER AI - Your Internship Certificate',
            sender=app.config['MAIL_USERNAME'],
            recipients=[intern.email]
        )
        msg.body = f"""
Dear {intern.name},

Congratulations! Your internship at BROADER AI has been successfully completed and approved.

Your certificate is attached to this email.
"""
        certificate_buffer.seek(0)
        msg.attach(
            filename=f"BROADER_AI_Certificate_{intern.name.replace(' ', '_')}.pdf",
            content_type="application/pdf",
            data=certificate_buffer.read()
        )
        mail.send(msg)
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False

@app.route('/')
def index():
    return render_template('home.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']

        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password_hash, password):
            login_user(admin)
            response = redirect(url_for('choose_panel'))
            return add_cache_headers(response)
        else:
            flash('Invalid username or password')
    
    # Check if any admin exists
    admin_exists = Admin.query.first() is not None
    response = render_template('login.html', admin_exists=admin_exists)
    return add_cache_headers(response)

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        
        # Validate email format
        if not email or '@' not in email:
            flash('Please enter a valid email address.')
            return render_template('forgot_password.html')
        
        # Find admin user
        admin = Admin.query.filter_by(email=email).first()
        if not admin:
            flash('Email not found in system. Please contact administrator.')
            return render_template('forgot_password.html')
        
        # Generate OTP
        otp = generate_otp()
        otp_store[email] = {
            'otp': otp,
            'timestamp': datetime.now(),
            'admin_id': admin.id
        }
        
        # Send OTP email
        try:
            subject = "Password Reset OTP - Intern Management System"
            body = f"""
            Hello {admin.username},
            
            You have requested to reset your password for the Intern Management System.
            
            Your OTP is: {otp}
            
            This OTP will expire in 10 minutes.
            
            If you did not request this password reset, please ignore this email.
            
            Best regards,
            Intern Management System Team
            """
            
            # Send email to company email
            msg = Message(
                subject=subject, 
                recipients=[email],
                sender=app.config['MAIL_USERNAME']
            )
            msg.body = body
            
            # Test email sending
            print(f"🔧 Attempting to send OTP {otp} to {email}")
            mail.send(msg)
            print(f"✅ OTP email sent successfully to {email}")
            
            flash('OTP has been sent to your company email address.')
            
            # Redirect to OTP verification page
            return redirect(url_for('verify_otp', email=email))
            
        except Exception as e:
            print(f"❌ Email error details: {e}")
            print(f"❌ Email config: {app.config['MAIL_USERNAME']}")
            print(f"❌ Mail object: {mail}")
            
                    # Fallback: show OTP for development
        flash(f'Development Mode: OTP is {otp}. Email sending failed: {str(e)}')
        
        # Store OTP for manual verification
        otp_store[email] = {
            'otp': otp,
            'timestamp': datetime.now(),
            'admin_id': admin.id
        }
        
        # Redirect to OTP verification page with manual OTP
        return redirect(url_for('verify_otp', email=email))
    
    return render_template('forgot_password.html')

@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    email = request.args.get('email')
    if not email or email not in otp_store:
        flash('Invalid request. Please try again.')
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        entered_otp = request.form.get('otp', '').strip()
        stored_data = otp_store[email]
        
        # Check OTP expiry (10 minutes)
        time_diff = (datetime.now() - stored_data['timestamp']).total_seconds()
        if time_diff > 600:  # 10 minutes
            del otp_store[email]
            flash('OTP has expired. Please request again.')
            return redirect(url_for('forgot_password'))
        
        # Verify OTP
        if entered_otp == stored_data['otp']:
            # OTP verified, redirect to reset password
            admin_id = stored_data['admin_id']
            return redirect(url_for('reset_password_with_otp', admin_id=admin_id))
        else:
            flash('Invalid OTP. Please try again.')
    
    return render_template('verify_otp.html', email=email)

@app.route('/reset_password_with_otp/<int:admin_id>', methods=['GET', 'POST'])
def reset_password_with_otp(admin_id):
    admin = Admin.query.get(admin_id)
    if not admin:
        flash('Invalid request.')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if len(new_password) < 6:
            flash('Password must be at least 6 characters long')
            return render_template('reset_password.html')
        
        if new_password != confirm_password:
            flash('Passwords do not match')
            return render_template('reset_password.html')
        
        # Update password
        admin.password_hash = generate_password_hash(new_password)
        db.session.commit()
        
        # Clear OTP from store
        for username, data in otp_store.items():
            if data['admin_id'] == admin_id:
                del otp_store[username]
                break
        
        flash('Password has been reset successfully. Please login with your new password.')
        return redirect(url_for('login'))
    
    return render_template('reset_password.html')

@app.route('/choose_panel')
@login_required
def choose_panel():
    response = render_template('choose_panel.html')
    return add_cache_headers(response)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    # Clear session data
    session.clear()
    # Create response with cache control headers to prevent back navigation
    response = redirect(url_for('login'))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@app.route('/dashboard')
@login_required
def dashboard():
    interns = Intern.query.all()
    response = render_template('dashboard.html', interns=interns)
    return add_cache_headers(response)

@app.route('/add_intern', methods=['GET', 'POST'])
@login_required
def add_intern():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip()
        subject = request.form['subject'].strip()
        gender = request.form.get('gender', 'Male').strip()
        joining_date = datetime.strptime(request.form['joining_date'], '%Y-%m-%d').date()
        end_date = datetime.strptime(request.form['end_date'], '%Y-%m-%d').date()
        
        intern = Intern(
            name=name,
            email=email,
            subject=subject,
            gender=gender,
            joining_date=joining_date,
            end_date=end_date
        )
        db.session.add(intern)
        db.session.commit()
        flash('Intern added successfully!')
        response = redirect(url_for('dashboard'))
        return add_cache_headers(response)
    response = render_template('add_intern.html')
    return add_cache_headers(response)

@app.route('/approve_intern/<int:intern_id>')
@login_required
def approve_intern(intern_id):
    intern = Intern.query.get_or_404(intern_id)
    intern.status = 'approved'
    if not intern.verification_id:
        intern.verification_id = str(uuid.uuid4())[:8].upper()
    certificate_buffer = generate_certificate(intern)
    if send_certificate_email(intern, certificate_buffer):
        intern.certificate_sent = True
        flash('Intern approved and certificate sent successfully!')
    else:
        flash('Intern approved but failed to send certificate email.')
    db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/trainees')
@login_required
def trainees_dashboard():
    trainees = Trainee.query.all()
    response = render_template('trainees_dashboard.html', trainees=trainees)
    return add_cache_headers(response)

@app.route('/add_trainee', methods=['GET', 'POST'])
@login_required
def add_trainee():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip()
        course = request.form['course'].strip()
        gender = request.form['gender'].strip()
        joining_date = datetime.strptime(request.form['joining_date'], '%Y-%m-%d').date()
        end_date = datetime.strptime(request.form['end_date'], '%Y-%m-%d').date()

        trainee = Trainee(
            name=name,
            email=email,
            course=course,
            gender=gender,
            joining_date=joining_date,
            end_date=end_date
        )
        db.session.add(trainee)
        db.session.commit()
        flash('Trainee added successfully!')
        response = redirect(url_for('trainees_dashboard'))
        return add_cache_headers(response)
    response = render_template('add_trainee.html')
    return add_cache_headers(response)

@app.route('/approve_trainee/<int:trainee_id>')
@login_required
def approve_trainee(trainee_id):
    trainee = Trainee.query.get_or_404(trainee_id)
    trainee.status = 'approved'
    if not trainee.verification_id:
        trainee.verification_id = str(uuid.uuid4())[:8].upper()
    certificate_buffer = generate_certificate(trainee)
    if send_certificate_email(trainee, certificate_buffer):
        trainee.certificate_sent = True
        flash('Trainee approved and certificate sent successfully!')
    else:
        flash('Trainee approved but failed to send certificate email.')
    db.session.commit()
    return redirect(url_for('trainees_dashboard'))

@app.route('/reject_trainee/<int:trainee_id>')
@login_required
def reject_trainee(trainee_id):
    trainee = Trainee.query.get_or_404(trainee_id)
    trainee.status = 'rejected'
    db.session.commit()
    flash('Trainee rejected successfully!')
    return redirect(url_for('trainees_dashboard'))

@app.route('/delete_trainee/<int:trainee_id>')
@login_required
def delete_trainee(trainee_id):
    trainee = Trainee.query.get_or_404(trainee_id)
    db.session.delete(trainee)
    db.session.commit()
    flash('Trainee deleted successfully!')
    response = redirect(url_for('trainees_dashboard'))
    return add_cache_headers(response)

@app.route('/download_trainee_certificate/<int:trainee_id>')
@login_required
def download_trainee_certificate(trainee_id):
    trainee = Trainee.query.get_or_404(trainee_id)
    if not trainee.verification_id:
        trainee.verification_id = str(uuid.uuid4())[:8].upper()
        db.session.commit()
    certificate_buffer = generate_certificate(trainee)
    certificate_buffer.seek(0)
    return send_file(
        certificate_buffer,
        as_attachment=True,
        download_name=f"certificate_{trainee.name.replace(' ', '_')}.pdf",
        mimetype='application/pdf'
    )

@app.route('/reject_intern/<int:intern_id>')
@login_required
def reject_intern(intern_id):
    intern = Intern.query.get_or_404(intern_id)
    intern.status = 'rejected'
    db.session.commit()
    flash('Intern rejected successfully!')
    return redirect(url_for('dashboard'))

@app.route('/delete_intern/<int:intern_id>')
@login_required
def delete_intern(intern_id):
    intern = Intern.query.get_or_404(intern_id)
    db.session.delete(intern)
    db.session.commit()
    flash('Intern deleted successfully!')
    response = redirect(url_for('dashboard'))
    return add_cache_headers(response)

@app.route('/download_certificate/<int:intern_id>')
@login_required
def download_certificate(intern_id):
    intern = Intern.query.get_or_404(intern_id)
    if not intern.verification_id:
        intern.verification_id = str(uuid.uuid4())[:8].upper()
        db.session.commit()
    certificate_buffer = generate_certificate(intern)
    certificate_buffer.seek(0)
    return send_file(
        certificate_buffer,
        as_attachment=True,
        download_name=f"certificate_{intern.name.replace(' ', '_')}.pdf",
        mimetype='application/pdf'
    )

@app.route('/verify', methods=['GET', 'POST'])
def verify():
    details = None
    if request.method == 'POST':
        vid = request.form['verification_id'].strip().upper()
        details = Intern.query.filter_by(verification_id=vid).first()
        if not details:
            details = Trainee.query.filter_by(verification_id=vid).first()
        return render_template('home.html', details=details)
    # GET: redirect to home to use the on-page verification form
    return redirect(url_for('index'))

@app.route('/admin_register', methods=['GET', 'POST'])
def admin_register():
    # Only allow registration if no admin exists
    if Admin.query.first():
        flash('Admin already exists. Please login with existing credentials.')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match!')
            return render_template('admin_register.html')
        
        if Admin.query.filter_by(username=username).first():
            flash('Username already exists!')
            return render_template('admin_register.html')
        
        admin = Admin(
            username=username,
            password_hash=generate_password_hash(password)
        )
        db.session.add(admin)
        db.session.commit()
        flash('Admin registered successfully! Please login.')
        return redirect(url_for('login'))
    
    return render_template('admin_register.html')

@app.route('/admin_management')
@login_required
def admin_management():
    admins = Admin.query.all()
    response = render_template('admin_management.html', admins=admins)
    return add_cache_headers(response)

@app.route('/add_admin', methods=['GET', 'POST'])
@login_required
def add_admin():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match!')
            response = render_template('add_admin.html')
            return add_cache_headers(response)
        
        if Admin.query.filter_by(username=username).first():
            flash('Username already exists!')
            response = render_template('add_admin.html')
            return add_cache_headers(response)
        
        admin = Admin(
            username=username,
            password_hash=generate_password_hash(password)
        )
        db.session.add(admin)
        db.session.commit()
        flash('New admin added successfully!')
        response = redirect(url_for('admin_management'))
        return add_cache_headers(response)
    
    response = render_template('add_admin.html')
    return add_cache_headers(response)

@app.route('/delete_admin/<int:admin_id>')
@login_required
def delete_admin(admin_id):
    admin = Admin.query.get_or_404(admin_id)
    
    # Prevent admin from deleting themselves
    if admin.id == current_user.id:
        flash('You cannot delete your own account!')
        return redirect(url_for('admin_management'))
    
    # Prevent deletion of the last admin
    if Admin.query.count() == 1:
        flash('Cannot delete the last admin!')
        return redirect(url_for('admin_management'))
    
    db.session.delete(admin)
    db.session.commit()
    flash('Admin deleted successfully!')
    return redirect(url_for('admin_management'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
