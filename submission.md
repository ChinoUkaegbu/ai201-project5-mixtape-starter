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
