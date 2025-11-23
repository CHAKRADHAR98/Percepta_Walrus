"""
Video Utilities
Functions for downloading and handling video files
"""
import os
import cv2
import requests
from pathlib import Path
from typing import Optional


def download_video_from_url(url: str, output_path: str, max_retries: int = 3) -> bool:
    """
    Download video from URL
    
    Args:
        url: Video URL
        output_path: Path to save video
        max_retries: Maximum retry attempts
        
    Returns:
        True if successful
    """
    print(f"📥 Downloading video from URL...")
    print(f"   URL: {url[:80]}...")
    
    for attempt in range(max_retries):
        try:
            response = requests.get(url, stream=True, timeout=60)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            
            with open(output_path, 'wb') as f:
                if total_size > 0:
                    downloaded = 0
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            percent = (downloaded / total_size) * 100
                            print(f"\r   Progress: {percent:.1f}%", end='')
                    print()
                else:
                    f.write(response.content)
            
            # Validate it's a video
            if validate_video(output_path):
                print(f"✅ Video downloaded: {output_path}")
                return True
            else:
                print(f"❌ Downloaded file is not a valid video")
                os.remove(output_path)
                return False
        
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"   ⚠️  Error: {e}. Retrying ({attempt + 1}/{max_retries})...")
            else:
                print(f"   ❌ Failed to download: {e}")
                return False
    
    return False


def validate_video(video_path: str) -> bool:
    """
    Validate that file is a readable video
    
    Args:
        video_path: Path to video file
        
    Returns:
        True if valid video
    """
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            cap.release()
            return False
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        cap.release()
        
        if fps > 0 and frame_count > 0 and width > 0 and height > 0:
            return True
        
        return False
    
    except Exception:
        return False


def get_video_info(video_path: str) -> Optional[dict]:
    """
    Get video information
    
    Args:
        video_path: Path to video file
        
    Returns:
        Dictionary with video info or None if invalid
    """
    cap = cv2.VideoCapture(video_path)
    
    if not cap.isOpened():
        cap.release()
        return None
    
    info = {
        'fps': cap.get(cv2.CAP_PROP_FPS),
        'frame_count': int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
        'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        'duration': 0.0
    }
    
    if info['fps'] > 0:
        info['duration'] = info['frame_count'] / info['fps']
    
    cap.release()
    
    return info