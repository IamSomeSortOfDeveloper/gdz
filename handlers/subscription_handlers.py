from aiogram.types import CallbackQuery
from database.Database import Database
from aiogram import Router, F
from config import (
    bot, manage_subscription_text, subscription_cancelled_text, 
    subscription_activated_text
)
from keyboards.keyboards import keyboard_subpay, keyboard_manage_subscription, otmena_pay, url_payment_keyboard
from utils.payment_service import (
    cancel_subscription,
    create_subscription_payment_link
)
from datetime import datetime

router = Router()

@router.callback_query(F.data == "manage_subscription")
async def manage_subscription(callback: CallbackQuery, database: Database):
    subscription = await database.get_user_subscription(callback.from_user.id)
    
    if not subscription:
        await callback.message.edit_text(
            text="❌ У вас нет активной подписки",
            reply_markup=keyboard_subpay()
        )
        await callback.answer()
        return
    
    next_payment = datetime.fromtimestamp(subscription.time_sub).strftime("%d.%m.%Y")
    
    text = manage_subscription_text.format(next_payment=next_payment)
    
    await callback.message.edit_text(
        text=text,
        reply_markup=keyboard_manage_subscription(subscription.is_recurring),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "cancel_recurring")
async def cancel_recurring(callback: CallbackQuery, database: Database):
    subscription = await database.get_user_subscription(callback.from_user.id)
    
    if not subscription or not subscription.subscription_id:
        await callback.message.edit_text(
            text="❌ Подписка не найдена",
            reply_markup=otmena_pay()
        )
        await callback.answer()
        return
    
    await callback.message.edit_text("⏳ Отменяем автопродление...")
    
    try:
        result = await cancel_subscription(subscription.subscription_id)
        
        if result.get("Success"):
            await database.cancel_user_subscription(callback.from_user.id)
            
            end_date = datetime.fromtimestamp(subscription.time_sub).strftime("%d.%m.%Y")
            
            await callback.message.edit_text(
                text=f"❌ Автопродление отключено\n\nПодписка будет действовать до {end_date}",
                reply_markup=keyboard_manage_subscription(False),
                parse_mode="HTML"
            )
        else:
            await callback.message.edit_text(
                text=f"❌ Ошибка: {result.get('Message')}",
                reply_markup=keyboard_manage_subscription(True)
            )
            
    except Exception as e:
        await callback.message.edit_text(
            text=f"❌ Ошибка: {str(e)}",
            reply_markup=keyboard_manage_subscription(True)
        )
    
    await callback.answer()
    

@router.callback_query(F.data == "enable_recurring")
async def enable_recurring(callback: CallbackQuery, database: Database):
    user_email = await database.get_user_email(callback.from_user.id)
    
    if not user_email:
        user_email = f"user_{callback.from_user.id}@telegram.bot"
    
    try:
        payment_url = await create_subscription_payment_link(
            user_id=str(callback.from_user.id),
            email=user_email,
            amount=199.0,
            description="Включение автопродления подписки",
            months=1
        )
        
        await callback.message.edit_text(
            text="🔄 Включить автопродление\n\nНажмите кнопку для настройки автопродления:",
            reply_markup=url_payment_keyboard(payment_url),
            parse_mode="HTML"
        )
        
    except Exception as e:
        await callback.message.edit_text(
            text=f"❌ Ошибка: {str(e)}",
            reply_markup=keyboard_manage_subscription(False)
        )
    
    await callback.answer()

@router.callback_query(F.data == "payment_history")
async def payment_history(callback: CallbackQuery, database: Database):
    await callback.message.edit_text(
        text="📊 История платежей будет доступна в следующих обновлениях",
        reply_markup=keyboard_manage_subscription(False)
    )
    await callback.answer()