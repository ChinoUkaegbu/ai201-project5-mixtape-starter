"""
tests/test_notifications.py — Mixtape

Tests for notification logic.
"""

import pytest
from app import create_app, db
from models import User, Song
from services.notification_service import rate_song, get_notifications


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def seed_rating_data(app):
    """Create a song owner, a friend, and a shared song."""
    with app.app_context():
        owner = User(
            username="owner",
            email="owner@example.com"
        )

        friend = User(
            username="friend",
            email="friend@example.com"
        )

        db.session.add_all([owner, friend])
        db.session.flush()

        song = Song(
            title="Midnight Drive",
            artist="The Wanderers",
            shared_by=owner.id,
        )

        db.session.add(song)
        db.session.commit()

        yield {
            "owner": owner,
            "friend": friend,
            "song": song,
        }


def test_rating_creates_notification_for_song_owner(app, seed_rating_data):
    """
    Rating another user's shared song should notify the original sharer.
    """
    with app.app_context():
        owner = seed_rating_data["owner"]
        friend = seed_rating_data["friend"]
        song = seed_rating_data["song"]

        rate_song(friend.id, song.id, 5)

        notifications = get_notifications(owner.id)

        assert len(notifications) == 1
        assert notifications[0]["type"] == "song_rated"
        assert song.title in notifications[0]["body"]