import json
import re
import time
import requests

BOT_TOKEN = "9076590423:AAEm6wC4r9jnZeMsthBMjOQV96wmhT8Z4f8"
s = chr(47)
TELEGRAM_API = f"https:{s}{s}api.telegram.org{s}bot{BOT_TOKEN}"
STEAM_API = f"https:{s}{s}steamcommunity.com{s}market{s}priceoverview{s}"

CURRENCIES = {"RUB": (5, "₽"), "USD": (1, "$"), "KZT": (37, "₸")}
CATALOG = {
    "🔫 CS2": {
        "📦 Kilowatt Case": (730, "Kilowatt Case"),
        "📦 Revolution Case": (730, "Revolution Case"),
        "📦 Dreams & Nightmares Case": (730, "Dreams & Nightmares Case"),
        "🔫 AK-47 | Asiimov (FN)": (730, "AK-47 | Asiimov (Factory New)"),
        "🔫 AK-47 | Slate (FN)": (730, "AK-47 | Slate (Factory New)"),
        "🔫 AWP | Wildfire (FN)": (730, "AWP | Wildfire (Factory New)"),
        "🔫 M4A1-S | Printstream (FN)": (730, "M4A1-S | Printstream (Factory New)"),
        "🔫 Desert Eagle | Blaze (FN)": (730, "Desert Eagle | Blaze (Factory New)")
    },
    "⚔️ Dota 2": {
        "🔥 Manifold Paradox (PA)": (570, "Manifold Paradox"),
        "👹 Demon Eater (SF)": (570, "Demon Eater"),
        "🗡️ Bladeform Legacy (Jugg)": (570, "Bladeform Legacy"),
        "❄️ Frost Avalanche (CM)": (570, "Frost Avalanche"),
        "🐉 Dragonclaw Hook": (570, "Dragonclaw Hook"),
        "⚡ Tempest Helm of the Thundergod": (570, "Tempest Helm of the Thundergod"),
        "🪽 Feast of Abscession (Pudge)": (570, "Feast of Abscession"),
        "💎 Inscribed Blades of Voth Domosh": (570, "Inscribed Blades of Voth Domosh")
    },
    "🎩 Team Fortress 2": {
        "🔑 Mann Co. Supply Crate Key": (440, "Mann Co. Supply Crate Key"),
        "🎟️ Tour of Duty Ticket": (440, "Tour of Duty Ticket"),
        "🎧 Earbuds": (440, "Earbuds"),
        "🎩 Towering Pillar of Hats": (440, "Towering Pillar of Hats"),
        "🔫 Australium Scattergun": (440, "Strange Australium Scattergun"),
        "🔫 Australium Rocket Launcher": (440, "Strange Australium Rocket Launcher"),
        "🔪 Australium Knife": (440, "Strange Australium Knife"),
        "🏷️ Name Tag": (440, "Name Tag")
    }
}
ITEMS_LOOKUP = {btn: data for game in CATALOG.values() for btn, data in game.items()}
user_currency, user_portfolio, price_cache, spam_tracker = {}, {}, {}, {}

def is_spam(cid, key):
    now = time.time()
    arr = list(filter(lambda t: now - t < 60, spam_tracker.get((cid, key), list())))
    if len(arr) >= 3:
        spam_tracker[(cid, key)] = arr
        return True
    arr.append(now)
    spam_tracker[(cid, key)] = arr
    return False

def to_float(price_str):
    clean = re.sub(r"[^\d.,]", "", price_str or "").replace(",", ".")
    if clean.count(".") > 1:
        p = clean.split(".")
        clean = "".join(p[:-1]) + "." + p[-1]
    try:
        return float(clean)
    except ValueError:
        return 0.0

def get_steam(appid, name, curr):
    code, _ = CURRENCIES.get(curr, (5, "₽"))
    now = time.time()
    cached = price_cache.get((appid, name, code))
    if cached and now - cached[0] < 120:
        return cached[1], True
    try:
        r = requests.get(STEAM_API, params={"appid": appid, "currency": code, "market_hash_name": name}, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "ru-RU,ru;q=0.9"}, timeout=25)
        if r.status_code == 200:
            d = r.json()
            if d.get("success") and "lowest_price" in d:
                price_cache[(appid, name, code)] = (now, d)
                return d, False
            return {"err": "❌ Предмет не найден или нет лотов на продаже."}, False
        return {"err": "⏳ Steam ограничил запросы (код 429). Подождите 3 мин." if r.status_code == 429 else f"⚠️ Ошибка Steam: {r.status_code}"}, False
    except Exception as e:
        return {"err": f"⚠️ Ошибка сети: {e}"}, False

def send_msg(cid, text, kb=None):
    data = {"chat_id": cid, "text": text}
    if kb:
        data["reply_markup"] = json.dumps({"keyboard": kb, "resize_keyboard": True})
    requests.post(f"{TELEGRAM_API}{s}sendMessage", data=data)

def kb_main(cid):
    c = user_currency.get(cid, "RUB")
    return [[{"text": "🔫 CS2"}, {"text": "⚔️ Dota 2"}, {"text": "🎩 Team Fortress 2"}], [{"text": "⭐ Мой портфель"}, {"text": f"💱 Валюта: {c}"}], [{"text": "ℹ️ Помощь и команды"}]]

def kb_game(g):
    names = list(CATALOG.get(g, {}).keys())
    rows = [[{"text": names[i]}, {"text": names[i+1]}] if i+1 < len(names) else [{"text": names[i]}] for i in range(0, len(names), 2)]
    rows.append([{"text": "🔙 Назад к играм"}])
    return rows

last_id = 0
print("✅ Бот запущен...")
while True:
    try:
        r = requests.get(f"{TELEGRAM_API}{s}getUpdates", params={"offset": last_id + 1, "timeout": 10}, timeout=15)
        if r.status_code == 200:
            for item in r.json().get("result", list()):
                last_id = item.get("update_id", last_id)
                msg = item.get("message", {})
                text, cid = msg.get("text", ""), msg.get("chat", {}).get("id")
                if not text or not cid:
                    continue
                curr = user_currency.get(cid, "RUB")
                if text in ("/start", "🔙 Назад к играм"):
                    send_msg(cid, "🎮 Главное меню. Выберите игру, откройте портфель или смените валюту:", kb_main(cid))
                elif text in CATALOG:
                    send_msg(cid, f"Выберите предмет из раздела {text} ({curr}):", kb_game(text))
                elif text in ITEMS_LOOKUP:
                    if is_spam(cid, text):
                        send_msg(cid, "🛑 Лимит — 3 раза в минуту. Подождите 60 секунд.")
                        continue
                    appid, m_name = ITEMS_LOOKUP.get(text)
                    send_msg(cid, f"🔍 Загружаю цену для «{m_name}» ({curr})...")
                    d, cached = get_steam(appid, m_name, curr)
                    out = d.get("err") or f"📦 {m_name}\n💰 Мин. цена: {d.get('lowest_price')}\n📊 Средняя: {d.get('median_price', 'нет')}\n📈 Продано за 24ч: {d.get('volume', 'нет')} шт.{'\n⚡ (из кэша < 2 мин)' if cached else ''}"
                    send_msg(cid, out)
                elif text.startswith("💱 Валюта:"):
                    send_msg(cid, "💱 Выберите валюту:", [[{"text": "🇷🇺 RUB (Рубли)"}, {"text": "🇺🇸 USD (Доллары)"}, {"text": "🇰🇿 KZT (Тенге)"}], [{"text": "🔙 Назад к играм"}]])
                elif text in ("🇷🇺 RUB (Рубли)", "🇺🇸 USD (Доллары)", "🇰🇿 KZT (Тенге)"):
                    code = "RUB" if "RUB" in text else ("USD" if "USD" in text else "KZT")
                    user_currency[cid] = code
                    send_msg(cid, f"✅ Валюта изменена на {code}.", kb_main(cid))
                elif text == "⭐ Мой портфель":
                    if is_spam(cid, "portfolio"):
                        send_msg(cid, "🛑 Вы проверяли портфель уже 3 раза за минуту.")
                        continue
                    items = user_portfolio.get(cid, list())
                    if not items:
                        send_msg(cid, "⭐ Портфель пуст.\nДобавить CS2: /add Kilowatt Case\nДругая игра: /add 570 Manifold Paradox")
                    else:
                        send_msg(cid, f"⏳ Оцениваю портфель ({len(items)} шт.) в {curr}...")
                        total, sym = 0.0, CURRENCIES.get(curr, (5, "₽"))[1]
                        lines = ["⭐ Ваш портфель:\n"]
                        for idx, (pa, pn) in enumerate(items, 1):
                            d, _ = get_steam(pa, pn, curr)
                            if "err" not in d:
                                total += to_float(d.get("lowest_price"))
                                lines.append(f"{idx}. {pn} — {d.get('lowest_price')}")
                            else:
                                lines.append(f"{idx}. {pn} — ошибка")
                            time.sleep(0.4)
                        lines.append(f"\n💰 Итого: ~{total:.2f} {sym}\n🗑 Очистить: /clear")
                        send_msg(cid, "\n".join(lines))
                elif text.startswith("/add"):
                    raw = text[4:].strip()
                    if not raw:
                        send_msg(cid, "Примеры:\n/add Kilowatt Case\n/add 570 Manifold Paradox")
                        continue
                    parts = raw.split(" ", 1)
                    pa, pn = (int(parts[0]), parts[1].strip()) if len(parts) > 1 and parts[0].isdigit() else (730, raw)
                    arr = user_portfolio.setdefault(cid, list())
                    if len(arr) >= 10:
                        send_msg(cid, "⚠️ Максимум 10 предметов. Очистить: /clear")
                    else:
                        arr.append((pa, pn))
                        send_msg(cid, f"✅ «{pn}» добавлен! Нажмите «⭐ Мой портфель».")
                elif text == "/clear":
                    user_portfolio[cid] = list()
                    send_msg(cid, "🗑 Ваш портфель очищен.")
                elif text == "ℹ️ Помощь и команды":
                    send_msg(cid, "📖 Команды:\n/price AK-47 | Slate (Factory New)\n/add Kilowatt Case\n/add 570 Manifold Paradox\n/clear", kb_main(cid))
                elif text.startswith("/price"):
                    name = text[6:].strip()
                    if not name:
                        send_msg(cid, "Пример: /price Kilowatt Case")
                    elif is_spam(cid, f"p_{name}"):
                        send_msg(cid, "🛑 Лимит — 3 раза в минуту.")
                    else:
                        send_msg(cid, f"🔍 Ищу «{name}» ({curr})...")
                        d, cached = get_steam(730, name, curr)
                        out = d.get("err") or f"📦 {name}\n💰 Мин. цена: {d.get('lowest_price')}\n📊 Средняя: {d.get('median_price', 'нет')}\n📈 Продано за 24ч: {d.get('volume', 'нет')} шт.{'\n⚡ (из кэша < 2 мин)' if cached else ''}"
                        send_msg(cid, out)
    except Exception as e:
        print("Ошибка:", e)
        time.sleep(3)
