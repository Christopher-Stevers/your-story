"""
Kafka Consumer Worker for processing video and image indexing jobs.

This worker:
1. Consumes jobs from Kafka
2. Processes videos or images based on content_type
3. Performs scene detection (videos), object detection, etc.
4. Stores results in Postgres
"""
import sys
from shared.kafka import get_consumer, run_consumer
from video_processor import process_video
from image_processor import process_image
from constants import consumer_count

def process_message(message_data: dict) -> bool:
    """
    Process a single indexing job message.
    
    Routes to video or image processor based on content_type.
    
    Args:
        message_data: Dictionary containing job information
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        message_id = message_data.get("message_id")
        content_type = message_data.get("content_type", "video")  # Default to video for backward compatibility
        file_path = message_data.get("file_path")
        user_id = message_data.get("user_id")
        
        if not file_path:
            print(f"Error: No file_path in message {message_id}", flush=True)
            return False
        
        if content_type == "image":
            # Process as image
            image_id = message_data.get("image_id")
            if not image_id:
                print(f"Warning: No image_id in message {message_id}, using message_id as fallback", flush=True)
                image_id = message_id
            
            print(f"Processing job {message_id} for image {image_id}, file {file_path}", flush=True)
            
            # Process the image
            clip_data = process_image(file_path, user_id, image_id)
            
            print(f"Successfully processed image {image_id} from {file_path}", flush=True)
            
            return True
        
        else:
            # Process as video (default)
            video_id = message_data.get("video_id")
            if not video_id:
                print(f"Warning: No video_id in message {message_id}, using message_id as fallback", flush=True)
                video_id = message_id
            
            print(f"Processing job {message_id} for video {video_id}, file {file_path}", flush=True)
            
            # Process the video
            clips = process_video(file_path, user_id, video_id)
            
            print(f"Successfully processed {len(clips)} clips from {file_path}", flush=True)
            
            return True
    
    except Exception as e:
        print(f"Error processing message: {e}", flush=True)
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        return False

def main():
    """Main entry point for the consumer worker"""
    # Get consumer with default topic and group
    for i in range(consumer_count):
        print(f"Getting consumer {i}")
        consumer = get_consumer()
        print(f"Consumer {i} created")
        run_consumer(consumer, process_message)
        print(f"Consumer {i} run")
        consumer.close()
        print(f"Consumer {i} closed")


if __name__ == "__main__":
    main()

