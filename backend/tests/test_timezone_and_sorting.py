import os
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# backend/ を import パスに追加
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests")

from app.database import Base  # noqa: E402
from app.models import Item, ItemHistory, Task, TaskHistory, User  # noqa: E402
from app.routers import items as items_router  # noqa: E402
from app.routers import tasks as tasks_router  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.time_utils import jst_today, to_jst  # noqa: E402


class TimezoneAndSortingTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )
        self.db = self.SessionLocal()

        self.user = User(
            username="testuser",
            email="tz@example.com",
            password_hash=hash_password("testpass123"),
        )
        self.db.add(self.user)
        self.db.commit()
        self.db.refresh(self.user)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_jst_today_handles_utc_jst_date_boundary(self):
        # UTC 2026-05-01 14:59:59 -> JST 2026-05-01 23:59:59
        before_midnight_jst = datetime(2026, 5, 1, 14, 59, 59, tzinfo=timezone.utc)
        self.assertEqual(jst_today(before_midnight_jst), date(2026, 5, 1))

        # UTC 2026-05-01 15:00:00 -> JST 2026-05-02 00:00:00
        midnight_jst = datetime(2026, 5, 1, 15, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(jst_today(midnight_jst), date(2026, 5, 2))

        # UTC 2026-05-01 23:59:59 -> JST 2026-05-02 08:59:59
        morning_jst = datetime(2026, 5, 1, 23, 59, 59, tzinfo=timezone.utc)
        self.assertEqual(jst_today(morning_jst), date(2026, 5, 2))

    def test_get_tasks_filters_by_jst_date_during_utc_day_lag(self):
        # UTCでは 2026-05-01 16:00:00 だが、JSTでは 2026-05-02 01:00:00
        fixed_utc = datetime(2026, 5, 1, 16, 0, 0, tzinfo=timezone.utc)

        t_yesterday_jst = Task(
            user_id=self.user.id,
            title="JSTでは期限切れ（5/1）",
            frequency_days=7,
            next_due_date=date(2026, 5, 1),
        )
        t_today_jst = Task(
            user_id=self.user.id,
            title="JSTでは今日期限（5/2）",
            frequency_days=7,
            next_due_date=date(2026, 5, 2),
        )
        t_tomorrow_jst = Task(
            user_id=self.user.id,
            title="JSTでは明日期限（5/3）",
            frequency_days=7,
            next_due_date=date(2026, 5, 3),
        )
        self.db.add_all([t_yesterday_jst, t_today_jst, t_tomorrow_jst])
        self.db.commit()

        with patch("app.time_utils.utc_now", return_value=fixed_utc):
            overdue_res = tasks_router.get_tasks(
                current_user=self.user,
                db=self.db,
                paging=(1, 20),
                category=None,
                due_within_days=None,
                due_before=None,
                overdue_only=True,
                is_completed=None,
            )
            due_today_res = tasks_router.get_tasks(
                current_user=self.user,
                db=self.db,
                paging=(1, 20),
                category=None,
                due_within_days=0,
                due_before=None,
                overdue_only=False,
                is_completed=None,
            )

        self.assertEqual(
            [t.title for t in overdue_res.tasks],
            ["JSTでは期限切れ（5/1）"],
        )
        self.assertEqual(
            [t.title for t in due_today_res.tasks],
            ["JSTでは期限切れ（5/1）", "JSTでは今日期限（5/2）"],
        )

    def test_complete_task_calculates_next_due_date_in_jst(self):
        # UTCでは 2026-05-01 16:00:00 だが、JSTでは 2026-05-02 01:00:00
        fixed_utc = datetime(2026, 5, 1, 16, 0, 0, tzinfo=timezone.utc)

        task = Task(
            user_id=self.user.id,
            title="掃除機をかける",
            frequency_days=7,
            next_due_date=date(2026, 5, 1),
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)

        with patch("app.routers.tasks.utc_now", return_value=fixed_utc):
            res = tasks_router.complete_task(
                task_id=task.id,
                current_user=self.user,
                db=self.db,
            )

        # JST 2026-05-02 + 7日 = 2026-05-09（UTC基準の2026-05-08にならないこと）
        self.assertEqual(res.task.next_due_date, date(2026, 5, 9))
        history = self.db.query(TaskHistory).filter(TaskHistory.task_id == task.id).one()
        self.assertEqual(to_jst(history.executed_at).date(), date(2026, 5, 2))

    def test_get_tasks_orders_due_dates_before_nulls(self):
        # IDが最も小さいタスクを next_due_date=None で作成（SQLiteのデフォルトだと先頭に来るケース）
        t_none_1 = Task(
            user_id=self.user.id,
            title="期限未設定1",
            frequency_days=7,
            next_due_date=None,
        )
        t_future = Task(
            user_id=self.user.id,
            title="未来期限",
            frequency_days=7,
            next_due_date=date(2026, 5, 10),
        )
        t_overdue = Task(
            user_id=self.user.id,
            title="期限切れ",
            frequency_days=7,
            next_due_date=date(2026, 5, 1),
        )
        t_none_2 = Task(
            user_id=self.user.id,
            title="期限未設定2",
            frequency_days=7,
            next_due_date=None,
        )
        t_today = Task(
            user_id=self.user.id,
            title="今日期限",
            frequency_days=7,
            next_due_date=date(2026, 5, 2),
        )
        self.db.add_all([t_none_1, t_future, t_overdue, t_none_2, t_today])
        self.db.commit()

        res = tasks_router.get_tasks(
            current_user=self.user,
            db=self.db,
            paging=(1, 20),
            category=None,
            due_within_days=None,
            due_before=None,
            overdue_only=False,
            is_completed=None,
        )

        self.assertEqual(
            [t.title for t in res.tasks],
            ["期限切れ", "今日期限", "未来期限", "期限未設定1", "期限未設定2"],
        )

    def test_item_consume_and_restock_record_utc_executed_at(self):
        fixed_utc = datetime(2026, 5, 1, 16, 30, 0, tzinfo=timezone.utc)
        item = Item(
            user_id=self.user.id,
            name="ティッシュ",
            current_stock=5,
            alert_threshold=2,
            purchase_cycle=14,
        )
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)

        with patch("app.routers.items.utc_now", return_value=fixed_utc):
            items_router.consume_item(
                item_id=item.id,
                quantity=1,
                current_user=self.user,
                db=self.db,
            )
            items_router.restock_item(
                item_id=item.id,
                restock_quantity=3,
                current_user=self.user,
                db=self.db,
            )

        histories = (
            self.db.query(ItemHistory)
            .filter(ItemHistory.item_id == item.id)
            .order_by(ItemHistory.id.asc())
            .all()
        )
        self.assertEqual(len(histories), 2)
        for h in histories:
            self.assertEqual(to_jst(h.executed_at).date(), date(2026, 5, 2))
            self.assertEqual(to_jst(h.executed_at).hour, 1)
            self.assertEqual(to_jst(h.executed_at).minute, 30)


if __name__ == "__main__":
    unittest.main()
