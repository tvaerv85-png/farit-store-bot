#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🤖 Farit Store Bot — Telegram-бот с автовыдачей
==============================================================================
Как работает:
  1. Покупатель жмёт «Купить» на сайте → получает номер заказа
  2. Переводит на карту
  3. Пишет боту: скриншот оплаты + номер заказа
  4. Бот показывает АДМИНУ: «заказ #a3f9c2, скриншот, пользователь»
  5. Админ: ✅ Подтвердить → бот отправляет файл покупателю

Автовыдача (по желанию):
  — если включить AUTO_DELIVER = True, бот сам выдаёт файл
    сразу после получения скриншота (и уведомляет админа)
"""

import os
import sys
import json
import time

import telebot
from telebot import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orders

# === Хранилище регистрации ===
USERS_FILE = os.environ.get("USERS_FILE", "/data/users.json")


def load_users():
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_users(users):
    d = os.path.dirname(USERS_FILE)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


def is_registered(uid):
    return str(uid) in load_users()


def register_user(uid, name):
    users = load_users()
    users[str(uid)] = {
        "name": name,
        "registered": time.time(),
    }
    save_users(users)

# =============================================================================
#  КОНФИГ
# =============================================================================
BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE, "config.json")

# products — сопоставление id → файл (в папке bot/products/)
PRODUCTS = {
    "wishlist":  {"name": "Новогодний вишлист", "file": "wishlist.zip",  "price": 500},
    "rose":      {"name": "Роза 3D",            "file": "rose.zip",      "price": 800},
    "eye":       {"name": "ASCII-глаз",         "file": "eye.zip",       "price": 300},
    "tree":      {"name": "Ёлка 3D",            "file": "tree.zip",      "price": 800},
    "aimtrainer": {"name": "Aim Trainer",       "file": "aimtrainer.zip", "price": 500},
    "newyear":   {"name": "Новогодний шар",     "file": "newyear.zip",   "price": 1000},
    "portfolio": {"name": "Портфолио-шаблон",   "file": "portfolio.zip", "price": 500},
    "landing":   {"name": "Лендинг под ключ",   "file": "landing.zip",   "price": 1000},
    "tg_bot":    {"name": "Telegram-бот",       "file": "tg_bot.zip",    "price": 500},
    "keyboard3d": {"name": "Интерактивная 3D-клавиатура", "file": "keyboard3d.zip", "price": 800},
    # 📱 ТЕЛЕФОН (бесплатно пока)
    "m_rose":     {"name": "Роза 3D (Android)",        "file": "m_rose.apk",     "price": 0},
    "m_newyear":  {"name": "Новогодний шар (Android)", "file": "m_newyear.apk",  "price": 0},
    "m_wishlist": {"name": "Вишлист (Android)",        "file": "m_wishlist.apk", "price": 0},
    "m_tree":     {"name": "Ёлка 3D (Android)",        "file": "m_tree.apk",     "price": 0},
}

# Автовыдача: True — выдавать сразу после скриншота
AUTO_DELIVER = True


def load_config():
    if not os.path.exists(CONFIG_PATH):
        # создаём шаблон
        sample = {
            "token": "ВСТАВЬ_СЮДА_ТОКЕН_ОТ_BOTFATHER",
            "admin_id": 0,
            "auto_deliver": True,
        }
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(sample, f, ensure_ascii=False, indent=2)
        return sample
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# =============================================================================
#  КОНФИГ: env-переменные (Railway) + fallback на config.json (локально)
# =============================================================================
CFG = load_config()

# Railway / хостинг задаёт переменные окружения
TOKEN = os.environ.get("BOT_TOKEN") or CFG.get("token", "")
ADMIN_ID = int(os.environ.get("ADMIN_ID") or CFG.get("admin_id", 0) or 0)

_auto = os.environ.get("AUTO_DELIVER")
if _auto is not None:
    AUTO_DELIVER = _auto.lower() in ("1", "true", "yes")
elif CFG.get("auto_deliver") is not None:
    AUTO_DELIVER = bool(CFG["auto_deliver"])

# Webhook-режим (Railway): WEBHOOK_URL = https://xxx.up.railway.app
WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "")
PORT = int(os.environ.get("PORT", 8080))

# Прокси (Psiphon / VPN). Можно задать через переменную окружения
PROXY = os.environ.get("TELEGRAM_PROXY", "")

if PROXY:
    from telebot import apihelper
    apihelper.proxy = {"https": PROXY, "http": PROXY}
    print(f"[PROXY] {PROXY}")

bot = telebot.TeleBot(TOKEN, parse_mode="HTML")


# =============================================================================
#  ХЕЛПЕРЫ
# =============================================================================
def main_menu():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("🛒 Купить", "📦 Мои заказы")
    kb.row("❓ Помощь")
    return kb


def admin_kb(order_id):
    kb = types.InlineKeyboardMarkup()
    kb.row(
        types.InlineKeyboardButton("✅ Подтвердить", callback_data=f"confirm:{order_id}"),
        types.InlineKeyboardButton("❌ Отклонить", callback_data=f"reject:{order_id}"),
    )
    return kb


def product_files_dir():
    d = os.path.join(BASE, "products")
    os.makedirs(d, exist_ok=True)
    return d


# =============================================================================
#  /start
# =============================================================================
@bot.message_handler(commands=["start"])
def cmd_start(m):
    # deep link: /start free_m_rose
    parts = (m.text or "").split()
    if len(parts) > 1 and parts[1].startswith("free_"):
        pid = parts[1][5:]
        p = PRODUCTS.get(pid)
        if p and p.get("price", 0) == 0:
            if not is_registered(m.from_user.id):
                bot.send_message(m.chat.id,
                    "👋 Сначала напиши своё <b>имя</b> для регистрации — потом получишь файл.")
                bot.register_next_step_handler(m, lambda msg: register_name_then_free(msg, pid))
                return
            send_free(m, pid)
            return

    if not is_registered(m.from_user.id):
        # просим имя
        bot.send_message(
            m.chat.id,
            "👋 Добро пожаловать в <b>Farit Store</b>!\n\n"
            "Для начала — напиши своё <b>имя</b> для регистрации."
        )
        bot.register_next_step_handler(m, register_name)
        return

    text = (
        "👋 <b>Farit Store</b>\n\n"
        "Здесь можно купить готовые цифровые продукты:\n"
        "• сайты\n• 3D-анимации\n• боты\n\n"
        "Нажми «🛒 Купить», выбери товар, переведи сумму на карту — "
        "и пришли скриншот оплаты.\n\n"
        "После проверки получишь файл."
    )
    bot.send_message(m.chat.id, text, reply_markup=main_menu())


def register_name(m):
    name = (m.text or "").strip()
    if len(name) < 2:
        bot.send_message(m.chat.id, "❌ Имя слишком короткое. Напиши ещё раз:")
        bot.register_next_step_handler(m, register_name)
        return

    register_user(m.from_user.id, name)
    bot.send_message(
        m.chat.id,
        f"✅ <b>Регистрация пройдена!</b>\n\n"
        f"👤 Имя: <b>{name}</b>\n\n"
        f"Теперь можно покупать. Нажми «🛒 Купить»."
    )


def register_name_then_free(m, pid):
    name = (m.text or "").strip()
    if len(name) < 2:
        bot.send_message(m.chat.id, "❌ Имя слишком короткое. Напиши ещё раз:")
        bot.register_next_step_handler(m, lambda msg: register_name_then_free(msg, pid))
        return
    register_user(m.from_user.id, name)
    bot.send_message(m.chat.id, f"✅ Зарегистрирован как <b>{name}</b>")
    send_free(m, pid)


def send_free(m, pid):
    p = PRODUCTS.get(pid)
    if not p:
        bot.send_message(m.chat.id, "❌ Товар не найден.")
        return
    oid = orders.create(pid, p["name"], 0, m.from_user.id,
                        m.from_user.first_name or str(m.from_user.id))
    bot.send_message(
        m.chat.id,
        f"🎁 <b>{p['name']}</b>\n\n💚 Бесплатно!\n🧾 Заказ: <code>#{oid}</code>\n\n⏳ Отправляю файл…"
    )
    deliver(oid, m.chat.id)


def require_registration(m):
    """Проверяет регистрацию. Возвращает True если зарегистрирован."""
    if is_registered(m.from_user.id):
        return True
    bot.send_message(
        m.chat.id,
        "⚠️ Сначала зарегистрируйся.\n"
        "Напиши /start и введи имя."
    )
    return False


# =============================================================================
#  /help
# =============================================================================
@bot.message_handler(commands=["help"])
def cmd_help(m):
    text = (
        "❓ <b>Помощь</b>\n\n"
        "<b>Как купить:</b>\n"
        "1. Нажми «🛒 Купить»\n"
        "2. Выбери товар\n"
        "3. Переведи сумму на карту\n"
        "4. Пришли скриншот оплаты\n"
        "5. Получи файл\n\n"
        "<b>Как отправить скриншот:</b>\n"
        "Пришли фото оплаты и напиши номер заказа (например: <code>#a3f9c2</code>)\n\n"
        "По вопросам: @Hackogram2"
    )
    bot.send_message(m.chat.id, text)


# =============================================================================
#  «Купить» — выбор товара
# =============================================================================
@bot.message_handler(func=lambda m: m.text == "🛒 Купить")
def cmd_buy(m):
    if not require_registration(m):
        return
    kb = types.InlineKeyboardMarkup()
    for pid, p in PRODUCTS.items():
        kb.add(types.InlineKeyboardButton(
            f"{p['name']} — {p['price']} ₽",
            callback_data=f"buy:{pid}"
        ))
    kb.add(types.InlineKeyboardButton("« Назад", callback_data="back"))

    bot.send_message(
        m.chat.id,
        "🛒 <b>Выбери товар:</b>",
        reply_markup=kb,
    )


@bot.message_handler(func=lambda m: m.text == "📦 Мои заказы")
def cmd_my_orders(m):
    all_orders = orders.load()
    mine = {k: v for k, v in all_orders.items() if v.get("user_id") == m.from_user.id}

    if not mine:
        bot.send_message(m.chat.id, "📦 У тебя пока нет заказов.")
        return

    text = "📦 <b>Твои заказы:</b>\n\n"
    for oid, o in list(mine.items())[-10:]:
        status = {
            "pending": "⏳ ожидает скриншота",
            "screenshot": "📸 скриншот получен, проверка",
            "confirmed": "✅ подтверждён",
            "delivered": "📦 выдан",
        }.get(o.get("status"), "?")
        text += f"• <code>#{oid}</code> — {o['product_name']} — {status}\n"

    bot.send_message(m.chat.id, text)


# =============================================================================
#  ПОКУПКА: выбрали товар
# =============================================================================
@bot.callback_query_handler(func=lambda call: call.data.startswith("buy:"))
def cb_buy(call):
    pid = call.data.split(":", 1)[1]
    p = PRODUCTS.get(pid)
    if not p:
        bot.answer_callback_query(call.id, "Товар не найден")
        return

    oid = orders.create(pid, p["name"], p["price"],
                        call.from_user.id,
                        call.from_user.first_name or str(call.from_user.id))

    # ===== БЕСПЛАТНЫЙ ТОВАР (0 ₽) → выдать сразу, без оплаты =====
    if p["price"] == 0:
        bot.answer_callback_query(call.id, "Бесплатно")
        bot.send_message(
            call.message.chat.id,
            f"🎁 <b>{p['name']}</b>\n\n"
            f"💚 Цена: <b>БЕСПЛАТНО</b>\n"
            f"🧾 Заказ: <code>#{oid}</code>\n\n"
            "⏳ Отправляю файл…"
        )
        deliver(oid, call.message.chat.id)
        return

    text = (
        f"🛒 <b>{p['name']}</b>\n\n"
        f"💰 Цена: <b>{p['price']} ₽</b>\n"
        f"🧾 Номер заказа: <code>#{oid}</code>\n\n"
        f"<b>Реквизиты для перевода:</b>\n"
        f"Карта: <code>2202 2082 0682 1325</code>\n"
        f"Получатель: <b>Фарит Иваев</b>\n\n"
        f"После перевода пришли <b>скриншот</b> и напиши:\n"
        f"<code>оплатил #{oid}</code>"
    )
    bot.answer_callback_query(call.id, "Заказ создан")
    bot.send_message(call.message.chat.id, text)

    # ⚠️ уведомить админа
    if ADMIN_ID:
        bot.send_message(
            ADMIN_ID,
            f"🆕 Новый заказ #{oid}\n"
            f"Товар: {p['name']} ({p['price']} ₽)\n"
            f"Пользователь: {call.from_user.first_name} (id {call.from_user.id})",
        )


# =============================================================================
#  СКРИНШОТ ОПЛАТЫ
# =============================================================================
@bot.message_handler(content_types=["photo"])
def on_photo(m):
    if not is_registered(m.from_user.id):
        bot.reply_to(m, "⚠️ Сначала зарегистрируйся: /start")
        return
    # ищем в подписи номер заказа
    caption = (m.caption or "").strip()

    oid = None
    for o in orders.load():
        if o in caption:
            oid = o
            break

    # иначе — последний «pending» заказ пользователя
    if not oid:
        mine = orders.load()
        pend = [k for k, v in mine.items()
                if v.get("user_id") == m.from_user.id
                and v.get("status") == "pending"]
        if pend:
            oid = pend[-1]

    if not oid:
        bot.reply_to(m, "❌ Не нашёл номер заказа.\n"
                        "Напиши под фото: <code>#номер</code>, например «оплатил #a3f9c2».")
        return

    order = orders.get(oid)
    if not order:
        bot.reply_to(m, "❌ Заказ не найден.")
        return

    # сохраняем file_id
    file_id = m.photo[-1].file_id

    if order["user_id"] != m.from_user.id and m.from_user.id != ADMIN_ID:
        bot.reply_to(m, "❌ Это не твой заказ.")
        return

    orders.set_screenshot(oid, file_id)

    p = PRODUCTS.get(order["product"], {})
    text = (
        f"📸 <b>Скриншот получен</b>\n\n"
        f"🧾 Заказ: <code>#{oid}</code>\n"
        f"📦 Товар: <b>{order['product_name']}</b>\n"
        f"💰 Сумма: {order['price']} ₽"
    )

    # ===== OCR-ПРОВЕРКА СКРИНШОТА =====
    ocr_ok = False
    ocr_reason = ""
    try:
        import tempfile
        from ocr_check import check_payment

        # скачиваем фото
        fpath = bot.get_file(file_id).file_path
        data = bot.download_file(fpath)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
        tmp.write(data)
        tmp.close()

        result = check_payment(tmp.name, expected_amount=order["price"])
        ocr_ok = result["ok"]
        ocr_reason = result["reason"]

        try:
            import os as _os
            _os.unlink(tmp.name)
        except Exception:
            pass
    except Exception as e:
        ocr_reason = f"OCR ошибка: {e}"

    if not ocr_ok:
        bot.reply_to(
            m,
            f"❌ <b>Скриншот не прошёл проверку</b>\n\n"
            f"{ocr_reason}\n\n"
            f"Нужно: скриншот с картой <code>2202 2082 0682 1325</code> "
            f"и суммой <b>{order['price']} ₽</b>."
        )
        return

    if AUTO_DELIVER:
        # автовыдача — но уведомить админа
        bot.send_message(m.chat.id, text + "\n\n⏳ Проверяю…")
        bot.send_photo(m.chat.id, file_id)

        if ADMIN_ID:
            bot.send_photo(
                ADMIN_ID, file_id,
                caption=(
                    f"⚠️ <b>АВТОВЫДАЧА</b>\n"
                    f"Заказ: #{oid}\n"
                    f"Товар: {order['product_name']} ({order['price']} ₽)\n"
                    f"Пользователь: {m.from_user.first_name} (id {m.from_user.id})\n\n"
                    f"Если что-то не так — напиши /reject {oid}"
                ),
                reply_markup=admin_kb(oid),
            )

        deliver(oid, m.chat.id)
    else:
        bot.send_message(m.chat.id, text + "\n\n⏳ Ожидает подтверждения.")
        if ADMIN_ID:
            bot.send_photo(
                ADMIN_ID, file_id,
                caption=(
                    f"📸 <b>Новый скриншот</b>\n"
                    f"Заказ: #{oid}\n"
                    f"Товар: {order['product_name']} ({order['price']} ₽)\n"
                    f"Пользователь: {m.from_user.first_name} (id {m.from_user.id})"
                ),
                reply_markup=admin_kb(oid),
            )


# =============================================================================
#  ВЫДАЧА ФАЙЛА
# =============================================================================
def deliver(oid, chat_id):
    order = orders.get(oid)
    if not order:
        return

    p = PRODUCTS.get(order["product"])
    if not p:
        bot.send_message(chat_id, "❌ Товар не найден.")
        return

    fpath = os.path.join(product_files_dir(), p["file"])
    if not os.path.exists(fpath):
        bot.send_message(chat_id,
                         f"⚠️ Файл <b>{p['file']}</b> ещё не загружен. Свяжись @Hackogram2")
        return

    with open(fpath, "rb") as f:
        bot.send_document(chat_id, f, caption=f"📦 {order['product_name']}")

    orders.set_delivered(oid)


# =============================================================================
#  АДМИН: подтвердить / отклонить
# =============================================================================
@bot.callback_query_handler(func=lambda call: call.data.startswith(("confirm:", "reject:")))
def cb_admin(call):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "Ты не админ")
        return

    action, oid = call.data.split(":", 1)
    order = orders.get(oid)
    if not order:
        bot.answer_callback_query(call.id, "Заказ не найден")
        return

    if action == "confirm":
        orders.set_confirmed(oid)
        bot.answer_callback_query(call.id, "✅ Подтверждено")
        bot.edit_message_reply_markup(call.message.chat.id,
                                      call.message.message_id,
                                      reply_markup=None)
        deliver(oid, order["user_id"])
        bot.send_message(order["user_id"], "✅ Оплата подтверждена! Файл выше.")
    else:
        bot.answer_callback_query(call.id, "❌ Отклонено")
        bot.edit_message_reply_markup(call.message.chat.id,
                                      call.message.message_id,
                                      reply_markup=None)
        bot.send_message(order["user_id"], "❌ Оплата отклонена. Свяжись @Hackogram2")


@bot.message_handler(commands=["reject"])
def cmd_reject(m):
    if m.from_user.id != ADMIN_ID:
        return
    parts = m.text.split()
    if len(parts) < 2:
        bot.reply_to(m, "Использование: /reject <номер>")
        return
    oid = parts[1].lstrip("#")
    order = orders.get(oid)
    if order:
        orders.save({**orders.load(), oid: {**order, "status": "rejected"}})
        bot.reply_to(m, f"✅ Заказ #{oid} отклонён")
        bot.send_message(order["user_id"], "❌ Оплата отклонена. Свяжись @Hackogram2")
    else:
        bot.reply_to(m, "Заказ не найден")


# =============================================================================
#  ПОМОЩЬ (текст)
# =============================================================================
@bot.message_handler(func=lambda m: m.text == "❓ Помощь")
def cmd_help_btn(m):
    cmd_help(m)


# =============================================================================
#  ЗАПУСК
# =============================================================================
def main():
    if not TOKEN or "СЮДА" in TOKEN:
        print("❌ Токен не настроен!")
        print()
        print("1. Открой @BotFather в Telegram")
        print("2. /newbot → получи токен")
        print("3. Вставь в файл: bot/config.json")
        print(f"   {CONFIG_PATH}")
        print()
        print("   Также нужен admin_id — напиши @userinfobot")
        sys.exit(1)

    print("=" * 60)
    print("🤖 Farit Store Bot запущен")
    print(f"   admin_id: {ADMIN_ID}")
    print(f"   auto_deliver: {AUTO_DELIVER}")
    print(f"   webhook: {'да — ' + WEBHOOK_URL if WEBHOOK_URL else 'нет (polling)'}")
    print("=" * 60)

    if WEBHOOK_URL:
        # Режим Railway / хостинга — webhook + Flask
        from flask import Flask, request

        app = Flask(__name__)

        # убираем старый webhook перед установкой нового
        bot.remove_webhook()
        time.sleep(1)
        bot.set_webhook(url=WEBHOOK_URL, drop_pending_updates=True)
        print(f"[WEBHOOK] установлен: {WEBHOOK_URL}")

        import os as _os

        SITE_DIR = _os.path.join(BASE, "site")

        @app.route("/", methods=["GET"])
        def health():
            return "Farit Store Bot OK"

        @app.route("/shop", methods=["GET"])
        @app.route("/shop/", methods=["GET"])
        def shop():
            # отдаём витрину сайта
            from flask import send_from_directory
            return send_from_directory(SITE_DIR, "index.html")

        @app.route("/download/<pid>", methods=["GET"])
        def download_apk(pid):
            import os as _os
            from flask import send_from_directory
            p = PRODUCTS.get(pid)
            if not p:
                return "not found", 404
            d = _os.path.join(BASE, "products")
            return send_from_directory(d, p["file"], as_attachment=True)

        @app.route("/webhook", methods=["POST"])
        def webhook():
            if request.headers.get("content-type", "") == "application/json":
                json_str = request.get_data(as_text=True)
                update = telebot.types.Update.de_json(json_str)
                bot.process_new_updates([update])
            return "ok", 200

        app.run(host="0.0.0.0", port=PORT)
    else:
        # Локальный режим — polling
        bot.infinity_polling()


if __name__ == "__main__":
    main()
