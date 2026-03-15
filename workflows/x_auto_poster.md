# Workflow: X Auto-Poster for Life Algorithms

## Objective
Automatically post 3 tweets per day to X at 7am, 9am, and 12pm.
Content rotates across the 4 Life Algorithms pillars: **Mind, Body, Money, Tech**.

---

## Prerequisites

### 1. Get Buffer Access Token
Buffer is used to post to X (free plan, no paid X API needed).

1. Sign up at [buffer.com](https://buffer.com) → Free plan
2. Connect your X (@LifeAlgorithms) account
3. Go to **Settings → API** → generate an access token
4. Add to `.env`:

```
BUFFER_ACCESS_TOKEN=your_token_here
```

### Buffer account details (already configured in code)
- Org ID: `64ac449e349fdfb5e3735ea6`
- Channel ID for @LifeAlgorithms: `6768b6124697c1deff890624`

### 2. Install dependencies
```bash
pip install schedule
```
(tweepy no longer needed — posting goes through Buffer's GraphQL API)

---

## Posting Schedule

| Time  | Pillar  | Focus                                          |
|-------|---------|------------------------------------------------|
| 7am   | Mind    | Mindset, focus, productivity, mental edge      |
| 9am   | Body    | Fitness, energy, health habits                 |
| 12pm  | Money   | Online income, side hustles, financial freedom |
| Every 4th day | Tech | AI tools, tech trends, automation     |

---

## Running the Scheduler

### Option A: Run manually (stays open in terminal)
```bash
python tools/x_scheduler.py
```

### Option B: Auto-start on login (macOS — recommended)
```bash
# Install the launchd service
cp "tools/com.lifealgorithms.xposter.plist" ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.lifealgorithms.xposter.plist
```

To stop it:
```bash
launchctl unload ~/Library/LaunchAgents/com.lifealgorithms.xposter.plist
```

To check status:
```bash
launchctl list | grep lifealgorithms
```

---

## Testing

### Test content generation only
```bash
python tools/generate_x_post.py --pillar Mind
python tools/generate_x_post.py --dry-run
```

### Test full pipeline without posting
```bash
python tools/post_to_x.py --dry-run
python tools/x_scheduler.py --dry-run --post-now 7
```

### Test live posting (uses API credits, posts for real)
```bash
python tools/post_to_x.py --hour 7
```

---

## Files

| File | Purpose |
|------|---------|
| `tools/generate_x_post.py` | Groq-powered tweet generator. Picks pillar by time slot. |
| `tools/post_to_x.py` | Orchestrates generation → posting → logging |
| `tools/x_scheduler.py` | Runs the 3-slot daily schedule |
| `tools/com.lifealgorithms.xposter.plist` | macOS launchd config for auto-start |
| `.tmp/x_posts.log` | Full operational log |
| `.tmp/x_post_history.jsonl` | JSONL record of every tweet posted |

---

## Troubleshooting

**401 Unauthorized**
→ App doesn't have Write permission. Go to developer.x.com → App settings → User authentication → set Read+Write, then regenerate tokens.

**403 Forbidden**
→ Access token was generated before enabling Write. Regenerate `X_ACCESS_TOKEN` and `X_ACCESS_TOKEN_SECRET`.

**429 Too Many Requests**
→ Hit rate limit. Free tier allows ~17 posts/day. You're posting 3, so this should never happen unless you're also posting manually.

**Scheduler not firing**
→ Check logs at `.tmp/x_scheduler_stderr.log`. Most likely a missing env var or import error.

**Tweet too long**
→ If Groq returns >280 chars, `post_to_x.py` will truncate. Check `.tmp/x_posts.log` for warnings.

---

## Rate Limits (X Free Tier)
- 17 tweets per 24 hours per user
- 3 posts/day = well within limits
- Do not run multiple instances of the scheduler

---

## Content Rotation Logic
- 7am → Mind pillar (focus, productivity, mindset)
- 9am → Body pillar (fitness, energy, health)
- 12pm → Money pillar (online income, side hustles)
- Every 4th day: all slots → Tech (AI, tools, trends)
- 4 prompt variations per pillar → 16 unique prompts before repeating
- Groq temperature 0.85 → natural variation even on repeat prompts
