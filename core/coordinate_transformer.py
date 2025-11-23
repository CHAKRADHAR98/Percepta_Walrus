"""
Egocentric to Robot Coordinate Transformer
Transforms camera coordinates to robot workspace
"""
import numpy as np
from scipy.interpolate import interp1d
from typing import Dict, List, Optional


class EgocentricCoordinateTransformer:
    """
    Transforms egocentric camera coordinates to robot base frame:
    - Applies camera tilt correction
    - Maps to robot workspace dimensions
    - Applies smoothing and interpolation
    """
    
    def __init__(self, config):
        """
        Initialize transformer
        
        Args:
            config: Configuration object
        """
        self.config = config
        
        # Create rotation matrix for camera tilt
        tilt_rad = np.radians(config.CAMERA_TILT_ANGLE)
        self.tilt_matrix = np.array([
            [1, 0, 0],
            [0, np.cos(tilt_rad), -np.sin(tilt_rad)],
            [0, np.sin(tilt_rad), np.cos(tilt_rad)]
        ])
    
    def _transform_hand_to_robot_space(
        self, 
        hand_features: Optional[Dict]
    ) -> Optional[Dict]:
        """
        Transform single hand coordinates to robot workspace
        
        Args:
            hand_features: Hand feature dictionary
            
        Returns:
            Transformed coordinates in robot space
        """
        if hand_features is None:
            return None
        
        # Normalize to center of frame
        norm_x = hand_features['palm_x'] - 0.5
        norm_y = hand_features['palm_y'] - 0.5
        norm_z = hand_features['palm_z']
        
        # Apply camera tilt correction
        camera_coords = np.array([norm_x, norm_y, norm_z])
        tilted_coords = self.tilt_matrix @ camera_coords
        
        # Map to robot workspace
        x_robot = tilted_coords[0] * self.config.WORKSPACE_WIDTH + \
                  self.config.WORKSPACE_OFFSET_X
        
        y_robot = -tilted_coords[2] * self.config.WORKSPACE_HEIGHT + \
                  self.config.WORKSPACE_OFFSET_Y
        
        z_robot = -tilted_coords[1] * self.config.WORKSPACE_DEPTH + \
                  self.config.WORKSPACE_OFFSET_Z
        
        # Transform orientation
        roll_robot = hand_features['roll']
        pitch_robot = hand_features['pitch'] - np.radians(self.config.CAMERA_TILT_ANGLE)
        yaw_robot = hand_features['yaw']
        
        return {
            'x': x_robot,
            'y': y_robot,
            'z': z_robot,
            'roll': roll_robot,
            'pitch': pitch_robot,
            'yaw': yaw_robot,
            'gripper': hand_features['gripper'],
            'confidence': hand_features['confidence'],
            'is_predicted': hand_features.get('is_predicted', False)
        }
    
    def transform_to_robot_space(self, features: List[Dict]) -> List[Dict]:
        """
        Transform all features to robot workspace
        
        Args:
            features: List of feature dictionaries
            
        Returns:
            List of robot action dictionaries
        """
        robot_actions = []
        
        for feat in features:
            left_robot = self._transform_hand_to_robot_space(feat['left_hand'])
            right_robot = self._transform_hand_to_robot_space(feat['right_hand'])
            
            action = {
                'timestamp': feat['timestamp'],
                'frame': feat['frame'],
                'left_hand': left_robot,
                'right_hand': right_robot,
                'tracking_quality': feat['tracking_quality']
            }
            
            robot_actions.append(action)
        
        print(f"✅ Transformed {len(robot_actions)} actions to robot space")
        return robot_actions
    
    def interpolate_missing_frames(self, actions: List[Dict]) -> List[Dict]:
        """
        Interpolate short gaps in tracking data
        
        Args:
            actions: List of action dictionaries
            
        Returns:
            Actions with interpolated gaps
        """
        def interpolate_hand(hand_data_list: List[Optional[Dict]]) -> List[Optional[Dict]]:
            """Interpolate missing data for one hand"""
            result = hand_data_list.copy()
            
            valid_indices = [i for i, h in enumerate(hand_data_list) if h is not None]
            if len(valid_indices) < 2:
                return result
            
            for i in range(len(valid_indices) - 1):
                start_idx = valid_indices[i]
                end_idx = valid_indices[i + 1]
                gap_size = end_idx - start_idx - 1
                
                if gap_size > 0 and gap_size <= self.config.INTERPOLATION_MAX_GAP:
                    start_data = hand_data_list[start_idx]
                    end_data = hand_data_list[end_idx]
                    
                    keys = ['x', 'y', 'z', 'roll', 'pitch', 'yaw', 'gripper']
                    for j in range(1, gap_size + 1):
                        alpha = j / (gap_size + 1)
                        interpolated = {}
                        for key in keys:
                            interpolated[key] = (1 - alpha) * start_data[key] + \
                                              alpha * end_data[key]
                        interpolated['confidence'] = min(
                            start_data['confidence'],
                            end_data['confidence']
                        ) * 0.5
                        interpolated['is_predicted'] = True
                        
                        result[start_idx + j] = interpolated
            
            return result
        
        left_hands = [a['left_hand'] for a in actions]
        right_hands = [a['right_hand'] for a in actions]
        
        left_interpolated = interpolate_hand(left_hands)
        right_interpolated = interpolate_hand(right_hands)
        
        left_interp_count = sum(1 for l1, l2 in zip(left_hands, left_interpolated)
                               if l1 is None and l2 is not None)
        right_interp_count = sum(1 for r1, r2 in zip(right_hands, right_interpolated)
                                if r1 is None and r2 is not None)
        
        interpolated_actions = []
        for i, action in enumerate(actions):
            interpolated_actions.append({
                'timestamp': action['timestamp'],
                'frame': action['frame'],
                'left_hand': left_interpolated[i],
                'right_hand': right_interpolated[i],
                'tracking_quality': action['tracking_quality']
            })
        
        print(f"✅ Interpolated {left_interp_count} left hand frames, "
              f"{right_interp_count} right hand frames")
        return interpolated_actions
    
    def smooth_actions(
        self, 
        actions: List[Dict], 
        window_size: Optional[int] = None
    ) -> List[Dict]:
        """
        Apply smoothing to action trajectories
        
        Args:
            actions: List of action dictionaries
            window_size: Smoothing window size (uses config default if None)
            
        Returns:
            Smoothed actions
        """
        if window_size is None:
            window_size = self.config.SMOOTHING_WINDOW
        
        if len(actions) < window_size:
            print("⚠️  Not enough frames for smoothing")
            return actions
        
        def smooth_hand_trajectory(hand_data_list: List[Optional[Dict]]) -> List[Optional[Dict]]:
            """Smooth a single hand's trajectory"""
            valid_indices = [i for i, h in enumerate(hand_data_list) if h is not None]
            if len(valid_indices) < window_size:
                return hand_data_list
            
            keys = ['x', 'y', 'z', 'roll', 'pitch', 'yaw', 'gripper']
            smoothed_data = [None] * len(hand_data_list)
            
            for key in keys:
                values = np.array([hand_data_list[i][key] for i in valid_indices])
                
                # Simple moving average
                kernel = np.ones(window_size) / window_size
                smoothed_values = np.convolve(values, kernel, mode='same')
                
                for j, idx in enumerate(valid_indices):
                    if smoothed_data[idx] is None:
                        smoothed_data[idx] = hand_data_list[idx].copy()
                    smoothed_data[idx][key] = smoothed_values[j]
            
            # Fill in gaps
            for i in range(len(smoothed_data)):
                if smoothed_data[i] is None:
                    smoothed_data[i] = hand_data_list[i]
            
            return smoothed_data
        
        left_hands = [a['left_hand'] for a in actions]
        right_hands = [a['right_hand'] for a in actions]
        
        left_smoothed = smooth_hand_trajectory(left_hands)
        right_smoothed = smooth_hand_trajectory(right_hands)
        
        smoothed_actions = []
        for i, action in enumerate(actions):
            smoothed_actions.append({
                'timestamp': action['timestamp'],
                'frame': action['frame'],
                'left_hand': left_smoothed[i],
                'right_hand': right_smoothed[i],
                'tracking_quality': action['tracking_quality']
            })
        
        print(f"✅ Applied smoothing (window={window_size})")
        return smoothed_actions