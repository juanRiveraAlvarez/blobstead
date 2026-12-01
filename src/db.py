import sqlite3

class DB:

    def __init__(self, conn = sqlite3.connect("manifest.db")):

        self.conn = conn
        self.cursor = conn.cursor()

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS files (
                id_file INTEGER PRIMARY KEY,
                name TEXT,
                dir TEXT,
                size TEXT,
                format TEXT NOT NULL,
                created_at TEXT,
                
                CHECK (format IN ('mp3', 'jpg', 'png'))
            )
        """)

    
    def insert(self, name, dir, size, format, created_at):
        self.cursor.execute(
            "INSERT INTO files (name, dir, size, format, created_at) VALUES (?, ?, ?, ?, ?)",
            (name, dir, size, format, created_at)
        )
        self.conn.commit()

    def select(self):
        self.cursor.execute("SELECT * FROM files")
        return self.cursor.fetchall()


    def close(self):
        self.conn.close()

