# Aerivel Studio — Browser Edition

An independently built, AI-assisted fictional storefront portfolio demonstration. The distinctive storefront design comes from the separate Aerivel Studio full-stack source project; this edition uses real illustrative stock photography, licensed by Pexels (see PHOTO_CREDITS.md). This edition is a static site that works without a server API or paid service. There are no credentials, payment fields, real products or shipping.

## Run
Open index.html on a modern browser, or serve the folder with `python -m http.server 8000` and open localhost:8000. Browser storage may be restricted for file URLs; a local HTTP server is preferred.
For GitHub Pages, publish the folder contents at repository root using Pages / Deploy from branch; all links/assets are relative and no build is needed.

- Search, filter category, sort, price and stock across 20 fictional products represented by stock photographs.
- Inspect product detail, add or remove bag quantities, save and view wishlist.
- Confirm simulated orders, inspect history under My studio, observe sample stock changes, and reset the browser's own demo data.
- Data persists in the current browser via localStorage. It is not shared between browsers or synced across devices, and can be cleared by browser settings. Different simultaneous tabs are not transactional. Demo data is editable locally and not appropriate for real transactions or sensitive information. No network API or credentials.
- For genuine database-backed login, authorization, stock transactions and multi-user isolation, see the **separate full-stack source edition**. This static edition does not claim any of those server capabilities.

## Tests
`node tests/test-store.cjs` verifies the real browser data module through its entry point, including category/price filtering, detail, stock guard, persistence, wishlist, confirmation guard, checkout calculations, stock decrement, empty bag guard and reset.
`node --check static/app.js && node --check static/browser-store.js` verifies script syntax.

MIT source-code license only; photographs are under Pexels license. AI-assisted portfolio concept, to be reviewed by the portfolio owner. Fictional inventory, no client work.
