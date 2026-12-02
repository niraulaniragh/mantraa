from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
import os
import aiofiles
import uuid

from app.database import get_db, Settings, Review, ScheduledPost, Content, Media, ActivityLog
from app.services.ai import generate_script, generate_review_response, log_activity

router = APIRouter()

# ==================== SCHEMAS ====================

class SettingsUpdate(BaseModel):
    business_name: Optional[str] = None
    website: Optional[str] = None
    email: Optional[str] = None
    brand_voice: Optional[str] = None
    language: Optional[str] = None
    hashtags: Optional[str] = None
    keywords: Optional[str] = None
    posts_per_day: Optional[int] = None
    auto_respond_positive: Optional[bool] = None
    negative_review_threshold: Optional[int] = None
    claude_api_key: Optional[str] = None

class GenerateScriptRequest(BaseModel):
    contentType: str
    platform: str
    focus: str
    tone: str
    mediaDescription: Optional[str] = None

class GenerateResponseRequest(BaseModel):
    authorName: str
    rating: int
    text: str
    platform: str

class ReviewAction(BaseModel):
    action: str
    reviewId: Optional[int] = None
    response: Optional[str] = None
    platform: Optional[str] = None
    author_name: Optional[str] = None
    rating: Optional[int] = None
    text: Optional[str] = None

class PostAction(BaseModel):
    action: str
    postId: Optional[int] = None
    platform: Optional[str] = None
    scheduledTime: Optional[str] = None
    contentId: Optional[int] = None

# ==================== SETTINGS ====================

@router.get("/settings")
async def get_settings(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings = result.scalar_one_or_none()
    
    if not settings:
        return {}
    
    # Convert to dict and hide sensitive data
    data = {
        "id": settings.id,
        "business_name": settings.business_name,
        "website": settings.website,
        "email": settings.email,
        "brand_voice": settings.brand_voice,
        "language": settings.language,
        "hashtags": settings.hashtags,
        "keywords": settings.keywords,
        "posts_per_day": settings.posts_per_day,
        "auto_respond_positive": settings.auto_respond_positive,
        "negative_review_threshold": settings.negative_review_threshold,
        "claude_api_key": f"••••••{settings.claude_api_key[-4:]}" if settings.claude_api_key else None,
        "instagram_access_token": "Connected" if settings.instagram_access_token else None,
        "tiktok_access_token": "Connected" if settings.tiktok_access_token else None,
        "google_refresh_token": "Connected" if settings.google_refresh_token else None,
    }
    
    return data

@router.put("/settings")
async def update_settings(data: SettingsUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings = result.scalar_one_or_none()
    
    if not settings:
        settings = Settings(id=1)
        db.add(settings)
    
    # Update only provided fields
    update_data = data.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in update_data.items():
        setattr(settings, key, value)
    
    settings.updated_at = datetime.utcnow()
    await db.commit()
    
    await log_activity("Updated settings", ", ".join(update_data.keys()))
    
    return {"success": True}

# ==================== AI ====================

@router.post("/ai/generate-script")
async def api_generate_script(data: GenerateScriptRequest):
    try:
        script = await generate_script(
            content_type=data.contentType,
            platform=data.platform,
            focus=data.focus,
            tone=data.tone,
            media_description=data.mediaDescription
        )
        return {"script": script}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/ai/generate-response")
async def api_generate_response(data: GenerateResponseRequest):
    try:
        response = await generate_review_response(
            author_name=data.authorName,
            rating=data.rating,
            text=data.text,
            platform=data.platform
        )
        return {"response": response}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== REVIEWS ====================

@router.get("/reviews")
async def get_reviews(
    platform: Optional[str] = None,
    responded: Optional[str] = None,
    limit: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    query = select(Review)
    
    if platform:
        query = query.where(Review.platform == platform)
    
    if responded == "true":
        query = query.where(Review.response.isnot(None))
    elif responded == "false":
        query = query.where(Review.response.is_(None))
    
    query = query.order_by(desc(Review.review_time))
    
    if limit:
        query = query.limit(limit)
    
    result = await db.execute(query)
    reviews = result.scalars().all()
    
    return {"reviews": [
        {
            "id": r.id,
            "platform": r.platform,
            "platform_review_id": r.platform_review_id,
            "author_name": r.author_name,
            "rating": r.rating,
            "text": r.text,
            "review_time": r.review_time.isoformat() if r.review_time else None,
            "response": r.response,
            "response_status": r.response_status,
            "is_negative": r.is_negative
        }
        for r in reviews
    ]}

@router.post("/reviews")
async def manage_reviews(data: ReviewAction, db: AsyncSession = Depends(get_db)):
    if data.action == "respond":
        if not data.reviewId or not data.response:
            raise HTTPException(status_code=400, detail="Missing reviewId or response")
        
        result = await db.execute(select(Review).where(Review.id == data.reviewId))
        review = result.scalar_one_or_none()
        
        if not review:
            raise HTTPException(status_code=404, detail="Review not found")
        
        review.response = data.response
        review.response_time = datetime.utcnow()
        review.response_status = "sent"
        await db.commit()
        
        await log_activity("Responded to review", f"Review ID: {data.reviewId}")
        
        return {"success": True}
    
    elif data.action == "add":
        # Add test review
        review = Review(
            platform=data.platform or "Google",
            author_name=data.author_name or "Test User",
            rating=data.rating or 5,
            text=data.text or "Great food!",
            review_time=datetime.utcnow(),
            is_negative=(data.rating or 5) < 4
        )
        db.add(review)
        await db.commit()
        
        return {"success": True, "id": review.id}
    
    raise HTTPException(status_code=400, detail="Invalid action")

# ==================== POSTS ====================

@router.get("/posts")
async def get_posts(
    status: Optional[str] = None,
    platform: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    query = select(ScheduledPost)
    
    if status:
        query = query.where(ScheduledPost.status == status)
    
    if platform:
        query = query.where(ScheduledPost.platform == platform)
    
    query = query.order_by(ScheduledPost.scheduled_time)
    
    result = await db.execute(query)
    posts = result.scalars().all()
    
    return {"posts": [
        {
            "id": p.id,
            "platform": p.platform,
            "scheduled_time": p.scheduled_time.isoformat() if p.scheduled_time else None,
            "status": p.status,
            "title": None,  # Would join with content
        }
        for p in posts
    ]}

@router.post("/posts")
async def manage_posts(data: PostAction, db: AsyncSession = Depends(get_db)):
    if data.action == "schedule":
        if not data.platform or not data.scheduledTime:
            raise HTTPException(status_code=400, detail="Missing platform or scheduledTime")
        
        post = ScheduledPost(
            platform=data.platform,
            scheduled_time=datetime.fromisoformat(data.scheduledTime.replace("Z", "+00:00")),
            content_id=data.contentId
        )
        db.add(post)
        await db.commit()
        
        await log_activity("Scheduled post", f"{data.platform} at {data.scheduledTime}")
        
        return {"success": True, "postId": post.id}
    
    elif data.action == "cancel":
        if not data.postId:
            raise HTTPException(status_code=400, detail="Missing postId")
        
        result = await db.execute(select(ScheduledPost).where(ScheduledPost.id == data.postId))
        post = result.scalar_one_or_none()
        
        if post:
            post.status = "cancelled"
            await db.commit()
            await log_activity("Cancelled post", f"Post ID: {data.postId}")
        
        return {"success": True}
    
    raise HTTPException(status_code=400, detail="Invalid action")

# ==================== ACTIVITY ====================

@router.get("/activity")
async def get_activity(limit: int = 10, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ActivityLog)
        .order_by(desc(ActivityLog.created_at))
        .limit(limit)
    )
    activities = result.scalars().all()
    
    return {"activities": [
        {
            "id": a.id,
            "action": a.action,
            "details": a.details,
            "status": a.status,
            "created_at": a.created_at.isoformat() if a.created_at else None
        }
        for a in activities
    ]}

# ==================== UPLOAD ====================

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload")
async def upload_files(files: List[UploadFile] = File(...), db: AsyncSession = Depends(get_db)):
    uploaded = []
    
    for file in files:
        # Generate unique filename
        ext = os.path.splitext(file.filename)[1]
        filename = f"{uuid.uuid4()}{ext}"
        filepath = os.path.join(UPLOAD_DIR, filename)
        
        # Save file
        async with aiofiles.open(filepath, 'wb') as f:
            content = await file.read()
            await f.write(content)
        
        # Store in database
        media = Media(
            filename=filename,
            original_name=file.filename,
            mime_type=file.content_type or "application/octet-stream",
            size=len(content),
            path=f"/uploads/{filename}"
        )
        db.add(media)
        await db.commit()
        await db.refresh(media)
        
        uploaded.append({
            "id": media.id,
            "filename": filename,
            "originalName": file.filename,
            "path": media.path
        })
    
    await log_activity("Uploaded media", f"{len(uploaded)} file(s)")
    
    return {"success": True, "files": uploaded}
