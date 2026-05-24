from functools import wraps
import os

import bcrypt
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
import mysql.connector


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "gomusic-dev-secret")

DB_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", "Sachin123"),
    "database": os.environ.get("MYSQL_DATABASE", "musicdb"),
}


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def fetch_all(sql, params=()):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()


def fetch_one(sql, params=()):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchone()
    finally:
        cursor.close()
        conn.close()


def redirect_back(default_endpoint="dashboard"):
    return redirect(request.referrer or url_for(default_endpoint))


def fetch_songs(user_id, page="home", query="", playlist_id=None):
    params = []
    joins = []
    order_by = "s.id ASC"

    if page == "liked":
        joins.append(
            "JOIN liked_songs page_likes ON page_likes.songs_id = s.id AND page_likes.user_id = %s"
        )
        params.append(user_id)
        order_by = "page_likes.id DESC"
    elif page == "recent":
        joins.append(
            "JOIN recent_songs recent_marker ON recent_marker.songs_id = s.id AND recent_marker.user_id = %s"
        )
        params.append(user_id)
        order_by = "recent_marker.played_at DESC"
    elif page == "playlist":
        joins.append(
            """
            JOIN playlist_songs playlist_marker ON playlist_marker.songs_id = s.id
            JOIN playlists playlist_owner ON playlist_owner.id = playlist_marker.playlist_id
                AND playlist_owner.user_id = %s
            """
        )
        params.append(user_id)
        order_by = "playlist_marker.added_at DESC"

    joins.append(
        "LEFT JOIN liked_songs liked_marker ON liked_marker.songs_id = s.id AND liked_marker.user_id = %s"
    )
    params.append(user_id)

    where = []
    if page == "playlist":
        where.append("playlist_marker.playlist_id = %s")
        params.append(playlist_id)

    if query:
        search_value = f"%{query}%"
        where.append(
            """
            (
                s.title LIKE %s
                OR s.artist LIKE %s
                OR s.album LIKE %s
                OR s.genre LIKE %s
            )
            """
        )
        params.extend([search_value, search_value, search_value, search_value])

    where_clause = f"WHERE {' AND '.join(where)}" if where else ""

    sql = f"""
        SELECT
            s.id,
            s.title,
            s.artist,
            COALESCE(s.album, '') AS album,
            COALESCE(s.genre, '') AS genre,
            s.file_name,
            COALESCE(s.cover_url, '') AS cover_url,
            s.duration_seconds,
            CASE WHEN liked_marker.id IS NULL THEN 0 ELSE 1 END AS is_liked
        FROM songs s
        {' '.join(joins)}
        {where_clause}
        ORDER BY {order_by}
    """
    return fetch_all(sql, tuple(params))


def fetch_playlists(user_id):
    return fetch_all(
        """
        SELECT p.id, p.name, p.created_at, COUNT(ps.id) AS song_count
        FROM playlists p
        LEFT JOIN playlist_songs ps ON ps.playlist_id = p.id
        WHERE p.user_id = %s
        GROUP BY p.id, p.name, p.created_at
        ORDER BY p.created_at DESC
        """,
        (user_id,),
    )


def fetch_playlist(user_id, playlist_id):
    return fetch_one(
        "SELECT id, name FROM playlists WHERE id = %s AND user_id = %s",
        (playlist_id, user_id),
    )


def fetch_stats(user_id):
    return fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM songs) AS total_songs,
            (SELECT COUNT(*) FROM liked_songs WHERE user_id = %s) AS liked_songs,
            (SELECT COUNT(*) FROM recent_songs WHERE user_id = %s) AS recent_songs,
            (SELECT COUNT(*) FROM playlists WHERE user_id = %s) AS playlists
        """,
        (user_id, user_id, user_id),
    )


def build_playlist_payload(songs):
    payload = []
    for song in songs:
        cover_url = song["cover_url"] or f"https://picsum.photos/seed/gomusic-song-{song['id']}/240/240"
        payload.append(
            {
                "id": song["id"],
                "title": song["title"],
                "artist": song["artist"],
                "album": song["album"],
                "genre": song["genre"],
                "src": url_for("static", filename=f"audio/{song['file_name']}"),
                "cover": cover_url,
                "liked": bool(song["is_liked"]),
            }
        )
    return payload


def render_music_page(page, view_title, playlist_id=None, current_playlist=None):
    user_id = session["user_id"]
    query = request.args.get("q", "").strip()
    songs = fetch_songs(user_id, page=page, query=query, playlist_id=playlist_id)

    return render_template(
        "dashboard.html",
        songs=songs,
        playlist=build_playlist_payload(songs),
        playlists=fetch_playlists(user_id),
        stats=fetch_stats(user_id),
        page=page,
        view_title=view_title,
        search_query=query,
        current_playlist=current_playlist,
    )


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip()
        password = request.form["password"]

        user = fetch_one("SELECT * FROM users WHERE email = %s", (email,))

        if user and bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password", "error")

    return render_template("login.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip()
        mobile = request.form["mobile"].strip()
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]

        if password != confirm_password:
            flash("Passwords do not match", "error")
            return render_template("signup.html")

        hashed_password = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO users (username, email, mobile, password_hash)
                VALUES (%s, %s, %s, %s)
                """,
                (username, email, mobile, hashed_password.decode("utf-8")),
            )
            conn.commit()
            flash("Account created successfully. Please log in.", "success")
            return redirect(url_for("login"))
        except mysql.connector.IntegrityError:
            flash("Username or email already exists", "error")
        finally:
            cursor.close()
            conn.close()

    return render_template("signup.html")


@app.route("/dashboard")
@login_required
def dashboard():
    return render_music_page("home", "Your Library")


@app.route("/liked")
@login_required
def liked():
    return render_music_page("liked", "Liked Songs")


@app.route("/recent")
@login_required
def recent():
    return render_music_page("recent", "Recently Played")


@app.route("/playlist/<int:playlist_id>")
@login_required
def view_playlist(playlist_id):
    current_playlist = fetch_playlist(session["user_id"], playlist_id)
    if not current_playlist:
        flash("Playlist not found", "error")
        return redirect(url_for("dashboard"))

    return render_music_page(
        "playlist",
        current_playlist["name"],
        playlist_id=playlist_id,
        current_playlist=current_playlist,
    )


@app.route("/playlist/create", methods=["POST"])
@login_required
def create_playlist():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Playlist name is required", "error")
        return redirect_back()

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO playlists (user_id, name) VALUES (%s, %s)",
            (session["user_id"], name),
        )
        conn.commit()
        playlist_id = cursor.lastrowid
        flash("Playlist created", "success")
        return redirect(url_for("view_playlist", playlist_id=playlist_id))
    except mysql.connector.IntegrityError:
        flash("You already have a playlist with that name", "error")
        return redirect_back()
    finally:
        cursor.close()
        conn.close()


@app.route("/playlist/<int:playlist_id>/delete", methods=["POST"])
@login_required
def delete_playlist(playlist_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM playlists WHERE id = %s AND user_id = %s",
            (playlist_id, session["user_id"]),
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    flash("Playlist deleted", "success")
    return redirect(url_for("dashboard"))


@app.route("/playlist/<int:playlist_id>/add/<int:song_id>", methods=["POST"])
@login_required
def add_to_playlist(playlist_id, song_id):
    if not fetch_playlist(session["user_id"], playlist_id):
        return jsonify({"error": "playlist not found"}), 404

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT IGNORE INTO playlist_songs (playlist_id, songs_id) VALUES (%s, %s)",
            (playlist_id, song_id),
        )
        conn.commit()
        status = "added" if cursor.rowcount else "already_added"
    finally:
        cursor.close()
        conn.close()

    return jsonify({"status": status})


@app.route("/playlist/<int:playlist_id>/remove/<int:song_id>", methods=["POST"])
@login_required
def remove_from_playlist(playlist_id, song_id):
    if not fetch_playlist(session["user_id"], playlist_id):
        return jsonify({"error": "playlist not found"}), 404

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM playlist_songs WHERE playlist_id = %s AND songs_id = %s",
            (playlist_id, song_id),
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    return jsonify({"status": "removed"})


@app.route("/play/<int:song_id>", methods=["POST"])
@login_required
def play_song(song_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO recent_songs (user_id, songs_id)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE played_at = CURRENT_TIMESTAMP
            """,
            (session["user_id"], song_id),
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    return jsonify({"status": "played"})


@app.route("/like/<int:song_id>", methods=["POST"])
@login_required
def like_song(song_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id FROM liked_songs WHERE user_id = %s AND songs_id = %s",
            (session["user_id"], song_id),
        )
        exists = cursor.fetchone()

        if exists:
            cursor.execute(
                "DELETE FROM liked_songs WHERE user_id = %s AND songs_id = %s",
                (session["user_id"], song_id),
            )
            action = "unliked"
        else:
            cursor.execute(
                "INSERT INTO liked_songs (user_id, songs_id) VALUES (%s, %s)",
                (session["user_id"], song_id),
            )
            action = "liked"

        conn.commit()
    finally:
        cursor.close()
        conn.close()

    return jsonify({"status": action})


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)
