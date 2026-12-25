"""Fictional ecommerce storefront; real session and transactional local state, no commerce."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr, StrictBool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from catalogue import PRODUCTS

ROOT=Path(__file__).resolve().parent
COOKIE="aerivel_demo_session"
ITERATIONS=600_000
SESSION_SECONDS=8*3600
MAX_QUANTITY=20
MAX_ACCOUNTS=500
USERNAME=re.compile(r"[a-z0-9][a-z0-9_.-]{2,23}")
KEY=re.compile(r"[A-Za-z0-9_-]{12,80}")
CATEGORIES={"Living","Workspace","Travel","Ritual"}
SCHEMA="""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
 salt TEXT NOT NULL, password_hash TEXT NOT NULL, iterations INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 csrf TEXT NOT NULL, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS products(slug TEXT PRIMARY KEY,name TEXT NOT NULL,category TEXT NOT NULL,
 price_cents INTEGER NOT NULL CHECK(price_cents>=0),stock INTEGER NOT NULL CHECK(stock>=0), description TEXT NOT NULL, featured INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS cart(user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 slug TEXT NOT NULL REFERENCES products(slug),quantity INTEGER NOT NULL CHECK(quantity>0 AND quantity<=20),
 PRIMARY KEY(user_id,slug));
CREATE TABLE IF NOT EXISTS wishlist(user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 slug TEXT NOT NULL REFERENCES products(slug), PRIMARY KEY(user_id,slug));
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 checkout_key TEXT NOT NULL, total_cents INTEGER NOT NULL CHECK(total_cents>=0), created_at TEXT NOT NULL,
 UNIQUE(user_id,checkout_key));
CREATE TABLE IF NOT EXISTS order_items(order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
 slug TEXT NOT NULL,name TEXT NOT NULL, price_cents INTEGER NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0),
 PRIMARY KEY(order_id,slug));
CREATE TABLE IF NOT EXISTS auth_attempts(client_key TEXT NOT NULL, attempted_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS attempts_idx ON auth_attempts(client_key, attempted_at);
"""
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def fail(code,message,status=400,**extra): raise HTTPException(status,{"code":code,"message":message,**extra})
def hash_token(token): return hashlib.sha256(token.encode()).hexdigest()
def password_hash(password,salt,iterations=ITERATIONS):
    return hashlib.pbkdf2_hmac("sha256",password.encode("utf-8"),salt,iterations).hex()
DUMMY_SALT=b"fictional-demo!!"
DUMMY_HASH=password_hash("invalid-placeholder",DUMMY_SALT)

class StrictModel(BaseModel):
    model_config=ConfigDict(extra="forbid")
class Credentials(StrictModel):
    username:StrictStr
    password:StrictStr
class Quantity(StrictModel):
    quantity:StrictInt
class Wish(StrictModel):
    saved:StrictBool
class Checkout(StrictModel):
    confirm:StrictBool
    checkout_key:StrictStr
class DeleteAccount(StrictModel):
    confirm:StrictBool

class BodyLimitMiddleware:
    """Bound JSON requests before framework parsing, including chunked transfer."""
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http" or scope.get("method") in ("GET","HEAD","OPTIONS"):
            return await self.app(scope,receive,send)
        headers={key.lower():value for key,value in scope.get("headers",[])}
        length=headers.get(b"content-length")
        async def reject(status,code,message):
            return await JSONResponse({"detail":{"code":code,"message":message}},status_code=status)(scope,receive,send)
        if length:
            try:
                if int(length)>8192:return await reject(413,"too_large","Request too large.")
            except ValueError:return await reject(400,"bad_length","Invalid request length.")
        chunks=bytearray()
        while True:
            message=await receive()
            if message["type"]=="http.disconnect":return
            chunk=message.get("body",b"")
            if len(chunks)+len(chunk)>8192:return await reject(413,"too_large","Request too large.")
            chunks.extend(chunk)
            if not message.get("more_body",False):break
        body=bytes(chunks)
        if body and headers.get(b"content-type",b"").split(b";")[0].strip().lower()!=b"application/json":
            return await reject(415,"invalid_type","Use application/json.")
        sent=False
        async def replay():
            nonlocal sent
            if not sent:
                sent=True;return {"type":"http.request","body":body,"more_body":False}
            return await receive()
        return await self.app(scope,replay,send)


def create_app(database=None):
    db=Path(database or os.getenv("AERIVEL_DB",ROOT/"data"/"aerivel.sqlite3"))
    db.parent.mkdir(parents=True,exist_ok=True)
    secure=os.getenv("SECURE_COOKIES","0")=="1"
    hosts={"127.0.0.1","localhost","testserver"}
    if os.getenv("RENDER_EXTERNAL_HOSTNAME"):hosts.add(os.environ["RENDER_EXTERNAL_HOSTNAME"])
    hosts.update(h.strip() for h in os.getenv("ALLOWED_HOSTS","").split(",") if h.strip())
    public=os.getenv("PUBLIC_DEMO","0")=="1"
    def connect():
        conn=sqlite3.connect(db,timeout=10)
        conn.row_factory=sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON");conn.execute("PRAGMA busy_timeout=10000")
        return conn
    with closing(connect()) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        with conn:
            conn.executemany("INSERT OR IGNORE INTO products(slug,name,category,price_cents,stock,description,featured) VALUES (?,?,?,?,?,?,?)",
                [(p[0],p[1],p[2],p[3],p[4],p[5],i) for i,p in enumerate(PRODUCTS)])
    service=FastAPI(title="Aerivel Studio fictional storefront",version="1.0.0",docs_url=None,redoc_url=None)
    service.add_middleware(TrustedHostMiddleware,allowed_hosts=list(hosts))
    service.add_middleware(BodyLimitMiddleware)

    @service.middleware("http")
    async def protect(request,call_next):
        if request.method not in ("GET","HEAD","OPTIONS"):
            if request.headers.get("x-demo-request")!="1":
                return JSONResponse({"detail":{"code":"csrf","message":"Missing same-origin request marker."}},status_code=403)
            origin=request.headers.get("origin")
            if origin:
                try:
                    parsed=urlsplit(origin)
                    if parsed.scheme not in ("http","https") or parsed.netloc!=request.headers.get("host"):
                        return JSONResponse({"detail":{"code":"origin_denied","message":"Cross-origin modification denied."}},status_code=403)
                except ValueError:
                    return JSONResponse({"detail":{"code":"origin_denied","message":"Invalid Origin."}},status_code=403)
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Referrer-Policy"]="no-referrer"
        response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        return response

    def product(row):
        return {"slug":row["slug"],"name":row["name"],"category":row["category"],"price_cents":row["price_cents"],
                "stock":row["stock"],"description":row["description"],"image":"static/images/"+row["slug"]+".jpg"}
    def user_session(conn,request,required=True,csrf=False):
        token=request.cookies.get(COOKIE)
        row=None
        if token and len(token)<150:
            row=conn.execute("SELECT s.*,u.username FROM sessions s JOIN users u ON s.user_id=u.id WHERE s.token_hash=? AND s.expires>?",
                             (hash_token(token),int(time.time()))).fetchone()
        if not row:
            if required:fail("authentication_required","Sign in with a disposable demo account first.",401)
            return None
        if csrf and not hmac.compare_digest(row["csrf"].encode("utf-8"),request.headers.get("x-csrf-token","").encode("utf-8")):
            fail("csrf","Invalid or expired session CSRF token.",403)
        return row
    def session_json(row):
        return {"authenticated":True,"username":row["username"],"csrf":row["csrf"]} if row else {"authenticated":False}
    def create_session(conn,user_id,request,response):
        old=request.cookies.get(COOKIE)
        if old and len(old)<150:conn.execute("DELETE FROM sessions WHERE token_hash=?",(hash_token(old),))
        conn.execute("DELETE FROM sessions WHERE expires<=?",(int(time.time()),))
        token=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(32);expiry=int(time.time())+SESSION_SECONDS
        conn.execute("INSERT INTO sessions VALUES (?,?,?,?)",(hash_token(token),user_id,csrf,expiry))
        response.set_cookie(COOKIE,token,max_age=SESSION_SECONDS,httponly=True,secure=secure,samesite="strict",path="/")
        user=conn.execute("SELECT username FROM users WHERE id=?",(user_id,)).fetchone()
        return {"authenticated":True,"username":user["username"],"csrf":csrf}
    def credential_fields(body):
        username=body.username.lower()
        if not USERNAME.fullmatch(username):fail("invalid_credentials","Use a demo username of 3–24 letters/digits and . _ -.")
        if not 10<=len(body.password)<=128 or len(body.password.encode("utf-8"))>512:
            fail("invalid_credentials","Use a disposable demo password of 10–128 characters.")
        return username,body.password
    def throttle(conn,request):
        # Use server-observed IP; do not trust caller-supplied forwarding headers.
        ip=request.client.host if request.client else "unknown"
        key=hash_token(ip);cutoff=int(time.time())-300
        with conn:
            conn.execute("DELETE FROM auth_attempts WHERE attempted_at<?",(cutoff,))
            count=conn.execute("SELECT COUNT(*) FROM auth_attempts WHERE client_key=?",(key,)).fetchone()[0]
            if count>=30:fail("rate_limit","Too many sign-in attempts. Wait five minutes.",429)
            conn.execute("INSERT INTO auth_attempts VALUES (?,?)",(key,int(time.time())))
    def cart_json(conn,uid):
        rows=conn.execute("SELECT p.*,c.quantity FROM cart c JOIN products p ON p.slug=c.slug WHERE c.user_id=? ORDER BY p.featured",(uid,)).fetchall()
        items=[{**product(row),"quantity":row["quantity"],"line_total_cents":row["price_cents"]*row["quantity"]} for row in rows]
        return {"items":items,"total_cents":sum(item["line_total_cents"] for item in items),"count":sum(item["quantity"] for item in items)}
    def order_json(conn,row):
        items=[dict(item) for item in conn.execute("SELECT slug,name,price_cents,quantity FROM order_items WHERE order_id=? ORDER BY slug",(row["id"],))]
        return {"id":row["id"],"reference":f"DEMO-{row['id']:06d}","total_cents":row["total_cents"],"created_at":row["created_at"],"items":items,"status":"simulated"}
    def get_product(conn,slug):
        row=conn.execute("SELECT * FROM products WHERE slug=?",(slug,)).fetchone()
        if not row:fail("not_found","Fictional product not found.",404)
        return row

    @service.get("/")
    def home():return FileResponse(ROOT/"static"/"index.html")
    @service.get("/api/health")
    def health():return {"ok":True,"mode":"public_sample" if public else "local","simulated_checkout":True,"currency":"USD"}
    @service.get("/api/session")
    def session(request:Request):
        with closing(connect()) as conn:return session_json(user_session(conn,request,False))
    @service.post("/api/register",status_code=201)
    def register(body:Credentials,request:Request,response:Response):
        username,password=credential_fields(body)
        with closing(connect()) as conn:
            throttle(conn,request)
            salt=secrets.token_bytes(16);digest=password_hash(password,salt)
            try:
                conn.execute("BEGIN IMMEDIATE")
                if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]>=MAX_ACCOUNTS:
                    fail("demo_full","Demo account capacity reached. Restart with a fresh local demo database.",409)
                cursor=conn.execute("INSERT INTO users(username,salt,password_hash,iterations,created_at) VALUES (?,?,?,?,?)",
                                    (username,salt.hex(),digest,ITERATIONS,now()))
                result=create_session(conn,cursor.lastrowid,request,response);conn.commit();return result
            except sqlite3.IntegrityError:
                conn.rollback();fail("username_taken","Demo username is already in use.",409)
            except BaseException:conn.rollback();raise
    @service.post("/api/login")
    def login(body:Credentials,request:Request,response:Response):
        username,password=credential_fields(body)
        with closing(connect()) as conn:
            throttle(conn,request)
            row=conn.execute("SELECT * FROM users WHERE username=?",(username,)).fetchone()
            candidate=password_hash(password,bytes.fromhex(row["salt"]) if row else DUMMY_SALT,row["iterations"] if row else ITERATIONS)
            if not hmac.compare_digest(candidate,row["password_hash"] if row else DUMMY_HASH) or not row:
                fail("login_failed","Incorrect demo username or password.",401)
            with conn:return create_session(conn,row["id"],request,response)
    @service.post("/api/logout")
    def logout(request:Request,response:Response):
        with closing(connect()) as conn:
            row=user_session(conn,request,False,csrf=True)
            if row:
                with conn:conn.execute("DELETE FROM sessions WHERE token_hash=?",(row["token_hash"],))
        response.delete_cookie(COOKIE,path="/",secure=secure,httponly=True,samesite="strict")
        return {"authenticated":False}
    @service.post("/api/account/delete")
    def delete_account(body:DeleteAccount,request:Request,response:Response):
        if body.confirm is not True:fail("confirmation_required","Confirm deletion of your fictional account.")
        with closing(connect()) as conn:
            uid=user_session(conn,request,csrf=True)["user_id"]
            with conn:conn.execute("DELETE FROM users WHERE id=?",(uid,))
        response.delete_cookie(COOKIE,path="/",secure=secure,httponly=True,samesite="strict")
        return {"authenticated":False,"deleted":True}

    @service.get("/api/catalog")
    def catalog(category:str="",q:str="",sort:str="featured",max_price:int=0,in_stock:bool=False):
        if category and category not in CATEGORIES:fail("bad_category","Unknown category.")
        if len(q)>100 or not 0<=max_price<=1_000_000:fail("invalid_filter","Invalid search or price filter.")
        sorts={"featured":"featured","price_asc":"price_cents ASC, featured","price_desc":"price_cents DESC, featured","name_asc":"name ASC"}
        if sort not in sorts:fail("invalid_sort","Unknown sort.")
        conditions=[];params=[]
        if category:conditions.append("category=?");params.append(category)
        if q.strip():
            like="%"+q.strip().replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%"
            conditions.append("(name LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\')");params.extend([like,like])
        if max_price:conditions.append("price_cents<=?");params.append(max_price)
        if in_stock:conditions.append("stock>0")
        where=" WHERE "+" AND ".join(conditions) if conditions else ""
        with closing(connect()) as conn:
            return [product(row) for row in conn.execute("SELECT * FROM products"+where+" ORDER BY "+sorts[sort],params)]
    @service.get("/api/products/{slug}")
    def detail(slug:str):
        with closing(connect()) as conn:return product(get_product(conn,slug))
    @service.get("/api/cart")
    def cart(request:Request):
        with closing(connect()) as conn:return cart_json(conn,user_session(conn,request)["user_id"])
    @service.put("/api/cart/{slug}")
    def put_cart(slug:str,body:Quantity,request:Request):
        if not 0<=body.quantity<=MAX_QUANTITY:fail("bad_quantity","Choose a quantity from 0 to 20.")
        with closing(connect()) as conn:
            uid=user_session(conn,request,csrf=True)["user_id"]
            conn.execute("BEGIN IMMEDIATE")
            try:
                row=get_product(conn,slug)
                if body.quantity>row["stock"]:fail("stock_conflict","Not enough fictional stock.",409,stock=row["stock"])
                if body.quantity==0:conn.execute("DELETE FROM cart WHERE user_id=? AND slug=?",(uid,slug))
                else:conn.execute("INSERT INTO cart(user_id,slug,quantity) VALUES (?,?,?) ON CONFLICT(user_id,slug) DO UPDATE SET quantity=excluded.quantity",(uid,slug,body.quantity))
                result=cart_json(conn,uid);conn.commit();return result
            except BaseException:conn.rollback();raise
    @service.get("/api/wishlist")
    def wishlist(request:Request):
        with closing(connect()) as conn:
            uid=user_session(conn,request)["user_id"]
            return [product(row) for row in conn.execute("SELECT p.* FROM wishlist w JOIN products p ON p.slug=w.slug WHERE w.user_id=? ORDER BY p.featured",(uid,))]
    @service.put("/api/wishlist/{slug}")
    def wish(slug:str,body:Wish,request:Request):
        with closing(connect()) as conn:
            uid=user_session(conn,request,csrf=True)["user_id"];get_product(conn,slug)
            with conn:
                if body.saved:conn.execute("INSERT OR IGNORE INTO wishlist VALUES (?,?)",(uid,slug))
                else:conn.execute("DELETE FROM wishlist WHERE user_id=? AND slug=?",(uid,slug))
            return {"saved":body.saved,"slug":slug}
    @service.post("/api/checkout",status_code=201)
    def checkout(body:Checkout,request:Request):
        if body.confirm is not True:fail("confirmation_required","Confirm the fictional checkout. No real payment or shipment occurs.")
        if not KEY.fullmatch(body.checkout_key):fail("bad_key","Invalid idempotency key.")
        with closing(connect()) as conn:
            uid=user_session(conn,request,csrf=True)["user_id"]
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing=conn.execute("SELECT * FROM orders WHERE user_id=? AND checkout_key=?",(uid,body.checkout_key)).fetchone()
                if existing:
                    result=order_json(conn,existing);conn.commit();return result
                rows=conn.execute("SELECT p.*, c.quantity FROM cart c JOIN products p ON p.slug=c.slug WHERE c.user_id=? ORDER BY p.slug",(uid,)).fetchall()
                if not rows:fail("empty_cart","Your cart is empty.",409)
                for row in rows:
                    if row["quantity"]>row["stock"]:fail("stock_conflict","Stock changed for "+row["name"]+". Adjust your cart.",409,slug=row["slug"],stock=row["stock"])
                total=sum(row["price_cents"]*row["quantity"] for row in rows)
                cursor=conn.execute("INSERT INTO orders(user_id,checkout_key,total_cents,created_at) VALUES (?,?,?,?)",(uid,body.checkout_key,total,now()))
                order_id=cursor.lastrowid
                for row in rows:
                    updated=conn.execute("UPDATE products SET stock=stock-? WHERE slug=? AND stock>=?",(row["quantity"],row["slug"],row["quantity"]))
                    if updated.rowcount!=1:fail("stock_conflict","Stock changed during checkout.",409)
                    conn.execute("INSERT INTO order_items VALUES (?,?,?,?,?)",(order_id,row["slug"],row["name"],row["price_cents"],row["quantity"]))
                conn.execute("DELETE FROM cart WHERE user_id=?",(uid,))
                result=order_json(conn,conn.execute("SELECT * FROM orders WHERE id=?",(order_id,)).fetchone());conn.commit();return result
            except BaseException:conn.rollback();raise
    @service.get("/api/orders")
    def orders(request:Request):
        with closing(connect()) as conn:
            uid=user_session(conn,request)["user_id"]
            return [order_json(conn,row) for row in conn.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",(uid,))]
    @service.get("/api/orders/{identifier}")
    def single_order(identifier:int,request:Request):
        with closing(connect()) as conn:
            uid=user_session(conn,request)["user_id"]
            row=conn.execute("SELECT * FROM orders WHERE id=? AND user_id=?",(identifier,uid)).fetchone()
            if not row:fail("not_found","Simulated order not found.",404)
            return order_json(conn,row)
    service.mount("/static",StaticFiles(directory=ROOT/"static"),name="assets")
    return service

app=create_app()
