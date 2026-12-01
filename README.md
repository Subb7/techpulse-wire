# TechPulse Wire — Automated ₹0 AI, Agents & Trending Repos Blog

A laser-focused, zero-cost autonomous publication covering **AI & Models**, **AI Tools**, **Agents & Automation**, and **Trending GitHub Repos** — powered by GitHub Actions, Blog + YouTube RSS + GitHub Trending API, free-tier LLM fallback routing, and GitHub Pages.

## 4 Focused Pillars
1. **AI & Models** (`ai-models`) — OpenAI, Hugging Face, Simon Willison, The AI Daily Brief (YouTube)
2. **AI Tools** (`ai-tools`) — TechCrunch AI, Product Hunt, Notebookcheck AI/Open-Source
3. **Agents & Automation** (`ai-agents`) — LangChain, GitHub AI Blog, Fireship (YouTube)
4. **Trending Repos** (`trending-repos`) — Live GitHub Trending AI Search API + Hacker News Show HN

## Go Live in 2 Minutes
1. Move `docs/publish.yml` to `.github/workflows/publish.yml` (GitHub UI → **Add file → Create new file**).
2. Go to **Settings → Secrets and variables → Actions** and add `GEMINI_API_KEY` (free from Google AI Studio). Optionally add `GROQ_API_KEY` or `OPENROUTER_API_KEY` for automatic fallback.
3. Go to **Settings → Pages → Source** and choose **GitHub Actions**.
4. Open **Actions → Automated Tech Blog Pipeline & Deploy → Run workflow**.
5. Your live site will publish at `https://Subb7.github.io/techpulse-wire/`.
