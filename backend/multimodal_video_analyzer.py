"""
Multimodal Video Analyzer for Instagram Reels
Extracts audio, visual content, and text for comprehensive recipe analysis
"""

import os
import tempfile
import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import cv2
import yt_dlp
from PIL import Image
import base64
import io
import openai
from openai import OpenAI

logger = logging.getLogger(__name__)

class MultimodalVideoAnalyzer:
    """
    Comprehensive video analyzer that extracts:
    - Audio transcription (Whisper)
    - Visual content (2fps frame analysis with GPT-4o-mini)
    - Text content (OCR from frames)
    """
    
    def __init__(self):
        self.temp_dir = Path(tempfile.mkdtemp(prefix="multimodal_video_"))
        self._client = None  # Lazy initialization
        
        # yt-dlp options for video download
        self.ydl_opts = {
            'outtmpl': str(self.temp_dir / 'video.%(ext)s'),
            'format': 'best[height<=720]',  # Limit quality to reduce file size
            'quiet': True,
            'no_warnings': True,
        }
        
        logger.info(f"Multimodal video analyzer initialized with temp dir: {self.temp_dir}")
    
    @property
    def client(self):
        """Lazy initialization of OpenAI client"""
        if self._client is None:
            self._client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
        return self._client
    
    def analyze_video_for_recipe(self, url: str) -> Dict:
        """
        Comprehensive video analysis for recipe extraction with progress tracking
        
        Args:
            url: Instagram reel URL
            
        Returns:
            Dictionary with analysis results
        """
        import time
        start_time = time.time()
        
        try:
            print(f"🔍 DEBUG: MultimodalVideoAnalyzer.analyze_video_for_recipe called with URL: {url}")
            logger.info(f"🎬 STARTING MULTIMODAL VIDEO ANALYSIS")
            logger.info(f"📱 URL: {url}")
            logger.info(f"⏱️  Estimated total time: 2-3 minutes")
            
            # Step 1: Download video
            logger.info(f"📥 STEP 1/5: Downloading video...")
            self._update_progress(url, 1, 5, "Downloading video from Instagram...", 120)
            step_start = time.time()
            video_path = self._download_video(url)
            if not video_path:
                return {'success': False, 'error': 'Failed to download video'}
            step_time = time.time() - step_start
            logger.info(f"✅ Video downloaded in {step_time:.1f}s")
            
            # Step 2: Extract audio and transcribe
            logger.info(f"🎧 STEP 2/5: Extracting and transcribing audio...")
            self._update_progress(url, 2, 5, "Transcribing audio with Whisper...", 90)
            step_start = time.time()
            audio_transcript = self._extract_and_transcribe_audio(video_path)
            step_time = time.time() - step_start
            logger.info(f"✅ Audio transcribed in {step_time:.1f}s ({len(audio_transcript)} chars)")
            
            # Step 3: Extract frames at 2fps
            logger.info(f"📸 STEP 3/5: Extracting frames at 2fps...")
            self._update_progress(url, 3, 5, "Extracting video frames at 2fps...", 60)
            step_start = time.time()
            frame_paths = self._extract_frames_2fps(video_path)
            step_time = time.time() - step_start
            logger.info(f"✅ Extracted {len(frame_paths)} frames in {step_time:.1f}s")
            
            # Step 4: Analyze frames with GPT-4o-mini vision
            logger.info(f"🧠 STEP 4/5: Analyzing frames with AI vision...")
            logger.info(f"📊 Processing {len(frame_paths)} frames in batches of 10...")
            self._update_progress(url, 4, 5, f"Analyzing {len(frame_paths)} frames with AI vision...", 30)
            step_start = time.time()
            visual_analysis = self._analyze_frames_with_vision(frame_paths)
            step_time = time.time() - step_start
            logger.info(f"✅ Vision analysis completed in {step_time:.1f}s ({len(visual_analysis)} chars)")
            
            # Step 5: Clean up
            logger.info(f"🧹 STEP 5/5: Cleaning up temporary files...")
            self._update_progress(url, 5, 5, "Finalizing analysis...", 0)
            self._cleanup()
            
            total_time = time.time() - start_time
            logger.info(f"🎉 MULTIMODAL ANALYSIS COMPLETE!")
            logger.info(f"⏱️  Total time: {total_time:.1f}s")
            logger.info(f"📊 Results: {len(audio_transcript)} chars audio, {len(visual_analysis)} chars visual, {len(frame_paths)} frames")
            
            return {
                'success': True,
                'audio_transcript': audio_transcript,
                'visual_analysis': visual_analysis,
                'frame_count': len(frame_paths),
                'extracted_text': f"Audio: {audio_transcript}\n\nVisual: {visual_analysis}",
                'processing_time': total_time
            }
            
        except Exception as e:
            total_time = time.time() - start_time
            error_type = type(e).__name__
            error_msg = str(e)
            
            # Log comprehensive error summary
            self._log_error_summary(error_type, error_msg, url, total_time, "multimodal_analysis")
            
            # Categorize error for better handling
            if "OpenAI" in error_type or "API" in error_msg:
                error_category = "api_error"
                user_message = "AI service temporarily unavailable. Please try again."
            elif "video" in error_msg.lower() or "download" in error_msg.lower():
                error_category = "video_error"
                user_message = "Could not download video. The reel may be private or unavailable."
            elif "audio" in error_msg.lower() or "whisper" in error_msg.lower():
                error_category = "audio_error"
                user_message = "Audio processing failed. Video may not have audio."
            elif "vision" in error_msg.lower() or "frame" in error_msg.lower():
                error_category = "vision_error"
                user_message = "Video analysis failed. Video may be corrupted or unsupported."
            else:
                error_category = "unknown_error"
                user_message = "An unexpected error occurred during video analysis."
            
            logger.error(f"🏷️  Error Category: {error_category}")
            logger.error(f"👤 User Message: {user_message}")
            
            self._cleanup()
            return {
                'success': False, 
                'error': user_message,
                'error_type': error_category,
                'technical_error': error_msg,
                'processing_time': total_time
            }
    
    def _download_video(self, url: str) -> Optional[str]:
        """Download video using Instagram API or yt-dlp fallback"""
        try:
            logger.info(f"Downloading video from: {url}")
            
            # Try Instagram API first
            video_url = self._get_video_url_from_instagram_api(url)
            
            if video_url:
                logger.info(f"Got video URL from Instagram API: {video_url[:100]}...")
                return self._download_video_direct(video_url)
            else:
                logger.info("Could not get video URL from Instagram API, trying yt-dlp")
                return self._download_video_with_ytdlp(url)
                
        except Exception as e:
            error_type = type(e).__name__
            logger.error(f"❌ VIDEO DOWNLOAD FAILED")
            logger.error(f"🔍 Error Type: {error_type}")
            logger.error(f"📝 Error Message: {str(e)}")
            logger.error(f"📍 URL: {url}")
            return None
    
    def _get_video_url_from_instagram_api(self, url: str) -> Optional[str]:
        """Get video URL from Instagram API"""
        try:
            from instagram_api import get_instagram_api
            ig_api = get_instagram_api()
            
            if not ig_api.is_authenticated or not ig_api.client:
                logger.warning("Instagram not authenticated, cannot get video URL")
                return None
            
            # Extract shortcode from URL
            import re
            shortcode_match = re.search(r'/reel/([A-Za-z0-9_-]+)', url)
            if not shortcode_match:
                logger.error("Could not extract shortcode from URL")
                return None
            
            shortcode = shortcode_match.group(1)
            logger.info(f"Extracting video URL for shortcode: {shortcode}")
            
            # Convert shortcode to media ID
            try:
                media_id = ig_api.client.media_pk_from_code(shortcode)
                logger.info(f"Converted shortcode {shortcode} to media ID: {media_id}")
            except Exception as e:
                logger.error(f"Could not convert shortcode to media ID: {e}")
                return None
            
            # Get media info
            media_info = ig_api.client.media_info(media_id)
            if media_info and hasattr(media_info, 'video_url'):
                video_url = media_info.video_url
                # Convert to string if it's a Url object
                if hasattr(video_url, '__str__'):
                    return str(video_url)
                else:
                    return video_url
            else:
                logger.warning("No video URL found in media info")
                return None
                
        except Exception as e:
            logger.warning(f"Could not get video URL from Instagram API: {e}")
            return None
    
    def _download_video_direct(self, video_url: str) -> Optional[str]:
        """Download video directly from URL"""
        try:
            import requests
            
            print(f"🔍 DEBUG: Starting direct video download from: {video_url[:100]}...")
            logger.info(f"Downloading video directly from: {video_url[:100]}...")
            
            print(f"🔍 DEBUG: Making HTTP request...")
            response = requests.get(video_url, stream=True)
            print(f"🔍 DEBUG: HTTP response status: {response.status_code}")
            
            response.raise_for_status()
            
            video_path = self.temp_dir / "video.mp4"
            print(f"🔍 DEBUG: Writing video to: {video_path}")
            
            with open(video_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            print(f"🔍 DEBUG: Video download completed successfully")
            logger.info(f"Video downloaded to: {video_path}")
            return str(video_path)
            
        except Exception as e:
            print(f"🔍 DEBUG: Video download failed: {e}")
            logger.error(f"Error downloading video directly: {e}")
            return None
    
    def _download_video_with_ytdlp(self, url: str) -> Optional[str]:
        """Download video using yt-dlp as fallback"""
        try:
            logger.info(f"Trying yt-dlp download for: {url}")
            
            with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if not info:
                    logger.error("Could not extract video info with yt-dlp")
                    return None
                
                ydl.download([url])
                
                # Find the downloaded file
                video_files = list(self.temp_dir.glob("video.*"))
                if video_files:
                    video_path = video_files[0]
                    logger.info(f"Video downloaded to: {video_path}")
                    return str(video_path)
                else:
                    logger.error("No video file found after yt-dlp download")
                    return None
                    
        except Exception as e:
            logger.error(f"Error downloading video with yt-dlp: {e}")
            return None
    
    def _extract_and_transcribe_audio(self, video_path: str) -> str:
        """Extract audio and transcribe using Whisper"""
        try:
            logger.info("Extracting and transcribing audio...")
            
            # Use Whisper API for transcription
            with open(video_path, 'rb') as audio_file:
                transcript = self.client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    response_format="text"
                )
            
            logger.info(f"Audio transcribed: {len(transcript)} characters")
            return transcript
            
        except Exception as e:
            error_type = type(e).__name__
            logger.error(f"❌ AUDIO TRANSCRIPTION FAILED")
            logger.error(f"🔍 Error Type: {error_type}")
            logger.error(f"📝 Error Message: {str(e)}")
            logger.error(f"📁 Video Path: {video_path}")
            
            # Check if it's a Whisper API error
            if "whisper" in str(e).lower() or "audio" in str(e).lower():
                logger.error(f"🎧 Audio processing issue - video may not have audio track")
            elif "openai" in str(e).lower() or "api" in str(e).lower():
                logger.error(f"🤖 OpenAI API issue - check API key and quota")
            
            return ""
    
    def _extract_frames_2fps(self, video_path: str) -> List[str]:
        """Extract frames at 2 frames per second"""
        try:
            logger.info(f"Extracting frames at 2fps from: {video_path}")
            
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                logger.error("Could not open video file")
                return []
            
            # Get video properties
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duration = total_frames / fps if fps > 0 else 0
            
            logger.info(f"Video: {total_frames} frames, {fps:.2f} FPS, {duration:.2f}s duration")
            
            # Extract at 2fps for cost-effective analysis
            target_fps = 2.0
            frame_interval = max(1, int(fps / target_fps))
            frame_paths = []
            
            frame_count = 0
            extracted_count = 0
            
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Extract frame at 2fps intervals
                if frame_count % frame_interval == 0:
                    frame_filename = f"frame_{extracted_count:04d}.jpg"
                    frame_path = self.temp_dir / frame_filename
                    
                    # Resize frame for better processing (but keep aspect ratio)
                    height, width = frame.shape[:2]
                    if width > 1280:  # Resize if too large
                        new_width = 1280
                        new_height = int(height * (new_width / width))
                        frame = cv2.resize(frame, (new_width, new_height))
                    
                    # Save frame
                    cv2.imwrite(str(frame_path), frame)
                    frame_paths.append(str(frame_path))
                    extracted_count += 1
                    
                    if extracted_count % 10 == 0:  # Log every 10 frames
                        logger.info(f"Extracted {extracted_count} frames...")
                
                frame_count += 1
            
            cap.release()
            logger.info(f"Extracted {len(frame_paths)} frames at 2fps")
            return frame_paths
            
        except Exception as e:
            error_type = type(e).__name__
            logger.error(f"❌ FRAME EXTRACTION FAILED")
            logger.error(f"🔍 Error Type: {error_type}")
            logger.error(f"📝 Error Message: {str(e)}")
            logger.error(f"📁 Video Path: {video_path}")
            
            # Check if it's an OpenCV error
            if "opencv" in str(e).lower() or "cv2" in str(e).lower():
                logger.error(f"📸 OpenCV issue - video format may be unsupported")
            elif "file" in str(e).lower() or "path" in str(e).lower():
                logger.error(f"📁 File access issue - video file may be corrupted")
            
            return []
    
    def _analyze_frames_with_vision(self, frame_paths: List[str]) -> str:
        """Analyze frames using GPT-4o-mini vision with detailed progress tracking"""
        try:
            import time
            start_time = time.time()
            
            logger.info(f"🧠 Analyzing {len(frame_paths)} frames with GPT-4o-mini vision...")
            
            # Process frames in batches to avoid token limits
            batch_size = 10  # Process 10 frames at a time
            total_batches = (len(frame_paths) - 1) // batch_size + 1
            all_analyses = []
            
            for i in range(0, len(frame_paths), batch_size):
                batch = frame_paths[i:i + batch_size]
                batch_num = i//batch_size + 1
                batch_start = time.time()
                
                logger.info(f"📊 Processing batch {batch_num}/{total_batches} (frames {i+1}-{min(i+len(batch), len(frame_paths))})...")
                
                # Convert frames to base64
                frame_images = []
                for frame_path in batch:
                    try:
                        with open(frame_path, 'rb') as f:
                            image_data = f.read()
                            base64_image = base64.b64encode(image_data).decode('utf-8')
                            frame_images.append({
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_image}"
                                }
                            })
                    except Exception as e:
                        logger.warning(f"Error processing frame {frame_path}: {e}")
                        continue
                
                if not frame_images:
                    logger.warning(f"No frames processed in batch {batch_num}")
                    continue
                
                # Analyze batch with GPT-4o-mini
                try:
                    logger.info(f"🤖 Sending batch {batch_num} to GPT-4o-mini...")
                    response = self.client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {
                                "role": "user",
                                "content": [
                                    {
                                        "type": "text",
                                        "text": "Analyze these video frames for recipe content. Look for ingredients, cooking techniques, measurements, and instructions. Describe what you see in detail, focusing on recipe-relevant information."
                                    }
                                ] + frame_images
                            }
                        ],
                        max_tokens=1000
                    )
                    
                    analysis = response.choices[0].message.content
                    all_analyses.append(f"Frames {i+1}-{min(i+len(batch), len(frame_paths))}: {analysis}")
                    
                    batch_time = time.time() - batch_start
                    elapsed_time = time.time() - start_time
                    avg_time_per_batch = elapsed_time / batch_num
                    remaining_batches = total_batches - batch_num
                    estimated_remaining = remaining_batches * avg_time_per_batch
                    
                    logger.info(f"✅ Batch {batch_num} completed in {batch_time:.1f}s")
                    logger.info(f"⏱️  Progress: {batch_num}/{total_batches} batches ({batch_num/total_batches*100:.1f}%)")
                    logger.info(f"🕐 Estimated time remaining: {estimated_remaining:.1f}s")
                    
                except Exception as e:
                    logger.warning(f"❌ Error analyzing batch {batch_num}: {e}")
                    continue
            
            combined_analysis = "\n\n".join(all_analyses)
            total_time = time.time() - start_time
            logger.info(f"✅ Vision analysis complete: {len(combined_analysis)} characters in {total_time:.1f}s")
            return combined_analysis
            
        except Exception as e:
            error_type = type(e).__name__
            logger.error(f"❌ VISION ANALYSIS FAILED")
            logger.error(f"🔍 Error Type: {error_type}")
            logger.error(f"📝 Error Message: {str(e)}")
            logger.error(f"📊 Frame Count: {len(frame_paths)}")
            
            # Check if it's an OpenAI API error
            if "openai" in str(e).lower() or "api" in str(e).lower():
                logger.error(f"🤖 OpenAI API issue - check API key, quota, and rate limits")
            elif "token" in str(e).lower() or "limit" in str(e).lower():
                logger.error(f"🔑 Token limit exceeded - reduce batch size or frame count")
            elif "image" in str(e).lower() or "base64" in str(e).lower():
                logger.error(f"🖼️  Image processing issue - frames may be corrupted")
            
            return ""
    
    def _update_progress(self, url, step, total_steps, message, estimated_remaining=0):
        """Update progress tracking"""
        try:
            # Avoid circular import by using a global progress tracker
            global video_analysis_progress
            if 'video_analysis_progress' not in globals():
                video_analysis_progress = {}
            
            video_analysis_progress[url] = {
                'status': 'in_progress',
                'step': step,
                'total_steps': total_steps,
                'message': message,
                'estimated_remaining': estimated_remaining,
                'progress_percent': (step / total_steps) * 100
            }
            print(f"🔍 DEBUG: Progress updated - Step {step}/{total_steps}: {message}")
        except Exception as e:
            logger.warning(f"Could not update progress: {e}")
    
    def _log_error_summary(self, error_type, error_msg, url, processing_time, step_failed):
        """Log a comprehensive error summary"""
        logger.error(f"📋 ERROR SUMMARY")
        logger.error(f"⏱️  Processing Time: {processing_time:.1f}s")
        logger.error(f"📍 URL: {url}")
        logger.error(f"🔍 Error Type: {error_type}")
        logger.error(f"📝 Error Message: {error_msg}")
        logger.error(f"🛑 Failed at Step: {step_failed}")
        logger.error(f"🕐 Timestamp: {__import__('datetime').datetime.now().isoformat()}")
        
        # Log system info for debugging
        try:
            import platform
            import sys
            logger.error(f"💻 System: {platform.system()} {platform.release()}")
            logger.error(f"🐍 Python: {sys.version}")
        except:
            pass
    
    def _cleanup(self):
        """Clean up temporary files"""
        try:
            import shutil
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.info("Cleaned up temporary files")
        except Exception as e:
            logger.warning(f"Error cleaning up: {e}")

# Global instance
multimodal_analyzer = MultimodalVideoAnalyzer()
