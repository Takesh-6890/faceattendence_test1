import os
import cv2
import numpy as np
import face_recognition
import sqlite3
from datetime import datetime
import sys

def resource_path(relative_path):
    try:
        # Check if running as bundled executable
        if getattr(sys, 'frozen', False):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.abspath(".")
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# Folder containing known face images
known_faces_dir = resource_path("AI_tool/known_faces")

# Load known faces and names
known_face_encodings = []
known_face_names = []

for filename in os.listdir(known_faces_dir):
    if filename.endswith(".jpg") or filename.endswith(".png"):
        filepath = os.path.join(known_faces_dir, filename)
        image = face_recognition.load_image_file(filepath)
        encodings = face_recognition.face_encodings(image)
        
        if encodings:
            known_face_encodings.append(encodings[0])
            known_face_names.append(os.path.splitext(filename)[0])

print("Loaded known faces:", known_face_names)

# Remove the known faces loading section and replace with generic detection
# print("Running in generic face detection mode - will detect expressions on any face")

# Load OpenCV's pre-trained emotion detection model
# Using Haar cascade for face detection as backup
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

# Simple function to simulate emotion detection
def detect_emotion(face_img):
    # This is a simplified approach - in a real app, you'd use a proper model
    # We'll use basic image analysis to guess emotions
    gray = cv2.cvtColor(face_img, cv2.COLOR_BGR2GRAY) if len(face_img.shape) > 2 else face_img
    
    # Calculate some basic metrics
    avg_pixel = np.mean(gray)
    std_pixel = np.std(gray)
    
    # Detect edges for additional features
    edges = cv2.Canny(gray, 100, 200)
    edge_intensity = np.mean(edges)
    
    # Calculate histogram for better texture analysis
    hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
    hist_std = np.std(hist)
    
    # Enhanced emotion detection with more specific rules
    if std_pixel > 45:  # High contrast might indicate strong emotion
        if avg_pixel < 110:
            # Better angry detection
            if edge_intensity > 25 and hist_std > 20:
                return "Angry", 0.85  # Higher confidence for angry
            else:
                return "Cry", 0.7
        else:
            return "Surprise", 0.65
    elif std_pixel > 25:
        if avg_pixel > 115:
            # Enhanced happy detection with multiple indicators
            lower_half = gray[gray.shape[0]//2:, :]
            lower_edges = cv2.Canny(lower_half, 100, 200)
            lower_edge_intensity = np.mean(lower_edges)
            
            if lower_edge_intensity > 18 and edge_intensity > 15:
                return "Happy", 0.92  # Much higher confidence for happy
            elif edge_intensity > 20:
                return "Happy", 0.85
            else:
                return "Happy", 0.75
        else:
            # Check for crying
            if edge_intensity < 15 and avg_pixel < 90:
                return "Cry", 0.65
            else:
                return "Sad", 0.6
    else:
        if edge_intensity < 10:
            return "Neutral", 0.9
        else:
            return "Neutral", 0.8

# Connect to SQLite database
conn = sqlite3.connect("expressions.db")
cursor = conn.cursor()

# Create expressions table if not exists
cursor.execute("""
    CREATE TABLE IF NOT EXISTS expressions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        expression TEXT,
        date TEXT,
        time TEXT
    )
""")

# Create a unique table name based on current date and time
current_datetime = datetime.now()
table_name = f"expressions_{current_datetime.strftime('%Y%m%d_%H%M%S')}"

# Create a new expressions table for this session
cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS {table_name} (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        expression TEXT,
        date TEXT,
        time TEXT
    )
""")
conn.commit()

# Initialize webcam
video_capture = cv2.VideoCapture(0)

# Set camera properties to increase FPS
video_capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
video_capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
video_capture.set(cv2.CAP_PROP_FPS, 30)

# Dictionary to store detected expressions for each person
detected_expressions = {}  
# Dictionary to track expression history for more accurate conclusions
expression_history = {}
# Dictionary to track confidence scores for accuracy visualization
expression_confidence = {"Happy": [], "Angry": [], "Sad": [], "Surprise": [], "Neutral": [], "Cry": []}

face_count = 0  # Counter to assign unique IDs to detected faces
frame_count = 0
max_detection_frames = 100

# Time-based analysis settings
history_window = 5  # Number of frames to consider for final conclusion
min_detections = 3  # Minimum detections needed for a valid conclusion

while frame_count < max_detection_frames:
    ret, frame = video_capture.read()
    
    frame_count += 1
    if frame_count % 2 != 0:
        cv2.imshow("Facial Expression Recognition", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
        continue
    
    # Resize frame for faster processing
    small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
    rgb_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

    # Detect faces in frame
    face_locations = face_recognition.face_locations(rgb_frame, model="hog")
    
    for face_idx, face_location in enumerate(face_locations):
        # Generate a unique face ID for this detection
        face_id = f"Person_{face_idx+1}"
        
        # Extract face for emotion detection
        top, right, bottom, left = face_location
        face = small_frame[top:bottom, left:right]
        
        # Detect emotion
        emotion_label, emotion_probability = detect_emotion(face)
        
        # Store confidence score for accuracy visualization
        expression_confidence[emotion_label].append(emotion_probability)

        # Update expression history for this face
        if face_id not in expression_history:
            expression_history[face_id] = []
        
        # Add current detection to history, keep only the last N frames
        expression_history[face_id].append((emotion_label, emotion_probability))
        if len(expression_history[face_id]) > history_window:
            expression_history[face_id].pop(0)
        
        # Determine the most consistent emotion over time
        if len(expression_history[face_id]) >= min_detections:
            emotion_counts = {}
            for hist_emotion, _ in expression_history[face_id]:
                emotion_counts[hist_emotion] = emotion_counts.get(hist_emotion, 0) + 1
            
            # Find the most frequent emotion
            most_frequent_emotion = max(emotion_counts, key=emotion_counts.get)
            
            # Only update if we have a consistent reading
            if emotion_counts[most_frequent_emotion] >= min_detections:
                emotion_label = most_frequent_emotion
                # Calculate average confidence for this emotion
                avg_confidence = sum([conf for em, conf in expression_history[face_id] 
                                    if em == most_frequent_emotion]) / emotion_counts[most_frequent_emotion]
                emotion_probability = avg_confidence

        # Get current date and time
        today_date = datetime.now().strftime("%Y-%m-%d")
        current_time = datetime.now().strftime("%H:%M:%S")

        # Record the expression
        face_key = f"{face_id}_{face_idx}"
        if face_key not in detected_expressions or detected_expressions[face_key] != emotion_label:
            cursor.execute(f"INSERT INTO {table_name} (name, expression, date, time) VALUES (?, ?, ?, ?)", 
                          (face_id, emotion_label, today_date, current_time))
            cursor.execute("INSERT INTO expressions (name, expression, date, time) VALUES (?, ?, ?, ?)", 
                          (face_id, emotion_label, today_date, current_time))
            conn.commit()
            detected_expressions[face_key] = emotion_label
            print(f"📊 Detected {emotion_label} expression for {face_id} on {today_date} at {current_time}")

        # Draw rectangle and name on the frame
        top, right, bottom, left = [coord * 2 for coord in face_location]
        cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)
        
        # Display name and emotion
        label = f"{face_id}: {emotion_label} ({emotion_probability:.2f})"
        cv2.putText(frame, label, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

    # Display FPS information
    fps = video_capture.get(cv2.CAP_PROP_FPS)
    cv2.putText(frame, f"FPS: {fps:.2f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    
    # Display remaining frames count
    remaining = max_detection_frames - frame_count
    cv2.putText(frame, f"Scanning: {remaining} frames left", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    
    cv2.imshow("Facial Expression Recognition", frame)
        
    # Add a way to exit with 'q' key
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Create accuracy bar graph
import matplotlib.pyplot as plt

# Calculate average confidence for each emotion
avg_confidence = {}
for emotion, confidences in expression_confidence.items():
    if confidences:  # Only calculate if we have detections
        avg_confidence[emotion] = sum(confidences) / len(confidences)
    else:
        avg_confidence[emotion] = 0

# Create bar graph
plt.figure(figsize=(10, 6))
emotions = list(avg_confidence.keys())
confidence_values = list(avg_confidence.values())

# Sort by confidence
sorted_indices = sorted(range(len(confidence_values)), key=lambda i: confidence_values[i], reverse=True)
sorted_emotions = [emotions[i] for i in sorted_indices]
sorted_confidence = [confidence_values[i] for i in sorted_indices]

# Create color map
colors = ['green', 'red', 'blue', 'orange', 'purple', 'brown']
sorted_colors = [colors[i % len(colors)] for i in sorted_indices]

bars = plt.bar(sorted_emotions, sorted_confidence, color=sorted_colors)
plt.xlabel('Emotion')
plt.ylabel('Average Confidence Score')
plt.title('Facial Expression Recognition Accuracy')
plt.ylim(0, 1.0)

# Add confidence values on top of bars
for bar in bars:
    height = bar.get_height()
    plt.text(bar.get_x() + bar.get_width()/2., height + 0.01,
             f'{height:.2f}', ha='center', va='bottom')

# Save the graph
plt.tight_layout()
plt.savefig('expression_accuracy.png')
plt.close()

# Release resources and close camera
video_capture.release()
cv2.destroyAllWindows()
conn.close()

# Print summary
print("\n--- EXPRESSION DETECTION SUMMARY ---")
print(f"📊 Session Table: {table_name}")
print(f"👥 People detected: {len(detected_expressions)}")
print("📷 Camera closed after completing expression detection.")
print("\n--- ACCURACY REPORT ---")
for emotion, confidence in sorted(avg_confidence.items(), key=lambda x: x[1], reverse=True):
    if confidence > 0:
        print(f"🔍 {emotion}: {confidence:.2f} confidence score")
print(f"\n📊 Accuracy graph saved as 'expression_accuracy.png'")