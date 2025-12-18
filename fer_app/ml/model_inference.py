"""
Model Inference Module
Handles emotion recognition using DeepFace library
"""
import cv2
import numpy as np
from deepface import DeepFace
from ..constants import EMOTION_LABELS


class FERModel:
    """Facial Expression Recognition Model using DeepFace"""
    
    def __init__(self):
        """Initialize the DeepFace model"""
        self.model = None
        # DeepFace emotion labels (in order)
        self.emotion_labels = EMOTION_LABELS
        
    def load(self):
        """Load/initialize the DeepFace model"""
        try:
            # DeepFace downloads models automatically on first use
            # Just set a flag to indicate it's ready
            self.model = True
            print("✓ DeepFace emotion recognition model initialized successfully")
            print("  Note: Models will be downloaded automatically on first use")
        except Exception as e:
            raise RuntimeError(f"Failed to initialize DeepFace: {e}")
    
    def predict(self, image):
        """
        Predict emotion from an image using DeepFace
        
        Args:
            image: BGR image from OpenCV
            
        Returns:
            list: List of predictions for each detected face
        """
        if self.model is None:
            raise ValueError("Model not initialized. Call load() first.")
        
        try:
            # Analyze emotions using DeepFace
            # enforce_detection=False allows analysis even if face detection is uncertain
            results = DeepFace.analyze(
                img_path=image,
                actions=['emotion'],
                enforce_detection=False,
                detector_backend='opencv',
                silent=True
            )
            
            # Handle both single face and multiple faces
            if not isinstance(results, list):
                results = [results]
            
            predictions = []
            for result in results:
                # Get emotion probabilities
                emotion_scores = result['emotion']
                
                # Convert to ordered list matching our emotion_labels
                emotion_probs = [
                    emotion_scores.get('angry', 0) / 100.0,
                    emotion_scores.get('disgust', 0) / 100.0,
                    emotion_scores.get('fear', 0) / 100.0,
                    emotion_scores.get('happy', 0) / 100.0,
                    emotion_scores.get('sad', 0) / 100.0,
                    emotion_scores.get('surprise', 0) / 100.0,
                    emotion_scores.get('neutral', 0) / 100.0
                ]
                
                # Get dominant emotion index
                emotion_index = np.argmax(emotion_probs)
                
                # Get face region
                region = result['region']
                
                predictions.append({
                    'face_location': {
                        'x': int(region['x']),
                        'y': int(region['y']),
                        'w': int(region['w']),
                        'h': int(region['h'])
                    },
                    'emotion_index': int(emotion_index),
                    'emotion_probabilities': emotion_probs
                })
            
            return predictions
            
        except Exception as e:
            # If no face detected or other error, return empty list
            print(f"DeepFace analysis warning: {e}")
            return []
    
    def predict_from_file(self, image_path):
        """
        Predict emotion from an image file
        
        Args:
            image_path: Path to image file
            
        Returns:
            list: List of predictions for each detected face
        """
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Could not read image from {image_path}")
        return self.predict(image)
    
    def predict_from_frame(self, frame):
        """
        Predict emotion from a video frame (for real-time webcam or video processing)
        
        Args:
            frame: BGR video frame from OpenCV
            
        Returns:
            list: List of predictions for each detected face
        """
        return self.predict(frame)
