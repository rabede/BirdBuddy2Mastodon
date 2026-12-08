#!/usr/bin/python3
"""
Download media from the latest BirdBuddy postcard.

This is a convenience script that finds and downloads from the most recent postcard.
"""

import asyncio
import os
import sys
import logging
from pathlib import Path
import pytz
from birdbuddy.client import BirdBuddy
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# Configuration
EMAIL = os.getenv('BB_NAME')
PASS = os.getenv('BB_PASS')
OUTPUT_DIR = os.getenv('LOCAL_DEST', './media')
TIMEZONE = pytz.timezone(os.getenv('TZ', 'Europe/Berlin'))


async def download_latest_postcard():
    """Download media from the latest postcard."""
    
    # Validate credentials
    if not EMAIL or not PASS:
        logger.error("BB_NAME and BB_PASS environment variables must be set")
        return False

    try:
        # Initialize BirdBuddy client
        bb = BirdBuddy(EMAIL, PASS)
        bb.language_code = "de"
        logger.info("BirdBuddy client initialized")

        # Refresh and get postcards
        await bb.refresh()
        postcards = await bb.new_postcards()

        if not postcards:
            logger.warning("No postcards found")
            return False

        logger.info(f"Found {len(postcards)} postcards")
        
        # Try postcards until we find one with media
        postcard = None
        sighting = None
        bird_name = 'unknown_bird'
        
        for idx, pc in enumerate(postcards):
            try:
                logger.debug(f"Trying postcard {idx+1}/{len(postcards)}: {pc['id'][:8]}...")
                
                # Try to get sighting data
                sighting = await bb.sighting_from_postcard(pc)
                
                # Check if sighting has media
                if sighting.medias or sighting.video_media:
                    postcard = pc
                    logger.info(f"Found postcard with media: {pc['id'][:8]}...")
                    
                    # Extract bird name
                    try:
                        bird_name = sighting.report['sightings'][0]['species']['name']
                    except (KeyError, IndexError, TypeError):
                        bird_name = 'unknown_bird'
                    break
            except Exception as e:
                logger.debug(f"Postcard {idx+1} failed: {type(e).__name__}: {str(e)[:50]}")
                continue
        
        if not postcard or not sighting:
            logger.warning("No postcards with media found")
            logger.info("Postcards available:")
            for idx, pc in enumerate(postcards[:5]):  # Show first 5
                print(f"  {idx+1}. {pc['id']}")
            print("\n⚠️  Note: The BirdBuddy API is currently experiencing issues.")
            print("   Try again in a few minutes. This is usually temporary.")
            return False

        postcard_id = postcard['id']
        logger.info(f"Processing postcard: {postcard_id[:8]}...")

        logger.info(f"Bird species: {bird_name}")

        # Create output directory
        output_path = Path(OUTPUT_DIR)
        output_path.mkdir(parents=True, exist_ok=True)

        # Get media from sighting
        medias = sighting.medias if hasattr(sighting, 'medias') else []
        videos = sighting.video_media if hasattr(sighting, 'video_media') else []

        logger.info(f"Found {len(medias)} photos and {len(videos)} videos")

        # Download photos
        photo_count = 0
        for image_count, image in enumerate(medias, start=1):
            try:
                created_at = image.created_at.astimezone(TIMEZONE)
                timestamp = created_at.strftime('%Y%m%d_%H%M%S')
                filename = f"{timestamp}_{bird_name}_{image_count:02d}.jpg"
                filepath = output_path / filename

                logger.info(f"Downloading photo {image_count}: {filename}")
                import requests
                response = requests.get(image.content_url, timeout=10)
                response.raise_for_status()

                with open(filepath, 'wb') as f:
                    f.write(response.content)
                photo_count += 1
                logger.debug(f"Saved: {filepath}")

            except Exception as e:
                logger.error(f"Failed to download photo {image_count}: {e}")

        # Download videos
        video_count = 0
        for video_index, video in enumerate(videos, start=1):
            try:
                created_at = video.created_at.astimezone(TIMEZONE)
                timestamp = created_at.strftime('%Y%m%d_%H%M%S')
                filename = f"{timestamp}_{bird_name}_video_{video_index:02d}.mp4"
                filepath = output_path / filename

                logger.info(f"Downloading video {video_index}: {filename}")
                import requests
                response = requests.get(video.content_url, timeout=30)
                response.raise_for_status()

                with open(filepath, 'wb') as f:
                    f.write(response.content)
                video_count += 1
                logger.debug(f"Saved: {filepath}")

            except Exception as e:
                logger.error(f"Failed to download video {video_index}: {e}")

        # Print summary
        print(f"\n✅ Download complete!")
        print(f"   Bird: {bird_name}")
        print(f"   Photos: {photo_count}")
        print(f"   Videos: {video_count}")
        print(f"   Location: {OUTPUT_DIR}")

        return True

    except Exception as e:
        logger.error(f"Error: {e}")
        return False


if __name__ == '__main__':
    success = asyncio.run(download_latest_postcard())
    sys.exit(0 if success else 1)
