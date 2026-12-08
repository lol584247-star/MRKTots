import asyncio
import uuid
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, FSInputFile
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# Загружаем переменные из .env
load_dotenv()

# ================= НАСТРОЙКИ =================
BOT_TOKEN = os.getenv("BOT_TOKEN") # Берем токен из .env
BOT_LINK = "https://t.me/RubUpDealsApp" 
SUPPORT_USERNAME = "skupmrkt"
CHAT_ID = -1005915231902 

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ================= ХРАНИЛИЩА =================
user_wallets = {}
user_cards = {}
deals_db = {} 

# ================= ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ =================
async def safe_delete(chat_id, msg_id):
    if msg_id:
        try:
            await bot.delete_message(chat_id, msg_id)
        except Exception:
            pass

# ================= ПРОВЕРКА УЧАСТНИКА =================
async def is_member(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=CHAT_ID, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception:
        return False

def check_membership(func):
    async def wrapper(message: Message, *args, **kwargs):
        if not await is_member(message.from_user.id):
            await message.answer("⛔️ Доступ только для участников нашего чата.")
            return
        return await func(message, *args, **kwargs)
    return wrapper

# ================= СОСТОЯНИЯ =================
class Form(StatesGroup):
    waiting_stars_amount = State()
    waiting_description = State()
    waiting_gram_wallet = State()
    waiting_card_details = State()
    waiting_card_currency = State()
    waiting_card_amount = State()

# ================= КЛАВИАТУРЫ =================
def main_menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎁 Создать сделку")],
            [KeyboardButton(text="👤 Профиль")],
            [KeyboardButton(text="💵 Вывод"), KeyboardButton(text="💳 Реквизиты")],
            [KeyboardButton(text="👥 Рефералы"), KeyboardButton(text="🗣 Язык")],
            [KeyboardButton(text="📞 Поддержка")],
        ],
        resize_keyboard=True
    )

def back_menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="⬅️ Назад")]],
        resize_keyboard=True
    )

# ================= ОСНОВНЫЕ ОБРАБОТЧИКИ =================
@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    args = message.text.split()
    
    if len(args) == 1:
        if not await is_member(message.from_user.id):
            await message.answer("⛔️ Доступ только для участников нашего чата.")
            return

    if len(args) > 1:
        deal_id = args[1]
        deal = deals_db.get(deal_id)
        
        if not deal:
            await message.answer("❌ Сделка не найдена или уже была удалена.")
            return
            
        if deal["creator_id"] == message.from_user.id:
            await message.answer(
                f"Ой, ссылка на сделку:\n{BOT_LINK}?start={deal_id}",
                reply_markup=back_menu_kb()
            )
            return
            
        deal["buyer_id"] = message.from_user.id
        
        seller_id = deal["creator_id"]
        currency = deal["currency"]
        
        req_text = "Реквизиты не найдены."
        if currency in ["RUB", "KZT", "UAH", "BYN", "AZN", "AMD", "EUR", "UZS"]:
            card = user_cards.get(seller_id)
            if card:
                req_text = f"💳 Перевод на карту ({currency})\nНомер: <code>{card}</code>"
        elif currency == "⭐":
            req_text = "Оплата звездами происходит автоматически."
            
        deal_text = (
            f"<b>Сделка #{deal_id}:</b>\n\n"
            f"Сумма: {deal['amount']}.0 {currency}\n"
            f"Описание: {deal['desc']}\n\n"
            f"<b>Реквизиты для оплаты:</b>\n"
            f"{req_text}\n\n"
            f"<i>После успешной оплаты статус сделки изменится, и продавец получит уведомление о вашей успешной оплате!</i>"
        )
        
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="📞 Поддержка", url=f"https://t.me/{SUPPORT_USERNAME}")]
            ]
        )
        await message.answer(deal_text, reply_markup=kb, parse_mode="HTML")
        
        try:
            await bot.send_message(
                chat_id=seller_id,
                text=(
                    f"<b>@{message.from_user.username} ({message.from_user.id})</b>\n"
                    f"присоединился к сделке <b>#{deal_id}</b>!\n"
                    f"Успешных сделок: 0\n\n"
                    f"⚠️ Не передавайте товар на @{SUPPORT_USERNAME}, пока бот не уведомит покупателя об оплате!"
                ),
                parse_mode="HTML"
            )
        except Exception:
            pass
        
    else:
        text = (
            "✅ Bot • Официальная\n"
            "OTC-платформа\n\n"
            "🛡 Мы предоставляем полностью автоматизированный сервис гаранта\n"
            "для безопасного обмена цифровыми активами.\n\n"
            "💬 Поддержка: @sup_deal"
        )
        # Отправляем баннер вместо гифки
        try:
            banner = FSInputFile("banner.jpg")
            await message.answer_photo(photo=banner, caption=text, reply_markup=main_menu_kb(), parse_mode="HTML")
        except:
            await message.answer(text, reply_markup=main_menu_kb())

# --- Создание сделки ---
@dp.message(F.text == "🎁 Создать сделку")
async def btn_create_deal(message: Message, state: FSMContext):
    await state.clear()
    try:
        banner = FSInputFile("banner.jpg")
        await message.answer_photo(photo=banner, caption="Выберите валюту сделки:")
    except:
        await message.answer("Выберите валюту сделки:")

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💎 GRAM", callback_data="pay_gram")],
            [InlineKeyboardButton(text="💳 Карта", callback_data="pay_card")],
            [InlineKeyboardButton(text="⭐ Звёзды", callback_data="pay_stars")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_main")]
        ]
    )
    await message.answer("Выберите валюту:", reply_markup=kb)

# ... (Остальной код для stars, card, gram, описания, профиля, реквизитов, рефералов и т.д. остается таким же, 
# но везде, где был FSInputFile("spin.gif") и т.д., заменяем на FSInputFile("banner.jpg"))
