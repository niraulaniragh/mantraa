"""
Background task scheduler for auto-posting and review monitoring.
Uses APScheduler for cron-like scheduling.
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta
from sqlalchemy import select, and_
from app.database import async_session, ScheduledPost, Review, Settings, Content
from app.services import instagram, tiktok, google_business
from app.services.ai import generate_review_response, log_activity
import asyncio

scheduler = AsyncIOScheduler()


async def publish_scheduled_posts():
    """Check and publish any posts that are due."""
    async with async_session() as session:
        # Find posts that are due
        now = datetime.utcnow()
        result = await session.execute(
            select(ScheduledPost).where(
                and_(
                    ScheduledPost.status == "scheduled",
                    ScheduledPost.scheduled_time <= now
                )
            )
        )
        posts = result.scalars().all()
        
        for post in posts:
            try:
                # Update status to publishing
                post.status = "publishing"
                await session.commit()
                
                # Get content
                content = None
                if post.content_id:
                    content_result = await session.execute(
                        select(Content).where(Content.id == post.content_id)
                    )
                    content = content_result.scalar_one_or_none()
                
                caption = content.caption if content else "Check out The Mantraa! 🍛"
                
                # Publish based on platform
                if post.platform == "instagram":
                    # For now, we'd need the media URL
                    # In production, this would be stored with the content
                    await log_activity(
                        "Scheduled post ready",
                        f"Instagram post {post.id} ready for manual publish (media URL needed)",
                        status="warning"
                    )
                    post.status = "pending_media"
                
                elif post.platform == "tiktok":
                    await log_activity(
                        "Scheduled post ready",
                        f"TikTok post {post.id} ready for manual publish (media URL needed)",
                        status="warning"
                    )
                    post.status = "pending_media"
                
                await session.commit()
                
            except Exception as e:
                post.status = "failed"
                post.error_message = str(e)
                post.retry_count += 1
                await session.commit()
                
                await log_activity(
                    "Failed to publish scheduled post",
                    f"Post {post.id}: {str(e)}",
                    status="error"
                )


async def check_and_respond_to_reviews():
    """Check for new reviews and auto-respond to positive ones."""
    async with async_session() as session:
        # Get settings
        settings_result = await session.execute(select(Settings).where(Settings.id == 1))
        settings = settings_result.scalar_one_or_none()
        
        if not settings or not settings.auto_respond_positive:
            return
        
        # Fetch new reviews from Google
        try:
            await google_business.fetch_reviews()
        except Exception as e:
            await log_activity("Failed to fetch reviews", str(e), status="error")
            return
        
        # Find unresponded positive reviews
        result = await session.execute(
            select(Review).where(
                and_(
                    Review.response_status == "pending",
                    Review.rating >= 4,  # Only positive reviews
                    Review.is_negative == False
                )
            )
        )
        reviews = result.scalars().all()
        
        for review in reviews:
            try:
                # Generate AI response
                ai_response = await generate_review_response(
                    author_name=review.author_name,
                    rating=review.rating,
                    text=review.text,
                    platform=review.platform
                )
                
                review.ai_response = ai_response
                review.response_status = "ai_generated"
                await session.commit()
                
                # If auto-respond is enabled, send immediately
                if settings.auto_respond_positive:
                    if review.platform == "Google" and review.platform_review_id:
                        try:
                            await google_business.reply_to_review(
                                review.platform_review_id,
                                ai_response
                            )
                            review.response = ai_response
                            review.response_time = datetime.utcnow()
                            review.response_status = "sent"
                            await session.commit()
                        except Exception as e:
                            await log_activity(
                                "Failed to send review response",
                                f"Review {review.id}: {str(e)}",
                                status="error"
                            )
                
            except Exception as e:
                await log_activity(
                    "Failed to generate review response",
                    f"Review {review.id}: {str(e)}",
                    status="error"
                )


async def send_negative_review_alerts():
    """Send email alerts for negative reviews."""
    async with async_session() as session:
        # Get settings
        settings_result = await session.execute(select(Settings).where(Settings.id == 1))
        settings = settings_result.scalar_one_or_none()
        
        if not settings or not settings.email:
            return
        
        threshold = settings.negative_review_threshold or 3
        
        # Find negative reviews that haven't been alerted
        result = await session.execute(
            select(Review).where(
                and_(
                    Review.rating <= threshold,
                    Review.email_alert_sent == False
                )
            )
        )
        reviews = result.scalars().all()
        
        for review in reviews:
            # In production, send email here
            await log_activity(
                "Negative review alert",
                f"{review.platform} - {review.rating}★ from {review.author_name}",
                status="warning",
                entity_type="review",
                entity_id=review.id
            )
            
            review.email_alert_sent = True
            await session.commit()


def start_scheduler():
    """Start the background scheduler."""
    # Check for scheduled posts every minute
    scheduler.add_job(
        publish_scheduled_posts,
        IntervalTrigger(minutes=1),
        id="publish_posts",
        replace_existing=True
    )
    
    # Check for new reviews every 15 minutes
    scheduler.add_job(
        check_and_respond_to_reviews,
        IntervalTrigger(minutes=15),
        id="check_reviews",
        replace_existing=True
    )
    
    # Send negative review alerts every 5 minutes
    scheduler.add_job(
        send_negative_review_alerts,
        IntervalTrigger(minutes=5),
        id="negative_alerts",
        replace_existing=True
    )
    
    scheduler.start()


def stop_scheduler():
    """Stop the background scheduler."""
    scheduler.shutdown()
