"""
Module: moderation.py
Visual safety filtering for NSFW and violence content using OpenCV and HuggingFace ViT models.
"""

import os
import cv2
import logging
from PIL import Image
from transformers import pipeline

class VideoModerator:
    """
    Scans video content for NSFW and violent content.
    """
    def __init__(self, logger=None):
        self.__logger = logger or logging.getLogger(self.__class__.__name__)
        self.__logger.info("Initializing VideoModerator classifier models...")
        self.nsfw_classifier = pipeline("image-classification", model="Falconsai/nsfw_image_detection")
        self.violence_classifier = pipeline("image-classification", model="locih/violence_classification")


    def extract_frames(self, video_path: str, return_indices: bool = False) -> list:
        """

        Extracts 3 frames per second, ensuring the first, middle, and last frames
        of every second of the video are sampled.
        
        Uses sequential frame reading with cap.grab() for skipping and
        cap.retrieve() for decoding to optimize processing.
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            self.__logger.error("Could not open video file: %s", video_path)
            return []

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        video_fps = cap.get(cv2.CAP_PROP_FPS)

        if video_fps <= 0 or total_frames <= 0:
            self.__logger.warning("Invalid FPS (%s) or frame count (%s) for video: %s", video_fps, total_frames, video_path)
            cap.release()
            return []

        target_indices = set()
        duration_seconds = int(total_frames / video_fps)

        # Include first, middle, and last frame for every second
        for s in range(duration_seconds + 1):
            first_idx = int(s * video_fps)
            mid_idx = int(s * video_fps + video_fps / 2)
            last_idx = int((s + 1) * video_fps - 1)

            if first_idx < total_frames:
                target_indices.add(first_idx)
            if mid_idx < total_frames:
                target_indices.add(mid_idx)
            if last_idx < total_frames:
                target_indices.add(last_idx)

        sorted_indices = sorted(list(target_indices))
        frames = []
        idx = 0

        self.__logger.info("Extracting %d targeted frames from %s", len(sorted_indices), video_path)

        for target_idx in sorted_indices:
            while idx <= target_idx:
                ret = cap.grab()
                if not ret:
                    break
                idx += 1
            if idx == target_idx + 1:
                ret, frame = cap.retrieve()
                if not ret:
                    break
                # Convert BGR (OpenCV default) to RGB (PIL format)
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(frame_rgb)
                if return_indices:
                    frames.append((target_idx, img))
                else:
                    frames.append(img)

        cap.release()
        self.__logger.info("Extracted %d frames from %s", len(frames), video_path)
        return frames

    def _extract_specific_frames(self, video_path: str, target_indices: list[int]) -> dict[int, Image.Image]:
        """
        Extracts specific frames from a video path by index.
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {}

        sorted_indices = sorted(list(set(target_indices)))
        frames = {}
        idx = 0
        for target_idx in sorted_indices:
            while idx <= target_idx:
                ret = cap.grab()
                if not ret:
                    break
                idx += 1
            if idx == target_idx + 1:
                ret, frame = cap.retrieve()
                if not ret:
                    break
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frames[target_idx] = Image.fromarray(frame_rgb)
        cap.release()
        return frames


    def check_nsfw(self, video_path_or_frames: str | list, threshold: float = None) -> bool:
        """
        Runs the NSFW classifier on the video frames.
        Returns True if any frame's 'nsfw' score is strictly greater than the threshold.
        
        :param video_path_or_frames: Path to the video file, or list of pre-extracted PIL Images.
        :param threshold: NSFW score threshold (0.0 to 1.0). Defaults to NSFW_THRESHOLD env var (or 0.6).
        """
        if threshold is None:
            threshold = float(os.getenv("NSFW_THRESHOLD", "0.6"))

        if isinstance(video_path_or_frames, str):
            frames = self.extract_frames(video_path_or_frames)
            video_label = video_path_or_frames
        else:
            frames = video_path_or_frames
            video_label = "pre-extracted frames"

        if not frames:
            self.__logger.warning("No frames provided/extracted for %s; passing NSFW safety check as fallback.", video_label)
            return False

        self.__logger.info("Running NSFW classification on %d frames for %s...", len(frames), video_label)
        for i, frame in enumerate(frames):
            try:
                results = self.nsfw_classifier(frame)
                nsfw_score = 0.0
                for res in results:
                    if res["label"].lower() == "nsfw":
                        nsfw_score = res["score"]
                        break

                if nsfw_score > threshold:
                    self.__logger.warning(
                        "NSFW content detected at frame sample %d of %s (score: %.4f > threshold: %.4f)",
                        i, video_label, nsfw_score, threshold
                    )
                    return True
            except Exception as e:
                self.__logger.error("Error classifying NSFW in frame %d: %s", i, e)
                continue

        self.__logger.info("Video %s is marked safe from NSFW content.", video_label)
        return False

    def check_violence(self, video_path_or_frames: str | list, threshold: float = None, video_path: str = None) -> bool:
        """
        Runs the violence/gore classifier on the video frames.
        If a frame is flagged, runs a second pass on 10 nearer frames (3 before, 6 after)
        and requires at least 3 consecutive violent frames to confirm.
        
        :param video_path_or_frames: Path to the video file, or list of pre-extracted frames (with or without indices).
        :param threshold: Violence score threshold (0.0 to 1.0). Defaults to VIOLENCE_THRESHOLD env var (or 0.6).
        :param video_path: Optional path to the video (if video_path_or_frames is a list of pre-extracted frames).
        """
        if threshold is None:
            threshold = float(os.getenv("VIOLENCE_THRESHOLD", "0.6"))

        if isinstance(video_path_or_frames, str):
            video_path = video_path_or_frames
            frames_with_indices = self.extract_frames(video_path, return_indices=True)
            video_label = video_path
        else:
            frames_with_indices = video_path_or_frames
            video_label = video_path or "pre-extracted frames"

        if not frames_with_indices:
            self.__logger.warning("No frames provided/extracted for %s; passing violence safety check as fallback.", video_label)
            return False

        # Determine if we have tuple (idx, Image) structure and a valid video path for second pass
        is_tuples = len(frames_with_indices) > 0 and isinstance(frames_with_indices[0], tuple)

        if is_tuples and video_path and os.path.exists(video_path):
            self.__logger.info("Running two-pass violence classification on %d frames for %s...", len(frames_with_indices), video_label)
            
            # Read total frames
            cap = cv2.VideoCapture(video_path)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            cap.release()

            for i, (target_idx, img) in enumerate(frames_with_indices):
                try:
                    results = self.violence_classifier(img)
                    violence_score = 0.0
                    for res in results:
                        if res["label"].lower() == "unsafe":
                            violence_score = res["score"]
                            break

                    if violence_score > threshold:
                        self.__logger.warning(
                            "First-pass violence candidate flagged at frame %d (score: %.4f > threshold: %.4f). Running second-pass verification...",
                            target_idx, violence_score, threshold
                        )

                        # Determine 10 frames around target_idx: 3 before, target_idx, and 6 after
                        start_idx = target_idx - 3
                        end_idx = target_idx + 6

                        if start_idx < 0:
                            start_idx = 0
                            end_idx = min(9, total_frames - 1)
                        if end_idx >= total_frames:
                            end_idx = total_frames - 1
                            start_idx = max(0, end_idx - 9)

                        second_pass_indices = list(range(start_idx, end_idx + 1))
                        second_pass_frames = self._extract_specific_frames(video_path, second_pass_indices)

                        # Check for 3 consecutive flagged frames
                        consecutive_count = 0
                        max_consecutive = 0

                        for idx in second_pass_indices:
                            sp_img = second_pass_frames.get(idx)
                            if sp_img is None:
                                consecutive_count = 0
                                continue

                            sp_results = self.violence_classifier(sp_img)
                            sp_score = 0.0
                            for res in sp_results:
                                if res["label"].lower() == "unsafe":
                                    sp_score = res["score"]
                                    break

                            if sp_score > threshold:
                                consecutive_count += 1
                                max_consecutive = max(max_consecutive, consecutive_count)
                            else:
                                consecutive_count = 0

                        if max_consecutive >= 3:
                            self.__logger.warning(
                                "Second-pass CONFIRMED violence near frame %d. Found %d consecutive flagged frames (required >= 3). Video flagged.",
                                target_idx, max_consecutive
                            )
                            return True
                        else:
                            self.__logger.info(
                                "Second-pass CLEARED candidate frame %d. Max consecutive flagged: %d < 3. Continuing first-pass scan.",
                                target_idx, max_consecutive
                            )
                except Exception as e:
                    self.__logger.error("Error classifying violence in first-pass frame %d: %s", target_idx, e)
                    continue
        else:
            self.__logger.info("Running single-pass violence classification on %d frames (no indices/video_path)...", len(frames_with_indices))
            raw_images = [f[1] if isinstance(f, tuple) else f for f in frames_with_indices]
            for i, img in enumerate(raw_images):
                try:
                    results = self.violence_classifier(img)
                    violence_score = 0.0
                    for res in results:
                        if res["label"].lower() == "unsafe":
                            violence_score = res["score"]
                            break

                    if violence_score > threshold:
                        self.__logger.warning(
                            "Violence/gore content detected at frame sample %d of %s (score: %.4f > threshold: %.4f)",
                            i, video_label, violence_score, threshold
                        )
                        return True
                except Exception as e:
                    self.__logger.error("Error classifying violence in frame %d: %s", i, e)
                    continue

        self.__logger.info("Video %s is marked safe from violent content.", video_label)
        return False


    def check_safety(self, video_path: str) -> dict:
        """
        Extracts frames once, and runs both NSFW and Violence moderation checks.
        Returns a dict: {"safe": bool, "nsfw": bool, "violent": bool}
        """
        frames_with_indices = self.extract_frames(video_path, return_indices=True)
        
        nsfw_images = [img for idx, img in frames_with_indices]
        nsfw_detected = self.check_nsfw(nsfw_images)
        
        violence_detected = self.check_violence(frames_with_indices, video_path=video_path)
        
        is_safe = not (nsfw_detected or violence_detected)
        
        return {
            "safe": is_safe,
            "nsfw": nsfw_detected,
            "violent": violence_detected
        }

