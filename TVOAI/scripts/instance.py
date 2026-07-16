from .text_classifier import TextClassifier
from .moderation import VideoModerator
from .watermark_detector import WatermarkDetector
from .s3_manager import S3Manager

text_classifier = TextClassifier()
video_moderator = VideoModerator()
watermark_detector = WatermarkDetector()
s3_manager = S3Manager()



