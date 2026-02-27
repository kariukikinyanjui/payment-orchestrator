import os
import base64
import json
import requests
from datetime import datetime
from requests.auth import HTTPBasicAuth
from django.conf import settings

class DarajaAPI:
    def __init__(self):
        self.env = os.environ.get('DARAJA_ENVIRONMENT', 'sandbox')
        self.base_url = "https://sandbox.safaricom.co.ke" if self.env == 'sandbox' else "https://api.safaricom.co.ke"
        self.consumer_key = os.environ.get('DARAJA_CONSUMER_KEY')
        self.consumer_secret = os.environ.get('DARAJA_CONSUMER_SECRET')
        self.shortcode = os.environ.get('DARAJA_BUSINESS_SHORTCODE')
        self.passkey = os.environ.get('DARAJA_PASSKEY')
        self.callback_url = os.environ.get('DARAJA_CALLBACK_URL')

    def get_access_token(self) -> str:
        """Authenticates with Daraja and retrieves the OAuth token."""
        api_url = f"{self.base_url}/oauth/v1/generate?grant_type=client_credentials"
        
        try:
            response = requests.get(
                api_url, 
                auth=HTTPBasicAuth(self.consumer_key, self.consumer_secret),
                timeout=10 # Intentionally keeping timeout short for our chaos testing later
            )
            response.raise_for_status()
            return response.json()['access_token']
        except requests.exceptions.RequestException as e:
            # In Phase 1, this will fail synchronously. 
            # In Phase 2, AWS Step Functions will handle this retry logic.
            raise Exception(f"Failed to get Daraja Access Token: {str(e)}")

    def initiate_stk_push(self, phone_number: str, amount: int, account_reference: str, transaction_desc: str) -> dict:
        """Triggers the M-Pesa Express prompt on the user's phone."""
        access_token = self.get_access_token()
        api_url = f"{self.base_url}/mpesa/stkpush/v1/processrequest"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        # Generate the required timestamp and password
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        password_str = f"{self.shortcode}{self.passkey}{timestamp}"
        password = base64.b64encode(password_str.encode()).decode('utf-8')

        payload = {
            "BusinessShortCode": self.shortcode,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": amount,
            "PartyA": phone_number,
            "PartyB": self.shortcode,
            "PhoneNumber": phone_number,
            "CallBackURL": self.callback_url,
            "AccountReference": account_reference,
            "TransactionDesc": transaction_desc
        }

        try:
            response = requests.post(api_url, json=payload, headers=headers, timeout=15)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"STK Push Failed: {str(e)}")
