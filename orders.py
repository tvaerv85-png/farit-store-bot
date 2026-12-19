#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
📦 Заказы — общее хранилище для магазина и бота
==============================================================================
Файл: bot/orders.json

Структура:
{
  "a3f9c2": {
    "product": "wishlist",
    "product_name": "Новогодний вишлист",
    "price": 500,
    "status": "pending",       # pending → screenshot → confirmed → delivered
    "user_id": 123456789,
    "user_name": "Иван",
    "screenshot": "AgACAgIAAx...",   # telegram file_id скриншота
    "created": 1734500000.0,
    "confirmed": null,
    "delivered": null
  }
}
"""

import os
import json
import time
import random
import string

BASE = os.path.dirname(os.path.abspath(__file__))
ORDERS_FILE = os.path.join(BASE, "orders.json")


def load():
    if not os.path.exists(ORDERS_FILE):
        return {}
    try:
        with open(ORDERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save(orders):
    with open(ORDERS_FILE, "w", encoding="utf-8") as f:
        json.dump(orders, f, ensure_ascii=False, indent=2)


def new_order_id():
    """Короткий ID заказа: 6 символов."""
    chars = string.ascii_lowercase + string.digits
    return "".join(random.choice(chars) for _ in range(6))


def create(product_id, product_name, price, user_id, user_name):
    orders = load()

    # генерируем уникальный ID
    for _ in range(20):
        oid = new_order_id()
        if oid not in orders:
            break

    orders[oid] = {
        "product": product_id,
        "product_name": product_name,
        "price": price,
        "status": "pending",
        "user_id": user_id,
        "user_name": user_name,
        "screenshot": None,
        "created": time.time(),
        "confirmed": None,
        "delivered": None,
    }
    save(orders)
    return oid


def set_screenshot(order_id, file_id):
    orders = load()
    if order_id in orders:
        orders[order_id]["screenshot"] = file_id
        orders[order_id]["status"] = "screenshot"
        save(orders)
        return True
    return False


def set_confirmed(order_id):
    orders = load()
    if order_id in orders:
        orders[order_id]["status"] = "confirmed"
        orders[order_id]["confirmed"] = time.time()
        save(orders)
        return True
    return False


def set_delivered(order_id):
    orders = load()
    if order_id in orders:
        orders[order_id]["status"] = "delivered"
        orders[order_id]["delivered"] = time.time()
        save(orders)
        return True
    return False


def get(order_id):
    return load().get(order_id)


def list_pending():
    return {k: v for k, v in load().items() if v.get("status") in ("pending", "screenshot")}
