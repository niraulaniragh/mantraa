import anthropic
from app.config import get_settings
from app.database import async_session, Settings, ActivityLog
from sqlalchemy import select
from datetime import datetime


async def get_claude_client() -> anthropic.Anthropic:
    """Get Anthropic client with API key from settings."""
    async with async_session() as session:
        result = await session.execute(select(Settings).where(Settings.id == 1))
        settings = result.scalar_one_or_none()
        
        api_key = settings.claude_api_key if settings else None
        if not api_key:
            api_key = get_settings().claude_api_key
        
        if not api_key:
            raise ValueError("Claude API key not configured. Add it in Settings.")
        
        return anthropic.Anthropic(api_key=api_key)


async def log_activity(action: str, details: str = None, status: str = "success", 
                       entity_type: str = None, entity_id: int = None):
    """Log an activity to the database."""
    async with async_session() as session:
        log = ActivityLog(
            action=action,
            details=details,
            status=status,
            entity_type=entity_type,
            entity_id=entity_id
        )
        session.add(log)
        await session.commit()


async def generate_script(
    content_type: str,
    platform: str,
    focus: str,
    tone: str,
    media_description: str = None
) -> str:
    """Generate a content script using Claude AI."""
    
    client = await get_claude_client()
    
    # Get business settings
    async with async_session() as session:
        result = await session.execute(select(Settings).where(Settings.id == 1))
        settings = result.scalar_one_or_none()
    
    business_name = settings.business_name if settings else "The Mantraa Barcelona"
    brand_voice = settings.brand_voice if settings else "Warm & Welcoming"
    hashtags = settings.hashtags if settings else "#TheMantraa #BarcelonaFood"
    keywords = settings.keywords if settings else "authentic, traditional, Indian flavors"
    
    prompt = f"""You are a social media content expert for {business_name}, an authentic Indian restaurant in Barcelona.

Create a {content_type} script for {platform} with the following parameters:
- Focus: {focus}
- Tone: {tone}
- Brand Voice: {brand_voice}
{f'- Media Description: {media_description}' if media_description else ''}

The script should:
1. Have a strong hook in the first 1-3 seconds that stops the scroll
2. Be engaging, authentic, and reflect the restaurant's personality
3. Include specific timestamps and scene directions for video content
4. Build emotional connection with the audience
5. End with a clear, compelling call-to-action
6. Include relevant hashtags: {hashtags}
7. Naturally incorporate keywords: {keywords}

Format the script clearly with:
- [HOOK - 0:00-0:03] for the attention-grabbing opening
- [SCENE X - timestamps] for each section with specific visual directions
- [CTA - final timestamps] for the call-to-action
- Hashtags at the end

For reels/TikTok: Keep it under 60 seconds, punchy and trendy.
For posts: Write a compelling caption that tells a story.

Make it feel authentic to an Indian restaurant in Barcelona - blend cultures, celebrate flavors."""

    response = client.messages.create(
        model=get_settings().claude_model,
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}]
    )
    
    script = response.content[0].text
    
    await log_activity(
        action="Generated AI script",
        details=f"{content_type} for {platform} - Focus: {focus}",
        entity_type="content"
    )
    
    return script


async def generate_review_response(
    author_name: str,
    rating: int,
    text: str,
    platform: str
) -> str:
    """Generate a review response using Claude AI."""
    
    client = await get_claude_client()
    
    # Get business settings
    async with async_session() as session:
        result = await session.execute(select(Settings).where(Settings.id == 1))
        settings = result.scalar_one_or_none()
    
    business_name = settings.business_name if settings else "The Mantraa Barcelona"
    brand_voice = settings.brand_voice if settings else "Warm & Welcoming"
    
    prompt = f"""You are the owner responding to a customer review for {business_name}, an authentic Indian restaurant in Barcelona.

Review Details:
- Platform: {platform}
- Author: {author_name}
- Rating: {rating}/5 stars
- Review: "{text}"

Write a {brand_voice.lower()} response that:
1. Thanks {author_name} personally and warmly
2. Acknowledges SPECIFIC points they mentioned (dishes, service, ambiance)
3. Reflects the restaurant's warm Indian hospitality
4. If 4 stars: Gently acknowledge room for improvement without being defensive
5. If 5 stars: Express genuine gratitude and invite them to try something new next time
6. Include a personal touch that makes them feel valued
7. Keep it concise (2-4 sentences)
8. Use 1-2 emojis naturally (🙏 works well for Indian hospitality)

IMPORTANT:
- Do NOT be generic or corporate
- Do NOT use phrases like "valued customer" or "your feedback is important"
- DO sound like a real person who loves their restaurant
- DO reference Barcelona or the local experience if relevant"""

    response = client.messages.create(
        model=get_settings().claude_model,
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}]
    )
    
    review_response = response.content[0].text
    
    await log_activity(
        action="Generated AI review response",
        details=f"{platform} - {rating}★ from {author_name}",
        entity_type="review"
    )
    
    return review_response


async def generate_caption(
    platform: str,
    content_type: str,
    description: str
) -> str:
    """Generate a social media caption using Claude AI."""
    
    client = await get_claude_client()
    
    async with async_session() as session:
        result = await session.execute(select(Settings).where(Settings.id == 1))
        settings = result.scalar_one_or_none()
    
    business_name = settings.business_name if settings else "The Mantraa Barcelona"
    hashtags = settings.hashtags if settings else "#TheMantraa #BarcelonaFood"
    
    prompt = f"""Write a {platform} caption for {business_name}, an Indian restaurant in Barcelona.

Content: {content_type}
Description: {description}

Requirements:
- Engaging first line that hooks readers
- 2-3 sentences max before hashtags
- Clear CTA (visit, book, link in bio, etc.)
- Hashtags: {hashtags}
- 2-3 emojis used naturally
- {'Shorter and trendier for TikTok' if platform == 'tiktok' else 'Slightly longer storytelling for Instagram'}

Sound authentic, not promotional."""

    response = client.messages.create(
        model=get_settings().claude_model,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )
    
    return response.content[0].text
