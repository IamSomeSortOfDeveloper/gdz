from aiogram.fsm.state import StatesGroup, State
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from database.Database import Database
from aiogram import Router, F
from config import (
    bot, email_request_text, success_pay_text, 
    success_recurring_pay_text, subscription_payment_text
)
from keyboards.keyboards import keyboard_email_required, url_payment_keyboard, otmena_pay
from utils.payment_service import create_subscription_payment_link
import re

router = Router()

class PaymentStates(StatesGroup):
    waiting_email = State()

@router.callback_query(F.data == "sub_pay")
async def sub_pay_direct(callback: CallbackQuery, database: Database, state: FSMContext):
    await database.update_state_user(callback.from_user.id, "sub_pay")
    await state.clear()

    user_email = await database.get_user_email(callback.from_user.id)
    
    if not user_email:
        await callback.message.edit_text(
            text=email_request_text,
            reply_markup=keyboard_email_required(),
            parse_mode="HTML"
        )
        await state.set_state(PaymentStates.waiting_email)
        await callback.answer()
        return
    
    try:
        payment_url = await create_subscription_payment_link(
            user_id=str(callback.from_user.id),
            email=user_email,
            amount=199.0,
            description="Подписка с автопродлением",
            months=1
        )
        
        await callback.message.edit_text(
            text=subscription_payment_text,
            reply_markup=url_payment_keyboard(payment_url),
            parse_mode="HTML"
        )
        
    except Exception as e:
        await callback.message.edit_text(
            text=f"❌ Ошибка создания ссылки на оплату: {str(e)}",
            reply_markup=otmena_pay()
        )
    
    await callback.answer()

@router.message(PaymentStates.waiting_email)
async def process_email(message: Message, state: FSMContext, database: Database):
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    if not re.match(email_pattern, message.text):
        await message.reply("❌ Некорректный email. Попробуйте еще раз.")
        return
    
    await database.update_user_email(message.from_user.id, message.text)
    
    try:
        payment_url = await create_subscription_payment_link(
            user_id=str(message.from_user.id),
            email=message.text,
            amount=199.0,
            description="Подписка с автопродлением",
            months=1
        )
        
        await message.answer(
            text=subscription_payment_text,
            reply_markup=url_payment_keyboard(payment_url),
            parse_mode="HTML"
        )
        
    except Exception as e:
        await message.answer(
            text=f"❌ Ошибка создания ссылки на оплату: {str(e)}",
            reply_markup=otmena_pay()
        )
    
    await state.clear()