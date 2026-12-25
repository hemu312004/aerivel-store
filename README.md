# Aerivel Studio

A full-stack ecommerce storefront for a fictional editorial home and lifestyle brand.

## Features
- 20 illustrated products, categories, search, sort and product-detail views.
- Secure demo account sessions, persistent carts and wishlists.
- Transactional stock checks, idempotent simulated checkout and account-specific order history.

## Run locally

```bash
python -m pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:8770. Create a fictional demo account using a disposable password, then try the catalogue, bag and simulated checkout.

```bash
python -m unittest discover -s tests -p "test_http.py" -v
node tests/verify_ui.cjs
```

Eight actual HTTP/database test groups and five frontend-script scenarios passed, including account isolation, persistence, concurrent stock checks and duplicate checkout retries.

Desktop browser end-to-end smoke check: filtered Living products, opened a product, registered a fictional account, added/saved a product, refreshed to verify persisted state, changed quantity, created a simulated order, checked stock/order history and re-login persistence, then deleted the fictional account.

[Architecture and verification](docs/implementation.md)

**Stack:** Python, FastAPI, SQLite, JavaScript, HTML, CSS, original SVG illustrations.

The checkout is a simulation: no real payments, shipping, addresses, card details or merchant transactions. Independent AI-assisted portfolio project with fictional products, not client work.
