# EcoMart — AI-powered food rescue marketplace

**A food-rescue system for local stores:** reduce avoidable grocery waste, help families find affordable near-expiry food, and route eligible surplus to community partners or biomass recovery.

> **Demo status:** This is a Python rewrite of the submitted EcoMart Java prototype. The first launch creates a local SQLite database and seeds a synthetic sample catalog. Partner names are demo records. Checkout is simulated; no real payment is processed. Live generative AI requires a provider API key. Without it, clearly labelled offline fallbacks keep the demo usable.

## Why it matters

The UNEP *Food Waste Index Report 2024* includes a Pakistan household estimate of **130 kg per person per year** (30.75 million tonnes annually in its table, with **medium confidence**). This is a modeled country estimate, not a measurement from EcoMart and not a claim that every household wastes this amount. EcoMart addresses one practical part of the problem: unsold food at the retail edge can be discounted while still safe, offered to shoppers, or routed for recovery based on its condition.

Source: [UNEP Food Waste Index Report 2024 — country estimates table](https://www.oneplanetnetwork.org/sites/default/files/from-crm/food_waste_index_report_2024.pdf#page=188).

## Dashboard preview

![Static EcoMart dashboard design preview](docs/dashboard_preview.png)

*This is a static visual design preview with illustrative values, not a screenshot of a running app. The live dashboard reads its metrics from the local SQLite database.*

## What is included

### Shopper experience
- Browse stock by category, name or barcode.
- Automatic expiry markdowns: **50%** at 0–2 days, **35%** at 3–5 days, and **20%** inside the product alert window / up to 10 days.
- Basket and checkout with FEFO (first-expiring, first-out) stock deduction.
- Optional saved Leaf Coins when a shopper supplies a phone number used in a previous demo checkout.
- Optional Rs 50 meal sponsorship.
- Cash-on-delivery or **simulated card** selection. No card number, expiry date or CVV is requested or stored.

### AI studio
- **AI recipe generator:** uses currently sellable inventory and prioritizes products expiring soon.
- **Budget shopper assistant:** recommends an in-stock rescue basket based on budget and household size.
- **Multilingual listing writer:** drafts clear English or Urdu rescue listings using verified inventory details.
- **Photo-to-listing:** a vision model can suggest the visible product name and category. It must not infer expiry, food safety, actual market price or a guaranteed discount; a manager reviews the draft.
- **Community thank-you writer:** prepares short English / Urdu partner messages.
- **Provider boundary + offline fallback:** all calls go through `AIProvider` / `AIService`. If the key is missing or a request fails, the interface labels the response **Offline fallback** instead of pretending it came from a model.

### Store and community operations
- Add products, add stock batches and update regular prices.
- View batch-level expiry and sellable stock.
- Suggest donation actions for eligible in-date food.
- Route expired or near-unfresh produce away from human consumption to biomass/compost demo partners.
- Track pending, confirmed, collected and cancelled recovery records.
- Review orders and update fulfilment progress.

### Impact dashboard
- Counts completed orders and approved recovery actions.
- Shows estimated food saved, a modeled CO₂ estimate, meal sponsorships and recovery value.
- Distinguishes transaction counts from environmental estimates and demo-partner records.

## Technology

- Python 3.10+
- Streamlit dashboard
- SQLite persistence
- Plotly charts / Pandas reporting
- Groq OpenAI-compatible Chat Completions API (optional)
- `requests` + `python-dotenv`

## Run locally (Windows)

1. Install Python 3.10 or newer.
2. Extract the ZIP.
3. Double-click `run.bat`, or open PowerShell in this folder and run:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m streamlit run app.py
```

4. Open the local URL printed by Streamlit (normally `http://localhost:8501`).
5. First launch creates `data/ecomart.db` and inserts sample products. The database is local and ignored by Git.

### Enable live AI

1. Create a Groq API key in the Groq developer console.
2. Put it in `.env` as `GROQ_API_KEY=...`.
3. Keep the model IDs from `.env.example` or replace them with models enabled for your account.
4. Restart Streamlit.

Current API integration uses the OpenAI-compatible endpoint at `https://api.groq.com/openai/v1/chat/completions`. The text and vision model IDs are configurable in `.env`. Model availability, limits and pricing can change; check the provider console before the demo. Do not add API keys to GitHub or the code.

**No-key demo:** All market, checkout, inventory and recovery features work locally. AI pages return labelled local fallback suggestions; photo analysis explicitly says that no image was interpreted until a live vision model is configured.

## Main navigation

| Page | Demo action |
|---|---|
| Overview | Show near-expiry inventory and key metrics |
| Rescue Market | Add a discounted item and place a simulated order |
| AI Kitchen | Generate a recipe or a household-budget basket; show the live/fallback indicator |
| Store Console | Add a product, batch or price adjustment |
| Orders & Recovery | Review an order and update its fulfilment status |
| Community Recovery | Approve a donation / biomass route and track it |
| Impact Reports | Show transactions and clearly marked modeled impact |

## Architecture

```mermaid
flowchart TD
    UI[Streamlit dashboard]
    UI --> Market[Market and checkout]
    UI --> Store[Store console]
    UI --> Recovery[Community recovery]
    UI --> AIStudio[AI studio]
    UI --> Reports[Impact reports]
    Market --> Services[Business services]
    Store --> Services
    Recovery --> Services
    Reports --> Services
    Services --> DB[(SQLite database)]
    AIStudio --> AIService[AIService]
    AIService --> Provider[AIProvider interface]
    Provider --> Groq[Groq-compatible API]
    AIService --> Fallback[Offline local fallback]
```

### Patterns and design choices

- **Strategy:** `services/pricing.py` centralizes expiry markdown logic so pricing rules are not duplicated across screens.
- **Repository / service separation:** `database.py` owns SQLite access; inventory, checkout, recovery and analytics modules hold use-case logic.
- **Provider adapter:** `AIProvider` isolates the external model call. `GroqCompatibleProvider` is the implementation; `AIService` owns prompting, fallback and source labelling.
- **FEFO inventory allocation:** checkout deducts the nearest-expiring eligible batch first, reducing the chance that newer stock is used while older stock expires.
- **Transaction boundary:** checkout and recovery approval use SQLite transactions so a partial stock deduction is rolled back on failure.

## Impact calculations and limitations

The initial data is synthetic and preloaded for a repeatable demo. The project does not connect to an actual retailer, charity partner, payment gateway, cold-chain sensor or verified weighing scale.

The dashboard preserves the original Java prototype's illustrative impact assumptions:
- A discounted rescue item contributes an estimate of 1.0 kg per `kg` unit or 0.45 kg per `pack` / `piece`.
- A non-discounted item contributes 25% of that estimate.
- Estimated CO₂ avoided is modeled as `food_saved_kg × 2.5`.
- Leaf Points use the original prototype's simple reward rules.

These are **demo assumptions**, not independently validated life-cycle measurements. For a real pilot, weigh rescued items, record actual donation collection, use a defensible emissions factor per food category and publish the methodology. Never describe sample dashboard totals as measured national impact.

## Security and demo safeguards

- No PIN is hardcoded or pre-filled. If `ECOMART_OWNER_PIN` is configured, the Store Console asks for it. If blank, local demo owner controls are open with an on-screen warning.
- The sample database contains synthetic grocery stock and no real customer or partner contact details.
- Checkout does not collect card details. `Card (simulated)` is only a demo label.
- Provider credentials are loaded from `.env`; `.env` and Streamlit secrets are excluded by `.gitignore`.
- Uploaded product photos are passed to the configured vision API only when the user clicks Analyze; the app does not save the uploaded image to SQLite or disk.
- For public deployment, add proper authentication, HTTPS, rate limits, backups, privacy notices and a real payment provider before collecting user information.

## Tests

Run the built-in unit tests:

```powershell
python -m unittest discover -s tests -v
```

The tests cover expiry pricing thresholds, stock eligibility, produce freshness and the original demo impact assumptions.

## GenHacks submission positioning

- **Suggested track:** Healthcare & Environmental, because food rescue, waste prevention and community recovery are the main user outcome. The AI assistant is an enabling feature. If your final pitch focuses primarily on the AI interaction, compare this with the AI, Agentic Systems, Cybersecurity, and Dev Tools track before selecting one.
- **Impact evidence:** cite the UNEP estimate above as context, then present only your own app's demo transactions as project-level metrics.
- **Demo emphasis:** show an item nearing expiry, the rescue price, a shopper's budget question, a live model-generated recipe/listing (with the model label visible), and one recovery approval.

**Eligibility warning:** GenHacks rules state that projects must be started after the event begins on November 1, 2026. This Python rewrite does not itself establish when the original idea or project began. Confirm the rules with the organizers before submitting if any implementation existed before the event start. See [official rules](https://genhacks-open.devpost.com/rules).

## Two-minute demo run-of-show

See [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) for a timed walkthrough and a suggested order for the screen recording.

The current GenHacks Devpost listing states four equally weighted judging areas: **Impact (25%)**, **Technical execution (25%)**, **Creativity (25%)** and **Presentation (25%)**. The submission asks for a project page, tools used, a demo video up to three minutes, a code link, a track and all team members. The posted deadline is December 26, 2026 at 5:00 PM Eastern Time (December 27 at 3:00 AM Pakistan time).

Source: [GenHacks official Devpost page](https://genhacks-open.devpost.com/).
