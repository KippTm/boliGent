# boliGent Setup Guide (No Coding Required)

This guide walks you through running **boliGent** on your own Windows, macOS, or Linux computer so you receive instant push notifications on your phone whenever a matching Copenhagen apartment is posted.

You only need two things:
1. **Docker Desktop** (free app that runs boliGent cleanly in a box — no Python setup needed).
2. A **free notification app** on your phone (**ntfy** or **Telegram**).

Total setup time: **~10 minutes**.

---

## Step 1: Install Docker Desktop

1. Download **Docker Desktop** for your computer:
   - Windows or macOS: <https://www.docker.com/products/docker-desktop/>
2. Run the installer with the default options.
3. **Open Docker Desktop** and wait until the status in the bottom-left says **Engine running** (green).
   - You do **not** need to create a Docker account — click *"Continue without signing in"* if prompted.

> **Tip:** Docker Desktop needs to be running for boliGent to check for apartments. In Docker Desktop settings, you can enable **"Start Docker Desktop when you sign in to your computer"** so boliGent starts automatically every time you turn on your computer.

---

## Step 2: Prepare Your `config.yml` File

1. Open the `boliGent` folder on your computer.
2. Make a copy of **`config.example.yml`** and rename the copy to **`config.yml`**.
3. Open `config.yml` with a plain text editor:
   - **Windows:** Right-click → *Open with* → **Notepad**.
   - **macOS:** Right-click → *Open with* → **TextEdit** (make sure *Format → Make Plain Text* is enabled so quotes don't turn into smart quotes).

The default search settings are already set up for Copenhagen proper:
- **Max total monthly cost (`max_price_dkk`):** `12000` kr (rent + aconto)
- **Minimum size (`min_sqm`):** `50` m²
- **Areas (`postal_codes`):** Indre By (`1000-1499`), Vesterbro (`1500-1799`), Frederiksberg (`1800-2000`), Østerbro (`2100`), Nordhavn (`2150`), Nørrebro (`2200`), Amager/Kbh S (`2300`), Nordvest (`2400`), Sydhavn (`2450`), Valby (`2500`).
- **Automatic cleanup:** Single rooms (*værelser*), swaps (*byttebolig*), student-only housing (*ungdomsbolig*), and short sublets under 12 months are automatically filtered out.

Feel free to change any number — just keep the spaces/indentation on the left side the same!

---

## Step 3: Set Up Phone Notifications (Pick One or Both)

### Option A: `ntfy.sh` (Easiest — Takes 2 Minutes, No Account Needed)

1. Install the free **ntfy** app on your phone:
   - iPhone: Search **ntfy** on the App Store
   - Android: Search **ntfy** on Google Play
2. Open the **ntfy** app, tap **`+`** (Subscribe to topic), and invent a **long, private topic name** that nobody could guess — for example:
   `cph-apts-maria-8f39k2x`
   *(Anyone who knows a topic name on ntfy.sh can read its messages, so treat it like a password.)*
3. Tap **Subscribe** and allow notifications when your phone asks.
4. In your `config.yml`, find the `ntfy:` section and update it like this:

```yaml
  ntfy:
    enabled: true
    server: "https://ntfy.sh"
    topic: "cph-apts-maria-8f39k2x"
    token: null
    priority: default
```

---

### Option B: Telegram Bot (Rich Formatted Cards with Tap-to-Open Link)

1. Open **Telegram** on your phone or computer and search for **`@BotFather`** (verified blue checkmark).
2. Send `/newbot` to `@BotFather`.
3. Follow its two prompts (pick a display name like `My CPH Finder` and a username ending in `bot`, e.g. `my_cph_finder_bot`).
4. `@BotFather` will reply with a **Bot Token** that looks like:
   `7123456789:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxx`
   Copy this token.
5. Open a chat with your **new bot** (click the `t.me/...` link `@BotFather` gave you) and tap **Start** (or send `hi`).
   *(Telegram bots cannot message you until you message them first!)*
6. Find your **Chat ID**:
   - Open this URL in your browser (replacing `YOUR_BOT_TOKEN` with your token):
     `https://api.telegram.org/botYOUR_BOT_TOKEN/getUpdates`
   - Look for `"chat":{"id":123456789` — that number (`123456789`) is your `chat_id`.
7. In your `config.yml`, update the `telegram:` section:

```yaml
  telegram:
    enabled: true
    bot_token: "7123456789:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
    chat_id: "123456789"
```

---

## Step 4: Start boliGent!

### Windows
1. Make sure **Docker Desktop** is open.
2. Open `deploy\scripts\` and double-click **`start-windows.bat`**.
3. Wait ~1 minute the first time while Docker prepares boliGent.
4. You should receive a **"boliGent test alert"** on your phone!
5. Close the window — boliGent keeps running quietly in the background.

To stop it anytime, double-click **`stop-windows.bat`**.

### macOS
1. Make sure **Docker Desktop** is open.
2. Open `deploy/scripts/` and double-click **`start-mac.command`**.
   *(If macOS says it's from an unidentified developer, right-click → Open → Open.)*
3. You should receive a **"boliGent test alert"** on your phone!
4. Close the window — boliGent keeps running quietly in the background.

To stop it anytime, double-click **`stop-mac.command`**.

### Using the Terminal (Windows / macOS / Linux)
If you prefer running commands directly in Terminal / PowerShell inside the `boliGent` folder:

```bash
# 1. Check that your config.yml has no typos
docker compose run --rm boligent check-config -c /app/config.yml

# 2. Send a test notification to your phone
docker compose run --rm boligent test-notify -c /app/config.yml

# 3. Start running in the background (restarts automatically)
docker compose up -d --build

# View live activity logs
docker compose logs -f

# Stop boliGent
docker compose down
```

---

## Step 5: Changing Your Search Settings Later

Whenever you change `config.yml` (for example raising `max_price_dkk` to `11500` or adding `2700` Brønshøj), restart boliGent so it picks up the changes:
- Double-click `stop` then `start`, **or** run:
  ```bash
  docker compose restart
  ```

---

## Troubleshooting

- **"Config file not found"**: Make sure you renamed the copy to `config.yml` (not `config.yml.txt` — Windows Notepad sometimes hides `.txt` extensions!).
- **No test alert on Telegram**: Double-check that you tapped **Start** in a chat with your bot before testing, and that both `bot_token` and `chat_id` are wrapped in quotes `"..."`.
- **No alerts yet after starting**: `max_price_dkk: 12000` for `≥ 50 m²` in central Copenhagen is competitive — sometimes only a handful of apartments match right now, and alerts will arrive as soon as a new one drops! To verify live scraping works, run:
  ```bash
  docker compose run --rm boligent run --dry-run -c /app/config.yml
  ```
- **Reset "already seen" apartments**: Delete the file `data/boligent.db` and restart boliGent.
