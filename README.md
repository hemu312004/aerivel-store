# Aerivel Studio — Original full-stack ecommerce demo

**Independent AI-assisted portfolio practice project, not a client project or functioning merchant.** Aerivel Studio, the twenty products, prices and initial inventory are fictional, represented by Pexels licensed stock photos. No real payment, shipping, address, card, email or merchant transaction is involved. Hemanth should personally review the code, run the application and tests, and understand its limitations before presenting it professionally.

## Run locally
Prerequisites: Python 3.12 (verified with 3.12.16). On Windows PowerShell, extract this folder and run:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
```

On macOS/Linux use `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements.txt` and `.venv/bin/python run.py`. The dependencies are open-source; no paid API or account is required. Open **http://127.0.0.1:8770** in Chrome/Edge or another modern browser. The runner binds only to loopback. Stop it with Ctrl+C.

### Try the end-to-end demo
1. Browse any of four categories or search by product name. Filter by price/in-stock and sort; open a product description.
2. Click Account → Create demo account. Choose a fictional username (3–24 permitted characters) and disposable password (10–128 chars). **Never reuse real credentials.**
3. Save a product to wishlist and add a product to Bag. Change the quantity; refresh and verify both still exist.
4. In the bag, acknowledge the fictional-order checkbox, then create a demo order. There is no address or payment form. Check that total/stock changes and the bag clears.
5. Account → View simulated orders. Sign out and sign back in to confirm order history persists. Delete demo account and data only if you want to remove those records; shared sample stock is not restored.

## What is implemented
- 20 fictional inventory records with licensed photography; catalogue search, four categories, price and stock filters, sorting, product details.
- SQLite-backed fictional accounts/session cookies, independent per-account cart, wishlist and order history.
- Real PBKDF2-HMAC-SHA256 salted password hashes (600,000 rounds), cryptographically random session tokens stored as hashes, HttpOnly and SameSite=Strict cookies, 8-hour expiration, rotation and logout. Secure cookie mode enabled for prepared HTTPS deployment.
- Strict JSON models, 8 KiB bounded requests, login throttling, origin checks and session CSRF token for mutating requests, parameterized SQL, browser security headers.
- Checkout uses authoritative database prices, verifies current stock, locks a SQLite write transaction, performs guarded decrements, snapshots ordered item name/price/quantity, clears cart and commits atomically. Per-user checkout keys prevent duplicate orders on a retry.
- User-scoped order lookup and account deletion. No payment or customer address data exists in the model. No admin/inventory dashboard or merchant integrations are implied.

## Architecture
```
Browser (local HTML/CSS/JavaScript + licensed JPEG photos)
      │ same-origin HTTP + JSON + session cookie / CSRF token
      ▼
FastAPI application ─── catalogue and validated API routes
      │ parameterised queries, transaction and constraints
      ▼
SQLite ─ users, sessions, products, carts, wishlist, orders, order_items
```

**Paths:** app.py (API and data model), catalogue.py (original synthetic data), static/ (UI and photo assets), tests/test_http.py (real HTTP/DB tests), tests/verify_ui.cjs (frontend execution against real HTTP using a simulated DOM), LICENSE (MIT code only), PHOTO_CREDITS.md (Pexels image license and source pages).

### Local data and privacy
Default SQLite file is `data/aerivel.sqlite3`; override with environment variable `AERIVEL_DB`. The folder is ignored by Git and runtime databases are excluded from the source package. Data persists across server restart on the same local disk. Users can remove their fictional account and related records through the authenticated confirmation action. To reset *all* fictional accounts/products on your own local machine, stop the server first and move the demo database and related WAL/SHM files to a safe backup location, then restart; no real data should ever be stored.

This is intentionally a **single-instance demo, not production ecommerce**. Auth throttling is basic and IP-based. No password recovery/email/2FA, no real checkout, taxes, inventory replenishment, payment gateway, shipping, refunds, customer identity collection, monitoring or production security certification. Stock is shared between fictional accounts, so one demo order can leave less stock for another user. User credentials must be disposable. Use only local or approved HTTPS sample-demo hosting; do not use it for actual sales or sensitive data.

## Verification
Run the tests from the extracted repository:

```
python -m unittest discover -s tests -p "test_http.py" -v
node tests/verify_ui.cjs
```

The HTTP suite starts the actual FastAPI server on loopback with temporary SQLite databases. Node.js 24 was used for the optional frontend-script test; no npm installation is required. It executes the website scripts, synthesizes DOM events, and submits requests to a real isolated backend; it is not a browser layout test. All 8 HTTP test groups and 5 frontend-script scenarios passed in the cloud. See TEST_RESULTS.md. The original vector edition passed a real desktop browser smoke test through an isolated managed local preview, including the catalogue, product detail, guest registration, cart, wishlist, refresh, fictional checkout, order history, sign-out/sign-in and demo account deletion flow. Mobile-width layout, cross-browser compatibility and accessibility still need hands-on testing before any public launch.

## Free deployment configuration (prepared, not deployed)
`render.yaml` configures a single **Free** Render web service, HTTPS Secure cookies, fictional public-demo mode and a temporary SQLite database. Render may sleep and its free filesystem is ephemeral: data can reset on restart/redeploy. Each account's cart/wishlist/order records remain user-scoped while the app runs, but inventory is shared. This configuration does not create an actual Render account, service or URL. Verify free-plan terms, cost caps, HTTPS and allowed host, then test the deployed URL and credentials with **fictional** data before making it public. No plan upgrade, domains, paid disk/database or payment details are authorised. [Render free limits](https://render.com/docs/free). A local version is the default and is fully usable without publishing.

This photo edition replaces the vector illustration assets with 21 actual licensed stock photographs, separately credited in PHOTO_CREDITS.md (source-only). Images are illustrative, not real merchant goods, and no photographer or pictured subject endorses the demo. For a fresh run use a new demo SQLite file because earlier vector-edition databases preserve their seeded product names. Existing data is not migrated or overwritten.
