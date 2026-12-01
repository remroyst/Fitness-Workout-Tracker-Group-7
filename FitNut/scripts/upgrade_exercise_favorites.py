from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import app
from db import execute, get_db
with app.app_context():
    execute("""CREATE TABLE IF NOT EXISTS exercise_favorites (
        user_id INT NOT NULL, exercise_slug VARCHAR(64) NOT NULL,
        PRIMARY KEY(user_id, exercise_slug),
        FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""")
    get_db().commit()
print('Exercise favorites ready.')
