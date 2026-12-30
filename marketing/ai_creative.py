"""
marketing/ai_creative.py — Phase 6: AI Ad Creative Engine
===========================================================
SAFETY CONTRACT:
  - This service ONLY generates and stores AdVariant records.
  - It NEVER modifies Campaign budgets.
  - It NEVER publishes to any ad platform automatically.
  - It NEVER spends money.
  - All variants start with approved=False.
  - Only an admin with explicit permission can call variant.approve().
"""
from __future__ import annotations

import json
import logging
import random
import re
import time

logger = logging.getLogger(__name__)

# ── PROMPT TEMPLATES ──────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert digital marketing copywriter specializing in high-converting ad creatives.
You optimize for {optimization_goal}.
Output ONLY valid JSON — a list of {count} objects, each with key "content".
No markdown, no extra text, just the JSON array."""

PROMPTS = {
    "ad_copy": """Generate {count} ad copy variations for {platform} ads.
Campaign: {campaign_name}
Objective: {objective}
Business: {company_name}
Key message: {ai_prompt}
Optimization goal: {optimization_goal}
Each ad copy should be 50-150 words, compelling and platform-specific.""",

    "headline": """Generate {count} headline variations for {platform} ads.
Campaign: {campaign_name}
Business: {company_name}
Key message: {ai_prompt}
Each headline should be 5-10 words, punchy and action-oriented.""",

    "cta": """Generate {count} Call-To-Action variations for {platform}.
Campaign: {campaign_name}
Objective: {objective}
Each CTA should be 2-6 words, urgent and clear.""",

    "caption": """Generate {count} social media caption variations for {platform}.
Campaign: {campaign_name}
Business: {company_name}
Key message: {ai_prompt}
Each caption should be engaging, conversational, with emoji where appropriate.""",

    "hashtags": """Generate {count} sets of relevant hashtags for {platform}.
Campaign: {campaign_name}
Business: {company_name}
Each set should have 10-20 hashtags, mixing popular and niche tags.
Format each set as a single line of space-separated hashtags.""",

    "video_script": """Generate {count} video ad script variations for {platform}.
Campaign: {campaign_name}
Business: {company_name}
Duration: 30-60 seconds
Include: Hook (5s), Problem (10s), Solution (20s), CTA (5s).
Format with [SCENE] labels.""",

    "reel_script": """Generate {count} Reel/Short video script variations.
Campaign: {campaign_name}
Business: {company_name}
Duration: 15-30 seconds
Start with a hook that stops the scroll. Be trendy and visual.""",

    "image_concept": """Generate {count} image concept briefs for {platform} ad creatives.
Campaign: {campaign_name}
Business: {company_name}
Each concept should describe: background, foreground, colors, text overlay, emotion, CTA placement.""",

    "variation": """Generate {count} complete ad variations for {platform}.
Campaign: {campaign_name}
Objective: {objective}
Business: {company_name}
Key message: {ai_prompt}
Each variation must include:
- headline (max 8 words)
- primary_text (max 125 words)
- cta (max 4 words)
- description (max 20 words)
Format each as JSON with those keys inside the "content" field.""",
}

# ── Score estimation (rule-based, no external model needed) ───────────────────

def _estimate_score(content: str, variant_type: str, optimization_goal: str) -> float:
    """Simple heuristic score 0–100 based on content signals."""
    score = 50.0
    text = content.lower()

    # Power words boost
    power_words = ["free", "exclusive", "limited", "now", "today", "guaranteed",
                   "proven", "instant", "save", "get", "discover", "boost"]
    score += sum(2.0 for w in power_words if w in text)

    # Question mark = curiosity hook
    if "?" in content:
        score += 3

    # Numbers / specificity
    if re.search(r"\d+", content):
        score += 5

    # Emoji presence for caption/reel
    if variant_type in ("caption", "reel_script") and re.search(r"[\U0001F300-\U0001FFFF]", content):
        score += 4

    # Length penalties
    words = len(content.split())
    if variant_type in ("headline", "cta") and words > 12:
        score -= 8
    if variant_type == "ad_copy" and words < 20:
        score -= 5

    # Clamp
    return round(min(max(score, 10.0), 100.0), 1)


def _predicted_ctr(score: float) -> float:
    return round(score * 0.0012 + random.uniform(0, 0.004), 4)


def _predicted_cpl(score: float, objective: str) -> float | None:
    if objective in ("lead_generation", "conversions"):
        base = max(10.0, 200.0 - score)
        return round(base + random.uniform(-10, 10), 2)
    return None


# ── AI Call (real or stub) ────────────────────────────────────────────────────

def _call_ai(prompt: str, system: str, count: int) -> list[str]:
    """
    Try to call the real AI backend (OpenAI / Gemini via settings).
    Falls back to rule-based stubs so the system always works, even offline.
    """
    try:
        from django.conf import settings as ds

        ai_key = getattr(ds, "OPENAI_API_KEY", None) or getattr(ds, "AI_API_KEY", None)
        if ai_key:
            import urllib.request
            body = json.dumps({
                "model": getattr(ds, "AI_CREATIVE_MODEL", "gpt-3.5-turbo"),
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user",   "content": prompt},
                ],
                "temperature": 0.85,
                "max_tokens":  2000,
            }).encode()
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=body,
                headers={"Authorization": f"Bearer {ai_key}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
                raw = data["choices"][0]["message"]["content"]
                items = json.loads(raw)
                return [item["content"] for item in items][:count]
    except Exception as exc:
        logger.warning("AI creative call failed (%s) — using stub generator", exc)

    # ── Stub generator (always works, offline-safe) ──────────────────────────
    return _stub_generate(prompt, count)


def _stub_generate(prompt: str, count: int) -> list[str]:
    """Rule-based fallback creative generator — professional quality stubs."""
    templates = {
        "ad_copy": [
            "Transform your business today! Our solution delivers real results. Limited spots available — act now and see the difference.",
            "Stop struggling with outdated methods. Discover the smarter way to grow. Join thousands of successful businesses already using our platform.",
            "Your competition is already ahead. Don't fall behind. Get started today and take control of your business growth.",
            "Real results, real fast. Our proven system helps businesses like yours generate more leads, close more deals, and scale faster.",
            "The #1 solution trusted by 10,000+ businesses. Start your free trial today — no credit card required.",
        ],
        "headline": [
            "Grow Your Business 10x Faster",
            "More Leads. Less Effort. Real Results.",
            "The Smart Way to Generate Leads",
            "Stop Losing Customers to Competitors",
            "Your Business Deserves Better Results",
        ],
        "cta": ["Get Started Now", "Claim Free Trial", "Book a Demo", "Learn More", "Start Today"],
        "caption": [
            "🚀 Big things are happening! Ready to level up your business? Click the link in bio to learn how we're helping businesses like yours achieve 10x growth. 💼✨ #BusinessGrowth #Success",
            "💡 The secret to scaling fast? Work smarter, not harder. Our platform gives you the tools to generate leads on autopilot. 🔥 #Entrepreneurship #Marketing",
            "📈 Numbers don't lie. Our clients are seeing incredible results. Want to join them? DM us or visit the link in bio! #Results #Growth",
        ],
        "hashtags": [
            "#business #marketing #growth #entrepreneur #success #leads #sales #digitalmarketing #branding #startup",
            "#smallbusiness #localbusiness #businesstips #marketingstrategy #growthhacking #onlinemarketing #leadgeneration #ROI #conversion",
            "#india #indianbusiness #businessindia #startupindia #makeinIndia #B2B #B2C #sales #revenue #profit",
        ],
        "video_script": [
            "[HOOK] Are you tired of wasting money on ads that don't work?\n[PROBLEM] Most businesses struggle to generate quality leads consistently.\n[SOLUTION] Our AI-powered platform changes that completely. Set up in minutes, see results in days.\n[CTA] Click below to start your free trial today!",
        ],
        "reel_script": [
            "POV: Your business is finally generating leads on autopilot 🔥\n[Show dashboard with leads coming in]\n\"Wait — how?\" 👇\n[Text overlay: 3 steps to automated leads]\nStep 1: Connect your channels\nStep 2: AI does the work\nStep 3: Close more deals\nLink in bio to get started!",
        ],
        "image_concept": [
            "Background: Deep navy gradient (#0f172a to #1e3a5f). Foreground: Split screen — left shows frustrated business owner, right shows same person smiling at laptop with graph going up. Text overlay: 'Before vs After Our Platform' in bold white. CTA button: Orange 'Get Started' pill shape. Emotion: Transformation and hope.",
        ],
        "variation": [
            '{"headline": "Grow Your Business 10x", "primary_text": "Stop losing leads to competitors. Our proven platform delivers real results for businesses like yours. Join 10,000+ happy clients.", "cta": "Start Free Trial", "description": "No credit card required. Cancel anytime."}',
        ],
    }

    # Figure out which template list to use
    for key in templates:
        if key in prompt.lower():
            pool = templates[key]
            break
    else:
        pool = templates["ad_copy"]

    # Cycle through pool and repeat/vary as needed
    results = []
    for i in range(count):
        base = pool[i % len(pool)]
        # Add variant numbering in metadata comment style
        results.append(base if i < len(pool) else f"{base} (variant {i+1})")
    return results


# ── Public API ────────────────────────────────────────────────────────────────

def generate_ad_variants(
    campaign,
    variant_type: str,
    count: int = 5,
    optimization_goal: str = "ctr",
    actor=None,
) -> list:
    """
    Generate `count` AI ad creative variants for `campaign`.

    Returns a list of saved AdVariant instances.
    All start with approved=False.

    Args:
        campaign: Campaign model instance
        variant_type: one of AdVariant.VariantType values
        count: 1–20 (clamped)
        optimization_goal: one of AdVariant.OptimizationGoal values
        actor: User who triggered the generation (for audit trail)
    """
    from marketing.models import AdVariant

    count = max(1, min(int(count), 20))

    prompt_template = PROMPTS.get(variant_type, PROMPTS["ad_copy"])
    company_name = ""
    try:
        company_name = str(campaign.company) if campaign.company else ""
    except Exception:
        pass

    system_msg = SYSTEM_PROMPT.format(
        optimization_goal=optimization_goal,
        count=count,
    )
    user_prompt = prompt_template.format(
        count=count,
        platform=campaign.channel or "social media",
        campaign_name=campaign.name,
        objective=campaign.get_objective_display() if hasattr(campaign, "get_objective_display") else "",
        company_name=company_name,
        ai_prompt=campaign.ai_prompt or "quality products and services",
        optimization_goal=optimization_goal,
    )

    start = time.time()
    contents = _call_ai(user_prompt, system_msg, count)
    elapsed_ms = int((time.time() - start) * 1000)

    variants = []
    for i, content in enumerate(contents, start=1):
        score = _estimate_score(content, variant_type, optimization_goal)
        obj_display = campaign.objective if hasattr(campaign, "objective") else ""
        cpl = _predicted_cpl(score, obj_display)

        variant = AdVariant.objects.create(
            campaign         = campaign,
            created_by       = actor,
            variant_type     = variant_type,
            platform         = campaign.channel or "",
            optimization_goal = optimization_goal,
            content          = content,
            variant_index    = i,
            ai_score         = score,
            predicted_ctr    = _predicted_ctr(score),
            predicted_cpl    = cpl,
            approved         = False,          # SAFETY GATE — always starts unapproved
            generation_metadata = {
                "generator": "ai_creative_engine_v1",
                "model":     getattr(__import__("django.conf", fromlist=["settings"]).settings,
                                     "AI_CREATIVE_MODEL", "stub"),
                "elapsed_ms": elapsed_ms,
                "prompt_length": len(user_prompt),
                "batch_size": count,
                "optimization_goal": optimization_goal,
                "variant_type": variant_type,
            },
        )
        variants.append(variant)

    logger.info(
        "Generated %d AdVariant(s) for campaign#%s [type=%s, goal=%s] in %dms",
        len(variants), campaign.pk, variant_type, optimization_goal, elapsed_ms,
    )
    return variants
