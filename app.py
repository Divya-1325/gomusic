from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector
import bcrypt
import os

app = Flask(__name__)
app.secret_key = os.urandom(24)

# ================= DB CONNECTION =================
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Sachin123",
        database="musicdb"
    )

# ================= AUTH ROUTES (UNCHANGED) =================
@app.route('/')
def home():
    return render_template("index.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8')):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password', 'error')

    return render_template("login.html")

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        mobile = request.form['mobile']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return render_template("signup.html")

        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO users (username, email, mobile, password_hash) VALUES (%s, %s, %s, %s)",
                (username, email, mobile, hashed_password.decode('utf-8'))
            )
            conn.commit()
            flash('Account created successfully! Please log in.', 'success')
            return redirect(url_for('login'))
        except mysql.connector.IntegrityError:
            flash('Username or email already exists', 'error')
        finally:
            cursor.close()
            conn.close()

    return render_template("signup.html")

# ================= DASHBOARD / MUSIC =================
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM songs ORDER BY id DESC")
    songs = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("dashboard.html", songs=songs, page="home")

@app.route('/liked')
def liked():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT s.*
        FROM songs s
        JOIN liked_songs l ON s.id = l.songs_id
        WHERE l.user_id = %s
        ORDER BY s.id DESC
    """, (session['user_id'],))
    songs = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("dashboard.html", songs=songs, page="liked")

@app.route('/recent')
def recent():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT s.*
        FROM songs s
        JOIN recent_songs r ON s.id = r.songs_id
        WHERE r.user_id = %s
        ORDER BY r.played_at DESC
    """, (session['user_id'],))
    songs = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("dashboard.html", songs=songs, page="recent")

# ================= ACTION APIs =================
@app.route('/play/<int:songs_id>', methods=['POST'])
def play_song(songs_id):
    if 'user_id' not in session:
        return jsonify({'error': 'unauthorized'}), 401

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO recent_songs (user_id, songs_id) VALUES (%s, %s)",
        (session['user_id'], songs_id)
    )
    conn.commit()
    cursor.close()
    conn.close()

    return jsonify({'status': 'played'})

@app.route('/like/<int:songs_id>', methods=['POST'])
def like_song(songs_id):
    if 'user_id' not in session:
        return jsonify({'error': 'unauthorized'}), 401

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id FROM liked_songs WHERE user_id=%s AND songs_id=%s",
        (session['user_id'], songs_id)
    )
    exists = cursor.fetchone()

    if exists:
        cursor.execute(
            "DELETE FROM liked_songs WHERE user_id=%s AND songs_id=%s",
            (session['user_id'], songs_id)
        )
        action = "unliked"
    else:
        cursor.execute(
            "INSERT INTO liked_songs (user_id, songs_id) VALUES (%s, %s)",
            (session['user_id'], songs_id)
        )
        action = "liked"

    conn.commit()
    cursor.close()
    conn.close()

    return jsonify({'status': action})

# ================= LOGOUT =================
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

# ================= RUN =================
if __name__ == '__main__':
    app.run(debug=True)
