import json
import re
import time
import requests

BOT_TOKEN = "9076590423:AAEm6wC4r9jnZeMsthBMjOQV96wmhT8Z4f8"

# Безопасная сборка ссылок
s = chr(47)
TELEGRAM_API = f"https:{s}{s}api.telegram.org{s}bot{BOT_TOKEN}"
STEAM_API = f"https:{s}{s}steamcommunity.com{s}market{s}priceoverview{s}"

# Настройки валют Steam API: название -> (код_валюты, символ)
CURRENCIES = {
    "RUB": (5, "₽"),
    "USD": (1, "$"),
    "KZT": (37, "₸")
}

# База популярных предметов (в CS2 все скины в качестве Factory New)
CATALOG = {
    "🔫 CS2": {
        "📦 Kilowatt Case": (730, "Kilowatt Case"),
        "📦 Revolution Case": (730, "Revolution Case"),
        "📦 Dreams & Nightmares Case": (730, "Dreams & Nightmares Case"),
        "🔫 AK-47 | Asiimov (FN)": (730, "AK-47 | Asiimov (Factory New)"),
        "🔫 AK-47 | Slate (FN)": (730, "AK-47 | Slate (Factory New)"),
        "🔫 AWP | Wildfire (FN)": (730, "AWP | Wildfire (Factory New)"),
        "🔫 M4A1-S | Printstream (FN)": (730, "M4A1-S | Printstream (Factory New)"),
        "🔫 Desert Eagle | Blaze (FN)": (730, "Desert Eagle | Blaze (Factory New)"),
    },
    "⚔️ Dota 2": {
        "🔥 Manifold Paradox (PA)": (570, "Manifold Paradox"),
        "👹 Demon Eater (SF)": (570, "Demon Eater"),
        "🗡️ Bladeform Legacy (Jugg)": (570, "Bladeform Legacy"),
        "❄️ Frost Avalanche (CM)": (570, "Frost Avalanche"),
        "🐉 Dragonclaw Hook": (570, "Dragonclaw Hook"),
        "⚡ Tempest Helm of the Thundergod": (570, "Tempest Helm of the Thundergod"),
        "🪽 Feast of Abscession (Pudge)": (570, "Feast of Abscession"),
        "💎 Inscribed Blades of Voth Domosh": (570, "Inscribed Blades of Voth Domosh"),
    },
    "🎩 Team Fortress 2": {
        "🔑 Mann Co. Supply Crate Key": (440, "Mann Co. Supply Crate Key"),
        "🎟️ Tour of Duty Ticket": (440, "Tour of Duty Ticket"),
        "🎧 Earbuds": (440, "Earbuds"),
        "🎩 Towering Pillar of Hats": (440, "Towering Pillar of Hats"),
        "🔫 Australium Scattergun": (440, "Strange Australium Scattergun"),
        "🔫 Australium Rocket Launcher": (440, "Strange Australium Rocket Launcher"),
        "🔪 Australium Knife": (440, "Strange Australium Knife"),
        "🏷️ Name Tag": (440, "Name Tag"),
    }
}

ITEMS_LOOKUP = {}
for game_items in CATALOG.values():
    for btn_text, item_data in game_items.items():
        ITEMS_LOOKUP[btn_text] = item_data

# Хранилища в оперативной памяти
user_currency = {}
user_portfolio = {}
price_cache = {}
spam_tracker = {}

CACHE_TTL = 120
MAX_CLICKS_PER_MIN = 3

def get_user_curr(chat_id):
    return user_currency.get(chat_id, "RUB")

def is_spamming(chat_id, action_key):
    now = time.time()
    key = (chat_id, action_key)
    timestamps = spam_tracker.get(key, [])
    timestamps = [t for t in timestamps if now - t < 60]
    if len(timestamps) >= MAX_CLICKS_PER_MIN:
        spam_tracker[key] = timestamps
        return True
    timestamps.append(now)
    spam_tracker[key] = timestamps
    return False

def parse_price_number(price_str):
    if not price_str:
        return 0.0
    cleaned = re.sub(r"[^\d.,]", "", price_str).replace(",", ".")
    if cleaned.count(".") > 1:
        parts = cleaned.split(".")
        cleaned = "".join(parts[:-1]) + "." + parts[-1]
    try:
        return float(cleaned)
    except ValueError:
        return 0.0

def fetch_steam_data(appid, item_name, curr_name):
    curr_code, _ = CURRENCIES[curr_name]
    cache_key = (appid, item_name, curr_code)
    now = time.time()

    if cache_key in price_cache:
        saved_time, saved_data = price_cache[cache_key]
        if now - saved_time < CACHE_TTL:
            return saved_data, True

    params = {
        "appid": appid,
        "currency": curr_code,
        "market_hash_name": item_name
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7"
    }
    try:
        response = requests.get(STEAM_API, params=params, headers=headers, timeout=25)
        if response.status_code == 200:
            data = response.json()
            if data.get("success") and "lowest_price" in data:
                price_cache[cache_key] = (now, data)
                return data, False
            return {"error": "❌ Предмет не найден или сейчас нет активных лотов на продаже."}, False
        elif response.status_code == 429:
            return {"error": "⏳ Steam временно ограничил запросы. Подождите 3–5 минут."}, False
        else:
            return {"error": f"⚠️ Ошибка сервера Steam (код {response.status_code})."}, False
    except Exception as e:
        return {"error": f"⚠️ Ошибка соединения: {e}"}, False

def format_price_message(appid, item_name, curr_name):
    data, from_cache = fetch_steam_data(appid, item_name, curr_name)
    if "error" in data:
        return data["error"]
    lowest = data["lowest_price"]
    median = data.get("median_price", "нет данных")
    volume = data.get("volume", "нет данных")
    cache_note = "\n⚡ (данные из кэша, актуальны < 2 мин)" if from_cache else ""
    return (
        f"📦 Предмет: {item_name}\n"
        f"💰 Минимальная цена: {lowest}\n"
        f"📊 Средняя цена: {median}\n"
        f"📈 Продано за 24ч: {volume} шт.{cache_note}"
    )

def send_message(chat_id, text, keyboard=None):
    payload = {
        "chat_id": chat_id,
        "text": text
    }
    if keyboard:
        payload["reply_markup"] = json.dumps({
            "keyboard": keyboard,
            "resize_keyboard": True
        })
    requests.post(f"{TELEGRAM_API}{s}sendMessage", data=payload)

def main_menu_keyboard(chat_id):
    curr = get_user_curr(chat_id)
    return [
        [{"text": "🔫 CS2"}, {"text": "⚔️ Dota 2"}, {"text": "🎩 Team Fortress 2"}],
        [{"text": "⭐ Мой портфель"}, {"text": f"💱 Валюта: {curr}"}],
        [{"text": "ℹ️ Помощь и команды"}]
    ]

def game_items_keyboard(game_name):
    item_names = list(CATALOG[game_name].keys())
    buttons = []
    for i in range(0, len(item_names), 2):
        row = [{"text": item_names[i]}]
        if i + 1 < len(item_names):
            row.append({"text": item_names[i + 1]})
        buttons.append(row)
    buttons.append([{"text": "🔙 Назад к играм"}])
    return buttons

def currency_keyboard():
    return [
        [{"text": "🇷🇺 RUB (Рубли)"}, {"text": "🇺🇸 USD (Доллары)"}, {"text": "🇰🇿 KZT (Тенге)"}],
        [{"text": "🔙 Назад к играм"}]
    ]

last_update_id = 0
print("✅ Бот (Портфель + Валюты + Анти-спам кэш) запущен...")

while True:
    try:
        response = requests.get(
            f"{TELEGRAM_API}{s}getUpdates",
            params={"offset": last_update_id + 1, "timeout": 10},
            timeout=15
        )
        if response.status_code == 200:
            updates = response.json().get("result", [])
            for item in updates:
                last_update_id = item["update_id"]
                message = item.get("message", {})
                text = message.get("text", "")
                chat_id = message.get("chat", {}).get("id")

                if not text or not chat_id:
                    continue

                curr = get_user_curr(chat_id)

                if text == "/start" or text == "🔙 Назад к играм":
                    send_message(
                        chat_id,
                        "🎮 Главное меню. Выберите игру, откройте свой портфель или смените валюту:",
                        keyboard=main_menu_keyboard(chat_id)
                    )

                elif text in CATALOG:
                    send_message(
                        chat_id,
                        f"Выберите предмет из раздела {text} (валюта: {curr}):",
                        keyboard=game_items_keyboard(text)
                    )

                elif text in ITEMS_LOOKUP:
                    if is_spamming(chat_id, text):
                        send_message(chat_id, "🛑 Слишком частые запросы! Вы уже проверяли этот предмет 3 раза за минуту. Подождите 60 секунд.")
                        continue
                    appid, market_name = ITEMS_LOOKUP[text]
                    send_message(chat_id, f"🔍 Загружаю цену для «{market_name}» ({curr})...")
                    msg = format_price_message(appid, market_name, curr)
                    send_message(chat_id, msg)

                elif text.startswith("💱 Валюта:"):
                    send_message(
                        chat_id,
                        "💱 Выберите валюту для отображения цен:",
                        keyboard=currency_keyboard()
                    )

                elif text == "🇷🇺 RUB (Рубли)":
                    user_currency[chat_id] = "RUB"
                    send_message(chat_id, "✅ Валюта переключена на Российские рубли (RUB).", keyboard=main_menu_keyboard(chat_id))

                elif text == "🇺🇸 USD (Доллары)":
                    user_currency[chat_id] = "USD"
                    send_message(chat_id, "✅ Валюта переключена на Доллары США (USD).", keyboard=main_menu_keyboard(chat_id))

                elif text == "🇰🇿 KZT (Тенге)":
                    user_currency[chat_id] = "KZT"
                    send_message(chat_id, "✅ Валюта переключена на Казахстанский тенге (KZT).", keyboard=main_menu_keyboard(chat_id))

                elif text == "⭐ Мой портфель":
                    if is_spamming(chat_id, "portfolio"):
                        send_message(chat_id, "🛑 Вы проверяли портфель уже 3 раза за минуту. Подождите немного.")
                        continue
                    items = user_portfolio.get(chat_id, [])
                    if not items:
                        empty_msg = (
                            "⭐ Ваш портфель пока пуст.\n\n"
                            "Чтобы добавить предмет (до 10 шт.), отправьте команду:\n"
                            "/add Kilowatt Case\n"
                            "или для другой игры:\n"
