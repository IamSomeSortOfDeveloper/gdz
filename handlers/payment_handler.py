from aiogram.fsm.state import StatesGroup, State
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from database.Database import Database
from aiogram import Router, F
from config import (
    bot, email_request_text, success_pay_text, 
    success_recurring_pay_text
)
import keyboards as keyb
from utils.payment_service import create_subscription_payment_link
import re

router = Router()

class PaymentStates(StatesGroup):
    waiting_email = State()

@router.callback_query(F.data == "one_time_payment")
async def one_time_payment(callback: CallbackQuery, database: Database):
    user_email = await database.get_user_email(callback.from_user.id)
    
    if not user_email:
        await callback.message.edit_text(
            text=email_request_text,
            reply_markup=keyb.keyboard_email_request(),
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    try:
        payment_url = await create_subscription_payment_link(
            user_id=str(callback.from_user.id),
            email=user_email,
            amount=299.0,
            description="Подписка на 1 месяц (разовый платеж)",
            months=1
        )
        
        await callback.message.edit_text(
            text="💳 Нажмите кнопку ниже для оплаты:",
            reply_markup=keyb.url_payment_keyboard(payment_url),
            parse_mode="HTML"
        )
        
    except Exception as e:
        await callback.message.edit_text(
            text=f"❌ Ошибка создания ссылки на оплату: {str(e)}",
            reply_markup=keyb.otmena_pay()
        )
    
    await callback.answer()

@router.callback_query(F.data == "recurring_payment")
async def recurring_payment(callback: CallbackQuery, database: Database, state: FSMContext):
    user_email = await database.get_user_email(callback.from_user.id)
    
    if not user_email:
        await callback.message.edit_text(
            text=email_request_text,
            reply_markup=keyb.keyboard_email_request(),
            parse_mode="HTML"
        )
        await state.set_state(PaymentStates.waiting_email)
        await state.update_data(payment_type="recurring")
        await callback.answer()
        return
    
    try:
        payment_url = await create_subscription_payment_link(
            user_id=str(callback.from_user.id),
            email=user_email,
            amount=299.0,
            description="Подписка с автопродлением",
            months=1
        )
        
        await callback.message.edit_text(
            text="🔄 Подписка с автопродлением\n\n💳 Нажмите кнопку ниже для оплаты:",
            reply_markup=keyb.url_payment_keyboard(payment_url),
            parse_mode="HTML"
        )
        
    except Exception as e:
        await callback.message.edit_text(
            text=f"❌ Ошибка создания ссылки на оплату: {str(e)}",
            reply_markup=keyb.otmena_pay()
        )
    
    await callback.answer()

@router.callback_query(F.data == "skip_email")
async def skip_email(callback: CallbackQuery, state: FSMContext):
    user_data = await state.get_data()
    payment_type = user_data.get("payment_type", "one_time")
    
    try:
        payment_url = await create_subscription_payment_link(
            user_id=str(callback.from_user.id),
            email=f"user_{callback.from_user.id}@telegram.bot",
            amount=299.0,
            description=f"Подписка {'с автопродлением' if payment_type == 'recurring' else 'на 1 месяц'}",
            months=1
        )
        
        text = "🔄 Подписка с автопродлением\n\n💳 Нажмите кнопку ниже для оплаты:" if payment_type == "recurring" else "💳 Нажмите кнопку ниже для оплаты:"
        
        await callback.message.edit_text(
            text=text,
            reply_markup=keyb.url_payment_keyboard(payment_url),
            parse_mode="HTML"
        )
        
    except Exception as e:
        await callback.message.edit_text(
            text=f"❌ Ошибка создания ссылки на оплату: {str(e)}",
            reply_markup=keyb.otmena_pay()
        )
    
    await state.clear()
    await callback.answer()

@router.message(PaymentStates.waiting_email)
async def process_email(message: Message, state: FSMContext, database: Database):
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    if not re.match(email_pattern, message.text):
        await message.reply("❌ Некорректный email. Попробуйте еще раз или нажмите 'Пропустить'")
        return
    
    await database.update_user_email(message.from_user.id, message.text)
    
    user_data = await state.get_data()
    payment_type = user_data.get("payment_type", "one_time")
    
    try:
        payment_url = await create_subscription_payment_link(
            user_id=str(message.from_user.id),
            email=message.text,
            amount=299.0,
            description=f"Подписка {'с автопродлением' if payment_type == 'recurring' else 'на 1 месяц'}",
            months=1
        )
        
        text = "🔄 Подписка с автопродлением\n\n💳 Нажмите кнопку ниже для оплаты:" if payment_type == "recurring" else "💳 Нажмите кнопку ниже для оплаты:"
        
        await message.answer(
            text=text,
            reply_markup=keyb.url_payment_keyboard(payment_url),
            parse_mode="HTML"
        )
        
    except Exception as e:
        await message.answer(
            text=f"❌ Ошибка создания ссылки на оплату: {str(e)}",
            reply_markup=keyb.otmena_pay()
        )
    
    await state.clear()