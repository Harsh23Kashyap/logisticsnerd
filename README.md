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

### Check quantities and prices

Enter all figures for one calculation in one message. Use digits and give each quantity a label. **Checked calculation** means the guide checked the arithmetic on your figures. Verify the actual order or stock record separately. These calculations leave orders, forms and saved chat balances unchanged.

| Try asking | Result |
| --- | --- |
| Ordered 55, shipped 12 and shipped 9 more. How many left? | 34 outstanding |
| Received 50, 3 damaged and 8 reserved. How many available? | 47 usable and 39 available |
| 5 mugs cost $12.50. Unit price? | 250 cents each |
| Split USD 10 freight across 3 shipments | One share of USD 3.34 and two of USD 3.33 |
| 12.5% off $19.99 | USD 17.49 payable |

Use USD, EUR or GBP for two-decimal currency amounts. The guide reads $ as USD. For supplier returns, give separate counts, such as “40 received, 3 damaged, 2 returned to supplier”. [Calculation rules and limits](docs/standalone/results/ministral-phase-4-2026-12-15.md)

### Local setup

Use a Node version supported by [package.json](package.json), Python 3.11+ and a dedicated PostgreSQL workspace. Follow [database and owner setup](docs/purchasing/setup.md#local-runtime) for the migration and private settings. Copy [.env.example](.env.example) to `.env.local` only for a new setup. Keep the API token on the server. Verified record checks require PostgreSQL on this computer.

```sh
npm ci
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-purchasing-dev.txt
```

On a configured Mac, run `npm run dev:guide`. The launcher prefers stock MLX on Apple Silicon when its environment and weights are present. Otherwise it starts Ollama. The startup log names the backend. Open [LogisticsNerd](http://127.0.0.1:5173/) and stop the local model, API and Vite together with Ctrl+C. The launcher uses your configured database. It does not migrate, seed or download weights.

#### Model setup

For stock MLX, use Python 3.12 on Apple Silicon. The following commands prepare the shared MLX environment and download approximately 5.6 GB from the pinned MLX Community revision. Skip installation if the environment is already provisioned.

```sh
venv=.local-planning/local-ai/gemma-qlora/venv
python3.12 -m venv "$venv"
"$venv/bin/python" -m pip install mlx==0.32.5 mlx-lm==0.32.2 transformers==5.26.0 llguidance==1.9.1
"$venv/bin/python" scripts/prepare_guide_mlx.py
LOGISTICS_GUIDE_BACKEND=mlx npm run dev:guide
```

Use `LOGISTICS_GUIDE_BACKEND=ollama npm run dev:guide` to force the [Ollama fallback](scripts/run-local-guide.sh). The [Ollama release](https://github.com/somadisingh/logisticsnerd/releases/tag/ministral-3-8b-2512-q4-k-m-v1) includes weights and installation instructions. The separate [experimental MLX adapter](https://github.com/somadisingh/logisticsnerd/releases/tag/ministral-3-8b-2512-mlx-lora-v1) is for offline evaluation only. The app never loads it.

Without the model, [start the API and Vite separately](docs/purchasing/setup.md#local-runtime). Built-in help remains available. To use a separately managed local Ollama, set `LOGISTICS_GUIDE_OLLAMA_PORT` to its port before starting Vite. The Ollama selector expects `ministral-3:8b-instruct-2512-q4_K_M`. Vite development and preview support local inference and record checks. Hosted pages run built-in help and the topic library inside the browser. Hosted chat has no access to Ministral, the saved receipt lookup or the record review tools. [Hosted installations](documentation/hosting-standalone.md) require an owner password.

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

The browser test needs free ports 8001 and 5187. The hosted browser test also uses 5188. It creates a disposable database, enters an order in Chromium and follows it through delivery. For the 25 live selector checks, run `npm run test:guide -- --with-model` with port 11439 free. Set `LOGISTICS_GUIDE_BACKEND=mlx` or `LOGISTICS_GUIDE_BACKEND=ollama` to compare the same questions on each runtime.

See [Business records](docs/purchasing/business-workspace.md), [Purchasing](docs/purchasing/setup.md), [Shipping](docs/purchasing/shipping-workspace.md), the [knowledge audit](docs/standalone/results/logistics-library-2026-12-12.md), the [LocalAI review](docs/standalone/results/local-guide-2026-12-12.md) and [experiment reproducibility notes](docs/standalone/local-ai/README.md). Earlier sample workflows, supplier comparisons and parcel experiments are historical fixtures. Their pages and APIs have been retired.
