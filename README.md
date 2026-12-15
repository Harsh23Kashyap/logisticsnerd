# LogisticsNerd

Start at **Business setup & records**. The three workspaces share a PostgreSQL database. Changes made with the forms persist.

1. Create the workspace, then add an item and a customer. The SKU is your own product code.
2. In **Customer orders**, create an order, open its lines and add each item. For USD, enter the unit price in cents. Check quantities and dates before submitting. Submission locks the order.
3. In **Purchasing**, match the order number under **Customer demand**. Add suppliers and stock locations in Business when needed. Record the supplier’s quote, prepare and allocate the purchase, then have an authorized person check and approve it.
4. Record what actually arrives. Use reservation splits to set goods aside for a customer. In **Shipping**, prepare a shipment, dispatch it when the goods leave, and record carrier updates manually.

## Ask LogisticsNerd

Open the chat and try **What next?**, **Explain this screen** or **Which fields are required?**. Click a form field to focus the question. The default beginner guide follows the current task. Ask “Where was I?” to resume. On refresh, the guide checks saved order lines. One delivered shipment does not finish an order that still has outstanding items. Use **Check my work** to find a missing or invalid field. Chat can flag an excessive shipment quantity or reservation split. Compare names, prices and dates with the original documents yourself.

Open **More tools** to switch between **Beginner · step by step** and **Short answers**, browse topics or get help with a particular form. Local mode also offers record checks there.

Use **Browse logistics topics** for short explanations and examples. Try **What is a backorder?**, **Give me an example** or **Compare FIFO and FEFO**. The library covers receiving, stock, purchasing, warehouse work, delivery and returns. Further reading opens an external site only when you select a link.

To check a saved delivery locally, note its receipt number after saving. In **Purchasing → Purchase progress**, enter it in **Receipt number for chat**, select **More tools → Record context → Saved receipt** in chat and ask **Which purchase order is this receipt linked to?** For a delivery still on the form, choose **Selected receipt line**. The guide checks one purchase line at a time.

Ordinary conversation, the open panel and an unsent general question follow you between pages in the same tab. Use **More tools → Clear conversation → Clear chat** to erase the history and draft. Keep passwords and confidential information out of chat. A record check expires when you change the form or leave the page. A confirmed review shows instructions. Only the workspace form saves a change.

In local chat, try “Ana ordered 13 white cups”, “I sent five to Ana”, “Actually six”, then “What is a backorder?” and “How many do I still owe her?” The guide can recall seven remaining and preview “What if I send two more?” without recording a shipment. With local setup configured, encrypted order facts survive closing the browser in the same profile, workspace, actor and page. Anyone using that profile with the same local workspace can recall them. **Clear chat** also erases remembered orders on all three pages for that workspace and actor. Use a separate message for each movement and say “more” for another delivery. Check saved records before acting. [Order memory, supported wording and limits](docs/standalone/local-ai/conversations/order-memory/README.md)

### Local setup

Use a Node version supported by [package.json](package.json), Python 3.11+ and a dedicated PostgreSQL workspace. Follow [database and owner setup](docs/purchasing/setup.md#local-runtime) for the migration and private settings. Copy [.env.example](.env.example) to `.env.local` only for a new setup. Keep the API token on the server. Verified record checks require PostgreSQL on this computer.

```sh
npm ci
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-purchasing-dev.txt
```

The [Ministral testing release](https://github.com/somadisingh/logisticsnerd/releases/tag/ministral-3-8b-2512-q4-k-m-v1) includes the exact Ollama weights, checksum verification, installation instructions and license.

On a Mac with the [local model cache](scripts/run-local-guide.sh), run `npm run dev:guide`. This starts local Ollama, the API and Vite. Open [LogisticsNerd](http://127.0.0.1:5173/) and stop them together with Ctrl+C. The launcher uses the configured database. It does not migrate, seed, download weights or change database settings.

Without the model, [start the API and Vite separately](docs/purchasing/setup.md#local-runtime). Built-in help remains available. To use a separately managed local Ollama, set `LOGISTICS_GUIDE_OLLAMA_PORT` to its port before starting Vite. The selector expects `ministral-3:8b-instruct-2512-q4_K_M`. Vite development and preview support local inference and record checks. Hosted pages run built-in help and the topic library inside the browser. Hosted chat has no access to Ministral, the saved receipt lookup or the record review tools. [Hosted installations](documentation/hosting-standalone.md) require an owner password.

## Verify a change

```sh
npm test
npm run test:knowledge
npm run build:production
npm run test:hosting
.venv/bin/python -m unittest discover -s tests_python
.venv/bin/python -m unittest discover -s tests_api
.venv/bin/python scripts/test-postgres.py
npx playwright install chromium
npm run test:guide
npm run test:guide:hosted
```

The browser test needs free ports 8001 and 5187. The hosted browser test also uses 5188. It creates a disposable database, enters an order in Chromium and follows it through delivery. For additional language checks, start `bash scripts/run-local-guide.sh` separately and run `LOGISTICS_GUIDE_OLLAMA_PORT=11438 npm run test:guide`.

See [Business records](docs/purchasing/business-workspace.md), [Purchasing](docs/purchasing/setup.md), [Shipping](docs/purchasing/shipping-workspace.md), the [knowledge audit](docs/standalone/results/logistics-library-2026-12-12.md), the [LocalAI review](docs/standalone/results/local-guide-2026-12-12.md) and [experiment reproducibility notes](docs/standalone/local-ai/README.md). Earlier sample workflows, supplier comparisons and parcel experiments are historical fixtures. Their pages and APIs have been retired.
