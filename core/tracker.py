"""
Enhanced Bimanual Hand Tracker with MediaPipe
"""
import cv2
import mediapipe as mp
import numpy as np
from collections import deque
from typing import Dict, List, Optional, Tuple


class EnhancedBimanualHandTracker:
    """
    Enhanced tracker with:
    - Lower detection threshold for difficult frames
    - Better temporal consistency
    - Aggressive interpolation
    - Hand identity tracking
    """
    
    def __init__(self, config):
        """
        Initialize hand tracker
        
        Args:
            config: Configuration object
        """
        self.config = config
        self.mp_hands = mp.solutions.hands
        
        # Primary detector (high confidence)
        self.hands_primary = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=config.MAX_NUM_HANDS,
            min_detection_confidence=config.MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=config.MIN_TRACKING_CONFIDENCE
        )
        
        # Fallback detector (lower confidence for difficult frames)
        self.hands_fallback = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=config.MAX_NUM_HANDS,
            min_detection_confidence=0.4,
            min_tracking_confidence=0.3
        )
        
        # Hand identity tracking
        self.prev_left_hand = None
        self.prev_right_hand = None
        
        # Track recent detections for prediction
        self.left_hand_history = deque(maxlen=10)
        self.right_hand_history = deque(maxlen=10)
    
    def _calculate_hand_center(self, landmarks: List[Dict]) -> np.ndarray:
        """Calculate center of hand (palm area)"""
        wrist = landmarks[0]
        middle_base = landmarks[9]
        center_x = (wrist['x'] + middle_base['x']) / 2
        center_y = (wrist['y'] + middle_base['y']) / 2
        center_z = (wrist['z'] + middle_base['z']) / 2
        return np.array([center_x, center_y, center_z])
    
    def _predict_hand_position(self, hand_history: deque) -> Optional[Dict]:
        """Predict hand position based on recent trajectory"""
        if len(hand_history) < 2:
            return None
        
        recent = list(hand_history)[-3:]
        
        if len(recent) < 2:
            return recent[-1]
        
        centers = [h['center'] for h in recent]
        dt = 1.0
        velocity = (centers[-1] - centers[-2]) / dt
        predicted_center = centers[-1] + velocity
        
        predicted = recent[-1].copy()
        predicted['center'] = predicted_center
        predicted['confidence'] = predicted['confidence'] * 0.5
        predicted['is_predicted'] = True
        
        return predicted
    
    def _assign_hand_identity(
        self, 
        detected_hands: List[Tuple],
        use_prediction: bool = False
    ) -> Tuple[Optional[Dict], Optional[Dict]]:
        """
        Assign left/right identity to detected hands
        
        Args:
            detected_hands: List of (landmarks, handedness) tuples
            use_prediction: Whether to use prediction for missing hands
            
        Returns:
            Tuple of (left_hand, right_hand) dictionaries
        """
        if not detected_hands:
            if use_prediction:
                predicted_left = self._predict_hand_position(self.left_hand_history)
                predicted_right = self._predict_hand_position(self.right_hand_history)
                return predicted_left, predicted_right
            return None, None
        
        # Convert to our format
        hands_data = []
        for hand_landmarks, handedness in detected_hands:
            landmarks = []
            for lm in hand_landmarks.landmark:
                landmarks.append({
                    'x': lm.x,
                    'y': lm.y,
                    'z': lm.z,
                    'visibility': lm.visibility
                })
            
            center = self._calculate_hand_center(landmarks)
            hands_data.append({
                'landmarks': landmarks,
                'center': center,
                'mediapipe_label': handedness.classification[0].label,
                'confidence': handedness.classification[0].score,
                'is_predicted': False
            })
        
        # Single hand case
        if len(hands_data) == 1:
            hand = hands_data[0]
            
            spatial_score_left = 0
            spatial_score_right = 0
            
            # Spatial position (left side of frame = left hand)
            if hand['center'][0] < 0.5:
                spatial_score_left += 2
            else:
                spatial_score_right += 2
            
            # Temporal consistency
            if len(self.left_hand_history) > 0:
                dist_to_left = np.linalg.norm(
                    hand['center'] - self.left_hand_history[-1]['center']
                )
                if dist_to_left < self.config.HAND_IDENTITY_DISTANCE_THRESHOLD:
                    spatial_score_left += 3
            
            if len(self.right_hand_history) > 0:
                dist_to_right = np.linalg.norm(
                    hand['center'] - self.right_hand_history[-1]['center']
                )
                if dist_to_right < self.config.HAND_IDENTITY_DISTANCE_THRESHOLD:
                    spatial_score_right += 3
            
            if spatial_score_left > spatial_score_right:
                hand['assigned_label'] = 'Left'
                self.left_hand_history.append(hand)
                
                predicted_right = None
                if use_prediction and len(self.right_hand_history) > 0:
                    predicted_right = self._predict_hand_position(self.right_hand_history)
                
                return hand, predicted_right
            else:
                hand['assigned_label'] = 'Right'
                self.right_hand_history.append(hand)
                
                predicted_left = None
                if use_prediction and len(self.left_hand_history) > 0:
                    predicted_left = self._predict_hand_position(self.left_hand_history)
                
                return predicted_left, hand
        
        # Two hands case - sort by x position
        hands_data.sort(key=lambda h: h['center'][0])
        left_candidate = hands_data[0]
        right_candidate = hands_data[1]
        
        # Check temporal consistency
        if len(self.left_hand_history) > 0 and len(self.right_hand_history) > 0:
            left_to_prev_left = np.linalg.norm(
                left_candidate['center'] - self.left_hand_history[-1]['center']
            )
            left_to_prev_right = np.linalg.norm(
                left_candidate['center'] - self.right_hand_history[-1]['center']
            )
            
            # Swap if necessary
            if left_to_prev_right < left_to_prev_left:
                left_candidate, right_candidate = right_candidate, left_candidate
        
        left_candidate['assigned_label'] = 'Left'
        right_candidate['assigned_label'] = 'Right'
        
        self.left_hand_history.append(left_candidate)
        self.right_hand_history.append(right_candidate)
        
        return left_candidate, right_candidate
    
    def process_video(self, video_path: str) -> Tuple[List[Dict], Dict]:
        """
        Process video and extract hand tracking data
        
        Args:
            video_path: Path to input video
            
        Returns:
            Tuple of (tracking_data, quality_metrics)
        """
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise ValueError(f"Could not open video: {video_path}")
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        print(f"📹 Video Info: {total_frames} frames @ {fps:.1f} FPS ({width}x{height})")
        
        tracking_data = []
        frame_idx = 0
        
        # Statistics
        left_detected = 0
        right_detected = 0
        both_detected = 0
        primary_success = 0
        fallback_used = 0
        predicted = 0
        
        print("🔄 Processing frames...")
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            timestamp = frame_idx / fps
            
            # Try primary detector
            results = self.hands_primary.process(rgb_frame)
            detection_method = 'primary'
            
            # Fallback if needed
            if not results.multi_hand_landmarks or len(results.multi_hand_landmarks) < 2:
                results_fallback = self.hands_fallback.process(rgb_frame)
                
                if results_fallback.multi_hand_landmarks:
                    if not results.multi_hand_landmarks or \
                       len(results_fallback.multi_hand_landmarks) > len(results.multi_hand_landmarks):
                        results = results_fallback
                        detection_method = 'fallback'
                        fallback_used += 1
            else:
                primary_success += 1
            
            frame_data = {
                'frame': frame_idx,
                'timestamp': timestamp,
                'left_hand': None,
                'right_hand': None,
                'tracking_quality': 'no_hands',
                'detection_method': detection_method
            }
            
            # Process detections
            if results.multi_hand_landmarks:
                detected_hands = list(zip(
                    results.multi_hand_landmarks,
                    results.multi_handedness
                ))
                
                left_hand, right_hand = self._assign_hand_identity(
                    detected_hands, use_prediction=True
                )
                
                if left_hand:
                    frame_data['left_hand'] = {
                        'landmarks': left_hand['landmarks'],
                        'confidence': left_hand['confidence'],
                        'center': left_hand['center'].tolist(),
                        'is_predicted': left_hand.get('is_predicted', False)
                    }
                    if not left_hand.get('is_predicted', False):
                        left_detected += 1
                    else:
                        predicted += 1
                
                if right_hand:
                    frame_data['right_hand'] = {
                        'landmarks': right_hand['landmarks'],
                        'confidence': right_hand['confidence'],
                        'center': right_hand['center'].tolist(),
                        'is_predicted': right_hand.get('is_predicted', False)
                    }
                    if not right_hand.get('is_predicted', False):
                        right_detected += 1
                    else:
                        predicted += 1
                
                if left_hand and right_hand:
                    if not (left_hand.get('is_predicted') or right_hand.get('is_predicted')):
                        frame_data['tracking_quality'] = 'both_hands'
                        both_detected += 1
                    else:
                        frame_data['tracking_quality'] = 'partial_predicted'
                elif left_hand or right_hand:
                    frame_data['tracking_quality'] = 'single_hand'
            else:
                # Try pure prediction
                left_pred, right_pred = self._assign_hand_identity([], use_prediction=True)
                
                if left_pred:
                    frame_data['left_hand'] = {
                        'landmarks': left_pred['landmarks'],
                        'confidence': left_pred['confidence'] * 0.3,
                        'center': left_pred['center'].tolist(),
                        'is_predicted': True
                    }
                    predicted += 1
                
                if right_pred:
                    frame_data['right_hand'] = {
                        'landmarks': right_pred['landmarks'],
                        'confidence': right_pred['confidence'] * 0.3,
                        'center': right_pred['center'].tolist(),
                        'is_predicted': True
                    }
                    predicted += 1
                
                if left_pred or right_pred:
                    frame_data['tracking_quality'] = 'fully_predicted'
            
            tracking_data.append(frame_data)
            
            if frame_idx % 30 == 0:
                print(f"   Progress: {frame_idx}/{total_frames} frames", end='\r')
            
            frame_idx += 1
        
        cap.release()
        
        quality_metrics = {
            'total_frames': total_frames,
            'left_hand_detection_rate': left_detected / total_frames,
            'right_hand_detection_rate': right_detected / total_frames,
            'both_hands_detection_rate': both_detected / total_frames,
            'primary_detector_success_rate': primary_success / total_frames,
            'fallback_detector_used': fallback_used,
            'predicted_frames': predicted,
            'fps': fps,
            'resolution': {'width': width, 'height': height}
        }
        
        print(f"\n✅ Processed {frame_idx} frames successfully!")
        print(f"   Left hand: {left_detected} detected + {predicted//2} predicted")
        print(f"   Right hand: {right_detected} detected + {predicted//2} predicted")
        print(f"   Both hands: {both_detected} frames ({both_detected/total_frames*100:.1f}%)")
        print(f"   Fallback used: {fallback_used} times")
        
        return tracking_data, quality_metrics
    
    def cleanup(self):
        """Release MediaPipe resources"""
        self.hands_primary.close()
        self.hands_fallback.close()