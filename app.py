from __future__ import annotations

from datetime import date, timedelta
import pandas as pd
import plotly.express as px
import streamlit as st

from ecomart.config import AI_API_KEY, AI_TEXT_MODEL, OWNER_PIN
from ecomart.database import connect, get_db_health, init_db, seed_demo_catalog
from ecomart.services.ai import AIService
from ecomart.services.analytics import category_stock, dashboard_metrics, order_history
from ecomart.services.checkout import get_customer_wallet, place_order
from ecomart.services.inventory import add_batch, add_product, get_batches, list_products, update_price
from ecomart.services.recovery import approve_recovery, list_recoveries, recovery_suggestions, update_recovery_status

st.set_page_config(page_title="EcoMart | Food Rescue OS", page_icon="🌱", layout="wide", initial_sidebar_state="expanded")

init_db()
seed_demo_catalog()
ai = AIService()

# ---------- Visual system ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');
:root { --forest:#163c32; --forest2:#245747; --mint:#dff2e9; --lime:#b8e36a; --paper:#f7faf6; --muted:#718278; --line:#e4ece6; }
html, body, [class*="css"] { font-family:'DM Sans', sans-serif; }
.stApp { background:linear-gradient(180deg,#f7faf6 0%,#f4f8f4 100%); color:#18362e; }
[data-testid="stSidebar"] { background:#f0f6f0; border-right:1px solid #e1ebe3; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color:#466257; }
.block-container { padding-top:1.6rem; padding-bottom:3rem; max-width:1440px; }
h1,h2,h3,h4 { font-family:'Manrope',sans-serif !important; color:#173d32; letter-spacing:-.035em; }
.hero { background:linear-gradient(115deg,#163c32 0%,#245747 60%,#39765c 100%); color:white; border-radius:24px; padding:30px 34px; margin:0 0 22px 0; box-shadow:0 16px 42px rgba(26,68,53,.13); position:relative; overflow:hidden; }
.hero:after { content:'✳'; position:absolute; right:34px; top:-32px; font-size:170px; line-height:1; color:rgba(255,255,255,.08); }
.hero-kicker { color:#c8edaa; font-size:11px; font-weight:700; letter-spacing:.16em; text-transform:uppercase; margin-bottom:9px; }
.hero h1 { color:white !important; font-size:36px; line-height:1.12; margin:0 0 9px 0; }
.hero p { color:#d9e9df; max-width:760px; margin:0; font-size:14px; }
.eyebrow { color:#56816c; font-size:11px; font-weight:800; letter-spacing:.14em; text-transform:uppercase; margin:0 0 8px; }
.metric-card { background:white; border:1px solid var(--line); border-radius:18px; padding:17px 18px; min-height:115px; box-shadow:0 4px 16px rgba(30,62,48,.035); }
.metric-label { color:#718278; font-size:12px; font-weight:600; margin-bottom:7px; }
.metric-value { color:#163c32; font-family:'Manrope',sans-serif; font-size:29px; font-weight:800; line-height:1.1; }
.metric-foot { color:#819288; font-size:11px; margin-top:7px; }
.section-head { display:flex; align-items:center; justify-content:space-between; margin:22px 0 12px; }
.section-head h3 { margin:0; }
.product-card { border:1px solid #e2ebe4; background:white; border-radius:18px; padding:16px; min-height:224px; box-shadow:0 4px 16px rgba(25,66,48,.035); }
.product-title { color:#1c4135; font-family:'Manrope',sans-serif; font-weight:800; font-size:16px; margin:4px 0 2px; }
.product-meta { color:#829087; font-size:11px; }
.price-now { color:#1a543e; font-weight:800; font-size:20px; }
.price-was { color:#9aa79f; text-decoration:line-through; font-size:12px; margin-left:6px; }
.chip { display:inline-block; border-radius:20px; padding:4px 9px; font-size:10px; font-weight:800; letter-spacing:.04em; background:#edf5eb; color:#3d684c; }
.chip-hot { background:#fff1df; color:#a85c21; }
.chip-danger { background:#ffeded; color:#ae4141; }
.subtle { color:#75877c; font-size:12px; }
.info-panel { border:1px solid #e0eae2; border-radius:16px; padding:16px 18px; background:#fff; }
.ai-panel { border:1px solid #d6e9dd; border-radius:18px; padding:18px 20px; background:linear-gradient(135deg,#f3faf4,#fff 75%); }
.ai-label { color:#2e7959; text-transform:uppercase; letter-spacing:.12em; font-size:10px; font-weight:800; }
.small-note { color:#819087; font-size:11px; }
div.stButton > button { border-radius:11px; border:1px solid #d5e4d9; font-weight:700; padding:.52rem .9rem; }
div.stButton > button[kind="primary"] { background:#1e5943; border-color:#1e5943; }
div.stButton > button[kind="primary"]:hover { background:#163c32; border-color:#163c32; }
.stTextInput input, .stNumberInput input, .stSelectbox div[data-baseweb="select"], .stTextArea textarea { border-radius:11px; }
hr { border-color:#e4ece6; }
[data-testid="stMetric"] { background:white; border:1px solid #e4ece6; border-radius:15px; padding:12px 16px; }
[data-testid="stMetricLabel"] { color:#718278; }
[data-testid="stMetricValue"] { color:#173d32; }
[data-testid="stDataFrame"] { border:1px solid #e4ece6; border-radius:12px; overflow:hidden; }
footer { visibility:hidden; }
</style>
""", unsafe_allow_html=True)

CATEGORIES = ["All", "Fruit", "Vegetable", "Dairy", "Bakery", "Meat", "Grocery", "Household"]
CATEGORY_EMOJI = {"Fruit": "🍎", "Vegetable": "🥬", "Dairy": "🥛", "Bakery": "🥖", "Meat": "🍗", "Grocery": "🛒", "Household": "🧼"}


def hero(title: str, description: str, kicker: str = "ECOMART • CIRCULAR FOOD SYSTEM") -> None:
    st.markdown(f'<div class="hero"><div class="hero-kicker">{kicker}</div><h1>{title}</h1><p>{description}</p></div>', unsafe_allow_html=True)


def metric_card(label: str, value: str, foot: str, icon: str = "") -> None:
    st.markdown(
        f'<div class="metric-card"><div class="metric-label">{icon} {label}</div><div class="metric-value">{value}</div><div class="metric-foot">{foot}</div></div>',
        unsafe_allow_html=True,
    )


def source_badge(result) -> None:
    if result.is_real_ai:
        st.success(f"Generated by live AI model · {result.source}")
    else:
        st.warning(f"{result.source} — not a live model response")
    if result.warning:
        st.caption(result.warning)


def get_cart() -> dict[int, int]:
    return st.session_state.setdefault("cart", {})


def add_to_cart(product_id: int, quantity: int = 1) -> None:
    cart = get_cart()
    cart[product_id] = min(cart.get(product_id, 0) + quantity, 99)
    st.session_state["cart"] = cart


def current_cart_products() -> list[dict]:
    products = {int(p["id"]): p for p in list_products(show_out_of_stock=True)}
    result = []
    for product_id, qty in get_cart().items():
        if product_id in products:
            row = dict(products[product_id])
            row["cart_qty"] = qty
            result.append(row)
    return result


def cart_total() -> float:
    return sum(float(p["deal_price"]) * int(p["cart_qty"]) for p in current_cart_products())


def require_owner() -> bool:
    if not OWNER_PIN:
        st.info("Demo owner mode is open because ECOMART_OWNER_PIN is not configured. Set it in .env before using a shared deployment.")
        return True
    if st.session_state.get("owner_unlocked"):
        return True
    pin = st.text_input("Store manager PIN", type="password", key="owner_pin_input", placeholder="Enter manager PIN")
    if st.button("Unlock store console", type="primary", key="unlock_owner"):
        if pin == OWNER_PIN:
            st.session_state["owner_unlocked"] = True
            st.rerun()
        else:
            st.error("Incorrect PIN.")
    return False


def render_overview() -> None:
    hero("Rescue more food. Waste less.", "A practical food-rescue marketplace connecting store inventory, affordable rescue deals, AI cooking help and community recovery.")
    stats = dashboard_metrics()
    cols = st.columns(4)
    with cols[0]: metric_card("Food rescued", f"{stats['food_saved_kg']:.1f} kg", "Modelled from completed orders", "♻️")
    with cols[1]: metric_card("CO₂ estimate", f"{stats['co2_saved_kg']:.1f} kg", "Project estimate, not a measured audit", "🌍")
    with cols[2]: metric_card("Near-expiry products", str(stats["urgent_products"]), "Need a rescue action soon", "⏳")
    with cols[3]: metric_card("Community meals", str(stats["meals"]), "Rs 50 meal sponsorships", "💚")

    left, right = st.columns([1.35, 1])
    with left:
        st.markdown('<div class="section-head"><h3>What needs attention?</h3></div>', unsafe_allow_html=True)
        urgent = [p for p in list_products(show_out_of_stock=True) if p["nearest_days"] is not None and p["nearest_days"] <= 5 and p["sellable_stock"] > 0]
        urgent = sorted(urgent, key=lambda p: p["nearest_days"])
        if urgent:
            for item in urgent[:5]:
                days = item["nearest_days"]
                chip = "chip-danger" if days <= 2 else "chip-hot"
                days_label = "expires today" if days == 0 else (f"{abs(days)} day(s) overdue" if days < 0 else f"{days} day(s) left")
                st.markdown(
                    f'<div class="info-panel" style="margin-bottom:9px;display:flex;justify-content:space-between;gap:12px;align-items:center;">'
                    f'<div><b>{CATEGORY_EMOJI.get(item["category"], "📦")} {item["name"]}</b><div class="subtle">{item["sellable_stock"]} {item["unit"]} available · {days_label}</div></div>'
                    f'<span class="chip {chip}">{item["discount_percent"]}% OFF</span></div>', unsafe_allow_html=True)
        else:
            st.info("No near-expiry products are currently waiting for action.")
    with right:
        st.markdown('<div class="section-head"><h3>Stock by category</h3></div>', unsafe_allow_html=True)
        rows = category_stock()
        if rows:
            df = pd.DataFrame(rows)
            fig = px.pie(df, names="category", values="units", hole=.68)
            fig.update_layout(height=260, margin=dict(t=5, b=5, l=5, r=5), showlegend=True,
                              legend=dict(orientation="h", y=-.15), paper_bgcolor="rgba(0,0,0,0)",
                              font_color="#496557")
            fig.update_traces(textposition="inside", textinfo="percent")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown('<div class="section-head"><h3>Start with a rescue action</h3></div>', unsafe_allow_html=True)
    a, b, c = st.columns(3)
    with a:
        st.markdown('<div class="info-panel"><div class="eyebrow">01 · SHOP</div><h4>Find rescue deals</h4><p class="subtle">Browse in-date stock with automatic expiry markdowns.</p></div>', unsafe_allow_html=True)
    with b:
        st.markdown('<div class="info-panel"><div class="eyebrow">02 · COOK</div><h4>Ask the AI kitchen</h4><p class="subtle">Turn available groceries into practical meals.</p></div>', unsafe_allow_html=True)
    with c:
        st.markdown('<div class="info-panel"><div class="eyebrow">03 · RECOVER</div><h4>Route surplus safely</h4><p class="subtle">Suggest donations or biomass recovery based on condition.</p></div>', unsafe_allow_html=True)

    st.caption("Demo data: the initial catalog is synthetic and seeded from the Java project's sample inventory. Dashboard environmental values use the original project's illustrative calculation assumptions.")


def render_market() -> None:
    hero("The rescue market", "Shop in-date products at automatic rescue prices. Discounts are calculated from the nearest sellable batch expiry.", "CUSTOMER EXPERIENCE")
    products = list_products(show_out_of_stock=False)
    cart = get_cart()
    total = cart_total()
    top1, top2, top3 = st.columns([1, 1, 1.3])
    top1.metric("Products in stock", len(products))
    top2.metric("Items in cart", sum(cart.values()))
    top3.metric("Cart subtotal", f"Rs {total:,.0f}")

    search_col, cat_col, sort_col = st.columns([1.5, 1, 1])
    search = search_col.text_input("Search products", placeholder="Try milk, apples, rice…", key="market_search")
    category = cat_col.selectbox("Category", CATEGORIES, key="market_category")
    sort_by = sort_col.selectbox("Sort by", ["Most urgent", "Lowest price", "Highest discount", "Name"])
    filtered = [p for p in products if category == "All" or p["category"] == category]
    filtered = [p for p in filtered if search.lower() in p["name"].lower() or search.lower() in p["barcode"].lower()]
    if sort_by == "Lowest price": filtered.sort(key=lambda p: p["deal_price"])
    elif sort_by == "Highest discount": filtered.sort(key=lambda p: p["discount_percent"], reverse=True)
    elif sort_by == "Name": filtered.sort(key=lambda p: p["name"].lower())
    else: filtered.sort(key=lambda p: (p["nearest_days"] is None, p["nearest_days"] if p["nearest_days"] is not None else 999))

    st.markdown("### Quick rescue bundles")
    bundle_groups = [
        ("Breakfast rescue", [p for p in products if p["category"] in {"Bakery", "Dairy"} and p["discount_percent"] > 0]),
        ("Produce rescue", [p for p in products if p["category"] in {"Fruit", "Vegetable"} and p["discount_percent"] > 0]),
    ]
    bundle_cols = st.columns(2)
    for bundle_idx, (bundle_name, bundle_items) in enumerate(bundle_groups):
        chosen_bundle = sorted(bundle_items, key=lambda p: (p["nearest_days"] if p["nearest_days"] is not None else 999, p["deal_price"]))[:3]
        with bundle_cols[bundle_idx]:
            if chosen_bundle:
                bundle_total = sum(float(p["deal_price"]) for p in chosen_bundle)
                names_text = " · ".join(p["name"] for p in chosen_bundle)
                st.markdown(f"<div class='info-panel'><div class='eyebrow'>AUTO-CURATED COMBO</div><h4>{bundle_name}</h4><p class='subtle'>{names_text}</p><b>Rs {bundle_total:,.0f}</b><div class='small-note'>Only individual expiry markdowns apply; no extra bundle discount is claimed.</div></div>", unsafe_allow_html=True)
                if st.button(f"Add {bundle_name.lower()}", key=f"bundle_add_{bundle_idx}", use_container_width=True):
                    for p in chosen_bundle:
                        add_to_cart(int(p["id"]), 1)
                    st.toast("Rescue bundle added to your cart.", icon="🛒")
            else:
                st.info(f"No {bundle_name.lower()} combo is currently available.")

    st.markdown(f"**{len(filtered)} products found**")
    if not filtered:
        st.info("No products matched your search.")
    for start in range(0, len(filtered), 3):
        cols = st.columns(3)
        for col, item in zip(cols, filtered[start:start + 3]):
            with col:
                discount = int(item["discount_percent"])
                status_class = "chip-danger" if item["nearest_days"] is not None and item["nearest_days"] <= 2 else ("chip-hot" if discount else "")
                days = item["nearest_days"]
                day_text = "Expiry date unavailable" if days is None else ("Expires today" if days == 0 else f"{days} day(s) to expiry")
                st.markdown(
                    f'<div class="product-card"><div style="font-size:26px">{CATEGORY_EMOJI.get(item["category"], "📦")}</div>'
                    f'<div class="product-title">{item["name"]}</div><div class="product-meta">{item["category"]} · {item["sellable_stock"]} {item["unit"]} available</div>'
                    f'<div style="margin:12px 0 8px"><span class="price-now">Rs {item["deal_price"]:,.0f}</span>'
                    f'<span class="price-was">Rs {item["price"]:,.0f}</span></div>'
                    f'<span class="chip {status_class}">{discount}% RESCUE</span> '
                    f'<span class="subtle">{day_text}</span></div>', unsafe_allow_html=True)
                qty_col, btn_col = st.columns([.8, 1.2])
                qty = qty_col.number_input("Qty", min_value=1, max_value=max(1, int(item["sellable_stock"])), value=1,
                                           key=f"market_qty_{item['id']}", label_visibility="collapsed")
                if btn_col.button("Add to cart", key=f"market_add_{item['id']}", use_container_width=True):
                    add_to_cart(int(item["id"]), int(qty))
                    st.toast(f"Added {item['name']} to your cart.", icon="🛒")

    st.divider()
    st.markdown("### Your cart & checkout")
    cart_items = current_cart_products()
    if not cart_items:
        st.info("Your cart is empty. Add an item above to start a rescue order.")
        return
    subtotal = 0.0
    for item in cart_items:
        row = st.columns([3, 1, 1, .7])
        row[0].markdown(f"**{item['name']}**  <span class='subtle'>Rs {item['deal_price']:,.0f} / {item['unit']}</span>", unsafe_allow_html=True)
        new_qty = row[1].number_input("Quantity", min_value=0, max_value=max(0, int(item["sellable_stock"])),
                                      value=min(int(item["cart_qty"]), int(item["sellable_stock"])),
                                      key=f"cart_qty_{item['id']}", label_visibility="collapsed")
        if new_qty != int(item["cart_qty"]):
            if new_qty == 0: get_cart().pop(int(item["id"]), None)
            else: get_cart()[int(item["id"])] = int(new_qty)
            st.rerun()
        line = float(item["deal_price"]) * int(item["cart_qty"])
        subtotal += line
        row[2].markdown(f"**Rs {line:,.0f}**")
        if row[3].button("✕", key=f"cart_remove_{item['id']}"):
            get_cart().pop(int(item["id"]), None)
            st.rerun()

    st.markdown(f"**Subtotal: Rs {subtotal:,.0f}**")
    st.caption("Card payment is a simulation for the hackathon demo. No card number, expiry date or CVV is collected, processed or stored.")
    wallet_phone = st.text_input("Existing shopper phone (optional, to use Leaf Coins)", key="checkout_wallet_phone", placeholder="03XXXXXXXXX")
    wallet = get_customer_wallet(wallet_phone) if wallet_phone.strip() else None
    coins_available = int(wallet["leaf_coins"]) if wallet else 0
    if coins_available:
        st.caption(f"Wallet balance: {coins_available} Leaf Coins (Rs {coins_available} max discount).")
    with st.form("checkout_form"):
        name = st.text_input("Shopper name", value=wallet["name"] if wallet else "", placeholder="Your name")
        address = st.text_input("Delivery address", placeholder="Area / sector (optional for demo)")
        pay = st.selectbox("Payment method", ["Cash on delivery", "Card (simulated)"])
        donate_meal = st.checkbox("Sponsor one community meal (Rs 50)")
        coins = st.number_input("Leaf Coins to redeem", min_value=0, max_value=coins_available,
                                value=0, step=1, disabled=coins_available == 0)
        submitted = st.form_submit_button("Place rescue order", type="primary", use_container_width=True)
        if submitted:
            try:
                order = place_order(get_cart(), name, wallet_phone, address, pay, donate_meal, int(coins))
                st.session_state["cart"] = {}
                st.session_state["last_order"] = order
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
    if st.session_state.get("last_order"):
        order = st.session_state.pop("last_order")
        st.success(f"Order {order['order_ref']} placed. Total: Rs {order['total_paid']:,.0f}. Estimated food rescued: {order['food_saved_kg']:.2f} kg.")


def render_ai_kitchen() -> None:
    hero("Your AI kitchen & market assistant", "Real generative features for recipes, budget-aware shopping, honest rescue listings and product-photo intake. The app remains usable when the model API is unavailable.", "AI STUDIO")
    if AI_API_KEY:
        st.success(f"Live AI is configured · text model: {AI_TEXT_MODEL}")
    else:
        st.warning("Offline mode is active. Add GROQ_API_KEY to .env for live generative responses. The local fallbacks are clearly labelled and do not pretend to be AI.")

    tab_recipe, tab_shop, tab_listing, tab_photo, tab_message = st.tabs(["🍲 AI recipe", "🧺 Shopper assistant", "✍️ Listing writer", "📷 Photo-to-listing", "💌 Community message"])
    available = list_products(show_out_of_stock=False)
    with tab_recipe:
        st.markdown("### Turn expiring stock into a meal")
        c1, c2 = st.columns([1, 1])
        servings = c1.slider("Servings", min_value=1, max_value=10, value=4)
        language = c2.selectbox("Recipe language", ["English", "Urdu"], key="recipe_language")
        soon = sorted([p for p in available if p["nearest_days"] is not None], key=lambda p: p["nearest_days"])
        selected_names = [p["name"] for p in soon[:8]]
        st.caption("Live eligible stock: " + (", ".join(selected_names) if selected_names else "No in-date inventory available"))
        if st.button("Generate rescue recipe", type="primary", key="generate_recipe"):
            result = ai.generate_recipe(available, servings, language)
            st.session_state["recipe_result"] = result
        if st.session_state.get("recipe_result"):
            result = st.session_state["recipe_result"]
            source_badge(result)
            st.markdown('<div class="ai-panel">', unsafe_allow_html=True)
            st.markdown(result.text)
            st.markdown('</div>', unsafe_allow_html=True)

    with tab_shop:
        st.markdown("### Ask what your household can rescue")
        a, b = st.columns(2)
        budget = a.number_input("Your budget (Rs)", min_value=100, max_value=100000, value=500, step=50, key="shop_budget")
        family = b.number_input("Family members", min_value=1, max_value=20, value=4, key="shop_family")
        history = st.session_state.setdefault("shopper_chat_history", [])
        for message in history:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message.get("source"):
                    st.caption(message["source"])
        question = st.chat_input("Ask about affordable rescue food…", key="shopper_chat_input")
        if question:
            history.append({"role": "user", "content": question})
            result = ai.shopper_assistant(question, int(budget), int(family), available, history[:-1])
            history.append({"role": "assistant", "content": result.text, "source": result.source})
            st.rerun()
        if not history:
            st.caption("Try: ‘I have Rs 500 and a family of four. What should I rescue today?’ Then ask a follow-up such as ‘Can you make it cheaper?’")
        elif history[-1].get("source"):
            st.caption(f"Latest response source: {history[-1]['source']} · responses may be offline fallbacks if the live provider is unavailable.")
        if history and st.button("Clear chat", key="clear_shopper_chat"):
            st.session_state["shopper_chat_history"] = []
            st.rerun()

    with tab_listing:
        st.markdown("### Create clearer, multilingual rescue listings")
        names = [p["name"] for p in available]
        selected = st.selectbox("Choose an inventory product", names, key="listing_product") if names else None
        product = next((p for p in available if p["name"] == selected), None)
        if product:
            l1, l2 = st.columns(2)
            listing_language = l1.selectbox("Language", ["English", "Urdu"], key="listing_language")
            l2.markdown(f"**Live rescue price:** Rs {product['deal_price']:,.0f} · **Stock:** {product['sellable_stock']} {product['unit']}")
            if st.button("Write product listing", type="primary", key="write_listing"):
                result = ai.write_listing(product["name"], product["category"], product["price"],
                                          product["deal_price"], product["sellable_stock"],
                                          product["nearest_days"], listing_language)
                st.session_state["listing_result"] = result
            if st.session_state.get("listing_result"):
                result = st.session_state["listing_result"]
                source_badge(result)
                st.markdown('<div class="ai-panel">', unsafe_allow_html=True)
                st.markdown(result.text)
                st.markdown('</div>', unsafe_allow_html=True)

    with tab_photo:
        st.markdown("### Photograph a product to prepare a listing")
        st.caption("Vision AI can suggest a product name/category from a photo. It cannot determine expiry, food safety, true market price or guaranteed discount; a store manager must verify all fields.")
        image_file = st.file_uploader("Upload one product photo", type=["png", "jpg", "jpeg", "webp"], key="photo_listing_uploader")
        if image_file:
            st.image(image_file, caption="Uploaded preview — not stored in the database", width=320)
            if st.button("Analyze product photo", type="primary", key="analyze_photo"):
                raw = image_file.getvalue()
                if len(raw) > 8 * 1024 * 1024:
                    st.error("Please upload an image smaller than 8 MB.")
                else:
                    result = ai.photo_to_listing(raw, image_file.type or "image/jpeg")
                    st.session_state["photo_result"] = result
        if st.session_state.get("photo_result"):
            result = st.session_state["photo_result"]
            source_badge(result)
            if result.data:
                st.json(result.data)
                st.caption("Review the suggested values before creating or updating inventory.")
                d = result.data
                st.session_state["photo_draft"] = {
                    "name": str(d.get("name", "")),
                    "category": str(d.get("category", "Unknown")),
                    "discount": int(d.get("suggested_discount_percent", 0) or 0),
                }
            else:
                st.markdown('<div class="ai-panel">', unsafe_allow_html=True)
                st.markdown(result.text)
                st.markdown('</div>', unsafe_allow_html=True)
        if st.session_state.get("photo_draft"):
            draft = st.session_state["photo_draft"]
            st.info(f"Draft suggestion: {draft['name']} · {draft['category']} · {draft['discount']}% suggested markdown. This is not automatically saved.")

    with tab_message:
        st.markdown("### Write community-facing messages")
        message_kind = st.selectbox("Message type", ["Rescue-deal alert", "Donation thank-you"], key="message_kind")
        message_language = st.selectbox("Language", ["English", "Urdu"], key="message_language")
        if message_kind == "Rescue-deal alert":
            message_products = [p for p in available if p["nearest_days"] is not None]
            if message_products:
                product_names = [p["name"] for p in message_products]
                chosen_name = st.selectbox("Choose rescue item", product_names, key="alert_product")
                chosen_product = next(p for p in message_products if p["name"] == chosen_name)
                audience = st.text_input("Audience", value="nearby shoppers")
                if st.button("Generate rescue alert", type="primary", key="generate_alert"):
                    result = ai.rescue_deal_alert(chosen_product["name"], chosen_product["deal_price"],
                                                  chosen_product["discount_percent"], chosen_product["sellable_stock"],
                                                  chosen_product["nearest_days"], audience, message_language)
                    st.session_state["message_result"] = result
            else:
                st.info("No in-date stock is available for an alert.")
        else:
            partner_name = st.text_input("Partner name", value="Community Langar Kitchen")
            item_summary = st.text_input("Verified details", value="12 packs of bread coordinated for collection")
            if st.button("Generate thank-you note", type="primary", key="generate_thanks"):
                result = ai.thank_you_message(partner_name, item_summary, message_language)
                st.session_state["message_result"] = result
        if st.session_state.get("message_result"):
            result = st.session_state["message_result"]
            source_badge(result)
            st.text_area("Message draft", result.text, height=130, key="message_copy_box")


def render_store_console() -> None:
    hero("Store operations", "Maintain product records, add stock batches and review the inventory without touching CSV files.", "MANAGER CONSOLE")
    if not require_owner():
        return
    tab_add, tab_batch, tab_price, tab_inventory = st.tabs(["Add product", "Add stock batch", "Update price", "Inventory table"])
    with tab_add:
        with st.form("add_product_form"):
            a, b, c = st.columns(3)
            name = a.text_input("Product name")
            barcode = b.text_input("SKU / barcode")
            category = c.selectbox("Category", CATEGORIES[1:])
            d, e, f = st.columns(3)
            price = d.number_input("Regular price (Rs)", min_value=0.0, value=100.0, step=10.0)
            unit = e.selectbox("Unit", ["kg", "pack", "piece"])
            qty = f.number_input("Opening quantity", min_value=0, value=10, step=1)
            g, h, i = st.columns(3)
            expiry = g.date_input("First batch expiry", value=date.today() + timedelta(days=7), min_value=date.today() - timedelta(days=365))
            packaging = h.text_input("Packaging", value="Unknown")
            alert = i.number_input("Alert days", min_value=0, max_value=90, value=5)
            unfresh = st.number_input("Unfresh threshold for produce (days)", min_value=0, max_value=30, value=2)
            submit = st.form_submit_button("Save product", type="primary")
            if submit:
                try:
                    add_product(name, barcode, category, float(price), unit, int(qty), expiry, packaging, int(alert), int(unfresh))
                    st.success(f"{name} added to the SQLite inventory.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
    with tab_batch:
        products = list_products(show_out_of_stock=True)
        if products:
            names = {p["name"]: int(p["id"]) for p in products}
            with st.form("add_batch_form"):
                pname = st.selectbox("Product", list(names.keys()))
                batch_code = st.text_input("Batch code", value="B-NEW")
                quantity = st.number_input("Quantity", min_value=1, value=10)
                expiry = st.date_input("Expiry date", value=date.today() + timedelta(days=7))
                submit = st.form_submit_button("Add batch", type="primary")
                if submit:
                    try:
                        add_batch(names[pname], batch_code, int(quantity), expiry)
                        st.success("Stock batch added.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
    with tab_price:
        products = list_products(show_out_of_stock=True)
        if products:
            names = {p["name"]: (int(p["id"]), float(p["price"])) for p in products}
            selected = st.selectbox("Product to reprice", list(names.keys()), key="reprice_product")
            p_id, old_price = names[selected]
            new_price = st.number_input("New regular price (Rs)", min_value=0.0, value=old_price, step=10.0)
            if st.button("Update regular price", type="primary"):
                try:
                    update_price(p_id, float(new_price))
                    st.success("Regular price updated. Expiry markdown will be recalculated from current batches.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
    with tab_inventory:
        products = list_products(show_out_of_stock=True)
        if products:
            rows = [{"Product": p["name"], "SKU": p["barcode"], "Category": p["category"], "Base price": p["price"],
                     "Unit": p["unit"], "Sellable stock": p["sellable_stock"], "Next expiry": p["next_expiry"],
                     "Days left": p["nearest_days"], "Markdown": f"{p['discount_percent']}%", "Deal price": p["deal_price"]}
                    for p in products]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            chosen = st.selectbox("Inspect batch details", [p["name"] for p in products], key="batch_inspect")
            product = next(p for p in products if p["name"] == chosen)
            st.dataframe(pd.DataFrame(get_batches(int(product["id"]))), use_container_width=True, hide_index=True)


def render_recovery() -> None:
    hero("Community recovery network", "Route eligible near-expiry food to partner organizations and unsuitable stock to biomass recovery. Expired food is never recommended for human consumption.", "DONATE • RECYCLE • TRACK")
    suggestions = recovery_suggestions()
    st.markdown("### Suggested actions")
    if not suggestions:
        st.info("No stock currently needs a donation or biomass action.")
    for idx, item in enumerate(suggestions):
        cols = st.columns([2.5, 1.5, 1.5, 1.1, 1.1])
        cols[0].markdown(f"**{item['product_name']}**  \n<span class='subtle'>Batch {item['batch_code']} · {item['days_left']} day(s) to expiry</span>", unsafe_allow_html=True)
        cols[1].markdown(f"**{item['quantity']} {item['product_name']} units**")
        cols[2].markdown(f"**{item['type']}**  \n<span class='subtle'>{item['partner']}</span>", unsafe_allow_html=True)
        cols[3].markdown(f"Rs {item['estimated_value']:,.0f}" if item["estimated_value"] else "No sale value")
        qty = cols[4].number_input("Qty", min_value=1, max_value=int(item["quantity"]), value=int(item["quantity"]), key=f"recovery_qty_{idx}", label_visibility="collapsed")
        if st.button("Approve action", key=f"approve_recovery_{idx}", type="primary"):
            try:
                ref = approve_recovery(item, int(qty))
                st.success(f"Recovery {ref} recorded. Stock was deducted from the selected batch.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
        with st.expander("Why this action was suggested"):
            st.write(item["note"])
    st.divider()
    st.markdown("### Recovery tracking")
    records = list_recoveries()
    if records:
        df = pd.DataFrame(records)
        st.dataframe(df[["recovery_ref", "product_name", "quantity", "recovery_type", "partner_name", "status", "estimated_value", "created_at"]],
                     use_container_width=True, hide_index=True)
        pending = [r for r in records if r["status"] not in {"COLLECTED", "CANCELLED"}]
        if pending:
            ref_map = {f"{r['recovery_ref']} · {r['product_name']}": r for r in pending}
            selection = st.selectbox("Update a recovery", list(ref_map.keys()))
            selected = ref_map[selection]
            next_status = st.selectbox("New status", ["CONFIRMED", "COLLECTED", "CANCELLED"], key="recovery_status_choice")
            if st.button("Save recovery status"):
                try:
                    update_recovery_status(int(selected["id"]), next_status)
                    st.success("Recovery status updated.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
    else:
        st.caption("No recovery actions have been approved yet.")


def render_orders() -> None:
    hero("Orders & fulfilment", "Review rescue purchases and update order progress. Payment options are demo-only; no payment gateway is connected.", "ORDER OPERATIONS")
    with connect() as conn:
        orders = [dict(row) for row in conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 50").fetchall()]
    if not orders:
        st.info("No orders yet. Place a test rescue order from the market to see the fulfilment flow.")
        return
    df = pd.DataFrame(orders)
    st.dataframe(df[["order_ref", "customer_name", "total_paid", "payment_method", "status", "food_saved_kg", "created_at"]],
                 use_container_width=True, hide_index=True)
    choices = {f"{o['order_ref']} · {o['customer_name']} · Rs {o['total_paid']:,.0f}": o for o in orders if o["status"] not in {"DELIVERED", "CANCELLED"}}
    if choices:
        selected_label = st.selectbox("Select an active order", list(choices.keys()))
        selected = choices[selected_label]
        next_status = st.selectbox("Update status", ["PACKING", "ON_THE_WAY", "DELIVERED", "CANCELLED"], key="order_status_new")
        if st.button("Update order status", type="primary"):
            with connect() as conn:
                if next_status == "CANCELLED":
                    st.error("For safety, cancellation/restocking is not enabled after checkout in this demo. Use a fresh test order instead.")
                else:
                    conn.execute("UPDATE orders SET status=? WHERE id=?", (next_status, int(selected["id"])))
                    st.success(f"{selected['order_ref']} updated to {next_status}.")
                    st.rerun()


def render_impact() -> None:
    hero("Impact & transparency", "Track rescued food, community recovery and store operations. We distinguish actual app transactions from modelled environmental estimates.", "IMPACT REPORT")
    stats = dashboard_metrics()
    cols = st.columns(4)
    with cols[0]: metric_card("Completed orders", str(stats["orders"]), "Recorded in this app", "🧾")
    with cols[1]: metric_card("Food rescued", f"{stats['food_saved_kg']:.2f} kg", "Illustrative project estimate", "♻️")
    with cols[2]: metric_card("Recovery units", str(stats["recovered_units"]), "Donation + biomass approved", "🤝")
    with cols[3]: metric_card("Biomass sale value", f"Rs {stats['biomass_value']:,.0f}", "Estimated from 60% price rule", "🌿")

    left, right = st.columns(2)
    with left:
        st.markdown("### Daily rescue orders")
        history = order_history()
        if history:
            df = pd.DataFrame(history)
            fig = px.bar(df, x="day", y="food_saved_kg", labels={"day": "Date", "food_saved_kg": "Food saved (kg)"})
            fig.update_layout(height=280, margin=dict(t=12, b=8, l=8, r=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("The chart will populate when the first rescue order is placed.")
    with right:
        st.markdown("### Recovery actions")
        recoveries = list_recoveries()
        if recoveries:
            df = pd.DataFrame(recoveries)
            chart_df = df.groupby("recovery_type", as_index=False)["quantity"].sum()
            fig = px.pie(chart_df, names="recovery_type", values="quantity", hole=.55)
            fig.update_layout(height=280, margin=dict(t=12, b=8, l=8, r=8), paper_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-.12))
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Approved donations and biomass actions will appear here.")

    st.markdown("### At-risk stock: starting quantity vs. still on hand")
    baseline, remaining, rescue_sold, donated, biomass = st.columns(5)
    with baseline: metric_card("Starting at-risk stock", str(stats["starting_at_risk_units"]), "Initial quantities in batches due within 5 days or already expired")
    with remaining: metric_card("Still at risk", str(stats["remaining_at_risk_units"]), "Current quantity in those at-risk batches")
    with rescue_sold: metric_card("Rescue sale units", str(stats["rescue_sale_units"]), "Sold with an expiry markdown")
    with donated: metric_card("Donation units", str(stats["donated_units"]), "Approved for community partners")
    with biomass: metric_card("Biomass units", str(stats["biomass_units"]), "Routed away from human consumption")
    st.caption("This is an inventory-flow comparison from the app's initial batch quantities and current records. It is not a controlled before/after study or proof of national waste reduction.")

    st.divider()
    st.markdown("### What these numbers mean")
    st.markdown("- **Food saved:** estimated at 1.0 kg per sold kg-unit, or 0.45 kg per pack/piece. Near-expiry purchases receive the full estimate; other purchases receive 25% of it. These assumptions mirror the original Java prototype and are not measured weights.\n- **CO₂ estimate:** food saved × 2.5. This is an illustrative project multiplier, not a verified emissions factor.\n- **Recovery units:** quantities approved for partner donation or biomass in the demo. The partner directory is fictional sample data and does not represent verified organizations.\n- **Biomass sale value:** near-unfresh produce is valued at 60% of its listed unit price, as in the original Java logic.")

    with connect() as conn:
        ai_rows = [dict(row) for row in conn.execute("SELECT feature,provider_mode,COUNT(*) uses FROM ai_activity GROUP BY feature,provider_mode ORDER BY feature").fetchall()]
    if ai_rows:
        st.markdown("### AI usage transparency")
        st.dataframe(pd.DataFrame(ai_rows), use_container_width=True, hide_index=True)


def main() -> None:
    with st.sidebar:
        st.markdown("<div style='padding:8px 4px 16px'><div style='font-size:12px;font-weight:800;letter-spacing:.16em;color:#4c8266'>🌱 ECOMART</div><div style='font-size:21px;font-weight:800;color:#173d32;font-family:Manrope'>Food Rescue OS</div><div style='font-size:11px;color:#7d9184'>Smart stock · AI kitchen · Community</div></div>", unsafe_allow_html=True)
        page = st.radio("NAVIGATION", ["Overview", "Rescue Market", "AI Kitchen", "Store Console", "Orders & Recovery", "Community Recovery", "Impact Reports"], label_visibility="visible")
        st.divider()
        if AI_API_KEY:
            st.success("● Live AI configured")
        else:
            st.warning("● Offline fallback mode")
        health = get_db_health()
        st.caption(f"SQLite · {health['products']} products · {health['orders']} orders")
        st.markdown("<div class='small-note'>Built for the GenHacks demo · Sample data only</div>", unsafe_allow_html=True)
    if page == "Overview": render_overview()
    elif page == "Rescue Market": render_market()
    elif page == "AI Kitchen": render_ai_kitchen()
    elif page == "Store Console": render_store_console()
    elif page == "Orders & Recovery": render_orders()
    elif page == "Community Recovery": render_recovery()
    elif page == "Impact Reports": render_impact()


if __name__ == "__main__":
    main()
