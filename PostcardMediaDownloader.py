#!/usr/bin/python3
"""
Download all media (photos and videos) from a BirdBuddy postcard and save locally.

Usage:
    python PostcardMediaDownloader.py <postcard_id> [--output-dir ./media]

Example:
    python PostcardMediaDownloader.py "abc123def456" --output-dir "./downloads"
"""

import asyncio
import argparse
import os
import logging
import sys
from pathlib import Path
from datetime import datetime
import pytz
import requests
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
TIMEZONE = pytz.timezone(os.getenv('TZ', 'Europe/Berlin'))


class PostcardMediaDownloader:
    """Download and save media from BirdBuddy postcards."""

    def __init__(self, output_dir='./media'):
        """Initialize the downloader with output directory."""
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.bb = BirdBuddy(EMAIL, PASS)
        self.bb.language_code = "de"
        logger.info(f"BirdBuddy client initialized. Output directory: {self.output_dir}")

    async def download_postcard_media(self, postcard_id: str) -> dict:
        """
        Download all media from a specific postcard.

        Args:
            postcard_id: The ID of the postcard to download media from

        Returns:
            Dictionary with download statistics and file paths
        """
        logger.info(f"Starting download for postcard: {postcard_id}")

        try:
            # Refresh to get latest data
            await self.bb.refresh()

            # Fetch the postcard
            postcards = await self.bb.new_postcards()
            postcard = next((p for p in postcards if p['id'] == postcard_id), None)

            if not postcard:
                logger.error(f"Postcard {postcard_id} not found")
                return {'success': False, 'error': 'Postcard not found'}

            # Get sighting information
            sighting = await self.bb.sighting_from_postcard(postcard)
            report = sighting.report

            # Extract bird name
            try:
                bird_name = report['sightings'][0]['species']['name']
            except (KeyError, IndexError):
                bird_name = 'unknown_bird'

            logger.info(f"Processing postcard for: {bird_name}")

            # Download photos
            photo_files = await self._download_photos(sighting, bird_name)

            # Download videos
            video_files = await self._download_videos(sighting, bird_name)

            result = {
                'success': True,
                'postcard_id': postcard_id,
                'bird_name': bird_name,
                'photos': photo_files,
                'videos': video_files,
                'total_photos': len(photo_files),
                'total_videos': len(video_files)
            }

            logger.info(f"Download complete: {result['total_photos']} photos, {result['total_videos']} videos")
            return result

        except Exception as e:
            logger.error(f"Error downloading postcard media: {e}")
            if "INTERNAL_SERVER_ERROR" in str(e):
                return {
                    'success': False,
                    'error': 'BirdBuddy API server error (INTERNAL_SERVER_ERROR). Please try again in a few minutes.'
                }
            return {'success': False, 'error': str(e)}

    async def _download_photos(self, sighting, bird_name: str) -> list:
        """Download all photos from sighting."""
        photo_files = []

        for image_count, image in enumerate(sighting.medias, start=1):
            try:
                # Generate filename
                created_at = image.created_at.astimezone(TIMEZONE)
                timestamp = created_at.strftime('%Y%m%d_%H%M%S')
                filename = f"{timestamp}_{bird_name}_{image_count:02d}.jpg"
                filepath = self.output_dir / filename

                # Download image
                logger.info(f"Downloading photo {image_count}/{len(sighting.medias)}: {filename}")
                response = requests.get(image.content_url, timeout=10)
                response.raise_for_status()

                # Save to disk
                with open(filepath, 'wb') as f:
                    f.write(response.content)

                photo_files.append({
                    'filename': filename,
                    'path': str(filepath),
                    'url': image.content_url,
                    'created_at': created_at.isoformat()
                })
                logger.debug(f"Saved: {filepath}")

            except Exception as e:
                logger.error(f"Failed to download photo {image_count}: {e}")

        return photo_files

    async def _download_videos(self, sighting, bird_name: str) -> list:
        """Download all videos from sighting."""
        video_files = []

        for video_count, video in enumerate(sighting.video_media, start=1):
            try:
                # Generate filename
                created_at = video.created_at.astimezone(TIMEZONE)
                timestamp = created_at.strftime('%Y%m%d_%H%M%S')
                filename = f"{timestamp}_{bird_name}_video_{video_count:02d}.mp4"
                filepath = self.output_dir / filename

                # Download video
                logger.info(f"Downloading video {video_count}/{len(sighting.video_media)}: {filename}")
                response = requests.get(video.content_url, timeout=30)
                response.raise_for_status()

                # Save to disk
                with open(filepath, 'wb') as f:
                    f.write(response.content)

                video_files.append({
                    'filename': filename,
                    'path': str(filepath),
                    'url': video.content_url,
                    'created_at': created_at.isoformat()
                })
                logger.debug(f"Saved: {filepath}")

            except Exception as e:
                logger.error(f"Failed to download video {video_count}: {e}")

        return video_files


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Download all media from a BirdBuddy postcard'
    )
    parser.add_argument(
        'postcard_id',
        help='The ID of the postcard to download media from'
    )
    parser.add_argument(
        '--output-dir',
        default='./media',
        help='Directory to save media files (default: ./media)'
    )

    args = parser.parse_args()

    # Validate credentials
    if not EMAIL or not PASS:
        logger.error("BB_NAME and BB_PASS environment variables must be set")
        sys.exit(1)

    try:
        downloader = PostcardMediaDownloader(output_dir=args.output_dir)
        result = await downloader.download_postcard_media(args.postcard_id)

        if result['success']:
            print("\n✅ Download successful!")
            print(f"  Bird: {result['bird_name']}")
            print(f"  Photos: {result['total_photos']}")
            print(f"  Videos: {result['total_videos']}")
            print(f"  Location: {args.output_dir}")
            return 0
        else:
            print(f"\n❌ Download failed: {result['error']}")
            if "INTERNAL_SERVER_ERROR" in result['error']:
                print("   The BirdBuddy API is currently experiencing issues.")
                print("   Please try again in a few minutes.")
            return 1

    except Exception as e:
        logger.error(f"Fatal error: {e}")
        return 1


if __name__ == '__main__':
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
