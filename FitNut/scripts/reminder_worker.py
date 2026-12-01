"""Run independently of Flask: python scripts/reminder_worker.py [--once]."""
from pathlib import Path
import sys
import time
import logging
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import app
from reminders import check_due_reminders
logging.basicConfig(level=logging.INFO)
while True:
    try:
        with app.app_context():
            check_due_reminders()
        if '--once' in sys.argv:
            break
    except Exception:
        logging.exception('Reminder scan failed; retrying on next scan')
        if '--once' in sys.argv:
            raise
    time.sleep(30)
