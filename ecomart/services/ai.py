"""AI provider boundary with an explicit online-model/offline-fallback distinction.

Uses Groq's OpenAI-compatible chat-completions endpoint. API keys stay in the
server environment and are never written to SQLite or returned to the UI.
"""
from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from typing import Any

import requests

from ecomart.config import AI_API_KEY, AI_BASE_URL, AI_TEXT_MODEL, AI_VISION_MODEL, AI_TIMEOUT_SECONDS
from ecomart.database import transaction


@dataclass
class AIResult:
    text: str
    source: str
    is_real_ai: bool
    warning: str = ""
    data: dict[str, Any] | None = None


class AIProvider:
    """Small interface so the app can change providers without changing pages."""
    def generate(self, system_prompt: str, user_prompt: str, model: str | None = None,
                 image_bytes: bytes | None = None, mime_type: str = "image/jpeg") -> str:
        raise NotImplementedError


class GroqCompatibleProvider(AIProvider):
    def generate(self, system_prompt: str, user_prompt: str, model: str | None = None,
                 image_bytes: bytes | None = None, mime_type: str = "image/jpeg") -> str:
        if not AI_API_KEY:
            raise RuntimeError("GROQ_API_KEY is not configured.")
        content: Any = user_prompt
        if image_bytes is not None:
            encoded = base64.b64encode(image_bytes).decode("ascii")
            data_url = f"data:{mime_type};base64,{encoded}"
            content = [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": data_url}},
            ]
        payload = {
            "model": model or AI_TEXT_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content},
            ],
            "temperature": 0.55,
            "max_tokens": 850,
        }
        response = requests.post(
            f"{AI_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {AI_API_KEY}", "Content-Type": "application/json"},
            json=payload,
            timeout=AI_TIMEOUT_SECONDS,
        )
        if response.status_code >= 400:
            # Do not echo raw provider payloads; they can contain request metadata.
            raise RuntimeError(f"AI provider returned HTTP {response.status_code}.")
        body = response.json()
        choices = body.get("choices", [])
        if not choices:
            raise RuntimeError("AI provider returned an empty response.")
        message = choices[0].get("message", {}).get("content", "")
        if isinstance(message, list):
            message = "\n".join(str(part.get("text", "")) for part in message if isinstance(part, dict))
        if not str(message).strip():
            raise RuntimeError("AI provider returned empty text.")
        return str(message).strip()


class AIService:
    def __init__(self, provider: AIProvider | None = None) -> None:
        self.provider = provider or GroqCompatibleProvider()

    @property
    def online_configured(self) -> bool:
        return bool(AI_API_KEY)

    @property
    def active_label(self) -> str:
        return "Groq AI connected" if self.online_configured else "Offline fallback ready"

    def _record(self, feature: str, source: str) -> None:
        try:
            with transaction() as conn:
                conn.execute("INSERT INTO ai_activity(feature,provider_mode) VALUES(?,?)", (feature, source))
        except Exception:
            # A logging failure must never block the user-facing AI feature.
            pass

    def _generate(self, feature: str, system: str, prompt: str,
                  fallback, model: str | None = None,
                  image_bytes: bytes | None = None, mime_type: str = "image/jpeg") -> AIResult:
        if self.online_configured:
            try:
                answer = self.provider.generate(system, prompt, model=model,
                                                image_bytes=image_bytes, mime_type=mime_type)
                self._record(feature, "AI model")
                return AIResult(answer, "AI model", True)
            except Exception as exc:
                fallback_text = fallback()
                warning = f"The AI endpoint was unavailable ({exc}). Showing a local fallback instead."
                self._record(feature, "Offline fallback after provider error")
                return AIResult(fallback_text, "Offline fallback", False, warning)
        fallback_text = fallback()
        self._record(feature, "Offline fallback - no API key")
        return AIResult(fallback_text, "Offline fallback", False,
                        "Add a Groq API key to .env to enable live generative responses. The current result is a local fallback.")

    def generate_recipe(self, products: list[dict], servings: int = 4, language: str = "English") -> AIResult:
        safe_items = [p for p in products if p.get("sellable_stock", 0) > 0 and p.get("nearest_days") is not None]
        context = [{"name": p["name"], "category": p["category"], "stock": p["sellable_stock"],
                    "days_to_expiry": p["nearest_days"]} for p in safe_items[:18]]
        system = (
            "You are EcoMart's practical food-rescue chef. Only suggest recipes using items that are still within their expiry date. "
            "Never suggest using expired food. Avoid unsupported food-safety claims. Be budget-aware and use simple ingredients. "
            f"Write in {language}. Use clear headings: Recipe, Ingredients, Steps, Rescue tip."
        )
        prompt = f"Create one realistic recipe for {servings} servings using these live sellable inventory items. Prioritize items expiring soon. Inventory JSON: {json.dumps(context, ensure_ascii=False)}. Mention which listed ingredients are used first."

        def fallback() -> str:
            chosen = safe_items[:4]
            names = [p["name"] for p in chosen]
            if not names:
                return "No in-date food is currently available to build a rescue recipe. Add safe inventory batches and try again."
            if language.lower().startswith("urdu"):
                return ("### ریسکیو سبزی/گروسری باؤل\n\n**اجزاء:** " + "، ".join(names) +
                        "، نمک، تیل اور دستیاب مصالحے۔\n\n**طریقہ:** اجزاء کو دھوئیں، صرف درست اور محفوظ حصے استعمال کریں، ضرورت کے مطابق کاٹیں، "
                        "پین میں تیل اور مصالحے گرم کریں، سبزیاں/دیگر اجزاء شامل کر کے مکمل پکائیں۔\n\n**ریسکیو ٹِپ:** پہلے وہ چیز استعمال کریں جس کی تاریخ قریب ہے۔ میعاد ختم شدہ خوراک استعمال نہ کریں۔")
            return ("### Quick EcoMart Rescue Bowl\n\n**Ingredients:** " + ", ".join(names) +
                    ", oil, salt and available spices.\n\n**Steps:** Wash and inspect all ingredients. Use only food that is still in date and safe. "
                    "Chop the ingredients, heat a little oil with spices, add the ingredients that need the longest cooking first, "
                    "then cook until fully done. Serve with rice or bread if available.\n\n**Rescue tip:** Use the safe item with the nearest expiry first. Never use expired food.")
        return self._generate("recipe", system, prompt, fallback)

    def shopper_assistant(self, question: str, budget: int, family_size: int,
                          products: list[dict], conversation_history: list[dict] | None = None) -> AIResult:
        sellable = [p for p in products if int(p.get("sellable_stock", 0)) > 0]
        inventory = [{"name": p["name"], "category": p["category"], "unit": p["unit"],
                      "deal_price_rs": p["deal_price"], "quantity_available": p["sellable_stock"],
                      "days_to_expiry": p["nearest_days"], "discount_percent": p["discount_percent"]}
                     for p in sellable[:30]]
        system = (
            "You are EcoMart's fair, helpful shopper assistant in Pakistan. Recommend only products present in the supplied inventory. "
            "Respect the exact budget in PKR (Rs), explain trade-offs, suggest a practical basket and never claim a product is free. "
            "Do not recommend expired products. Be concise and do not invent stock or prices."
        )
        history = (conversation_history or [])[-6:]
        history_text = "\n".join(
            f"{str(message.get('role', 'user')).upper()}: {message.get('content', '')}"
            for message in history
        )
        prompt = (f"Household budget: Rs {budget}. Family size: {family_size}.\n"
                  f"Recent conversation:\n{history_text}\n"
                  f"Latest shopper request: {question}\n"
                  f"Current sellable inventory: {json.dumps(inventory, ensure_ascii=False)}\n"
                  "Recommend an affordable rescue basket, show the estimated total, explain why it reduces waste, and state what is not included. "
                  "For follow-up questions, use earlier conversation but always trust the current inventory and prices above.")

        def fallback() -> str:
            remaining = max(0, int(budget))
            chosen: list[tuple[dict, int]] = []
            # Prioritize deals that are close to expiry, then lower-priced items.
            ordered = sorted(sellable, key=lambda p: (-(int(p.get("discount_percent", 0))), float(p["deal_price"])))
            for product in ordered:
                price = float(product["deal_price"])
                if price <= remaining and len(chosen) < max(2, family_size):
                    chosen.append((product, 1))
                    remaining -= int(price)
            if not chosen:
                return f"I could not build a basket within Rs {budget} from the current sellable stock. Try a slightly higher budget or fewer items."
            lines = ["### Your suggested rescue basket", ""]
            total = 0
            for product, qty in chosen:
                price = round(float(product["deal_price"]) * qty)
                total += price
                lines.append(f"- **{product['name']}** × {qty}: Rs {price:,} ({product['discount_percent']}% expiry markdown)")
            lines += ["", f"**Estimated total: Rs {total:,}**", f"**Budget left: Rs {max(0, budget-total):,}**", "",
                      "This basket prioritizes listed discounts and in-date products. It is a basic stock-based suggestion, not a nutrition plan."]
            return "\n".join(lines)
        return self._generate("shopper_assistant", system, prompt, fallback)

    def write_listing(self, product_name: str, category: str, base_price: float,
                      deal_price: float, quantity: int, days_left: int | None,
                      language: str = "English") -> AIResult:
        system = (
            "You write honest, appealing grocery rescue listings for EcoMart. Never hide expiry information, exaggerate freshness, "
            "or make health claims. Clearly state that the item is within its sell-by date only when the provided data supports it. "
            f"Write in {language}."
        )
        prompt = (f"Create a short marketplace listing for {product_name}, category {category}, quantity available {quantity}, "
                  f"regular price Rs {base_price:.0f}, rescue price Rs {deal_price:.0f}, days until expiry {days_left}. "
                  "Include a title, 2-sentence description, and one short call-to-action. Do not invent product origin or organic status.")

        def fallback() -> str:
            if language.lower().startswith("urdu"):
                return (f"### {product_name} — ریسکیو ڈیل\n\n{category} کی یہ آئٹم محدود مقدار میں دستیاب ہے۔ "
                        f"عام قیمت Rs {base_price:.0f}، ریسکیو قیمت Rs {deal_price:.0f}۔ تاریخ ختم ہونے میں {days_left if days_left is not None else 'نامعلوم'} دن باقی ہیں۔\n\nابھی دستیاب اسٹاک چیک کریں۔")
            return (f"### {product_name} | EcoMart Rescue Deal\n\nA limited-quantity {category.lower()} item available through EcoMart's food-rescue offer. "
                    f"Regular price: Rs {base_price:.0f}. Rescue price: Rs {deal_price:.0f}. Days to expiry: {days_left if days_left is not None else 'not available'}.\n\nCheck the available stock before ordering.")
        return self._generate("listing_writer", system, prompt, fallback)


    def rescue_deal_alert(self, product_name: str, deal_price: float, discount: int,
                          quantity: int, days_left: int | None, audience: str = "local shoppers",
                          language: str = "English") -> AIResult:
        system = (
            "Write a short, honest grocery rescue-deal notification. Do not invent stock, expiry, ingredients, "
            "health benefits or delivery promises. Include the actual price and limited quantity only as provided. "
            f"Write in {language}."
        )
        prompt = (f"Write a WhatsApp-style rescue deal alert for {audience}. Product: {product_name}. "
                  f"Current rescue price: Rs {deal_price:.0f}. Discount: {discount}%. Quantity available: {quantity}. "
                  f"Days to expiry: {days_left}. Keep it warm, concise and transparent. Do not imply a stock reservation.")

        def fallback() -> str:
            if language.lower().startswith("urdu"):
                return (f"آج کی ریسکیو ڈیل: {product_name} اب Rs {deal_price:.0f} میں دستیاب ہے۔ "
                        f"{discount}% رعایت، مقدار محدود ({quantity})۔ تاریخ ختم ہونے میں {days_left if days_left is not None else 'نامعلوم'} دن باقی ہیں۔ "
                        "آرڈر سے پہلے دستیاب اسٹاک چیک کریں۔")
            return (f"EcoMart rescue deal: {product_name} is available for Rs {deal_price:.0f} ({discount}% off). "
                    f"Current stock: {quantity}. Days to expiry: {days_left if days_left is not None else 'not available'}. "
                    "Check live availability before ordering.")
        return self._generate("rescue_alert", system, prompt, fallback)

    def thank_you_message(self, partner_name: str, item_summary: str, language: str = "English") -> AIResult:
        system = "Write warm, respectful, short community food-rescue messages. Do not invent donation outcomes."
        prompt = f"Write a short thank-you note in {language} to {partner_name} for coordinating the following food rescue: {item_summary}. Keep it ready to send."

        def fallback() -> str:
            if language.lower().startswith("urdu"):
                return f"{partner_name} کا شکریہ کہ آپ نے کمیونٹی فوڈ ریسکیو میں تعاون کیا۔ تفصیل: {item_summary}۔ آپ کے تعاون کی قدر کرتے ہیں۔"
            return f"Thank you, {partner_name}, for supporting this community food-rescue effort. Coordination details: {item_summary}. We appreciate your help."
        return self._generate("community_message", system, prompt, fallback)

    def photo_to_listing(self, image_bytes: bytes, mime_type: str = "image/jpeg") -> AIResult:
        system = (
            "You are an inventory-photo assistant. Examine the image and return one JSON object only with keys: name, category, "
            "visible_observations, suggested_discount_percent, confidence, uncertainty. Allowed categories: Fruit, Vegetable, Dairy, "
            "Bakery, Meat, Grocery, Household, Unknown. Do not infer brand, expiry date, food safety, price or ingredients from appearance. "
            "Use Unknown where uncertain. Discount must be an integer from 0 to 50 and is only a suggested markdown for a human to review."
        )
        prompt = "Identify the main sellable product visible. Return JSON only. If image is unclear or contains several items, say so in uncertainty and use Unknown where appropriate."

        def fallback() -> str:
            return "Photo analysis needs a configured vision model. No image has been interpreted. Enter the item details manually or configure GROQ_API_KEY and the vision model."
        result = self._generate("photo_to_listing", system, prompt, fallback,
                                model=AI_VISION_MODEL, image_bytes=image_bytes, mime_type=mime_type)
        if result.is_real_ai:
            parsed = _extract_json(result.text)
            if parsed:
                result.data = parsed
            else:
                result.warning = "The model response was not valid JSON. Review the text and enter details manually."
        return result


def _extract_json(text: str) -> dict | None:
    candidates = [text.strip()]
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        candidates.append(match.group(0))
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue
    return None
