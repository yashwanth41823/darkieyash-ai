from sqlalchemy import text

from backend.app.database.session import engine


def test_app_connects_as_limited_user():
    with engine.connect() as connection:
        user = connection.execute(text("SELECT current_user")).scalar_one()

    assert user == "darkiey_app"