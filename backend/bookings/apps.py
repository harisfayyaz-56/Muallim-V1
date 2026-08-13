from django.apps import AppConfig


class BookingsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'bookings'

    def ready(self):
        import os
        import threading
        # Ensure scheduler runs once and only inside the main server process (not reloaders)
        if os.environ.get('RUN_MAIN') == 'true' or os.environ.get('DEBUG') != 'True':
            threading.Thread(target=self.start_reminder_scheduler, daemon=True).start()

    def start_reminder_scheduler(self):
        import time
        from django.core.management import call_command
        import logging
        
        logger = logging.getLogger(__name__)
        logger.info("[Scheduler] Background booking reminder thread started.")
        
        time.sleep(10)  # Wait for DB/migrations to initialize
        
        while True:
            try:
                call_command('send_booking_reminders')
            except Exception as e:
                logger.error(f"[Scheduler] Error running send_booking_reminders: {e}", exc_info=True)
            try:
                call_command('expire_pending_bookings')
            except Exception as e:
                logger.error(f"[Scheduler] Error running expire_pending_bookings: {e}", exc_info=True)
            time.sleep(60)  # Run every minute
