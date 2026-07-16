import os
import cv2
import numpy as np
from scripts import watermark_detector

def create_mock_video(path, draw_text=None, draw_static_box=False):
    """
    Creates a temporary 30-frame mock video.
    Optionally draws text on frames, or draws a static graphic overlay.
    """
    width, height = 640, 480
    fps = 10
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*'mp4v'), fps, (width, height))
    
    for i in range(30):
        # Base frame is simple noise + gradient to simulate moving video content
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        # Create a dynamic moving circle to provide variance in the center
        cv2.circle(frame, (100 + i * 10, 240), 50, (255, 255, 255), -1)
        
        # Draw dynamic noise
        noise = np.random.randint(0, 50, (height, width, 3), dtype=np.uint8)
        frame = cv2.add(frame, noise)
        
        # 1. Overlay OCR watermarks (e.g. usernames)
        if draw_text:
            # Draw text in the top-left margin
            cv2.putText(frame, draw_text, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            
        # 2. Overlay static graphic watermark (a solid white square in the top-right corner)
        if draw_static_box:
            # Draws the exact same box in every single frame
            cv2.rectangle(frame, (500, 20), (600, 60), (0, 0, 255), -1) # Solid Red box
            
        out.write(frame)
        
    out.release()
    print(f"Created mock video: {path}")

def run_tests():
    print("Starting Watermark Detector Automated Tests...")
    print("=" * 80)
    
    clean_path = "/media/test_clean.mp4"
    handle_path = "/media/test_handle.mp4"
    keyword_path = "/media/test_keyword.mp4"
    static_path = "/media/test_static.mp4"
    
    try:
        # Test 1: Clean Video (no watermarks)
        create_mock_video(clean_path)
        status_clean = watermark_detector.check_watermark(clean_path)
        print(f"TEST 1 (Clean Video) -> Detected: {status_clean['detected']}, Reason: {status_clean['reason']}")
        assert not status_clean["detected"], "Test 1 failed: Clean video flagged as watermark!"
        
        # Test 2: Social Media Handle Overlay (@username)
        create_mock_video(handle_path, draw_text="@alejandro_test")
        status_handle = watermark_detector.check_watermark(handle_path)
        print(f"TEST 2 (Handle OCR)  -> Detected: {status_handle['detected']}, Reason: {status_handle['reason']}")
        assert status_handle["detected"], "Test 2 failed: Handle watermark missed!"
        
        # Test 3: Platform Keyword Overlay (tiktok)
        create_mock_video(keyword_path, draw_text="visit my tiktok")
        status_keyword = watermark_detector.check_watermark(keyword_path)
        print(f"TEST 3 (Keyword OCR) -> Detected: {status_keyword['detected']}, Reason: {status_keyword['reason']}")
        assert status_keyword["detected"], "Test 3 failed: Keyword watermark missed!"
        
        # Test 4: Static Bounding Graphic (logo)
        create_mock_video(static_path, draw_static_box=True)
        status_static = watermark_detector.check_watermark(static_path)
        print(f"TEST 4 (Static Box)  -> Detected: {status_static['detected']}, Reason: {status_static['reason']}")
        assert status_static["detected"], "Test 4 failed: Static overlay missed!"
        
        print("=" * 80)
        print("ALL TESTS PASSED SUCCESSFULLY! ✅")
        
    finally:
        # Cleanup
        for path in (clean_path, handle_path, keyword_path, static_path):
            if os.path.exists(path):
                os.remove(path)
                print(f"Cleaned up: {path}")

if __name__ == "__main__":
    run_tests()
