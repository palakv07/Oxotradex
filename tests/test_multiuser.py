from src.config import Settings
from src.db import Database
from src.services.user_settings import settings_for_user

def test_tenant_isolation(tmp_path):
    db = Database(db_path=str(tmp_path / "m.db"))
    a = db.create_user("a@x.com", "h")["id"]
    b = db.create_user("b@x.com", "h")["id"]
    db.set_kill_switch(True, a)
    assert db.is_kill_switch_active(a) and not db.is_kill_switch_active(b)
    db.set_kill_switch(True)
    assert db.is_kill_switch_active(b)
    s = settings_for_user(Settings(ALPACA_API_KEY="owner", OPENAI_API_KEY="owner"), db, b)
    assert not s.ALPACA_API_KEY and not s.OPENAI_API_KEY
    db.record_daily_snapshot(1000, 1000, 0, False, user_id=a)
    assert db.get_user_snapshots(a) and not db.get_user_snapshots(b)
