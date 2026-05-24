# gomusic

goMusic is a Flask and MySQL music player with authentication, a playable song library, likes, recent plays, search, and user playlists.

## Setup

1. Install Python dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

2. Create and seed the MySQL database:

   ```powershell
   mysql -u root -p < create_table.sql
   ```

3. Start the Flask app:

   ```powershell
   python app.py
   ```

The app reads these optional environment variables: `SECRET_KEY`, `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE`.
