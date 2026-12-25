# Aerivel Studio — Verification report
**Verified:** 8 real HTTP / SQLite integration test groups, 5 frontend-script scenarios against an isolated real HTTP backend, and a real desktop browser end-to-end smoke test. No live merchant transaction.

Environment: Python 3.12.16, FastAPI 0.141.1, Uvicorn 0.52.1, Node.js 24.24.0, temporary SQLite databases, localhost.

## Real API and database
Run `python -m unittest discover -s tests -p "test_http.py" -v`.
1. Actual UI entry point and local assets served, all 20 product photo assets present; catalogue search, filters, stock, sort, detail and invalid input cases.
2. Register/login/logout, strict cookie flags, salted PBKDF2 hashes and hashed session token verified in SQLite, wrong credentials and duplicate username.
3. CSRF missing-token and missing request-marker rejection, cross-origin rejection, MIME/body limit and strict quantity/stock validation.
4. Per-account cart and wishlist isolation, cookie reuse/refresh behavior, logout/re-login, quantity/removal.
5. Real database checkout, server-calculated total, explicit simulated-confirmation requirement, rejection of unrecognized (payment-like) fields, snapshot order values and stock decrease, cart clear, idempotent repeated request, owner-only order retrieval.
6. Two concurrent users attempting to buy the last three stock units: exactly one succeeds, one stock conflict; stock remains zero, successful cart clears, rejected cart remains intact, no second order.
7. Restart actual server against same SQLite file: session, cart, wishlist survive.
8. Confirmed account deletion requires valid CSRF; stored account and order/item data removed, other user's session remains active.

## Frontend script against real HTTP
Run `node tests/verify_ui.cjs`.
- Catalogue loads 20 actual products, category filtering and reset.
- Product detail, guest sign-in prompt, demo account registration and add-to-bag.
- Wishlist toggle and saved-products view.
- Cart quantity change, explicit acknowledgement, simulated checkout, resulting order history.
- Logout/re-login and restored account history. Actual local API only.

All passed. The frontend uses a dependency-free minimal DOM event model here; a real browser was not used for this test. JavaScript syntax checks passed. Actual JPEG assets are served by the real API with source-only photo credits.

## Original vector edition desktop browser smoke test — December 25, 2026
A real desktop browser displayed the website through a managed local preview (observed viewport 1349 × 926). It ran the original application with a separate temporary SQLite database, using the ordinary loopback development configuration without changing release Host/Origin security policies. Verified:
- Homepage and original illustrations rendered; catalogue showed 20 products. Living filter showed five; under-$40 filtering found Form Ceramic Bowl, whose detail view rendered.
- Guest add-to-bag prompted sign-in; registration of a fictional test account completed the pending add. Wishlist and signed-in state persisted after refresh.
- Bag quantity changed from one to two; displayed total was $76. The fictional checkout required explicit acknowledgement, produced DEMO-000001, cleared the bag, and reduced stock from 12 to 10.
- Order history displayed the two bowls and $76 total; sign-out/sign-in restored the account history and wishlist.
- Deleted only the fictional test account through the UI and verified the signed-out Account control, deletion confirmation and 20-product catalogue.
- No real payment or delivery information was supplied, no merchant transaction occurred and no external hosting was used. Temporary preview stopped after QA.

## Remaining verification gates
Mobile-width browser layout, cross-browser and keyboard/accessibility testing remain unverified. Photo assets are separately verified by the Browser Edition desktop preview; this full-stack photo edition has not yet received a separate browser test. The Render configuration is prepared only: no hosting/account/URL has been created, no secure-cookie/HTTPS live deployment tested, no money spent. This demonstration is not a production commerce or security assurance product.
