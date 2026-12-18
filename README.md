# Cookie Vote

A blind-voting app for a holiday cookie exchange. Guests scan a QR code, type their first
name, and rate each cookie 1 to 5 stars on Taste, Texture, Looks, Holiday spirit and
Creativity. A TV shows the results live, then reveals the winners and their bakers.

| Page | Address | Who uses it |
| --- | --- | --- |
| Vote | `/` | Guests, on their phones (what the QR code opens) |
| Admin | `/admin` | You: add cookies, open and close voting, run the reveal |
| Live | `/live` | The laptop plugged into the TV |

## Try it on your computer (5 minutes)

```bash
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501/admin (password `cookies` until you set one), add a couple of
cookies, set the phase to **Voting open**, then open http://localhost:8501 in another tab to
vote and http://localhost:8501/live to watch. Votes are saved in `cookies.db`.

## Put it online for the party (about 20 minutes, free)

1. **Database (Supabase).** Create a free project at supabase.com. Then go to
   *Connect* (or *Project Settings > Database*), pick **Session pooler**, and copy the URI.
   Swap `[YOUR-PASSWORD]` for the database password you chose. The app creates its own
   tables the first time it runs; there is nothing to click in Supabase.
2. **Code (GitHub).** Create a new repository and upload these files to it
   (everything except `cookies.db` and `.streamlit/secrets.toml`).
3. **Hosting (Streamlit Community Cloud).** At share.streamlit.io choose
   *Create app > Deploy from GitHub*, select the repository, main file `app.py`.
   Under *Advanced settings > Secrets* paste:
   ```toml
   ADMIN_PASSWORD = "something-only-you-know"
   DATABASE_URL = "postgresql://...the Session pooler URI..."
   ```
   You can pick a custom address such as `holiday-cookies.streamlit.app`.
4. Open `https://<your-app>.streamlit.app/admin` and log in.

Why Supabase: Streamlit Cloud wipes local files when the app restarts, so votes need to live
in a real database. Photos are stored in the database too (resized to about 100 KB), so
there is no separate photo storage to set up.

## Party checklist

**A day or two before**
- Admin > **Cookies**: add each cookie (photo, name, baker). You can snap photos with your
  phone right from the admin page.
- Click **Shuffle order** once everyone's cookie is in, so the order on guests' phones doesn't
  hint at who baked what. Label each plate with the cookie's name only.
- Give every cookie a distinct name (the app won't accept two with the same name).
- Admin > **Settings**: set the event name, download the QR code to print.
- Do a practice run with 2 or 3 phones, then Settings > **Reset all votes**.
- Visit the app once that morning so it's awake (free apps sleep after a few days unused;
  free Supabase projects pause after a week unused).

**At the party**
1. Open `/live` on the TV laptop and go full screen (F11, or Ctrl+Cmd+F on a Mac).
2. Admin > **Event**: set the phase to **Voting open**.
3. Choose what the TV shows: **Live leaderboard** (photos of the leaders, the Best in Show race, every award race and a grid of every score), **Suspense** (a photo wall with how many people tasted each cookie, no scores), or
   **Replay of the night** (a 30-second time-lapse of how scores changed; press *Play replay*
   to restart it).
4. When everyone is done (Admin > **Guests** shows who has finished), set the phase to
   **Voting closed**.
5. Set the phase to **Winners revealed** and press **Next ▶** to step through each award on the
   TV, then Best in Show, then the full table. Guests' **Results** tab fills in at the same time.

## How scoring works

- Each award goes to the highest average in that category.
- Best in Show is a weighted average of the category averages. Taste counts double by default;
  change weights in Admin > **Categories**.
- A cookie's score shows on the TV after 3 different guests rate it (change in Settings).
- Guests can change ratings until voting closes; only their latest rating counts. Every change
  is kept with a timestamp, which is what the Replay plays back.
- "This is my cookie" removes a guest's ratings for that cookie (honor system).
- Bakers' names never reach guests' phones until the reveal.

## Files

| File | What it does |
| --- | --- |
| `app.py` | Entry point and page routing |
| `views/guest.py` | Join, Vote and Results tabs |
| `views/admin.py` | Admin control panel |
| `views/live.py` | TV screen: live, suspense, replay, reveal |
| `scoring.py` | Averages, weighted overall score, winners, replay frames |
| `db.py` | Database tables and queries (SQLite locally, Postgres online) |
| `common.py` | QR code and small helpers |

## Later, maybe

- "Guess the secret ingredient": a free-text field per cookie, revealed at the end.
