from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from textblob import TextBlob
from datetime import datetime

# ---------------- APP CONFIG ----------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ---------------- MODELS ----------------
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    analyses = db.relationship('SentimentAnalysis', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class SentimentAnalysis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    polarity = db.Column(db.Float, nullable=False)
    subjectivity = db.Column(db.Float, nullable=False)
    sentiment = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


# ---------------- LOGIN MANAGER ----------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ---------------- SENTIMENT FUNCTION ----------------
def analyze_sentiment(text):
    blob = TextBlob(text)
    polarity = blob.sentiment.polarity
    subjectivity = blob.sentiment.subjectivity

    if polarity > 0.1:
        sentiment = "Positive"
    elif polarity < -0.1:
        sentiment = "Negative"
    else:
        sentiment = "Neutral"

    return {
        "polarity": round(polarity, 3),
        "subjectivity": round(subjectivity, 3),
        "sentiment": sentiment
    }


# ---------------- ROUTES ----------------
@app.route('/')
def home():
    return redirect(url_for('login'))


# -------- LOGIN --------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user)
            flash("Login successful!", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid username or password", "danger")

    return render_template('login.html')


# -------- REGISTER --------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        # ✅ FIXED PASSWORD CHECK
        if not password or not confirm_password:
            flash("Please fill all fields", "danger")
            return redirect(url_for('register'))

        if password != confirm_password:
            flash("Passwords do not match", "danger")
            return redirect(url_for('register'))

        if User.query.filter_by(username=username).first():
            flash("Username already exists", "danger")
            return redirect(url_for('register'))

        if User.query.filter_by(email=email).first():
            flash("Email already exists", "danger")
            return redirect(url_for('register'))

        new_user = User(username=username, email=email)
        new_user.set_password(password)

        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful! Please login.", "success")
        return redirect(url_for('login'))

    return render_template('register.html')


# -------- DASHBOARD --------
@app.route('/dashboard')
@login_required
def dashboard():
    analyses = SentimentAnalysis.query.filter_by(user_id=current_user.id)\
        .order_by(SentimentAnalysis.created_at.desc())\
        .limit(10).all()

    total = SentimentAnalysis.query.filter_by(user_id=current_user.id).count()
    positive = SentimentAnalysis.query.filter_by(user_id=current_user.id, sentiment='Positive').count()
    negative = SentimentAnalysis.query.filter_by(user_id=current_user.id, sentiment='Negative').count()
    neutral = SentimentAnalysis.query.filter_by(user_id=current_user.id, sentiment='Neutral').count()

    return render_template(
        'dashboard.html',
        analyses=analyses,
        total_analyses=total,
        positive_count=positive,
        negative_count=negative,
        neutral_count=neutral
    )


# -------- ANALYZE --------
@app.route('/analyze', methods=['GET', 'POST'])
@login_required
def analyze():
    if request.method == 'POST':
        text = request.form.get('text')

        if not text or len(text.strip()) < 3:
            flash("Enter valid text (min 3 chars)", "danger")
            return redirect(url_for('analyze'))

        result = analyze_sentiment(text)

        analysis = SentimentAnalysis(
            text=text,
            polarity=result['polarity'],
            subjectivity=result['subjectivity'],
            sentiment=result['sentiment'],
            user_id=current_user.id
        )

        db.session.add(analysis)
        db.session.commit()

        return render_template('analyze.html', result=result, text=text)

    return render_template('analyze.html')


# -------- HISTORY --------
@app.route('/history')
@login_required
def history():
    analyses = SentimentAnalysis.query.filter_by(user_id=current_user.id)\
        .order_by(SentimentAnalysis.created_at.desc())\
        .all()

    return render_template('history.html', analyses=analyses)


# -------- LOGOUT --------
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Logged out successfully", "info")
    return redirect(url_for('login'))


# ---------------- INIT DB ----------------
with app.app_context():
    db.create_all()


# ---------------- RUN ----------------
if __name__ == '__main__':
    app.run(debug=True)