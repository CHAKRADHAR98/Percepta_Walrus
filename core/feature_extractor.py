"""
Egocentric Feature Extractor
Extracts robot-relevant features from hand tracking data
"""
import numpy as np
from typing import Dict, List, Optional


class EgocentricFeatureExtractor:
    """
    Extracts robot-relevant features from egocentric hand tracking:
    - Palm position
    - Orientation (roll, pitch, yaw)
    - Gripper state
    - Hand openness
    """
    
    # MediaPipe hand landmark indices
    WRIST = 0
    THUMB_TIP = 4
    INDEX_TIP = 8
    MIDDLE_TIP = 12
    RING_TIP = 16
    PINKY_TIP = 20
    INDEX_MCP = 5
    MIDDLE_MCP = 9
    THUMB_BASE = 1
    PINKY_BASE = 17
    
    def __init__(self, config):
        """
        Initialize feature extractor
        
        Args:
            config: Configuration object
        """
        self.config = config
    
    def _extract_hand_features(
        self, 
        hand_data: Optional[Dict], 
        hand_label: str
    ) -> Optional[Dict]:
        """
        Extract features for a single hand
        
        Args:
            hand_data: Hand tracking data
            hand_label: 'Left' or 'Right'
            
        Returns:
            Dictionary of extracted features or None
        """
        if hand_data is None:
            return None
        
        landmarks = hand_data['landmarks']
        confidence = hand_data['confidence']
        
        # Get key landmarks
        wrist = landmarks[self.WRIST]
        thumb_tip = landmarks[self.THUMB_TIP]
        index_tip = landmarks[self.INDEX_TIP]
        middle_tip = landmarks[self.MIDDLE_TIP]
        index_mcp = landmarks[self.INDEX_MCP]
        middle_mcp = landmarks[self.MIDDLE_MCP]
        
        # Calculate palm center (average of wrist and MCP joints)
        palm_x = (wrist['x'] + index_mcp['x'] + middle_mcp['x']) / 3
        palm_y = (wrist['y'] + index_mcp['y'] + middle_mcp['y']) / 3
        palm_z = (wrist['z'] + index_mcp['z'] + middle_mcp['z']) / 3
        
        # Calculate gripper state (distance between thumb and index finger)
        gripper_dist = np.sqrt(
            (thumb_tip['x'] - index_tip['x'])**2 +
            (thumb_tip['y'] - index_tip['y'])**2 +
            (thumb_tip['z'] - index_tip['z'])**2
        )
        
        # Normalize gripper distance to 0-1 range
        if gripper_dist > self.config.GRIPPER_OPEN_THRESHOLD:
            gripper_state = 1.0  # Fully open
        elif gripper_dist < self.config.GRIPPER_CLOSED_THRESHOLD:
            gripper_state = 0.0  # Fully closed
        else:
            # Linear interpolation between thresholds
            gripper_state = (gripper_dist - self.config.GRIPPER_CLOSED_THRESHOLD) / \
                           (self.config.GRIPPER_OPEN_THRESHOLD - self.config.GRIPPER_CLOSED_THRESHOLD)
        
        # Calculate hand orientation
        # Pitch: angle from wrist to middle finger tip
        dx = middle_tip['x'] - wrist['x']
        dy = middle_tip['y'] - wrist['y']
        dz = middle_tip['z'] - wrist['z']
        
        pitch = np.arctan2(dz, np.sqrt(dx**2 + dy**2))
        yaw = np.arctan2(dy, dx)
        
        # Roll: angle of hand rotation (thumb to pinky base)
        thumb_base = landmarks[self.THUMB_BASE]
        pinky_base = landmarks[self.PINKY_BASE]
        roll_dx = pinky_base['x'] - thumb_base['x']
        roll_dy = pinky_base['y'] - thumb_base['y']
        roll = np.arctan2(roll_dy, roll_dx)
        
        # Calculate hand openness (spread of fingers)
        finger_tips = [
            landmarks[self.THUMB_TIP],
            landmarks[self.INDEX_TIP],
            landmarks[self.MIDDLE_TIP],
            landmarks[self.RING_TIP],
            landmarks[self.PINKY_TIP]
        ]
        
        openness = np.mean([
            np.sqrt((tip['x'] - palm_x)**2 +
                   (tip['y'] - palm_y)**2 +
                   (tip['z'] - palm_z)**2)
            for tip in finger_tips
        ])
        
        return {
            'palm_x': palm_x,
            'palm_y': palm_y,
            'palm_z': palm_z,
            'roll': roll,
            'pitch': pitch,
            'yaw': yaw,
            'gripper': gripper_state,
            'gripper_distance': gripper_dist,
            'hand_openness': openness,
            'confidence': confidence,
            'hand_label': hand_label,
            'is_predicted': hand_data.get('is_predicted', False)
        }
    
    def extract_features(self, tracking_data: List[Dict]) -> List[Dict]:
        """
        Extract bimanual features from tracking data
        
        Args:
            tracking_data: List of frame tracking data
            
        Returns:
            List of feature dictionaries
        """
        features = []
        
        for frame_data in tracking_data:
            timestamp = frame_data['timestamp']
            frame_idx = frame_data['frame']
            
            left_features = self._extract_hand_features(
                frame_data['left_hand'], 'Left'
            )
            right_features = self._extract_hand_features(
                frame_data['right_hand'], 'Right'
            )
            
            feature = {
                'timestamp': timestamp,
                'frame': frame_idx,
                'left_hand': left_features,
                'right_hand': right_features,
                'tracking_quality': frame_data['tracking_quality']
            }
            
            features.append(feature)
        
        print(f"✅ Extracted features for {len(features)} frames")
        return features