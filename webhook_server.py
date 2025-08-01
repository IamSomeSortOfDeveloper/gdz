from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import json
from typing import Dict, Any

from utils.payment_service import (
    verify_webhook_signature,
    process_payment_notification,
    process_payment_check,
    process_payment_fail
)

def create_webhook_app(database):
    app = FastAPI()

    @app.get('/')
    async def webhook_health():
        return {"status": "ok"}

    @app.post('/cloudpayments/notification')
    async def payment_notification(request: Request):
        """
        Pay уведомление - отправляется после успешной оплаты
        """
        try:
            # Получаем raw body для проверки подписи
            body = await request.body()
            
            # CloudPayments отправляет два заголовка:
            # Content-HMAC - из URL encoded параметров  
            # X-Content-HMAC - из URL decoded параметров
            content_hmac = request.headers.get('Content-HMAC', '')
            x_content_hmac = request.headers.get('X-Content-HMAC', '')
            
            print(f"=== Payment Notification ===")
            print(f"Content-HMAC: {content_hmac}")
            print(f"X-Content-HMAC: {x_content_hmac}")
            print(f"Body: {body.decode('utf-8', errors='ignore')}")
            
            # Проверяем подпись - пробуем оба варианта
            signature_valid = False
            if content_hmac:
                signature_valid = verify_webhook_signature(body, content_hmac)
                print(f"Content-HMAC verification: {signature_valid}")
                
            if not signature_valid and x_content_hmac:
                signature_valid = verify_webhook_signature(body, x_content_hmac)  
                print(f"X-Content-HMAC verification: {signature_valid}")
                
            if (content_hmac or x_content_hmac) and not signature_valid:
                print("❌ Обе подписи не прошли проверку!")
                return JSONResponse(
                    content={"code": 1, "message": "Invalid signature"},
                    status_code=400
                )
            print("✅ Подпись проверена успешно")
            
            form_data = await request.form()
            raw_data = dict(form_data)
            
            print(f"Parsed data: {raw_data}")
            
            result = await process_payment_notification(raw_data, database)
            
            print(f"Processing result: {result}")
            
            return JSONResponse(content=result)
            
        except Exception as e:
            print(f"❌ Ошибка обработки Pay уведомления: {e}")
            import traceback
            traceback.print_exc()
            
            return JSONResponse(
                content={"code": 1, "message": str(e)},
                status_code=500
            )

    @app.post('/cloudpayments/check')
    async def payment_check(request: Request):
        """
        Check уведомление - отправляется перед проведением платежа для проверки
        """
        try:
            body = await request.body()
            signature = request.headers.get('Content-HMAC') or request.headers.get('X-Content-HMAC', '')
            
            print(f"=== Payment Check ===")
            print(f"Body: {body.decode('utf-8', errors='ignore')}")
            
            if signature:
                signature_valid = verify_webhook_signature(body, signature)
                if not signature_valid:
                    return JSONResponse(
                        content={"code": 10, "message": "Invalid signature"},
                        status_code=400
                    )
            
            form_data = await request.form()
            account_id = form_data.get('AccountId')
            amount = float(form_data.get('Amount', 0))
            
            print(f"Check for AccountId: {account_id}, Amount: {amount}")
            
            result = await process_payment_check(account_id, amount, database)
            
            return JSONResponse(content=result)
                
        except Exception as e:
            print(f"❌ Ошибка Payment Check: {e}")
            return JSONResponse(
                content={"code": 10, "message": str(e)},
                status_code=500
            )

    @app.post('/cloudpayments/fail')
    async def payment_fail(request: Request):
        """
        Fail уведомление - отправляется при неуспешной оплате
        """
        try:
            body = await request.body()
            signature = request.headers.get('Content-HMAC') or request.headers.get('X-Content-HMAC', '')
            
            print(f"=== Payment Fail ===")
            print(f"Body: {body.decode('utf-8', errors='ignore')}")
            
            if signature:
                signature_valid = verify_webhook_signature(body, signature)
                if not signature_valid:
                    return JSONResponse(
                        content={"code": 1, "message": "Invalid signature"},
                        status_code=400
                    )
            
            form_data = await request.form()
            raw_data = dict(form_data)
            
            result = await process_payment_fail(raw_data, database)
            
            return JSONResponse(content=result)
            
        except Exception as e:
            print(f"❌ Ошибка Payment Fail: {e}")
            return JSONResponse(
                content={"code": 1, "message": str(e)},
                status_code=500
            )

    return app