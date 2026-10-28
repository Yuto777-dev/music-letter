from fastapi import FastAPI,Form,Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
import sqlite3
from datetime import datetime
app = FastAPI()
templates = Jinja2Templates(directory="templates")

conn = sqlite3.connect('posts.db')
conn.execute("""
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    artist TEXT NOT NULL,
    url TEXT NOT NULL,
    message TEXT NOT NULL,
    posted_at TEXT NOT NULL
);
""")
conn.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL
);
""")
conn.execute("""
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL
);
""")
conn.execute("""
  INSERT OR IGNORE INTO users (id, name) VALUES (1, 'user1'), (2, 'user2');
""")
conn.commit()
conn.close()

def get_user_id(user: int = 1):
    return user


@app.get("/", response_class=HTMLResponse)
def hello(request: Request,user: int = 1):
    conn = sqlite3.connect('posts.db')
    rows = conn.execute("SELECT * FROM posts").fetchall()
    conn.close()
    return templates.TemplateResponse(request,"index.html",{"posts": rows, "user": get_user_id(user)})   

@app.post("/posts", response_class=HTMLResponse)
def create_post(request: Request,
                user: int = 1,
                title: str = Form(),
                artist: str = Form(),
                url: str = Form(),
                message: str = Form(),
                ):
    user_id = get_user_id(user)
    posted_at = str(datetime.now())
    conn = sqlite3.connect('posts.db')
    conn.execute("""
    INSERT INTO posts (user_id, title, artist, url, message, posted_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, title, artist, url, message, posted_at))
    conn.commit()
    conn.close()
    return templates.TemplateResponse(request,"done.html",{"user": user_id, "title": title, "artist": artist, "url": url, "message": message, "posted_at": posted_at})

