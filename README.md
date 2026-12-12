# YEP! year-end party

A live, multi-user party room. The page is a static site on GitHub Pages; sign-in, data, live updates and photos run on Supabase.

## What is in this repo

| File | What it does |
|---|---|
| `index.html` | The YEP! page, unchanged except: invite link uses this site's URL, photos use private storage links, account wording says Google instead of Claude |
| `claude-shim.js` | Gives the page the same `window.claude.use()` interface it had as a Claude artifact, built on Supabase. Also shows the sign-in and privacy screen |
| `config.js` | Supabase project URL and **anon (public) key**, plus the privacy contact. Never put the `service_role` key here |
| `vendor/supabase.js` | Supabase browser library (v2.120.0), kept in the repo so the site has no CDN dependency |
| `supabase/schema.sql` | Tables, Row Level Security, live updates and photo storage rules. Safe to run again |
| `tests/` | The QA kit (113 checks with a fake backend) and `live_test.py` (organizer, 2 guests, a late joiner and a signed-out visitor, each in a separate browser profile, against the `yep-test` Supabase project) |

## How it works

- **Sign-in:** Google, through Supabase Auth. A guest must tick the privacy consent box first; the consent is stored with a timestamp.
- **Who counts as a party member:** anyone signed in who has given consent. Every database, storage and live-channel rule checks this on the server.
- **Organizer:** listed in the `party_hosts` table. Only organizers can write `party/settings`, `party/live` and `party/recap`.
- **Guests' own data:** `words/<id>`, `truths/<id>` and `votes/<id>` can only be written by that user.
- **Live updates:** each guest's shared state is saved to `presence_state`; the database then sends it to everyone on the private channel `yep:party`. Browsers cannot broadcast directly, so nobody can fake someone else's update. Online status uses Supabase presence (one call per connection).
- **Photos:** private bucket `photos`, path `<userId>/<random>.<ext>`, shown with signed links that last 6 hours.

## Setup (one time)

### 1. Supabase project
1. Sign in at supabase.com and create a project. Region: **Northeast Asia (Tokyo)**. Save the database password somewhere safe (it is not needed in this repo).
2. Open **SQL Editor**, paste all of `supabase/schema.sql`, press **Run**. It should finish with "Success".
3. Open **Project Settings > API** (or **API Keys**). Copy the **Project URL** and the **anon / publishable** key into `config.js`. Do not copy the `service_role` / secret key anywhere.

### 2. Google sign-in
1. In Google Cloud Console, create an **OAuth client ID** of type **Web application**.
2. Authorized redirect URI: `https://<your-project-ref>.supabase.co/auth/v1/callback`.
3. In Supabase: **Authentication > Sign In / Providers > Google**: turn on, paste the Client ID and Client Secret.
4. In Supabase: **Authentication > Sign In / Providers > Email**: turn **off** (this site uses Google only).
5. In Supabase: **Authentication > URL Configuration**: Site URL `https://yep.vercodex.com/`; Redirect URLs: add `https://yep.vercodex.com/**`.

### 3. Make yourself the organizer
Sign in on the site once, then run this in the SQL Editor (use your Google email):

```sql
insert into public.party_hosts (user_id)
select id from auth.users where email = 'you@gmail.com'
on conflict do nothing;
```

### 4. GitHub Pages
1. Repo **Settings > Pages**: Source **Deploy from a branch**, branch `main`, folder `/ (root)`.
2. Custom domain `yep.vercodex.com`, then tick **Enforce HTTPS** once it is offered.
3. Cloudflare DNS for vercodex.com: CNAME `yep` to `wilbertverayin.github.io`, **DNS only** (grey cloud).

## Running the tests

```bash
python3 -m venv .venv && .venv/bin/pip install playwright pillow && .venv/bin/python -m playwright install chromium
tests/run_fake.sh                      # 113 checks, fake backend
.venv/bin/python tests/live_test.py    # real Supabase: the separate yep-test project
```

`live_test.py` reads `.env.test` (gitignored, never commit it): `YEP_TEST_URL`, `YEP_TEST_ANON_KEY` and `YEP_TEST_DB_URL` of a **separate test project**. It wipes that project's data on every run, so never point it at the real party. The test project has Email sign-in on with "Confirm email" off, so test accounts sign in with a password; the real project offers Google only. Docker is needed (the test runs `psql` in a container).

Local Supabase (`supabase start`) does not run on Docker Desktop with the Linux 7.0 kernel: the Realtime container crashes at boot (`prim_tty` NIF undefined), which is why tests use a hosted test project.

One kit check was updated: "Invite tab shows link" now expects this site's URL instead of `claude.ai/artifact`, because the brief changes `LINK` to the deployed URL.

## After the party: delete the data

The privacy notice promises deletion within 30 days. Run in the SQL Editor:

```sql
truncate public.docs, public.presence_state, public.consents, public.party_hosts;
delete from storage.objects where bucket_id = 'photos';
delete from auth.users;
```

## Limits to know

- **Free plan, about 30 guests.** Supabase Free allows 100 live messages per second, and one update to 30 guests counts as 30. Each browser saves its shared state at most twice a second. For 50+ guests, switch to Pro for the party month.
- The green "verified" tick means the person signed in with Google and is in the party. A signed-in guest can still type any display name.
- `presence_state` keeps one small row per browser tab; rows are removed when a tab closes and are ignored once the tab is offline.

## Phase 2 (not built yet)

- Gift draw on the server (Edge Function), and each guest emailed their Monito Monita
- Server timestamps for the buzzer and Color Clash
- Raffle winner picked and logged on the server
- Invite codes or organizer approval; a guest list
- Automatic data deletion after the party; guests deleting their own data
- Chat rate limits
- Email-code sign-in (needs an email sender such as Resend) and optional SMS
