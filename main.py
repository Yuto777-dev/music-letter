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
    sender TEXT NOT NULL,
    title TEXT NOT NULL,
    artist TEXT NOT NULL,
    url TEXT NOT NULL,
    message TEXT NOT NULL,
    posted_at TEXT NOT NULL
);
""")
conn.commit()
conn.close()

@app.get("/", response_class=HTMLResponse)
def hello(request: Request):
    conn = sqlite3.connect('posts.db')
    rows = conn.execute("SELECT * FROM posts").fetchall()
    conn.close()
    return templates.TemplateResponse(request,"index.html",{"posts": rows})   

@app.post("/posts", response_class=HTMLResponse)
def create_post(request: Request,
                sender: str = Form(),
                title: str = Form(),
                artist: str = Form(),
                url: str = Form(),
                message: str = Form(),
                ):
    posted_at = str(datetime.now())
    conn = sqlite3.connect('posts.db')
    conn.execute("""
    INSERT INTO posts (sender, title, artist, url, message, posted_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (sender, title, artist, url, message, posted_at))
    conn.commit()
    conn.close()
    return templates.TemplateResponse(request,"done.html",{"sender": sender, "title": title, "artist": artist, "url": url, "message": message, "posted_at": posted_at})

