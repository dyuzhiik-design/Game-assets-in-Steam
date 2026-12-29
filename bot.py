import json
import time
import requests

BOT_TOKEN = "9076590423:AAEm6wC4r9jnZeMsthBMjOQV96wmhT8Z4f8"

s = chr(47)
TELEGRAM_API = f"https:{s}{s}api.telegram.org{s}bot{BOT_TOKEN}"
STEAM_API = f"https:{s}{s}steamcommunity.com{s}market{s}priceoverview{s}"

CATALOG = {
    "🔫 CS2": {
        "📦 Kilowatt Case": (730, "Kilowatt Case"),
        "📦 Revolution Case": (730, "Revolution Case"),
        "🔫 AK-47 | Redline (FT)": (730, "AK-47 | Redline (Field-Tested)"),
        "🔫 AWP | Asiimov (FT)": (730, "AWP | Asiimov (Field-Tested)"),
        "🎫 Armory Pass": (730, "Armory Pass"),
    },
    "⚔️ Dota 2": {
        "🔥 Manifold Paradox (PA)": (570, "Manifold Paradox"),
        "👹 Demon Eater (SF)": (570, "Demon Eater"),
        "🗡️ Bladeform Legacy (Jugg)": (570, "Bladeform Legacy"),
        "❄️ Frost Avalanche (CM)": (570, "Frost Avalanche"),
        "🐉 Dragonclaw Hook": (570, "Dragonclaw Hook"),
    },
    "🎩 Team Fortress 2": {
        "🔑 Mann Co. Supply Crate Key": (440, "Mann Co. Supply Crate Key"),
        "🎟️ Tour of Duty Ticket": (440, "Tour of Duty Ticket"),
        "🎧 Earbuds": (440, "Earbuds"),
        "🎩 Towering Pillar of Hats": (440, "Towering Pillar of Hats"),
        "🔫 Australium Scattergun": (440, "Strange Australium Scattergun"),
    }
}

ITEMS_LOOKUP = {}
for game_items in CATALOG.values():
    for btn_text, item_data in game_items.items():
        ITEMS_LOOKUP[btn_text] = item_data


def get_steam_price(appid, item_name):
    params = {
        "appid": appid,
        "currency": 5,  # 5 — российские рубли (RUB)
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
                lowest = data["lowest_price"]
                median = data.get("median_price", "нет данных")
                volume = data.get("volume", "нет данных")
                return (
                    f"📦 Предмет: {item_name}\n"
                    f"💰 Минимальная цена: {lowest}\n"
                    f"📊 Средняя цена: {median}\n"
                    f"📈 Продано за 24ч: {volume} шт."
                )
            else:
                return "❌ Предмет не найден или сейчас нет лотов на продаже."
        elif response.status_code == 429:
            return "⏳ Steam временно ограничил запросы. Подождите 3–5 минут."
        else:
            return f"⚠️ Ошибка сервера Steam (код {response.status_code})."
    except Exception as e:
        return f"⚠️ Ошибка соединения: {e}"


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


def main_menu_keyboard():
    return [
        [{"text": "🔫 CS2"}, {"text": "⚔️ Dota 2"}, {"text": "🎩 Team Fortress 2"}],
        [{"text": "ℹ️ Как искать любой предмет"}]
    ]


def game_items_keyboard(game_name):
    buttons = [[{"text": item_btn}] for item_btn in CATALOG[game_name].keys()]
    buttons.append([{"text": "🔙 Назад к играм"}])
    return buttons


last_update_id = 0
print("✅ Бот с меню по играм запущен...")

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

                # 1. Старт или возврат в главное меню
                if text == "/start" or text == "🔙 Назад к играм":
                    send_message(
                        chat_id,
                        "🎮 Выберите игру из меню ниже, чтобы посмотреть цены популярных предметов:",
                        keyboard=main_menu_keyboard()
                    )

                # 2. Выбор одной из игр
                elif text in CATALOG:
                    send_message(
                        chat_id,
                        f"Выберите популярный предмет из раздела **{text}**:",
                        keyboard=game_items_keyboard(text)
                    )

                # 3. Нажатие на кнопку конкретного предмета
                elif text in ITEMS_LOOKUP:
                    appid, market_name = ITEMS_LOOKUP[text]
                    send_message(chat_id, f"🔍 Загружаю цену для «{market_name}»...")
                    price_info = get_steam_price(appid, market_name)
                    send_message(chat_id, price_info)

                # 4. Справка по ручному поиску
                elif text == "ℹ️ Как искать любой предмет":
                    help_text = (
                        "Чтобы узнать цену любого предмета CS2, напишите команду /price и его точное название на английском:\n\n"
                        "Пример:\n"
                        "/price AK-47 | Slate (Field-Tested)"
                    )
                    send_message(chat_id, help_text, keyboard=main_menu_keyboard())

                # 5. Ручной поиск через /price (по умолчанию для CS2)
                elif text.startswith("/price"):
                    item_name = text[6:].strip()
                    if not item_name:
                        send_message(chat_id, "Укажите название предмета! Например:\n/price Kilowatt Case")
                    else:
                        send_message(chat_id, f"🔍 Ищу цену для «{item_name}»...")
                        price_info = get_steam_price(730, item_name)
                        send_message(chat_id, price_info)

    except Exception as e:
        print("Ошибка в работе:", e)
        time.sleep(3)
