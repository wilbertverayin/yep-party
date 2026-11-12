# YEP! test kit and production checklist

This kit tests YEP! the way a real party would use it: an organizer plus several guests,
each on their own screen, all at the same time. Run it before every release.

## What's inside

| File | What it is |
|---|---|
| `yep.html` | The YEP! page being tested (same as the published artifact) |
| `fake_live_backend.js` | A stand-in for the live-sharing service, so many browser tabs can act as different people |
| `party_test.py` | The test scenarios (113 checks) |
| `last_results.txt` | The latest run: 113 passed, 0 failed |

## How to run

```bash
pip install playwright pillow
python -m playwright install chromium
python party_test.py
```

It prints PASS or FAIL for every check, then a summary. Every check must pass before you release.

## What the tests cover

**Joining and roles**
- Only verified accounts can join: no nickname-only option, no "Skip for now", and an unverified visitor is blocked
- Email or phone is required and checked; the account email is pre-filled
- Every participant shows a verified tick
- Organizer joins with email, sets up the party (name, photos per person, timer, order, cash gift and budget, a custom award)
- Three guests join by email and by phone
- Guests cannot choose "Be the organizer", cannot open Party setup, and don't see the Randomizer

**Organizer controls the stage**
- A guest clicking the menu does not change anyone else's screen, and sees "The organizer controls the main stage"
- Guests follow the organizer to every activity
- Someone joining late lands on the current activity and sees saved notes

**Profiles and privacy**
- Photo upload and preview, captions, wishlist, and gift rules from the organizer's settings
- Email and phone are pre-filled, can be edited, and are **never sent to other guests**
- **Leave** wipes all personal data from the device

**Every activity, across screens**
- Sharing: next-in-order, photos and captions on everyone's stage, the organizer's timer length, tick boxes
- Gift draw: everyone gets exactly one private match, nobody draws themselves, and matches never appear on the shared stage
- Quiz: buzz by tap and by Space key, buzzer order, scoring
- Pinoy Henyo: the guesser never sees the word, others can peek, the word is revealed after the round
- Bingo: 30 calls, marking a line, BINGO reaches the organizer, points
- 2 Truths & a Lie: saving, presenting, voting, reveal, scoring
- Color Clash: arrow keys, correct answer marked, next round
- Bring Me, Raffle (prize name, remove/keep/add back), Awards (votes from 3 guests, reveal), Kind words (to everyone and to one person)
- Wrap-up: champions, raffle winners, gift pairs kept secret, saved recap

**Load and security**
- **100 participants**: participant list, raffle pool, wheel spin and chat all work; the stage renders in under 300 ms
- Script injection in nicknames and chat is shown as plain text and never runs
- Each person's shared data stays under the 4 KB limit, even when spamming long chat messages
- No script errors on any screen

## Production checklist for the real website

The artifact version relies on Claude's platform for sign-in, live sharing and storage.
A real website has to build these itself. Each item says why it matters.

### 1. Sign-in and invitations
- [ ] **Verify email and phone** with a one-time code (email link or SMS). Right now the page trusts whatever is typed.
- [ ] **Invite links per party** with an expiry date, and an optional PIN for the QR code, so a forwarded link can't let strangers in.
- [ ] **Organizer approval** ("let this guest in?") for anyone not on the invite list.
- [ ] **Roles enforced on the server** (organizer, co-host, guest). In the artifact, the database rules do this. The website's API must refuse organizer actions from guests even if someone edits the page in their browser.

### 2. Fairness: decide results on the server, not the guest's device
- [ ] **Gift draw** runs on the server, and each person can fetch only their own match. Today the draw happens in the organizer's browser, and a tech-savvy guest could find the pairs in the page's data.
- [ ] **Email each guest their Monito Monita** from the server, using the verified email.
- [ ] **Buzzer and Color Clash timing** uses the server's clock. Today each device reports its own time, which can be faked or simply be wrong.
- [ ] **Raffle winner** is picked on the server, and the result is logged with a timestamp for transparency.
- [ ] **Votes**: one per verified account per category, counted on the server.

### 3. Privacy (Philippines: Data Privacy Act of 2012, RA 10173)
- [ ] A clear **privacy notice and consent** at sign-up: what you collect (name, email, phone, photos) and why.
- [ ] Collect only what you need. Phone and email should be optional unless used for sign-in.
- [ ] **Delete party data after a set time** (for example 30 days after the party), and let guests delete their own data any time.
- [ ] Never show emails or phone numbers to other guests. Keep that rule as a test.
- [ ] Photos are private to the party, not public URLs.
- *This is general information, not legal advice. Check the requirements with a lawyer or the National Privacy Commission's guidance before launch.*

### 4. Content and safety
- [ ] **Photo checks**: file type, size limit, and convert HEIC on the server so every phone works. Consider automatic screening for inappropriate images.
- [ ] **Chat and kind words**: a profanity filter, a rate limit (for example 5 messages per 10 seconds), and the organizer able to delete a message or remove a guest.
- [ ] Keep escaping everything people type. The tests check this. Never insert user text as HTML.
- [ ] **YouTube**: keep linking out to YouTube, or use YouTube's official embed player on your own site. Never re-host songs or videos.

### 5. Architecture and scale
- [ ] **Real-time service** (WebSockets, or a managed service such as Supabase Realtime, Firebase or Ably) built for **100+ people per party** and many parties at once.
- [ ] **One source of truth for the stage** on the server, which the organizer updates and everyone reads. Late joiners and reconnects get the current state.
- [ ] **Reconnect handling**: if Wi-Fi drops, the guest rejoins as the same person, not as a new one.
- [ ] **Co-host**: a second organizer can take over if the host's internet fails.
- [ ] **Load test** with 150 simulated guests before launch (this kit's 100-person test is the starting point).
- [ ] **Monitoring and error reporting**, so you see problems during a live party.

### 6. Quality before every release
- [ ] Run this kit and get **all checks passing**.
- [ ] Test on real phones: iPhone Safari, Android Chrome, and a slow mobile connection.
- [ ] Test with Google Meet screen-sharing: no private information (Monito Monita, Henyo word) on the organizer's shared screen.
- [ ] Accessibility: keyboard use, screen reader labels, colour contrast. Color Clash needs a non-colour option for colour-blind players, such as an "R"/"B" label.

## Known limits of the artifact version
- Cameras and microphones are not available, so run the party on Google Meet alongside it.
- YouTube can't play inside the page.
- Guests need a Claude account and an invite from the Share menu.
- Photos from Contributors are visible only to people in the owner's organization.
