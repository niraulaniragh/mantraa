from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Float
from datetime import datetime
from app.config import get_settings

settings = get_settings()

engine = create_async_engine(settings.database_url, echo=settings.debug)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Settings(Base):
    """Application settings stored in database."""
    __tablename__ = "settings"
    
    id = Column(Integer, primary_key=True, default=1)
    business_name = Column(String(255), default="The Mantraa Barcelona")
    website = Column(String(255), default="https://themantraa.com")
    email = Column(String(255))
    brand_voice = Column(String(100), default="Warm & Welcoming")
    language = Column(String(50), default="English")
    hashtags = Column(Text, default="#TheMantraa #BarcelonaFood #IndianCuisine")
    keywords = Column(Text, default="authentic, traditional, Barcelona, Indian flavors")
    posts_per_day = Column(Integer, default=2)
    auto_respond_positive = Column(Boolean, default=True)
    negative_review_threshold = Column(Integer, default=3)
    
    # API Keys (encrypted in production)
    claude_api_key = Column(Text)
    instagram_access_token = Column(Text)
    instagram_user_id = Column(String(100))
    tiktok_access_token = Column(Text)
    google_refresh_token = Column(Text)
    google_location_id = Column(String(100))
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Media(Base):
    """Uploaded media files."""
    __tablename__ = "media"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(255), nullable=False)
    original_name = Column(String(255), nullable=False)
    mime_type = Column(String(100), nullable=False)
    size = Column(Integer, nullable=False)
    path = Column(String(500), nullable=False)
    thumbnail_path = Column(String(500))
    width = Column(Integer)
    height = Column(Integer)
    duration = Column(Float)  # For videos, in seconds
    status = Column(String(50), default="uploaded")
    created_at = Column(DateTime, default=datetime.utcnow)


class Content(Base):
    """Generated content and scripts."""
    __tablename__ = "content"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    media_id = Column(Integer, ForeignKey("media.id"))
    type = Column(String(50), nullable=False)  # reel, post, story
    platform = Column(String(50), nullable=False)  # instagram, tiktok
    title = Column(String(255))
    script = Column(Text)
    caption = Column(Text)
    hashtags = Column(Text)
    status = Column(String(50), default="draft")  # draft, approved, published
    created_at = Column(DateTime, default=datetime.utcnow)


class ScheduledPost(Base):
    """Posts scheduled for publishing."""
    __tablename__ = "scheduled_posts"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    content_id = Column(Integer, ForeignKey("content.id"))
    platform = Column(String(50), nullable=False)
    scheduled_time = Column(DateTime, nullable=False)
    status = Column(String(50), default="scheduled")  # scheduled, publishing, published, failed, cancelled
    published_at = Column(DateTime)
    platform_post_id = Column(String(100))
    platform_url = Column(String(500))
    engagement_views = Column(Integer, default=0)
    engagement_likes = Column(Integer, default=0)
    engagement_comments = Column(Integer, default=0)
    engagement_shares = Column(Integer, default=0)
    error_message = Column(Text)
    retry_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class Review(Base):
    """Reviews from Google and Tripadvisor."""
    __tablename__ = "reviews"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(50), nullable=False)  # Google, Tripadvisor
    platform_review_id = Column(String(100), unique=True)
    author_name = Column(String(255))
    author_photo = Column(String(500))
    rating = Column(Integer, nullable=False)
    text = Column(Text)
    review_time = Column(DateTime)
    
    # Response
    response = Column(Text)
    response_time = Column(DateTime)
    response_status = Column(String(50), default="pending")  # pending, ai_generated, approved, sent
    ai_response = Column(Text)  # AI-generated response before approval
    
    # Flags
    is_negative = Column(Boolean, default=False)
    email_alert_sent = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)


class GooglePhoto(Base):
    """Photos uploaded to Google Business Profile."""
    __tablename__ = "google_photos"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    media_id = Column(Integer, ForeignKey("media.id"))
    google_photo_id = Column(String(100))
    category = Column(String(50))  # INTERIOR, EXTERIOR, FOOD_AND_DRINK, etc.
    status = Column(String(50), default="pending")
    views = Column(Integer, default=0)
    uploaded_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)


class ActivityLog(Base):
    """Activity log for all AI and automation actions."""
    __tablename__ = "activity_log"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    action = Column(String(255), nullable=False)
    details = Column(Text)
    status = Column(String(50), default="success")  # success, error, warning
    entity_type = Column(String(50))  # review, post, content, etc.
    entity_id = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)


async def init_db():
    """Initialize database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Insert default settings if not exists
    async with async_session() as session:
        result = await session.get(Settings, 1)
        if not result:
            session.add(Settings(id=1))
            await session.commit()


async def get_db():
    """Dependency to get database session."""
    async with async_session() as session:
        yield session
