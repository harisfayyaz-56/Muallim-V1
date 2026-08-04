import firebase_admin
from firebase_admin import messaging
from .models import FCMDevice

def send_push_notification(user, title, body, data=None):
    """
    Sends a push notification to all registered FCM devices of a specific user.
    """
    if data is None:
        data = {}
        
    # Ensure all values in data dictionary are strings (FCM requirement)
    data = {str(k): str(v) for k, v in data.items()}

    devices = FCMDevice.objects.filter(user=user)
    if not devices.exists():
        print(f"[NOTIFICATION] No devices registered for user: {user.username}")
        return

    if not firebase_admin._apps:
        print("[NOTIFICATION] Firebase Admin SDK is not initialized. Skipping push.")
        return

    tokens = [device.fcm_token for device in devices]
    
    messages = [
        messaging.Message(
            notification=messaging.Notification(
                title=title,
                body=body,
            ),
            data=data,
            token=token,
        )
        for token in tokens
    ]

    try:
        response = messaging.send_each(messages)
        print(f"[NOTIFICATION] Multicast send summary: success={response.success_count}, failure={response.failure_count}")
        
        # Clean up stale/invalid tokens
        if response.failure_count > 0:
            for idx, resp in enumerate(response.responses):
                if not resp.success:
                    # Token no longer active or valid
                    stale_token = tokens[idx]
                    print(f"[NOTIFICATION] Deleting inactive token from DB: {stale_token[:30]}...")
                    FCMDevice.objects.filter(fcm_token=stale_token).delete()
                    
    except Exception as e:
        print(f"[NOTIFICATION] Exception occurred during multicast send: {e}")
