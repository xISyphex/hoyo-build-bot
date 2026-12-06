# Running the bot 24/7

Two ways to keep the bot online around the clock:

- **Option A: Google Cloud, free.** One small virtual machine that Google gives away
  permanently. Costs nothing if you stick to the settings below, but needs a credit
  card on file and a one-time setup in a browser terminal.
- **Option B: Railway, $5 per month.** Everything is clicks in the browser, and
  updates deploy themselves.

The bot only connects out to Discord and Enka; it never needs a domain or an open
port. The optional optimizer website (see [Optimizer website](#optimizer-website-optional))
runs inside the bot and is published through Tailscale Funnel, still without opening
a port. Get the bot token from the Discord Developer Portal first (see the README)
and never put it in a file in this repository.

## Other hosts considered

| Option | Monthly cost | Problem for this bot |
| --- | --- | --- |
| Oracle Cloud Always Free | $0 | Oracle stops free machines it sees as idle, and a Discord bot looks idle. |
| Koyeb free | $0 | Sleeps after 1 hour without web traffic and can't run background workers. |
| Render free | $0 | Sleeps; always-on background workers start at $7. |
| Fly.io | about $2 | No free tier for new accounts since 2024; setup needs a command-line tool. |
| Small "free Discord bot hosts" | $0 | Unknown companies holding your bot token; uptime often needs manual renewal. |

## Option A: Google Cloud free VM

Google's Always Free tier includes one **e2-micro** machine (2 shared CPUs, 1 GB RAM,
30 GB disk) in three US regions, every month, with no time limit. A credit card is
needed to create the billing account, but nothing is charged while you stay inside
those limits. The settings below keep you inside them. Your Google Cloud console may
show German labels; the names below are the English ones.

1. Go to <https://console.cloud.google.com>, sign in, and accept the terms. Create a
   billing account when asked (new accounts also get a 90-day trial credit).
2. Open **Compute Engine → VM instances** and click **Enable** for the API, then
   **Create instance**.
3. Use exactly these settings:
   - **Region:** `us-central1` (Iowa), `us-west1` (Oregon) or `us-east1` (South Carolina).
     Any other region is billed.
   - **Machine type:** series **E2**, type **e2-micro**.
   - **Boot disk:** Debian 12, **Standard persistent disk**, 30 GB or less.
     (The default "Balanced" disk is not free.)
   - Leave the firewall boxes for HTTP/HTTPS unticked.

   The "Monthly estimate" panel still shows about $6 to $7. It always shows list
   prices and never subtracts the free tier; billing applies it afterwards.
4. Click **Create**. When the VM shows a green tick, click **SSH** in its row. A
   terminal opens in your browser.
5. Paste this line and press Enter:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/xISyphex/hoyo-build-bot/main/deploy/gcp-setup.sh | sudo bash
   ```

   It installs the bot, asks you to paste the token (the input stays hidden), and
   starts it as a service that restarts on crashes and reboots. The last lines show
   its status; `has connected to Gateway` in the log means the bot is online.

6. Optional safety net: **Billing → Budgets & alerts**, create a budget of $1 so
   Google emails you if anything ever starts costing money.

### Day to day on Google Cloud

- **Update the bot** after merging changes: open **SSH** again and run the same
  `curl ... | sudo bash` line. It keeps the token and pulls the latest `main`.
- **Logs:** `sudo journalctl -u hoyo-build-bot -f`
- **Change the token:** `sudo nano /etc/hoyo-build-bot.env`, then
  `sudo systemctl restart hoyo-build-bot`.
- **Stop:** `sudo systemctl disable --now hoyo-build-bot`, or delete the VM.

## Moving to another Linux server

The setup script works on any Linux server with systemd and sudo: Debian 12 or newer,
Ubuntu 22.04 or newer, Fedora, Rocky/Alma/RHEL 9, openSUSE and Arch. The bot only
makes outgoing connections, so the server needs internet access but no open ports.

Run the bot on one server at a time: two copies with the same token answer every
command twice. Claims and the access list live in `/opt/hoyo-build-bot/data`
(`claims.json`, `access.json`) and move with you as one line of text.

1. **On the old server**, stop the bot and print its data as one long line:

   ```bash
   sudo systemctl disable --now hoyo-build-bot
   cd /opt/hoyo-build-bot/data && sudo tar -cz $(ls claims.json access.json 2>/dev/null) | base64 -w0; echo
   ```

   Copy that line somewhere private (a text file on your PC).
2. **On the new server**, log in over SSH with an account that can use `sudo`, then run
   the setup line from step 5 above and paste the bot token when asked.
3. Still on the new server, restore the data. Replace `PASTE` with the line from step 1,
   keeping the quotes:

   ```bash
   echo 'PASTE' | base64 -d | sudo tar -C /opt/hoyo-build-bot/data -xz && sudo chown -R hoyobot: /opt/hoyo-build-bot/data && sudo systemctl restart hoyo-build-bot
   ```

4. Try a command in Discord, and `/hsr` with no UID to check a claim came across.
5. Delete the old server. On Google Cloud: **Compute Engine → VM instances**, tick the
   VM, **Delete**. Its disk is deleted with it, so nothing keeps costing money.

## Optimizer website (optional)

With the website on, `/hsr-optimize` answers with a private link to a page where
people pick any character, light cone, eidolons, traces and team, import all their
relics, and see the damage. The page runs inside the bot on port 8080 of the VM, only
on `127.0.0.1`; Tailscale Funnel gives it a public `https://` address so Discord users
outside your tailnet can open the link. (Tailscale Serve would only reach your own
devices.) Without it, `/hsr-optimize` keeps answering in Discord with a card.

Do this once, logged in to the VM (`ssh syphex@hoyobot`), after updating the bot with
the `curl ... | sudo bash` line (it adds the settings below to the env file as comments):

1. Publish port 8080:

   ```bash
   sudo tailscale funnel --bg 8080
   ```

   The first time, Tailscale may print a link to turn on HTTPS certificates or allow
   Funnel for this machine in your tailnet's policy. Open it, approve, and run the
   command again. `--bg` keeps it on across reboots.
2. Find the public address:

   ```bash
   tailscale funnel status
   ```

   It shows a line like `https://hoyobot.tail1234.ts.net (Funnel on)`. That
   `https://...ts.net` address (without a trailing `/`) is the one you need.
3. Tell the bot: `sudo nano /etc/hoyo-build-bot.env`, find the `#WEB_BASE_URL=` line,
   remove the `#` and put your address after the `=`:

   ```
   WEB_BASE_URL=https://hoyobot.tail1234.ts.net
   ```

   Leave `#WEB_HOST=127.0.0.1` and `#WEB_PORT=8080` as they are. If you change the
   port, use the same number in the funnel command. Save with Ctrl+O, Enter, Ctrl+X.
4. Restart the bot:

   ```bash
   sudo systemctl restart hoyo-build-bot
   ```

5. Check that it works:
   - `sudo journalctl -u hoyo-build-bot -n 50 --no-pager | grep "Optimizer site"`
     shows `Optimizer site listening on 127.0.0.1:8080, links point at https://...`.
   - `curl -s http://127.0.0.1:8080/api/hsr/meta | head -c 80` prints the start of
     a JSON list of characters.
   - On a phone **with Wi-Fi and Tailscale off**, open
     `https://hoyobot.tail1234.ts.net/hsr/optimize` (your address). The page loads
     and says the link has expired; that is right, since it has no session.
   - In Discord, run `/hsr-optimize`. The reply has an **Open the optimizer** button.
     Discord may need a restart of the app before the command's options change
     (with the website on, `character` becomes optional).

To switch the website off again, put the `#` back in front of `WEB_BASE_URL`,
restart the bot, and run `sudo tailscale funnel reset`. Links are private to the
person who ran the command and work for 2 hours; imported relics are kept in memory
only and are gone when the link expires or the bot restarts.

## Option B: Railway, $5 per month

Railway deploys straight from this GitHub repository and redeploys on every merge
to `main`. The Hobby plan is **$5 per month** including $5 of usage, which this bot
should stay inside. Setup takes about 10 minutes, all in the browser.

You need the bot token from the Discord Developer Portal (see the README). You only
ever paste it into Railway; never put it in a file in this repository.

1. Go to <https://railway.com> and sign in with **GitHub**.
2. Click **New Project** → **Deploy from GitHub repo**. If asked, let Railway's
   GitHub app access `hoyo-build-bot`, then pick that repository.
3. Railway finds `railway.json` and builds the `Dockerfile`. The first build fails
   or crashes because the token is missing; that is expected.
4. Click the new service, open the **Variables** tab, click **New Variable**, and add
   - `DISCORD_TOKEN` = your bot token
   - optional: `DEV_GUILD_ID` = your server ID, so commands appear instantly there
5. Railway asks to **Deploy** the change. Click it.
6. Optional but recommended: add a **Volume** to the service (right-click the
   service on the project canvas, or **+ Create** → **Volume**) with mount path
   `/app/data`. The bot then keeps its downloaded
   game data across restarts instead of re-downloading it on each start.
   If people use `/hoyolab link`, also add a `HOYOLAB_LINKS_KEY` variable (any
   key made with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`):
   without it the key is made inside the container, which every redeploy
   replaces, and everyone would have to link again after each update.
7. Open **Deployments** → the latest one → **View Logs**. When you see a line
   ending in `has connected to Gateway`, the bot is online in Discord.

There is no need to add a domain or a port: the bot connects out to Discord and
never receives web traffic.

### Day to day on Railway

- **Updates:** merging a pull request into `main` redeploys automatically.
- **Crashes:** `railway.json` sets the restart policy to *Always*, so Railway restarts it.
- **Spending:** **Workspace → Usage** shows the month so far. You can set a usage
  limit there (for example $10) so a mistake can never cost more.
- **Changing the token:** edit `DISCORD_TOKEN` under **Variables** and redeploy.
- **Stopping the bot:** service **Settings** → **Delete service**, or remove the
  variable so it can't log in.
