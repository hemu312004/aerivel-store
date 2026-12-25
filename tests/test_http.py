"""Real end-to-end HTTP and SQLite checks using the actual local entry point."""
import concurrent.futures
import http.cookiejar
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


class Client:
    def __init__(self,server):
        self.server=server;self.cookies=http.cookiejar.CookieJar()
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))
        self.csrf=""
    def call(self,path,method="GET",body=None,csrf=True,marker=True,headers=None,raw=None):
        data=raw if raw is not None else json.dumps(body).encode() if body is not None else None
        h={}
        if method!="GET" and marker:h["X-Demo-Request"]="1"
        if method!="GET" and csrf and self.csrf:h["X-CSRF-Token"]=self.csrf
        if data is not None:h["Content-Type"]="application/json"
        h.update(headers or {})
        req=urllib.request.Request(self.server.url+path,data=data,headers=h,method=method)
        try:r=self.opener.open(req,timeout=12)
        except urllib.error.HTTPError as e:r=e
        with r:
            content=r.read();status=r.status;result_headers=r.headers
            if "application/json" in r.headers.get("Content-Type",""):content=json.loads(content)
        return status,content,result_headers
    def register(self,username):
        status,body,headers=self.call("/api/register","POST",{"username":username,"password":"disposable-demo-pass"})
        if status!=201:raise AssertionError((status,body))
        self.csrf=body["csrf"];return body,headers
    def login(self,username,password="disposable-demo-pass"):
        status,body,headers=self.call("/api/login","POST",{"username":username,"password":password})
        if status==200:self.csrf=body["csrf"]
        return status,body,headers


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.db=Path(cls.temp.name)/"test.sqlite3"
        cls.start()
    @classmethod
    def start(cls):
        with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        cls.url=f"http://127.0.0.1:{port}"
        env=dict(os.environ,AERIVEL_DB=str(cls.db),SECURE_COOKIES="0",PUBLIC_DEMO="0")
        cls.server=subprocess.Popen([sys.executable,str(ROOT/"run.py"),"--port",str(port)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        for _ in range(120):
            try:
                with urllib.request.urlopen(cls.url+"/api/health",timeout=.4) as r:
                    if r.status==200:return
            except Exception:time.sleep(.08)
        cls.server.terminate();out,err=cls.server.communicate(timeout=5)
        raise RuntimeError("server did not start: "+err.decode(errors="replace"))
    @classmethod
    def stop(cls):
        if cls.server.poll() is None:
            cls.server.terminate();cls.server.communicate(timeout=8)
    @classmethod
    def tearDownClass(cls):cls.stop();cls.temp.cleanup()
    def client(self):return Client(self.__class__)
    def require(self,result,status):
        self.assertEqual(result[0],status,repr(result[1]));return result[1]

    def test_01_catalogue_and_ui_assets(self):
        c=self.client()
        status,html,h=c.call("/")
        self.assertEqual(status,200);self.assertIn(b"AERIVEL",html);self.assertIn(b"static/app.js",html)
        self.assertIn("default-src 'self'",h.get("Content-Security-Policy",""))
        products=self.require(c.call("/api/catalog"),200);self.assertEqual(len(products),20)
        self.assertEqual(len({p["slug"] for p in products}),20)
        for p in products:
            image=self.require(c.call("/"+p["image"]),200)
            self.assertTrue(image.startswith(b"\xff\xd8\xff"));self.assertTrue(p["image"].endswith(".jpg"))
        self.assertTrue(self.require(c.call("/static/images/hero.jpg"),200).startswith(b"\xff\xd8\xff"))
        self.assertIn(b"/api/checkout",self.require(c.call("/static/app.js"),200))
        filtered=self.require(c.call("/api/catalog?category=Workspace&sort=price_asc&max_price=6000&in_stock=true"),200)
        self.assertTrue(filtered);self.assertTrue(all(p["category"]=="Workspace" and p["price_cents"]<=6000 for p in filtered))
        self.assertEqual([p["price_cents"] for p in filtered],sorted(p["price_cents"] for p in filtered))
        self.assertEqual(self.require(c.call("/api/catalog?q=bottle"),200)[0]["slug"],"axis-bottle")
        self.assertEqual(self.require(c.call("/api/catalog?q=%25"),200),[])
        self.assertEqual(self.require(c.call("/api/products/arc-lamp"),200)["name"],"Arc No. 01 Lamp")
        self.require(c.call("/api/catalog?sort=arbitrary"),400);self.require(c.call("/api/products/no-such-product"),404)

    def test_02_password_hash_session_and_login(self):
        c=self.client()
        self.require(c.call("/api/cart"),401)
        self.require(c.call("/api/register","POST",{"username":"xy","password":"short"}),400)
        result,headers=c.register("auth-test")
        self.assertTrue(result["authenticated"]);self.assertIn("HttpOnly",headers.get("Set-Cookie",""))
        self.assertIn("SameSite=strict",headers.get("Set-Cookie",""))
        with sqlite3.connect(self.db) as db:
            salt,digest,iterations=db.execute("SELECT salt,password_hash,iterations FROM users WHERE username='auth-test'").fetchone()
            self.assertNotEqual(digest,"disposable-demo-pass");self.assertEqual(len(salt),32);self.assertEqual(len(digest),64);self.assertGreaterEqual(iterations,600000)
            stored=db.execute("SELECT token_hash FROM sessions WHERE user_id=(SELECT id FROM users WHERE username='auth-test')").fetchone()[0]
            cookie=next(iter(c.cookies)).value
            self.assertNotEqual(cookie,stored);self.assertEqual(len(stored),64)
        self.require(c.call("/api/session"),200)
        self.require(c.call("/api/logout","POST",csrf=False),403)
        self.require(c.call("/api/logout","POST"),200)
        self.assertFalse(self.require(c.call("/api/session"),200)["authenticated"])
        self.assertEqual(c.login("auth-test","wrong-password")[0],401)
        self.assertEqual(c.login("auth-test")[0],200)
        self.require(c.call("/api/register","POST",{"username":"auth-test","password":"disposable-demo-pass"}),409)

    def test_03_csrf_origin_bounded_inputs(self):
        c=self.client();c.register("security-test")
        self.require(c.call("/api/cart/arc-lamp","PUT",{"quantity":1},csrf=False),403)
        self.require(c.call("/api/cart/arc-lamp","PUT",{"quantity":1},marker=False),403)
        self.require(c.call("/api/cart/arc-lamp","PUT",{"quantity":1},headers={"Origin":"https://unrelated.example"}),403)
        self.require(c.call("/api/cart/arc-lamp","PUT",{"quantity":1},headers={"Content-Type":"text/plain"}),415)
        self.require(c.call("/api/cart/arc-lamp","PUT",raw=b"x"*9000),413)
        self.require(c.call("/api/cart/arc-lamp","PUT",{"quantity":True}),422)
        self.require(c.call("/api/cart/arc-lamp","PUT",{"quantity":-1}),400)
        self.require(c.call("/api/cart/arc-lamp","PUT",{"quantity":21}),400)
        self.require(c.call("/api/cart/arc-lamp","PUT",{"quantity":20}),409)

    def test_04_cart_wishlist_user_isolation_and_reload(self):
        a,b=self.client(),self.client();a.register("bag-test-a");b.register("bag-test-b")
        bag=self.require(a.call("/api/cart/folio-notebook","PUT",{"quantity":2}),200)
        self.assertEqual(bag["count"],2);self.assertEqual(bag["total_cents"],4800)
        self.require(a.call("/api/wishlist/folio-notebook","PUT",{"saved":True}),200)
        self.assertEqual(self.require(b.call("/api/cart"),200)["count"],0);self.assertEqual(self.require(b.call("/api/wishlist"),200),[])
        self.require(a.call("/api/logout","POST"),200);self.assertEqual(a.login("bag-test-a")[0],200)
        self.assertEqual(self.require(a.call("/api/cart"),200)["count"],2)
        self.assertEqual(self.require(a.call("/api/wishlist"),200)[0]["slug"],"folio-notebook")
        a2=self.client();a2.cookies=a.cookies;a2.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(a2.cookies))
        self.assertEqual(self.require(a2.call("/api/cart"),200)["count"],2)
        self.require(a.call("/api/wishlist/folio-notebook","PUT",{"saved":False}),200)
        self.assertEqual(self.require(a.call("/api/wishlist"),200),[])
        self.assertEqual(self.require(a.call("/api/cart/folio-notebook","PUT",{"quantity":0}),200)["count"],0)

    def test_05_checkout_real_atomic_order_and_idempotency(self):
        a,b=self.client(),self.client();a.register("checkout-test-a");b.register("checkout-test-b")
        slug="axis-bottle";stock=self.require(a.call("/api/products/"+slug),200)["stock"]
        self.require(a.call("/api/cart/"+slug,"PUT",{"quantity":3}),200)
        self.require(a.call("/api/checkout","POST",{"confirm":False,"checkout_key":"demo_checkout_001"}),400)
        self.require(a.call("/api/checkout","POST",{"confirm":True,"checkout_key":"demo_checkout_001","card":"should-not-be-accepted"}),422)
        order=self.require(a.call("/api/checkout","POST",{"confirm":True,"checkout_key":"demo_checkout_001"}),201)
        self.assertEqual(order["status"],"simulated");self.assertEqual(order["total_cents"],12600)
        self.assertEqual(order["items"][0]["quantity"],3);self.assertEqual(order["items"][0]["price_cents"],4200)
        self.assertEqual(self.require(a.call("/api/cart"),200)["count"],0)
        self.assertEqual(self.require(a.call("/api/products/"+slug),200)["stock"],stock-3)
        repeat=self.require(a.call("/api/checkout","POST",{"confirm":True,"checkout_key":"demo_checkout_001"}),201)
        self.assertEqual(repeat["id"],order["id"]);self.assertEqual(len(self.require(a.call("/api/orders"),200)),1)
        self.assertEqual(self.require(a.call("/api/products/"+slug),200)["stock"],stock-3)
        self.require(b.call("/api/orders/"+str(order["id"])),404);self.assertEqual(self.require(b.call("/api/orders"),200),[])
        self.require(a.call("/api/checkout","POST",{"confirm":True,"checkout_key":"demo_checkout_002"}),409)

    def test_06_concurrent_stock_checkout(self):
        a,b=self.client(),self.client();a.register("concurrent-a");b.register("concurrent-b")
        slug="cove-seat";stock=self.require(a.call("/api/products/"+slug),200)["stock"]
        self.assertEqual(stock,3)
        for c in [a,b]:self.require(c.call("/api/cart/"+slug,"PUT",{"quantity":3}),200)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(c.call,"/api/checkout","POST",{"confirm":True,"checkout_key":"race-demo-key-"+str(i)}) for i,c in enumerate([a,b])]
            results=[f.result(timeout=15) for f in futures]
        self.assertEqual(sorted(r[0] for r in results),[201,409]);self.assertEqual(self.require(a.call("/api/products/"+slug),200)["stock"],0)
        winner,loser=(a,b) if results[0][0]==201 else (b,a)
        self.assertEqual(len(self.require(winner.call("/api/orders"),200)),1);self.assertEqual(self.require(winner.call("/api/cart"),200)["count"],0)
        self.assertEqual(len(self.require(loser.call("/api/orders"),200)),0);self.assertEqual(self.require(loser.call("/api/cart"),200)["count"],3)
        self.require(loser.call("/api/cart/"+slug,"PUT",{"quantity":0}),200)

    def test_07_server_restart_preserves_state(self):
        c=self.client();c.register("restart-demo")
        self.require(c.call("/api/cart/line-organizer","PUT",{"quantity":1}),200)
        self.require(c.call("/api/wishlist/line-organizer","PUT",{"saved":True}),200)
        self.stop();self.start()
        self.assertTrue(self.require(c.call("/api/session"),200)["authenticated"])
        self.assertEqual(self.require(c.call("/api/cart"),200)["count"],1)
        self.assertEqual(self.require(c.call("/api/wishlist"),200)[0]["slug"],"line-organizer")

    def test_08_privacy_delete_account(self):
        a,b=self.client(),self.client();a.register("delete-demo");b.register("preserve-demo")
        self.require(a.call("/api/wishlist/terra-vase","PUT",{"saved":True}),200)
        self.require(a.call("/api/cart/terra-vase","PUT",{"quantity":1}),200)
        order=self.require(a.call("/api/checkout","POST",{"confirm":True,"checkout_key":"delete-demo-order"}),201)
        self.require(a.call("/api/account/delete","POST",{"confirm":False}),400)
        self.require(a.call("/api/account/delete","POST",{"confirm":True},csrf=False),403)
        self.require(a.call("/api/account/delete","POST",{"confirm":True}),200)
        self.assertFalse(self.require(a.call("/api/session"),200)["authenticated"])
        self.assertEqual(a.login("delete-demo")[0],401)
        with sqlite3.connect(self.db) as db:
            self.assertIsNone(db.execute("SELECT id FROM users WHERE username='delete-demo'").fetchone())
            self.assertIsNone(db.execute("SELECT id FROM orders WHERE id=?",(order["id"],)).fetchone())
            self.assertEqual(db.execute("SELECT COUNT(*) FROM order_items WHERE order_id=?",(order["id"],)).fetchone()[0],0)
        self.assertTrue(self.require(b.call("/api/session"),200)["authenticated"])

if __name__=="__main__":unittest.main(verbosity=2)
