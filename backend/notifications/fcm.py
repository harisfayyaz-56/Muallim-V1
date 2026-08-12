import firebase_admin
from firebase_admin import messaging
from .models import FCMDevice

def send_push_notification(user, title, body, data=None):
    """
    Sends a push notification to all registered FCM devices of a specific user.

    Uses HIGH priority Android config and a dedicated notification channel so
    that messages are delivered regardless of whether the app is in the
    foreground, background, or terminated.
    """
    if data is None:
        data = {}

    # Ensure all values in the data payload are strings (FCM requirement)
    data = {str(k): str(v) for k, v in data.items()}

    devices = FCMDevice.objects.filter(user=user)
    if not devices.exists():
        print(f"[NOTIFICATION] No FCM devices registered for user: {user.username}. Skipping push.")
        return

    if not firebase_admin._apps:
        print("[NOTIFICATION] Firebase Admin SDK is not initialized. Skipping push.")
        return

    tokens = [device.fcm_token for device in devices]
    print(f"[NOTIFICATION] Sending push to {len(tokens)} device(s) for user: {user.username} | title='{title}'")

    messages = [
        messaging.Message(
            notification=messaging.Notification(
                title=title,
                body=body,
            ),
            data=data,
            token=token,
            # Android: HIGH priority ensures delivery in Doze/background mode.
            # channel_id must match a channel registered in the mobile app.
            android=messaging.AndroidConfig(
                priority="high",
                notification=messaging.AndroidNotification(
                    channel_id="muallim_default",
                    sound="default",
                    priority="high",
                ),
            ),
            # APNs (iOS): critical sound and badge for reliable delivery
            apns=messaging.APNSConfig(
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        sound="default",
                        badge=1,
                    )
                )
            ),
        )
        for token in tokens
    ]

    try:
        response = messaging.send_each(messages)
        print(
            f"[NOTIFICATION] FCM send_each result: "
            f"success={response.success_count}, failure={response.failure_count}"
        )

        # Log per-token results and clean up stale/invalid tokens
        for idx, resp in enumerate(response.responses):
            token_preview = tokens[idx][:40] + "..."
            if resp.success:
                print(f"[NOTIFICATION] Token OK: {token_preview}")
            else:
                error = resp.exception
                print(f"[NOTIFICATION] Token FAILED: {token_preview} | error={error}")
                # Only delete token if FCM explicitly says it is invalid/not-registered
                error_code = getattr(error, 'code', None) or getattr(getattr(error, 'cause', None), 'code', None)
                if error_code in (
                    'registration-token-not-registered',
                    'invalid-registration-token',
                ):
                    print(f"[NOTIFICATION] Removing stale token from DB: {token_preview}")
                    FCMDevice.objects.filter(fcm_token=tokens[idx]).delete()

    except Exception as e:
        print(f"[NOTIFICATION] Exception during send_each: {type(e).__name__}: {e}")

