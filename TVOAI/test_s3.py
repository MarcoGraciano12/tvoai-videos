import os
import time
from scripts import s3_manager

def run_test():
    print("Starting S3 Upload Automated Test...")
    print("=" * 80)
    
    local_file = "/media/s3_test_file.txt"
    s3_key = "s3_test_file.txt"
    
    # Create a small temp file
    with open(local_file, "w") as f:
        f.write(f"TVOAI S3 Integration Test File\nCreated at: {time.asctime()}")
        
    print(f"Created temporary local file: {local_file}")
    
    try:
        # Perform S3 upload
        s3_url = s3_manager.upload_file(local_file, s3_key)
        
        if s3_url:
            print("\nSUCCESS! 🎉")
            print(f"File uploaded successfully. Public S3 URL: {s3_url}")
            
            # Cleanup remote S3 object
            print("\nCleaning up S3 remote object...")
            s3_manager.s3_client.delete_object(
                Bucket=s3_manager.bucket_name,
                Key=s3_key
            )
            print("Remote S3 object cleaned up successfully.")
        else:
            print("\nFAILED! ❌")
            print("S3 upload returned None. Check your credentials and container logs above.")
            raise ValueError("S3 upload failed.")
            
    except Exception as e:
        print(f"\nError occurred during test execution: {e}")
        raise e
    finally:
        # Cleanup local file
        if os.path.exists(local_file):
            os.remove(local_file)
            print(f"Cleaned up local file: {local_file}")
            
    print("=" * 80)
    print("TEST FINISHED.")

if __name__ == "__main__":
    run_test()
