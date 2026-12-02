import httpx
from app.database import async_session, Settings
from app.services.ai import log_activity
from sqlalchemy import select

GRAPH_API_URL = "https://graph.facebook.com/v18.0"


async def get_credentials() -> tuple[str, str]:
    """Get Instagram credentials from settings."""
    async with async_session() as session:
        result = await session.execute(select(Settings).where(Settings.id == 1))
        settings = result.scalar_one_or_none()
        
        if not settings or not settings.instagram_access_token or not settings.instagram_user_id:
            raise ValueError("Instagram not connected. Please connect in Settings.")
        
        return settings.instagram_access_token, settings.instagram_user_id


async def publish_image(image_url: str, caption: str) -> dict:
    """Publish an image post to Instagram."""
    access_token, user_id = await get_credentials()
    
    async with httpx.AsyncClient() as client:
        # Step 1: Create media container
        container_response = await client.post(
            f"{GRAPH_API_URL}/{user_id}/media",
            data={
                "image_url": image_url,
                "caption": caption,
                "access_token": access_token
            }
        )
        container_data = container_response.json()
        
        if "error" in container_data:
            raise ValueError(container_data["error"].get("message", "Failed to create container"))
        
        container_id = container_data["id"]
        
        # Step 2: Publish the container
        publish_response = await client.post(
            f"{GRAPH_API_URL}/{user_id}/media_publish",
            data={
                "creation_id": container_id,
                "access_token": access_token
            }
        )
        publish_data = publish_response.json()
        
        if "error" in publish_data:
            raise ValueError(publish_data["error"].get("message", "Failed to publish"))
        
        media_id = publish_data["id"]
        
        # Step 3: Get permalink
        media_response = await client.get(
            f"{GRAPH_API_URL}/{media_id}",
            params={
                "fields": "permalink",
                "access_token": access_token
            }
        )
        media_data = media_response.json()
        
        await log_activity("Published Instagram post", f"Media ID: {media_id}")
        
        return {
            "id": media_id,
            "permalink": media_data.get("permalink")
        }


async def publish_reel(video_url: str, caption: str, cover_url: str = None) -> dict:
    """Publish a reel to Instagram."""
    access_token, user_id = await get_credentials()
    
    async with httpx.AsyncClient(timeout=300.0) as client:
        # Step 1: Create reel container
        container_data = {
            "video_url": video_url,
            "caption": caption,
            "media_type": "REELS",
            "share_to_feed": True,
            "access_token": access_token
        }
        if cover_url:
            container_data["cover_url"] = cover_url
        
        container_response = await client.post(
            f"{GRAPH_API_URL}/{user_id}/media",
            data=container_data
        )
        container_result = container_response.json()
        
        if "error" in container_result:
            raise ValueError(container_result["error"].get("message", "Failed to create reel container"))
        
        container_id = container_result["id"]
        
        # Step 2: Poll for processing status
        import asyncio
        for _ in range(30):  # Max 5 minutes wait
            await asyncio.sleep(10)
            
            status_response = await client.get(
                f"{GRAPH_API_URL}/{container_id}",
                params={
                    "fields": "status_code",
                    "access_token": access_token
                }
            )
            status_data = status_response.json()
            status = status_data.get("status_code")
            
            if status == "FINISHED":
                break
            elif status == "ERROR":
                raise ValueError("Video processing failed")
        else:
            raise ValueError("Video processing timeout")
        
        # Step 3: Publish
        publish_response = await client.post(
            f"{GRAPH_API_URL}/{user_id}/media_publish",
            data={
                "creation_id": container_id,
                "access_token": access_token
            }
        )
        publish_data = publish_response.json()
        
        if "error" in publish_data:
            raise ValueError(publish_data["error"].get("message", "Failed to publish reel"))
        
        media_id = publish_data["id"]
        
        # Get permalink
        media_response = await client.get(
            f"{GRAPH_API_URL}/{media_id}",
            params={
                "fields": "permalink",
                "access_token": access_token
            }
        )
        media_data = media_response.json()
        
        await log_activity("Published Instagram Reel", f"Media ID: {media_id}")
        
        return {
            "id": media_id,
            "permalink": media_data.get("permalink")
        }


async def get_insights(media_id: str) -> dict:
    """Get insights for a media post."""
    access_token, _ = await get_credentials()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{GRAPH_API_URL}/{media_id}/insights",
            params={
                "metric": "impressions,reach,engagement,plays,saved",
                "access_token": access_token
            }
        )
        data = response.json()
        
        metrics = {}
        for item in data.get("data", []):
            metrics[item["name"]] = item["values"][0]["value"]
        
        return metrics
