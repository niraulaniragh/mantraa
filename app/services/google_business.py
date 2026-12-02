import httpx
from app.database import async_session, Settings, Review
from app.services.ai import log_activity
from sqlalchemy import select
from datetime import datetime

GOOGLE_API_URL = "https://mybusinessbusinessinformation.googleapis.com/v1"
GOOGLE_REVIEWS_API = "https://mybusiness.googleapis.com/v4"


async def get_access_token() -> tuple[str, str]:
    """Get Google access token (refresh if needed) and location ID."""
    from app.config import get_settings
    config = get_settings()
    
    async with async_session() as session:
        result = await session.execute(select(Settings).where(Settings.id == 1))
        settings = result.scalar_one_or_none()
        
        refresh_token = settings.google_refresh_token if settings else None
        location_id = settings.google_location_id if settings else None
        
        if not refresh_token:
            raise ValueError("Google Business not connected. Please connect in Settings.")
        
        if not location_id:
            raise ValueError("Google Location ID not configured.")
        
        # Refresh access token
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": config.google_client_id,
                    "client_secret": config.google_client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token"
                }
            )
            
            data = response.json()
            if "error" in data:
                raise ValueError(f"Failed to refresh token: {data.get('error_description', data['error'])}")
            
            return data["access_token"], location_id


def _star_rating_to_int(rating: str) -> int:
    """Convert Google's star rating enum to integer."""
    ratings = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5}
    return ratings.get(rating, 0)


async def fetch_reviews() -> list[dict]:
    """Fetch reviews from Google Business Profile and store in database."""
    access_token, location_id = await get_access_token()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{GOOGLE_REVIEWS_API}/{location_id}/reviews",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        
        data = response.json()
        
        if "error" in data:
            raise ValueError(data["error"].get("message", "Failed to fetch reviews"))
        
        reviews = data.get("reviews", [])
        
        # Store in database
        async with async_session() as session:
            for review in reviews:
                rating = _star_rating_to_int(review.get("starRating", "FIVE"))
                
                # Check if review already exists
                existing = await session.execute(
                    select(Review).where(Review.platform_review_id == review["reviewId"])
                )
                if existing.scalar_one_or_none():
                    continue
                
                db_review = Review(
                    platform="Google",
                    platform_review_id=review["reviewId"],
                    author_name=review["reviewer"]["displayName"],
                    author_photo=review["reviewer"].get("profilePhotoUrl"),
                    rating=rating,
                    text=review.get("comment", ""),
                    review_time=datetime.fromisoformat(review["createTime"].replace("Z", "+00:00")),
                    is_negative=rating < 4
                )
                session.add(db_review)
            
            await session.commit()
        
        await log_activity("Fetched Google reviews", f"{len(reviews)} reviews")
        
        return [
            {
                "review_id": r["reviewId"],
                "author": r["reviewer"]["displayName"],
                "rating": _star_rating_to_int(r.get("starRating", "FIVE")),
                "text": r.get("comment", ""),
                "time": r["createTime"],
                "has_reply": "reviewReply" in r
            }
            for r in reviews
        ]


async def reply_to_review(review_id: str, comment: str) -> None:
    """Reply to a Google review."""
    access_token, location_id = await get_access_token()
    
    async with httpx.AsyncClient() as client:
        response = await client.put(
            f"{GOOGLE_REVIEWS_API}/{location_id}/reviews/{review_id}/reply",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json={"comment": comment}
        )
        
        if response.status_code not in (200, 201):
            data = response.json()
            raise ValueError(data.get("error", {}).get("message", "Failed to reply"))
        
        await log_activity("Replied to Google review", f"Review ID: {review_id}")


async def upload_photo(photo_url: str, category: str = "FOOD_AND_DRINK") -> dict:
    """
    Upload a photo to Google Business Profile.
    
    Categories: COVER, PROFILE, LOGO, EXTERIOR, INTERIOR, PRODUCT, 
                AT_WORK, FOOD_AND_DRINK, MENU, COMMON_AREA, ROOMS, TEAMS, ADDITIONAL
    """
    access_token, location_id = await get_access_token()
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{GOOGLE_API_URL}/{location_id}/media",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json={
                "mediaFormat": "PHOTO",
                "locationAssociation": {"category": category},
                "sourceUrl": photo_url
            }
        )
        
        data = response.json()
        
        if "error" in data:
            raise ValueError(data["error"].get("message", "Failed to upload photo"))
        
        await log_activity("Uploaded photo to Google Business", f"Category: {category}")
        
        return data


async def get_photos() -> list[dict]:
    """Get all photos from Google Business Profile."""
    access_token, location_id = await get_access_token()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{GOOGLE_API_URL}/{location_id}/media",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        
        data = response.json()
        return data.get("mediaItems", [])
