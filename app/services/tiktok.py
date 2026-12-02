import httpx
from app.database import async_session, Settings
from app.services.ai import log_activity
from sqlalchemy import select

TIKTOK_API_URL = "https://open.tiktokapis.com/v2"


async def get_credentials() -> str:
    """Get TikTok access token from settings."""
    async with async_session() as session:
        result = await session.execute(select(Settings).where(Settings.id == 1))
        settings = result.scalar_one_or_none()
        
        if not settings or not settings.tiktok_access_token:
            raise ValueError("TikTok not connected. Please connect in Settings.")
        
        return settings.tiktok_access_token


async def publish_video(video_url: str, title: str, privacy: str = "PUBLIC_TO_EVERYONE") -> dict:
    """
    Publish a video to TikTok.
    
    Note: TikTok's API requires the video to be accessible via URL.
    Privacy options: PUBLIC_TO_EVERYONE, MUTUAL_FOLLOW_FRIENDS, SELF_ONLY
    """
    access_token = await get_credentials()
    
    async with httpx.AsyncClient(timeout=300.0) as client:
        # Initialize video upload
        init_response = await client.post(
            f"{TIKTOK_API_URL}/post/publish/video/init/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json={
                "post_info": {
                    "title": title[:150],  # TikTok has 150 char limit
                    "privacy_level": privacy,
                    "disable_duet": False,
                    "disable_stitch": False,
                    "disable_comment": False,
                    "video_cover_timestamp_ms": 0
                },
                "source_info": {
                    "source": "PULL_FROM_URL",
                    "video_url": video_url
                }
            }
        )
        
        init_data = init_response.json()
        
        if init_data.get("error", {}).get("code"):
            raise ValueError(init_data["error"].get("message", "Failed to initialize upload"))
        
        publish_id = init_data["data"]["publish_id"]
        
        # Poll for status
        import asyncio
        for _ in range(30):  # Max 5 minutes
            await asyncio.sleep(10)
            
            status_response = await client.post(
                f"{TIKTOK_API_URL}/post/publish/status/fetch/",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json"
                },
                json={"publish_id": publish_id}
            )
            
            status_data = status_response.json()
            status = status_data.get("data", {}).get("status")
            
            if status == "PUBLISH_COMPLETE":
                post_ids = status_data["data"].get("publicly_available_post_id", [])
                await log_activity("Published TikTok video", f"Publish ID: {publish_id}")
                return {
                    "publish_id": publish_id,
                    "post_ids": post_ids
                }
            elif status == "FAILED":
                raise ValueError(status_data["data"].get("fail_reason", "Publishing failed"))
        
        raise ValueError("Publishing timeout - video may still be processing")


async def get_video_insights(video_ids: list[str]) -> list[dict]:
    """Get insights for TikTok videos."""
    access_token = await get_credentials()
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{TIKTOK_API_URL}/video/query/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json={
                "filters": {"video_ids": video_ids},
                "fields": ["id", "like_count", "comment_count", "share_count", "view_count"]
            }
        )
        
        data = response.json()
        
        return [
            {
                "video_id": video["id"],
                "views": video.get("view_count", 0),
                "likes": video.get("like_count", 0),
                "comments": video.get("comment_count", 0),
                "shares": video.get("share_count", 0)
            }
            for video in data.get("data", {}).get("videos", [])
        ]
