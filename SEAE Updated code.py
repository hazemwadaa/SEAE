import cv2
import os
import pickle
import pandas as pd
from datetime import datetime
from ultralytics import YOLO
import face_recognition
import tkinter as tk
from PIL import Image, ImageTk

# =========================
# SETTINGS
# =========================
EXCEL_FILE = "attendance.xlsx"
FACES_DIR = r"C:\Users\HP\OneDrive\Documents\hazem photo"
ENCODINGS_FILE = "encodings.pkl"

# =========================
# LOAD YOLO
# =========================
model = YOLO("yolov8n.pt")

# =========================
# LOAD OR CREATE ENCODINGS
# =========================
known_encodings = []
known_names = []

def load_encodings():
    global known_encodings, known_names

    if os.path.exists(ENCODINGS_FILE):
        with open(ENCODINGS_FILE, "rb") as f:
            known_encodings, known_names = pickle.load(f)
    else:
        print("Creating encodings...")
        for file in os.listdir(FACES_DIR):
            path = os.path.join(FACES_DIR, file)

            image = face_recognition.load_image_file(path)
            enc = face_recognition.face_encodings(image)

            if enc:
                known_encodings.append(enc[0])
                known_names.append(os.path.splitext(file)[0])

        with open(ENCODINGS_FILE, "wb") as f:
            pickle.dump((known_encodings, known_names), f)

load_encodings()

# =========================
# CREATE EXCEL
# =========================
if not os.path.exists(EXCEL_FILE):
    df = pd.DataFrame(columns=["Name","Date","CheckIn","CheckOut","Duration"])
    df.to_excel(EXCEL_FILE, index=False)

# =========================
# FACE RECOGNITION
# =========================
def recognize_face(face_img):
    try:
        rgb = cv2.cvtColor(face_img, cv2.COLOR_BGR2RGB)
        encodings = face_recognition.face_encodings(rgb)

        if len(encodings) == 0:
            return "No Face"

        encoding = encodings[0]
        distances = face_recognition.face_distance(known_encodings, encoding)

        if len(distances) == 0:
            return "Unknown"

        best_match = distances.argmin()

        if distances[best_match] < 0.5:
            return known_names[best_match]
        else:
            return "Wrong Recognition"
    except:
        return "Error"

# =========================
# CHECK IN
# =========================
def check_in(name):
    try:
        if name in ["Unknown","Wrong Recognition","No Face","Error","Detecting..."]:
            status_var.set("❌ Face not recognized")
            return

        df = pd.read_excel(EXCEL_FILE)
        now = datetime.now()
        date = now.strftime("%Y-%m-%d")
        time = now.strftime("%H:%M:%S")

        existing = df[(df["Name"]==name)&(df["Date"]==date)&(df["CheckOut"].isna())]

        if not existing.empty:
            status_var.set("⚠ Already Checked In")
            return

        new_row = {
            "Name":name,
            "Date":date,
            "CheckIn":time,
            "CheckOut":"",
            "Duration":""
        }

        df = pd.concat([df,pd.DataFrame([new_row])],ignore_index=True)
        df.to_excel(EXCEL_FILE,index=False)

        status_var.set(f"✅ {name} Checked In")

    except:
        status_var.set("Error in Check-In")

# =========================
# CHECK OUT
# =========================
def check_out(name):
    try:
        if name in ["Unknown","Wrong Recognition","No Face","Error","Detecting..."]:
            status_var.set("❌ Face not recognized")
            return

        df = pd.read_excel(EXCEL_FILE)
        now = datetime.now()
        time = now.strftime("%H:%M:%S")

        found = False

        for i in range(len(df)-1,-1,-1):
            if df.loc[i,"Name"]==name and pd.isna(df.loc[i,"CheckOut"]):
                found = True
                df.loc[i,"CheckOut"] = time

                t1 = datetime.strptime(df.loc[i,"CheckIn"], "%H:%M:%S")
                t2 = datetime.strptime(time, "%H:%M:%S")

                df.loc[i,"Duration"] = str(t2 - t1)
                break

        if not found:
            status_var.set("⚠ No Check-In Found")
            return

        df.to_excel(EXCEL_FILE,index=False)
        status_var.set(f"🚪 {name} Checked Out")

    except:
        status_var.set("Error in Check-Out")

# =========================
# CAMERA
# =========================
cap = cv2.VideoCapture(0)
frame_count = 0
detected_name = "Detecting..."
last_name = ""

# =========================
# UPDATE FRAME
# =========================
def update_frame():
    global detected_name, frame_count, last_name

    ret, frame = cap.read()
    if not ret:
        status_var.set("Camera Error")
        root.after(1000, update_frame)
        return

    frame_count += 1

    if frame_count % 3 == 0:
        results = model(frame)

        found_name = "Detecting..."

        for r in results:
            for box in r.boxes:

                # فلترة الناس بس (class 0)
                if int(box.cls[0]) != 0:
                    continue

                x1,y1,x2,y2 = map(int, box.xyxy[0])
                face = frame[y1:y2, x1:x2]

                name = recognize_face(face)

                if name not in ["Unknown","Wrong Recognition","No Face","Error"]:
                    found_name = name

                color = (0,255,0) if name not in ["Unknown","Wrong Recognition"] else (0,0,255)

                cv2.rectangle(frame,(x1,y1),(x2,y2),color,2)
                cv2.putText(frame, name,(x1,y1-10),
                            cv2.FONT_HERSHEY_SIMPLEX,0.8,color,2)

        # تثبيت الاسم
        if found_name != "Detecting...":
            last_name = found_name

        detected_name = last_name if last_name else "Detecting..."
        status_var.set(f"👤 Detected: {detected_name}")

    img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = Image.fromarray(img)
    imgtk = ImageTk.PhotoImage(image=img)

    camera_label.imgtk = imgtk
    camera_label.configure(image=imgtk)

    root.after(10, update_frame)

# =========================
# UI
# =========================
root = tk.Tk()
root.title("Face Attendance System")
root.geometry("850x650")
root.configure(bg="#121212")

camera_label = tk.Label(root, bg="black")
camera_label.pack(pady=15)

status_var = tk.StringVar()
status_var.set("System Ready")

status_label = tk.Label(root,
                        textvariable=status_var,
                        font=("Arial",16,"bold"),
                        fg="white",
                        bg="#121212")
status_label.pack(pady=10)

btn_frame = tk.Frame(root, bg="#121212")
btn_frame.pack(pady=20)

tk.Button(btn_frame,text="Check In",
          command=lambda: check_in(detected_name),
          bg="#28a745",fg="white",
          width=15,height=2).grid(row=0,column=0,padx=20)

tk.Button(btn_frame,text="Check Out",
          command=lambda: check_out(detected_name),
          bg="#dc3545",fg="white",
          width=15,height=2).grid(row=0,column=1,padx=20)

# =========================
# START
# =========================
update_frame()
root.mainloop()

cap.release()
cv2.destroyAllWindows()