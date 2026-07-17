import os
import re
import cv2
import numpy as np
import logging
import torch
import easyocr
from PIL import Image

class WatermarkDetector:
    def __init__(self, logger=None):
        self.__logger = logger or logging.getLogger(self.__class__.__name__)
        self.__logger.info("Initializing EasyOCR reader for watermark detection...")
        
        # Enable GPU if CUDA is available, otherwise default to CPU
        gpu_available = torch.cuda.is_available()
        self.reader = easyocr.Reader(['es', 'en'], gpu=gpu_available)
        self.__logger.info("EasyOCR initialized successfully (GPU=%s).", gpu_available)

        # Regex pattern to match usernames/handles (e.g. @username)
        self.handle_pattern = re.compile(r'@[a-zA-Z0-9_._-]+')

        # List of keywords indicating platform credits or watermarks
        self.keywords = [
            "tiktok", "instagram", "facebook", "fb:", "ig:", "youtube", "yt:", 
            "twitter", "snapchat", "pinterest", "reddit", "twitch", "threads",
            "source:", "credit", "crédito", "fuente", "derechos"
        ]

    def _extract_sample_frames(self, video_path: str, num_samples: int = 5) -> list[np.ndarray]:
        """
        Extracts sample frames evenly spaced across the duration of the video.
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            self.__logger.error("Could not open video file for watermark check: %s", video_path)
            return []

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames <= 0:
            cap.release()
            return []

        # Choose indices spaced evenly across the video
        indices = [int(i * total_frames / (num_samples + 1)) for i in range(1, num_samples + 1)]
        
        frames = []
        idx = 0
        for target_idx in sorted(list(set(indices))):
            while idx <= target_idx:
                ret = cap.grab()
                if not ret:
                    break
                idx += 1
            if idx == target_idx + 1:
                ret, frame = cap.retrieve()
                if not ret:
                    break
                frames.append(frame)
        cap.release()
        return frames

    def check_watermark(self, video_path: str) -> dict:
        """
        Checks a video file for watermark overlays or platform handle credits.
        Returns dict: {"detected": bool, "reason": str}
        """
        frames = self._extract_sample_frames(video_path, num_samples=5)
        if not frames:
            return {"detected": False, "reason": "No frames extracted"}

        H, W = frames[0].shape[:2]

        # 1. OCR-Based Watermark/Credit Scan (Full Frame)
        for frame_idx, frame in enumerate(frames):
            try:
                # Run OCR on the entire frame
                ocr_results = self.reader.readtext(frame)
                # print("OCR Results: ",ocr_results)
                for bbox, text, confidence in ocr_results:
                    text_clean = text.strip().lower()
                    # print("Detected Text: ",text_clean)
                    # Calculate bounding box center to identify text location
                    y_center = (bbox[0][1] + bbox[2][1]) / 2.0
                    if y_center < H * 0.25:
                        location = "top margin"
                    elif y_center > H * 0.75:
                        location = "bottom margin"
                    else:
                        location = "center area"
                    
                    # Match against handle pattern or keywords
                    if self.handle_pattern.search(text_clean):
                        reason = f"OCR flagged social media handle '{text}' in {location} of frame {frame_idx}"
                        self.__logger.warning(reason)
                        return {"detected": True, "reason": reason}

                    for keyword in self.keywords:
                        if keyword in text_clean:
                            reason = f"OCR flagged platform keyword '{keyword}' in text '{text}' in {location} of frame {frame_idx}"
                            self.__logger.warning(reason)
                            return {"detected": True, "reason": reason}
            except Exception as e:
                self.__logger.error("Error running OCR on frame %d: %s", frame_idx, e)

        # 2. Heuristic Static Overlay Detection
        # Check standard corner bounding boxes across all sample frames in grayscale
        corners = {
            "top_left": (0, int(H * 0.15), 0, int(W * 0.25)),
            "top_right": (0, int(H * 0.15), int(W * 0.75), W),
            "bottom_left": (int(H * 0.85), H, 0, int(W * 0.25)),
            "bottom_right": (int(H * 0.85), H, int(W * 0.75), W)
        }

        # Convert all frames to grayscale
        gray_frames = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]

        # Calculate temporal standard deviation of the center region to check if the video is moving
        center_ymin, center_ymax = int(H * 0.3), int(H * 0.7)
        center_xmin, center_xmax = int(W * 0.3), int(W * 0.7)
        center_samples = np.array([f[center_ymin:center_ymax, center_xmin:center_xmax] for f in gray_frames])
        center_temporal_std = np.std(center_samples, axis=0)
        mean_center_temporal_std = float(np.mean(center_temporal_std))

        # We only apply the static overlay heuristic if there is motion in the video center
        # (to avoid false positives on static slideshows or stationary camera feeds)
        if mean_center_temporal_std > 6.0:
            for corner_name, (ymin, ymax, xmin, xmax) in corners.items():
                try:
                    # Extract corner region from all 5 gray frames
                    corner_samples = np.array([f[ymin:ymax, xmin:xmax] for f in gray_frames])

                    # Calculate standard deviation of each pixel across time (frames)
                    temporal_std = np.std(corner_samples, axis=0)
                    
                    # Ratio of pixels that remain static over time
                    static_ratio = float(np.mean(temporal_std < 4.0))

                    # Calculate spatial standard deviation of first frame corner to verify detail/texture
                    spatial_std = float(np.std(corner_samples[0]))

                    # A static watermark overlay has:
                    # - A significant percentage of static pixels (e.g. > 15%)
                    # - High spatial standard deviation (it is a graphic/logo, not flat black margin/bars)
                    if static_ratio > 0.15 and spatial_std > 3.0:
                        reason = f"Heuristic flagged static overlay in {corner_name} corner (static ratio: {static_ratio:.2f} > 0.15, spatial std: {spatial_std:.2f} > 3.0)"
                        self.__logger.warning(reason)
                        return {"detected": True, "reason": reason}
                except Exception as e:
                    self.__logger.error("Error calculating variance heuristic for corner %s: %s", corner_name, e)


        self.__logger.info("Video %s is clear of watermarks and static overlays.", video_path)
        return {"detected": False, "reason": "No watermarks or overlays detected"}
