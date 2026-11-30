from django.conf import settings
import requests
from decimal import Decimal,ROUND_HALF_UP



def to_kobo(amount):
    # COVERT AMOUNT TO KOBO FOR PAYSTACK
    kobo = (Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(kobo)


def initialize_payment(email,amount,reference):

    amount_kobo = to_kobo(amount)
    endpoint = "https://api.paystack.co/transaction/initialize"

    headers = {
        "Authorization" : f"Bearer {settings.PAYSTACK_TEST_SECRET_KEY}",
        "Content-Type" : "application/json"
    }

    data = {
        "email" : email,
        "amount" : amount_kobo,
        "reference" : reference,
        "callback_url": "http://127.0.0.1:8000/payment/verify/"
    }

    response = requests.post(endpoint,headers=headers,json=data,timeout=10)
    result = response.json()

    if result.get("status"):
        return result["data"]["authorization_url"]
    raise Exception(result.get("message", "Paystack initialization failed"))



def verify_payment(reference):

    endpoint = f"https://api.paystack.co/transaction/verify/{reference}"

    headers = {
        "Authorization": f"Bearer {settings.PAYSTACK_TEST_SECRET_KEY}"
    }

    response = requests.get(endpoint,headers=headers,timeout=10)
    result = response.json()

    if result.get("status"):
        return result["data"]
    raise Exception(result.get("message", "Paystack Verification failed"))
