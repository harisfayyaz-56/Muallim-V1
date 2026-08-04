import os
import firebase_admin
from firebase_admin import credentials
from django.apps import AppConfig
from django.conf import settings

class NotificationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'notifications'

    def ready(self):
        # Prevent double initialization by auto-reloader in development
        if not firebase_admin._apps:
            credentials_path = getattr(settings, 'FIREBASE_CREDENTIALS_PATH', None)
            if credentials_path and os.path.exists(credentials_path):
                try:
                    cred = credentials.Certificate(credentials_path)
                    firebase_admin.initialize_app(cred)
                    print(" [NOTIFICATION] Firebase Admin SDK successfully initialized.")
                except Exception as e:
                    print(f" [NOTIFICATION] Error initializing Firebase Admin SDK: {e}")
            else:
                # Attempt default credentials initialization
                try:
                    firebase_admin.initialize_app()
                    print(" [NOTIFICATION] Firebase Admin SDK initialized with default credentials.")
                except Exception as e:
                    print(" [NOTIFICATION] Firebase credentials JSON file not found. Push notifications will run in mock/silent mode.")
