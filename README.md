# The Mantraa - AI Automation Hub 🍛

AI-powered social media and review management for The Mantraa Barcelona.

## Features

- 🎬 **Content Studio** - Generate AI scripts for Instagram Reels & TikTok
- ⭐ **Review Manager** - Auto-respond to positive reviews, alerts for negative
- 📅 **Post Scheduler** - Schedule and automate social media posts
- 🤖 **Claude AI** - Intelligent content and response generation
- ⏰ **Background Jobs** - Automatic posting and review monitoring

## Tech Stack

- **Backend**: Python FastAPI (async, modern, fast)
- **Database**: SQLite with SQLAlchemy (async)
- **AI**: Claude API (Anthropic)
- **Scheduler**: APScheduler for background tasks
- **Frontend**: Vanilla JS + TailwindCSS

## Quick Start

```bash
# Clone
git clone https://github.com/YOUR_USERNAME/mantraa-automation.git
cd mantraa-automation

# Setup
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Run
uvicorn app.main:app --reload
```

Visit http://localhost:8000

## Deploy

### Railway / Render (Recommended)
1. Push to GitHub
2. Connect repo
3. Add env var: `CLAUDE_API_KEY`
4. Deploy!

### Docker
```bash
docker build -t mantraa .
docker run -p 8000:8000 -e CLAUDE_API_KEY=sk-ant-... mantraa
```

## API Endpoints

- `GET /api/settings` - Get settings
- `PUT /api/settings` - Update settings
- `POST /api/ai/generate-script` - Generate content script
- `POST /api/ai/generate-response` - Generate review response
- `GET /api/reviews` - Get reviews
- `POST /api/reviews` - Manage reviews
- `GET /api/posts` - Get scheduled posts
- `POST /api/upload` - Upload media

## License

MIT
