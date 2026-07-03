# Mixtape Submission Document

## Codebase Map

### Overview

Mixtape is a Flask application organized into distinct layers that separate request handling, business logic, and data persistence. The application uses Flask Blueprints to organize routes by feature, SQLAlchemy as its ORM, and a service layer to encapsulate most application logic.

The overall request flow is:

```
Client Request
      ↓
Flask Blueprint (routes/)
      ↓
Service Layer (services/)
      ↓
SQLAlchemy Models (models.py)
      ↓
Database
      ↓
JSON Response
```

### Main Files

#### app.py

The application's entry point and Flask application factory.

Responsibilities:

- Creates and configures the Flask application.
- Initializes SQLAlchemy.
- Registers the application's four blueprints:
  - `/songs`
  - `/playlists`
  - `/users`
  - `/feed`

- Creates the database tables on startup.

---

#### models.py

Defines all database models and their relationships.

Main entities include:

- **User** – stores user profiles, listening streaks, friendships, playlists, notifications, and listening history.
- **Song** – stores song metadata, the user who shared it, ratings, listening events, and tags.
- **Playlist** – collaborative playlists containing ordered songs.
- **Rating** – stores a user's 1–5 rating for a song (one rating per user/song pair).
- **ListeningEvent** – records when a user listens to a song.
- **Notification** – stores user notifications.
- **Tag** – categorizes songs.

The application also uses association tables for:

- friendships (User ↔ User)
- song tags (Song ↔ Tag)
- playlist entries (Playlist ↔ Song), which additionally stores song position, who added the song, and when it was added.

---

#### routes/

The `routes/` directory exposes the application's HTTP API.

- **songs.py**
  - Search songs
  - Retrieve song details
  - Rate songs
  - Record listening events

- **playlists.py**
  - Create playlists
  - Retrieve playlist information
  - Retrieve playlist songs
  - Add songs to playlists

- **users.py**
  - Retrieve user information
  - View listening streaks
  - Retrieve notifications
  - Mark notifications as read

- **feed.py**
  - Retrieve the "friends listening now" feed
  - Retrieve the activity feed

Routes are intentionally lightweight: they validate incoming requests, call the appropriate service, and return JSON responses.

---

#### services/

The `services/` directory contains the application's business logic.

- **playlist_service.py**
  - Creates playlists
  - Retrieves playlists and ordered playlist songs
  - Retrieves a user's playlists

- **notification_service.py**
  - Creates notifications
  - Retrieves notifications
  - Marks notifications as read
  - Handles song ratings
  - Handles playlist additions that generate notifications

- **streak_service.py**
  - Updates and retrieves user listening streaks.

- **search_service.py**
  - Implements song searching and song retrieval.

- **feed_service.py**
  - Builds the "friends listening now" and activity feeds.

---

### Data Flow Example: Adding a Song to a Playlist

When a user adds a song to a playlist, the request flows through multiple layers of the application:

1. The client sends a `POST /playlists/<playlist_id>/songs` request containing the song ID and user ID.
2. `routes/playlists.py` validates the required fields.
3. The route delegates the request to `notification_service.add_to_playlist()`.
4. The service retrieves the requested `Song`, `User`, and `Playlist` from the database.
5. The song is added to the playlist if it is not already present, and the database changes are committed.
6. If the person adding the song is not the original sharer, the service creates a notification for the original sharer using `create_notification()`.
7. The route returns a successful JSON response.

This flow demonstrates how the route layer delegates business logic to services while the service layer manages database operations and application behavior.

### Organizational Patterns

Several architectural patterns appear consistently throughout the project:

- **Layered architecture:** Request handling, business logic, and data models are separated into routes, services, and models.
- **Feature-based routing:** Routes are grouped by application feature (songs, playlists, users, feed) using Flask Blueprints.
- **Service layer:** Most business logic lives in the `services/` directory, keeping route handlers short and focused on request validation and response formatting.
- **SQLAlchemy ORM:** Database interactions are performed through SQLAlchemy models and relationships rather than raw SQL.
- **Rich relational model:** The application models complex relationships such as friendships, collaborative playlists, listening history, notifications, and song tags using SQLAlchemy relationships and association tables.

---

## Root Cause Analysis

### Issue #1: My listening streak keeps resetting

#### How I reproduced it

I traced the listening workflow from the `/songs/<song_id>/listen` endpoint in `routes/songs.py` to `record_listening_event()` in `streak_service.py`, which is responsible for updating listening streaks. Since the issue description indicated that the bug occurred on Sundays, I examined `tests/test_streaks.py`. The existing test reproduces the scenario by simulating a user listening on Saturday (`2024-06-15`) and again on Sunday (`2024-06-16`). The expected behavior is for the streak to increase from 1 to 2, but the implementation instead resets the streak.

#### How I found the root cause

After identifying `update_listening_streak()` as the function responsible for modifying streaks, I compared its conditional logic against the expected behavior described in the test. The investigation focused on the branch that handles consecutive-day listening events, where I found an additional Sunday-specific condition preventing the streak from incrementing.

#### The root cause

The streak increment logic only executes when `days_since_last == 1` **and** `today.weekday() != 6`. In Python, `datetime.weekday()` returns `6` for Sunday. As a result, when a user listens on Saturday and then again on Sunday—a valid consecutive-day streak—the increment condition evaluates to false, causing execution to fall into the `else` branch, which resets the streak to 1. The extra Sunday check contradicts the documented streak rules, which state that any consecutive calendar day should increment the streak.

#### My fix and side-effect check

I removed the unnecessary `today.weekday() != 6` condition so that any listening event occurring exactly one calendar day after the previous one increments the streak, regardless of the day of the week. After making the change, I verified that consecutive-day listening still increments correctly, multiple listens on the same day still leave the streak unchanged, and listening after skipping one or more days still resets the streak as intended.

---

### Issue #2: Friends Listening Now shows people from yesterday

#### How I reproduced it

I first identified the feed generation endpoint in `routes/feed.py`, specifically `/feed/<user_id>/listening-now`, which calls `get_friends_listening_now()` in `services/feed_service.py`.

To reproduce the issue, I seeded and inspected a user with multiple friends having recent listening events. One friend had a listening event from approximately 2 hours ago, and another had a listening event from ~10 minutes ago.

When calling the endpoint, both users appeared in the "Listening Now" feed, even though only the more recent activity should qualify as "now."

This confirmed that the feed was including users whose activity occurred well beyond what a typical "now" window would suggest.

#### How I found the root cause

I traced the request flow from the route layer (`feed.py`) into the service layer (`feed_service.py`). The function `get_friends_listening_now()` defines a cutoff timestamp using a constant `RECENT_THRESHOLD`.

Comparing this logic with the seed data in `seed_data.py`, I noticed that "recent" events were explicitly defined as being within the past 30 minutes, while older events starting at 2 hours were labeled as data that should NOT appear in the feed.

This discrepancy indicated that the issue was not in the SQL query itself, but in the definition of what "recent" means in the service.

#### The root cause

The `get_friends_listening_now()` function defines recent activity using a fixed `RECENT_THRESHOLD = timedelta(hours=24)`. This causes any listening event within the past 24 hours to be included in the feed, since the query filters using `ListeningEvent.listened_at >= cutoff`.

However, the intended behavior (as implied by `seed_data.py`) defines "Listening Now" as activity within the past 30 minutes. Because of this mismatch, listening events that are several hours old (e.g., 2 hours ago) incorrectly satisfy the filter condition and appear in the feed.

#### My fix and side-effect check

I updated the `RECENT_THRESHOLD` constant from `timedelta(hours=24)` to `timedelta(minutes=30)` so that the cutoff aligns with the intended definition of "Listening Now."

After the change, only truly recent events (within the last 30 minutes) appear in the feed. I verified that:

- very recent listens still appear correctly,
- older listens (hours ago) no longer appear,
- feed ordering by most recent activity remains correct,
- deduplication of friends is unaffected.

---

### Issue #3: The same song keeps showing up twice in search

#### Investigation outcome

I attempted to reproduce this issue before making any code changes, as required. I first ran the provided test (`test_search_no_duplicates_multi_tag_song`), which passed successfully. I then manually invoked `search_songs("Crown Heights")` in a Flask shell. The search returned exactly one result for **"Crown Heights Anthem"**, even though the song has three associated tags in the database.

I inspected both `seed_data.py` and `search_service.py`. The seed data correctly creates three tag associations for the song, and the search query performs an `outerjoin` against the `song_tags` association table. Although this join produces multiple SQL rows for songs with multiple tags, the query requests only the `Song` ORM entity (`db.session.query(Song)`), so SQLAlchemy's identity map returns a single `Song` object per primary key rather than duplicate objects.

Based on this investigation, I was unable to reproduce the reported issue in the provided starter code. Since the bug could not be reproduced, I did not make any changes to `search_service.py`.
