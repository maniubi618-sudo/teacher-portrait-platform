from backend.app.extensions import db
from backend.app.models import RawRecord
from backend.scripts.seed_demo import seed_demo

def test_fixed_seed_produces_identical_raw_data(app):
    with app.app_context():
        seed_demo(42)
        first=[r.payload for r in db.session.scalars(db.select(RawRecord).order_by(RawRecord.row_number).limit(100))]
        # 仅重建本测试的独立内存库，绝不操作工作区演示库。
        db.session.remove();db.drop_all();db.create_all()
        seed_demo(42)
        second=[r.payload for r in db.session.scalars(db.select(RawRecord).order_by(RawRecord.row_number).limit(100))]
        assert first==second
