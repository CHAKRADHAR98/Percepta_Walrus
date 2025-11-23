"""
Bimanual Visualization Module
Creates annotated videos and trajectory plots
"""
import cv2
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from typing import Dict, List
import subprocess
import os


class BimanualVisualizer:
    """Creates visualizations for bimanual tracking"""
    
    # Color scheme
    LEFT_COLOR = (0, 255, 255)  # Cyan
    RIGHT_COLOR = (255, 0, 255)  # Magenta
    
    def __init__(self, config):
        """
        Initialize visualizer
        
        Args:
            config: Configuration object
        """
        self.config = config
    
    def create_annotated_video(
        self, 
        video_path: str, 
        tracking_data: List[Dict], 
        output_path: str
    ):
        """
        Create video with bimanual hand landmarks overlay
        
        Args:
            video_path: Path to input video
            tracking_data: List of tracking data per frame
            output_path: Path to save annotated video
        """
        cap = cv2.VideoCapture(video_path)
        
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        # Create temporary AVI file (fast encoding)
        temp_output = output_path.replace('.mp4', '_temp.avi')
        fourcc = cv2.VideoWriter_fourcc(*'XVID')
        out = cv2.VideoWriter(temp_output, fourcc, fps, (width, height))
        
        frame_idx = 0
        
        print("🎬 Creating annotated video...")
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            if frame_idx < len(tracking_data):
                frame_data = tracking_data[frame_idx]
                h, w, _ = frame.shape
                
                # Draw left hand
                if frame_data['left_hand']:
                    self._draw_hand(
                        frame, 
                        frame_data['left_hand']['landmarks'],
                        self.LEFT_COLOR, 
                        "LEFT", 
                        w, h
                    )
                
                # Draw right hand
                if frame_data['right_hand']:
                    self._draw_hand(
                        frame, 
                        frame_data['right_hand']['landmarks'],
                        self.RIGHT_COLOR, 
                        "RIGHT", 
                        w, h
                    )
                
                # Draw quality indicator
                quality = frame_data['tracking_quality']
                if quality == 'both_hands':
                    quality_color = (0, 255, 0)  # Green
                elif quality == 'single_hand':
                    quality_color = (255, 255, 0)  # Yellow
                else:
                    quality_color = (0, 0, 255)  # Red
                
                cv2.putText(
                    frame, 
                    f"Quality: {quality}", 
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    0.7, 
                    quality_color, 
                    2
                )
            
            # Draw frame number
            cv2.putText(
                frame, 
                f"Frame: {frame_idx}", 
                (10, height - 20),
                cv2.FONT_HERSHEY_SIMPLEX, 
                0.6, 
                (255, 255, 255), 
                2
            )
            
            out.write(frame)
            
            if frame_idx % 30 == 0:
                print(f"   Rendering: {frame_idx} frames", end='\r')
            
            frame_idx += 1
        
        cap.release()
        out.release()
        
        # Convert to MP4 with better compression
        print(f"\n🔄 Converting to MP4...")
        try:
            subprocess.run([
                'ffmpeg', '-y', '-i', temp_output,
                '-vcodec', 'libx264', 
                '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart',
                output_path
            ], check=True, capture_output=True, text=True)
            
            os.remove(temp_output)
            print(f"✅ Annotated video saved: {output_path}")
        except subprocess.CalledProcessError:
            # Fallback: keep AVI if ffmpeg fails
            os.rename(temp_output, output_path)
            print(f"⚠️  FFmpeg not available, saved as AVI: {output_path}")
        except FileNotFoundError:
            # FFmpeg not installed
            os.rename(temp_output, output_path)
            print(f"⚠️  FFmpeg not found, saved as AVI: {output_path}")
    
    def _draw_hand(
        self, 
        frame: np.ndarray, 
        landmarks: List[Dict], 
        color: tuple, 
        label: str, 
        w: int, 
        h: int
    ):
        """
        Draw single hand with skeleton
        
        Args:
            frame: Video frame
            landmarks: List of landmark dictionaries
            color: BGR color tuple
            label: Hand label ('LEFT' or 'RIGHT')
            w: Frame width
            h: Frame height
        """
        # Draw fingertip landmarks (larger circles)
        fingertip_indices = [4, 8, 12, 16, 20]
        for i, lm in enumerate(landmarks):
            x = int(lm['x'] * w)
            y = int(lm['y'] * h)
            
            if i in fingertip_indices:
                cv2.circle(frame, (x, y), 8, color, -1)
                cv2.circle(frame, (x, y), 8, (255, 255, 255), 2)
            else:
                cv2.circle(frame, (x, y), 5, color, -1)
        
        # Draw hand skeleton connections
        connections = [
            (0, 1), (1, 2), (2, 3), (3, 4),  # Thumb
            (0, 5), (5, 6), (6, 7), (7, 8),  # Index
            (0, 9), (9, 10), (10, 11), (11, 12),  # Middle
            (0, 13), (13, 14), (14, 15), (15, 16),  # Ring
            (0, 17), (17, 18), (18, 19), (19, 20),  # Pinky
            (5, 9), (9, 13), (13, 17)  # Palm
        ]
        
        for start_idx, end_idx in connections:
            start = landmarks[start_idx]
            end = landmarks[end_idx]
            start_point = (int(start['x'] * w), int(start['y'] * h))
            end_point = (int(end['x'] * w), int(end['y'] * h))
            cv2.line(frame, start_point, end_point, color, 2)
        
        # Draw hand label
        wrist = landmarks[0]
        label_pos = (int(wrist['x'] * w) - 30, int(wrist['y'] * h) - 20)
        cv2.putText(
            frame, 
            label, 
            label_pos, 
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6, 
            color, 
            2
        )
    
    def plot_bimanual_trajectories(
        self, 
        actions: List[Dict], 
        output_path: str
    ):
        """
        Plot 3D trajectories for both hands
        
        Args:
            actions: List of robot actions
            output_path: Path to save plot
        """
        # Extract data
        left_data = {'t': [], 'x': [], 'y': [], 'z': [], 'gripper': []}
        right_data = {'t': [], 'x': [], 'y': [], 'z': [], 'gripper': []}
        
        for action in actions:
            if action['left_hand']:
                left_data['t'].append(action['timestamp'])
                left_data['x'].append(action['left_hand']['x'])
                left_data['y'].append(action['left_hand']['y'])
                left_data['z'].append(action['left_hand']['z'])
                left_data['gripper'].append(action['left_hand']['gripper'])
            
            if action['right_hand']:
                right_data['t'].append(action['timestamp'])
                right_data['x'].append(action['right_hand']['x'])
                right_data['y'].append(action['right_hand']['y'])
                right_data['z'].append(action['right_hand']['z'])
                right_data['gripper'].append(action['right_hand']['gripper'])
        
        # Create figure with subplots
        fig = plt.figure(figsize=(20, 12))
        
        # 1. 3D Trajectory
        ax1 = fig.add_subplot(2, 3, 1, projection='3d')
        if left_data['x']:
            ax1.plot(
                left_data['x'], left_data['y'], left_data['z'],
                'c-', linewidth=2, label='Left Hand', alpha=0.7
            )
        if right_data['x']:
            ax1.plot(
                right_data['x'], right_data['y'], right_data['z'],
                'm-', linewidth=2, label='Right Hand', alpha=0.7
            )
        ax1.set_xlabel('X (m)')
        ax1.set_ylabel('Y (m)')
        ax1.set_zlabel('Z (m)')
        ax1.set_title('3D Bimanual Trajectory', fontsize=14, fontweight='bold')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # 2. X Position over Time
        ax2 = fig.add_subplot(2, 3, 2)
        if left_data['t']:
            ax2.plot(left_data['t'], left_data['x'], 'c-', linewidth=2, label='Left')
        if right_data['t']:
            ax2.plot(right_data['t'], right_data['x'], 'm-', linewidth=2, label='Right')
        ax2.set_xlabel('Time (s)')
        ax2.set_ylabel('X Position (m)')
        ax2.set_title('X Position Over Time', fontsize=14, fontweight='bold')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        # 3. Y Position over Time
        ax3 = fig.add_subplot(2, 3, 3)
        if left_data['t']:
            ax3.plot(left_data['t'], left_data['y'], 'c-', linewidth=2, label='Left')
        if right_data['t']:
            ax3.plot(right_data['t'], right_data['y'], 'm-', linewidth=2, label='Right')
        ax3.set_xlabel('Time (s)')
        ax3.set_ylabel('Y Position (m)')
        ax3.set_title('Y Position Over Time', fontsize=14, fontweight='bold')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        
        # 4. Z Position over Time
        ax4 = fig.add_subplot(2, 3, 4)
        if left_data['t']:
            ax4.plot(left_data['t'], left_data['z'], 'c-', linewidth=2, label='Left')
        if right_data['t']:
            ax4.plot(right_data['t'], right_data['z'], 'm-', linewidth=2, label='Right')
        ax4.set_xlabel('Time (s)')
        ax4.set_ylabel('Z Position (m)')
        ax4.set_title('Z Position Over Time', fontsize=14, fontweight='bold')
        ax4.legend()
        ax4.grid(True, alpha=0.3)
        
        # 5. Gripper States
        ax5 = fig.add_subplot(2, 3, 5)
        if left_data['t']:
            ax5.plot(left_data['t'], left_data['gripper'], 'c-', linewidth=2, label='Left')
        if right_data['t']:
            ax5.plot(right_data['t'], right_data['gripper'], 'm-', linewidth=2, label='Right')
        ax5.set_xlabel('Time (s)')
        ax5.set_ylabel('Gripper State')
        ax5.set_title('Gripper States Over Time', fontsize=14, fontweight='bold')
        ax5.legend()
        ax5.set_ylim([-0.1, 1.1])
        ax5.grid(True, alpha=0.3)
        
        # 6. XY Top-Down View
        ax6 = fig.add_subplot(2, 3, 6)
        if left_data['x']:
            ax6.plot(left_data['x'], left_data['y'], 'c-', linewidth=2, label='Left', alpha=0.7)
        if right_data['x']:
            ax6.plot(right_data['x'], right_data['y'], 'm-', linewidth=2, label='Right', alpha=0.7)
        ax6.set_xlabel('X (m)')
        ax6.set_ylabel('Y (m)')
        ax6.set_title('Top-Down View (XY Plane)', fontsize=14, fontweight='bold')
        ax6.legend()
        ax6.grid(True, alpha=0.3)
        ax6.axis('equal')
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        print(f"✅ Bimanual trajectory plot saved: {output_path}")
        plt.close()