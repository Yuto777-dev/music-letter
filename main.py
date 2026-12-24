from fastapi import FastAPI,Form,Request,HTTPException,Depends
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
import sqlite3
from datetime import datetime, timedelta
import secrets
import hashlib
import os
from pydantic import BaseModel
INVITE_CODE = os.environ.get("INVITE_CODE")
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
    posted_at TEXT NOT NULL,
    recipient_id INTEGER NOT NULL
);
""")
conn.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL
);
""")
conn.execute("""
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
""")
conn.execute("""
CREATE TABLE IF NOT EXISTS friendships(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    requester_id INTEGER NOT NULL,
    addressee_id INTEGER NOT NULL,
    status TEXT NOT NULL,
    UNIQUE(requester_id,addressee_id)
);
""")
def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000).hex()

conn.commit()
conn.close()

def get_user_id(request:Request):
    session_id = request.cookies.get("session_id")
    conn = sqlite3.connect('posts.db')
    row = conn.execute("""SELECT user_id FROM sessions 
                              WHERE session_id=? and expires_at > ? """,(session_id,str(datetime.now()))).fetchone()
    conn.close()
    if row is not None:
        user_id = row[0]
    else:
        return None
    return user_id

class NotLoggedInError(Exception):
    pass
def login_check(request:Request):
    user_id = get_user_id(request)
    if user_id is None:
        raise NotLoggedInError()
    return user_id

@app.exception_handler(NotLoggedInError)
def handle_not_logged_in(request: Request, exc: NotLoggedInError):
    return RedirectResponse(url="/login", status_code=303)

@app.get("/", response_class=HTMLResponse)
def home_page(request: Request, user_id: int = Depends(login_check)):

    delivery_cutoff = str(datetime.now() - timedelta(days=1))
    conn = sqlite3.connect('posts.db')
    receive_posts = conn.execute("SELECT * FROM posts WHERE posted_at <= ? AND user_id <> ? ORDER BY posted_at DESC",(delivery_cutoff,user_id)).fetchall()
    user_name = conn.execute("SELECT name FROM users WHERE id = ?",(user_id,)).fetchone()[0]
    incoming_posts = conn.execute("""
    SELECT posts.posted_at, users.name
    FROM posts JOIN users ON posts.user_id = users.id
    WHERE posts.posted_at > ? AND posts.user_id <> ?
    """, (delivery_cutoff, user_id)).fetchall()
    conn.close()
    return templates.TemplateResponse(request,"index.html",{"receive_posts": receive_posts, "user_id": user_id ,"user_name": user_name, "incoming_posts": incoming_posts}) 

@app.post("/posts", response_class=HTMLResponse)
def create_post(request: Request,
                title: str = Form(),
                artist: str = Form(),
                url: str = Form(),
                message: str = Form(),
                user_id: int = Depends(login_check),
                ):

    if len(message) > 35:
        raise HTTPException(status_code=400, detail="不正な入力による字数制限")
    posted_at = str(datetime.now())
    conn = sqlite3.connect('posts.db')
    conn.execute("""
    INSERT INTO posts (user_id, title, artist, url, message, posted_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, title, artist, url, message, posted_at))
    conn.commit()
    conn.close()
    return RedirectResponse(url="/", status_code=303)

@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    return templates.TemplateResponse(request, "login.html", {})

@app.post("/login", response_class=HTMLResponse)
def login(request: Request, name: str = Form(), password: str = Form()):
    conn = sqlite3.connect('posts.db')
    row = conn.execute("SELECT id,password_hash,salt FROM users WHERE name = ?",(name,)).fetchone()
    conn.close()
    if row is not None :#row != Noneの方が俺は直感的だけどこっちがお作法らしい､いずれ慣れて!=が違和感になるのかも
        user_id,password_hash,salt = row

        if password_hash == hash_password(password,salt):
            session_id = secrets.token_hex(16)
            expires_at = str(datetime.now() + timedelta(days=30))  # セッションの有効期限
            conn = sqlite3.connect('posts.db')
            conn.execute("INSERT INTO sessions (session_id, user_id,expires_at) VALUES (?, ?, ?)",(session_id,user_id,expires_at))
            conn.commit()
            conn.close()
            response = RedirectResponse(url="/", status_code=303)
            response.set_cookie(key="session_id",value= session_id,httponly=True, max_age=30*24*60*60)  # クッキーの有効期限を30日間に設定
            return response 
    return templates.TemplateResponse(request, "login.html", {"error":"パスワードまたはユーザーネームが違います｡"}) #仮 

@app.post("/logout", response_class=HTMLResponse)
def logout(request:Request):
    session_id = request.cookies.get("session_id")
    conn = sqlite3.connect('posts.db')
    conn.execute("DELETE FROM sessions WHERE session_id = ?",(session_id,))
    conn.commit()
    conn.close()
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie("session_id")
    return response

@app.get("/list", response_class=HTMLResponse)
def music_list(request: Request, user_id: int = Depends(login_check)):
    delivery_cutoff = str(datetime.now() - timedelta(days=1))
    conn = sqlite3.connect("posts.db")
    send_posts = conn.execute("SELECT * FROM posts WHERE user_id = ? ORDER BY posted_at DESC",(user_id,)).fetchall()
    receive_posts = conn.execute("SELECT * FROM posts WHERE posted_at <= ? and user_id <> ? ORDER BY posted_at DESC",(delivery_cutoff,user_id)).fetchall()
    conn.close()
    return templates.TemplateResponse(request,"list.html",{"send_posts": send_posts, "user_id": user_id, "receive_posts": receive_posts, "delivery_cutoff": delivery_cutoff})

@app.get("/signup", response_class=HTMLResponse)
def signup_form(request: Request):
    return templates.TemplateResponse(request, "signup.html", {})
@app.post("/signup", response_class=HTMLResponse)
def signup(request: Request, name: str = Form(), password: str = Form(), password_confirm: str = Form(), invite_code: str = Form()):
    if INVITE_CODE is None or invite_code != INVITE_CODE:
        return templates.TemplateResponse(request, "signup.html", {"error": "招待コードが違います｡","name": name})
    if len(password) < 8 or password_confirm != password:
        return templates.TemplateResponse(request, "signup.html", {"error": "文字数が8文字未満もしくは確認用パスワードと一致しません｡","name": name})
    salt = secrets.token_hex(16)
    password_hash = hash_password(password,salt)#ホントはhashed_passwordに直したいけどDBがpassword_hashにしちゃった､､､
    conn = sqlite3.connect("posts.db")
    try:
        conn.execute("INSERT INTO users (name, password_hash, salt) VALUES (?, ?, ?)",(name, password_hash, salt))
    except sqlite3.IntegrityError:
        conn.close()
        return templates.TemplateResponse(request, "signup.html", {"error": "既に使用済みのユーザーネームです､他のユーザーネームをお試しください｡","name":name})
    conn.commit()
    conn.close()
    return RedirectResponse(url="/login", status_code=303)

@app.get("/friends", response_class=HTMLResponse)
def friends_list(request: Request, user_id: int = Depends(login_check)):

    conn = sqlite3.connect("posts.db")
    received_friend_requests = conn.execute("SELECT users.name,friendships.id FROM users JOIN friendships ON users.id = friendships.requester_id WHERE addressee_id = ? AND status = 'pending'",(user_id,)).fetchall()
    my_friends = (conn.execute("SELECT users.name,friendships.id FROM users JOIN friendships ON users.id = friendships.requester_id WHERE addressee_id = ? AND status = 'accepted'",(user_id,)).fetchall() +
                 conn.execute("SELECT users.name,friendships.id FROM users JOIN friendships ON users.id = friendships.addressee_id WHERE requester_id = ? AND status = 'accepted'",(user_id,)).fetchall())

    conn.close()

    return templates.TemplateResponse(request, "friends.html", {"received_friend_requests":received_friend_requests,"my_friends":my_friends})

@app.post("/friends/request", response_class=HTMLResponse)
def friends_request(request: Request,
                   name: str = Form(),
                   user_id: int = Depends(login_check),
                   ): 
    conn = sqlite3.connect("posts.db")

    row = conn.execute("SELECT id FROM users WHERE name = ?",(name,)).fetchone()
    if row is None:
        conn.close()
        return templates.TemplateResponse(request, "friends.html", {"error": "存在しないユーザーです｡","name":name})
    
    addressee_id = row[0]
    if addressee_id == user_id:
        conn.close()
        return templates.TemplateResponse(request, "friends.html", {"error": "自分に申請はできません｡","name":name})
    
    row = conn.execute("SELECT id FROM friendships WHERE requester_id = ? AND addressee_id = ?",(addressee_id,user_id)).fetchone()
    if row is not None:
        friendships_id = row[0]
        conn.execute("UPDATE friendships SET status = 'accepted' WHERE id = ?",(friendships_id,))
        conn.commit()
        conn.close()
        return RedirectResponse(url="/", status_code=303)
    try:
        conn.execute("INSERT INTO friendships (requester_id,addressee_id,status) VALUES (?, ?, 'pending')",(user_id,addressee_id))
        conn.commit()
        conn.close()
        return RedirectResponse(url="/", status_code=303)
    except sqlite3.IntegrityError:
        conn.close()
        return templates.TemplateResponse(request, "friends.html", {"error": "既に申請済みです｡","name":name})

@app.post("/friends/accept", response_class=HTMLResponse)
def friends_accept(request: Request,
                   friendships_id: str = Form(),
                   user_id: int = Depends(login_check),):
    conn = sqlite3.connect("posts.db")
    conn.execute("UPDATE friendships SET status = 'accepted' WHERE id = ? AND addressee_id = ?",(friendships_id,user_id))#user_idも比べるのはfriedship_idだけではフロント側で改ざんされる可能性があるから
    conn.commit()
    conn.close()
    return RedirectResponse(url="/friends", status_code=303 )

@app.get("/api/posts")
def api_posts_list(request: Request):
    user_id = get_user_id(request)
    if user_id is None:
        raise HTTPException(status_code=401, detail="アクセス権なし")
    conn = sqlite3.connect("posts.db")
    delivery_cutoff = str(datetime.now() - timedelta(days=1))
    rows = conn.execute("SELECT * FROM posts WHERE posted_at <= ? AND user_id <> ? ORDER BY posted_at DESC",(delivery_cutoff,user_id)).fetchall()
    conn.commit()
    conn.close() 
    posts = []
    for row in rows:
        posts.append({
                    "id": row[0],
                    "user_id": row[1],
                    "title": row[2],
                    "artist": row[3],
                    "url": row[4],
                    "message": row[5],
                    "posted_at": row[6],
                    "recipient_id": row[7],
                    })
    return posts

class PostCreate(BaseModel):
    title: str
    artist: str
    url: str
    message: str

@app.post("/api/posts")
def api_create_post(post: PostCreate,request: Request):
    user_id = get_user_id(request)
    if user_id is None:
        raise HTTPException(status_code=401, detail="アクセス権なし")

    return post