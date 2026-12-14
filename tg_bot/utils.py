"""
В данном модуле написаны инструменты, которыми пользуется Telegram бот.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cardinal import Cardinal
    from FunPayAPI.account import Account

from telebot.types import InlineKeyboardMarkup as K, InlineKeyboardButton as B
import configparser
import datetime
import os.path
import json
import time
import threading
import Utils.cardinal_tools
from Utils import currency
from FunPayAPI.common.utils import interlocutor_id_from_node_name, node_name_from_ids
from tg_bot import CBT
from locales.localizer import Localizer

localizer = Localizer()
_ = localizer.translate


class NotificationTypes:
    """
    Класс с типами Telegram уведомлений.
    """
    bot_start = "1"
    """Уведомление о старте бота."""
    new_message = "2"
    """Уведомление о новом сообщении."""
    command = "3"
    """Уведомление о введенной команде."""
    new_order = "4"
    """Уведомление о новом заказе."""
    order_confirmed = "5"
    """Уведомление о подтверждении заказа."""
    review = "5r"
    """Уведомление об отзыве."""
    lots_restore = "6"
    """Уведомление о восстановлении лота."""
    lots_deactivate = "7"
    """Уведомление о деактивации лота."""
    delivery = "8"
    """Уведомление о выдаче товара."""
    lots_raise = "9"
    """Уведомление о поднятии лотов."""
    other = "10"
    """Прочие уведомления (плагины)."""
    critical = "13"
    """Не отключаемые критически важные уведомления (только авторизованные юзеры и чаты)."""


def is_chat_ref(value: int | str) -> bool:
    """
    Является ли значение токеном чата из :func:`chat_ref` (числовой ID чата или u<ID собеседника)?
    """
    value = str(value)
    return value.isdigit() or (value.startswith("u") and value[1:].isdigit())


def chat_ref(account: Account | None, chat_id: int | str) -> str:
    """
    Токен чата для callback_data кнопок: числовой ID чата, если он известен, иначе u<ID собеседника>
    (из буквенного ID чата users-X-Y). Токен короткий и не упирается в лимит callback_data (64 байта).
    Готовый токен возвращается без изменений.

    :param account: аккаунт FunPay. Нужен только для буквенного ID чата.
    :param chat_id: числовой ID чата, буквенный ID чата (users-X-Y) или готовый токен.

    :raises ValueError: передан буквенный ID чата без аккаунта.
    """
    chat_id = str(chat_id)
    if is_chat_ref(chat_id):
        return chat_id
    if account is None:
        raise ValueError(f"Для буквенного ID чата ({chat_id}) нужен account.")
    if chat := account.get_chat_by_node_name(chat_id):
        return str(chat.id)
    interlocutor_id = interlocutor_id_from_node_name(chat_id, account.id)
    return f"u{interlocutor_id}" if interlocutor_id is not None else chat_id


def resolve_chat_ref(account: Account | None, ref: int | str) -> int | str:
    """
    Чат для отправки сообщения по токену из :func:`chat_ref`: буквенный ID чата (users-X-Y).
    Числовой ID чата остается числовым, если чата нет в списке чатов (или аккаунт не передан).

    :param account: аккаунт FunPay. Без него токен u<ID собеседника> не разобрать.
    :param ref: токен чата (старые кнопки содержат числовой ID чата - он тоже поддерживается).

    :raises ValueError: передан токен u<ID собеседника> без аккаунта.
    """
    ref = str(ref)
    if ref.isdigit():
        return account.get_chat_node_name(int(ref)) if account else int(ref)
    if is_chat_ref(ref):
        if account is None:
            raise ValueError(f"Для токена чата ({ref}) нужен account.")
        return node_name_from_ids(account.id, ref[1:])
    return ref


def chat_link(account: Account | None, ref: int | str) -> str:
    """
    Ссылка на чат по токену из :func:`chat_ref`: по числовому ID чата, если он известен,
    иначе по буквенному ID (users-X-Y) - FunPay открывает чат и по нему.
    """
    return f"https://funpay.com/chat/?node={resolve_chat_ref(account, ref)}"


def load_authorized_users() -> dict[int, dict[str, bool | None | str]]:
    """
    Загружает авторизированных пользователей из кэша.

    :return: список из id авторизированных пользователей.
    """
    if not os.path.exists("storage/cache/tg_authorized_users.json"):
        return dict()
    with open("storage/cache/tg_authorized_users.json", "r", encoding="utf-8") as f:
        data = f.read()
    data = json.loads(data)
    result = {}
    if isinstance(data, list):
        for i in data:
            result[i] = {}
        save_authorized_users(result)
    else:
        for k, v in data.items():
            result[int(k)] = v
    return result


def load_notification_settings() -> dict:
    """
    Загружает настройки Telegram уведомлений из кэша.

    :return: настройки Telegram уведомлений.
    """
    if not os.path.exists("storage/cache/notifications.json"):
        return {}
    with open("storage/cache/notifications.json", "r", encoding="utf-8") as f:
        return json.loads(f.read())


def load_answer_templates() -> list[str]:
    """
    Загружает шаблоны ответов из кэша.

    :return: шаблоны ответов из кэша.
    """
    if not os.path.exists("storage/cache/answer_templates.json"):
        return []
    with open("storage/cache/answer_templates.json", "r", encoding="utf-8") as f:
        return json.loads(f.read())


def save_authorized_users(users: dict[int, dict]) -> None:
    """
    Сохраняет ID авторизированных пользователей.

    :param users: список id авторизированных пользователей.
    """
    if not os.path.exists("storage/cache/"):
        os.makedirs("storage/cache/")
    with open("storage/cache/tg_authorized_users.json", "w", encoding="utf-8") as f:
        f.write(json.dumps(users))


def save_notification_settings(settings: dict) -> None:
    """
    Сохраняет настройки Telegram-уведомлений.

    :param settings: настройки Telegram-уведомлений.
    """
    if not os.path.exists("storage/cache/"):
        os.makedirs("storage/cache/")
    with open("storage/cache/notifications.json", "w", encoding="utf-8") as f:
        f.write(json.dumps(settings))


def save_answer_templates(templates: list[str]) -> None:
    """
    Сохраняет шаблоны ответов.

    :param templates: список шаблонов.
    """
    if not os.path.exists("storage/cache/"):
        os.makedirs("storage/cache")
    with open("storage/cache/answer_templates.json", "w", encoding="utf-8") as f:
        f.write(json.dumps(templates))


def escape(text: str) -> str:
    """
    Форматирует текст под HTML разметку.

    :param text: текст.
    :return: форматированный текст.
    """
    escape_characters = {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
    }
    for char in escape_characters:
        text = text.replace(char, escape_characters[char])
    return text


def format_message_line(cardinal: Cardinal, msg, last: dict | None = None, *, force_show_author: bool = False,
                        chat_url: bool = False, mono: bool = True, hide_watermark: bool = False,
                        show_ads: bool = False, show_image_name: bool | None = None,
                        system_message_style: str = "code") -> str:
    account = cardinal.account
    last = last or {}

    is_ad = msg.author_id == 500 and getattr(msg, "interlocutor_id", None) != 500
    if is_ad and not show_ads:
        return ""

    author_text = msg.author
    if chat_url:
        author_text = f"<a href='https://funpay.com/chat/?node={msg.chat_id}'>{msg.author}</a>"

    if not force_show_author and msg.author_id == last.get("author_id") and msg.by_bot == last.get("by_bot") \
            and msg.badge == last.get("badge") and msg.by_vertex == last.get("by_vertex"):
        author = ""
    elif msg.author_id == account.id:
        if msg.is_autoreply:
            author = f"<i><b>📦 {_('you')} ({msg.badge}):</b></i> "
        elif msg.by_bot:
            author = "<i><b>🤖 FPC:</b></i> "
        else:
            author = f"<i><b>🫵 {_('you')}:</b></i> "
    elif msg.author_id == 0:
        author = f"<i><b>🔵 {author_text}: </b></i>"
    elif msg.is_employee:
        author = f"<i><b>📣 {author_text} ({msg.badge}): </b></i>" if is_ad \
            else f"<i><b>🆘 {author_text} ({msg.badge}): </b></i>"
    elif msg.author == msg.chat_name:
        author = f"<i><b>👤 {author_text}: </b></i>"
        if msg.is_autoreply:
            author = f"<i><b>🛍️ {author_text} ({msg.badge}):</b></i> "
        elif msg.author in cardinal.blacklist:
            author = f"<i><b>🚷 {author_text}: </b></i>"
        elif msg.by_bot:
            author = f"<i><b>🐦 {author_text}: </b></i>"
        elif msg.by_vertex:
            author = f"<i><b>🐺 {author_text}: </b></i>"
    else:
        author = f"<i><b>🆘 {author_text} ({_('support')}): </b></i>"

    if msg.text:
        if msg.author_id == 0 and system_message_style == "bold_italic":
            body = f"<b><i>{escape(msg.text)}</i></b>"
        else:
            text = msg.text
            hidden_wm = False
            if hide_watermark and msg.author_id == account.id and msg.by_bot:
                watermark = cardinal.MAIN_CFG["Other"].get("watermark", "")
                if watermark and text.startswith(f"{watermark}\n"):
                    text = text.replace(watermark, "", 1)
                    hidden_wm = True
            body = escape(text)
            if mono:
                body = f"<code>{body}</code>"
            if hidden_wm:
                body = f"<tg-spoiler>🐦</tg-spoiler>{body}"
    elif msg.image_link:
        is_own_bot_image = msg.author_id == account.id and msg.by_bot
        show_name = cardinal.show_image_name if show_image_name is None else show_image_name
        name = show_name and not is_own_bot_image and msg.image_name
        body = f"<a href=\"{msg.image_link}\">{name or _('photo')}</a>"
    else:
        body = ""

    return f"{author}{body}"


def format_messages(cardinal: Cardinal, messages: list, **options) -> str:
    lines = []
    last: dict = {}
    for msg in messages:
        line = format_message_line(cardinal, msg, last, **options)
        if not line:
            continue
        lines.append(line)
        last = {"author_id": msg.author_id, "by_bot": msg.by_bot, "badge": msg.badge, "by_vertex": msg.by_vertex}
    return "\n\n".join(lines)


def split_by_limit(list_of_str: list[str], limit: int = 4096):
    result = []
    current = ""

    for part in list_of_str:
        if len(current) + len(part) > limit:
            result.append(current)
            current = part
        else:
            current += part

    if current:
        result.append(current)

    return result


def bool_to_text(value: bool | int | str | None, on: str = "🟢", off: str = "🔴"):
    if value is not None and int(value):
        return on
    return off


def get_offset(element_index: int, max_elements_on_page: int) -> int:
    """
    Возвращает смещение списка элементов таким образом, чтобы элемент с индексом element_index оказался в конце списка.

    :param element_index: индекс элемента, который должен оказаться в конце.
    :param max_elements_on_page: максимальное кол-во элементов на 1 странице.
    """
    elements_amount = element_index + 1
    elements_on_page = elements_amount % max_elements_on_page
    elements_on_page = elements_on_page if elements_on_page else max_elements_on_page
    if not elements_amount - elements_on_page:  # если это первая группа команд:
        return 0
    else:
        return element_index - elements_on_page + 1


def add_navigation_buttons(keyboard_obj: K, curr_offset: int,
                           max_elements_on_page: int,
                           elements_on_page: int, elements_amount: int,
                           callback_text: str,
                           extra: list | None = None) -> K:
    """
    Добавляет к переданной клавиатуре кнопки след. / пред. страница.

    :param keyboard_obj: экземпляр клавиатуры.
    :param curr_offset: текущее смещение списка.
    :param max_elements_on_page: максимальное кол-во кнопок на 1 странице.
    :param elements_on_page: текущее кол-во элементов на странице.
    :param elements_amount: общее кол-во элементов.
    :param callback_text: текст callback'а.
    :param extra: доп. данные (будут перечислены через ":")
    """
    extra = (":" + ":".join(str(i) for i in extra)) if extra else ""
    back, forward = True, True

    if curr_offset > 0:
        back_offset = curr_offset - max_elements_on_page if curr_offset > max_elements_on_page else 0
        back_cb = f"{callback_text}:{back_offset}{extra}"
        first_cb = f"{callback_text}:0{extra}"
    else:
        back, back_cb, first_cb = False, CBT.EMPTY, CBT.EMPTY

    if curr_offset + elements_on_page < elements_amount:
        forward_offset = curr_offset + elements_on_page
        last_page_offset = get_offset(elements_amount - 1, max_elements_on_page)
        forward_cb = f"{callback_text}:{forward_offset}{extra}"
        last_cb = f"{callback_text}:{last_page_offset}{extra}"
    else:
        forward, forward_cb, last_cb = False, CBT.EMPTY, CBT.EMPTY

    if back or forward:
        center_text = f"{(curr_offset // max_elements_on_page) + 1}/{math.ceil(elements_amount / max_elements_on_page)}"
        keyboard_obj.row(B("◀️◀️", callback_data=first_cb), B("◀️", callback_data=back_cb),
                         B(center_text, callback_data=CBT.EMPTY),
                         B("▶️", callback_data=forward_cb), B("▶️▶️", callback_data=last_cb))
    return keyboard_obj



def _profile_to_rub(cardinal: Cardinal, amount: float, currency_value) -> float | None:
    """Переводит стоимость оплаченного заказа в рубли."""
    from FunPayAPI.common.enums import Currency

    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return None
    if amount <= 0:
        return 0.0

    code = str(getattr(currency_value, "name", currency_value) or "").upper()
    if "." in code:
        code = code.rsplit(".", 1)[-1]
    if code in ("RUB", "₽", "РУБ", "RUR"):
        return amount
    if code in ("UAH", "₴", "ГРН"):
        rate = currency.get_funpay_uah_rub_rate(getattr(cardinal, "MAIN_CFG", None))
        return amount / rate if rate > 0 else None

    source_currency = getattr(Currency, code, None)
    rub_currency = getattr(Currency, "RUB", None)
    if source_currency is None or rub_currency is None:
        return None
    try:
        rate = float(cardinal.get_exchange_rate(source_currency, rub_currency, min_interval=3600))
        return amount * rate if rate > 0 else None
    except Exception:
        return None


def _get_profile_pending_total(cardinal: Cardinal) -> float:
    """Суммирует оплаченные, но ещё не закрытые продажи со всех страниц."""
    account = cardinal.account
    start_from = None
    locale = None
    subcategories = None
    seen_ids = set()
    total = 0.0

    from FunPayAPI.common.enums import OrderStatuses

    for page_index in range(25):
        try:
            if start_from:
                time.sleep(0.1)
            result = account.get_sales(
                start_from=start_from,
                include_paid=True,
                include_closed=False,
                include_refunded=False,
                locale=locale,
                subcategories=subcategories
            )
        except Exception:
            # Не показываем неполную сумму как достоверную.
            raise

        if isinstance(result, tuple):
            start_from = result[0] if len(result) > 0 else None
            orders = result[1] if len(result) > 1 else []
            locale = result[2] if len(result) > 2 else locale
            subcategories = result[3] if len(result) > 3 else subcategories
        else:
            start_from, orders = None, result or []

        for order in orders or []:
            if getattr(order, "status", None) != OrderStatuses.PAID:
                continue
            order_id = str(getattr(order, "id", "") or "")
            if order_id and order_id in seen_ids:
                continue
            if order_id:
                seen_ids.add(order_id)

            price = getattr(order, "price", None)
            if price is None:
                price = getattr(order, "sum", 0)
            converted = _profile_to_rub(cardinal, price, getattr(order, "currency", None))
            if converted is not None:
                total += converted

        if not start_from:
            break
    return total


def _profile_number(value) -> str:
    try:
        return f"{int(round(float(value))):,}".replace(",", "")
    except (TypeError, ValueError):
        return "0"


# /profile: долгий запрос списка продаж выполняется в фоне, а не в Telegram-обработчике.
_PROFILE_CACHE_TTL_SECONDS = 60
_PROFILE_CACHE = {}
_PROFILE_REFRESHING = set()
_PROFILE_WAITERS = {}
_PROFILE_LOCK = threading.RLock()


def _profile_cache_key(cardinal: Cardinal) -> str:
    account = getattr(cardinal, "account", None)
    account_id = getattr(account, "id", None)
    return str(account_id if account_id is not None else id(cardinal))


def _profile_balance_rub(cardinal: Cardinal, balance_obj=None) -> float | None:
    if balance_obj is None:
        balance_obj = getattr(cardinal, "balance", None)
    if balance_obj is None:
        balance_obj = getattr(getattr(cardinal, "account", None), "balance", None)
    value = getattr(balance_obj, "total_rub", None)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _profile_text_from_data(balance_rub, pending_rub, updated_at) -> str:
    balance_text = _profile_number(balance_rub) if balance_rub is not None else "?"
    pending_text = _profile_number(pending_rub) if pending_rub is not None else "..."
    if updated_at:
        updated = time.strftime("%H:%M:%S", time.localtime(updated_at))
    else:
        updated = "--:--:--"
    return (
        f"<b>Баланс:</b> <code>{balance_text} + {pending_text}</code>\n"
        f"<b>Оновлено:</b> <code>{updated}</code>"
    )


def generate_profile_text(cardinal: Cardinal) -> str:
    """Формирует профиль из кеша; никаких сетевых запросов здесь нет."""
    key = _profile_cache_key(cardinal)
    with _PROFILE_LOCK:
        cached = _PROFILE_CACHE.get(key)
        if cached:
            data = dict(cached)
        else:
            data = None

    if data is not None:
        return _profile_text_from_data(
            data.get("balance_rub"), data.get("pending_rub"), data.get("updated_at")
        )

    # При первом вызове показываем уже имеющийся в памяти баланс. Сумма заказов
    # и время появятся после фонового обновления.
    return _profile_text_from_data(_profile_balance_rub(cardinal), None, None)


def _refresh_profile_worker(cardinal: Cardinal, key: str) -> None:
    """Обновляет баланс и оплаченные продажи в отдельном потоке."""
    try:
        account = cardinal.account
        balance_rub = _profile_balance_rub(cardinal)

        # /api/account/get — один запрос. Не вызываем cardinal.get_balance():
        # он может перебирать публичные лоты и делать много дополнительных запросов.
        try:
            fresh_balance = account.get_api_balance()
            fresh_value = _profile_balance_rub(cardinal, fresh_balance)
            if fresh_value is not None:
                balance_rub = fresh_value
                cardinal.balance = fresh_balance
        except Exception:
            # Если обновить баланс не удалось, используем последний доступный в памяти.
            pass

        pending_rub = _get_profile_pending_total(cardinal)
        new_data = {
            "balance_rub": balance_rub if balance_rub is not None else 0.0,
            "pending_rub": pending_rub,
            "updated_at": time.time(),
        }
        with _PROFILE_LOCK:
            _PROFILE_CACHE[key] = new_data
    except Exception:
        # При ошибке не записываем неполную сумму в кеш как достоверную.
        new_data = None
    finally:
        with _PROFILE_LOCK:
            waiters = _PROFILE_WAITERS.pop(key, [])
            _PROFILE_REFRESHING.discard(key)
            cached = _PROFILE_CACHE.get(key)

        if cached:
            text = _profile_text_from_data(
                cached.get("balance_rub"), cached.get("pending_rub"), cached.get("updated_at")
            )
            for bot, chat_id, message_id in waiters:
                try:
                    bot.edit_message_text(
                        text, chat_id, message_id,
                        parse_mode="HTML", disable_web_page_preview=True
                    )
                except Exception:
                    pass


def request_profile_refresh(cardinal: Cardinal, bot, chat_id: int, message_id: int) -> None:
    """Запускает фоновое обновление /profile, не задерживая ответ команды."""
    key = _profile_cache_key(cardinal)
    now = time.time()
    with _PROFILE_LOCK:
        cached = _PROFILE_CACHE.get(key)
        if cached and now - cached.get("updated_at", 0) < _PROFILE_CACHE_TTL_SECONDS:
            return

        _PROFILE_WAITERS.setdefault(key, []).append((bot, chat_id, message_id))
        if key in _PROFILE_REFRESHING:
            return
        _PROFILE_REFRESHING.add(key)

    threading.Thread(
        target=_refresh_profile_worker,
        args=(cardinal, key),
        daemon=True,
        name=f"profile-refresh-{key}"
    ).start()


def generate_lot_info_text(lot_obj: configparser.SectionProxy) -> str:
    """
    Генерирует текст с информацией о лоте.

    :param lot_obj: секция лота в конфиге автовыдачи.

    :return: сгенерированный текст с информацией о лоте.
    """
    if lot_obj.get("productsFileName") is None:
        file_path = "<b><u>не привязан.</u></b>"  # locale
        products_amount = "<code>∞</code>"
    else:
        file_path = f"<code>storage/products/{lot_obj.get('productsFileName')}</code>"
        if not os.path.exists(f"storage/products/{lot_obj.get('productsFileName')}"):
            with open(f"storage/products/{lot_obj.get('productsFileName')}", "w", encoding="utf-8"):
                pass
        products_amount = Utils.cardinal_tools.count_products(f"storage/products/{lot_obj.get('productsFileName')}")
        products_amount = f"<code>{products_amount}</code>"
    # locale
    message = f"""<b>{escape(lot_obj.name)}</b>\n
<b><i>Текст выдачи:</i></b> <code>{escape(lot_obj["response"])}</code>\n
<b><i>Кол-во товаров: </i></b> {products_amount}\n
<b><i>Файл с товарами: </i></b>{file_path}\n
<i>Обновлено:</i>  <code>{datetime.datetime.now().strftime('%H:%M:%S')}</code>"""
    return message
